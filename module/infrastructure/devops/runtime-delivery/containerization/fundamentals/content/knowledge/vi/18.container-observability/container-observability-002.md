# Thu thập stdout hoặc stderr bằng docker logs

Container thường chạy một tiến trình chính. Khi tiến trình ghi thông tin ra standard output (stdout) hoặc standard error (stderr), Docker có thể thu thập các dòng này thông qua logging driver để người vận hành xem lại bằng `docker logs`. Cách làm này giúp ứng dụng gửi log ra luồng chuẩn thay vì tự quản lý file log bên trong filesystem của container.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu vòng đời container, runtime, image và cách quan sát ứng dụng đang chạy. Bài học này tập trung vào đường đi của stdout/stderr, cách sử dụng `docker logs`, vai trò của logging driver, giới hạn lưu trữ và cách xử lý khi log không xuất hiện như mong đợi.

## 1. stdout và stderr là gì?

Một tiến trình trên Unix/Linux thường có ba file descriptor chuẩn:

| File descriptor | Tên | Mục đích |
|---|---|---|
| 0 | stdin | Dữ liệu đầu vào |
| 1 | stdout | Kết quả hoặc thông tin đầu ra thông thường |
| 2 | stderr | Thông báo lỗi, cảnh báo và chẩn đoán |

Ứng dụng có thể ghi log thông tin vận hành vào stdout và ghi lỗi vào stderr. Docker Engine thu thập hai luồng này từ tiến trình trong container rồi chuyển bản ghi cho logging driver được cấu hình.

Ví dụ ứng dụng:

~~~python
import sys

print("server started", flush=True)
print("database connection failed", file=sys.stderr, flush=True)
~~~

Khi chạy trong container, hai dòng có thể được xem bằng:

~~~bash
docker logs api
~~~

Lệnh `docker logs` hiển thị nội dung stdout và stderr mà logging driver cung cấp. CLI thường trình bày chúng trong cùng một output theo thứ tự nhận được; lệnh không có tùy chọn phổ biến để chỉ lọc riêng stdout hoặc riêng stderr.

Việc phân luồng vẫn hữu ích: logging driver lưu metadata stream, và hệ thống thu thập log có thể dùng trường stream để phân loại nếu backend giữ lại metadata đó. Nếu cần phân biệt mức log như INFO, WARN, ERROR, ứng dụng nên phát ra log có cấu trúc và trường level rõ ràng thay vì chỉ dựa vào stdout/stderr.

## 2. Đường đi của log trong container

Mô hình tổng quát:

~~~mermaid
flowchart LR
    A[Ứng dụng trong container] --> B[stdout / stderr]
    B --> C[Docker Engine]
    C --> D[Logging driver]
    D --> E[Log storage hoặc backend]
    E --> F[docker logs hoặc hệ thống quan sát]
~~~

Các bước:

1. Ứng dụng ghi bytes ra stdout hoặc stderr.
2. Runtime/container plumbing chuyển dữ liệu của tiến trình tới Docker Engine.
3. Engine gắn metadata như thời gian và stream rồi gửi bản ghi cho logging driver.
4. Driver lưu cục bộ hoặc chuyển tiếp tới backend như journald, syslog, Fluentd hay dịch vụ log bên ngoài.
5. `docker logs` đọc lại log nếu driver và cấu hình hỗ trợ truy xuất.

Docker không tự hiểu nội dung ứng dụng ghi ra. Nếu ứng dụng ghi chuỗi không có timestamp, level hoặc request ID, người vận hành sẽ có ít ngữ cảnh hơn khi điều tra.

## 3. Vì sao ứng dụng container nên ghi log ra stdout/stderr?

Mô hình container thường xem container là đơn vị chạy một tiến trình hoặc một workload có vòng đời rõ ràng. Đưa log ra stdout/stderr có một số lợi ích:

- Log gắn với vòng đời container, không phụ thuộc việc quản lý file trong writable layer.
- Có thể xem log bằng Docker CLI mà không cần mở shell vào container.
- Logging driver có thể chuyển log đến backend tập trung.
- Ứng dụng không cần tự xoay vòng file log nếu nền tảng đã đảm nhận việc đó.
- Container mới có thể thay container cũ mà quy trình thu thập log vẫn nhất quán.
- CI, staging và production có thể dùng chung cách thu thập log.

Ứng dụng nên ghi log ra stdout/stderr trực tiếp hoặc dùng logging framework được cấu hình để ghi tới các stream này. Tránh ghi log chỉ vào file trong container rồi kỳ vọng `docker logs` tự đọc file đó.

## 4. Chạy container và xem log cơ bản

Tạo container ví dụ:

~~~bash
docker run -d --name log-demo alpine:3.20 \
  sh -c 'i=0; while [ "$i" -lt 5 ]; do echo "info event=$i"; echo "warning event=$i" >&2; i=$((i+1)); sleep 2; done'
~~~

Xem log:

~~~bash
docker logs log-demo
~~~

Container có thể đã kết thúc khi vòng lặp hoàn tất. Docker vẫn cho phép đọc log của container đã dừng miễn là container object và log còn tồn tại.

Xem trạng thái:

~~~bash
docker ps -a --filter name=log-demo
~~~

Xóa container sau khi thực hành:

~~~bash
docker rm log-demo
~~~

Sau khi container bị xóa, `docker logs` không còn đọc được log qua container đó. Nếu cần lưu lâu dài, phải chuyển log sang backend có retention phù hợp trước khi xóa container.

## 5. Các tùy chọn thường dùng của docker logs

| Tùy chọn | Chức năng |
|---|---|
| `-f`, `--follow` | Tiếp tục theo dõi log mới |
| `--tail N` | Chỉ hiển thị N dòng cuối |
| `--since` | Chỉ lấy log từ một thời điểm hoặc khoảng thời gian trở lại |
| `--until` | Giới hạn đến một thời điểm |
| `-t`, `--timestamps` | Thêm timestamp do Docker cung cấp |
| `--details` | Hiển thị metadata bổ sung nếu logging driver cung cấp |

Xem 100 dòng cuối:

~~~bash
docker logs --tail 100 api
~~~

Theo dõi log mới:

~~~bash
docker logs --follow api
~~~

Theo dõi và chỉ tải trước 50 dòng gần nhất:

~~~bash
docker logs --follow --tail 50 api
~~~

Xem log trong 15 phút gần đây, có timestamp:

~~~bash
docker logs --since 15m --timestamps api
~~~

Giới hạn một khoảng thời gian cụ thể:

~~~bash
docker logs \
  --since "2026-12-01T08:00:00" \
  --until "2026-12-01T08:30:00" \
  --timestamps api
~~~

`--since` và `--until` chấp nhận thời gian tương đối hoặc định dạng thời gian được Docker hỗ trợ, chẳng hạn RFC3339. Khi đối chiếu log giữa nhiều host, cần chú ý múi giờ và đồng bộ đồng hồ.

## 6. Xem log theo container, service và project

`docker logs` nhận container name hoặc container ID:

~~~bash
docker logs payments-api-1
~~~

Với Docker Compose, có thể xem log theo service:

~~~bash
docker compose logs api
docker compose logs --follow --tail 100 api
~~~

Nếu service có nhiều replica, `docker compose logs api` có thể gộp log từ các container thuộc service. Khi cần cô lập một replica, liệt kê container:

~~~bash
docker compose ps api
~~~

Sau đó dùng `docker logs` với container ID hoặc tên cụ thể. Điều này hữu ích khi chỉ một replica lỗi hoặc có một instance restart liên tục.

Trong môi trường Swarm hoặc Kubernetes, cách truy xuất log có thể khác tùy runtime, node và hệ thống điều phối. Không giả định lệnh Compose hoặc Docker CLI trên một host tự truy vấn log của mọi node trong cluster.

## 7. Timestamp và metadata

Thêm timestamp:

~~~bash
docker logs --timestamps api
~~~

Timestamp do Docker cung cấp giúp xác định thời điểm log được nhận ở lớp container logging. Ứng dụng cũng có thể ghi timestamp riêng trong nội dung log. Hai thời điểm có thể khác nhau do buffering, timezone, clock skew hoặc xử lý bất đồng bộ.

Nếu logging driver được cấu hình để gắn metadata như label hoặc environment attribute, `--details` có thể hiển thị metadata đó:

~~~bash
docker logs --details api
~~~

Chỉ bật metadata thật sự cần thiết. Không đưa secret, token hoặc dữ liệu nhạy cảm vào label/environment chỉ để tiện truy vấn log.

## 8. Phân biệt stdout/stderr khi xem log

Docker nhận diện stream nguồn của từng bản ghi. Tuy nhiên, lệnh `docker logs` thường in cả hai stream ra cùng terminal và không có tùy chọn CLI chung để chỉ lấy stdout hoặc stderr.

Khi cần phân loại rõ hơn:

- Ghi log có cấu trúc JSON với trường `level`, `message`, `timestamp`, `service` và `request_id`.
- Giữ metadata stream nếu logging driver/backend hỗ trợ.
- Dùng log collector có khả năng tách stdout và stderr.
- Tránh dùng TTY nếu cần giữ riêng metadata stream.

Khi chạy container với TTY, ví dụ `docker run -t` hoặc Compose `tty: true`, stdout và stderr có thể được hợp nhất thành một luồng terminal. Khi đó, ranh giới stream có thể không còn được giữ để phân loại như khi chạy không TTY.

Trong môi trường server thông thường, không cần bật `-t` hoặc `tty: true` chỉ để log hiển thị. Chỉ cấp TTY cho workload thực sự cần terminal tương tác.

## 9. Ứng dụng ghi log vào file thì sao?

Giả sử ứng dụng ghi log vào:

~~~text
/var/log/app/application.log
~~~

Lệnh sau không tự đọc file đó:

~~~bash
docker logs api
~~~

Docker logs lấy stream stdout/stderr được logging driver thu thập, không quét filesystem của container để tìm mọi file có đuôi `.log`.

Các lựa chọn xử lý:

1. Cấu hình ứng dụng ghi log ra stdout/stderr.
2. Dùng agent/collector đọc file log và chuyển tới backend.
3. Dùng tiến trình phụ phù hợp để forward file log sang stdout/stderr nếu kiến trúc yêu cầu.

Không nên chạy `tail -f` như tiến trình chính chỉ để giữ container sống nếu ứng dụng thực tế đã thoát. Nếu buộc phải forward file, cần xử lý rotation, file rename, quyền truy cập và tín hiệu dừng đúng cách.

Ví dụ shell entrypoint chuyển output của ứng dụng:

~~~sh
#!/bin/sh
set -eu
exec /app/server
~~~

Lệnh `exec` thay shell bằng tiến trình ứng dụng, giúp tiến trình trở thành PID 1 của container và stdout/stderr được kết nối trực tiếp với runtime. Nếu redirect output sang file, ví dụ `/app/server > /var/log/app.log 2>&1`, log sẽ không xuất hiện qua `docker logs` trừ khi có thành phần khác forward chúng.

## 10. Logging driver là gì?

Logging driver quyết định Docker xử lý log container như thế nào. Driver có thể ghi log cục bộ hoặc chuyển log tới hệ thống khác.

Một số driver thường gặp:

| Driver | Đặc điểm |
|---|---|
| `json-file` | Lưu log cục bộ dưới dạng JSON; là default phổ biến trên Docker Engine nếu không đổi cấu hình |
| `local` | Lưu log cục bộ theo định dạng tối ưu cho Docker, có rotation mặc định để hạn chế dung lượng |
| `journald` | Gửi log tới systemd journal |
| `syslog` | Gửi log tới syslog daemon/server |
| `fluentd` | Chuyển log tới Fluentd |
| `gelf` | Gửi log theo GELF tới hệ thống hỗ trợ |
| `awslogs` | Gửi log tới Amazon CloudWatch Logs |
| `splunk` | Gửi log tới Splunk HTTP Event Collector |
| `none` | Không lưu log bằng logging driver của Docker |

