# Đọc nhật ký chuẩn bằng docker logs

Khi một container khởi động rồi thoát, trả HTTP 500, hoặc vẫn ở trạng thái `running` nhưng ứng dụng không đáp ứng, **nhật ký (log)** thường là nguồn thông tin đầu tiên để xác định chuyện gì đã xảy ra. Docker cung cấp lệnh `docker logs` để đọc dữ liệu mà hệ thống logging của Docker thu thập từ **standard output (stdout)** và **standard error (stderr)** của container, miễn là logging driver và cấu hình lưu trữ hỗ trợ đọc lại dữ liệu này.

`docker logs` giúp trả lời các câu hỏi: ứng dụng đã in thông báo gì, có lỗi khi khởi động không, lỗi xuất hiện khi nào, và thông điệp nào mới phát sinh? Tuy nhiên, **log chỉ là bằng chứng về những gì ứng dụng và runtime thực sự xuất ra luồng log**, không tự chứng minh container đã khỏe, mọi request đã thành công hay dữ liệu đã được lưu bền vững.

Bài này thuộc chương **Kiểm tra và nhật ký** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nắm vững cách đọc log sẽ hỗ trợ quá trình sử dụng Docker Engine, image/container, Dockerfile/BuildKit, Compose, mạng, volume, giới hạn tài nguyên và các thao tác bảo mật, chẩn đoán khi triển khai và vận hành.

## 1. Docker lấy log của container từ đâu?

### 1.1. stdout và stderr là hai luồng khác nhau

Theo mô hình tiến trình phổ biến trên Unix/Linux:

- **stdin (file descriptor 0)**: đầu vào chuẩn của tiến trình.
- **stdout (file descriptor 1)**: đầu ra chuẩn, thường được ứng dụng dùng cho thông tin và kết quả.
- **stderr (file descriptor 2)**: đầu ra lỗi chuẩn, thường được dùng cho cảnh báo và lỗi.

Docker khởi chạy tiến trình chính của container theo cấu hình `ENTRYPOINT`, `CMD` và các tham số runtime. Docker kết nối các luồng chuẩn của container với cơ chế logging phù hợp. Những tiến trình con ghi vào stdout/stderr đã kế thừa hoặc được chuyển tiếp tới các luồng đó cũng có thể góp log.

```mermaid
flowchart LR
    A["Ứng dụng trong container<br/>PID 1 và tiến trình liên quan"] -->|stdout / stderr| B["Docker Engine<br/>thu luồng log"]
    B --> C["Logging driver"]
    C --> D["Lưu cục bộ / journal / hệ thống ngoài"]
    C --> E["docker logs<br/>khi driver hỗ trợ đọc"]
    E --> F["Người vận hành / script"]
    D --> G["Cơ chế lưu trữ,<br/>xoay vòng, retention"]
```

**Phân biệt nguồn log và nơi lưu log:**

- Ứng dụng quyết định thông điệp nào được ghi và ghi vào đâu.
- Docker runtime thu những luồng tiêu chuẩn được kết nối với hệ thống logging.
- **Logging driver** quyết định cách xử lý và lưu/chuyển thông điệp.
- `docker logs` yêu cầu daemon trả lại thông điệp mà backend hiện tại có thể đọc, rồi hiển thị chúng.

Nếu ứng dụng chỉ ghi vào `/var/log/app.log` **bên trong container** mà không chuyển tiếp ra stdout/stderr, `docker logs` thường **không đọc tệp đó**. Cần chỉnh cấu hình ứng dụng cho phù hợp hoặc thu thập file log qua một cơ chế khác có chủ đích.

### 1.2. “Container chạy” và “có log” là hai câu hỏi khác nhau

Một container đang chạy có thể chưa phát sinh thông điệp; container đã dừng vẫn có thể có log để đọc nếu driver còn giữ dữ liệu. Trái lại, có tiến trình đang hoạt động nhưng log trống vì:

- Ứng dụng không in gì ra stdout/stderr.
- Ứng dụng ghi vào file riêng hoặc một đích khác.
- Thông điệp bị giữ trong buffer của runtime/ứng dụng và chưa flush.
- Logging driver không cho `docker logs` đọc lại, hoặc dữ liệu đã bị xoay vòng/xóa.
- Người vận hành đang truy vấn nhầm container hoặc nhầm Docker context.

Do đó, `docker ps`, `docker inspect`, `docker logs`, probe sức khỏe và metric cung cấp **những góc nhìn khác nhau**.

## 2. Cú pháp và những tùy chọn quan trọng

Cách gọi:

```bash
docker logs [OPTIONS] CONTAINER
# Tên đầy đủ:
docker container logs [OPTIONS] CONTAINER
```

