# Logging driver, nơi lưu và chính sách xoay vòng nhật ký

Khi một ứng dụng chạy trong Docker bị lỗi, lệnh đầu tiên thường là `docker logs`. Nhưng **log thực sự được lưu ở đâu, bao lâu, theo định dạng nào và khi nào bị xóa** lại phụ thuộc vào **logging driver** mà Docker Engine sử dụng. Nếu không đặt chính sách lưu trữ, một ứng dụng liên tục ghi log có thể làm đầy ổ đĩa của host; ngược lại, xoay vòng quá nhỏ khiến mất dữ liệu cần để điều tra sự cố.

Bài này nằm trong chương **Kiểm tra và nhật ký** của module Docker về triển khai và vận hành ứng dụng. Mục tiêu là hiểu đường đi của nhật ký từ tiến trình trong container đến Docker Engine, phân biệt lưu cục bộ với chuyển tiếp từ xa, cấu hình rotation và retention có giới hạn, kiểm chứng bằng CLI/Compose và chọn giải pháp phù hợp với vận hành, hiệu năng, bảo mật chuỗi cung ứng và xử lý sự cố.

## 1. Từ ứng dụng tới logging driver: mô hình cần nhớ

Trong mô hình phổ biến, tiến trình ứng dụng ghi thông điệp vào hai luồng chuẩn:

- **stdout (standard output):** thường mang thông tin hoạt động, sự kiện hoặc kết quả.
- **stderr (standard error):** thường mang cảnh báo hoặc lỗi. Việc phân loại mức `INFO`, `WARN`, `ERROR` do ứng dụng quyết định; Docker không tự suy ra mọi mức log từ luồng ghi.

Docker Engine/container runtime thu nhận các luồng này và sử dụng **logging driver** để xử lý chúng. Driver có thể ghi xuống vùng lưu trữ cục bộ hoặc gửi đến một đích khác, tùy cấu hình.

~~~mermaid
flowchart LR
    A["Ứng dụng trong container"] -->|"stdout / stderr"| R["Docker Engine / logging pipeline"]
    R --> D{"Logging driver"}
    D -->|"json-file"| J["JSON log files<br/>trên host của Engine"]
    D -->|"local"| L["Lưu trữ cục bộ<br/>định dạng tối ưu, có rotation"]
    D -->|"journald"| JR["systemd journal<br/>trên Linux host"]
    D -->|"syslog / fluentd / gelf / cloud"| REM["Bộ thu nhận log<br/>hoặc dịch vụ từ xa"]
    J --> Q["docker logs (khi driver hỗ trợ)"]
    L --> Q
    JR --> Q
    REM -.->|"Tùy hỗ trợ đọc / cache cục bộ"| Q
~~~

Sơ đồ biểu diễn **đường xử lý logic**. Chi tiết triển khai có thể khác giữa Docker Engine trên Linux, Docker Desktop chạy trong máy ảo, plugin logging driver và dịch vụ quan sát tập trung.

**Điểm quan trọng:** `docker logs` là một giao diện để đọc log container từ hệ thống logging của Docker; nó **không phải** bằng chứng rằng toàn bộ lịch sử log luôn nằm trong một file văn bản dễ đọc.

### 1.1. Log của ứng dụng khác log của Docker Engine

Ba loại log thường bị nhầm:

| Loại | Ví dụ | Xem ở đâu? |
|---|---|---|
| **Log ứng dụng/container** | HTTP request, traceback, lỗi kết nối Redis của tiến trình đang chạy trong container | `docker logs`, `docker compose logs` hoặc hệ thống thu thập log tương ứng |
| **Log Docker Engine/daemon** | Docker daemon khởi động, lỗi driver hoặc runtime, sự kiện quản trị Engine | Nhật ký dịch vụ Docker trên Linux, Docker Desktop diagnostics hoặc cơ chế logging của môi trường host |
| **Log quá trình build image** | Thông báo `RUN`, lỗi compiler, output BuildKit khi xây image | Output `docker build`, `docker buildx build` hoặc pipeline CI; **không mặc nhiên thuộc log container đang chạy** |

Ví dụ `docker build --progress=plain .` làm rõ output của các bước build, nhưng không thay thế `docker logs` của ứng dụng sau khi image được triển khai.

### 1.2. Docker không tự đọc mọi file log bên trong container

Nếu ứng dụng chỉ ghi vào `/var/log/app.log` hoặc `/app/logs/error.log` bên trong filesystem container, `docker logs` **có thể trống**. Nguyên nhân: mặc định logging pipeline thu **stdout/stderr của tiến trình container**, không tự quét mọi đường dẫn log.

Cách triển khai thường được ưu tiên là cấu hình ứng dụng ghi log ra stdout/stderr. Một số image có sẵn đã chuyển các file log thông qua symlink đến `/dev/stdout` và `/dev/stderr`, nhưng không được giả định mọi image đều làm vậy.

Khi ứng dụng bắt buộc phải ghi file, cần có chiến lược riêng: agent/sidecar đọc file, bind mount hoặc volume có quyền phù hợp, log shipping và rotation đúng nơi file được tạo. **Rotation của Docker logging driver không tự xoay vòng file `/var/log/app.log` do ứng dụng tự ghi.**

## 2. Logging driver quyết định điều gì?

Logging driver là cơ chế Docker dùng để xử lý bản ghi của mỗi container. Một cấu hình thường xác định:

1. **Đích nhận:** vùng lưu trữ do Docker quản lý, Linux journal, syslog server, Fluentd, dịch vụ cloud...
2. **Định dạng và metadata:** cách lưu nội dung, timestamp, stdout/stderr, nhãn hoặc thông tin container.
3. **Khả năng đọc lại:** `docker logs` có thể lấy log từ driver hoặc cache hay không.
4. **Giới hạn dung lượng và vòng đời:** driver có hỗ trợ max-size, max-file, nén, retention, hoặc áp dụng chính sách của hệ thống đích.
5. **Tác động khi đích chậm/gián đoạn:** có cần buffer không, có thể gây chậm ứng dụng hay mất log hay không.

Các driver phổ biến:

| Driver | Đích/lưu trữ chính | Rotation/retention | Nhận xét thực tế |
|---|---|---|---|
| `json-file` | File JSON theo container ở phía **Docker Engine host** | Cấu hình bằng `max-size`, `max-file`; nếu giữ mặc định không có giới hạn size thì log có thể tăng không kiểm soát | Tương thích rộng và thường là driver mặc định của Docker Engine |
| `local` | Vùng dữ liệu log cục bộ do Docker quản lý, định dạng tối ưu | Có cơ chế xoay vòng và nén mặc định; tùy chỉnh giới hạn | Hợp lý khi cần log cục bộ có giới hạn, đọc bằng `docker logs` |
| `journald` | systemd journal trên Linux host hỗ trợ journald | Theo chính sách journald của host | Phù hợp hạ tầng Linux đã vận hành bằng journal |
| `syslog` | Syslog daemon/collector, có thể trên host hoặc từ xa | Phụ thuộc nơi nhận, không dùng `max-size`/`max-file` của `json-file` | Tích hợp hệ thống syslog/siem có sẵn |
| `fluentd` | Bộ thu thập Fluentd | Theo collector/storage phía sau | Chuyển log tới pipeline xử lý có cấu trúc |
| `gelf` | Endpoint GELF, thường kết nối hệ thống tổng hợp log | Theo backend nhận log | Dùng khi kiến trúc quan sát chọn GELF |
| Driver cloud, ví dụ `awslogs` | Dịch vụ log cloud tương ứng | Theo cấu hình dịch vụ và chính sách retention ở đích | Dễ gom log trong hệ sinh thái cloud, cần quyền và cấu hình chuẩn |
| `none` | Không lưu log qua logging driver Docker | Không có log container qua driver | Chỉ chọn khi đã có cơ chế logging khác và chấp nhận mất khả năng đọc qua `docker logs` |

Driver và tính năng hỗ trợ có thể phụ thuộc phiên bản Docker, hệ điều hành host và plugin đang cài. Không nên chọn driver chỉ theo tên; hãy xác nhận **đích lưu, khả năng truy vấn, quyền truy cập, cơ chế rotation và chi phí**.

### 2.1. `json-file` và `local` khác nhau thế nào?

**`json-file`** ghi những bản ghi JSON, thường gồm nội dung log, stream và timestamp. Nó dễ tương thích với công cụ cũ, nhưng việc giữ file log **không giới hạn** có thể khiến ổ đĩa đầy theo thời gian. Nếu dùng, cần đặt rotation rõ ràng khi phù hợp.

**`local`** là driver lưu log cục bộ bằng định dạng Docker quản lý, tối ưu hơn về lưu trữ; driver có **rotation mặc định** và hỗ trợ nén. Không nên mở file dữ liệu của `local` rồi giả định đó là từng dòng JSON văn bản. Dùng `docker logs` để đọc.

Ví dụ so sánh trong một môi trường vận hành điển hình:

| Tiêu chí | `json-file` | `local` |
|---|---|---|
| Phù hợp khi | Cần tương thích công cụ đọc JSON log hoặc có hệ thống tích hợp sẵn | Muốn logging cục bộ với rotation, ít phải xử lý trực tiếp file |
| Có thể `docker logs`? | Có | Có |
| Rotation mặc định | Không có giới hạn kích thước, trừ khi cấu hình | Có rotation và nén mặc định |
| Dạng lưu | JSON trên filesystem Docker Engine host | Định dạng log cục bộ Docker quản lý |
| Cấu hình chính | `max-size`, `max-file`; một số tuỳ chọn thêm như `compress` | `max-size`, `max-file`, `compress` |
| Nguy cơ vận hành | Tăng dung lượng nếu thiếu chính sách | Vẫn cần tính dung lượng tổng khi số container lớn |

**Không dùng `json-file` và `local` như công cụ quản lý log ứng dụng ở mức nghiệp vụ.** Cả hai cung cấp lưu trữ/đọc log ở lớp Docker, còn cấu trúc bản ghi, mức log, request ID và loại bỏ dữ liệu nhạy cảm phải được thiết kế ở ứng dụng.

## 3. Nơi log được lưu: Linux host, Docker Desktop và hệ thống từ xa

### 3.1. Trên Docker Engine chạy trực tiếp ở Linux

Với `json-file`, Docker thường quản lý log file trong vùng dữ liệu của daemon, ví dụ theo đường dẫn có dạng:

~~~text
/var/lib/docker/containers/<container-id>/<container-id>-json.log
~~~

**Đây là đường dẫn minh họa, không phải hợp đồng giao diện ổn định.** Đường dẫn thật có thể khác do rootless Docker, `data-root`, snapshotter, phiên bản Engine hoặc thiết lập bảo mật. Một số cấu hình lưu dữ liệu theo cơ chế khác.