Danh sách driver và khả năng hỗ trợ phụ thuộc phiên bản Docker Engine và nền tảng. Driver được cấu hình ở cấp daemon hoặc ghi đè cho từng container.

## 11. Kiểm tra logging driver đang dùng

Xem driver mặc định của Docker daemon:

~~~bash
docker info --format '{{.LoggingDriver}}'
~~~

Xem driver của một container cụ thể:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api
~~~

Xem cả driver và options:

~~~bash
docker inspect --format '{{json .HostConfig.LogConfig}}' api
~~~

Container có thể dùng driver khác với mặc định daemon nếu lúc tạo đã chỉ định `--log-driver` hoặc cấu hình `logging:` trong Compose. Đổi default daemon không tự đổi logging driver của container đã tồn tại.

## 12. Cấu hình json-file và giới hạn dung lượng

Driver `json-file` lưu bản ghi log cục bộ dưới dạng JSON. Nếu không cấu hình rotation, log có thể tăng dung lượng theo thời gian và làm đầy disk.

Ví dụ tạo container với giới hạn file log:

~~~bash
docker run -d --name api \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  example/api:1.0
~~~

Trong ví dụ:

- `max-size=10m`: giới hạn kích thước mỗi file log theo tùy chọn driver.
- `max-file=3`: giữ tối đa ba file theo cơ chế rotation.

Các giá trị `log-opt` thường được truyền dưới dạng chuỗi. Hành vi rotation và compression phụ thuộc driver/version; kiểm tra tài liệu Docker tương ứng.

Có thể đặt mặc định cho daemon trong `/etc/docker/daemon.json` trên Linux Engine:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
~~~

Sau khi thay cấu hình daemon, cần áp dụng theo quy trình quản trị host. Mặc định logging driver mới chỉ áp dụng cho container được tạo sau khi cấu hình có hiệu lực; container hiện có cần được recreate để dùng driver/options mới.

Không chỉnh sửa trực tiếp file JSON log trong thư mục nội bộ Docker khi daemon đang quản lý chúng. Dùng Docker CLI và cấu hình driver để quản lý log.

## 13. Driver local và rotation

Driver `local` được thiết kế để lưu log cục bộ hiệu quả và tự xoay vòng theo mặc định. Có thể cấu hình dung lượng và số file:

~~~bash
docker run -d --name api \
  --log-driver local \
  --log-opt max-size=20m \
  --log-opt max-file=5 \
  example/api:1.0
~~~

Driver local thường là lựa chọn phù hợp khi cần log cục bộ và muốn có rotation mà không phải tự thiết lập nhiều tùy chọn. Tuy nhiên, vẫn cần đặt retention phù hợp với dung lượng host và yêu cầu điều tra.

Không nên coi log local là kho lưu trữ dài hạn. Khi container bị xóa, log cục bộ liên quan có thể bị xóa cùng tài nguyên container. Với yêu cầu audit hoặc retention dài, chuyển log sang backend tập trung.

## 14. Journald và remote logging drivers

Nếu dùng journald:

~~~bash
docker run -d --name api \
  --log-driver journald \
  example/api:1.0
~~~

Có thể truy vấn log bằng công cụ của systemd, ví dụ:

~~~bash
sudo journalctl CONTAINER_NAME=api
~~~

Tên trường journal phụ thuộc phiên bản và cấu hình driver; có thể cần lọc theo container ID hoặc metadata thực tế. Kiểm tra `journalctl` trên host thay vì giả định mọi nhãn đều giống nhau.

Với driver remote như Fluentd, Syslog hoặc CloudWatch, Docker chuyển log tới backend tương ứng. Cần kiểm tra:

- Backend có sẵn sàng khi container khởi động không.
- Kết nối mạng, TLS, xác thực và quyền gửi log.
- Buffer và retry khi backend gián đoạn.
- Chính sách retention, index, partition và chi phí lưu trữ.
- Metadata container/service được gắn vào bản ghi.

Một số remote logging driver có thể dùng dual logging cache để giữ bản sao cục bộ cho `docker logs`. Nếu cache bị tắt, driver không hỗ trợ đọc lại hoặc cache đã hết retention, `docker logs` có thể không trả được log mong muốn. Khi đó, truy vấn backend logging là nguồn chính.

## 15. Blocking và non-blocking delivery

Khi logging driver gửi log tới backend từ xa, tốc độ ghi log của ứng dụng có thể nhanh hơn tốc độ backend nhận dữ liệu. Chế độ blocking có thể khiến ứng dụng chờ khi đường gửi log bị nghẽn.

Docker hỗ trợ chế độ non-blocking với buffer giới hạn:

~~~bash
docker run -d --name api \
  --log-driver fluentd \
  --log-opt mode=non-blocking \
  --log-opt max-buffer-size=4m \
  example/api:1.0
~~~

Trong non-blocking mode, ứng dụng ít bị chặn bởi việc gửi log, nhưng khi buffer đầy, một số log mới có thể bị loại bỏ. Đây là trade-off giữa độ sẵn sàng của ứng dụng và độ đầy đủ của log.

Chọn mode theo yêu cầu:

- Blocking phù hợp khi ưu tiên không mất log do buffer overflow và chấp nhận ứng dụng có thể bị ảnh hưởng bởi backend chậm.
- Non-blocking phù hợp khi ưu tiên ứng dụng tiếp tục chạy trong điều kiện backend tạm nghẽn, nhưng phải chấp nhận nguy cơ mất log khi buffer đầy.

Không cấu hình non-blocking rồi mặc định rằng log luôn được bảo toàn. Theo dõi trạng thái backend, buffer/drop metrics nếu driver cung cấp và có cảnh báo khi pipeline log bị gián đoạn.

## 16. Cấu hình logging trong Docker Compose

Compose khai báo driver và options ở từng service:

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  worker:
    image: example/worker:1.0
    logging:
      driver: local
      options:
        max-size: "20m"
        max-file: "5"
~~~

Các giá trị options thường được khai báo dạng chuỗi. Kiểm tra cấu hình sau interpolation:

~~~bash
docker compose config
~~~

Áp dụng logging config mới bằng cách tạo lại container service:

~~~bash
docker compose up -d --force-recreate api
~~~

Restart container hiện tại không nhất thiết thay đổi logging driver hoặc options đã gắn lúc tạo. Hãy kiểm tra lại:

~~~bash
docker compose ps
docker inspect --format '{{json .HostConfig.LogConfig}}' "$(docker compose ps -q api)"
~~~

Nếu service có nhiều replica, cần xác minh từng container instance sau rollout.

## 17. Structured logging và correlation ID

Log dạng văn bản tự do dễ đọc khi debug đơn giản, nhưng khó truy vấn khi có nhiều service. Structured logging ghi mỗi sự kiện dưới dạng JSON với trường nhất quán.

Ví dụ:

~~~json
{
  "timestamp": "2026-12-01T08:15:30.123Z",
  "level": "ERROR",
  "service": "payments-api",
  "request_id": "req-7f31",
  "message": "database connection failed",
  "error_code": "DB_CONNECT_TIMEOUT"
}
~~~

Ứng dụng ghi JSON này ra stdout. Logging driver thu thập bản ghi; hệ thống log tập trung có thể parse JSON để lọc theo service, level, request ID hoặc error code.

Một số trường hữu ích:

- `timestamp`: thời điểm ứng dụng phát sinh sự kiện.
- `level`: DEBUG, INFO, WARN, ERROR hoặc mức tương đương.
- `service`: tên thành phần.
- `environment`: dev, staging, production.
- `request_id` hoặc `trace_id`: liên kết log giữa nhiều service.
- `message`: mô tả ngắn gọn.
- `error_code`: mã lỗi ổn định để phân loại.