`CONTAINER` là **tên hoặc ID container**, không phải tên image hay tên service Compose. Lệnh thông thường đọc log container đã có; một số tính năng có điều kiện phụ thuộc vào logging driver và phiên bản Docker Engine/CLI.

| Tùy chọn | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Không có tùy chọn | Đọc log hiện có mà driver cung cấp | `docker logs api-web` |
| `-f`, `--follow` | Theo dõi các dòng log mới khi phát sinh | `docker logs -f api-web` |
| `--tail N` | Lấy N dòng cuối của log được lưu | `docker logs --tail 100 api-web` |
| `-t`, `--timestamps` | Hiển thị dấu thời gian Docker gắn với mỗi bản ghi | `docker logs -t api-web` |
| `--since` | Chỉ lấy log sau mốc thời gian chỉ định | `docker logs --since 10m api-web` |
| `--until` | Giới hạn log đến thời điểm chỉ định | `docker logs --until 2026-11-30T10:00:00Z api-web` |
| `--details` | Hiển thị metadata bổ sung nếu driver được cấu hình ghi chúng | `docker logs --details api-web` |

**Thao tác thường dùng nhất khi điều tra sự cố:**

```bash
docker logs --tail 100 my-container
docker logs --follow --tail 50 my-container
docker logs --timestamps --since 15m my-container
```

Lệnh `--tail 100` tránh đẩy toàn bộ lịch sử lên terminal. Lệnh `-f --tail 50` vừa xem một phần ngữ cảnh ngay trước thời điểm kiểm tra, vừa tiếp tục nhận log mới. `--since 15m` chỉ lấy log trong khoảng thời gian gần đây theo cách CLI hiểu mốc tương đối.

Để ngừng **theo dõi log** bằng `docker logs -f`, nhấn **Ctrl+C** trong terminal. Điều này thông thường kết thúc lệnh CLI đang theo dõi, **không phải thao tác `docker stop` đối với container**.

### 2.1. Lọc bằng thời gian

`--since` và `--until` chấp nhận mốc thời gian như RFC3339 hoặc thời lượng tương đối như `10m` tùy hỗ trợ của Docker CLI/API. Dùng timestamp có múi giờ rõ ràng để tránh lệch giữa máy người vận hành và host.

```bash
# Xem thông điệp trong 10 phút gần đây
docker logs --since 10m --timestamps my-container

# Xem khoảng thời gian cụ thể theo UTC
docker logs \
  --since "2026-11-30T09:00:00Z" \
  --until "2026-11-30T09:05:00Z" \
  --timestamps \
  my-container
```

Dấu thời gian mà `--timestamps` in ra thường có định dạng RFC3339Nano do Docker gắn cho bản ghi; nó **không nhất thiết trùng thời điểm sự kiện nghiệp vụ xảy ra trong ứng dụng**, đặc biệt khi ứng dụng buffer log hoặc đồng hồ hệ thống không đồng bộ. Nếu log ứng dụng tự ghi timestamp, hãy hiểu nguồn và múi giờ của từng loại timestamp trước khi so sánh.

### 2.2. `docker logs` không có chức năng tìm kiếm nội dung chuyên dụng

Bạn có thể lọc văn bản bằng công cụ shell sau khi đã giới hạn dữ liệu:

```bash
docker logs --since 10m --tail 500 my-container 2>&1 | grep -i 'error'
```

Dòng `2>&1` trong shell POSIX hợp nhất stderr của Docker CLI vào stdout để bộ lọc nhận được cả thông điệp từ hai luồng. **Nhược điểm:** cách này cũng có thể trộn cả thông báo lỗi của Docker CLI vào kết quả, nên script tự động phải kiểm tra exit status của lệnh khi cần độ tin cậy. Một lệnh `grep` không có kết quả cũng **không chứng minh ứng dụng không có lỗi**, vì thông điệp có thể mang định dạng khác, bị mất do retention hoặc chưa được ghi.

Với hệ thống lớn, log có cấu trúc JSON và giải pháp tập trung để truy vấn trường theo `service`, `request_id`, `severity`, `trace_id` thường hiệu quả và chính xác hơn tìm chuỗi đơn giản.

## 3. Thực hành đầy đủ: đọc stdout và stderr của một job

Bài thực hành dùng image `alpine:3.21`, Docker Engine hoạt động, và shell Bash/Linux/macOS/WSL. Các dòng `#` trong ví dụ là chú thích; không phải output cố định của mọi máy. Bài sẽ tạo một container ngắn hạn, rồi đọc log **trước và sau khi nó kết thúc**.

### Bước 1. Tạo container sinh log có chủ đích

