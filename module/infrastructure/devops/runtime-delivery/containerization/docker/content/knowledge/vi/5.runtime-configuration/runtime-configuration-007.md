# Phạm vi của chính sách khởi động lại so với xử lý lỗi ứng dụng

## 1. Bối cảnh và mục tiêu

Trong môi trường Docker, một dịch vụ có thể gặp nhiều kiểu lỗi: tiến trình chính thoát bất ngờ, ứng dụng vẫn chạy nhưng trả HTTP 500, kết nối cơ sở dữ liệu bị gián đoạn, bộ nhớ vượt giới hạn hoặc container bị người vận hành chủ động dừng. Các tình huống này **không được Docker xử lý giống nhau**.

Tùy chọn `--restart` và trường `restart` của Docker Compose quy định Docker Engine nên làm gì **sau khi container kết thúc** và trong một số tình huống liên quan đến vòng đời daemon. Chúng không tự sửa lỗi nghiệp vụ, không tự khôi phục dữ liệu và không đồng nghĩa với cơ chế kiểm tra sức khỏe ứng dụng.

Bài thuộc chương **Cấu hình chạy** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Kiến thức này kết nối kiến trúc Docker Engine với quản lý container, logging, healthcheck, giới hạn tài nguyên, Compose và vận hành ứng dụng ổn định sau triển khai.

Sau bài học, bạn sẽ có thể:

- Phân biệt các chính sách `no`, `on-failure`, `always` và `unless-stopped`; giải thích tác động của exit code, thao tác dừng thủ công và khởi động lại Docker daemon.
- Hiểu ranh giới giữa **container restart**, **healthcheck**, **retry**, **graceful shutdown** và **orchestration**.
- Cấu hình, quan sát và kiểm tra restart policy bằng Docker CLI và Compose.
- Nhận diện nguyên nhân restart loop thay vì che lấp lỗi gốc bằng cách tăng số lần thử.
- Thiết kế cách xử lý lỗi ứng dụng phù hợp: timeout, backoff, idempotency, quản lý trạng thái và cảnh báo.

## 2. Hai cơ chế giải quyết hai câu hỏi khác nhau

**Restart policy** do Docker Engine thực thi trên **đối tượng container**. Docker quan sát trạng thái vòng đời container và có thể yêu cầu chạy lại container khi thỏa điều kiện của chính sách.

**Xử lý lỗi ứng dụng** do mã ứng dụng, thư viện hoặc tầng điều phối phù hợp thực hiện. Nó xác định điều gì xảy ra khi một request thất bại, một giao dịch bị từ chối, một dependency tạm thời không khả dụng hoặc ứng dụng mất khả năng phục vụ trong khi tiến trình vẫn chạy.

```mermaid
flowchart TD
    R["Ứng dụng đang chạy trong container"] --> E{"Điều gì xảy ra?"}
    E -->|"Lỗi request nhưng tiến trình còn chạy"| A["Ứng dụng xử lý: phản hồi lỗi, retry có giới hạn, log, cảnh báo"]
    E -->|"Healthcheck thất bại, tiến trình còn chạy"| H["Đánh dấu unhealthy nếu đã cấu hình healthcheck"]
    E -->|"Tiến trình chính thoát"| X["Container ở trạng thái exited"]
    X --> P{"Restart policy có cho phép?"}
    P -->|"Có"| S["Docker Engine khởi động lại container"]
    P -->|"Không"| T["Container vẫn dừng"]
    H --> O["Giám sát / điều phối có thể thực hiện hành động riêng"]
    S --> R
```

Ví dụ, một API vẫn chạy nhưng mọi request đến `/orders` đều trả HTTP 500 vì lỗi truy vấn SQL. Docker Engine vẫn thấy tiến trình chính đang chạy; `--restart=always` **không tự động khởi động lại** container chỉ vì API trả mã 500. Nếu có `HEALTHCHECK` và lệnh kiểm tra thất bại, Docker có thể chuyển trạng thái sức khỏe sang `unhealthy`, nhưng Docker Engine độc lập **không tự khởi động lại container chỉ vì unhealthy**. Muốn thay thế container không khỏe phải có thêm cơ chế giám sát, điều phối hoặc thao tác phù hợp.

Ngược lại, nếu tiến trình chính thoát với exit code khác 0, một chính sách như `on-failure` có thể yêu cầu Docker khởi động lại container. Việc khởi động lại có thể giúp lỗi tạm thời tự hết, nhưng nếu cấu hình DB sai hoặc mật khẩu hết hạn thì container chỉ lặp lại lỗi.

## 3. Bốn restart policy của Docker Engine

Docker container có thuộc tính `HostConfig.RestartPolicy`. Những chính sách phổ biến:

| Giá trị | Khi container tự kết thúc | Khi người vận hành chủ động dừng | Sau khi daemon khởi động lại |
| --- | --- | --- | --- |
| `no` | Không tự khởi động lại | Giữ trạng thái đã dừng | Không tự khởi động lại vì chính sách |
| `on-failure[:max-retries]` | Khởi động lại khi **tiến trình chính thoát khác 0**, tối đa số lần thử lại nếu có giới hạn | Không coi dừng thủ công là nguyên nhân để áp dụng retry | Không dùng chính sách này để tự bật lại container chỉ vì Docker daemon khởi động lại |
| `always` | Khởi động lại sau khi container kết thúc, kể cả exit code 0, theo điều kiện giám sát của Docker | Tạm ngừng tự khởi động lại sau thao tác dừng thủ công | Container đã bị dừng thủ công có thể được khởi động lại khi daemon khởi động lại |
| `unless-stopped` | Tương tự `always` khi container tự kết thúc | Giữ nguyên quyết định dừng thủ công | Container đã được dừng thủ công **vẫn dừng** sau khi daemon khởi động lại |

`no` là chính sách mặc định khi không cấu hình restart policy. Tùy chọn `--restart=on-failure:3` nghĩa là Docker có thể thử **khởi động lại tối đa ba lần** sau các lần thoát thất bại phù hợp; nó không có nghĩa toàn bộ thời gian xử lý lỗi chỉ có ba giây hoặc ứng dụng được phép gửi ba request.

### 3.1 Khi nào Docker xem container đã khởi động thành công?

Theo cơ chế restart policy của Docker Engine, container cần bắt đầu chạy thành công và được giám sát (theo tài liệu Docker, chạy được **ít nhất khoảng 10 giây**) trước khi chính sách restart có hiệu lực. Điều này giúp tránh vòng restart không kiểm soát của container hoàn toàn không khởi động được.

Vì thế, một thí nghiệm cố tình `exit 1` ngay tức thì có thể **không biểu hiện đúng** kỳ vọng về số lần khởi động lại. Đừng sử dụng một shell thoát ngay để kết luận chính sách bị lỗi. Ở phần thực hành, ta sẽ để tiến trình sống hơn 10 giây trước khi thoát để có thể quan sát.

Docker cũng có cơ chế trì hoãn giữa các lần khởi động lại để tránh lặp quá nhanh. Dù có trì hoãn, một lỗi cấu hình cố định vẫn có thể tạo nhiều chu kỳ thất bại và phát sinh log, CPU, I/O hoặc cảnh báo liên tục.

### 3.2 Phân biệt `always` với `unless-stopped`

Giả sử container dịch vụ chạy với restart policy `always` và người vận hành dùng `docker stop` để bảo trì. Docker sẽ không lập tức khởi động lại container chỉ vì có chính sách `always`, nhưng sau khi daemon được khởi động lại, container có thể tự chạy trở lại. Với `unless-stopped`, ý định dừng thủ công vẫn được giữ qua lần khởi động lại daemon.

Vì vậy, nếu muốn dịch vụ thường xuyên hoạt động nhưng vẫn tôn trọng quyết định chủ động dừng để bảo trì qua lần restart Engine, `unless-stopped` thường là lựa chọn phù hợp hơn `always`.

**Lưu ý:** Restart policy không thay thế dịch vụ quản lý daemon. Khi daemon không hoạt động, việc đảm bảo daemon tự khởi động cùng hệ điều hành thuộc cấu hình dịch vụ/host; Docker Desktop và các nền tảng khác có cơ chế riêng. Chính sách của container không tự làm một Docker Engine đã tắt chạy lại.

### 3.3 `on-failure` phù hợp khi nào?

`on-failure` xét **exit code của tiến trình chính**. Nó phù hợp với workload mà kết thúc thành công (mã 0) là bình thường, còn kết thúc thất bại (khác 0) có thể được thử lại có giới hạn, ví dụ một số tác vụ ngắn hạn được thiết kế để thực thi an toàn nhiều lần.

Tuy nhiên, retry cả job là thao tác **chạy lại toàn bộ tác vụ**. Nếu job đã gửi email, ghi dữ liệu hoặc thanh toán trước khi thoát bất thường, chạy lại có thể gây tác dụng phụ lặp. Cần có cơ chế idempotency, transaction hoặc checkpoint, không chỉ dựa vào `on-failure`.

Với một dịch vụ web chạy liên tục, lựa chọn `always` hoặc `unless-stopped` có thể phù hợp hơn tùy ý định vận hành. Không nên cấu hình mọi container cùng một policy nếu chúng gồm cả service, batch job và task chạy một lần.

## 4. Điều Docker có thể và không thể tự giải quyết

