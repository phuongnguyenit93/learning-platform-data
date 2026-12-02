# Theo dõi thời gian, số dòng và nhật ký liên tục

Một API chạy trong container bắt đầu trả HTTP 500 lúc 14:05. Nếu chỉ dùng `docker logs api`, người vận hành có thể nhận hàng nghìn dòng từ lúc container khởi động và khó tìm được đoạn liên quan. Nếu dùng `docker logs -f api`, kết quả lại có thể đổ toàn bộ lịch sử lên màn hình trước khi hiển thị log mới. Docker cung cấp các tùy chọn để xem **đúng khoảng thời gian**, **đúng số dòng** và **theo dõi các bản ghi được tạo thêm**. Kết hợp chúng giúp thu hẹp sự cố nhanh hơn và giảm nhiễu khi vận hành.

Bài này thuộc chương **Kiểm tra và nhật ký** của module Docker. Trọng tâm là `docker logs` và các tham số `--since`, `--until`, `--tail`, `--follow`, `--timestamps`; tiếp đó là cách áp dụng với Docker Compose, hiểu nguồn phát sinh log, nhận biết giới hạn lưu trữ và xây dựng quy trình chẩn đoán an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích log mà `docker logs` đọc được đến từ đâu, và quan hệ giữa container, Docker Engine, stdout/stderr và logging driver.
- Lấy N dòng gần nhất bằng `--tail`, giới hạn dữ liệu theo thời gian bằng `--since`/`--until` và theo dõi log mới bằng `--follow`.
- Hiển thị timestamp bằng `--timestamps`, phân biệt timestamp Docker ghi cho log với thời gian nằm trong nội dung thông điệp.
- Tạo một container thử nghiệm để quan sát log theo các chế độ khác nhau, đồng thời giữ được log sau khi tiến trình kết thúc.
- Dùng `docker compose logs` để theo dõi một hoặc nhiều service và xử lý lỗi ứng dụng liên quan.
- Chẩn đoán vì sao log thiếu, mất lịch sử hoặc không còn hiển thị dù container đã chạy.

## 1. Docker lấy nhật ký container từ đâu?

Đối với cấu hình thông thường, ứng dụng ghi thông điệp ra **standard output (stdout)** hoặc **standard error (stderr)**. Docker Engine thu thập các luồng đó theo cơ chế logging của container, sau đó dùng một **logging driver** để lưu hoặc gửi bản ghi đến đích đã cấu hình.

```mermaid
flowchart LR
    A["Ứng dụng trong container"] --> O["stdout"]
    A --> E["stderr"]
    O --> D["Docker Engine / logging driver"]
    E --> D
    D --> S["Log được lưu hoặc chuyển tiếp"]
    S --> L["docker logs (nếu driver hỗ trợ đọc)"]
    S --> M["Hệ thống quan sát tập trung (nếu cấu hình)"]
```

Docker có nhiều logging driver, chẳng hạn `local`, `json-file` và những driver chuyển log đến hệ thống bên ngoài. Khả năng dùng `docker logs` phụ thuộc driver và cơ chế lưu/đọc log thực tế. Với một số driver gửi từ xa, Docker có thể dùng bộ đệm đọc cục bộ nếu cấu hình cho phép; với những cấu hình khác, `docker logs` không cung cấp đầy đủ hoặc không đọc được log.

**`docker logs` không tự đọc mọi tệp bên trong container.** Nếu ứng dụng chỉ ghi vào `/var/log/app.log` hoặc một file trong volume mà không xuất ra stdout/stderr, Docker có thể không có dữ liệu ứng dụng để hiển thị. Điều này khác với log của **Docker daemon** trên host, vốn cần công cụ quản trị host tương ứng để xem.

### Phân biệt các loại log

| Loại thông tin | Nguồn | Cách truy cập phù hợp |
| --- | --- | --- |
| Log của ứng dụng trong container | stdout/stderr được logging driver thu thập | `docker logs CONTAINER`, nếu driver hỗ trợ |
| Log daemon Docker | `dockerd` hoặc cơ chế quản lý dịch vụ của host | Ví dụ `journalctl -u docker` trên Linux dùng systemd |
| Log ứng dụng ghi vào file | File trong filesystem container hoặc volume | Công cụ của ứng dụng, mount/volume hoặc giải pháp thu thập riêng |
| Sự kiện Docker | Tạo, khởi động, dừng, chết, restart container | `docker events` |
| Trạng thái, exit code, OOM | Metadata của container | `docker inspect` |