```bash
docker run -d --name logs-lab --restart=no alpine:3.21 \
  sh -c '
    n=1
    while [ "$n" -le 8 ]; do
      printf "INFO step=%s request_id=req-42\n" "$n"
      if [ "$n" -eq 4 ]; then
        printf "WARN simulated_error=timeout step=%s\n" "$n" >&2
      fi
      sleep 2
      n=$((n + 1))
    done
    exit 3
  '
```

Lệnh này tạo container tên `logs-lab`, in dòng thông tin ra **stdout** trong từng vòng lặp, in một dòng cảnh báo ra **stderr** ở vòng thứ tư, rồi chủ động thoát bằng mã `3`. `-d` chạy nền nên Docker CLI không chờ job hoàn thành. Nếu các thao tác của bạn diễn ra chậm, container có thể đã dừng khi đọc log; điều đó không làm mất ý nghĩa bài thực hành.

**Tại sao không dùng `--rm`?** Mục tiêu là đọc log và mã thoát sau khi job dừng. Nếu tự động xóa container lúc thoát, người vận hành có thể không còn đối tượng để truy vấn.

### Bước 2. Đọc toàn bộ log hiện có

```bash
docker logs logs-lab
```

Bạn có thể nhìn thấy các dòng tương tự:

```text
INFO step=1 request_id=req-42
INFO step=2 request_id=req-42
INFO step=3 request_id=req-42
WARN simulated_error=timeout step=4
INFO step=4 request_id=req-42
...
```

Thứ tự hiển thị tương đối giữa stdout và stderr **không nhất thiết bảo toàn tuyệt đối** giữa hai luồng độc lập, nhất là khi nhiều tiến trình cùng ghi. Nếu cần xác định trình tự nghiệp vụ, hãy ghi timestamp, mã yêu cầu và thông tin tương quan ngay trong ứng dụng.

### Bước 3. Theo dõi log mới

```bash
docker logs -f --tail 3 logs-lab
```

CLI in những bản ghi cuối hiện có rồi tiếp tục theo dõi thông điệp mới nếu container còn phát sinh log. Nếu job đã kết thúc, lệnh có thể chỉ trả về log còn lưu và kết thúc. Với một service chạy dài hạn, `-f` hữu ích để quan sát sự cố trực tiếp.

### Bước 4. Xem timestamp và lọc khoảng thời gian

```bash
docker logs --timestamps --tail 10 logs-lab
docker logs --since 5m --timestamps logs-lab
```

Dấu thời gian thực tế phụ thuộc thời điểm bạn chạy bài thực hành. Nếu sau hơn năm phút mới chạy lệnh thứ hai, `--since 5m` có thể không trả bản ghi nào; đây là hành vi lọc thời gian, chưa phải lỗi logging.

### Bước 5. Kiểm tra mã thoát và tình trạng container

```bash
docker wait logs-lab
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}' logs-lab
```

Khi job hoàn thành, `docker wait` in `3` và phần `State.ExitCode` cũng ghi `3`. **Log và exit code phục vụ hai mục đích:** dòng `WARN` giúp biết điều gì đã được báo, còn mã `3` là kết quả mà tiến trình chính trả về. Với ứng dụng thực, không thể suy ra mã thoát chỉ từ mức `WARN` hoặc `ERROR` trong dòng log.

### Bước 6. Dọn môi trường thực hành

```bash
docker rm -f logs-lab
```

Sau khi xóa container, `docker logs logs-lab` thường không còn truy vấn được object đó. Việc xóa không mặc nhiên xóa mọi dữ liệu đã được đẩy đến hệ thống tập trung bên ngoài; retention của nơi lưu trữ đó được quản lý độc lập.

## 4. Log được giữ ở đâu? Vai trò của logging driver

`docker logs` không tự đọc một tệp log chung cố định. Docker daemon sử dụng **logging driver** cho từng container; driver này quyết định luồng log được lưu và chuyển đến đâu.

Một số lựa chọn phổ biến:

| Driver/kiểu tích hợp | Cách hoạt động tổng quát | Quan hệ với `docker logs` |
| --- | --- | --- |
| `json-file` | Ghi thông điệp vào các tệp JSON do Docker quản lý | Thường hỗ trợ đọc lại bằng `docker logs` |
| `local` | Lưu theo định dạng nội bộ có cơ chế xoay vòng | Hỗ trợ đọc bằng `docker logs`, phù hợp cho lưu trữ cục bộ có giới hạn |
| `journald` | Gửi log tới systemd journal trên host Linux | Có thể đọc bằng `docker logs` khi driver/backend được hỗ trợ |
| `syslog`, `fluentd`, `gelf`, `awslogs`... | Chuyển log đến hệ thống bên ngoài | Khả năng `docker logs` đọc lại phụ thuộc driver, cấu hình **dual logging cache** và phiên bản; không mặc định chắc chắn |
| `none` | Tắt logging driver cho container | `docker logs` không có các bản ghi stdout/stderr để đọc từ driver này |