| Tình huống | Trạng thái tiến trình/container | Restart policy có tự xử lý không? | Hành động cần thêm |
| --- | --- | --- | --- |
| Tiến trình ứng dụng crash và thoát mã 1 | Container kết thúc với mã khác 0 | `on-failure`, `always` hoặc `unless-stopped` có thể khởi động lại khi đáp ứng điều kiện | Xem stack trace, nguyên nhân crash; khắc phục lỗi mã nguồn/cấu hình |
| Tiến trình kết thúc bình thường với mã 0 | Container kết thúc thành công | `always` và `unless-stopped` có thể khởi động lại; `on-failure` không | Xác định đây là daemon dài hạn hay job đã hoàn tất |
| API trả HTTP 500 nhưng tiến trình vẫn sống | Container vẫn `running` | Không, chỉ vì HTTP 500 thì không | Log, tracing, xử lý lỗi request, timeout, retry phù hợp |
| Healthcheck liên tục thất bại | Container `running` nhưng `unhealthy` | Không, chỉ vì `unhealthy` thì Docker Engine độc lập không restart | Cảnh báo, điều phối hoặc xử lý nguyên nhân ứng dụng |
| Database tạm thời mất kết nối | Container có thể vẫn `running` hoặc tự thoát tùy mã ứng dụng | Chỉ có thể restart nếu quá trình thoát thỏa chính sách | Reconnect có backoff, quản lý pool, timeout, trạng thái sẵn sàng |
| Container bị giới hạn bộ nhớ và bị OOM kill | Tiến trình có thể bị kill, container kết thúc | Có thể restart tùy exit code và policy | Điều chỉnh bộ nhớ/heap, tìm memory leak, xem `OOMKilled` |
| User chạy `docker stop` | Chủ động dừng container | Thao tác dừng thủ công được tôn trọng theo quy tắc policy | Xem ý định vận hành và khác biệt `always`/`unless-stopped` |
| Dữ liệu đã mất do lưu trong writable layer và xóa container | Dữ liệu không còn | Không | Thiết kế volume, database, backup/restore |
| Ứng dụng đang treo, PID 1 chưa thoát | Container có thể vẫn `running` | Không | Healthcheck, watchdog hoặc orchestration và sửa nguyên nhân treo |
| Daemon không chạy trên máy chủ | Không có Docker Engine để quản lý container | Restart policy không thể tự khởi động daemon | Cơ chế quản lý dịch vụ, giám sát host/Engine |

**Điểm cần nhớ:** Restart policy quan sát **vòng đời container**, không đánh giá đúng/sai của một nghiệp vụ hoặc chất lượng phản hồi HTTP. Docker không biết request chuyển khoản đã hoàn thành hay chưa trước khi tiến trình bị kill.

## 5. Exit code, trạng thái và tín hiệu dừng

### 5.1 Exit code nói lên điều gì?

Một container thông thường có trạng thái thực thi gắn với **tiến trình chính** của nó. Khi tiến trình chính kết thúc, container kết thúc và Docker lưu exit code.

- `0` thường biểu thị chương trình kết thúc thành công theo quy ước Unix.
- Mã khác `0` cho thấy chương trình báo lỗi hoặc kết thúc do điều kiện khác. Docker không thể tự xác định đó là lỗi tạm thời hay lỗi cấu hình cố định.
- `137` thường tương ứng tiến trình bị `SIGKILL` (128 + 9), có thể gặp trong trường hợp OOM kill hoặc cưỡng bức dừng. **Không suy ra mọi exit code 137 đều là OOM.**
- `143` thường tương ứng `SIGTERM` (128 + 15) nếu ứng dụng/runtime ghi nhận theo quy ước này; cũng không phải bằng chứng duy nhất về nguyên nhân.

Xem trạng thái:

```bash
docker ps -a
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' <container>
```

Tên container trong ký hiệu `<container>` cần được thay bằng tên hoặc ID thực tế; không chép nguyên dấu ngoặc nhọn vào terminal. Nếu `OOMKilled=true`, cần đối chiếu với giới hạn bộ nhớ, log ứng dụng, giám sát host và thời điểm sự cố. Không vội kết luận rằng chỉ tăng restart count sẽ sửa được memory leak.

### 5.2 Docker stop và graceful shutdown

Khi dừng container bình thường, Docker gửi tín hiệu dừng mặc định (thường là `SIGTERM`) tới tiến trình chính và đợi một khoảng thời gian; nếu container chưa thoát, Docker có thể gửi `SIGKILL`. Tín hiệu có thể được ảnh hưởng bởi `STOPSIGNAL` trong image hoặc cấu hình runtime. Ứng dụng nên chủ động xử lý việc đóng kết nối, ngừng nhận request mới, hoàn thành hoặc hủy đúng cách tác vụ đang chạy, sau đó thoát.