Không ghi password, access token, private key, session cookie hoặc dữ liệu cá nhân không cần thiết. Nếu cần điều tra một request, dùng correlation ID thay vì đưa toàn bộ payload nhạy cảm vào log.

## 18. Log nhiều dòng và stack trace

Stack trace thường có nhiều dòng. Tùy driver và collector, mỗi dòng newline có thể được ghi thành một record riêng. Điều này có thể khiến stack trace bị tách khi tìm kiếm hoặc hiển thị.

Để giữ sự kiện nhất quán:

- Dùng structured logging với stack trace trong một trường JSON đã escape newline.
- Dùng multiline parser của collector nếu backend hỗ trợ.
- Gắn request ID hoặc event ID để ghép các dòng liên quan.
- Không dựa vào việc terminal hiển thị liên tiếp để kết luận chúng là một event.

Nếu ứng dụng ghi log JSON mỗi event trên một dòng (JSON Lines), collector thường dễ parse hơn so với JSON pretty-printed nhiều dòng.

## 19. Bảo mật và quyền riêng tư của log

Log thường chứa thông tin vận hành nhưng có thể vô tình mang dữ liệu nhạy cảm:

- Authorization header, API key hoặc token.
- Password trong connection string.
- Email, số điện thoại hoặc dữ liệu khách hàng.
- SQL query có dữ liệu đầu vào.
- Đường dẫn nội bộ và metadata hạ tầng.

Áp dụng các nguyên tắc:

1. Redact secret trước khi ghi log.
2. Chỉ ghi dữ liệu cần cho vận hành và điều tra.
3. Giới hạn quyền đọc log ở host và backend.
4. Mã hóa đường truyền tới hệ thống log từ xa.
5. Đặt retention theo yêu cầu pháp lý và vận hành.
6. Ghi nhận truy cập và thay đổi cấu hình logging.
7. Không đưa secret vào label hoặc environment metadata chỉ để tìm kiếm.

Log là dữ liệu có thể bị sửa, mất hoặc bị cắt theo retention. Nếu cần audit trail chống sửa đổi, dùng hệ thống audit chuyên dụng với kiểm soát truy cập, integrity và retention phù hợp.

## 20. Troubleshooting khi docker logs không hiển thị

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có output | Ứng dụng chưa ghi stdout/stderr | Kiểm tra logger và command của tiến trình |
| Log nằm trong file | Ứng dụng redirect hoặc cấu hình file appender | Kiểm tra cấu hình logging và mount |
| Chỉ thấy một phần log | `--tail`, thời gian lọc hoặc rotation | Bỏ bộ lọc, kiểm tra driver và retention |
| Log dừng giữa chừng | Container đã dừng, ứng dụng không phát log hoặc backend nghẽn | `docker inspect`, events và backend |
| Driver remote nhưng docker logs trống | Không có dual logging cache hoặc cache đã hết | Truy vấn backend logging |
| Output không tách stdout/stderr | TTY hợp nhất stream hoặc CLI hiển thị chung | Kiểm tra TTY và metadata backend |
| Log bị mất khi tải cao | Non-blocking buffer đầy hoặc collector drop | Kiểm tra buffer/drop metrics và backend |
| Disk host đầy | Không có rotation hoặc retention không phù hợp | Kiểm tra log driver, disk và policy rotation |
| Log bị tách stack trace | Mỗi newline thành một record | Dùng JSON Lines hoặc multiline parser |
| Không còn log sau khi xóa container | Log local bị xóa theo container | Dùng remote backend và retention độc lập |

Các lệnh chẩn đoán:

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' api
docker inspect --format '{{json .HostConfig.LogConfig}}' api
docker logs --tail 200 --timestamps api
docker events --since 10m --filter container=api
docker info --format '{{.LoggingDriver}}'
~~~