**Lưu ý:** Đối với các driver xuất log ra ngoài, Docker có thể dùng cơ chế cache cục bộ để hỗ trợ `docker logs` trong một số trường hợp. Vì vậy, câu đúng là **khả năng đọc log phụ thuộc driver và cấu hình đang sử dụng**, chứ không phải mọi driver từ xa đều luôn hỗ trợ hoặc luôn không hỗ trợ.

### 4.1. Xác định logging driver thực tế

```bash
# Logging driver mặc định được daemon công bố
docker info --format '{{.LoggingDriver}}'

# Logging driver của container cụ thể
docker inspect --format '{{.HostConfig.LogConfig.Type}}' logs-lab

# Cấu hình log của container cụ thể
docker inspect --format '{{json .HostConfig.LogConfig}}' logs-lab
```

Giá trị mặc định của daemon và giá trị trên một container **có thể khác nhau** vì container được tạo với `--log-driver`, với tùy chọn Compose, hoặc trước khi cấu hình mặc định của daemon thay đổi. Khi điều tra, ưu tiên kiểm tra đối tượng cụ thể.

Một số daemon có trường `LogPath`, nhất là với driver dùng file cục bộ:

```bash
docker inspect --format '{{.LogPath}}' logs-lab
```

`LogPath` có thể rỗng hoặc mang ý nghĩa phụ thuộc backend. **Không chỉnh sửa, truncate hoặc xóa trực tiếp tệp trong vùng lưu trữ nội bộ của Docker**: thao tác ngoài Docker có thể làm hỏng quản lý log, chế độ xoay vòng hoặc dữ liệu. Dùng các tùy chọn logging/retention được Docker hỗ trợ và kế hoạch quản trị host phù hợp.

### 4.2. Cấu hình logging driver khi tạo container

Ví dụ tạo một container dùng `json-file` với giới hạn dung lượng và số file:

```bash
docker run -d --name log-rotation-demo \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  nginx:stable-alpine
```

Trong cấu hình này, `max-size` và `max-file` chỉ định chính sách xoay vòng của driver tương ứng cho container. `max-file` chỉ có tác dụng xoay vòng đúng nghĩa khi cũng cấu hình `max-size`. Lượng dữ liệu thực còn phụ thuộc cách driver triển khai, metadata và mức sử dụng đĩa.

Xem cấu hình đã được Docker lưu:

```bash
docker inspect --format '{{json .HostConfig.LogConfig}}' log-rotation-demo
```

Sau khi kiểm tra:

```bash
docker rm -f log-rotation-demo
```

Cơ chế rotation giúp tránh log tăng vô hạn trong vùng lưu trữ container. Tuy nhiên, dữ liệu **cũ hơn chính sách retention có thể không còn truy xuất được** từ `docker logs`. Cần gửi log tập trung ra ngoài khi yêu cầu điều tra dài hạn, phân tích xu hướng, bảo mật và lưu trữ theo chính sách.

### 4.3. Logging trong Compose

Một cấu hình Compose có thể khai báo driver cho từng service:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8089:80"
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

Chạy:

```bash
docker compose up -d
docker compose logs --tail 50 web
docker compose logs -f --tail 50 web
```

`docker compose logs` phục vụ việc xem log theo **service/project Compose**, thuận tiện khi một stack có nhiều container hoặc nhiều replica. Nếu cần điều tra chính xác một container, lấy ID bằng `docker compose ps -q web` rồi gọi `docker logs` với ID phù hợp.

Việc thay `logging:` trong YAML **không tự cập nhật container đã tạo** nếu chưa được Compose tái tạo hoặc áp dụng thay đổi theo cách hỗ trợ. Kiểm tra `docker inspect --format '{{json .HostConfig.LogConfig}}' CONTAINER` sau khi triển khai.

## 5. Đọc stdout, stderr và xuất log vào file một cách đúng đắn

### 5.1. Phân biệt hai luồng trong terminal

Trên Linux và trong các shell hỗ trợ redirection theo kiểu POSIX, Docker CLI có thể chuyển log stdout tới stdout của CLI và log stderr tới stderr của CLI.

```bash
# Lưu riêng hai luồng khi driver và CLI cung cấp được
docker logs logs-lab > stdout.log 2> stderr.log

# Hợp nhất stdout và stderr của CLI vào cùng một file
docker logs logs-lab > combined.log 2>&1
```