```bash
docker stop --time 20 my-service
```

Ví dụ trên yêu cầu Docker dành thời gian chờ tối đa 20 giây trước khi cưỡng bức dừng nếu cần. Đây là lệnh **dừng thủ công**, không phải mô phỏng một crash để kiểm thử `on-failure`.

Nên dùng **exec form** của `ENTRYPOINT`/`CMD` trong Dockerfile khi phù hợp để tiến trình chính nhận tín hiệu trực tiếp. Nếu dùng shell wrapper, cần đảm bảo `exec` hoặc chuyển tiếp tín hiệu đúng cách; nếu không, tiến trình ứng dụng có thể không nhận `SIGTERM` và bị kill khi quá hạn.

### 5.3 PID 1 và các worker con

Nếu process chính (PID 1 của container) vẫn sống dù worker con đã chết, container có thể vẫn ở trạng thái `running`. Docker restart policy không giám sát từng worker nội bộ. Ứng dụng cần quản lý lifecycle của worker, phát hiện trạng thái không phục vụ được và quyết định khởi động lại worker, đánh dấu không sẵn sàng hoặc thoát rõ ràng.

Tránh thêm nhiều process manager chỉ để che lấp crash nếu ứng dụng có thể quản lý vòng đời hợp lý hoặc có hệ thống điều phối phù hợp.

## 6. Healthcheck không phải restart policy

Dockerfile và cấu hình Compose có thể định nghĩa **healthcheck** để xác định ứng dụng có phản hồi theo tiêu chí sức khỏe hay không:

```yaml
services:
  web:
    image: nginx:alpine
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://127.0.0.1/ > /dev/null || exit 1"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s
```

Trong ví dụ, `healthcheck` chạy bên trong container, thử gọi HTTP endpoint cục bộ. Nó có thể đánh dấu container `starting`, `healthy` hoặc `unhealthy`. Nhưng:

- `restart: unless-stopped` phản ứng theo vòng đời container và quy tắc manual stop/daemon restart, **không tự phản ứng với nhãn unhealthy**.
- Healthcheck chỉ đáng tin khi điểm kiểm tra đại diện cho yêu cầu vận hành. Endpoint luôn trả 200 dù database hỏng có thể tạo trạng thái healthy giả.
- Healthcheck không tự tạo tính sẵn sàng cao. Cần giám sát, cảnh báo hoặc một thành phần điều phối/thay thế workload nếu muốn ứng dụng không khỏe được phục hồi theo chính sách riêng.
- `depends_on` với điều kiện `service_healthy` trong Compose có thể điều khiển thứ tự khởi động ban đầu của các service khi được hỗ trợ, không đồng nghĩa Compose tự đảm bảo phục hồi liên tục mỗi khi một dependency chuyển unhealthy.

Với các hệ thống điều phối như Kubernetes hoặc Docker Swarm, cần đọc và áp dụng chính sách của **chính orchestrator**; các khái niệm restart, probe và thay thế workload có thể khác Docker Engine độc lập. Không mặc định cấu hình Compose `restart` tương đương với mọi thuộc tính `deploy.restart_policy` của Swarm.

## 7. Cấu hình restart policy bằng Docker CLI và Compose

### 7.1 Lúc tạo container

```bash
docker run -d --name rp-web-007 --restart unless-stopped nginx:alpine
docker inspect --format '{{json .HostConfig.RestartPolicy}}' rp-web-007
```

Kết quả inspect thông thường có trường `Name` là `unless-stopped` và `MaximumRetryCount` bằng 0. Container ví dụ không publish cổng nên không làm cổng ứng dụng Nginx lộ ra host; cần Engine kiểm thử có quyền kéo image `nginx:alpine`.

### 7.2 Sửa policy của container đã tồn tại

```bash
docker update --restart on-failure:3 rp-web-007
docker inspect --format '{{json .HostConfig.RestartPolicy}}' rp-web-007
```

`docker update --restart` cập nhật restart policy của container hiện có. Câu lệnh này **không** chỉnh phần xử lý lỗi bên trong Nginx, không sửa Dockerfile và không biến lỗi HTTP thành exit code khác 0. Nó cũng không thay đổi cấu hình được khai báo trong `compose.yaml` nếu container do Compose quản lý; lần áp dụng Compose tiếp theo có thể đặt lại cấu hình theo mô hình nguồn.

Xóa container thực hành khi không còn cần:

```bash
docker rm -f rp-web-007
```

Chỉ dùng trên Engine thử nghiệm và xác nhận không có container thật nào cùng tên cần giữ.

### 7.3 Dùng trong Compose

