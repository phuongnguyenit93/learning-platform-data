# Dừng, khởi động lại và kết thúc cưỡng bức container

Một container có thể đang phục vụ lưu lượng, đang tạm dừng, đã kết thúc hoặc đang được Docker khởi động lại theo chính sách. Khi cần bảo trì, phát hành phiên bản mới hoặc xử lý sự cố, việc chọn đúng thao tác **dừng (`stop`), chạy lại (`start`/`restart`) hay kết thúc cưỡng bức (`kill`)** quyết định ứng dụng có kịp đóng kết nối, hoàn tất công việc và lưu dữ liệu hay không.

Bài học thuộc chương **Vòng đời container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nó nối kiến thức về Docker Engine, image, container, network và volume với kỹ năng triển khai an toàn, kiểm soát tài nguyên, quan sát hệ thống và khắc phục lỗi. Trọng tâm là vòng đời **container do Docker Engine quản lý**, nhất là Linux container; các tín hiệu hệ điều hành và timeout có thể khác trên Windows containers hoặc runtime khác.

## 1. Hiểu đúng trạng thái và vòng đời container

**Image** là khuôn mẫu dùng để tạo container. **Container** là thực thể có ID, cấu hình chạy, lớp filesystem ghi được, các mount, network và trạng thái. Docker tạo container khi `docker create` hoặc `docker run` được gọi; dừng một container không đồng nghĩa xóa đối tượng container đó.

Các trạng thái thường thấy khi kiểm tra bằng `docker ps -a` và `docker inspect` gồm:

| Trạng thái | Ý nghĩa thường gặp | Hướng xử lý |
| --- | --- | --- |
| `created` | Container đã được tạo nhưng tiến trình chính chưa chạy | Dùng `docker start` để chạy |
| `running` | Tiến trình chính của container đang chạy | Quan sát, `stop`, `restart` hoặc gửi signal nếu cần |
| `paused` | Tiến trình đang bị tạm đóng băng bằng cơ chế runtime/cgroup | Dùng `docker unpause` trước khi tiếp tục xử lý thông thường |
| `restarting` | Docker đang thực hiện việc khởi động lại theo cơ chế quản lý của nó | Kiểm tra exit code, log và restart policy |
| `exited` | Tiến trình chính đã kết thúc và container hiện không chạy | Xem lý do, `start` lại hoặc `rm` nếu không cần |
| `dead` | Trạng thái lỗi còn tồn đọng khiến Docker chưa dọn dẹp hoàn chỉnh | Điều tra daemon/runtime và thử quy trình khôi phục phù hợp |

Trạng thái `running` chỉ nói tiến trình chính còn hoạt động; nó **không đảm bảo ứng dụng khỏe mạnh**. Nếu có healthcheck, trường `State.Health.Status` (ví dụ `healthy`, `unhealthy`, `starting`) thể hiện lớp trạng thái khác và không tự động quyết định vòng đời container trong Docker Engine độc lập.

```mermaid
stateDiagram-v2
    [*] --> Created: docker create
    Created --> Running: docker start
    Running --> Exited: stop / kill / process exit
    Exited --> Running: docker start
    Running --> Running: docker restart\n(dừng rồi chạy cùng container)
    Running --> Paused: docker pause
    Paused --> Running: docker unpause
    Exited --> [*]: docker rm
```

Sơ đồ khái quát các chuyển trạng thái chính; `docker run` là thao tác tạo rồi chạy, còn `docker restart` có thể khởi động cả container đã dừng. Docker cũng có các trạng thái chuyển tiếp và lỗi không thể hiện hết trên sơ đồ.

### Những lệnh dễ nhầm

| Lệnh | Tác dụng | Có xóa container? | Có tạo container mới? |
| --- | --- | --- | --- |
| `docker create IMAGE` | Tạo container chưa chạy | Không | Có |
| `docker run IMAGE` | Tạo và khởi động container mới | Không (trừ khi thêm `--rm` sau khi kết thúc) | Có |
| `docker stop CONTAINER` | Yêu cầu dừng có thời gian chờ | Không | Không |
| `docker start CONTAINER` | Chạy container đã có và đang dừng | Không | Không |
| `docker restart CONTAINER` | Dừng và chạy lại container hiện có; cũng có thể start container đang dừng | Không | Không |
| `docker kill CONTAINER` | Gửi signal đến tiến trình chính; mặc định là `SIGKILL` trên Linux | Không | Không |
| `docker pause CONTAINER` | Đóng băng tiến trình khi container đang chạy | Không | Không |
| `docker rm CONTAINER` | Xóa đối tượng container đã dừng | Có | Không |
| `docker rm -f CONTAINER` | Buộc kết thúc container đang chạy và xóa | Có | Không |

Điểm cốt lõi: **`restart` không phải `recreate`**. Khởi động lại cùng container giữ ID và phần lớn cấu hình đã được gán khi tạo. Nếu build lại image hoặc đổi cấu hình chạy, cần xem xét tạo lại container theo quy trình phát hành.