**Giới hạn:** Khi container chạy với TTY (`docker run -t`), terminal có thể hợp nhất stdout/stderr của tiến trình bên trong, nên việc phân loại lại hai luồng từ `docker logs` không còn đáng tin cậy. Nếu mục tiêu là phân tích log có cấu trúc, ứng dụng nên tự thêm trường `severity`, `service`, `request_id` và tránh dựa hoàn toàn vào việc dòng nằm ở stdout hay stderr.

Phần lớn shell trên Linux/WSL dùng các toán tử trên; PowerShell có quy tắc redirection khác theo phiên bản, nhất là khi làm việc với output của native executable.

### 5.2. Tại sao không thấy log từ `docker exec`?

`docker exec` chạy **một tiến trình phụ** trong container đang chạy. Output của tiến trình đó thường được chuyển về phiên `docker exec` thông qua kênh attach/exec riêng, **không mặc nhiên được nhập vào log của PID 1**.

Ví dụ:

```bash
docker exec web-container sh -c 'echo "kiem tra bang exec"'
docker logs --tail 10 web-container
```

Bạn có thể nhìn thấy dòng in trên terminal của `docker exec` nhưng không thấy dòng đó trong `docker logs`. Đây là hành vi bình thường. Nếu tiến trình được thiết kế chuyển output tới stdout/stderr chính của container, nó có thể xuất hiện trong log; cơ chế cụ thể cần xem runtime và cấu hình.

`docker attach` thì khác: nó gắn phiên CLI tới các luồng của tiến trình container, đồng thời có thể tương tác với stdin, tín hiệu hoặc TTY. **Không thay `docker logs -f` bằng `docker attach` chỉ để xem log** nếu bạn không muốn ảnh hưởng phiên tương tác hoặc vô tình gửi tín hiệu tới ứng dụng. Đọc log bằng `docker logs` thường phù hợp hơn cho quan sát không tương tác.

### 5.3. stdout/stderr của ứng dụng khác file log nội bộ

Một server hoặc framework có thể mặc định ghi file log:

```text
/var/log/my-app/application.log
```

Nếu Docker chỉ thấy file đó được cập nhật mà không có dòng mới trên stdout/stderr, lệnh `docker logs` không tự mở và đọc file. Có thể xử lý bằng cách:

- Cấu hình logger của ứng dụng ghi ra **console/stdout/stderr**.
- Nếu ứng dụng chỉ hỗ trợ file, sử dụng cơ chế thu thập và forward phù hợp, kiểm soát permission và rotation.
- Với ứng dụng dùng thư viện logging, cấu hình console appender/handler, định dạng có cấu trúc và mức log thích hợp.
- Khi phải dùng volume cho log file, xác định rõ vòng đời, nơi lưu, backup và người được truy cập; không mặc định log đã được tập trung hóa.

Không đưa bí mật vào log trong quá trình thử cấu hình, chẳng hạn in toàn bộ environment, token, password, cookie hay thông tin cá nhân của request.

## 6. Theo dõi sự cố thực tế: kết hợp logs, inspect và events

`docker logs` phản ánh những gì đã được ghi; `docker inspect` cho biết cấu hình và trạng thái; `docker events` có thể cho biết các thay đổi vòng đời như start, die và restart.

Một quy trình điều tra container có tên `api-web`:

```bash
# Xác định đúng Docker Engine
docker context show

# Container còn tồn tại và trạng thái thế nào?
docker ps -a --filter "name=api-web"

# Lấy 100 dòng mới nhất trước khi đọc toàn bộ lịch sử
docker logs --tail 100 --timestamps api-web

# Nếu container đang chạy, theo dõi thêm
docker logs -f --tail 30 api-web

# Đọc trạng thái và lỗi resource quan trọng
docker inspect --format \
  'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} RestartCount={{.RestartCount}}' \
  api-web

# Xem logging driver của container
docker inspect --format '{{json .HostConfig.LogConfig}}' api-web
```

Để tìm sự kiện liên quan (ví dụ trong một khoảng thời gian cần kiểm tra), có thể chạy:

```bash
docker events --since 10m --filter container=api-web
```

Trên một daemon với nhiều workload, chỉ theo dõi sự kiện theo **container ID chính xác** sẽ giảm nhầm lẫn khi cùng một tên container được dùng lại sau khi triển khai. Một số phiên bản Docker chỉ lưu event lịch sử giới hạn; `docker events --since` không phải một hệ thống audit bền vững cho toàn bộ lịch sử.

### 6.1. Một tình huống chẩn đoán: ứng dụng restart liên tục

Giả sử `docker ps -a` cho thấy container liên tục chuyển qua `Restarting`, trong khi `docker logs --tail 100` có thông điệp:

```text
ERROR cannot connect to database host=db port=5432
```