```yaml
services:
  api:
    image: nginx:alpine
    restart: unless-stopped
    stop_grace_period: 20s
```

`restart: unless-stopped` thuộc cấu hình **service/container** của Compose. `stop_grace_period` cho thời gian ngừng tiến trình có kiểm soát khi Compose dừng container. Nếu thay chính sách trong file, cần áp dụng lại bằng công cụ Compose theo vòng đời phù hợp để container thực nhận cấu hình mới.

```bash
docker compose config
docker compose up -d
docker compose ps
```

Ba lệnh này phải chạy trong thư mục có file Compose minh họa phù hợp; `docker compose config` kiểm tra mô hình sau khi nội suy. `docker compose up -d` có thể tạo/sửa đối tượng khi áp dụng cấu hình, nên chỉ chạy trong dự án thử nghiệm. Lệnh `docker compose restart` đơn thuần chỉ restart container và **không tự áp dụng mọi thay đổi cấu hình service** đã sửa trong Compose file; khi cần áp dụng cấu hình mới, dùng quy trình tái tạo tương ứng.

### 7.4 Khi nào dùng chính sách nào?

| Workload | Lựa chọn thường cân nhắc | Điều kiện bổ sung |
| --- | --- | --- |
| Dịch vụ HTTP chạy dài hạn trên một Engine | `unless-stopped` hoặc `always` theo ý định vận hành | Healthcheck, log, giám sát, shutdown an toàn |
| Worker chạy liên tục để xử lý queue | `unless-stopped` hoặc `always` | Message ack/idempotency, retry riêng cho từng message, dead-letter queue |
| Batch job ngắn, có thể thử lại an toàn | `on-failure:N` hoặc do scheduler/orchestrator retry | Giới hạn số lần thử, checkpoint, không tạo tác dụng phụ lặp |
| Tác vụ một lần kết thúc bình thường | `no` | Lưu kết quả/exit code; chạy lại theo lịch hoặc pipeline |
| Job liên quan giao dịch không idempotent | Không dùng auto-restart mù quáng | Thiết kế transaction, deduplication và quy trình phục hồi |

## 8. Thực hành: quan sát restart khi tiến trình thoát khác 0

**Mục tiêu:** tạo một container ngắn hạn chủ động thoát mã 7, xem Docker thử khởi động lại theo `on-failure:2` và phân biệt hành vi đó với việc ứng dụng tự retry.

**Điều kiện:** sử dụng Engine thử nghiệm, có thể pull image `alpine:3.21`, có quyền tạo/xóa container. Thí nghiệm cố ý kéo dài mỗi lượt chạy hơn 10 giây để restart policy có cơ hội bắt đầu giám sát.

### Bước 1 — Xem Engine đích

```bash
docker context show
docker version
```

Xác minh đúng Engine thử nghiệm trước khi tạo container. CLI có thể đang kết nối daemon từ xa, nên không suy ra đối tượng được tạo trên laptop.

### Bước 2 — Tạo container thất bại có kiểm soát

```bash
docker run -d --name rp-fail-007 --restart on-failure:2 alpine:3.21 sh -c 'echo "started"; sleep 12; exit 7'
```

Lệnh trên tạo một container chạy nền, in `started`, chạy trong khoảng 12 giây rồi thoát `7`. Khi chính sách có hiệu lực, Docker có thể thử khởi động lại tối đa **hai lần** sau các lần thoát không thành công. Kết quả thường là một lượt chạy ban đầu và tối đa hai lượt thử lại. Thời điểm quan sát khác nhau có thể thấy container đang running, restarting hoặc exited.

### Bước 3 — Kiểm tra sau khi các lượt chạy diễn ra

```bash
docker ps -a --filter name=rp-fail-007
docker inspect --format '{{json .HostConfig.RestartPolicy}}' rp-fail-007
docker inspect --format 'RestartCount={{.RestartCount}} Status={{.State.Status}} ExitCode={{.State.ExitCode}}' rp-fail-007
docker logs rp-fail-007
```

Giải thích:

- `RestartPolicy` cho biết chính sách cấu hình có thực sự là `on-failure` và giới hạn số lần thử lại hay không.
- `RestartCount` giúp theo dõi số lần container đã được Docker khởi động lại.
- `State.Status` và `ExitCode` phản ánh trạng thái tại thời điểm inspect; chưa hoàn tất các lượt chạy sẽ cho kết quả khác.
- Log `started` có thể xuất hiện nhiều lần vì ứng dụng được chạy lại **từ đầu**. Docker không sửa mã lỗi 7 hoặc tự thay nội dung lệnh shell.

Không cần chạy lệnh liên tục trong vòng lặp dày để kiểm tra; có thể đọc lại sau khi các lượt chạy hoàn thành.

