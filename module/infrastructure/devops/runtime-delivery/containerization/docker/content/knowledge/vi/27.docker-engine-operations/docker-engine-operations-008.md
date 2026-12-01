# Xoay vòng nhật ký và ngăn đĩa đầy do container

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích luồng **stdout/stderr → Docker logging driver → nơi lưu/nhận nhật ký** và phân biệt với log ứng dụng tự ghi trong filesystem.
- Nêu nguyên nhân vì sao `json-file` mặc định có thể làm đĩa Docker host đầy, và cách `local` hoặc `json-file` với `max-size`/`max-file` giúp giới hạn dữ liệu được giữ tại chỗ.
- Lựa chọn logging driver phù hợp giữa `json-file`, `local`, `journald` và dịch vụ log tập trung dựa trên yêu cầu vận hành, retention, chi phí, tích hợp và tính tương thích.
- Cấu hình **mặc định daemon**, **từng container** và **từng service Docker Compose**; hiểu thay đổi mặc định chỉ áp dụng cho container tạo mới.
- Sử dụng `docker info`, `docker inspect`, `docker logs`, `docker system df`, `docker ps --size` và dữ liệu filesystem/monitoring để tìm nguồn chiếm đĩa.
- Phân biệt rotation theo **kích thước/số file**, retention theo **thời gian**, giới hạn **buffer non-blocking** và retention của hệ thống lưu log ở xa.
- Thực hành tạo một lượng log **có giới hạn**, quan sát hai driver `json-file` và `local`, kiểm tra việc mất log cũ sau rotation và dọn đúng container lab.
- Xử lý sự cố ổ đĩa gần đầy theo runbook an toàn, tránh xóa trực tiếp tệp log Docker đang mở hoặc dùng các lệnh `prune` có thể xóa dữ liệu cần giữ.
- Thiết kế ngân sách dung lượng, cảnh báo, chính sách quyền truy cập và lưu trữ nhật ký cho môi trường production.

## 1. Tình huống: dịch vụ vẫn chạy nhưng Docker host hết chỗ trống

Giả sử một dịch vụ liên tục ghi access log, debug trace hoặc stack trace vào stdout với tốc độ lớn. Trong Docker Engine rootful trên Linux, daemon có thể ghi lại những dòng đó vào các file thuộc vùng dữ liệu Docker.

Nếu driver là **`json-file` không cấu hình rotation**, dung lượng file có thể tăng mà không có giới hạn kích thước mặc định. Hệ thống có thể gặp:

- Pull/build image bị lỗi `no space left on device`.
- Không tạo được container, network metadata hoặc file tạm.
- Logging driver không ghi được log mới; ứng dụng có thể bị chặn trên stdout/stderr nếu dùng blocking delivery.
- Các dịch vụ cùng host chịu ảnh hưởng vì chia sẻ filesystem/partition.
- Người vận hành mất khả năng xem đầy đủ log khi sự cố xảy ra.

### Một phép ước lượng

Nếu một container tạo **10 MiB log mỗi phút**, trong 24 giờ nó tạo khoảng **14.400 MiB (14,06 GiB)** trước khi tính metadata, nén hay overhead. Với nhiều replica, tổng có thể tăng nhanh hơn.

Nhưng cần phân biệt **lượng log phát sinh** và **lượng log còn giữ trên local disk**. Log rotation giới hạn số byte giữ lại, không làm ứng dụng tự ngừng in log. Sự cố sẽ quay lại nếu nguồn tạo log hoặc các vùng lưu trữ khác không được quản trị.

**Câu hỏi trọng tâm:** Bản ghi nằm ở đâu, được giữ bao lâu, ai xoay vòng, và làm sao kiểm chứng thực tế?

## 2. Mô hình đường đi của một dòng log

~~~mermaid
flowchart TD
    APP["Ứng dụng<br/>stdout / stderr"] --> PIPE["Docker/container runtime<br/>log stream"]
    PIPE --> DRIVER{"Logging driver"}
    DRIVER --> JSON["json-file<br/>file JSON trên Docker host"]
    DRIVER --> LOCAL["local<br/>file format tối ưu + rotation"]
    DRIVER --> JOURNAL["journald/syslog<br/>host logging service"]
    DRIVER --> REMOTE["fluentd / gelf / cloud...<br/>log backend ở xa"]
    JSON --> CLI["docker logs<br/>nếu driver cho phép đọc"]
    LOCAL --> CLI
    JOURNAL --> CLI
    REMOTE -.-> CACHE["Dual logging cache<br/>nếu cần và được bật"]
    CACHE --> CLI
~~~

Docker Engine quản lý các **logging drivers** ở mức container. Khi app ghi dòng log vào stdout/stderr, driver nhận dòng đó; cách lưu, xoay vòng, truy vấn và chịu lỗi phụ thuộc loại driver và cấu hình thực tế.

**Không có nghĩa tất cả container đều dùng `json-file`:** daemon có driver mặc định, nhưng từng container hoặc Compose service có thể override. Cũng không có nghĩa mọi driver giữ log ở `/var/lib/docker/containers`.

Một đường đi khác hoàn toàn:

~~~text
Ứng dụng -> /var/log/app/app.log
                        |
                        +-- writable layer container
                        +-- volume / bind mount nếu cấu hình
~~~

Nếu app **chỉ ghi file nội bộ**, Docker logging driver **không tự thu file đó**. Khi troubleshooting, phải tìm đúng đường đi của log trước khi chỉnh driver.

## 3. “Đĩa Docker đầy” có thể do nhiều loại dữ liệu

| Loại dữ liệu | Ví dụ | Cơ chế quản lý |
| --- | --- | --- |
| **Container stdout/stderr logs** | `json-file`, `local`, dual logging cache. | Log driver rotation, cache options, collector. |
| **Application file logs** | `/var/log/app/error.log` trong writable layer/volume. | Ứng dụng, logrotate/sidecar hoặc quy trình quản lý file tương ứng. |
| **Container writable layer** | Cache, temporary downloads, core dump, report files. | Thiết kế ghi dữ liệu, cleanup, container lifecycle. |
| **Named/anonymous volumes** | Database files, uploads, persistent log folder. | Backup, retention, app housekeeping, volume lifecycle. |
| **Image layers** | Base images và release versions. | Image inventory/retention; xóa đúng unused artifacts. |
| **Build cache** | BuildKit cache, build layers, cache mounts. | Cache quotas, builder GC, CI housekeeping. |
| **Daemon/system logs** | `dockerd` logs, journal của host. | Chính sách journald/syslog/OS, không do container log opts kiểm soát trực tiếp. |
| **Overlay/writable filesystem ngoài Docker** | Data, temporary backup, host application logs. | Disk tooling/OS và storage management. |

**Một lệnh `docker system df` không phải toàn bộ bản đồ dung lượng**: nó hữu ích cho images, containers, local volumes và build cache theo cách Engine tính toán, nhưng **không thay thế đo logging files, host filesystem và bind mounts**.

## 4. Docker nên nhận log từ stdout và stderr

Khuyến nghị phổ biến khi container hóa:

- **stdout:** sự kiện ứng dụng, access log, thông tin vận hành có cấu trúc.
- **stderr:** lỗi hoặc cảnh báo theo quy ước của ứng dụng; không phụ thuộc mọi framework dùng severity giống nhau.
- Mỗi dòng chứa timestamp, severity, service/request/trace identifiers khi phù hợp.
- Không dùng Docker container writable layer làm kho log dài hạn theo mặc định.

~~~python
import json
import sys
import time

print(json.dumps({
    "ts_unix": int(time.time()),
    "level": "INFO",
    "service": "api",
    "event": "started"
}), flush=True)

print("Database connection failed", file=sys.stderr, flush=True)
~~~

Hai stream giúp Docker Engine và log collectors nhận log mà không phải đọc file ngẫu nhiên bên trong image. Tuy nhiên, **stdout/stderr không tự có retention**. Việc giới hạn log tại Docker host vẫn cần cấu hình driver hoặc log backend.

### Tránh logging không cần thiết

Không ghi toàn bộ request/response payload, access token, cookie, passwords, secret, thông tin cá nhân hoặc header `Authorization` vào log. Thêm rate limiting/sampling ở ứng dụng đối với log debug tần suất cao và sửa crash-loop tạo stack trace liên tục.

## 5. Các logging drivers quan trọng

| Driver | Nơi nhận log | Có lưu tại chỗ? | Cách xử lý tăng dung lượng |
| --- | --- | --- | --- |
| `json-file` | File JSON do Docker quản lý. | Có. | Cần `max-size` + `max-file` để xoay vòng. |
| `local` | File format nội bộ tối ưu cho Docker. | Có. | Rotation + compression mặc định; có thể cấu hình quota riêng. |
| `journald` | Host systemd journal. | Thường tại host theo journal settings. | Dùng chính sách `journald.conf`/`journalctl` và disk quotas của journal. |
| `syslog` | Host/remote syslog tùy cấu hình. | Tùy syslog destination. | Giới hạn tại syslog collector/host. |
| `fluentd`/`gelf` | Remote collector. | Có thể có dual logging cache. | Quản trị collector, network outage và cache. |
| `awslogs`/`gcplogs`/`splunk` | Dịch vụ log ngoài theo driver. | Có thể có cache phụ thuộc driver/Engine. | Retention/quota/chi phí trên dịch vụ đích. |
| `none` | Không lưu log qua Docker driver. | Không có bản đọc qua `docker logs`. | Tránh lưu log nhưng mất kênh quan sát mặc định. |

Danh sách chính xác phụ thuộc Docker Engine version, OS, plugin và backend. Không coi mọi driver đều có cùng tùy chọn `max-size`, `max-file` hoặc hỗ trợ `docker logs`.

### Chọn theo nhu cầu

- **Host standalone/nhóm ứng dụng nhỏ:** cân nhắc `local` với quota phù hợp; Docker Docs khuyến nghị `local` cho nhiều tình huống ngoài Kubernetes do rotation mặc định.
- **Ứng dụng/kênh có tooling yêu cầu JSON Docker files:** dùng `json-file` nhưng cấu hình giới hạn.
- **Hệ thống dùng journald:** tích hợp journal và đặt quotas trong journal.
- **Production cần retention dài, tra cứu nhiều host:** log backend tập trung, quyền truy cập, retention và xử lý outage riêng.
- **Kubernetes:** kiểm tra yêu cầu container runtime/log collector và lý do tương thích `json-file`; không tự thay driver trên node cluster.

## 6. `json-file`: vì sao mặc định có rủi ro đầy đĩa?

Docker Engine sử dụng `json-file` làm default logging driver vì lý do tương thích ngược và nhiều tích hợp.