Đây là **bằng chứng ứng dụng báo lỗi kết nối DB**, chưa đủ để kết luận mạng Docker bị hỏng. Cần kiểm tra theo thứ tự:

1. **Container và context**: có đúng `api-web` của stack/host đang điều tra không?
2. **Log và thời điểm**: thông điệp có xuất hiện mỗi lần start hay chỉ một lần cũ? Dùng `--timestamps`, `--since`.
3. **Trạng thái/exit**: container bị crash, bị OOM hay bị dừng có chủ đích? Xem `.State` và `.RestartCount`.
4. **Cấu hình runtime**: host/port DB có được đặt đúng trong cấu hình và network không? Tránh in secret từ `.Config.Env` vào log công khai.
5. **Kết nối thực tế**: kiểm tra tên service DNS, network, khả năng lắng nghe của DB, credential, readiness và chính sách firewall.
6. **Kết quả kiểm thử**: kiểm chứng lại sau khi khắc phục, theo dõi log và readiness/health thay vì chỉ thấy container `running`.

Trong Docker Compose, `docker compose logs --tail 100 api` giúp đọc log của service `api`; kết hợp `docker compose ps`, `docker compose config` và kiểm tra network sẽ trả lời những câu hỏi còn lại.

### 6.2. Log của container nhiều lần khởi động

Với **cùng một container** có restart policy, log có thể tích lũy thông điệp của nhiều lần chạy, trong giới hạn retention và driver. Vì vậy, khi nhìn thấy `ERROR` không được mặc định cho rằng lỗi đó thuộc **lần khởi động hiện tại**. Hãy dùng timestamp, thời điểm `.State.StartedAt`, restart count và nếu có thì một marker phân biệt lần khởi động trong log ứng dụng.

Khi Compose tái tạo một container mới, nó có **ID mới**; lịch sử log của container đã xóa có thể không còn truy xuất qua `docker logs`. Đây là lý do hệ thống production thường cần nơi thu thập log tập trung độc lập với vòng đời container.

## 7. Điều chỉnh mức log, định dạng và tính quan sát

Một thông điệp hữu ích cho vận hành nên có đủ ngữ cảnh để đối chiếu với request và thành phần khác. Ví dụ định dạng JSON Lines, mỗi bản ghi một dòng:

```json
{"ts":"2026-11-30T09:15:02Z","level":"ERROR","service":"checkout","request_id":"req-42","event":"payment_timeout","duration_ms":1500}
```

Các trường trên chỉ là ví dụ; ứng dụng thực tế cần nhất quán cách đặt tên, timezone và độ chính xác timestamp. Tránh đưa dữ liệu nhạy cảm, payload đầy đủ hoặc PII vào log khi không cần thiết.

| Thành phần | Lợi ích |
| --- | --- |
| `ts` có timezone | So khớp sự kiện giữa host/service |
| `level` | Phân biệt debug, info, warn, error; hỗ trợ lọc |
| `service`, `version`, `instance` | Xác định thành phần và bản phát hành |
| `request_id`, `trace_id` | Liên kết log của một yêu cầu đi qua nhiều service |
| `event` hoặc `error_code` | Tìm nguyên nhân bằng giá trị ổn định thay vì câu chữ |
| `duration_ms`, `retry_count` | Hiểu độ trễ và hành vi retry |

`docker logs` hiển thị bản ghi đã được Docker thu thập, không tự bổ sung toàn bộ những trường trên. Muốn có cấu trúc dữ liệu ổn định, cần định nghĩa trong logger của ứng dụng hoặc pipeline thu thập.

### 7.1. Chọn mức log phù hợp

Ở môi trường phát triển, `DEBUG` giúp thấy chi tiết nhưng có thể tạo lượng dữ liệu lớn. Trên production, nên dùng mức tối thiểu đủ để chẩn đoán, đồng thời tăng tạm thời mức log cho khu vực điều tra theo quy trình kiểm soát. Các điều chỉnh qua biến môi trường hoặc cấu hình Compose thường cần restart/tái tạo container nếu ứng dụng không hỗ trợ nạp lại cấu hình.

`ERROR` trên log chỉ là mức do ứng dụng gắn; container có thể tiếp tục chạy. Ngược lại, mã thoát khác 0 từ tiến trình chính không nhất thiết đi kèm một dòng `ERROR`. Vì vậy, theo dõi vận hành cần **kết hợp log, metric, trace, healthcheck, exit code và cảnh báo**.

### 7.2. Retention và chi phí lưu trữ

Nếu ứng dụng in nhiều log và daemon dùng driver lưu cục bộ mà không có rotation phù hợp, dung lượng đĩa có thể tăng đến mức ảnh hưởng host. Trong khi đó, retention quá ngắn có thể làm mất bằng chứng trước khi điều tra.