Nếu container đã bị xóa, Docker CLI không thể truy xuất log local qua container ID cũ. Kiểm tra backend log tập trung hoặc bản lưu đã export.

## 21. Thực hành: thu thập stdout và stderr

Chạy một container tạo hai stream:

~~~bash
docker run -d --name stream-lab alpine:3.20 \
  sh -c 'while true; do echo "INFO heartbeat"; echo "ERROR simulated failure" >&2; sleep 5; done'
~~~

Xem log:

~~~bash
docker logs --tail 10 --timestamps stream-lab
~~~

Theo dõi liên tục:

~~~bash
docker logs -f stream-lab
~~~

Giới hạn thời gian:

~~~bash
docker logs --since 2m --until 30s stream-lab
~~~

Kiểm tra logging driver:

~~~bash
docker inspect --format '{{json .HostConfig.LogConfig}}' stream-lab
~~~

Thử chạy với TTY để quan sát sự khác biệt trong cách hai stream được truyền:

~~~bash
docker run --rm -t alpine:3.20 sh -c 'echo stdout-message; echo stderr-message >&2'
~~~

So sánh với lần chạy không có `-t`. Kết quả hiển thị cụ thể phụ thuộc terminal và runtime; mục tiêu là nhận biết TTY có thể hợp nhất stream, không dùng nó khi cần giữ metadata stdout/stderr riêng.

Dọn container:

~~~bash
docker rm -f stream-lab
~~~

## 22. Checklist vận hành logging

- [ ] Ứng dụng ghi log vận hành ra stdout/stderr.
- [ ] Không redirect log duy nhất vào file trong writable layer.
- [ ] Xác định logging driver của daemon và từng container.
- [ ] Cấu hình rotation/retention để tránh đầy disk.
- [ ] Kiểm tra remote backend, TLS, xác thực và retry.
- [ ] Chọn blocking/non-blocking theo trade-off đã đánh giá.
- [ ] Dùng timestamp, service name và correlation ID.
- [ ] Giữ stdout/stderr riêng nếu cần phân tích stream; tránh TTY không cần thiết.
- [ ] Redact secret và dữ liệu cá nhân trước khi ghi log.
- [ ] Kiểm tra log sau khi recreate container và sau khi thay logging config.
- [ ] Lưu log dài hạn ở backend độc lập với vòng đời container.
- [ ] Theo dõi dung lượng, drop, delivery failure và retention.

## 23. Ghi nhớ

- stdout là file descriptor 1; stderr là file descriptor 2.
- Docker thu thập hai stream từ tiến trình container và chuyển cho logging driver.
- `docker logs` hiển thị log của container; Compose có thể xem log theo service/project.
- Các tùy chọn `--follow`, `--tail`, `--since`, `--until`, `--timestamps` giúp lọc và theo dõi log.
- `docker logs` không tự đọc file log bên trong filesystem container.
- TTY có thể hợp nhất stdout/stderr; không bật TTY nếu không cần terminal tương tác.
- Logging driver quyết định log được lưu cục bộ hay chuyển tới backend.
- json-file cần rotation phù hợp; local driver có rotation mặc định; remote driver cần kiểm tra cache và khả năng đọc lại.
- Non-blocking giảm nguy cơ ứng dụng bị chặn bởi backend nhưng có thể làm mất log khi buffer đầy.
- Structured logging, request ID và trace ID giúp truy vấn log giữa nhiều service.
- Không ghi secret hoặc dữ liệu nhạy cảm; log cần retention và quyền truy cập phù hợp.
- Gắn log với image/container identity và backend tập trung nếu cần điều tra sau khi container bị xóa.

Thu thập stdout và stderr là nền tảng quan sát container. Khi ứng dụng phát log ra stream chuẩn, logging driver được cấu hình có rotation và backend phù hợp, người vận hành có thể điều tra sự cố mà không phụ thuộc vào filesystem tạm của container và vẫn giữ được log cần thiết qua vòng đời triển khai.