## 2. `docker stop`: dừng có thời gian để ứng dụng dọn dẹp

Ví dụ:

```bash
docker stop my-api
```

Trong Docker Engine dành cho Linux, luồng dừng thông thường:

1. Docker gửi **stop signal** đến tiến trình chính của container (PID 1 trong PID namespace riêng). Mặc định thường là `SIGTERM`; tín hiệu này có thể được thay đổi qua `STOPSIGNAL` trong Dockerfile hoặc `--stop-signal` khi tạo container.
2. Docker chờ tối đa khoảng thời gian cho phép để ứng dụng tự kết thúc.
3. Nếu tiến trình chính vẫn chưa thoát sau khi hết hạn, Docker thực hiện kết thúc cưỡng bức, thường bằng `SIGKILL` trên Linux.
4. Container chuyển sang trạng thái kết thúc; Docker ghi nhận exit code và thông tin trạng thái.

```mermaid
sequenceDiagram
    participant Operator as Người vận hành
    participant Engine as Docker Engine
    participant App as Tiến trình chính (PID 1)
    Operator->>Engine: docker stop my-api
    Engine->>App: Stop signal (thường SIGTERM)
    alt Ứng dụng dọn dẹp và thoát kịp thời
        App-->>Engine: Exit code
        Engine-->>Operator: Container đã dừng
    else Hết thời gian chờ
        Engine->>App: Buộc kết thúc (thường SIGKILL)
        Engine-->>Operator: Container đã dừng cưỡng bức
    end
```

Thời gian chờ mặc định của `docker stop` phụ thuộc nền tảng và cấu hình. Trên Linux thường là **10 giây**; Windows containers có thể có mặc định khác, thường **30 giây**. Nên đặt timeout rõ khi thời gian dọn dẹp có ý nghĩa với hệ thống.

```bash
# Cho ứng dụng tối đa 30 giây để đóng công việc
docker stop --timeout 30 my-api

# Cách viết ngắn tương đương
docker stop -t 30 my-api
```

`--timeout` là **thời gian chờ trước khi dùng cơ chế cưỡng bức**, không phải hẹn giờ để container chỉ dừng sau đủ 30 giây. Nếu tiến trình thoát trong 1 giây, lệnh sẽ hoàn tất sớm. Ở Docker CLI hỗ trợ, giá trị `-1` có thể dùng để chờ vô hạn, nhưng có nguy cơ khiến thao tác bị treo nếu ứng dụng không bao giờ thoát.

Với ứng dụng HTTP, một quá trình dừng êm thường gồm: ngừng nhận request mới, cho request đang xử lý thời gian hoàn tất, đóng listener, ngừng worker, flush buffer/log cần thiết và giải phóng kết nối. Các thao tác này **phải được ứng dụng triển khai**; Docker chỉ gửi signal và chờ.

### Tín hiệu dừng có thể tùy chỉnh

Dockerfile có thể khai báo:

```dockerfile
STOPSIGNAL SIGTERM
```

Khi tạo container, có thể chọn signal khác nếu ứng dụng thật sự thiết kế để xử lý:

```bash
docker run -d \
  --name my-api \
  --stop-signal SIGINT \
  --stop-timeout 25 \
  my-api-image:1.0
```

`--stop-signal` và `--stop-timeout` là cấu hình gắn với container khi tạo. Cần xác minh signal ứng dụng hỗ trợ; dùng một tên signal bất kỳ không làm ứng dụng tự biết cách shutdown êm.

### Vì sao PID 1 đặc biệt quan trọng?

Trong container Linux thông dụng có PID namespace riêng, Docker gửi stop signal đến **tiến trình chính**, thường mang PID 1 bên trong container. Nếu Dockerfile dùng **exec form**:

```dockerfile
CMD ["node", "server.js"]
```

thì tiến trình Node.js thường là tiến trình chính và nhận signal trực tiếp. Với **shell form**:

```dockerfile
CMD node server.js
```

Docker có thể khởi chạy `/bin/sh -c ...` làm tiến trình chính; shell không phải lúc nào cũng chuyển tiếp signal đến tiến trình con. Vì vậy, việc nhận `SIGTERM` và dọn dẹp có thể không diễn ra như mong đợi.

Nếu cần script khởi động, một cách thường gặp là dùng `exec` để shell nhường vị trí cho tiến trình ứng dụng:

```sh
#!/bin/sh
set -e

# Chuẩn bị cấu hình hoặc dữ liệu cần thiết...
exec node server.js
```

Những ứng dụng tự tạo nhiều tiến trình con còn cần xử lý reaping/zombie và chuyển tiếp tín hiệu. Với trường hợp phù hợp, `docker run --init` bổ sung một tiến trình init nhỏ để hỗ trợ chuyển tiếp tín hiệu và thu gom tiến trình con.

## 3. `docker start` và `docker restart`: chạy lại cùng container