### Bước 4 — Dọn dẹp

```bash
docker rm -f rp-fail-007
```

Lệnh này xóa container thử nghiệm kể cả khi nó còn đang chạy hoặc restart. Không dùng `docker system prune` chỉ để dọn một container cụ thể.

### Bước 5 — Dự đoán các trường hợp đối chiếu

- Nếu thay `exit 7` bằng `exit 0`, `on-failure` **không** tự retry vì đây là kết thúc thành công.
- Nếu trong container có ứng dụng HTTP trả 500 nhưng tiến trình không thoát, `on-failure` **không** tự retry.
- Nếu thay bằng `restart: always` cho một job tự kết thúc mã 0, container có thể bị chạy lại liên tục sau khi Docker áp dụng chính sách, vì thế không phù hợp với nhiều tác vụ hoàn tất một lần.
- Nếu tiến trình thoát ngay trong vài mili giây, có thể gặp cơ chế khởi động thành công tối thiểu của Docker; không kết luận sai từ kết quả thí nghiệm đó.

## 9. Xử lý lỗi tại tầng ứng dụng

### 9.1 Retry phải theo đơn vị thao tác

Khi ứng dụng gọi database, HTTP API hoặc message broker, một lỗi tạm thời có thể cần **retry chính request** thay vì restart cả process. Retry thường cần:

1. **Phân loại lỗi:** chỉ retry lỗi tạm thời, ví dụ timeout hoặc trạng thái quá tải có tín hiệu rõ ràng; không retry vô hạn lỗi xác thực hoặc dữ liệu không hợp lệ.
2. **Deadline/timeout:** giới hạn thời gian tổng của yêu cầu; nếu không, request có thể kẹt kéo dài.
3. **Backoff và jitter:** tăng thời gian chờ giữa các lần thử và bổ sung ngẫu nhiên để tránh nhiều instance đồng loạt gửi lại.
4. **Giới hạn lần thử và ngân sách retry:** tránh khuếch đại tải tới dependency đang gặp sự cố.
5. **Idempotency:** chống tạo tác dụng phụ lặp khi request thực sự đã thành công nhưng phản hồi bị mất.
6. **Quan sát:** ghi log có cấu trúc, metric lỗi/retry và trace; phát cảnh báo nếu tỷ lệ lỗi hoặc độ trễ vượt ngưỡng.

Mã giả minh họa:

```text
deadline = now() + 3 seconds

for attempt in 1..3:
    try:
        return call_dependency(timeout = remaining(deadline))
    catch error:
        if not transient(error) or attempt == 3 or expired(deadline):
            raise error
        sleep(exponential_backoff_with_jitter(attempt, within_deadline))

raise last_error
```

Đây là ý tưởng, không phải đoạn mã triển khai sẵn. Khi áp dụng phải tính tới timeout cụ thể, cancellation, idempotency và đặc tính API được gọi. Nếu mỗi request đều retry nhiều lần trong khi container cũng restart liên tục, hệ thống có thể càng quá tải.

### 9.2 Circuit breaker, health và readiness

**Circuit breaker** ngăn gửi tiếp các request tới dependency đang lỗi trong một khoảng thời gian, có cơ chế thử phục hồi có kiểm soát. **Health/readiness** phản ánh khả năng phục vụ hiện tại để hệ thống giám sát hoặc điều phối quyết định tuyến lưu lượng. Chúng có mục đích riêng và không bị thay thế bởi restart policy.

Ứng dụng có thể chọn tiếp tục chạy khi một dependency tạm lỗi và trả mã thích hợp, hoặc chủ động thoát khi không thể vận hành an toàn. Quyết định này phụ thuộc ngữ nghĩa nghiệp vụ, tác động tới trạng thái và mô hình điều phối, không nên mặc định lỗi kết nối nào cũng phải làm PID 1 thoát.

### 9.3 Xử lý dữ liệu khi restart

Restart container **không khôi phục** request đang xử lý hoặc dữ liệu chỉ nằm trong RAM. Nếu dùng message queue, worker cần xác nhận message sau khi hoàn thành nghiệp vụ và chuẩn bị cho trường hợp message được phát lại. Với giao dịch ghi DB, nên dùng transaction, khóa định danh idempotency hoặc mô hình outbox/inbox tùy hệ thống.

Dữ liệu cần tồn tại qua việc tạo lại container nên lưu trên volume, database hoặc dịch vụ lưu trữ phù hợp. Volume vẫn cần backup và kiểm tra phục hồi; restart policy không thay thế bảo vệ dữ liệu.

### 9.4 Graceful shutdown hỗ trợ triển khai an toàn