Có thể xem Docker báo đường dẫn log của container:

~~~bash
docker inspect --format '{{.LogPath}}' my-container
~~~

Trường `LogPath` có thể trống hoặc không phải đường dẫn đọc được từ terminal hiện tại khi driver khác `json-file`, khi Docker chạy ở VM hoặc khi cách lưu trữ thay đổi. Để đọc log, **ưu tiên `docker logs` hoặc hệ thống nhận log đã cấu hình**.

Không sửa, xóa, truncate hoặc xoay vòng thủ công file log bên dưới vùng lưu trữ nội bộ của Docker đang chạy. Docker quản lý các file/offset này; can thiệp từ bên ngoài có thể gây sai dữ liệu hoặc lỗi. Hãy cấu hình rotation bằng logging driver và dùng cơ chế vận hành phù hợp.

### 3.2. Trên Windows/macOS với Docker Desktop

Linux container sử dụng Docker Engine trong môi trường Linux do Docker Desktop quản lý (WSL 2 hoặc VM tùy hệ điều hành/backend). Vì vậy:

- **Log cục bộ thuộc vùng lưu trữ Linux của Engine/VM**, không nhất thiết là một thư mục ứng dụng trong Windows Explorer hoặc macOS Finder.
- Kết quả `docker inspect ... .LogPath` có thể là đường dẫn **bên trong VM**, máy host không mở trực tiếp được.
- Giới hạn dung lượng cho VM/Docker Desktop có thể khiến logging làm đầy vùng lưu trữ ngay cả khi hệ điều hành host còn dung lượng ở ổ khác.
- Khi cần lưu trữ dài hạn hoặc gom log nhiều máy, có thể chuyển log tới nền tảng quản lý tập trung theo chính sách tổ chức.

Không truy cập hoặc chỉnh sửa các thư mục nội bộ của Docker Desktop/WSL để “dọn log”. Một thao tác reset dữ liệu Docker Desktop có thể xóa cả image, container và volume, vượt xa nhu cầu xóa log.

### 3.3. Khi dùng journald hoặc logging từ xa

Với `journald`, nơi giữ dữ liệu là **systemd journal** của Linux host chạy Docker Engine. Có thể sử dụng `journalctl` trên đúng Linux host nếu được cấp quyền và môi trường hỗ trợ, nhưng Docker Desktop hoặc hệ thống không dùng systemd có thể không cung cấp cách truy cập giống máy Linux thông thường.

Với `syslog`/`fluentd`/`gelf`/driver cloud, dữ liệu có thể được gửi ra collector hoặc backend khác. Khi ấy **thời gian lưu, bảo mật truyền tải, khả năng tìm kiếm và chính sách xóa** thuộc hệ thống đích. Không mặc định chỉ định driver từ xa đồng nghĩa log đã tới đích an toàn; phải kiểm chứng kết nối, quyền ghi, buffer, thông báo lỗi và cơ chế xử lý khi đích không sẵn sàng.

## 4. Xoay vòng log và retention là hai việc liên quan nhưng khác nhau

**Rotation (xoay vòng)**: khi file hoặc phần log hiện tại đạt ngưỡng, hệ thống chuyển sang phần log mới và giữ/xóa/nén các phần cũ theo chính sách.

**Retention (lưu giữ)**: quy định dữ liệu còn được giữ lại trong thời gian hoặc dung lượng bao lâu, để phục vụ điều tra, kiểm toán, bảo mật và giới hạn chi phí. Rotation theo dung lượng **không tương đương** retention “giữ 30 ngày”: ứng dụng ghi nhiều có thể xóa log cũ trong vài giờ, còn ứng dụng ít ghi có thể giữ log lâu hơn nhiều.

Ví dụ đặt:

~~~text
max-size = 10m
max-file = 3
~~~

Nếu driver hỗ trợ tùy chọn này, mỗi container giữ tối đa khoảng **3 phần log**, mỗi phần được giới hạn theo ngưỡng cấu hình (không tính overhead/metadata và khác biệt thực thi). Kích thước tổng gần mức **30 MiB/container**, nhưng **không phải hạn mức ổ đĩa cứng tuyệt đối** cho toàn Docker host.

Khi có 100 container áp dụng cùng chính sách, ước tính phần log có thể lên tới khoảng:

~~~text
100 container × 3 file × 10 MiB ≈ 3.000 MiB ≈ 2,93 GiB
~~~

Ngoài phần log còn cần dung lượng cho image, writable layer, volume, cache build, metadata Docker và hệ điều hành. Với nén, dung lượng thực tế có thể thấp hơn, nhưng không nên thiết kế ngân sách ổ đĩa dựa trên giả định log sẽ nén rất tốt.

### 4.1. Các tham số rotation thường gặp

| Tham số | Mục đích | Ví dụ |
|---|---|---|
| `max-size` | Ngưỡng dung lượng cho một phần log trước khi xoay vòng | `10m`, `20m` |
| `max-file` | Số phần/file log được giữ theo driver hỗ trợ | `3`, `5` |
| `compress` | Có nén phần log đã xoay vòng hay không, nếu driver hỗ trợ | `true`, `false` |
| Chính sách bên ngoài | Số ngày lưu, loại dữ liệu, quyền truy vấn, lưu trữ lạnh | 7/30/90 ngày theo quy định của tổ chức |