**`docker start`** dùng khi container đã tồn tại và đang ở trạng thái có thể khởi động:

```bash
docker start my-api

# Xem các container đang chạy và đã dừng
docker ps -a
```

Lệnh này dùng lại **ID container, cấu hình khởi tạo, mount, cổng và lớp ghi** hiện có. Tiến trình mới bắt đầu theo `ENTRYPOINT`/`CMD` đã gắn với container khi tạo. Một volume được mount vẫn có vòng đời riêng; dữ liệu trên volume thường còn sau khi container dừng.

**`docker restart`** có thể được dùng để làm mới tiến trình ứng dụng, ví dụ sau khi dịch vụ rơi vào trạng thái không đáp ứng hoặc khi cần đóng và mở lại kết nối:

```bash
docker restart my-api

# Đặt thời gian chờ cho giai đoạn dừng
docker restart --timeout 25 my-api
```

Với container đang chạy, Docker thực hiện dừng rồi khởi động lại **chính container đó**; không phải tạo ID mới. Với container đã dừng, Docker có thể khởi động nó. Lệnh chỉ đảm bảo thao tác của Docker hoàn tất theo điều kiện của Engine, **không chứng minh API đã sẵn sàng nhận traffic**. Cần kiểm tra log, healthcheck hoặc endpoint readiness theo đặc tính ứng dụng.

### Restart không cập nhật image hay cấu hình mới

Giả sử `my-api` được tạo từ image `my-api-image:1.0`. Sau đó CI build image mới và gắn lại cùng tag `my-api-image:1.0`. Lệnh:

```bash
docker restart my-api
```

vẫn khởi động container cũ với nội dung image đã dùng khi tạo container đó, cùng cấu hình khi tạo. Docker **không tự thay thế filesystem và metadata của container theo tag vừa đổi**.

Để dùng image/bản cấu hình mới, cần **tạo container mới** theo chiến lược triển khai phù hợp; trong Compose có thể dùng `docker compose up -d --build` và kiểm tra thay đổi đã khiến service được tạo lại hay chưa, hoặc yêu cầu tạo lại với `--force-recreate` khi có lý do. Trước khi thay container có trạng thái, phải bảo đảm dữ liệu quan trọng nằm ở volume hoặc kho lưu trữ bên ngoài.

### Start/restart và dữ liệu

| Loại dữ liệu/cấu hình | Sau `docker stop` + `docker start` hoặc `docker restart` | Sau khi xóa container và tạo container mới |
| --- | --- | --- |
| **Lớp ghi của container** | Thường được giữ vì cùng container | Mất khi container cũ bị xóa |
| **Named volume** | Còn và tiếp tục dùng nếu vẫn mount | Thường còn nếu không xóa volume; phải mount lại đúng volume |
| **Bind mount** | Dữ liệu ở host vẫn hiện diện, phụ thuộc quyền và đường dẫn | Dữ liệu host vẫn còn, nếu không bị thao tác khác xóa |
| **Port, env, mount, giới hạn thiết lập khi tạo** | Giữ cấu hình container cũ | Có thể thay đổi ở container mới |
| **Image dùng khi tạo** | Giữ image/lớp cơ sở gắn với container cũ | Container mới dùng image được chọn tại thời điểm tạo |

Không nhầm dữ liệu còn trên lớp ghi của **container cũ** với tính bền vững mong muốn cho production. Dữ liệu cần khôi phục, backup và di chuyển giữa phiên bản nên sử dụng lưu trữ được thiết kế rõ ràng.

## 4. `docker kill`: gửi signal và kết thúc cưỡng bức

Trong Linux container:

```bash
docker kill my-api
```

Docker gửi **`SIGKILL` mặc định** đến tiến trình chính. Kernel không cho ứng dụng bắt, bỏ qua hay trì hoãn `SIGKILL`, nên ứng dụng thường không kịp hoàn tất thao tác dọn dẹp như khi nhận `SIGTERM`.

Lệnh `docker kill` thực chất có nghĩa **gửi một signal**, không phải mọi cách gọi đều là cưỡng bức ngay lập tức. Ví dụ:

```bash
# Gửi SIGTERM bằng docker kill; ứng dụng có thể bắt và xử lý
docker kill --signal SIGTERM my-api

# Yêu cầu kết thúc ngay trên Linux
docker kill --signal SIGKILL my-api
```

Nếu gửi `SIGTERM` qua `docker kill`, Docker không tự thực hiện cùng một cơ chế **chờ rồi SIGKILL** như `docker stop`; lệnh gửi signal và tiến trình xử lý theo thiết kế của ứng dụng. Vì vậy, `docker stop` thường thích hợp hơn khi mục đích là dừng có giới hạn thời gian.

**Nên dùng `docker kill` khi nào?** Khi tiến trình không phản hồi với stop signal, bị kẹt và yêu cầu khôi phục nhanh, hoặc khi quy trình xử lý sự cố đã xác nhận phải kết thúc ngay. Trước đó nên lưu log, kiểm tra tiến trình, kết nối và rủi ro mất công việc đang thực thi nếu tình hình cho phép.