Nhờ phân biệt nguồn, bạn tránh được việc chờ `docker logs` hiển thị một lỗi thực chất chỉ được ghi trong file riêng hoặc trong log của daemon.

## 2. Lệnh cơ bản và cách chọn đúng container

Cú pháp chính:

```bash
docker logs [OPTIONS] CONTAINER
```

`CONTAINER` là tên hoặc ID của **một container**; đây không phải tên image. Ví dụ:

```bash
docker ps
docker ps -a
docker logs api
```

- `docker ps` liệt kê container đang chạy.
- `docker ps -a` cho thấy cả container đã kết thúc, hữu ích khi ứng dụng thoát ngay sau khi khởi động.
- `docker logs api` mặc định xuất các log hiện còn mà driver cho phép đọc, từ lúc container được tạo hoặc từ phần lịch sử còn được lưu.

Không nên mặc định chạy `docker logs` không có giới hạn trên container đã hoạt động lâu: đầu ra có thể rất lớn, gây khó tìm thông tin quan trọng và làm terminal phản hồi chậm.

**Quan sát log không làm container khởi động lại hay thay đổi ứng dụng.** Tuy nhiên, đầu ra log có thể chứa dữ liệu nhạy cảm; hãy kiểm soát quyền đọc và cách chia sẻ dữ liệu thu được.

## 3. `--tail`: chỉ lấy một số dòng gần nhất

Đây là lựa chọn hữu ích nhất khi muốn nhanh chóng biết ứng dụng đang gặp chuyện gì.

```bash
docker logs --tail 20 api
```

Lệnh lấy **20 dòng log gần nhất đang có thể đọc**, thay vì toàn bộ lịch sử.

Các biến thể:

```bash
# Dùng tên tùy chọn ngắn của --tail.
docker logs -n 50 api

# Chỉ hiển thị 100 dòng cuối.
docker logs --tail=100 api

# Đọc toàn bộ lịch sử còn lưu: có thể rất lớn.
docker logs --tail=all api
```

`--tail` giới hạn **số dòng log**, không giới hạn thời gian. Nếu ứng dụng ghi 10.000 dòng mỗi phút, 100 dòng cuối có thể chỉ bao phủ vài giây. Nếu ứng dụng hiếm khi ghi log, cùng 100 dòng đó có thể trải dài nhiều ngày.

Một stack trace nhiều dòng thường chiếm nhiều dòng log, nên giới hạn quá nhỏ có thể cắt mất phần đầu lỗi. Khi cần phân tích đầy đủ, tăng `--tail` hoặc dùng bộ lọc thời gian.

### Phân biệt `--tail 0` và `--tail 50` khi theo dõi

```bash
# Không in lịch sử, chỉ chờ các dòng phát sinh từ thời điểm theo dõi.
docker logs --follow --tail 0 api

# In 50 dòng gần nhất để lấy bối cảnh, sau đó tiếp tục theo dõi.
docker logs --follow --tail 50 api
```

Khi chẩn đoán service vừa phát sinh lỗi, cách thứ hai thường hữu ích hơn vì bạn thấy vài dòng trước thời điểm kết nối vào luồng log. Khi chỉ muốn quan sát request **mới** trong lúc thử nghiệm, `--tail 0 --follow` giúp loại bỏ các dòng cũ.

## 4. `--since`: bắt đầu từ một mốc thời gian

Nếu bạn biết sự cố xuất hiện gần đây, hãy lọc log theo thời gian thay vì đoán số dòng.

```bash
# Các dòng trong khoảng 15 phút trở lại đây.
docker logs --since 15m api

# Các dòng trong 2 giờ trở lại đây.
docker logs --since 2h api
```

Docker chấp nhận thời lượng tương đối như `10m`, `1h`, `30s` và các kiểu timestamp phù hợp. Với giá trị tương đối, khoảng thời gian được tính tại lúc thực hiện lệnh; nếu chạy lại sau 5 phút, điểm bắt đầu cũng thay đổi.

Dùng timestamp tuyệt đối khi cần tái hiện cùng một khoảng thời gian, đặc biệt khi nhiều người cùng điều tra incident:

```bash
docker logs --since "2026-11-30T14:00:00+07:00" api
```

Mốc trên có múi giờ `+07:00` được chỉ định rõ. Đây là dữ liệu minh họa; thay bằng thời điểm xảy ra sự cố thật. Việc ghi đủ múi giờ giúp tránh sai lệch khi laptop, CI runner và máy chủ chạy ở các timezone khác nhau.

Nếu dùng timestamp không có thông tin timezone, Docker CLI có thể diễn giải theo múi giờ của máy chạy client. Vì vậy khi điều tra chung, ưu tiên định dạng RFC 3339 có offset hoặc ký hiệu UTC `Z`.

### `--until`: giới hạn thời điểm kết thúc

`--until` chọn giới hạn trên của khoảng thời gian hiển thị. Ví dụ xem log từ 14:00 đến 14:15 theo giờ Việt Nam:

```bash
docker logs \
  --since "2026-11-30T14:00:00+07:00" \
  --until "2026-11-30T14:15:00+07:00" \
  api
```

Lệnh thích hợp để điều tra một incident **đã kết thúc** hoặc so sánh log ở hai lần triển khai. `--until` không dừng container; nó chỉ giới hạn những bản ghi được yêu cầu. Một thời điểm bắt đầu sau thời điểm kết thúc có thể trả kết quả trống.

Có thể đặt `--since` và `--until` cùng nhau để khoanh vùng. Nếu không có log trong khoảng này, cần xem tiếp container đã chạy ở thời điểm đó chưa, bản ghi còn được giữ hay không và múi giờ có chính xác không.

## 5. `--timestamps`: làm rõ thời gian của từng dòng

Mặc định log ứng dụng có thể chỉ là:

```text
INFO request completed
ERROR database timeout
```

Bật timestamp Docker ghi nhận cho các log record:

```bash
docker logs --timestamps --tail 20 api
```

Tùy chọn rút gọn:

```bash
docker logs -t --tail 20 api
```

Kết quả có thể trông như sau (minh họa):

```text
2026-11-30T07:04:58.123456789Z INFO request completed
2026-11-30T07:05:01.987654321Z ERROR database timeout
```

Docker hiển thị timestamp theo chuẩn RFC 3339 Nano, thường có `Z` cho UTC. Ví dụ `07:05:01Z` tương ứng `14:05:01+07:00`. **Thời gian Docker gắn vào bản ghi không nhất thiết trùng với timestamp do ứng dụng tự viết trong nội dung thông điệp**. Ứng dụng có thể ghi sự kiện muộn, đệm output hoặc dùng đồng hồ khác.

| Thành phần thời gian | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Timestamp của Docker | `2026-11-30T07:05:01Z` | Mốc Docker ghi cho log record; dùng để lọc với `--since`/`--until` |
| Timestamp bên trong thông điệp ứng dụng | `2026-11-30 14:04:59 +07:00` | Mốc ứng dụng tự báo; có thể là thời gian nghiệp vụ |
| Thời gian người vận hành mở terminal | `2026-11-30 14:06:00 +07:00` | Không phải thời gian sự kiện hay thời gian record được ghi |

Khi ghép log từ API, database, worker và reverse proxy, nên đồng bộ đồng hồ bằng cơ chế phù hợp, chuẩn hóa múi giờ và dùng request ID/trace ID để liên kết sự kiện. **Lọc theo thời gian là bước tìm kiếm, không chứng minh quan hệ nhân quả** giữa những dòng xuất hiện sát nhau.

## 6. `--follow`: theo dõi nhật ký phát sinh liên tục

`--follow` hoặc `-f` yêu cầu Docker tiếp tục truyền log mới sau khi xuất phần lịch sử phù hợp:

```bash
docker logs --follow api
```

Trong thực tế nên giới hạn lượng log cũ trước khi theo dõi:

```bash
docker logs --follow --tail 100 api
```

Nếu cần timestamp:

```bash
docker logs --follow --tail 100 --timestamps api
```

Nhấn **Ctrl+C** trong terminal đang chạy `docker logs -f` để dừng **việc theo dõi log ở client**. Hành động này thông thường **không gửi tín hiệu dừng đến container**, khác với tương tác trực tiếp với ứng dụng khi chạy foreground bằng `docker run` trong một số chế độ.

Lưu ý:

- Luồng `--follow` chỉ có bản ghi mới khi ứng dụng thực sự ghi ra stdout/stderr và logging driver hỗ trợ đọc/stream.
- Nếu ứng dụng không có sự kiện mới, terminal có thể đứng yên mà container vẫn khỏe.
- Nếu tiến trình chính của container kết thúc, phiên theo dõi thường kết thúc khi không còn bản ghi để đọc; cần kiểm tra trạng thái/exit code.
- Ghi log với tần suất cao có thể khiến đầu ra cuộn nhanh; nên dùng giới hạn thời gian, lọc hoặc hệ thống quan sát phù hợp.
- `--follow` không tạo hệ thống lưu trữ lâu dài và không thay thế monitoring, alerting hay tracing.

### Công thức sử dụng hàng ngày

```bash
docker logs --follow --since 10m --tail 50 --timestamps api
```

Đọc lệnh theo thứ tự:

- Chỉ quan tâm log phát sinh kể từ khoảng **10 phút trước**.
- Giới hạn phần lịch sử được hiển thị đến **50 dòng gần nhất** trong phạm vi được lấy.
- Hiển thị timestamp cho từng bản ghi.
- Tiếp tục theo dõi log mới sau phần lịch sử ban đầu.

Có thể thay `--tail 50` bằng `--tail 0` khi chỉ cần sự kiện mới, hoặc bỏ `--follow` khi muốn một truy vấn có điểm kết thúc rõ ràng.

## 7. Thực hành: tạo log rồi thử từng bộ lọc

Bài thực hành này tạo một container Alpine in nhiều dòng định kỳ. Chỉ dùng Docker Engine hoặc Docker Desktop có khả năng kéo image `alpine:3.21`. Các lệnh xuống dòng bằng dấu `\` dành cho Bash/WSL; với PowerShell có thể nhập các tùy chọn thành một dòng.

### Bước 1. Khởi chạy container sinh log

```bash
docker run -d --name log-lab alpine:3.21 \
  sh -c 'i=1; while [ "$i" -le 120 ]; do
    echo "INFO sequence=$i";
    if [ $((i % 7)) -eq 0 ]; then
      echo "WARN simulated issue sequence=$i" >&2;
    fi;
    i=$((i + 1));
    sleep 1;
  done'
```

Đây là job thử nghiệm chạy khoảng hai phút. Các dòng `INFO` ghi ra stdout; cứ bảy vòng thì có một dòng `WARN` ghi ra stderr. Docker ghi nhận các dòng theo logging driver đã cấu hình. **Không dùng `--rm`** vì ta còn cần kiểm tra log sau khi job kết thúc.

Nếu máy đã có container tên `log-lab` từ lần thử trước, kiểm tra bằng `docker ps -a` và xóa container thử nghiệm cũ sau khi đã lưu dữ liệu cần thiết.

### Bước 2. Xem số dòng và timestamp

```bash
docker logs --tail 5 log-lab
docker logs --tail 5 --timestamps log-lab
```

Kiểm tra xem dòng cuối thay đổi như thế nào khi job tiếp tục chạy. Các dòng INFO và WARN có thể được hiển thị chung; không nên suy luận thứ tự xử lý chính xác giữa stdout và stderr chỉ dựa vào thứ tự trình bày khi hai dòng phát sinh sát nhau.

### Bước 3. Lọc theo thời gian tương đối

```bash
docker logs --since 15s --timestamps log-lab
docker logs --since 30s --tail 10 log-lab
```

So sánh số dòng được thấy. Vì job ghi khoảng một lần mỗi giây và thêm dòng WARN, `--since 15s` có thể trả về nhiều hơn 15 dòng. Đây là khác biệt giữa giới hạn **thời gian** và giới hạn **số dòng**.

### Bước 4. Theo dõi liên tục

```bash
docker logs --follow --tail 0 --timestamps log-lab
```

Quan sát các dòng mới và nhấn **Ctrl+C** để rời phiên xem log. Nếu job còn chạy, kiểm tra:

```bash
docker ps --filter name=log-lab
```

Bạn sẽ thấy việc ngắt lệnh xem log không tự dừng job.

### Bước 5. Kiểm tra sau khi job kết thúc

Đợi job hoàn thành tự nhiên hoặc dùng một container thử nghiệm khác có thời gian chạy ngắn hơn. Khi `log-lab` đã kết thúc:

```bash
docker ps -a --filter name=log-lab
docker logs --tail 10 log-lab
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}}' log-lab
```

Vì container được tạo **không có `--rm`**, Docker vẫn giữ metadata và các log còn được logging driver lưu sau khi job kết thúc. Điều này hữu ích khi điều tra một container crash ngay lúc khởi động.

Sau khi hoàn tất thí nghiệm và không cần dữ liệu của nó:

```bash
docker rm -f log-lab
```

Lệnh dọn trên chỉ dành cho container thử nghiệm có tên cố định `log-lab`; không thực hiện trên container chứa dữ liệu cần giữ.

## 8. Điều tra incident bằng khoảng thời gian xác định

Giả sử đội trực vận hành nhận cảnh báo:

- HTTP 500 tăng từ **14:05 đến 14:12** ngày 30/11/2026, giờ `+07:00`.
- Container ứng dụng tên `api`.
- Cần phân tích thông điệp trước khi lỗi bắt đầu, trong lúc lỗi và sau khi hồi phục.

Một luồng điều tra có thể như sau.

**Bước 1 – Xác nhận đúng container và vòng đời.**

```bash
docker ps -a --filter name=api
docker inspect --format \
  'status={{.State.Status}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' api