Với `json-file`, `max-size` cần được cấu hình khi muốn giới hạn dung lượng; `max-file` chỉ có ý nghĩa hữu ích khi rotation được bật. Các giá trị `log-opts` trong JSON daemon phải là **chuỗi**, kể cả các giá trị trông như số và boolean.

Chú ý: `docker logs --since 24h` **lọc dữ liệu còn được lưu**, không buộc Docker giữ log đủ 24 giờ. Nếu log đã bị xoay vòng/xóa hoặc container đã bị xóa, tùy chọn `--since` không thể tái tạo lịch sử đã mất.

### 4.2. Chọn giới hạn dựa trên tốc độ log

Khi cần thiết kế retention, hãy đo lượng log thực tế:

1. Ước tính số bản ghi/giây ở tải bình thường và tải đỉnh.
2. Ước tính kích thước trung bình của một bản ghi sau khi đóng gói.
3. Tính lượng dữ liệu sinh ra mỗi ngày, nhân với số replica/container.
4. Chọn mức lưu cục bộ cho **chẩn đoán ngắn hạn** và hệ thống tập trung cho **truy vấn/lưu lâu dài**, nếu cần.
5. Thiết lập cảnh báo dung lượng đĩa và xác nhận thời gian lưu bằng thí nghiệm phát log.

Ví dụ minh họa: một container tạo 5 bản ghi/giây, mỗi bản ghi chiếm trung bình 400 byte sau khi đóng gói thì tạo khoảng 2.000 byte/giây, tương đương gần 173 MB/ngày trước nén. Nếu giới hạn cục bộ khoảng 30 MiB, khoảng lưu lại có thể ngắn hơn một ngày khá nhiều. Các phép tính chỉ để lập ngân sách; **kích thước thực tế phải đo**.

## 5. Ba cấp cấu hình: daemon mặc định, container, Docker Compose

### 5.1. Cấu hình mặc định cho container mới ở Docker Engine

Trên một Docker Engine Linux tự quản lý, cấu hình daemon có thể đặt trong `/etc/docker/daemon.json`. Đây là **mẫu JSON để hiểu cú pháp**, không yêu cầu bạn thay đổi cấu hình máy đang dùng trong bài thực hành:

~~~json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "20m",
    "max-file": "5",
    "compress": "true"
  }
}
~~~

Ý nghĩa: đặt driver mặc định là `local` và chỉ định giới hạn log cho các container **được tạo sau khi daemon áp dụng cấu hình**. Với Docker Desktop, thiết lập Engine thường được quản lý từ **Settings > Docker Engine** thay vì tự sửa file trong VM/WSL. Khi sửa cấu hình Docker daemon, cần kiểm tra JSON, cách nạp lại cấu hình và khả năng gián đoạn Engine theo hướng dẫn môi trường.

**Thay đổi mặc định của daemon không tự đổi logging driver của container đã tồn tại**. Việc dừng/khởi động lại container cũ cũng không chuyển container đó sang driver mới. Cần **tạo lại container** để nhận cấu hình logging mới, ví dụ thông qua `docker compose up` khi thay đổi cấu hình dịch vụ, hoặc quy trình thay thế container đã được lên kế hoạch.

Kiểm tra driver mặc định thực tế của Engine đang nối:

~~~bash
docker info --format '{{.LoggingDriver}}'
~~~

Không suy đoán driver mặc định từ việc `docker logs` đang hoạt động; cả `json-file` lẫn `local` đều có thể đọc được bằng lệnh này.

### 5.2. Cấu hình riêng khi tạo container

Có thể ghi đè driver và giới hạn cho từng container:

~~~bash
docker run -d \
  --name log-demo \
  --log-driver local \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  nginx:alpine
~~~

Ví dụ trên dùng cú pháp xuống dòng của shell Linux/macOS/WSL. Nếu chạy trong PowerShell, có thể nhập **một dòng**:

~~~powershell
docker run -d --name log-demo --log-driver local --log-opt max-size=10m --log-opt max-file=3 nginx:alpine
~~~

Kiểm tra cấu hình đã gắn với container:

~~~bash
docker inspect log-demo --format '{{json .HostConfig.LogConfig}}'
docker logs --tail 20 log-demo
~~~

Kết quả `LogConfig` sẽ chứa `Type` là `local` và `Config` với các tùy chọn cấu hình đã truyền. Tên/kiểu trường hiển thị dưới dạng JSON; không nên nhầm với `docker info`, vì `docker info` chỉ thể hiện **driver mặc định của daemon**, không nhất thiết là driver đã ghi đè ở từng container.

Dọn container lab:

~~~bash
docker rm -f log-demo
~~~

Cần nhớ tùy chọn `--log-driver`/`--log-opt` được áp dụng **khi tạo container**. Không dùng `docker restart log-demo` để đổi `max-file` của container đó.

### 5.3. Cấu hình trong Docker Compose