### `docker rm -f` khác `docker kill`

```bash
docker kill my-api
```

Kết thúc tiến trình; **đối tượng container thường vẫn tồn tại** để xem log, trạng thái và có thể `start` lại.

```bash
docker rm -f my-api
```

Buộc kết thúc container nếu đang chạy **và xóa đối tượng container**. Hành động này có thể làm mất lớp ghi của container; vì thế không dùng như cách thử đầu tiên nếu cần chẩn đoán hoặc bảo toàn dữ liệu. Named volume không mặc định bị xóa bởi `docker rm -f`; các tùy chọn xóa volume có hệ quả khác và cần kiểm tra riêng.

Nếu container đã dừng và không còn cần thiết:

```bash
docker rm my-api
```

Lệnh này xóa container cũ. Việc xóa không phải phần bắt buộc của thao tác dừng.

## 5. Chọn thao tác theo tình huống

| Tình huống | Thao tác khuyến nghị | Giải thích |
| --- | --- | --- |
| Bảo trì có kế hoạch, cần hoàn tất request | `docker stop --timeout N` | Cho tiến trình thời gian shutdown êm |
| Container đã dừng, muốn chạy lại cấu hình cũ | `docker start` | Dùng cùng container |
| Cần làm mới tiến trình nhưng không đổi image/config | `docker restart --timeout N` | Dừng rồi chạy lại cùng container |
| Tiến trình không phản hồi và cần dừng ngay | `docker kill` sau khi đánh giá ảnh hưởng | Gửi `SIGKILL` mặc định; không chờ dọn dẹp |
| Muốn đóng băng tạm thời mà không cho ứng dụng thoát | `docker pause` / `docker unpause` | Khác với dừng; không chạy lại tiến trình từ đầu |
| Vừa phát hành image/config mới | Triển khai **container mới** | `restart` không thay image hay metadata của container cũ |
| Container đã dừng, cần xóa đối tượng | `docker rm` | Giải phóng container, lưu ý lớp ghi |
| Cần ép xóa cả container đang chạy | `docker rm -f` với quyết định có chủ đích | Buộc dừng và xóa; khó điều tra hiện trạng sau đó |

Đối với hệ thống phục vụ người dùng, còn phải xét **traffic**: một `docker stop` thành công không có nghĩa load balancer đã ngừng chuyển request mới. Cần quy trình readiness, drain connection, thời gian chờ request và khả năng phục hồi ở client phù hợp.

## 6. Đọc bằng chứng: trạng thái, exit code, log và thời gian

### 6.1. Xem trạng thái

```bash
# Container đang chạy
docker ps

# Bao gồm container đã dừng
docker ps -a

# Chỉ xem container có tên xác định
docker ps -a --filter "name=^/my-api$"

# Xem thông tin trạng thái ở dạng có cấu trúc
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' \
  my-api
```

Trong định dạng Go template, `ExitCode` cho biết mã kết thúc được Docker ghi nhận, `OOMKilled` là dấu hiệu Engine ghi nhận sự kiện bị OOM kill, `StartedAt` và `FinishedAt` giúp xác định thời điểm. Với container đang chạy, exit code có thể chưa phản ánh lần kết thúc cuối vì tiến trình chưa kết thúc.

### 6.2. Đọc log và sự kiện

```bash
# Log của container vẫn có thể xem khi container đã dừng, nếu logging driver hỗ trợ
docker logs --timestamps --tail 100 my-api

# Theo dõi sự kiện liên quan đến container trong một terminal khác
docker events --filter "container=my-api"
```

Docker logs giúp xác định ứng dụng có in thông báo `SIGTERM`, thực hiện cleanup, đóng listener hoặc gặp lỗi khi shutdown hay không. `docker events` có thể hỗ trợ theo dõi stop, die, restart và các thay đổi trạng thái; nó chủ yếu quan sát các sự kiện phát sinh trong khi bạn đang theo dõi, không thay thế một hệ thống lưu trữ audit dài hạn.

### 6.3. Diễn giải exit code đúng mức

| Giá trị thường gặp | Ý nghĩa gợi ý trên Linux | Cần xác minh |
| --- | --- | --- |
| `0` | Tiến trình kết thúc thành công theo quy ước của ứng dụng | Có thực sự hoàn tất công việc cần thiết hay không |
| `1` hoặc mã khác 0 | Tiến trình tự thoát vì lỗi hoặc trả mã không thành công | Log ứng dụng và quy ước exit code riêng |
| `137` (`128+9`) | Thường liên quan tiến trình bị kết thúc bởi `SIGKILL` | Bị `docker kill`, hết hạn `stop`, OOM hay sự kiện khác? |
| `143` (`128+15`) | Thường liên quan `SIGTERM` | Ứng dụng có bắt signal và tự chọn mã thoát khác không? |