Thiết kế vận hành cần cân bằng:

- **Khối lượng**: log theo tần suất nào, cần giữ mức nào khi production có tải cao?
- **Thời gian lưu**: dữ liệu cần giữ trong bao lâu để xử lý sự cố, kiểm toán hoặc hỗ trợ?
- **Quyền truy cập**: ai được xem log, đặc biệt các trường có thể chứa token hoặc thông tin cá nhân?
- **Truy xuất**: có cần tra cứu qua nhiều máy, nhiều service hoặc các phiên bản container đã xóa không?
- **Độ tin cậy**: khi backend log lỗi hoặc mất kết nối, ứng dụng tiếp tục chạy hay chịu backpressure như thế nào, theo driver/mode?
- **Chi phí**: lượng I/O, dung lượng lưu trữ và chi phí truyền log đến bên ngoài.

`docker logs --tail` chỉ **giảm lượng hiển thị/đọc cho lần truy vấn**; nó **không cấu hình giới hạn dung lượng log được Docker lưu**. Muốn giới hạn storage phải dùng logging driver/rotation/retention phù hợp.

## 8. Những nhầm lẫn thường gặp

| Nhận định hoặc hiện tượng | Cách hiểu chính xác | Cần kiểm tra |
| --- | --- | --- |
| “`docker ps` có container, vậy chắc chắn phải có log.” | Container hoạt động không bảo đảm ứng dụng đã ghi stdout/stderr | Logger ứng dụng, trạng thái tiến trình và driver |
| “Không có dòng ERROR là không có lỗi.” | Ứng dụng có thể không log, log bị buffer, bị mất hoặc chỉ báo lỗi qua exit/metric | `inspect .State`, health, metric, request test |
| “`docker logs` tự đọc mọi file trong `/var/log`.” | Lệnh đọc những luồng mà Docker logging system thu được | Kiểm tra stdout/stderr và cấu hình file logger |
| “`docker logs -f` làm container chạy tiếp.” | `-f` chỉ theo dõi log; không start/restart container | `docker ps -a`, trạng thái và restart policy |
| “`--tail 100` nghĩa là Docker chỉ giữ 100 dòng.” | Chỉ giới hạn số dòng được trả cho truy vấn | Logging driver và cấu hình rotation |
| “Đã `docker exec echo` thì dòng đó phải nằm trong log.” | Output của exec thường đi qua phiên exec riêng | Phân biệt exec streams với stdout/stderr PID 1 |
| “Driver gửi log từ xa thì `docker logs` chắc chắn không dùng được.” | Tùy driver và cơ chế dual logging cache | `HostConfig.LogConfig`, khả năng driver và daemon |
| “`docker logs` hiển thị theo đúng thứ tự mọi luồng.” | Luồng stdout/stderr có thể có sai khác thứ tự, nhất là khi xử lý đồng thời | Timestamp và request/trace ID trong ứng dụng |
| “`docker logs` của container mới phải có log container cũ.” | Lịch sử gắn với instance/driver; container bị xóa có thể không còn log cục bộ | Container ID, nơi thu thập tập trung |
| “`docker logs -f` kiểm tra service đã sẵn sàng.” | Theo dõi log không phải health/readiness test | HTTP probe, healthcheck, metric |
| “Dockerfile `EXPOSE` quyết định có đọc log được hay không.” | Port mapping và logging là hai cơ chế độc lập | Logging driver, stdout/stderr, đúng container |
| “Dòng log là bằng chứng chắc chắn giao dịch đã commit.” | In log có thể diễn ra trước/sau thao tác, kể cả khi giao dịch rollback | Dữ liệu thực, event/trace, logic ứng dụng |

### 8.1. Khi `docker logs` trả rỗng: quy trình kiểm tra

```bash
# 1. Đúng Docker daemon?
docker context show

# 2. Container có tồn tại, đang running/exited?
docker ps -a

# 3. Logging driver và policy của container?
docker inspect --format '{{json .HostConfig.LogConfig}}' my-container

# 4. Kiểm tra một mẫu log không bị lọc quá chặt
docker logs --tail 50 my-container

# 5. Nếu ứng dụng chạy liên tục, xem các dòng sắp đến
docker logs -f --tail 0 my-container
```

Nếu vẫn không có gì, kiểm tra nơi ứng dụng thực sự ghi log và cấu hình của nó. Với container production, tránh tùy tiện `docker exec` để thay đổi cấu hình hoặc ghi tệp khi chưa có kế hoạch; ưu tiên quan sát không làm thay đổi trạng thái trước.

### 8.2. Khi `docker logs` báo lỗi thay vì hiện log