Một dự án nhiều service có thể đặt logging riêng cho từng service. Ví dụ `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "while true; do echo worker-alive; sleep 30; done"]
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "2"
~~~

Hai service có mức log khác nhau: web có thể ghi nhiều request, worker có thể phát nhiều thông điệp trạng thái. Trong môi trường thực, phải đo tải rồi quyết định chính sách; giá trị trong ví dụ chỉ nhằm thực hành.

Đứng tại thư mục có `compose.yaml`:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail 20 web
docker compose logs --tail 20 worker
~~~

`docker compose config --quiet` kiểm tra cấu hình trước khi tạo tài nguyên. `docker compose logs` hiển thị log theo service nếu driver/cache hiện tại hỗ trợ đọc. Để xem logging driver của container cụ thể:

~~~bash
docker compose ps -q web
~~~

Lấy container ID trả về và dùng:

~~~bash
docker inspect <container-id> --format '{{json .HostConfig.LogConfig}}'
~~~

Thay `<container-id>` bằng ID thực. Nếu muốn kiểm tra service worker, làm tương tự với `docker compose ps -q worker`.

Sau khi thay cấu hình `logging` của Compose, sử dụng `docker compose up -d` để Compose đối chiếu cấu hình và **tái tạo container khi cần**; `docker compose restart` chỉ restart container hiện có nên không áp dụng thay đổi logging driver đã dùng lúc tạo.

Dọn tài nguyên của đúng dự án lab:

~~~bash
docker compose down
~~~

Lệnh `down` mặc định không xóa named volume nếu có. Tránh thêm `--volumes` nếu chưa xác nhận dữ liệu không cần giữ.

## 6. Thực hành A — Xem log và xác nhận driver bằng CLI

Mục tiêu: kiểm tra ứng dụng ghi stdout/stderr, theo dõi log, đọc lại theo thời gian và đối chiếu driver được cấu hình. Ví dụ dùng image `alpine:3.21`, chỉ yêu cầu Docker Engine Linux đang chạy.

**Trong shell Bash/WSL/macOS**, chạy một container phát 20 bản ghi:

~~~bash
docker run -d --name log-stream-lab \
  --log-driver local \
  --log-opt max-size=1m \
  --log-opt max-file=3 \
  alpine:3.21 \
  sh -c 'i=0; while [ "$i" -lt 20 ]; do echo "INFO tick=$i"; echo "WARN tick=$i" >&2; i=$((i+1)); sleep 1; done'
~~~

Ở đây:

- `echo "INFO..."` ghi stdout.
- `echo "WARN..." >&2` ghi stderr.
- Driver `local` thu cả hai luồng; không cần ứng dụng tạo file `/var/log/...`.
- Sau khoảng 20 lần lặp, tiến trình chính kết thúc và container chuyển thành trạng thái `Exited`; log vẫn có thể đọc nếu container chưa bị xóa.

Quan sát ở terminal:

~~~bash
docker ps -a --filter name=log-stream-lab
docker logs --tail 10 log-stream-lab
docker logs --timestamps --since 1m log-stream-lab
docker inspect log-stream-lab --format '{{json .HostConfig.LogConfig}}'
~~~

Nếu tiến trình chưa in đủ 20 lượt khi đọc, kết quả tạm thời chỉ có những dòng đã phát ra. Có thể theo dõi log trực tiếp:

~~~bash
docker logs --follow --timestamps log-stream-lab
~~~

Lệnh `--follow` theo dõi bản ghi đến khi tiến trình/stream kết thúc; có thể ngừng xem bằng Ctrl+C mà không coi đó là yêu cầu dừng tiến trình ứng dụng bên trong container.

Các dạng truy vấn thường dùng:

| Lệnh | Cách đọc |
|---|---|
| `docker logs --tail 100 my-container` | Lấy tối đa 100 dòng cuối còn được lưu |
| `docker logs --since 10m my-container` | Chỉ lấy log có timestamp trong 10 phút gần đây, nếu còn được lưu |
| `docker logs --timestamps my-container` | Hiển thị timestamp do Docker lưu cho từng bản ghi |
| `docker logs --follow my-container` | Theo dõi log mới đến khi ngừng xem |
| `docker logs --since 2026-01-01T00:00:00Z my-container` | Lọc từ mốc ISO 8601 xác định |
| `docker compose logs -f --tail 100 web` | Theo dõi log của service web trong dự án Compose |

Docker gắn timestamp ở thời điểm thu log; còn timestamp được ứng dụng ghi **bên trong nội dung message** là dữ liệu của ứng dụng. Hai timestamp có thể khác nhau do queue/buffering/độ trễ và đồng bộ đồng hồ; cần phân biệt khi điều tra.

Dọn container:

~~~bash
docker rm -f log-stream-lab
~~~

Sau `docker rm`, khả năng đọc log qua `docker logs` của **đúng container ID đã xóa** cũng mất. Nếu yêu cầu kiểm toán hoặc điều tra lâu dài, phải chuyển/thu thập log phù hợp trước khi xóa container hoặc để hệ thống tập trung giữ dữ liệu.

## 7. Thực hành B — Chứng minh log rotation hạn chế dữ liệu còn đọc được

Mục tiêu: tạo nhiều thông điệp nhanh, dùng `json-file` với hạn mức nhỏ, rồi thấy rằng **log cũ có thể không còn xuất hiện** dù ứng dụng đã ghi trước đó.

Từ shell Bash/WSL/macOS:

~~~bash
docker run -d --name log-rotation-lab \
  --log-driver json-file \
  --log-opt max-size=10k \
  --log-opt max-file=2 \
  alpine:3.21 \
  sh -c 'i=0; while [ "$i" -lt 4000 ]; do echo "event-$i message-12345678901234567890"; i=$((i+1)); done; sleep 120'
~~~

Mẫu chỉ ghi 4.000 dòng ngắn rồi chờ để người học kiểm tra trạng thái. Đây là lượng log nhỏ cho lab nhưng đủ để vượt giới hạn `10k` × `2` trong phần lớn cấu hình Docker phổ biến; mỗi bản ghi JSON còn có overhead như timestamp và stream.

Kiểm tra cấu hình, log cuối và số dòng **còn có thể đọc**:

~~~bash
docker inspect log-rotation-lab --format '{{json .HostConfig.LogConfig}}'
docker logs --tail 10 log-rotation-lab
docker logs log-rotation-lab | wc -l
~~~

Lệnh `wc` thuộc môi trường Linux; trong PowerShell, có thể kiểm tra bằng một dòng phù hợp với công cụ PowerShell. Mẫu log này chỉ ghi stdout nên số dòng được đọc lại phản ánh những phần log mà driver còn giữ.

Khi quá trình ghi hoàn tất, tổng số dòng đọc lại thường **thấp hơn 4.000** vì log cũ đã bị xoay vòng và xóa theo giới hạn. Dòng `event-0` có thể đã biến mất trong khi `event-3999` còn tồn tại. Kết quả cụ thể phụ thuộc thời điểm lấy mẫu và xử lý của logging driver; hãy kiểm tra `docker logs --tail 10` trước khi kết luận container đã phát đủ sự kiện.

Dọn đúng container lab:

~~~bash
docker rm -f log-rotation-lab
~~~

**Bài học từ thử nghiệm:** rotation bảo vệ không gian lưu trữ bằng cách **loại bỏ lịch sử log cũ** khi quá giới hạn. Khi cần lưu sự kiện lâu hơn, phải tăng hạn mức dựa trên tốc độ log, giảm log không cần thiết hoặc gửi log tới hệ thống tập trung có retention phù hợp.

## 8. Driver từ xa, chế độ blocking và non-blocking

Trong môi trường nhiều máy, lưu log riêng trên từng Docker host thường gây khó khi container bị thay thế hoặc host gặp sự cố. Driver từ xa hoặc log collector có thể giúp gom log vào một nơi có tìm kiếm, cảnh báo và thời gian lưu rõ ràng.

Nhưng truyền log qua mạng tạo ra một câu hỏi vận hành: **điều gì xảy ra khi nơi nhận log chậm hoặc mất kết nối?**

Docker có cơ chế delivery mode (được hỗ trợ theo driver/môi trường) gồm:

- **`blocking`:** đường ghi log có thể tạo áp lực ngược nếu logging driver xử lý chậm. Điều này có thể tác động đến ứng dụng khi output quá nhiều hoặc đích nhận không đáp ứng.
- **`non-blocking`:** Docker sử dụng buffer trung gian để giảm nguy cơ ứng dụng bị kẹt khi driver chậm. Nếu buffer đầy, **bản ghi có thể bị loại bỏ**, do đó không nên coi đây là cơ chế giao hàng chắc chắn.

Ví dụ các tùy chọn ở lệnh tạo container khi driver hỗ trợ:

~~~bash
docker run -d --name log-buffer-lab \
  --log-driver local \
  --log-opt mode=non-blocking \
  --log-opt max-buffer-size=4m \
  nginx:alpine
~~~

Phần này minh họa delivery mode và kích thước buffer; **buffer 4m không phải giới hạn tổng lượng log lưu trên đĩa**. Giới hạn lưu trữ phải được xem riêng qua rotation của `local`. Mức buffer quá nhỏ có thể làm mất bản ghi khi lưu lượng đột biến, còn buffer lớn sử dụng thêm bộ nhớ.

Sau khi quan sát:

~~~bash
docker rm -f log-buffer-lab
~~~

### 8.1. Vì sao `docker logs` đôi khi vẫn đọc được với driver từ xa?

Docker có cơ chế **dual logging/local cache** cho một số driver từ xa: ngoài việc chuyển log tới đích chính, Docker có thể giữ một phần log cục bộ để phục vụ `docker logs` khi driver không hỗ trợ đọc trực tiếp. Tính năng và giới hạn cache phụ thuộc cấu hình và khả năng của driver.

Không nên suy luận rằng:

- `docker logs` đọc được ⇒ hệ thống remote chắc chắn đã nhận đủ log.
- `docker logs` không đọc được ⇒ ứng dụng không phát log.
- Remote collector lưu được 90 ngày ⇒ Docker host cũng lưu đủ 90 ngày.
- Buffer/cache tồn tại ⇒ log không bao giờ mất khi mạng lỗi.

Cần **kiểm chứng từng chặng**: ứng dụng phát log → Docker driver xử lý → collector nhận → hệ thống lưu trữ/index → truy vấn từ nơi vận hành. Nếu log là bằng chứng kiểm toán quan trọng, cần thêm giám sát độ trễ, tỉ lệ mất log, quyền truy cập và retention tại đích.

### 8.2. Kịch bản lựa chọn thực tế

| Bối cảnh | Hướng tiếp cận thường phù hợp | Điều cần xác minh |
|---|---|---|
| Máy phát triển một người, ít container | `local` với giới hạn rotation | `docker logs` đủ để debug; ổ đĩa không tăng vô hạn |
| Dự án cũ đã có công cụ đọc JSON log Docker | `json-file` có `max-size` và `max-file` | Công cụ đọc tương thích, không chỉnh sửa file Docker trực tiếp |
| Linux host đã có journal tập trung ở tầng host | `journald` | Journal retention, quyền xem log, khả năng đọc container |
| Nhiều Docker host, cần tìm log theo request ID | Collector/driver từ xa hoặc agent thu thập | Mạng, TLS, auth, nhãn container, khả năng xử lý khi mất kết nối |
| Hệ thống có yêu cầu điều tra dài hạn | Lưu tập trung và retention riêng, có kiểm soát truy cập | Kho lưu bền vững, chính sách xóa, truy xuất và backup |
| Workload tạo log lớn ở tải cao | Giảm log thừa, phân loại mức log, giới hạn và đo throughput | CPU, dung lượng, backpressure, dropped log và chi phí |

Việc chọn giữa driver Docker trực tiếp chuyển log ra mạng và một **agent đọc log cục bộ rồi gửi đi** là quyết định kiến trúc. Cả hai cần được đánh giá về tính sẵn sàng, áp lực lên ứng dụng, bảo mật và khả năng khôi phục khi mất kết nối.

## 9. Bảo mật và chất lượng log

Log có ích khi đủ ngữ cảnh để tái hiện sự cố, nhưng cũng có thể chứa dữ liệu nhạy cảm. Khi thiết kế định dạng log:

1. **Không ghi secrets:** không in password, access token, API key, cookie xác thực, private key, toàn bộ Authorization header hoặc payload chứa dữ liệu nhạy cảm.
2. **Ghi ngữ cảnh kỹ thuật có chọn lọc:** thời gian theo chuẩn UTC, level, service, phiên bản image/build, request/correlation ID, mã lỗi và các trường cần để tìm nguyên nhân.
3. **Giảm rủi ro injection:** chuỗi do người dùng cung cấp có thể chứa xuống dòng hoặc ký tự điều khiển; dùng structured logging, escape/normalize và giới hạn kích thước bản ghi.
4. **Giới hạn quyền:** người có quyền đọc log tập trung hoặc Docker Engine có thể thấy thông tin vận hành và dữ liệu nhạy cảm nếu ứng dụng lỡ ghi ra. Áp dụng quyền truy cập tối thiểu và audit truy vấn.
5. **Bảo vệ truyền tải:** khi gửi log qua mạng, cân nhắc TLS, xác thực collector, network segmentation và xác minh certificate theo khả năng của driver/hạ tầng.
6. **Chốt retention có căn cứ:** thời gian lưu, mã hóa lưu trữ, xóa dữ liệu, yêu cầu pháp lý/quy định và khả năng điều tra cần được giải quyết ở nơi lưu thực tế.

Logging driver không tự bảo đảm **tính toàn vẹn chống sửa đổi** hay lưu trữ chống xóa. Nếu log là bằng chứng kiểm toán, nên dùng hệ thống nhận có kiểm soát quyền, khả năng theo dõi thao tác, retention và cơ chế chống sửa/xóa phù hợp.

Các giới hạn log giúp giảm rủi ro đầy ổ đĩa, nhưng không thay thế giới hạn CPU/RAM, chính sách tài nguyên của container, kiểm tra SBOM, cập nhật image và bảo vệ Docker daemon. Quan sát log là một phần của vận hành an toàn, không phải lớp bảo mật độc lập.

## 10. Xử lý lỗi phổ biến khi đọc và lưu log

| Triệu chứng | Khả năng cần kiểm tra | Cách chẩn đoán |
|---|---|---|
| `docker logs` trống nhưng ứng dụng hoạt động | App ghi file riêng; không ghi stdout/stderr; driver `none` hoặc driver không hỗ trợ đọc | Kiểm tra cấu hình app, `docker inspect ... LogConfig`, nguồn ghi log |
| `docker logs` báo driver không hỗ trợ đọc | Driver từ xa/plugin không có read path, cache tắt hoặc không phù hợp | Xem `docker inspect`, tra hệ thống nhận log, khả năng dual logging |
| Log xuất hiện không đủ quá khứ | Rotation xóa phần cũ; container đã thay; cache giữ giới hạn | Kiểm tra `max-size`/`max-file`, thời gian từ `docker logs --timestamps`, hệ thống lưu tập trung |
| Ổ đĩa Docker host tăng nhanh | `json-file` thiếu rotation; app spam log; file nội bộ container tăng | `docker info`, `docker inspect`, đo đĩa ở host/VM; kiểm tra cả log ứng dụng ghi ra file |
| Chỉnh `daemon.json` nhưng container cũ vẫn dùng driver cũ | Logging config được gắn lúc tạo container | `docker info` so với `docker inspect <container>`; lên lịch recreate |
| Sửa `logging` trong Compose nhưng chưa có hiệu lực | Chỉ gọi `docker compose restart` | `docker compose config`, `docker compose up -d` và kiểm tra container mới |
| Không tìm thấy log sau `docker rm` hoặc recreate | Vòng đời log cục bộ gắn với container cũ | Truy vấn hệ thống tập trung nếu có; thiết kế ship log trước khi xóa |
| Ứng dụng chậm khi collector quá tải | Logging ở chế độ blocking hoặc backend/driver bị nghẽn | Quan sát tốc độ ghi, buffer/driver errors, network và latency; cân nhắc non-blocking có đánh giá rủi ro mất log |
| Ứng dụng nhanh nhưng thiếu một số bản ghi | Buffer non-blocking bị đầy, collector bỏ bản ghi, rotation quá ngắn | Kiểm tra số event, dropped log, queue/collector và chính sách lưu |
| `docker system df` báo ít nhưng máy hết đĩa | Dung lượng log/metadata/VM/host chưa được phản ánh đầy đủ trong phép đo này | Kiểm tra dung lượng filesystem, vùng dữ liệu Docker và các ứng dụng khác |
| Timestamp ứng dụng và Docker không khớp | Buffering, lệch giờ hệ thống, sai timezone, thời điểm ghi khác thời điểm thu | So sánh UTC, NTP/clock sync, timestamp ứng dụng và Docker; kiểm tra pipeline |

### 10.1. Quy trình kiểm tra có thứ tự

Khi được báo “mất log”:

~~~bash
docker ps -a
docker info --format '{{.LoggingDriver}}'
docker inspect <container> --format '{{json .HostConfig.LogConfig}}'
docker logs --timestamps --tail 100 <container>
~~~

Thay `<container>` bằng ID/tên thật. Từ đó hỏi:

1. Container còn tồn tại và đang kết nối đúng Docker Engine không?
2. Ứng dụng có thực sự ghi stdout/stderr không?
3. Container dùng driver nào, có rotation và cache nào?
4. Các bản ghi đã phát lúc nào, có bị loại bởi size/retention không?
5. Nếu dùng remote, collector có nhận/index được và còn quyền truy vấn không?

Nếu phải thu thập bằng chứng sự cố, ghi lại **container ID, image ID/digest đã triển khai, service, timestamp, driver và phạm vi dữ liệu log còn giữ**. Đừng tự mở/xóa file log dưới Docker data-root để khắc phục nhanh; hành động đó có thể làm mất dữ liệu cần điều tra.

## 11. Bài thực hành tổng hợp và tiêu chí đánh giá

**Tình huống:** một ứng dụng nhiều service dùng Compose ghi nhiều log; sau một tuần ổ đĩa Docker host gần đầy. Kỹ sư đề xuất xóa container để dọn log, nhưng nhóm vận hành vẫn cần tra lỗi 30 ngày trước. Hãy xây giải pháp giúp **log cục bộ không tăng vô hạn**, **tìm được lịch sử dài hạn**, **không làm gián đoạn việc lưu dữ liệu ứng dụng**.

Các minh chứng nên thực hiện:

| Bước | Minh chứng | Giải thích cần đạt |
|---|---|---|
| 1 | `docker info --format '{{.LoggingDriver}}'` | Đây là driver mặc định của Engine hay driver áp dụng cho mọi container? |
| 2 | `docker inspect ... LogConfig` cho hai container | Hai container có thể dùng driver và giới hạn khác nhau thế nào? |
| 3 | Lab stdout/stderr và `docker logs --timestamps` | Docker lấy log từ nguồn nào, và vì sao log file riêng của ứng dụng có thể bị bỏ qua? |
| 4 | Lab `json-file` với `max-size=10k`, `max-file=2` | Vì sao bản ghi cũ biến mất, dù ứng dụng trước đó đã ghi? |
| 5 | Soạn `compose.yaml` với `logging.driver: local` | Vì sao phải tạo lại container để áp dụng thay đổi logging config? |
| 6 | Tính dung lượng log của 50 replica và tốc độ ghi dự kiến | Ngưỡng rotation giúp giới hạn dung lượng cục bộ nhưng không bảo đảm giữ đúng 30 ngày thế nào? |
| 7 | Đề xuất collector, retention, phân quyền, TLS và cảnh báo | Làm sao kiểm chứng log được gửi và truy vấn ở nơi lưu dài hạn? |
| 8 | Mô tả dọn log an toàn | Vì sao không xóa trực tiếp file Docker data-root hoặc thêm `down --volumes` chỉ để dọn log? |

Câu hỏi tự đánh giá:

- **Vì sao `docker logs` không thấy file `/var/log/app.log`?** Vì Docker thường thu stdout/stderr chứ không tự đọc mọi file do ứng dụng tạo.
- **Cấu hình `max-size=10m`, `max-file=3` có bảo đảm log tồn tại ba ngày không?** Không; chính sách dựa trên dung lượng, thời gian lưu phụ thuộc tốc độ phát log.
- **Vì sao chỉ sửa `daemon.json` rồi restart container cũ chưa chắc có hiệu lực?** Logging config được gắn lúc tạo container; cần tái tạo container mới để nhận cấu hình tương ứng.
- **Tại sao dùng remote driver mà vẫn phải quan tâm disk và buffer?** Có thể có cache cục bộ, hàng đợi, trạng thái collector hoặc các file log ứng dụng khác; cần đo thực tế.
- **Khi nào `local` là lựa chọn hợp lý?** Khi muốn đọc log container bằng Docker với rotation/nén cục bộ và không có yêu cầu bắt buộc giữ toàn bộ lịch sử tại host.
- **Muốn lưu đủ 30 ngày để điều tra thì làm gì?** Thiết kế hệ thống log tập trung với retention theo thời gian, đủ dung lượng và quyền truy cập; kiểm chứng chuỗi nhận/ghi/truy vấn thay vì chỉ tăng `max-file`.

Hiểu logging driver là hiểu **ai nhận log, log lưu ở đâu, giữ được bao lâu và chuyện gì xảy ra khi quá tải**. Khi kiểm tra được bốn yếu tố này cho từng container, bạn sẽ vận hành Docker có thể dự đoán hơn, hạn chế đầy ổ đĩa, xử lý sự cố có bằng chứng và xây được chính sách nhật ký phù hợp cho hệ thống chạy bằng Dockerfile, BuildKit và Compose.