Khi nhận `SIGTERM`, ứng dụng nên chuyển trạng thái không sẵn sàng, ngừng nhận request mới, kết thúc các request/tác vụ đang xử lý trong thời hạn, đóng connection pool và giải phóng tài nguyên. Cấu hình `stop_grace_period` trong Compose hoặc thời gian chờ của lệnh dừng phải phù hợp đặc tính workload.

Nếu ứng dụng bắt tín hiệu nhưng không thoát, Docker có thể phải cưỡng bức dừng. Nếu ứng dụng thoát mã khác 0 sau khi gặp lỗi nghiệp vụ có thể phục hồi, restart policy có thể che lấp nguyên nhân bằng việc khởi động lại toàn bộ service; nên quyết định có chủ ý.

## 10. Chẩn đoán hiện tượng restart liên tục

Một container thường xuyên chuyển giữa `restarting` và `running` chưa chứng minh restart policy sai. Nó có thể đang phản ứng đúng với ứng dụng lỗi. Cần kiểm tra theo trình tự:

```bash
docker ps -a
docker inspect --format '{{json .HostConfig.RestartPolicy}}' my-service
docker inspect --format 'RestartCount={{.RestartCount}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} Error={{.State.Error}}' my-service
docker logs --tail 100 my-service
docker stats --no-stream my-service
```

Giải thích:

- **`docker ps -a`:** thấy trạng thái container kể cả khi không chạy.
- **RestartPolicy:** kiểm tra cấu hình chính sách đúng như kỳ vọng.
- **RestartCount:** nhìn số lần đã restart; đối chiếu với lịch sử sự cố.
- **OOMKilled và ExitCode:** tìm dấu hiệu bị kill do tài nguyên, phân biệt khả năng OOM với SIGKILL vì lý do khác.
- **`docker logs`:** tìm lỗi trước khi PID 1 thoát; log ứng dụng có thể đã được gửi đến hệ thống log khác tùy logging driver.
- **`docker stats`:** cung cấp mẫu tài nguyên hiện tại, không thay thế lịch sử metric khi sự cố đã qua.

| Hiện tượng | Khả năng cần kiểm tra | Giải pháp ở đúng tầng |
| --- | --- | --- |
| Container liên tục exit 1 vì thiếu biến cấu hình | ENV/secret hoặc tham số khởi chạy sai | Sửa cấu hình tạo container, tái triển khai; restart policy không thể thêm biến còn thiếu |
| Exit code 137, có `OOMKilled=true` | Vượt giới hạn bộ nhớ hoặc vấn đề sử dụng bộ nhớ | Xem heap, memory limit, memory leak, tải thực tế |
| Container `unhealthy` nhưng `running` | Healthcheck thất bại hoặc ứng dụng không sẵn sàng | Kiểm tra health log, dependency, alerting; cần cơ chế điều phối nếu muốn tự thay thế |
| HTTP 500 tăng nhưng restart count = 0 | Lỗi request không làm PID 1 thoát | Tracing, log, retry có giới hạn, xử lý lỗi SQL/API |
| Job chạy xong mã 0 nhưng lại chạy tiếp | `always`/`unless-stopped` dùng cho one-shot job | Đổi policy hoặc dùng scheduler/job runner phù hợp |
| Container không tự bật lại sau `docker stop` | Dừng thủ công được tôn trọng, nhất là `unless-stopped` | Kiểm tra ý định vận hành và policy, dùng `docker start` khi phù hợp |
| Kết nối DB tạm mất làm hàng loạt instance restart | Ứng dụng quyết định thoát thay vì tự reconnect | Backoff, reconnect và readiness; giới hạn số lần thử |
| Restart xong mất trạng thái phiên hoặc tác vụ đang xử lý | Dữ liệu chỉ ở RAM hoặc writable layer, thiếu durability | External session store, queue, DB, volume và cơ chế phục hồi |
| `docker restart` nhưng app vẫn dùng ENV cũ | Container không được tạo lại | Tạo lại container với cấu hình runtime mới; cập nhật nguồn Compose |
| Không truy cập được app dù process chạy | Lỗi routing, publish port, DNS hoặc app lắng nghe sai interface | Kiểm tra Docker network, cổng và cấu hình ứng dụng |

Không vội dùng `docker rm -f`, `docker system prune` hoặc xóa volume để “sửa restart loop”. Những lệnh đó có thể phá dữ liệu và bằng chứng cần cho điều tra. Trong môi trường có nhiều service, cần so sánh thời điểm lỗi, thay đổi image/config và tác động của dependency.

## 11. Lựa chọn chính sách gắn với thiết kế vận hành

### 11.1 Quy trình chọn