```

Nếu container chỉ được tạo sau 14:12, nó không thể chứa log của container cũ vào 14:05. Trong quá trình rollout, nhiều container có thể từng đại diện cho cùng một service; cần tìm đúng container/lần chạy hoặc dùng hệ thống logging tập trung.

**Bước 2 – Xem một khoảng rộng hơn thời gian cảnh báo.**

```bash
docker logs \
  --since "2026-11-30T14:00:00+07:00" \
  --until "2026-11-30T14:15:00+07:00" \
  --timestamps api
```

Khoảng rộng giúp nhìn thấy sự kiện ngay trước và sau giai đoạn lỗi. Nếu đầu ra quá nhiều, tăng tính chọn lọc bằng `--tail` hoặc chuyển sang hệ thống tìm kiếm log tập trung khi cần đối chiếu toàn bộ lịch sử.

**Bước 3 – Thu hẹp và theo dõi nếu lỗi còn tái diễn.**

```bash
docker logs \
  --since "2026-11-30T14:04:00+07:00" \
  --until "2026-11-30T14:08:00+07:00" \
  --tail 200 --timestamps api

docker logs --follow --tail 30 --timestamps api
```

Dùng chế độ **truy vấn khoảng đóng** để phân tích dữ kiện lịch sử, và chế độ **follow** khi cần quan sát request mới trong lúc tái hiện lỗi.

**Bước 4 – Đối chiếu tín hiệu bổ sung.** Tra cứu exit code, OOM, health check, tài nguyên, thay đổi cấu hình, database hoặc network. Nhật ký có thể cho biết ứng dụng gặp timeout nhưng không tự chứng minh timeout do DNS, proxy hay tài nguyên. Hãy dùng thông điệp, timestamp và correlation ID để chọn bước kiểm tra tiếp theo.

> **Lưu ý về dữ liệu thời gian:** Timestamp đi kèm `--timestamps` là timestamp Docker ghi cho log record, còn cảnh báo có thể dựa trên timestamp do ứng dụng hoặc hệ thống giám sát cấp. Sai lệch đồng hồ, buffering và timezone có thể khiến các nguồn này lệch vài giây hoặc hơn.

## 9. Theo dõi log với Docker Compose

Khi sử dụng Docker Compose, thay vì nhớ tên container, người vận hành thường muốn xem log của một **service** trong dự án.

Ví dụ `compose.yaml` đơn giản:

```yaml
services:
  api:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "while true; do echo 'worker heartbeat'; sleep 5; done"]
```

Sau khi khởi chạy bằng `docker compose up -d` trong thư mục có file Compose:

```bash
# Xem 30 dòng gần nhất của một service.
docker compose logs --tail 30 api

# Theo dõi worker, có timestamp.
docker compose logs --follow --tail 20 --timestamps worker

# Xem log các service trong khoảng 10 phút gần đây.
docker compose logs --since 10m --tail 100 --timestamps