Lỗi như `No such container`, daemon không truy cập được, permission denied với Docker socket hoặc logging driver không hỗ trợ đọc log **khác nhau về bản chất**.

- Nếu **không tìm thấy container**, kiểm tra ID/tên, Docker context và việc container bị xóa bởi `--rm` hoặc deployment.
- Nếu **Docker Engine không kết nối được**, kiểm tra `docker version`, `docker context ls`, socket/SSH/TLS và quyền truy cập. Không giải quyết bằng cách mở quyền socket đại trà.
- Nếu **logging driver không cho đọc**, đọc `HostConfig.LogConfig` và tài liệu driver; truy vấn backend log tương ứng nếu được cấp quyền.
- Nếu **dữ liệu quá cũ không còn**, kiểm tra rotation/retention và hệ thống lưu trữ tập trung.
- Nếu **quá nhiều log**, bắt đầu bằng `--tail` hoặc `--since`, rồi dùng công cụ tập trung/định dạng cấu trúc để truy vấn.

Không coi exit status thành công của `docker logs` là bằng chứng ứng dụng không có lỗi. Nó chủ yếu cho biết lệnh yêu cầu đọc log đã thực hiện được theo khả năng daemon/driver.

## 9. Bài tập tự kiểm tra

1. **Ứng dụng ghi `/var/log/app.log` nhưng `docker logs` rỗng. Vì sao?** Docker không tự đọc mọi tệp bên trong container; cần ghi/forward ra stdout/stderr hoặc dùng pipeline thu thập file.
2. **Muốn xem 50 dòng cuối rồi tiếp tục theo dõi log mới, dùng lệnh nào?** `docker logs --follow --tail 50 TEN_CONTAINER`.
3. **Vì sao `docker logs --since 10m` có thể trống dù hôm qua container có nhiều log?** Bộ lọc chỉ yêu cầu log trong khoảng gần đây; chưa xét đến rotation/retention.
4. **`docker logs` còn có thể đọc log sau khi container `exited` không?** Có thể, nếu container vẫn tồn tại và logging driver còn dữ liệu đọc được.
5. **Xóa container rồi tạo container cùng tên có giữ nguyên log cũ trong Docker không?** Không mặc định; instance mới có ID mới và log cũ có thể không còn truy xuất bằng Docker CLI.
6. **Một container có `State.ExitCode=137`. Có đủ để kết luận OOM từ log không?** Không; cần `.State.OOMKilled`, sự kiện, metric và lịch sử dừng.
7. **Giảm `--tail` từ 1000 xuống 100 có giảm lưu trữ log trên host?** Không; chỉ giảm lượng log trả về cho truy vấn.
8. **Vì sao log có thể không giữ đúng thứ tự thông điệp stdout và stderr?** Chúng là các luồng khác nhau có thể được thu và hiển thị bất đồng bộ; cần timestamp và correlation ID để điều tra.
9. **Dùng driver từ xa có đảm bảo `docker logs` luôn đọc được không?** Không. Phụ thuộc driver, phiên bản và dual logging cache hoặc cơ chế hỗ trợ đọc.
10. **Tại sao không nên in toàn bộ biến môi trường để debug?** Có thể làm lộ password, token và thông tin nhạy cảm trong log được nhiều người truy cập.

## Tài liệu tham khảo

- [Docker Docs – docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): cú pháp, các tùy chọn theo dõi, timestamp, thời gian và số dòng.
- [Docker Docs – Configure logging drivers](https://docs.docker.com/engine/logging/configure/): chọn driver, cấu hình mặc định và các tùy chọn liên quan.
- [Docker Docs – Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/): cơ chế lưu log cục bộ, rotation và truy xuất.
- [Docker Docs – JSON File logging driver](https://docs.docker.com/engine/logging/drivers/json-file/): định dạng dữ liệu log và cấu hình giới hạn dung lượng.
- [Docker Docs – Use docker logs to read container logs](https://docs.docker.com/engine/logging/): khái niệm log của container, stdout/stderr và logging driver.
- [Docker Docs – docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/): đọc log theo service Compose.

**Mô hình ghi nhớ:** Ứng dụng **ghi stdout/stderr** → Docker **thu luồng** → **logging driver** lưu hoặc chuyển tiếp → `docker logs` **đọc dữ liệu backend cho phép truy xuất**. Khi điều tra, bắt đầu bằng `--tail`, `--since`, `--timestamps` và `-f`, rồi đối chiếu `docker inspect`, `docker events`, healthcheck và metric. Log tốt cần có ngữ cảnh, cơ chế retention và kiểm soát dữ liệu nhạy cảm; việc thấy hay không thấy một dòng log không thể thay thế kiểm tra trạng thái thực tế của ứng dụng.