1. **Workload là dịch vụ dài hạn hay job hữu hạn?** Nếu là job hoàn thành và kết thúc mã 0, không muốn nó tự chạy lại vô hạn.
2. **Lỗi nào nên làm cả tiến trình thoát?** Chỉ các lỗi mà ứng dụng không thể tiếp tục an toàn; các lỗi request thông thường thường xử lý trong ứng dụng.
3. **Chạy lại có an toàn không?** Kiểm tra idempotency, checkpoint, transaction và tác dụng phụ.
4. **Có cần tôn trọng stop thủ công qua lần restart daemon?** Xem khác biệt `always` với `unless-stopped`.
5. **Ứng dụng có kiểm tra health/readiness, giám sát và giới hạn tài nguyên chưa?** Restart policy là một lớp phục hồi, không phải hệ thống tự chữa lỗi hoàn chỉnh.
6. **Ai chịu trách nhiệm điều phối?** Docker Engine standalone, Compose, Swarm hay nền tảng khác có các cơ chế lifecycle và phục hồi khác nhau; tránh để nhiều lớp điều phối xung đột.

### 11.2 Một tình huống triển khai thực tế

Giả sử API đặt hàng chạy từ image được build bằng Dockerfile và phát hành qua registry; hệ thống sử dụng Compose để chạy API cùng database, có volume chứa dữ liệu và network riêng. Có ba lỗi khác nhau:

- **API panic và PID 1 thoát:** restart policy có thể khởi động lại container, nhưng cần kiểm tra stack trace và nguyên nhân; khi lặp lại liên tục phải coi đây là sự cố.
- **Database không trả lời trong vài giây:** API có thể retry với deadline/backoff và trả lỗi tạm thời; restart toàn bộ API cho mỗi lần timeout thường không có lợi.
- **API còn chạy nhưng readiness thất bại lâu dài:** healthcheck giúp phát hiện tình trạng; Docker Engine standalone không tự sửa chỉ vì nhãn unhealthy. Cần quy trình cảnh báo hoặc hệ thống điều phối phù hợp.

Đồng thời, nếu API bị OOM do memory leak, tăng `--restart` không loại bỏ sự rò rỉ. Cần đo đạc, sửa chương trình và đặt giới hạn tài nguyên hợp lý. Nếu API xử lý thanh toán, phải thiết kế idempotency trước khi cho phép tự chạy lại các tác vụ.

## 12. Câu hỏi tự kiểm tra

1. **Container trả HTTP 500 nhưng PID 1 vẫn chạy. `restart: always` có tự restart không?** Không. Docker Engine restart policy không quan sát mã HTTP của từng request.
2. **Container được đánh dấu `unhealthy`. Docker Engine độc lập có tự restart vì nhãn này không?** Không. Healthcheck và restart policy có vai trò riêng.
3. **Chính sách nào chỉ thử lại khi tiến trình thoát khác 0?** `on-failure`, có thể thêm giới hạn `:N`.
4. **Khác biệt chính giữa `always` và `unless-stopped` sau dừng thủ công rồi daemon khởi động lại là gì?** `always` có thể làm container chạy lại; `unless-stopped` giữ trạng thái dừng thủ công.
5. **Vì sao `on-failure:3` không phải cách phù hợp để retry một request HTTP?** Nó khởi động lại cả container sau khi tiến trình thoát không thành công, không retry có kiểm soát ở mức request.
6. **Exit code 137 có chắc chắn là OOM không?** Không. Xem `State.OOMKilled` và bằng chứng khác vì SIGKILL có nhiều nguyên nhân.
7. **`docker restart` có cập nhật giá trị `-e`/`environment` mới không?** Không. Phải tạo lại container để nhận các giá trị runtime đã thay đổi.
8. **Vì sao job đã hoàn thành mã 0 có thể bị lặp với `always`?** Vì chính sách này không chỉ áp dụng cho kết thúc thất bại; nó có thể chạy lại cả sau kết thúc thành công.
9. **Ứng dụng nên làm gì khi mất kết nối tạm thời tới dependency?** Phân loại lỗi, đặt timeout/deadline, retry có giới hạn với backoff/jitter, đánh dấu readiness, quan sát và xử lý an toàn đối với tác dụng phụ.
10. **Restart policy có bảo đảm không mất đơn hàng đang xử lý không?** Không. Cần transaction, idempotency, queue và cơ chế lưu trạng thái bền vững.

**Ghi nhớ:** Docker restart policy xử lý **container đã kết thúc có nên được khởi động lại hay không**. Nó không đảm bảo **tiến trình đang chạy là khỏe**, không sửa **lỗi nghiệp vụ** và không phục hồi **trạng thái đã mất**. Hệ thống ổn định cần phối hợp restart policy thích hợp với xử lý lỗi trong ứng dụng, quan sát, healthcheck, graceful shutdown, bảo vệ dữ liệu và cơ chế điều phối phù hợp.