# Chỉ theo dõi log mới của hai service.
docker compose logs --follow --tail 0 api worker
```

Docker Compose thường thêm **tiền tố tên service/container** trước dòng log để giúp phân biệt nguồn khi có nhiều container. Khi một service được scale thành nhiều replica, log của các container có thể đan xen nhau; timestamp và tiền tố giúp biết dòng nào thuộc replica nào. Có thể dùng các tùy chọn Compose như `--no-log-prefix` khi thật sự muốn bỏ tiền tố, nhưng điều đó làm mất thông tin nguồn trong đầu ra tổng hợp.

Nếu một container của service đã bị thay thế hoặc bị xóa trong quá trình triển khai, `docker compose logs` không phải công cụ truy hồi vô hạn mọi instance từng tồn tại. Đối với hệ thống cần theo dõi lịch sử xuyên qua rollout, hãy dùng log aggregation tập trung và gắn metadata về service, môi trường, phiên bản image, container ID.

Kết thúc thực hành Compose khi không còn cần service:

```bash
docker compose down
```

Chỉ chạy tại đúng dự án thử nghiệm; lệnh này dừng và xóa các container/network do Compose quản lý trong dự án đó.

## 10. Vì sao log bị thiếu, mất hoặc không có dòng mới?

Bộ lọc chính xác không giúp được nếu nguồn log chưa được ghi nhận hoặc đã bị xóa. Khi `docker logs` trả về trống, hãy kiểm tra theo từng lớp.

| Triệu chứng | Giả thuyết cần kiểm tra | Bước kiểm tra hợp lý |
| --- | --- | --- |
| `docker logs` trống nhưng container `running` | Ứng dụng ghi vào file riêng, chưa có sự kiện hoặc output đang được buffer | Kiểm tra log config ứng dụng, stdout/stderr, thử sinh sự kiện hợp lệ |
| `--since 5m` trống, `--tail 50` có dữ liệu | Không có log trong 5 phút gần đây hoặc thời gian host lệch | Xem `--timestamps`, trạng thái ứng dụng và đồng hồ |
| `--tail 10` chỉ trả vài dòng | Driver chỉ còn ít log, container vừa tạo hoặc dữ liệu đã bị xoay vòng | Kiểm tra thời điểm start và chính sách retention |
| `docker logs -f` không xuất thêm | Ứng dụng không ghi log, bị treo, dừng hoặc logging driver không stream được | `docker ps -a`, `docker inspect`, hành vi ứng dụng |
| Log chỉ có từ lần khởi động hiện tại | Container trước đã bị xóa/thay thế | Tìm container ID cũ hoặc kho logging tập trung |
| Log lỗi ngay lúc ứng dụng khởi động rồi mất | Container được chạy với `--rm` và đã bị xóa | Chạy lại môi trường thử nghiệm không dùng `--rm` để giữ metadata |
| `docker logs` báo logging driver không hỗ trợ đọc | Driver đích và cấu hình đọc local không phù hợp | Xem driver của container, hệ thống thu thập log đích |
| Log có thời gian sai dự kiến | Múi giờ trong thông điệp, timestamp record, đồng hồ khác nhau | `--timestamps`, chuẩn hóa UTC/offset, so sánh hệ thống |

### Kiểm tra logging driver đang dùng

```bash
docker info --format '{{.LoggingDriver}}'
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api
docker inspect --format '{{json .HostConfig.LogConfig.Config}}' api
```

- `docker info` cho biết **logging driver mặc định của daemon**.
- `docker inspect` cho biết **driver và options thực tế của container cụ thể**.
- Một container đã được tạo có thể không dùng default hiện tại nếu daemon được đổi cấu hình về sau.

Không nên dựa vào việc một lệnh `docker logs` hoạt động trên laptop để khẳng định nó cung cấp toàn bộ lịch sử ở server có driver hoặc chính sách log khác.

## 11. Log rotation và giới hạn lưu trữ

Nhật ký có thể tăng liên tục. Nếu không có retention phù hợp, log chiếm dung lượng disk và ảnh hưởng độ ổn định của host. Ngược lại, rotation khiến các bản ghi rất cũ không còn được giữ, nên `--since` không thể truy xuất những gì đã bị xóa.

Với logging driver `json-file`, có thể giới hạn dữ liệu cho một **container mới** bằng tùy chọn:

```bash
docker run -d --name rotated-log \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  alpine:3.21 sh -c 'while true; do echo "heartbeat"; sleep 5; done'
```

Đây là minh họa chính sách giữ log; sau đó quan sát:

```bash
docker inspect --format '{{json .HostConfig.LogConfig}}' rotated-log
docker rm -f rotated-log
```

`max-size` là giới hạn kích thước mỗi tệp log, còn `max-file` xác định số tệp giữ lại trong cơ chế rotation của `json-file`. Tùy logging driver, cách cấu hình và ý nghĩa chi tiết có thể khác nhau. Đặt `max-file` cần đi cùng một `max-size` có hiệu lực để rotation hoạt động theo dự định.

Trên Linux Docker Engine, cấu hình logging driver mặc định thường đặt trong `/etc/docker/daemon.json`. Ví dụ dùng driver `local` để có rotation quản lý sẵn:

```json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Các giá trị trong `log-opts` của `daemon.json` được biểu diễn bằng **chuỗi**. Việc chỉnh cấu hình daemon và khởi động lại cần thực hiện có kế hoạch trên máy đang chạy dịch vụ; cấu hình default mới thường áp dụng cho **container được tạo sau đó**, không tự thay driver của container đang tồn tại.