Một dòng log có thể được lưu như:

~~~json
{
  "log": "GET /health 200\n",
  "stream": "stdout",
  "time": "2026-11-30T08:00:00.000000000Z"
}
~~~

Đây là **hình thức minh họa** của một record, không phải script tạo file. Trong file `json-file` thực tế, mỗi dòng thường là một JSON object.

### Hai option xoay vòng

~~~bash
docker run --rm \
  --log-driver=json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  alpine:3.21 echo hello
~~~

| Option | Ý nghĩa | Default theo tài liệu |
| --- | --- | --- |
| `max-size` | Kích thước tối đa của một log file trước khi rotate. | `-1`, không giới hạn. |
| `max-file` | Số file log có thể giữ; file cũ nhất bị bỏ khi vượt. | `1`. Chỉ hữu hiệu khi có `max-size`. |
| `compress` | Nén các file log đã rotate khi hỗ trợ. | `false` đối với `json-file`. |

**Điểm dễ quên:** Đặt `max-file=3` nhưng **không đặt `max-size`** chưa bật rotation. `max-file` chỉ có ý nghĩa khi `max-size` dương và được áp dụng.

### Không hiểu quota quá cứng

Nếu đặt `max-size=10m`, `max-file=3`, hãy coi đó là ngân sách xấp xỉ **30 MiB dữ liệu log trên mỗi container** cộng metadata, overhead, quá trình rotation và các nguồn lưu trữ khác. Không sử dụng phép nhân này làm cam kết filesystem sẽ luôn thấp hơn đúng 30 MiB đến byte cuối cùng.

Nguồn: [Docker Docs — JSON-file logging driver](https://docs.docker.com/engine/logging/drivers/json-file/).

## 7. `local`: driver có rotation và compression mặc định

Driver `local` ghi log theo format riêng của Docker, được thiết kế giảm overhead và hỗ trợ rotation:

~~~bash
docker run --rm \
  --log-driver=local \
  alpine:3.21 echo hello
~~~

Giá trị mặc định được Docker Docs mô tả:

| Option | Giá trị mặc định | Ý nghĩa |
| --- | --- | --- |
| `max-size` | `20m` | Kích thước trước khi xoay vòng. |
| `max-file` | `5` | Giữ tối đa năm file log. |
| `compress` | `true` | Nén file đã rotate. |

Với mặc định này, Docker Docs thường mô tả ngân sách khoảng **100 MB dữ liệu log trước nén trên mỗi container**, không có nghĩa hệ thống bảo đảm đúng con số đó đến từng byte.

Muốn retention ngắn hơn:

~~~bash
docker run --rm \
  --log-driver=local \
  --log-opt max-size=5m \
  --log-opt max-file=4 \
  alpine:3.21 echo hello
~~~

**Không tự mở file `local` bằng trình đọc JSON**: format này không phải `json-file`. Dùng `docker logs` hoặc hệ thống API được hỗ trợ. Docker daemon quản lý các file này; tác động thủ công có thể làm hỏng cơ chế đọc/xoay vòng.

Nguồn: [Docker Docs — Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/).

## 8. `local` và `json-file`: so sánh theo câu hỏi vận hành

| Tiêu chí | `json-file` | `local` |
| --- | --- | --- |
| Format | JSON text mỗi record. | Binary/custom format tối ưu của Docker. |
| Default của Engine thông thường | Thường là driver mặc định. | Phải chọn hoặc đặt làm daemon default. |
| Rotation mặc định | **Không** khi `max-size=-1`. | **Có** theo `20m` và `5`. |
| Nén file đã rotate | Có option `compress`, mặc định false. | Có option `compress`, mặc định true. |
| `docker logs` | Đọc được. | Đọc được. |
| Dùng chương trình ngoài đọc file driver | Không nên sửa/đọc trực tiếp để quản lý. | Không xem như JSON, không tác động thủ công. |
| Khi nào dùng | Cần tương thích tooling, Kubernetes integration hoặc policy hiện có. | Muốn rotation an toàn/ít overhead trên Engine thông thường. |

Không đổi driver chỉ vì `local` “tốt hơn mọi nơi”. Ví dụ collector cũ tự đọc cấu trúc `json-file` (không phải cách tích hợp khuyến nghị lâu dài) có thể không hiểu `local`. Quy trình chuyển đổi cần kiểm tra cách thu log của hạ tầng.

## 9. Cấu hình mặc định của daemon: `daemon.json`

Nếu **được phép quản trị Docker Engine** và đã chuẩn bị kế hoạch thay đổi, có thể đặt logging driver mặc định:

~~~json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "4",
    "compress": "true"
  }
}
~~~

Hoặc nếu cần giữ `json-file`:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
~~~

**Cú pháp quan trọng:** Trong `daemon.json`, các giá trị `log-opts` phải biểu diễn dưới dạng **chuỗi JSON**, kể cả số `"3"` và boolean `"true"`. Đừng dùng:

~~~json
{
  "log-opts": {
    "max-file": 3,
    "compress": true
  }
}
~~~

Đoạn cuối là **phản ví dụ cho kiểu dữ liệu** của log-opts, không phải một cấu hình daemon hợp lệ để triển khai.

### Không ghi đè cả `daemon.json` của hệ thống

Một daemon đang hoạt động có thể có `hosts`, `data-root`, registry mirrors, insecure registries (nếu được kiểm soát), runtimes, cgroups và nhiều cấu hình khác. **Chỉ merge cặp trường `log-driver`/`log-opts` phù hợp vào cấu hình hiện hữu**, validate và review, không copy/paste một JSON nhỏ lên toàn bộ file để xóa các setting vận hành khác.

## 10. `daemon.json` nằm ở đâu và có hiệu lực thế nào?

| Môi trường | Vị trí/cách cấu hình phổ biến |
| --- | --- |
| Docker Engine rootful Linux | `/etc/docker/daemon.json`. |
| Docker Engine Linux rootless | `~/.config/docker/daemon.json`, có thể thay bằng `XDG_CONFIG_HOME/docker/daemon.json`. |
| Docker Engine trên Windows | `C:\ProgramData\docker\config\daemon.json` đối với setup phù hợp. |
| Docker Desktop | Docker Desktop → **Settings → Docker Engine**, theo giao diện/phiên bản. |
| Remote Docker context | Cấu hình trên **daemon remote**, không phải máy đang chạy Docker CLI. |

Daemon có thể dùng `--config-file` hoặc flags khác và không nhất thiết lấy file ở đường dẫn mặc định. Một setting đồng thời xuất hiện dưới dạng startup flag và file config có thể gây xung đột, khiến daemon từ chối khởi động.

### Quy trình thay đổi production

1. Xác định chính xác Docker context, host/VM, daemon và chính sách restart.
2. Lấy **backup cấu hình** bằng quy trình quản trị được phép.
3. Review JSON, quyền truy cập file và xung đột startup flags.
4. **Lập maintenance window**: restart daemon có thể ảnh hưởng container/clients, tùy cấu hình như live-restore/restart policies.
5. Triển khai và restart Docker bằng hệ thống service manager hoặc Docker Desktop được quản trị.
6. Kiểm tra `docker info` và container **được tạo mới**.
7. Lên kế hoạch **recreate container cũ** để nhận default mới; không coi daemon restart là đủ.

**Không thực hiện sửa `daemon.json` hoặc `systemctl restart docker` trên production như một bước lab.** Bài lab chính chỉ dùng per-container overrides, không thay đổi daemon toàn cục.