`137` **không đủ để kết luận container bị OOM**. Kiểm tra `.State.OOMKilled`, cgroup memory events, log kernel và quan sát tài nguyên theo quyền truy cập. Ngược lại, một ứng dụng có handler `SIGTERM` có thể chủ động thoát mã `0`; do đó mã thoát không tự chứng minh cách dừng.

Khi container bị restart liên tục, xem thêm `RestartCount`, `State.Error`, `State.OOMKilled`, log và tài nguyên:

```bash
docker inspect --format \
  'restarts={{.RestartCount}} error={{.State.Error}} oom={{.State.OOMKilled}}' \
  my-api

docker stats --no-stream my-api
```

Kết quả `docker stats` thể hiện tài nguyên ở thời điểm lấy mẫu, không tự chứng minh mức tiêu thụ tại thời điểm lỗi trước đó.

## 7. Thực hành: nhận `SIGTERM`, dừng êm và ép kết thúc

Phần này tạo **một container thử nghiệm** có chương trình Python nhỏ biết xử lý signal. Bạn có thể chạy trên Docker Engine hỗ trợ Linux containers, từ terminal có quyền dùng Docker. Các bước chỉ thao tác với container do bài tập tạo ra; không dùng tên này nếu đã có container quan trọng cùng tên.

### 7.1. Chuẩn bị mã ứng dụng

Tạo một thư mục riêng, bên trong có file `app.py`:

```python
import signal
import time

stopping = False


def request_shutdown(signum, frame):
    global stopping
    print(f"Nhận signal {signum}; bắt đầu dừng êm", flush=True)
    stopping = True


signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

print("Ứng dụng đang chạy; chờ tín hiệu", flush=True)

while not stopping:
    time.sleep(0.2)

# Tượng trưng cho đóng kết nối, flush buffer hoặc hoàn tất công việc.
print("Đang dọn dẹp...", flush=True)
time.sleep(2)
print("Đã hoàn tất dọn dẹp; thoát mã 0", flush=True)
```

Chương trình nhận `SIGTERM` hoặc `SIGINT` bằng handler, chờ tối đa vài nhịp vòng lặp rồi thực hiện bước cleanup mẫu trong 2 giây. Đây là ví dụ minh họa; ứng dụng thật phải quản lý request, giao dịch và thời hạn shutdown của riêng nó.

Tạo `Dockerfile` trong cùng thư mục:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

# Exec form để Python là tiến trình chính và nhận signal trực tiếp.
CMD ["python", "-u", "/app/app.py"]
```

### 7.2. Build và chạy container

```bash
docker build -t lifecycle-demo:1 .

docker run -d \
  --name lifecycle-demo \
  --stop-timeout 5 \
  lifecycle-demo:1

docker ps --filter "name=^/lifecycle-demo$"
docker logs lifecycle-demo
```

Với ứng dụng này, `--stop-timeout 5` đủ lớn hơn thời gian cleanup giả định khoảng 2 giây. Bạn sẽ thấy log “Ứng dụng đang chạy; chờ tín hiệu”.

### 7.3. Dừng êm và xác nhận trạng thái

```bash
docker stop --timeout 5 lifecycle-demo

docker logs lifecycle-demo

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  lifecycle-demo
```

Kết quả mong đợi là log “Nhận signal 15”, “Đang dọn dẹp...” rồi “Đã hoàn tất dọn dẹp; thoát mã 0”; trạng thái `exited` với exit code `0`. Cách diễn giải dựa trên Linux và chương trình thử nghiệm này; không phải mọi ứng dụng đều thoát mã `0` sau `SIGTERM`.

### 7.4. Khởi động lại cùng container

```bash
docker start lifecycle-demo

docker inspect --format \
  'id={{.Id}} status={{.State.Status}}' lifecycle-demo

docker restart --timeout 5 lifecycle-demo

docker logs --tail 15 lifecycle-demo
```

`docker start` làm chương trình Python chạy lại trong container cũ. `docker restart` dừng tiến trình bằng signal và sau đó chạy tiến trình mới **trong cùng đối tượng container**. Log có thể chứa nhiều lần “Ứng dụng đang chạy” và “Đang dọn dẹp” từ các lần chạy trước.

### 7.5. So sánh với kết thúc cưỡng bức

```bash
docker kill --signal SIGKILL lifecycle-demo

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  lifecycle-demo

docker logs --tail 20 lifecycle-demo
```

Sau `SIGKILL`, chương trình thường **không in các dòng cleanup cho lần chạy vừa bị kill** vì không nhận cơ hội xử lý signal. Trên Linux, exit code thường là `137`, `OOMKilled` thường là `false` nếu thao tác do bạn gọi chứ không phải kernel OOM.

Cần lưu ý log chứa lịch sử: dòng cleanup của lần `restart` trước có thể vẫn còn. Hãy đối chiếu thời điểm/từng lần bắt đầu để tránh hiểu nhầm rằng `SIGKILL` đã cho chương trình dọn dẹp.

### 7.6. Dọn dẹp đúng tài nguyên thử nghiệm

```bash
# Container đã dừng; xóa đối tượng container
docker rm lifecycle-demo