**Không xóa hay sửa trực tiếp tệp log nội bộ của Docker** trong thư mục dữ liệu daemon để giải phóng dung lượng. Hãy dùng cấu hình rotation/retention và công cụ quản trị thích hợp. Một môi trường production cần lịch sử dài để audit, điều tra sự cố hoặc phân tích bảo mật thường phải gửi log đến hệ thống tập trung với giới hạn truy cập và thời gian lưu rõ ràng.

## 12. Kết hợp nhật ký với tín hiệu chẩn đoán khác

Log cho biết ứng dụng đã ghi thông điệp gì. Để hiểu **trạng thái thực tế**, cần kết hợp thêm quan sát Docker Engine:

```bash
# Tiến trình đã dừng hay còn chạy?
docker ps -a --filter name=api

# Lần khởi động và exit code gần nhất.
docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' api

# Mức sử dụng tài nguyên thời điểm hiện tại.
docker stats --no-stream api

# Theo dõi sự kiện Docker liên quan trong tương lai.
docker events --filter container=api
```

Nếu container thoát với mã `137`, log có thể dừng đột ngột; cần kiểm tra OOM và các tín hiệu dừng, không kết luận chỉ từ số 137. Nếu container còn `running` nhưng log ngừng, ứng dụng có thể đang nhàn rỗi, bị treo, ngừng ghi log hoặc logging path có vấn đề. Nếu `docker logs -f` không xuất dòng mới, bản thân điều đó **không chứng minh** service đã chết.

Trong quá trình điều tra, giữ các câu hỏi riêng biệt:

- **Cái gì đã xảy ra?** Log ứng dụng và Docker events.
- **Khi nào?** Timestamp, timezone, thời điểm tạo/dừng container.
- **Ở instance nào?** Container ID, Compose service, replica, image digest.
- **Tác động ra sao?** Request errors, health status, CPU/RAM, queue backlog.
- **Vì sao?** Cần kết hợp thông điệp lỗi, trạng thái, dependency và bằng chứng từ hạ tầng; không suy đoán từ một dòng log đơn lẻ.

## 13. Vận hành an toàn khi theo dõi nhật ký

Log giúp xử lý sự cố nhưng cũng có thể tiết lộ password, token, API key, dữ liệu cá nhân hoặc nội dung request. Một quy trình thực tế nên:

1. **Không ghi secret vào log** ngay từ ứng dụng; dùng masking/redaction khi phù hợp.
2. **Chỉ đọc container và môi trường được phép**, vì quyền truy cập Docker daemon thường có phạm vi rất lớn.
3. **Giới hạn thời gian và số dòng** khi chia sẻ dữ liệu điều tra, tránh xuất toàn bộ lịch sử không liên quan.
4. **Giữ timestamp, container ID và bối cảnh** khi trích log, để người nhận có thể kiểm chứng.
5. **Bảo vệ dữ liệu lưu trữ và chính sách retention**, đặc biệt khi tập trung log từ nhiều dịch vụ và môi trường.
6. **Không coi stdout/stderr là kho lưu trữ vĩnh viễn**: cấu hình rotation, việc xóa container hoặc thay đổi logging driver ảnh hưởng lịch sử.