Nguồn: [Docker Docs — Daemon configuration overview](https://docs.docker.com/engine/daemon/), [Configure logging drivers](https://docs.docker.com/engine/logging/configure/).

## 11. Cấu hình log theo từng container bằng `docker run`

Khi muốn thử một chính sách mà không đổi daemon:

~~~bash
docker run --rm \
  --log-driver=json-file \
  --log-opt max-size=2m \
  --log-opt max-file=2 \
  alpine:3.21 echo hello-json

docker run --rm \
  --log-driver=local \
  --log-opt max-size=2m \
  --log-opt max-file=2 \
  alpine:3.21 echo hello-local
~~~

**Lưu ý:** Những container `--rm` đã bị xóa sau khi hoàn thành, nên không còn để kiểm tra `HostConfig.LogConfig`. Trong lab chính sẽ dùng `--name` **không `--rm` ngay** để xem metadata, sau đó mới dọn.

### Cấu hình có thể thay đổi theo container

- Container A dùng `json-file` với max-size 5m.
- Container B dùng `local` với max-size 20m.
- Container C dùng remote driver và local cache được giới hạn.

Không lấy daemon default làm kết luận về từng container; luôn inspect container cụ thể. Nếu dùng Compose, `logging` trong service có thể override daemon default.

## 12. Cấu hình trong Docker Compose

Trong Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"

  worker:
    image: example/worker:1.0
    logging:
      driver: "json-file"
      options:
        max-size: "5m"
        max-file: "5"
~~~

Đây là **mẫu cấu hình service**, không phải lab chạy ngay vì image ví dụ không tồn tại. Compose `logging.driver` và `logging.options` được dùng để cấu hình log driver khi Docker Engine tạo container.

### Vì sao nên viết ngay trong Compose file?

- Chính sách **có thể review cùng source** và được triển khai nhất quán.
- Worker gây log nhiều có thể có retention khác API.
- Không phụ thuộc cấu hình daemon default trừ phần chủ ý kế thừa.
- Khi gặp sự cố, có thể tra cấu hình kỳ vọng từ repo và so với runtime.

**Chú ý kiểu dữ liệu:** Viết `max-file: "3"` thay vì số trần và `max-size: "10m"` để đi qua implementation/daemon nhất quán.

### Cảnh báo khác nhau giữa `config` và runtime

~~~bash
docker compose config
docker compose ps -a
~~~

`docker compose config` chỉ chứng minh file đã được parse/merge. Nó **không bảo đảm daemon hỗ trợ driver, đã tạo container đúng settings hoặc backend remote có retention**.

Nguồn: [Docker Docs — Compose container spec: logging](https://docs.docker.com/reference/compose-file/container-spec/#logging).

## 13. Thay đổi mặc định chỉ áp dụng cho container được tạo mới

Đây là **điểm vận hành bắt buộc phải nhớ**:

~~~text
T0: Tạo container A bằng json-file không rotation
T1: Thay daemon default thành local, restart daemon
T2: Container A vẫn giữ LogConfig lúc được tạo
T3: Tạo container B mới -> nhận daemon default mới
T4: Recreate A với cấu hình mới -> A mới nhận LogConfig mới
~~~

Docker Docs nói rõ cấu hình log driver/options mặc định **không áp hồi tố** lên container đã tạo. Ngay cả khi container A được `docker start` hoặc daemon được restart, container A chưa tự chuyển sang driver mới.

**Trong Compose:** Sau khi đổi `logging` trong service, chạy `docker compose up -d` trong quy trình rollout để Compose tạo lại container khi cần, sau đó inspect đúng **ID mới**. Khi muốn chủ động bảo đảm recreate trong lab, có thể dùng:

~~~bash
docker compose up -d --force-recreate
~~~

**Không chạy `--force-recreate` không kiểm soát trên production**: recreate gây ngắt dịch vụ, ảnh hưởng ephemeral state và cần plan drain/rollback. Named volumes được quản lý riêng, nhưng container writable layer sẽ được thay thế.

**`docker update` không phải cách tổng quát để thay log driver/rotation của một container đã tồn tại.** Đổi chính sách logging cần tạo lại container với cấu hình phù hợp.

## 14. Xem daemon default và thực tế theo container

### Xem Docker Engine đang dùng

~~~bash
docker context show
docker info --format 'Engine={{.Name}} LoggingDriver={{.LoggingDriver}}'
docker version
~~~

Lệnh `docker info` cho biết default driver của **daemon hiện tại**, không chứng minh mọi container đều dùng driver đó.

### Xem container đã tạo

~~~bash
docker inspect \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' \
  CONTAINER_NAME
~~~

Ví dụ giá trị:

~~~text
Driver=json-file Options={"max-file":"3","max-size":"10m"}
~~~

Thay `CONTAINER_NAME` bằng **tên/ID container thật** bạn sở hữu; các option có thể có thứ tự khác. Nếu hiện `Driver=local` và options không có `max-size`, driver vẫn có **default riêng** theo Docker docs, không được kết luận “local unlimited”.

### Xem nguồn log path

~~~bash
docker inspect --format 'LogPath={{.LogPath}}' CONTAINER_NAME
~~~

`LogPath` có thể trả về đường dẫn có ý nghĩa với driver file-based hoặc rỗng/khác tùy driver/backend. **Đừng cố mở hoặc xóa file đó**; Docker daemon phải quản lý nó. Với Docker Desktop, đường dẫn thuộc Linux VM chứ không nhất thiết là file bạn sửa từ macOS/Windows.

## 15. Đọc log bằng Docker CLI một cách có kiểm soát

~~~bash
# Chỉ xem 20 dòng mới nhất.
docker logs --tail 20 CONTAINER_NAME

# Đọc từ 10 phút gần đây, có timestamp.
docker logs --since 10m --timestamps --tail 100 CONTAINER_NAME

# Theo dõi log mới, thoát bằng Ctrl+C.
docker logs --follow --tail 20 CONTAINER_NAME
~~~

**Không chạy `docker logs CONTAINER_NAME` không giới hạn trên một container đã tích lũy log khổng lồ**, đặc biệt khi đang xử lý incident. Nó có thể truyền rất nhiều dữ liệu qua API/terminal. Dùng `--tail`, `--since`, `--until` và `--timestamps` cho mục tiêu điều tra.

Lệnh `docker logs` đọc được `json-file`, `local` và `journald` trong cấu hình được hỗ trợ; với remote drivers có thể cần **dual logging cache**. Nếu driver `none` hoặc cache/driver không hỗ trợ đọc, kết quả có thể rỗng hoặc báo lỗi. Không kết luận ứng dụng “không hề phát log” từ một lệnh thất bại.

### Docker logs không phải hệ thống audit lâu dài

Rotation loại bỏ log cũ theo cấu hình. Khi cần forensic retention, compliance hoặc tìm kiếm tập trung, phải có hệ thống thu thập/lưu trữ phù hợp; `docker logs` không thể lấy lại các bản ghi đã bị rotation xóa khỏi local store.

## 16. Rotation là giới hạn dung lượng, không đồng nghĩa retention theo thời gian

Với `max-size=5m` và `max-file=3`:

~~~text
log phát sinh
    |
    v
active.log đạt ngưỡng -> rotated.1
    |
    v
active.log lại đạt ngưỡng -> rotated.2
    |
    v
tiếp tục -> file cũ nhất bị loại khi vượt số file cho phép
~~~

Đây là sơ đồ **nguyên lý**, không phải tên file nội bộ thực sự của Docker. Không dùng tên `rotated.1` để truy cập trực tiếp disk.

### Trường hợp hay bị bỏ qua

Container ghi **rất nhiều log**: giới hạn 15 MiB có thể chỉ giữ vài phút.

Container ghi **rất ít log**: 15 MiB có thể lưu log trong nhiều tuần, tùy lifecycle.

Do đó `max-size`/`max-file` chủ yếu đặt ngân sách **dung lượng**, không đảm bảo “giữ đúng 7 ngày”. Nếu bắt buộc retention theo ngày/tháng và khả năng truy xuất, dùng log backend có chính sách time-based retention và xác nhận dữ liệu đã tới đích.

Nén log đã rotate giảm mức chiếm chỗ trung bình nhưng có CPU/disk overhead và không làm log được giữ vô hạn.

## 17. Logging remote: giảm áp lực tại host nhưng thêm phụ thuộc

Một driver gửi log tới collector có thể mang lại:

- Tìm kiếm log nhiều container/host.
- Thời hạn lưu trữ theo ngày, dung lượng hoặc tier.
- Phân quyền truy cập, truy vấn, alerting và dashboards.
- Hỗ trợ audit/incident response.

Nhưng cần giải quyết:

- Collector unavailable hoặc network partition.
- Authentication/certificates và credential rotation.
- Kế hoạch backpressure, retry và buffer.
- Dung lượng cache **ở host**, nếu bật.
- Retention/cost/exfiltration risk ở đích.
- Tính đầy đủ khi collector mất kết nối hoặc log bị drop.

### Mẫu service minh họa

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: fluentd
      options:
        fluentd-address: "tcp://127.0.0.1:24224"
        tag: "api.demo"
~~~

Đây là **minh họa driver**, không chạy trên host chưa có collector `fluentd`. `127.0.0.1` trong log-driver configuration thường được Docker daemon xử lý phía host daemon, **không phải loopback của container app**. Remote driver và phiên bản Engine quyết định chính xác connection/buffering/availability behavior.

**Đừng chuyển sang remote log driver với hy vọng local disk luôn bằng 0**: Docker có thể tạo cache cho `docker logs`, còn collector/host journal vẫn có dung lượng cần quản lý.

## 18. Dual logging cache khi dùng remote driver

Docker Engine có cơ chế **dual logging**: nếu driver không hỗ trợ đọc log trực tiếp qua `docker logs`, Engine có thể dùng một local cache theo cơ chế `local` để đáp ứng nhu cầu tra cứu.

Theo Docker Docs, cache thường được bật mặc định khi cần, với mức mặc định:

| Option cache | Default | Ý nghĩa |
| --- | --- | --- |
| `cache-disabled` | `false` | Có local cache nếu phù hợp. |
| `cache-max-size` | `20m` | Kích thước trước rotation. |
| `cache-max-file` | `5` | Số file cache được giữ. |
| `cache-compress` | `true` | Nén file đã rotate. |

Ví dụ cấu hình minh họa khi đã có **remote driver/collector thực**:

~~~text
--log-opt cache-max-size=5m
--log-opt cache-max-file=2
--log-opt cache-compress=true
~~~

**Không tự gắn các option cache lên `json-file`/`local` và giả định chúng tạo dual cache thứ hai.** Dual logging được dùng khi driver không hỗ trợ đọc, không thay thế native read của `json-file`/`local`/`journald`.

### Caveat quan trọng

Docker Docs nêu rằng dual logging cache có thể không ghi được bản sao nếu **remote logging write bị lỗi**; cache không phải hàng đợi bảo đảm at-least-once. Cơ chế ring buffer/khả năng ghi local còn có giới hạn và có thể mất log trong một số tình huống.

Nếu muốn **đảm bảo nhận log**, phải xác định delivery semantics của hệ thống log tập trung, retry/ack, buffer trên disk và chính sách khi mất kết nối; không suy ra từ sự tồn tại của dual logging cache.

Nguồn: [Docker Docs — Use docker logs with remote logging drivers](https://docs.docker.com/engine/logging/dual-logging/).

## 19. `journald`: quota được quản lý ở tầng journal

Trên một Linux host dùng systemd:

~~~bash
# Chỉ đọc tổng dung lượng journal.
journalctl --disk-usage
~~~

Container có driver `journald` gửi log đến host journal, nơi có chính sách kích thước/retention riêng. Các khóa cấu hình thường liên quan gồm `SystemMaxUse`, `SystemKeepFree`, `RuntimeMaxUse` và thời hạn retention theo chính sách của systemd/journald.

**Phải hiểu ngữ cảnh:**

- Không có `journald` trên mọi môi trường/host.
- Journal có thể lưu persistent hoặc volatile; disk usage nhìn thấy khác.
- Những chương trình khác ngoài Docker cũng ghi vào journal.
- Docker `max-size`/`max-file` của `json-file` **không phải** chính sách retention của journald.

**Không dùng `journalctl --vacuum-*` trên host production như một lệnh dọn lab.** Vacuum/xóa journal có thể làm mất bằng chứng điều tra của nhiều hệ thống khác; phải theo runbook/admin policy.

## 20. Blocking và non-blocking: tradeoff throughput và mất log

Docker Engine hỗ trợ hai chế độ delivery từ container stdout/stderr tới logging driver:

- **Blocking (default):** dòng log được chuyển trực tiếp; driver chậm có thể tạo backpressure khiến ứng dụng ghi stdout/stderr bị chặn.
- **Non-blocking:** dùng một buffer trung gian giới hạn; nếu buffer đầy, **log mới có thể bị drop** thay vì làm ứng dụng block.

~~~bash
docker run --rm \
  --log-driver=local \
  --log-opt mode=non-blocking \
  --log-opt max-buffer-size=4m \
  alpine:3.21 echo hello
~~~

`max-buffer-size` mặc định được Docker Docs mô tả là `1m` khi dùng non-blocking. Buffer này là **bộ nhớ trung gian**, không phải retention quota của driver và không thay `max-size/max-file`.

| Câu hỏi | Blocking | Non-blocking |
| --- | --- | --- |
| Driver bị chậm? | App có thể bị chặn khi ghi log. | App thường ít bị tác động bởi log backpressure. |
| Buffer đầy? | Không có buffer trung gian kiểu non-blocking. | Có thể drop bản ghi mới. |
| Phù hợp? | Ưu tiên đầy đủ log, có kiểm soát throughput/driver. | Ưu tiên không chặn ứng dụng, có thể chấp nhận mất một số log. |
| Có bảo đảm mọi log? | Không tự bảo đảm toàn chuỗi đích bền vững. | **Không**: có nguy cơ mất log rõ ràng. |

**Không dùng non-blocking như giải pháp duy nhất cho audit log bắt buộc.** Nếu mất log ảnh hưởng điều tra tuân thủ, cân nhắc transactional audit/event store, durable queue, backpressure được giám sát và cơ chế giao nhận có xác nhận.

Nguồn: [Docker Docs — Configure logging drivers: delivery mode](https://docs.docker.com/engine/logging/configure/#configure-the-delivery-mode-of-log-messages-from-container-to-log-driver).

## 21. File logs do ứng dụng ghi: rotation Docker có thể không kiểm soát

Ứng dụng có thể ghi:

~~~text
/app/logs/service.log
/var/log/myapp/audit.log
/data/access-2026-11-30.log
~~~

Nếu những file đó nằm trong container writable layer hoặc named volume, thay đổi `max-size/max-file` của Docker stdout driver **không làm chúng tự rotate**.

### Các mô hình hợp lệ

1. Cấu hình app ghi stdout/stderr, để Docker logging driver quản lý; đơn giản với container ephemeral.
2. Nếu app bắt buộc ghi file, dùng rotation của **chính ứng dụng** hoặc cơ chế logging collector/sidecar được quản lý, giới hạn dung lượng file/retention.
3. Dùng volume/bind mount khi cần dữ liệu tồn tại qua recreate, nhưng phải có owner/backup/cleanup rõ ràng.
4. Với audit records không được mất, dùng một durable audit sink thích hợp thay vì chỉ file log container.

**Ví dụ không khuyến nghị:**

~~~dockerfile
CMD ["sh", "-c", "myapp > /var/log/app.log 2>&1"]
~~~

Tùy image, command này có thể biến toàn bộ stdout/stderr thành file trong writable layer; `docker logs` không nhìn thấy dòng đó, còn file vẫn tăng dung lượng. Không dùng khi chưa có chiến lược file rotation và retention.

## 22. Tránh tự xoay vòng các file log Docker ở cấp filesystem

Với `json-file`, Docker Docs cảnh báo các file log của driver chỉ nên được **Docker daemon** quản lý; công cụ ngoài can thiệp có thể gây lỗi.

Những hành động rủi ro:

~~~text
# KHÔNG CHẠY như runbook chuẩn:
rm -f /var/lib/docker/containers/*/*-json.log
truncate -s 0 /var/lib/docker/containers/CONTAINER_ID/*-json.log
logrotate -f /var/lib/docker/containers/*/*-json.log
~~~

Tại sao?

- Daemon có thể đang giữ file descriptor hoặc vị trí ghi.
- Xóa file đang mở chưa chắc giải phóng dung lượng ngay; có thể tạo log mất đồng bộ.
- Docker Desktop/rootless/custom data-root không đặt file ở path ví dụ.
- External rotation có thể đụng cơ chế rotation của Docker.
- Xóa trực tiếp làm mất bằng chứng và vi phạm retention/audit policy.

**Cách bền vững:** Cấu hình logging driver rotation rồi recreate container theo kế hoạch; với sự cố tức thời, tìm nguồn chiếm disk và xử lý theo runbook đã phê duyệt, bảo toàn evidence trước hành động làm mất dữ liệu.

## 23. Bảo mật dữ liệu log và chi phí phát sinh

Một log pipeline phải có:

- **Data minimization:** không in secrets, authentication headers, mật khẩu, full user payload hoặc dữ liệu nhạy cảm không cần.
- **Structured logs:** timestamp, level, event key, correlation/trace ID; giảm dòng đa nghĩa.
- **Access control:** người xem log thường có thể đọc thông tin nghiệp vụ; không công khai dashboard hoặc mounted log directory.
- **Encryption and transport security:** dùng TLS/authentication với remote collector.
- **Retention and deletion policy:** theo luật/hợp đồng và yêu cầu forensic; không giữ dữ liệu vô hạn.
- **Cost controls:** số byte/giây, replication, index/search retention và alert thresholds.

Nếu ứng dụng ghi 1 KB cho mỗi request ở 10.000 request/giây, log throughput có thể lớn hơn nhiều so với phép tính dung lượng ở lab. Muốn giảm disk pressure, phải xử lý cả **số lượng/sự lặp log ở nguồn** và độ dài mỗi record, không chỉ tăng quota.

**Không thêm `--log-opt env=...` hoặc labels có secrets** vào metadata log; nhiều log drivers có thể đưa giá trị env/labels được chỉ định vào record log.

## 24. Tính ngân sách dung lượng trước khi đặt quota

Với logging driver file-based có rotation theo kích thước, một ước lượng:

\[
B_{\text{logs}} \approx N_{\text{containers}}\times \text{max-size}\times \text{max-file}
\]

Trong đó:

- `N_containers`: số container **có thể cùng tồn tại ở thời điểm cao điểm**, bao gồm replicas, jobs và containers cũ chờ dọn.
- `max-size`: ngưỡng xoay vòng một log file.
- `max-file`: số file tối đa mà driver giữ cho một container.

### Ví dụ planning

Bạn dự kiến tối đa **40 containers**, mỗi container đặt `max-size=10m`, `max-file=3`:

~~~text
40 containers x 10 MiB/file x 3 files
    = 1.200 MiB (~1,17 GiB) log budget
~~~

Đây là **ước lượng dữ liệu log được giữ**, chưa tính:

- Filesystem metadata, transient rotation/recompression và driver overhead.
- Docker daemon logs, file logs ứng dụng, volumes, images, writable layers.
- BuildKit cache, image pulls, temporary files, host journal.
- Dual logging cache và các log collectors riêng nếu dùng.
- Lượng container bùng lên trong rollout, orphaned stopped containers.

**Không dùng 100% disk để phân bổ log budget.** Cần một phần headroom cho ứng dụng, build/deploy, dự phòng incident và nhu cầu tăng đột biến.

### Bảng kế hoạch nhỏ

| Workload | Số container cao điểm | Rotation/local budget | Ưu tiên |
| --- | ---: | --- | --- |
| Web/API | 12 | 10m × 3/file | Lưu đủ debug gần đây; long-term ở collector. |
| Background workers | 20 | 5m × 3/file | Giảm per-job spam, giữ correlation IDs. |
| Batch jobs | 8 | 2m × 2/file | Giữ job status ở hệ thống điều phối. |
| Audit events | Theo throughput | Bản sao local có giới hạn **không phải nguồn duy nhất** | Đảm bảo lưu bền, kiểm toán được. |

Các giá trị là **ví dụ sizing** chứ không phải SLA cho mọi workload. Điều chỉnh theo log bytes/second, mean time to detect và mục tiêu điều tra.

## 25. Phân biệt tốc độ phát log và thời gian log còn được giữ

Nếu ứng dụng ghi 1 MiB/giây và bạn dành 30 MiB local:

~~~text
Retention xấp xỉ = 30 MiB / 1 MiB/s = 30 giây
~~~

Trong khi một ứng dụng ghi 1 MiB/giờ có thể giữ khoảng 30 giờ cùng quota. Vì vậy tăng `max-file` để “giữ 7 ngày” có thể thất bại nếu log rate tăng mạnh khi incident.

### Đặt mục tiêu theo hai trục

| Mục tiêu | Công cụ phù hợp |
| --- | --- |
| Ngăn file logs local tăng vô hạn | `local` hoặc `json-file` rotation. |
| Giữ logs điều tra trên host trong một ngân sách | Kích thước × số file, kiểm chứng headroom. |
| Giữ logs 30/90 ngày phục vụ truy vấn | Backend có retention time-based và lưu bền. |
| Bảo vệ ứng dụng khi logger chậm | Cân nhắc non-blocking **chấp nhận log loss**, hoặc backend có backpressure đúng hợp đồng. |
| Giảm tổng logs phát sinh | Giảm debug noise, sampling, structured logs, sửa lỗi lặp. |

**Chỉ số `docker logs --tail 50` hiển thị tốt hôm nay không bảo đảm có thể điều tra lỗi của tuần trước.** Phải thử truy xuất theo khoảng thời gian tương ứng với mục tiêu retention.

## 26. Chẩn đoán dung lượng: lệnh đọc-only nên chạy trước

### 26.1. Docker context và Engine

~~~bash
docker context show
docker info --format 'Engine={{.Name}} Driver={{.LoggingDriver}} DockerRootDir={{.DockerRootDir}}'
docker version
~~~

`DockerRootDir` là dữ liệu hữu ích để xác định Docker data-root. Trên Docker Desktop, root thường nằm trong Linux VM; đường dẫn này không tự là filesystem trực tiếp trên laptop.

### 26.2. Docker resources

~~~bash
docker system df
docker system df -v
docker ps -a --size
~~~

Các kết quả giúp phát hiện image cache, writable layers, volumes và build cache theo phạm vi công cụ. **Không mặc nhiên kết luận container có SIZE nhỏ nghĩa logfile Docker cũng nhỏ**, vì `docker ps --size` mô tả writable layer chứ không phải tổng log driver files và mounts.

### 26.3. Container cụ thể

~~~bash
docker inspect \
  --format 'Name={{.Name}} LogDriver={{.HostConfig.LogConfig.Type}} LogOptions={{json .HostConfig.LogConfig.Config}}' \
  CONTAINER_NAME

docker inspect \
  --format 'LogPath={{.LogPath}}' \
  CONTAINER_NAME

docker logs --since 5m --tail 30 --timestamps CONTAINER_NAME
~~~

### 26.4. Host filesystem

Trên **Linux host của daemon** khi bạn có quyền đọc thích hợp:

~~~bash
df -h
df -i
~~~

`df -h` cho biết block usage; `df -i` hỗ trợ phân biệt hết inode với hết byte. Nếu lỗi `no space left on device` nhưng disk bytes còn, có thể filesystem hết inode hoặc quota riêng.

**Không lấy `du -sh /var/lib/docker` làm điều kiện duy nhất**: path có thể khác, containerd image store hoặc volumes có layout khác, host có bind mounts, và Docker Desktop dùng VM disk. Nếu cần `du` trên data-root, phải hiểu chi phí quét, quyền và tránh can thiệp dữ liệu đang hoạt động.

## 27. Quan sát log growth theo thời gian

Một lần đo `docker inspect` chỉ cho biết driver/options, **không cho biết log rate**. Muốn phát hiện tăng nhanh:

1. Lưu timestamp và số byte logs nhận được từ backend/collector theo container/service.
2. Theo dõi filesystem disk free/inodes trên host Docker.
3. Theo dõi event/metric log drop khi dùng non-blocking hoặc remote collector.
4. Quan sát số lần rotation, CPU/disk overhead và tăng đột biến log sau deploy.
5. Ghép log volume với lỗi ứng dụng, restart count, 5xx, queue retries và traffic.

### Metrics có ích

| Metric | Ý nghĩa | Dấu hiệu đáng chú ý |
| --- | --- | --- |
| Disk free bytes/percent | Headroom host filesystem. | Free giảm nhanh, sát ngưỡng vận hành. |
| Inodes free | Khả năng tạo files mới. | 0 inode dù còn disk blocks. |
| Log bytes/second by service | Tốc độ phát log. | Bùng nổ sau một lỗi/deploy. |
| Logging errors/dropped records | Rủi ro mất sự kiện. | Remote outage, buffer overflow. |
| Container restart count | Crash-loop có thể tạo log lặp. | Tăng cùng log volume. |
| Build cache/image disk usage | Ngăn nhầm logs với cache. | CI builds tăng đột biến. |
| Volume filesystem usage | Data lớn trong named volume. | DB/uploads làm đầy volume partition. |

Không có một lệnh Docker CLI duy nhất cung cấp toàn bộ metric này cho mọi driver. Cần host telemetry, collector và inventory tùy môi trường.

## 28. Runbook khi filesystem gần đầy

**Ưu tiên:** Giữ dịch vụ quan trọng và dữ liệu; tránh làm mất bằng chứng cần điều tra.

~~~mermaid
flowchart TD
    A["Alert disk free thấp"] --> B["Xác định đúng host/partition/context"]
    B --> C{"Nguồn tiêu thụ chính?"}
    C -->|"Docker stdout log"| D["Inspect driver, opts, rate, owner"]
    C -->|"App file / volume"| E["Kiểm tra app retention, backup, ownership"]
    C -->|"Image/build cache"| F["Inventory unused artifacts, review cleanup"]
    C -->|"Host journal / khác"| G["OS/runbook tương ứng"]
    D --> H["Giảm log rate/stop source theo SLO"]
    H --> I["Plan recreate với rotation/collector"]
    E --> J["Cleanup theo chủ sở hữu dữ liệu"]
    F --> K["Prune có chọn lọc khi được duyệt"]
    G --> L["OS admin triage"]
    I --> M["Verify disk free, logs, app health"]
    J --> M
    K --> M
    L --> M
~~~

### Thứ tự hợp lý

1. Xác nhận `docker context show`, host, mount và filesystem thực đầy.
2. Thu thập mức free disk/inodes, Engine info, danh sách containers và thời gian xảy ra.
3. Phân loại nguồn: stdout log, file log app, named volume, image/cache, host journal.
4. Xác định workload/owner; giảm log rate tại nguồn (debug off, sửa retry loop) khi được phê duyệt.
5. Nếu cần disk khẩn cấp, chọn cleanup **được kiểm soát với dữ liệu ít rủi ro**, không mặc định `system prune`.
6. Triển khai rotation/quota cho **container mới** và kế hoạch recreate cho container cũ.
7. Kiểm tra lại `df`, log delivery, container health và khả năng truy vấn.
8. Lập postmortem và alert thresholds để tránh tái diễn.

### Vì sao không “xóa mọi log rồi xong”?

Làm vậy có thể mất bằng chứng incident, không xử lý log rate, tạo lỗi với open file descriptors và gây gián đoạn logger. Nếu production đã full 100%, cần người có quyền vận hành quyết định biện pháp phù hợp với filesystem/daemon/runtime **trong một runbook an toàn**.

## 29. Dọn build cache và image khác với xử lý log rotation

Docker có các lệnh:

~~~bash
# Chỉ đọc dung lượng theo nhóm tài nguyên.
docker system df -v

# Chỉ đọc cache usage theo builder được chọn nếu hỗ trợ.
docker buildx du
~~~

Lệnh dọn **có thể xóa tài nguyên**:

~~~text
docker image prune
docker builder prune
docker buildx prune
docker container prune
docker volume prune
docker system prune
docker system prune --volumes
~~~

Những lệnh này **không phải giải pháp xoay vòng stdout log**. Chúng có phạm vi ảnh hưởng khác nhau: images không còn dùng, build cache, stopped containers, unused volumes...

### Rủi ro của prune

- Stopped container có thể chứa dữ liệu tạm cần điều tra hoặc thông tin release.
- Build cache cần cho CI, xóa có thể làm build chậm/tốn băng thông.
- Volume có thể chứa dữ liệu quan trọng, kể cả khi không còn container gắn vào.
- Image chưa được gắn container có thể vẫn là artifact phục vụ rollback.
- Prune trên remote Docker Engine có thể ảnh hưởng các dự án khác.

**Không chạy bất cứ lệnh `prune` nào trong lab này.** Nếu phải dọn production, dùng inventory, owner approval, backup/retention và các filter/phạm vi đã kiểm tra.

Nguồn: [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/).

## 30. Trường hợp Docker Desktop, rootless và remote daemon

| Môi trường | Điều cần nhớ khi log làm đầy đĩa |
| --- | --- |
| Docker Engine native Linux | Data-root có thể là `/var/lib/docker` nhưng có thể tùy chỉnh; filesystem khác có thể chứa volumes/bind mounts. |
| Docker Desktop macOS/Windows | Linux VM/disk image chứa nhiều dữ liệu Engine; disk host và disk VM có thể biểu hiện khác nhau. |
| Docker rootless | Data-root và daemon config nằm trong không gian user; không mặc định dùng rootful paths. |
| Remote context | `docker logs`, `docker info` và `docker system df` hỏi **remote Engine**. |
| Windows containers | Log driver/filesystem/path và khả năng driver có thể khác Linux. |
| Rootful host systemd | `dockerd` logs và `journald` có thể dùng storage riêng cần policy của OS. |

### Một cách hỏi đúng

**Sai:** “Máy laptop của tôi còn 100 GB, tại sao Docker báo disk full?”

**Đúng:** “Docker daemon hiện điều khiển host/VM nào, partition nào đầy, và logs/image/volume/build cache chiếm bao nhiêu trong vùng dữ liệu đó?”

Không thay đổi kích thước Docker Desktop disk image hay đường dẫn data-root trên production để xử lý incident trước khi có backup và tài liệu migration tương thích.

## 31. Lab an toàn: điều kiện, quy mô và giới hạn

Lab tiếp theo tạo **hai container one-shot**, mỗi container in khoảng 5.000 dòng log dài dưới 1 KiB/dòng; lượng log **phát sinh** vào khoảng vài MiB/container và được driver xoay vòng với ngưỡng 1 MiB × 3 file.

Mục tiêu là **quan sát**, không làm đầy đĩa.

### Điều kiện

- Docker Engine local/lab ở **Linux container mode**, không phải production.
- Có quyền pull `python:3.12-alpine` hoặc image đã có trong cache.
- Có ít nhất vài trăm MiB disk trống để pull image, quản lý metadata và quay vòng log.
- Docker Engine hỗ trợ `json-file` và `local` driver/options trong tài liệu.
- Hai tên `log008-json` và `log008-local` không thuộc container khác.
- Không đang dùng remote context hoặc host phục vụ workload nhạy cảm.

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} LoggingDriver={{.LoggingDriver}}'
docker ps -a --filter name=log008-
docker image ls python
~~~

Nếu thấy tên lab đã tồn tại, **không xóa ngay**; xác minh ownership hoặc đổi prefix tên container trong mọi lệnh.

### Vì sao không dùng stress/fork bomb?

Mỗi container chỉ in **5.000 dòng cố định** rồi exit. Không có while-true, không đụng host files, không mount `docker.sock`, không làm giả log nhạy cảm, không tạo named volumes. Điều này đủ để vượt ngưỡng rotation 1m mà vẫn có phạm vi rõ.

## 32. Lab A — `json-file` với rotation có giới hạn

Trong Bash/Zsh:

~~~bash
docker run -d --name log008-json \
  --log-driver=json-file \
  --log-opt max-size=1m \
  --log-opt max-file=3 \
  python:3.12-alpine \
  python -u -c 'import sys; sys.stdout.writelines(f"lab=json seq={i:05d} " + "J"*900 + "\n" for i in range(5000))'
~~~

Nếu dùng Windows PowerShell, viết lệnh Docker thành **một dòng**, giữ nguyên đoạn Python trong single quotes:

~~~powershell
docker run -d --name log008-json --log-driver=json-file --log-opt max-size=1m --log-opt max-file=3 python:3.12-alpine python -u -c 'import sys; sys.stdout.writelines(f"lab=json seq={i:05d} " + "J"*900 + "\n" for i in range(5000))'
~~~

Lưu ý: Cách PowerShell truyền quotes cho external executables có thể khác Bash theo phiên bản/shell. Nếu Python báo `SyntaxError`, hãy xác minh/điều chỉnh quoting ở môi trường lab thay vì cố sửa policy Docker hoặc đổi sang `--privileged`.

### Bước 1 — Đợi process one-shot hoàn tất

~~~bash
docker wait log008-json
docker ps -a --filter name=log008-json
~~~

`docker wait` trả exit status của process. Với code demo đúng, dự kiến `0`. Container ở `Exited (0)` là **kết quả bình thường của one-shot**, không phải lỗi.

### Bước 2 — Xem cấu hình logging thực

~~~bash
docker inspect \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' \
  log008-json
~~~

Kỳ vọng có:

~~~text
Driver=json-file Options={"max-file":"3","max-size":"1m"}
~~~

Thứ tự key có thể khác. Nếu runtime từ chối option, đừng xem kết quả `docker run` như PASS.

### Bước 3 — Đọc vài log gần nhất

~~~bash
docker logs --tail 5 --timestamps log008-json
~~~

Mỗi record gồm `lab=json seq=...` cùng chuỗi `J`. **Đừng chạy `docker logs` không có `--tail`**: các record rất dài và lab cố ý tạo nhiều dòng.

### Bước 4 — Đọc đường dẫn, không sửa file

~~~bash
docker inspect --format 'LogPath={{.LogPath}}' log008-json
~~~

Kết quả trên rootful Linux thông thường có thể trỏ tới vùng quản lý của daemon. **Không dùng `rm`, `truncate` hoặc mở và sửa file log bên trong data-root**. Container có rotation đang được Docker quản lý.

## 33. Lab B — driver `local` có quota tương đương

Trong Bash/Zsh:

~~~bash
docker run -d --name log008-local \
  --log-driver=local \
  --log-opt max-size=1m \
  --log-opt max-file=3 \
  python:3.12-alpine \
  python -u -c 'import sys; sys.stdout.writelines(f"lab=local seq={i:05d} " + "L"*900 + "\n" for i in range(5000))'
~~~

PowerShell một dòng:

~~~powershell
docker run -d --name log008-local --log-driver=local --log-opt max-size=1m --log-opt max-file=3 python:3.12-alpine python -u -c 'import sys; sys.stdout.writelines(f"lab=local seq={i:05d} " + "L"*900 + "\n" for i in range(5000))'
~~~

Sau đó:

~~~bash
docker wait log008-local
docker inspect \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' \
  log008-local
docker logs --tail 5 --timestamps log008-local
~~~

**Quan sát mong đợi:** `Driver=local`, options `1m`/`3`, `docker logs` vẫn đọc được những dòng được giữ lại.

**Không thử đọc bằng `cat`/`jq` đường dẫn driver local.** Format không phải JSON lines và Docker daemon là bên quản lý.

### Vì sao log phát sinh lớn hơn quota nhưng container vẫn exit 0?

Driver rotation **xóa bớt lịch sử cũ**, không làm chương trình mất quyền in log mới. Vì vậy ứng dụng vẫn có thể hoàn thành 5.000 lần `writelines` trong khi storage chỉ giữ một phần những record gần nhất.

## 34. Lab C — đối chiếu retention và phát hiện log cũ đã bị xoay vòng

### Kiểm tra phân biệt

~~~bash
docker logs --tail 3 log008-json
docker logs --tail 3 log008-local
~~~

Bạn có thể xem được các dòng cuối. Cần phân tích kỹ hơn:

- Log đầu tiên `seq=00000` **có thể không còn** sau khi tạo trên 4 MiB log và quota giữ dưới ngưỡng tương ứng.
- Với `json-file` và `local`, file format/nén khác, nên **số dòng còn lại không nhất thiết bằng nhau**.
- Một record log dài, metadata và thời điểm rotate có thể ảnh hưởng ngưỡng.
- `docker logs --tail 3` là phép kiểm chứng đọc log, **không phải đo chính xác số byte trên filesystem**.

### Bảng kết quả người học tự điền

| Chỉ tiêu | `log008-json` | `log008-local` |
| --- | --- | --- |
| Driver thực tế | Sau `inspect` | Sau `inspect` |
| `max-size` | Sau `inspect` | Sau `inspect` |
| `max-file` | Sau `inspect` | Sau `inspect` |
| `docker wait` exit code | Theo runtime | Theo runtime |
| `docker logs --tail 3` hoạt động? | Có/không + lỗi | Có/không + lỗi |
| Log cũ nhất còn nhìn thấy (nếu cần) | Điều tra có giới hạn | Điều tra có giới hạn |
| Bài học | Quota/format/behavior | Quota/format/behavior |

Không đưa sẵn chính xác số dòng retained: phụ thuộc implementation, timestamp/record size, compression và phiên bản Docker.

### Không tạo thêm dữ liệu bằng cách chạy lại không kiểm soát

Mỗi lần `docker run --name ...` với tên đang tồn tại sẽ báo xung đột. **Không xoá container chỉ để chạy lại** nếu đó không phải container của lab do bạn tạo. Dùng tên mới hoặc dọn có xác minh.

## 35. Lab D — Compose quản lý rotation theo service

Tạo thư mục lab **riêng** mà bạn sở hữu:

~~~text
log008-compose-lab/
└── compose.yaml
~~~

Nội dung `compose.yaml`:

~~~yaml
name: log008demo

services:
  producer:
    image: python:3.12-alpine
    restart: "no"
    command:
      - python
      - -u
      - -c
      - |
        import sys
        for i in range(5000):
            print(f"lab=compose seq={i:05d} " + "C" * 900)
    logging:
      driver: local
      options:
        max-size: "1m"
        max-file: "3"
~~~

**Điểm thiết kế:**

- One-shot producer chạy xong thì exit, không tự restart.
- Log tối đa khoảng vài MiB phát sinh do số dòng cố định.
- `local` giữ log theo quota driver, không theo thời gian.
- Không có port, volume, host mount, secret hay dependency bên ngoài.
- Các options là **strings** để tránh sai khác kiểu dữ liệu.

### Kiểm tra và chạy

~~~bash
docker compose config
docker compose up -d
docker compose ps -a
docker compose logs --tail 5 producer
~~~

Nếu vừa start, container có thể còn running. Đợi tới lúc one-shot hoàn thành bằng cách quan sát `docker compose ps -a` thay vì tạo vòng lặp không giới hạn. Lấy container ID, kể cả exited container:

~~~bash
docker compose ps -a -q producer
~~~

Trong Bash:

~~~bash
cid=$(docker compose ps -a -q producer)
docker inspect --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' "$cid"
~~~

Trong PowerShell:

~~~powershell
$cid = docker compose ps -a -q producer
docker inspect --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' $cid
~~~

Kỳ vọng driver `local` và `max-size=1m`, `max-file=3` trong container thực. Nếu `docker compose config` pass nhưng Docker Engine không hỗ trợ driver/options, `up` vẫn có thể fail — phải xem error runtime.

## 36. Lab E — minh họa thay đổi cấu hình và recreate

Trong **thư mục Compose lab**, thử đổi:

~~~yaml
# Đoạn logging cần thay trong compose.yaml, KHÔNG phải toàn bộ file.
logging:
  driver: json-file
  options:
    max-size: "1m"
    max-file: "2"
~~~

**Quan trọng:** Giữ nguyên indentation của field `logging` dưới `services.producer`. Đoạn trên là snippet.

### Bước 1 — Kiểm tra model đã thay

~~~bash
docker compose config
~~~

### Bước 2 — Inspect container cũ trước recreate

~~~bash
docker compose ps -a -q producer
~~~

Lấy ID và inspect `HostConfig.LogConfig`, lưu giá trị. Nếu chưa recreate, container vẫn có thể giữ `local` cũ dù Compose YAML đã đổi.

### Bước 3 — Chủ động recreate trong lab

~~~bash
docker compose up -d --force-recreate
docker compose ps -a
docker compose logs --tail 5 producer
~~~

Lấy ID mới và inspect:

~~~bash
docker compose ps -a -q producer
~~~

Kỳ vọng container mới có `json-file` với quota `1m`/`2`. **Không cần sửa daemon default** trong lab để chứng minh cấu hình log là thuộc tính được chốt lúc container được tạo.

**Không ngoại suy:** Recreate production có thể làm gián đoạn request, job đang chạy hoặc mất dữ liệu writable layer. Lab producer không có state lâu dài nên có thể recreate; production cần kế hoạch.

## 37. Lab F — thử phân biệt file log nội bộ và stdout

Chạy một container one-shot không mount gì từ host:

~~~bash
docker run --rm alpine:3.21 sh -c \
  'echo "file-only" > /tmp/file.log; echo "stdout-visible"; wc -c /tmp/file.log'
~~~

`docker logs` của một container tương tự **chỉ thấy nội dung đi qua stdout/stderr**, chẳng hạn `stdout-visible` và kết quả `wc -c`. Dòng `file-only` đã ghi vào `/tmp/file.log` không tự xuất hiện trong Docker logging driver.

Nếu muốn inspect log sau khi container kết thúc, bỏ `--rm`, thêm tên lab và dọn đúng container sau khi đọc:

~~~bash
docker run --name log008-file alpine:3.21 sh -c \
  'echo "file-only" > /tmp/file.log; echo "stdout-visible"; wc -c /tmp/file.log'

docker logs --tail 5 log008-file
docker rm log008-file
~~~

Không dùng container có production data để thử; ví dụ này chỉ tạo file tạm trong writable layer của container lab.

## 38. Lab G — dọn đúng tài nguyên đã tạo

**Chỉ dọn khi đã xác minh những container/project sau thuộc lab này.** Kiểm tra:

~~~bash
docker ps -a --filter name=log008-
docker ps -a --filter label=com.docker.compose.project=log008demo
~~~

Nếu `log008-json` và `log008-local` là đúng hai container bạn vừa tạo, dọn:

~~~bash
docker rm log008-json log008-local
~~~

Vì hai container đã chạy xong, thông thường có thể xóa bằng `docker rm`; nếu chúng vẫn chạy, **không dùng `-f` tùy tiện** mà hãy chờ process one-shot hoàn tất và kiểm tra.

Trong thư mục `log008-compose-lab`:

~~~bash
docker compose ps -a
docker compose down
~~~

Nếu trước đó đã tạo `log008-file`, bạn đã xóa đúng container ở mục 37. Kiểm tra các container lab còn lại:

~~~bash
docker ps -a --filter name=log008-
docker ps -a --filter label=com.docker.compose.project=log008demo
~~~

### Những thứ không tự xóa

- Image `python:3.12-alpine`, `alpine:3.21` có thể đang được dùng bởi dự án khác.
- Named volumes/data của project khác.
- Docker daemon config hoặc log files thuộc các container không phải lab.
- Build cache của user khác.

**Không dùng** `docker system prune -a --volumes` trong bài thực hành. Cleanup đúng container giúp daemon tự quản lý/xóa dữ liệu log gắn với lifecycle của **container đã xóa**, thay vì can thiệp trực tiếp vào file bên dưới data-root.

## 39. Case study: access log làm full host sau một đợt retry

Một API chạy dưới Docker Compose. Sau khi upstream chậm, client retry nhiều lần và API in một dòng dài cho mỗi request. Host có 30 replicas và daemon default `json-file` chưa bật rotation.

### Triệu chứng

~~~text
03:00  API error rate tăng
03:05  Log volume tăng mạnh
03:30  Free disk giảm nhanh
04:00  Pull image mới lỗi: no space left on device
04:05  Một số container không tạo được file tạm
~~~

### Sai lầm thường gặp

- Chỉ tăng disk nhưng không giảm retry storm/log spam.
- Chỉnh `daemon.json`, restart daemon và nghĩ mọi container cũ đã có quota.
- Dùng `rm -f` xóa trực tiếp `*-json.log` đang được daemon quản lý.
- Chạy `docker system prune -a --volumes` mà chưa kiểm kê DB/rollback artifacts.
- Bật `mode=non-blocking` mà không theo dõi nguy cơ mất log.

### Cách xử lý có kiểm soát

1. Xác nhận đúng host/partition và phân biệt stdout logs với writable layers/volumes.
2. Ghi nhận các container có log rate tăng, trạng thái errors/restarts và thời điểm upstream sự cố.
3. Giảm log debug trùng lặp, giới hạn client retry/backoff nếu được phép.
4. Áp dụng cấu hình `local` hoặc `json-file` rotation theo policy **trên container được tạo mới**.
5. Recreate các service theo rollout plan; xác nhận `HostConfig.LogConfig` của container mới.
6. Đặt alert cho disk headroom và log bytes/sec; gửi log quan trọng về backend có retention.
7. Hậu kiểm capacity: không chỉ tăng đĩa mà phải tính N × quota và tốc độ phát.

**Tiêu chí thành công:** Host không tiếp tục mất disk vô hạn do driver, ứng dụng đáp ứng SLO, error retry storm được khắc phục, các log cần điều tra còn được giữ theo chính sách.

## 40. Case study: log collector từ xa ngừng hoạt động

Một đội chuyển từ `json-file` sang remote logging driver để giảm local disk usage. Sau đó collector mất kết nối.

Tùy driver/mode/runtime:

- Ứng dụng có thể **bị block khi ghi stdout/stderr** nếu driver không nhận kịp.
- Với `mode=non-blocking`, ứng dụng có thể tiếp tục nhưng **log mới bị drop** khi buffer đầy.
- Docker dual logging cache **không phải đảm bảo log vẫn được lưu** nếu remote write fail.
- Collector có thể tích tụ backlog/chi phí hoặc bỏ record sau khi phục hồi.

### Hai loại “thành công” khác nhau

| Điều cần đo | Kết quả mong muốn |
| --- | --- |
| Ứng dụng availability | Request/job không bị đình trệ ngoài mức chấp nhận. |
| Logging completeness | Audit/debug events được nhận và xác minh theo mức bảo đảm đã cam kết. |

Nếu dùng non-blocking để ưu tiên latency của API, phải thừa nhận tradeoff **có thể mất log**. Với giao dịch có nghĩa vụ ghi dấu kiểm toán, thiết kế event/audit store bền vững, không chỉ dựa vào một log driver best-effort.

### Điều cần kiểm tra trong incident

1. Error logs của Docker daemon/driver và collector.
2. Network/TLS/auth/quota của remote destination.
3. Số bản ghi gửi/nhận/dropped nếu hệ thống có metrics.
4. Log readback bằng `docker logs` có phải từ cache và chỉ chứa log gần đây?
5. Backpressure có liên quan tăng latency ứng dụng không?
6. Chính sách retry/buffer/backfill có thực sự phù hợp yêu cầu dữ liệu không?

Không tắt authentication hoặc ghi logs ra Internet không mã hóa để “khôi phục nhanh” collector.

## 41. Case study: file logs ứng dụng tăng nhưng Docker log driver đã có rotation

Một image chạy:

~~~text
app -> stdout: một vài dòng startup
app -> /data/app.log: hàng nghìn dòng mỗi phút
~~~

Container dùng `local` với `max-size=10m`, `max-file=3`. `docker logs` vẫn ngắn, nhưng volume `/data` tiếp tục phình ra.

### Vì sao?

Docker logging driver chỉ nhận stdout/stderr **được container runtime đưa tới nó**. File `/data/app.log` là dữ liệu của volume; Docker `max-size` không làm rotate file đó.

### Giải pháp

- Nếu phù hợp, cấu hình app ghi log ra stdout/stderr và để Docker/collector quản lý.
- Nếu ứng dụng bắt buộc ghi file, dùng rotation/retention ở **đúng owner**: app/agent/volume manager, với chính sách giữ dữ liệu.
- Nếu dùng log shipper tail file, kiểm soát file rotation, inode handles, checkpoint và việc đọc sau rotate.
- Đo dung lượng đúng volume/partition; không kết luận từ `docker system df` hoặc `docker logs` đơn lẻ.
- Bảo vệ audit log, tránh xóa file không có backup hoặc quyền được cấp.

**Bài học:** Một cấu hình `local` đúng không thể sửa mọi vấn đề disk do container; phải phân biệt **container stream logs** với **application data**.

## 42. Case study: đổi daemon default nhưng lỗi vẫn lặp trên container cũ

Trước một incident:

~~~text
web-1: LogConfig json-file, không có max-size
web-2: LogConfig json-file, không có max-size
~~~

Nhóm vận hành đổi daemon default sang `local` và restart daemon. Khi kiểm tra `docker info`, `LoggingDriver=local` nhưng `web-1`, `web-2` vẫn giữ `json-file`.

### Nguyên nhân

**Logging config được chốt khi container được tạo.** Driver default mới chỉ dành cho container mới (hoặc những container cũ đã được recreate).

### Cách giải quyết

1. Thu thập baseline `docker inspect .HostConfig.LogConfig` của các container.
2. Xem Compose/CI có `logging.driver` override daemon default không.
3. Lập kế hoạch recreate service một cách có kiểm soát: readiness, drain, persistent state, restart/rollback.
4. Sau rollout, đối chiếu container ID mới và LogConfig.
5. Theo dõi disk growth và log retrieval thực; không chỉ tin `docker info`.

**Không dùng `docker restart web-1` hoặc restart daemon thay cho recreate.** Nó dừng và khởi động lại **cùng container** với LogConfig đã được tạo trước đó.

## 43. Quy trình thay đổi chính sách logging trong production

Một thay đổi logging policy có thể ảnh hưởng **dữ liệu quan sát**, **tốc độ ứng dụng**, **hệ thống collector** và **khả năng phục hồi**. Nên review như một deployment change:

| Giai đoạn | Việc cần làm | Bằng chứng |
| --- | --- | --- |
| **Discovery** | Liệt kê driver/options hiện tại theo container, xác định top talkers. | Docker inspect, log rate, free disk. |
| **Design** | Chọn local quota, retention remote, blocking/non-blocking, backup/audit. | Capacity calculation, policy review. |
| **Compatibility** | Kiểm tra collector, Kubernetes/Compose integration, Docker Engine version. | Lab runbook/test results. |
| **Preflight** | Kiểm tra host data-root, disk free/inodes, logs nhạy cảm, rollback. | Change approval/backup. |
| **Deployment** | Thay daemon default hoặc Compose service logging, có kế hoạch recreate. | Versioned config, new container IDs. |
| **Verification** | Inspect LogConfig, đọc log qua driver/collector, kiểm tra app health. | Evidence theo digest/release. |
| **Monitoring** | Alert disk, log drops, collector lag, service errors. | Dashboard và log retention reports. |
| **Follow-up** | Xác nhận container cũ đã được migrate, tránh config drift. | Inventory trạng thái sau rollout. |

### Vì sao có thể phải chia giai đoạn?

Một host có hàng trăm containers không thể recreate tất cả không có kiểm soát. Hãy chuyển từng service/nhóm host, theo dõi log loss, disk pressure và availability rồi mới mở rộng. Với workloads stateful, cần kiểm soát dữ liệu trong volumes/writable layer và backup trước thao tác có tính phá hủy.

### Cảnh báo tương thích

Một số hệ thống giám sát kỳ vọng `json-file` hoặc một đường log cụ thể. Chuyển sang `local` có thể phá collector đọc trực tiếp file cũ. Phương án bền vững là tích hợp qua API/driver được Docker hỗ trợ hoặc một logging pipeline được kiểm thử, không sửa file log nội bộ của Docker.

## 44. Bảng troubleshooting

| Triệu chứng | Giả thuyết cần kiểm tra | Hành động/bằng chứng |
| --- | --- | --- |
| Docker host báo `no space left on device` | Block space hoặc inodes hết. | `df -h`, `df -i`, đúng daemon/data-root. |
| `docker system df` báo ít nhưng disk vẫn đầy | Logs, host journal, bind mount, filesystem khác không được tính đủ. | Đo đúng filesystem, driver path, host monitoring. |
| Container `json-file` không ngừng tăng log | Thiếu `max-size`, default unlimited. | Inspect `HostConfig.LogConfig`, recreate có rotation. |
| Đã đặt `max-file=3` nhưng vẫn tăng | Không có `max-size` dương nên không rotate. | Kiểm tra cả hai options. |
| Đã đổi `daemon.json` nhưng container cũ vẫn không rotate | Config mặc định không áp hồi tố. | Inspect ID/LogConfig; plan recreate. |
| `docker info` hiển thị `local` nhưng container dùng `json-file` | Per-container/Compose override hoặc container cũ. | Inspect container, Compose config. |
| `docker logs` trả rất nhiều dữ liệu | Mặc định in toàn bộ retained logs. | Dùng `--tail`, `--since`, `--until`. |
| `docker logs` trống với `none` | Driver bỏ log. | Chọn driver phù hợp khi tạo container; không có log cũ để lấy lại. |
| `docker logs` lỗi với remote driver | Driver không hỗ trợ read hoặc dual cache tắt. | Đọc collector, xem cache configuration. |
| Dual logging cache trống khi remote lỗi | Cache không bảo đảm ghi khi remote write thất bại. | Đọc daemon/driver error và delivery policy. |
| `mode=non-blocking` nhưng log mất dòng | Buffer đầy, log bị drop. | Đo log drop/throughput, tăng khả năng xử lý hoặc chọn semantics khác. |
| `mode=blocking` làm app chậm | Driver/network/log backend tạo backpressure. | Xem latency, driver errors, collector, thay thiết kế có kiểm soát. |
| Log của app nằm trong `/data/app.log` | Không đi qua stdout/stderr. | Kiểm tra app config, volume/file rotation. |
| `local` log không phải JSON | Driver dùng custom format. | Dùng `docker logs`, không parse file trực tiếp. |
| Log vẫn lớn sau giảm `max-size` trong Compose | Container chưa recreate hoặc override sai. | `docker compose config`, IDs, inspect LogConfig mới. |
| `journald` chiếm dung lượng | Journal retention không được cấu hình phù hợp. | `journalctl --disk-usage`, OS policy. |
| Đĩa đã full khi xoay vòng | Đã không còn headroom, có overhead và write errors. | Incident runbook/controlled cleanup, mở rộng storage theo approval. |
| Xóa file Docker log nhưng disk free không tăng | File còn được daemon mở; inode/storage semantics. | Không tiếp tục xóa; OS admin xử lý theo runbook. |
| Image build lỗi `no space left on device` | Build cache/images/logs/volumes cùng filesystem. | `docker system df -v` và host disk metrics. |
| Log file chứa secrets | App log payload/env/labels nhạy cảm. | Incident response, token rotation, redaction và access review. |
| Cleanup xóa mất database volume | Dùng prune/down -v không kiểm soát. | Stop cleanup, recovery từ backup; tránh prune chung. |
| Linux Docker host còn chỗ nhưng Desktop báo thiếu | Disk image/VM quota không giống host free. | Docker Desktop backend/disk settings, không tự xóa file VM. |
| Một container đột ngột log hàng MB/giây | Crash-loop/retry storm/verbosity tăng. | Application errors, restart count, traffic, rate control. |

### Quy trình quyết định ngắn

1. Xác định **đúng filesystem, daemon, container và owner**.
2. Phân loại logs vs application files vs images/cache/volumes.
3. Xem `LogConfig`, driver defaults và container recreation history.
4. Đánh giá khả năng giữ log, mức mất log chấp nhận, collector retention.
5. Giảm log rate tại nguồn, đặt quota/retention đúng nơi, điều phối thay đổi.
6. Xác minh bằng runtime inspect, log readback và disk metrics sau rollout.

## 45. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `json-file` mặc định có thể làm host hết đĩa?

*Gợi ý:* `max-size` mặc định không giới hạn; không có rotation nếu không cấu hình.

**Câu 2.** Đặt `max-file=3` mà không đặt `max-size` có giới hạn logfile `json-file` không?

*Gợi ý:* Không; `max-file` chỉ hữu hiệu khi có `max-size` dương.

**Câu 3.** Driver `local` có mặc định rotate không?

*Gợi ý:* Có; Docker Docs mô tả `20m` × `5`, nén file đã rotate.

**Câu 4.** `docker logs` có thể đọc driver `local` không?

*Gợi ý:* Có với Engine hỗ trợ; không cần đọc file nội bộ.

**Câu 5.** Thay `log-driver` trong daemon.json rồi restart daemon có đổi driver của container cũ?

*Gợi ý:* Không. Phải recreate container để nhận cấu hình mới.

**Câu 6.** Các giá trị `max-file` trong `daemon.json` nên có kiểu JSON gì?

*Gợi ý:* String, ví dụ `"3"`.

**Câu 7.** Tại sao `docker system df` không nên dùng làm bằng chứng duy nhất cho vấn đề log?

*Gợi ý:* Không phản ánh đầy đủ mọi stdout driver logs, bind mounts, host journal và filesystem.

**Câu 8.** App chỉ ghi `/data/error.log`; `max-size` của Docker driver có xoay vòng file đó không?

*Gợi ý:* Không. File logs có lifecycle và owner riêng.

**Câu 9.** Có nên dùng `rm -f` trực tiếp trên `*-json.log` đang được daemon quản lý?

*Gợi ý:* Không. Dễ gây lỗi logger, mất evidence và rủi ro file descriptors.

**Câu 10.** `max-size=10m` và `max-file=3` có bảo đảm logs được giữ đúng 7 ngày không?

*Gợi ý:* Không. Rotation theo size/number, retention theo thời gian còn phụ thuộc log rate.

**Câu 11.** Khi dùng remote driver, vì sao `docker logs` đôi khi vẫn đọc được?

*Gợi ý:* Docker có thể dùng dual logging local cache nếu driver không hỗ trợ đọc trực tiếp.

**Câu 12.** Dual logging cache có bảo đảm không mất log nếu collector lỗi không?

*Gợi ý:* Không. Cần xem remote write failure và buffering limitations.

**Câu 13.** `mode=non-blocking` giải quyết được điều gì và đánh đổi gì?

*Gợi ý:* Giảm việc app bị block do logger chậm, đổi lại buffer đầy có thể drop log.

**Câu 14.** `docker info .LoggingDriver` và `docker inspect .HostConfig.LogConfig.Type` trả cùng một ý nghĩa?

*Gợi ý:* Không. Một cái là daemon default, cái kia là cấu hình của container cụ thể.

**Câu 15.** Khi dùng Docker Desktop trên macOS, file log Docker nhất thiết nằm trực tiếp ở `/var/lib/docker` của macOS?

*Gợi ý:* Không. Linux container runtime thường nằm trong VM/backend của Desktop.

**Câu 16.** `df -h` báo còn block trống nhưng daemon vẫn báo hết chỗ. Có thể kiểm tra gì?

*Gợi ý:* Inodes (`df -i`), quota, partition/data-root khác và runtime storage limits.

**Câu 17.** Bài lab tạo 5.000 log records nhưng chỉ đọc được một phần. Đây có chắc là lỗi ứng dụng?

*Gợi ý:* Không. Rotation cố ý bỏ log cũ khi vượt local retention.

**Câu 18.** Vì sao không chạy `docker system prune --volumes` theo phản xạ khi disk alert?

*Gợi ý:* Có thể xóa dữ liệu/rollback artifacts ngoài phạm vi, không sửa được nguyên nhân log rate.

## 46. Checklist triển khai và vận hành logging an toàn

- [ ] Xác định rõ Docker context/daemon, Engine version và `DockerRootDir`.
- [ ] Biết app ghi stdout/stderr hay file nội bộ/volume/bind mount.
- [ ] Mỗi container có logging driver và options được kiểm tra bằng `docker inspect`.
- [ ] Nếu dùng `json-file`, cấu hình `max-size` dương và `max-file` phù hợp.
- [ ] Nếu dùng `local`, hiểu default rotation/compression và có quota theo workload.
- [ ] Không dùng mặc định `json-file` unlimited trên host có dịch vụ log-heavy mà không có capacity plan.
- [ ] Tất cả `log-opts` trong `daemon.json` dùng string JSON.
- [ ] Cấu hình Compose `logging.driver/options` rõ ràng khi cần khác daemon default.
- [ ] Biết daemon default thay đổi chỉ có hiệu lực với container tạo mới.
- [ ] Có quy trình recreate/rollout an toàn và kiểm tra ID/LogConfig mới.
- [ ] Không can thiệp thủ công vào log files Docker do daemon quản lý.
- [ ] Không dùng `docker logs` không giới hạn khi đang xử lý container có log rất lớn.
- [ ] App log rate được đo và giới hạn; không log secrets/tokens/payload nhạy cảm.
- [ ] Có structured logs, timestamp, severity và correlation IDs phù hợp.
- [ ] Có budget theo N containers × max-size × max-file, cộng headroom và storage khác.
- [ ] Đo free disk/inodes, log bytes/sec, log dropped, collector errors và restart loops.
- [ ] Log retention theo thời gian được thực hiện ở backend hỗ trợ, không giả định rotation tương đương.
- [ ] Remote logger có TLS/auth, retry/outage policy và local cache budget phù hợp.
- [ ] Blocking/non-blocking được chọn theo mức chấp nhận latency và log loss.
- [ ] Với audit events bắt buộc, có durable storage/ack semantics ngoài best-effort stdout.
- [ ] Build cache, images, volumes và application file logs có owner/cleanup policies riêng.
- [ ] Không chạy `prune`/`down -v`/`system prune --volumes` nếu chưa kiểm kê, backup, phê duyệt.
- [ ] Docker Desktop/rootless/remote/Windows backend được đánh giá đúng filesystem và tool compatibility.
- [ ] Test rotation trên local/staging với log volume có giới hạn trước rollout.
- [ ] Xác minh log vẫn truy xuất được từ `docker logs`/collector sau đổi driver.
- [ ] Alert disk free sớm, trước khi đạt 100% hoặc hết inode.
- [ ] Có runbook incident bảo toàn evidence và phân loại đúng nguồn đầy đĩa.
- [ ] Sau incident, lưu nguyên nhân, thay đổi policy và kiểm chứng chống tái diễn.

## 47. Tổng kết

**Xoay vòng nhật ký là một kiểm soát vận hành thiết yếu cho Docker Engine.** Khi container ghi nhiều stdout/stderr, `json-file` mặc định không có giới hạn kích thước sẽ tạo nguy cơ đầy disk. Hai hướng phổ biến là dùng `json-file` với `max-size`/`max-file` hoặc chuyển sang `local` có rotation và compression mặc định.

Tuy nhiên, điều quan trọng không chỉ là chọn một driver: **phải xác nhận đúng Docker daemon, container thực, tốc độ phát log, storage backend và chính sách retention**. Thay đổi default ở `daemon.json` chỉ áp dụng cho containers được tạo mới. Trong Compose, `logging` nằm trên service và thay đổi cần được triển khai bằng recreate có kiểm soát.

**Không đồng nhất** Docker stdout log với file log trong volume, images/build cache hoặc host journal. Khi disk alert, hãy xác định nguồn bằng `docker info`, `docker inspect`, `docker system df`, `df` và telemetry, rồi xử lý đúng tầng. Tránh xóa trực tiếp file log Docker đang mở hoặc dọn volumes không kiểm soát.

Quy trình đáng nhớ: **quan sát nguồn log → đặt retention/quota → triển khai cho container mới → kiểm tra LogConfig → thử log retrieval → đo disk headroom → giám sát log loss và incident signals**. Với production cần lưu nhật ký dài hạn hoặc có nghĩa vụ audit, bổ sung log backend bền vững, phân quyền, truy xuất, thời gian lưu và đánh giá rủi ro mất log.

## Tài liệu tham khảo chính thức

- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): driver mặc định, `daemon.json`, override container và blocking/non-blocking.
- [Docker Docs — JSON File logging driver](https://docs.docker.com/engine/logging/drivers/json-file/): `max-size`, `max-file`, `compress` và cảnh báo không chỉnh sửa file bằng công cụ ngoài.
- [Docker Docs — Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/): rotation mặc định `20m`/`5` và compression.
- [Docker Docs — Use docker logs with remote logging drivers](https://docs.docker.com/engine/logging/dual-logging/): dual logging cache, quota, `cache-disabled` và giới hạn khi remote failures.
- [Docker Docs — View container logs](https://docs.docker.com/engine/logging/): stdout/stderr và sự khác biệt khi ứng dụng ghi file.
- [Docker Docs — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): `--tail`, `--since`, `--follow`, `--timestamps`.
- [Docker Docs — Docker daemon configuration overview](https://docs.docker.com/engine/daemon/): các vị trí `daemon.json`, rootless/Windows và xung đột flag.
- [Docker Docs — Compose container specification: logging](https://docs.docker.com/reference/compose-file/container-spec/#logging): `logging.driver` và `logging.options`.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `HostConfig.LogConfig`, `LogPath` và metadata container.
- [Docker Docs — docker system df](https://docs.docker.com/reference/cli/docker/system/df/): phân tích dung lượng image, container, volume và build cache.
- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): phạm vi cleanup và rủi ro ảnh hưởng dữ liệu.
- [Docker Docs — Linux post-installation logging configuration](https://docs.docker.com/engine/install/linux-postinstall/): các lựa chọn giảm nguy cơ log làm cạn đĩa.
- [Docker Docs — Docker Desktop Engine settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): cấu hình Engine trong Docker Desktop.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): đường dẫn daemon, dữ liệu và giới hạn của rootless Engine.
- [systemd documentation — journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html): `SystemMaxUse`, `RuntimeMaxUse` và chính sách journal storage.