# Image thử nghiệm có thể xóa khi không còn cần
docker image rm lifecycle-demo:1
```

Nếu container chưa dừng vì một lệnh trước thất bại, kiểm tra bằng `docker ps -a` và xử lý đúng container thử nghiệm. Không áp dụng thao tác cưỡng bức lên container khác của hệ thống.

## 8. Graceful shutdown và giới hạn thời gian trong triển khai

Một hệ thống gồm web API, worker nền, message queue và database thường cần cách dừng khác nhau. Dù đều dùng Docker, thời gian chờ đủ hay không phụ thuộc hành vi ứng dụng:

| Loại workload | Việc cần làm khi nhận stop signal | Hệ quả nếu `SIGKILL` quá sớm |
| --- | --- | --- |
| Web API | Ngừng nhận request mới, hoàn tất request đang xử lý, đóng listener | Mất response, ngắt kết nối giữa chừng |
| Queue consumer | Ngừng nhận job mới, hoàn tất hoặc trả lại job cho queue | Job bị chạy lại, công việc dở dang |
| Batch job | Lưu checkpoint hoặc trạng thái tiến độ | Phải chạy lại từ đầu hoặc xử lý dữ liệu một phần |
| Database | Flush journal/buffer theo cơ chế của DB, đóng kết nối | Tăng thời gian recovery, có thể mất dữ liệu chưa bền vững tùy cấu hình |
| Reverse proxy | Drain connection và dừng nhận traffic mới | Người dùng bị reset kết nối |

Thời gian chờ không nên “càng dài càng tốt” một cách máy móc. Nếu timeout rất dài, phiên triển khai và khôi phục sự cố có thể bị trì hoãn; nếu quá ngắn, ứng dụng không kịp đảm bảo nhất quán dữ liệu. Chọn thời gian dựa trên timeout request, đặc tính công việc, tải đỉnh và thử nghiệm shutdown.

Trong hệ thống có cân bằng tải, quy trình thường gồm: **đánh dấu không sẵn sàng → ngừng nhận request mới → đợi connection/job hoàn tất → gửi signal dừng → xác minh trạng thái**. Docker Engine không tự phối hợp toàn bộ quy trình drain với mọi load balancer ngoài hệ thống.

## 9. Restart policy: Docker tự chạy lại khi nào?

`docker restart` là **lệnh thủ công**; **restart policy** là cấu hình để Docker Engine quyết định có tự khởi động container sau những tình huống nhất định hay không.

Ví dụ tạo container có chính sách:

```bash
docker run -d \
  --name worker-demo \
  --restart on-failure:3 \
  my-worker-image:1.0
```

Hoặc cập nhật chính sách cho container hiện có:

```bash
docker update --restart unless-stopped worker-demo
```

| Policy | Mục đích | Cần hiểu |
| --- | --- | --- |
| `no` | Không tự khởi động lại (mặc định nếu không cấu hình khác) | Tự thực hiện `start` khi cần |
| `on-failure[:max-retries]` | Chạy lại khi tiến trình kết thúc mã khác 0, có thể giới hạn số lần | Không tự khởi động lại chỉ vì daemon được restart; phù hợp một số workload xử lý lỗi |
| `always` | Docker cố khởi động lại container khi dừng, theo quy tắc của policy | Dừng thủ công thường tạm vô hiệu policy cho đến khi container hoặc daemon được khởi động lại theo cơ chế tương ứng |
| `unless-stopped` | Tương tự `always` nhưng tôn trọng trạng thái dừng thủ công qua lần khởi động lại daemon | Phù hợp service muốn duy trì chạy sau reboot trừ khi đã chủ động dừng |

**Lưu ý trạng thái thủ công:** Khi người vận hành gọi `docker stop` cho container có restart policy, Docker không nhất thiết lập tức chạy lại container theo policy. Việc tự chạy lại sau khi daemon restart phụ thuộc policy; `always` khác `unless-stopped` về hành vi với container từng được dừng thủ công.

Restart policy **không thay healthcheck** và cũng không tự sửa một ứng dụng vẫn `running` nhưng không đáp ứng. Một container khởi động lại liên tiếp do lỗi cấu hình, thiếu secret, mất database hay OOM có thể tạo **restart loop**. Hãy quan sát `RestartCount`, exit code, log và các dependency; không chỉ nâng số lần retry.

Nếu container có thể tự chạy lại theo policy, tránh thí nghiệm `docker kill` trên service production mà không tính đến khả năng Docker khởi chạy lại và thay đổi hiện trạng chẩn đoán. Trong bài thực hành mục 7, chúng ta không thiết lập restart policy nên quan sát đơn giản hơn.

## 10. Các thao tác tương đương trong Docker Compose

Với hệ thống nhiều service, Compose cung cấp thao tác ở cấp **project/service**, nhưng về bản chất vẫn quản lý vòng đời các container trên Docker Engine đang chọn.

Ví dụ `compose.yaml`:

```yaml
services:
  api:
    image: my-api-image:1.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
    restart: unless-stopped
    ports:
      - "127.0.0.1:8080:8080"