Đối với ứng dụng có tải lớn, nên chuẩn hóa log cấu trúc (ví dụ JSON mỗi dòng), có mức `INFO`/`WARN`/`ERROR`, request ID hoặc trace ID và tên service. Điều này giúp tìm theo thuộc tính ở công cụ logging tập trung, trong khi `docker logs` vẫn hữu ích cho kiểm tra nhanh tại một container.

## 14. Câu hỏi tự kiểm tra và bài tập

**Bài tập A – Phân biệt thời gian và số dòng.** Container ghi 600 dòng mỗi phút. Nếu chạy `docker logs --tail 100`, bạn kỳ vọng thấy bao nhiêu phút lịch sử? Vì sao dùng `--since 10m` là phù hợp hơn nếu cần xem đúng 10 phút trước?

**Bài tập B – Theo dõi một yêu cầu mới.** Bạn chỉ muốn xem log phát sinh sau khi bắt đầu gửi một request thử nghiệm, không muốn dữ liệu cũ. Hãy viết một lệnh bắt đầu với `docker logs --follow` và không hiển thị log lịch sử. Sau khi xong, cách thoát phiên theo dõi mà không dừng container là gì?

**Bài tập C – Mốc giờ có múi giờ.** Cảnh báo xảy ra từ 16:20 đến 16:35 theo giờ Việt Nam. Hãy viết lệnh `docker logs` chỉ lấy khoảng đó và hiển thị timestamp, dùng ngày xảy ra cảnh báo thực tế.

**Bài tập D – Container dừng.** `docker ps` không còn hiển thị `api`, nhưng `docker ps -a` có `api Exited (1)`. Bạn sẽ đọc các dòng cuối và kiểm tra exit code bằng những lệnh nào? Khi nào `docker logs` không còn truy cập được lịch sử?

**Bài tập E – Log trống.** Ứng dụng ghi tất cả thông điệp vào `/var/log/app.log` trong container và không ghi stdout/stderr. Vì sao `docker logs api` có thể trống? Hai cách sửa ở cấp ứng dụng/thu thập log là gì?

### Đáp án định hướng

- **A:** Khoảng 10 giây nếu tốc độ đều 600 dòng/phút; `--tail` chọn số dòng, `--since` chọn thời gian.
- **B:** `docker logs --follow --tail 0 api`; dùng Ctrl+C để dừng phiên log.
- **C:** `docker logs --since "YYYY-MM-DDT16:20:00+07:00" --until "YYYY-MM-DDT16:35:00+07:00" --timestamps api`, thay ngày thật.
- **D:** `docker logs --tail 100 --timestamps api` và `docker inspect --format '{{.State.ExitCode}}' api`; lịch sử có thể mất khi container bị xóa hoặc không được driver/retention giữ.
- **E:** Docker logs chỉ đọc dữ liệu qua logging driver; nên cấu hình ứng dụng xuất ra stdout/stderr hoặc dùng giải pháp thu thập đúng file/volume và lưu tập trung.

## Ghi nhớ

- **`--tail N`** giới hạn số dòng lịch sử; **`--since`/`--until`** giới hạn khoảng thời gian; **`--timestamps`** làm rõ mốc của từng record; **`--follow`** tiếp tục nhận log mới.
- **`docker logs --follow --tail 50 --since 10m --timestamps CONTAINER`** là công thức hữu ích để theo dõi một container có sẵn mà không phải đọc toàn bộ log từ đầu.
- Container đã dừng vẫn có thể đọc log nếu còn tồn tại và driver còn giữ dữ liệu; container đã bị xóa hoặc log đã bị rotation không thể được `docker logs` khôi phục.
- Nhật ký chỉ là một nguồn bằng chứng. Kết hợp với `docker inspect`, `docker events`, trạng thái health, metrics và log của các dịch vụ phụ thuộc để chẩn đoán chính xác.

Khi biết chọn số dòng, thời gian và chế độ theo dõi phù hợp, bạn có thể dùng Docker Engine và Compose để quan sát ứng dụng nhanh, có bối cảnh và ít gây quá tải hơn. Với môi trường dài hạn, các nguyên tắc đó cần đi kèm chuẩn hóa log, giới hạn lưu trữ, bảo mật dữ liệu và hệ thống logging tập trung khi cần.