```

Trong ví dụ, `stop_signal` cấu hình tín hiệu gửi khi dừng, `stop_grace_period` cho ứng dụng khoảng thời gian dọn dẹp, còn `restart` là **restart policy của container** theo cách Compose biểu đạt. Đây là cấu hình mẫu; image `my-api-image:1.0` và cổng thực phải được thay bằng ứng dụng phù hợp.

| Lệnh Compose | Tác dụng chính | Có áp dụng image/config mới tự động? |
| --- | --- | --- |
| `docker compose stop` | Dừng service container nhưng giữ container | Không |
| `docker compose start` | Khởi động các service container đã được tạo và đang dừng | Không |
| `docker compose restart` | Dừng rồi chạy lại service container hiện có | Không; các thay đổi trong `compose.yaml` có thể chưa được áp dụng |
| `docker compose kill` | Gửi signal, mặc định dùng `SIGKILL` trên Linux | Không |
| `docker compose up -d` | Tạo/khởi chạy service, tạo lại khi cấu hình hoặc image thay đổi theo cơ chế Compose | Có thể |
| `docker compose up -d --build` | Build image trước khi khởi chạy/cập nhật service | Có thể |
| `docker compose down` | Dừng và xóa container cùng network do project tạo (theo quy tắc Compose) | Không phải thao tác restart |

Ví dụ dừng và khởi động lại riêng service `api`:

```bash
docker compose stop api
docker compose start api

# Restart service theo cấu hình đang có
docker compose restart api
```

Nếu bạn vừa đổi biến môi trường, image hoặc mount trong `compose.yaml`, hãy dùng quy trình cập nhật/tạo lại container:

```bash
docker compose up -d --build api

# Khi cần bảo đảm tạo lại service này theo chủ đích
docker compose up -d --force-recreate api
```

`docker compose down` có thể tác động tới các service khác trong project và xóa network liên quan. Named volume thường không bị xóa mặc định nhưng sẽ bị ảnh hưởng nếu dùng tùy chọn xóa volume tương ứng. Vì vậy không dùng `down` như cách mặc định để “restart nhanh” một service đang phục vụ người dùng.

Compose sử dụng daemon và context mà CLI đang chọn. Nếu context trỏ đến Engine từ xa, các container bị dừng/restart/kill **nằm trên Engine từ xa**, nên phải xác minh endpoint trước khi vận hành.

## 11. Xử lý sự cố khi container dừng hoặc khởi động lại liên tục

### Tình huống A: `docker stop` chờ hết timeout

**Dấu hiệu:** lệnh chờ gần hết thời gian cấu hình, sau đó container kết thúc với mã thường gợi ý `SIGKILL`.

**Khả năng:** ứng dụng không nhận `SIGTERM`; PID 1 là shell không forward signal; handler treo do đợi lock hoặc request quá lâu; thời gian cleanup lớn hơn stop timeout.

**Kiểm tra:**

```bash
docker inspect --format \
  'path={{.Path}} args={{json .Args}} stopSignal={{.Config.StopSignal}}' \
  my-api

docker logs --timestamps --tail 100 my-api
```

**Hướng xử lý:** kiểm tra `CMD`/`ENTRYPOINT` dạng exec, handler signal, log shutdown, deadline cho request và thời gian chờ phù hợp. Nếu cần đổi `--stop-timeout` được cấu hình lúc tạo, cân nhắc tạo lại container có cấu hình đúng; có thể chỉ định timeout trực tiếp cho lệnh `docker stop` cần thực hiện ngay.

### Tình huống B: `docker restart` báo thành công nhưng dịch vụ vẫn lỗi

**Khả năng:** ứng dụng có lỗi cấu hình hoặc phụ thuộc ngoài; server chưa ready; healthcheck thất bại; giới hạn bộ nhớ quá nhỏ; image cũ đang được dùng.

**Kiểm tra:** `docker inspect`, `docker logs`, healthcheck, tài nguyên, image ID được container sử dụng và request thử tới endpoint readiness.

**Hướng xử lý:** sửa nguyên nhân, cập nhật image/cấu hình, tạo lại container nếu cần. Lặp `docker restart` trên cùng cấu hình không đảm bảo sửa được lỗi.

### Tình huống C: container tự khởi động lại liên tục

**Khả năng:** restart policy kết hợp với ứng dụng kết thúc lỗi; secret thiếu; xung đột cổng; khởi động thất bại; OOM hoặc lỗi dependency.

**Kiểm tra:**

```bash
docker inspect --format \
  'restartPolicy={{json .HostConfig.RestartPolicy}} restartCount={{.RestartCount}}' \
  my-api

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  my-api

docker logs --tail 100 my-api
```

**Hướng xử lý:** điều tra nguyên nhân khiến tiến trình thoát. Trong thời gian sửa lỗi có thể chủ động dừng container theo quy trình và bảo đảm chính sách tự khởi động không làm nhiễu quá trình kiểm tra.

### Tình huống D: container không dừng được ngay cả với `SIGKILL`

Thông thường `SIGKILL` buộc tiến trình Linux kết thúc, nhưng tiến trình đang ở trạng thái ngủ không thể ngắt (`D`, thường đợi một số thao tác I/O kernel) có thể chưa được dọn ngay. Sự cố runtime/daemon, hệ thống tệp, storage driver hoặc host cũng có thể khiến lệnh Docker trả lỗi.

**Hướng xử lý:** kiểm tra daemon, log kernel, trạng thái tiến trình và tình trạng storage/host theo quyền quản trị. Không giả định mọi trường hợp có thể khắc phục bằng cách lặp `docker kill`, và không khởi động lại host khi chưa đánh giá tác động đến các workload khác.

### Tình huống E: lệnh tác động nhầm container/host

Nếu người dùng có nhiều Docker context hoặc Docker Desktop/remote Engine, một lệnh `docker stop api` có thể dừng container tên `api` ở môi trường khác mong muốn.

Trước thay đổi:

```bash
docker context show
docker context inspect
docker info
docker ps --filter "name=^/my-api$"
```

Khi làm việc trên môi trường nhạy cảm, chỉ rõ context:

```bash
docker --context staging ps
docker --context staging stop my-api
```

Lệnh minh họa tác động đến container trên Engine `staging`; chỉ thực hiện nếu đã xác nhận đây đúng môi trường và container được phép dừng.

## 12. Checklist vận hành trước và sau khi dừng container

Trước khi dừng, hãy xác nhận **daemon/context, container ID, ứng dụng và lý do thao tác**. Đánh giá dữ liệu chưa hoàn tất, người dùng đang kết nối, restart policy và cơ chế chuyển traffic. Nếu có thể, thu thập log, chỉ số tài nguyên và trạng thái sẵn sàng trước khi thay đổi.

Khi thực hiện, ưu tiên `docker stop` với timeout đủ cho shutdown; dùng `docker restart` nếu cần chạy lại cùng container; dùng `docker kill` chỉ khi có lý do cần cưỡng bức. Với thay đổi image/config, triển khai container mới để bảo đảm phiên bản áp dụng đúng.

Sau thao tác, kiểm tra `docker ps -a`, `docker inspect`, `docker logs`, healthcheck/readiness và hành vi thực tế của dịch vụ. Đối với sự cố lặp lại, ghi nhận exit code, nguyên nhân OOM hay signal, thời gian dừng và hành động khắc phục để lần triển khai sau có cơ sở điều chỉnh.

## 13. Câu hỏi tự kiểm tra

1. Vì sao `docker stop` được ưu tiên hơn `docker kill` khi bảo trì một web API đang xử lý request?
2. Khi gọi `docker stop --timeout 30`, Docker có luôn đợi đủ 30 giây không? Điều gì xảy ra khi ứng dụng chưa thoát đúng hạn?
3. Vì sao PID 1 và exec-form `CMD`/`ENTRYPOINT` ảnh hưởng đến khả năng nhận signal của ứng dụng?
4. `docker start`, `docker restart` và `docker run` khác nhau về việc tạo container mới và giữ container ID như thế nào?
5. Sau khi build lại image cùng tag, tại sao `docker restart` vẫn có thể chạy mã cũ?
6. `docker kill --signal SIGTERM` có hành vi giống hệt `docker stop` không?
7. Exit code `137` có đủ chứng minh container bị kernel OOM kill không? Phải kiểm tra thêm bằng chứng gì?
8. Lớp ghi container, bind mount và named volume tồn tại ra sao sau `stop`, `restart` và xóa container?
9. `restart: unless-stopped` trong Compose khác lệnh thủ công `docker compose restart` như thế nào?
10. Khi một container ở trạng thái `running` nhưng healthcheck `unhealthy`, việc `docker restart` có chắc giải quyết lỗi không?
11. Với worker đọc message queue, dừng ngay bằng `SIGKILL` có thể gây vấn đề xử lý công việc nào? Thiết kế nào giảm rủi ro?
12. Vì sao phải kiểm tra Docker context trước khi dùng `stop`, `kill` hoặc `rm -f` trong môi trường nhiều máy chủ?

**Ghi nhớ:** `docker stop` gửi stop signal và cho ứng dụng thời gian dọn dẹp; `docker start` chạy lại container đã có; `docker restart` dừng và chạy lại **cùng container**; `docker kill` gửi signal và mặc định cưỡng bức bằng `SIGKILL` trên Linux. Quản lý vòng đời an toàn đòi hỏi xử lý signal đúng trong ứng dụng, timeout phù hợp, hiểu restart policy, bảo toàn dữ liệu và xác minh trạng thái thực tế của dịch vụ.
