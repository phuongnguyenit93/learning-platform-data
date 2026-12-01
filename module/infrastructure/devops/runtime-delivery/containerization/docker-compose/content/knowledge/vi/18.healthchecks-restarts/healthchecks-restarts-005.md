# Kiểm tra trạng thái healthy, unhealthy và lịch sử kiểm tra

## 1. Mục tiêu: đọc đúng tình trạng dịch vụ thay vì chỉ nhìn “Up”

Trong Docker Compose, một container có thể **đang chạy** nhưng dịch vụ bên trong **chưa sẵn sàng**, hoặc đã ngừng đáp ứng sau một thời gian hoạt động. Vì vậy, việc thấy trạng thái `Up` hay `running` từ `docker compose ps` chưa đủ để khẳng định ứng dụng sử dụng được.

Để quan sát sát hơn, Docker có cơ chế **healthcheck**: Engine chạy một lệnh kiểm tra theo chu kỳ ngay trong container, ghi nhận thành công/thất bại, tính số lần thất bại liên tiếp và biểu diễn kết quả thành `starting`, `healthy` hoặc `unhealthy`. Những phép kiểm tra gần nhất được lưu trong **lịch sử healthcheck** của container và có thể đọc qua `docker inspect`.

Ví dụ một API đang chạy trên cổng 8000:

```text
Container status  = running
Health status     = unhealthy
FailingStreak     = 4
Kết quả probe gần nhất: connection refused, ExitCode=1
```

Điều này **không mâu thuẫn**: tiến trình chính của container vẫn hoạt động, nhưng phép kiểm tra mức ứng dụng thất bại. Nếu chỉ nhìn container `running`, người vận hành có thể bỏ qua lỗi sẵn sàng. Nếu chỉ thấy `unhealthy` mà không đọc lịch sử kiểm tra, người vận hành lại có thể nhầm lỗi do thiếu `curl` trong image với lỗi thật của API.

Đây là bài thuộc chương **Sức khỏe và khởi động lại** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là **kiểm tra trạng thái healthy/unhealthy và lịch sử của từng lần probe** khi vận hành ứng dụng nhiều container có service, network, volume, biến môi trường và healthcheck, từ môi trường phát triển tới kiểm thử tích hợp và triển khai một máy chủ.

Sau bài này, bạn có thể:

1. Đọc đúng `.State.Status`, `.State.Health.Status` và `.State.Health.FailingStreak`.
2. Dùng `.State.Health.Log` để xem **thời điểm bắt đầu/kết thúc, exit code và output** của các lần healthcheck gần nhất.
3. Giải thích trạng thái `starting`, `healthy`, `unhealthy` và lúc nào trạng thái có thể chuyển đổi.
4. Tạo một lab điều khiển tín hiệu readiness để quan sát các chuyển trạng thái một cách chủ động.
5. Phân biệt **healthcheck thất bại** với **tiến trình chính thoát**, và hiểu giới hạn của restart policy.
6. Kết hợp kết quả healthcheck với `depends_on`, `up --wait`, log ứng dụng, mạng và dữ liệu bền vững để điều tra đúng nguyên nhân.

> **Nguyên tắc quan trọng:** `healthy` nghĩa là **phép kiểm tra được cấu hình đã đạt**; không có nghĩa mọi thao tác nghiệp vụ chắc chắn thành công. `unhealthy` nghĩa là **chuỗi phép kiểm tra đã thất bại theo ngưỡng**, không nhất thiết tiến trình chính đã dừng.

## 2. Container status và health status là hai bộ thông tin khác nhau

Docker Engine theo dõi tiến trình chính của container và có thể theo dõi thêm phép kiểm tra sức khỏe. Phân biệt hai lớp:

| Trường dữ liệu | Ví dụ | Câu hỏi nó trả lời |
| --- | --- | --- |
| `.State.Status` | `created`, `running`, `exited`, `restarting` | Tiến trình/container đang ở pha vòng đời nào? |
| `.State.Running` | `true` hoặc `false` | Tiến trình chính của container có đang hoạt động không? |
| `.State.ExitCode` | `0`, `1`, `137` | Tiến trình chính đã kết thúc với mã nào? |
| `.State.Health.Status` | `starting`, `healthy`, `unhealthy` | Healthcheck đang đánh giá container thế nào? |
| `.State.Health.FailingStreak` | `0`, `1`, `2`, … | Có bao nhiêu lần probe thất bại liên tiếp được tính? |
| `.State.Health.Log` | Mảng kết quả từng probe gần đây | Những lượt kiểm tra gần nhất thất bại/thành công vì sao? |
| `.RestartCount` | `0`, `1`, … | Container đã được Docker khởi động lại bao nhiêu lần? |

Một số tình huống điển hình:

| Container | Health | Ý nghĩa thường gặp |
| --- | --- | --- |
| `running` | `starting` | Tiến trình đã chạy; probe chưa xác nhận đủ để báo healthy hoặc unhealthy |
| `running` | `healthy` | Tiến trình chạy; healthcheck đang đạt |
| `running` | `unhealthy` | Tiến trình chạy; healthcheck thất bại tới ngưỡng quy định |
| `exited` | Không còn trạng thái sống cần chờ | Tiến trình chính đã kết thúc; cần xem exit code/log |
| `running` | Không có `.State.Health` | Không có healthcheck hiệu lực hoặc nó đã bị tắt |

### Đừng đọc `healthy` như một giá trị của `.State.Status`

Đối với Docker Engine, `healthy` là trạng thái của **healthcheck**, không phải `.State.Status`. Trong giao diện lệnh, bạn có thể thấy:

```text
Up 20 seconds (healthy)
Up 20 seconds (unhealthy)
Up 5 seconds (health: starting)
```

Những chuỗi trên là cách CLI gộp thông tin **container lifecycle + health** cho người dùng. Khi cần chẩn đoán có độ chính xác cao, hãy đọc các trường riêng biệt qua `docker inspect`.

## 3. Một healthcheck được định nghĩa và đánh giá ra sao?

Ví dụ service HTTP có công cụ `wget` bên trong image:

```yaml
services:
  web:
    image: nginx:stable-alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
```

Ở đây:

- `test` là **lệnh được chạy bên trong container**, không phải trên máy gọi Compose. Lệnh trả exit code `0` khi thành công; exit code khác 0 (thông thường là `1`) biểu thị thất bại.
- `interval` là khoảng thời gian lên lịch các lượt healthcheck theo chính sách của Docker.
- `timeout` giới hạn thời gian mỗi lượt; một lệnh bị treo quá lâu có thể bị tính là thất bại.
- `retries` là ngưỡng các lần thất bại liên tiếp được tính để chuyển health sang `unhealthy`.
- `start_period` là **khoảng ân hạn** cho quá trình khởi động. Lỗi trong khoảng này thường không được cộng vào ngưỡng thất bại; tuy nhiên, nếu probe đã thành công trong khoảng ân hạn, các lỗi tiếp theo có thể được tính ngay.

Healthcheck không cần được viết trong Compose nếu image đã có Dockerfile `HEALTHCHECK` phù hợp. Compose có thể **ghi đè** healthcheck ở image cho service cụ thể. Nếu cấu hình tắt healthcheck thì container có thể không có trường `.State.Health`.

### 3.1. Quy tắc chuyển trạng thái

```mermaid
flowchart TD
    A["Container vừa bắt đầu chạy"] --> B["Health = starting"]
    B --> C{"Probe thành công?"}
    C -->|Có, exit=0| D["Health = healthy<br/>FailingStreak được reset"]
    C -->|Không| E{"Đã đủ thất bại được tính theo retries?"}
    E -->|Chưa| B
    E -->|Đủ| F["Health = unhealthy"]
    F --> G{"Probe tiếp theo có thành công?"}
    G -->|Có| D
    G -->|Không| F
    D --> H{"Probe tiếp theo thành công?"}
    H -->|Có| D
    H -->|Không| I["Tăng chuỗi thất bại"]
    I --> J{"Đạt retries?"}
    J -->|Không| D
    J -->|Có| F
```

Sơ đồ là mô hình khái niệm; chi tiết đếm lỗi có thể chịu ảnh hưởng bởi `start_period`. **Một lần probe thất bại khi container đã healthy không nhất thiết khiến container lập tức thành unhealthy** nếu cấu hình `retries` lớn hơn 1.

### 3.2. Một lần thành công có tác dụng gì?

Khi probe trả exit code `0`, Docker đánh giá container `healthy` và reset chuỗi thất bại. Container đang `unhealthy` vẫn có thể trở lại `healthy` nếu probe tiếp theo thành công. Không cần Docker tạo container mới chỉ để trạng thái health chuyển từ unhealthy thành healthy.

### 3.3. `CMD`, `CMD-SHELL` và công cụ bên trong image

Hai cách thường dùng:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"]
```

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
```

`CMD` chạy chương trình theo cách exec; `CMD-SHELL` dùng shell của image để xử lý biểu thức lệnh. **Không được giả định mọi image có `sh`, `curl`, `wget` hoặc `python`**. Với distroless image, probe kiểu shell có thể luôn lỗi dù ứng dụng vẫn chạy bình thường. Hãy dùng công cụ thực sự có trong image hoặc lệnh tự kiểm tra do ứng dụng cung cấp.

Trong healthcheck `http://127.0.0.1:80/`, `localhost` là **chính container đang được kiểm tra**. Nếu cần kiểm tra API nội bộ trong cùng container, cách này là phù hợp; nếu muốn kiểm tra phụ thuộc khác, cần cân nhắc phạm vi và tránh tạo probe nặng hoặc gây lỗi dây chuyền.

## 4. Cách đọc trạng thái healthy và unhealthy bằng CLI

### 4.1. Xem nhanh ở cấp Compose project

Trong thư mục có `compose.yaml`:

```bash
docker compose -p health-lab ps
docker compose -p health-lab ps -a
```

`ps` giúp nhìn tổng quát các container. Với container có healthcheck, cột `STATUS` thường bao gồm `healthy`, `unhealthy` hoặc `health: starting`. Nếu muốn đối chiếu sự cố đã xảy ra sau khi service dừng, dùng `ps -a` để bao gồm container đã exited.

Đây là **góc nhìn tổng hợp**. Muốn biết lệnh probe nào lỗi và nó trả gì, phải inspect.

### 4.2. Lấy container ID đúng service

Trong bash/zsh:

```bash
cid="$(docker compose -p health-lab ps -q probe)"
printf 'container=%s\n' "$cid"
```

Trong Windows PowerShell:

```powershell
$cid = docker compose -p health-lab ps -q probe
Write-Output $cid
```

Các ví dụ dùng service `probe` và project `health-lab` của lab ở phần 6. Không đoán tên container từ tên project: Compose có thể thêm số replica hoặc thay đổi cách sinh tên qua phiên bản.

### 4.3. Đọc chính xác các trường tình trạng

Bash/zsh:

```bash
docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.FailingStreak}}{{else}}n/a{{end}}' "$cid"
docker inspect --format '{{.RestartCount}}' "$cid"
```

PowerShell:

```powershell
docker inspect --format '{{.State.Status}}' $cid
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' $cid
docker inspect --format '{{if .State.Health}}{{.State.Health.FailingStreak}}{{else}}n/a{{end}}' $cid
docker inspect --format '{{.RestartCount}}' $cid
```

Ví dụ tổ hợp có thể là:

```text
running
unhealthy
2
0
```

Nghĩa là container **đang chạy**, probe **đã đủ thất bại để unhealthy**, chuỗi lỗi đang tính là `2` và **không có lần restart** được ghi nhận. Đây không phải dữ liệu thực của máy bạn; output phải được quan sát trong lab.

### 4.4. Nếu không thấy `.State.Health`?

Một container **không có healthcheck hiệu lực** sẽ không có đối tượng `.State.Health` theo cách thường gặp. Đừng chạy thẳng:

```bash
docker inspect --format '{{.State.Health.Status}}' "$cid"
```

rồi mặc định coi lỗi template/trường vắng mặt là “unhealthy”. Hãy kiểm tra:

```bash
docker inspect --format '{{json .Config.Healthcheck}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
```

Nếu không có probe, muốn `up --wait` hay `depends_on: service_healthy` có ý nghĩa về readiness thì cần định nghĩa phép kiểm tra phù hợp. “Không có healthcheck” **không** có nghĩa là service đang healthy.

## 5. Đọc lịch sử healthcheck từ `docker inspect`

Trường quan trọng nhất của bài:

```text
.State.Health.Log
```

Đây là mảng bản ghi của **các lần healthcheck gần nhất**. Một entry thường có:

| Trường | Nội dung | Cách sử dụng |
| --- | --- | --- |
| `Start` | Thời điểm lượt probe bắt đầu | Xác định khoảng thời gian xảy ra lỗi |
| `End` | Thời điểm lượt probe kết thúc | Ước lượng độ trễ của phép kiểm tra |
| `ExitCode` | Mã thoát của lệnh probe | `0` là thành công; khác 0 biểu thị probe thất bại |
| `Output` | Phần stdout/stderr Docker ghi nhận của probe | Đọc lỗi như `connection refused`, `not found`, `timeout` |

### 5.1. Xem JSON đầy đủ

```bash
docker inspect --format '{{json .State.Health}}' "$cid"
```

Ví dụ hình thức output **rút gọn để giải thích**, không phải dữ liệu lấy từ một container thật:

```json
{
  "Status": "unhealthy",
  "FailingStreak": 2,
  "Log": [
    {
      "Start": "2026-01-01T09:00:03Z",
      "End": "2026-01-01T09:00:03Z",
      "ExitCode": 1,
      "Output": "health: flag missing\n"
    },
    {
      "Start": "2026-01-01T09:00:06Z",
      "End": "2026-01-01T09:00:06Z",
      "ExitCode": 1,
      "Output": "health: flag missing\n"
    }
  ]
}
```

Khi đọc JSON, phân biệt `Status` tổng hợp, `FailingStreak` đang được tính và `Log` lưu các lượt probe gần đây. Hai entry cùng có `ExitCode=1` giải thích vì sao container với `retries: 2` đạt `unhealthy`.

### 5.2. In riêng các entry để dễ đọc

```bash
docker inspect --format '{{range .State.Health.Log}}{{println "START:" .Start "END:" .End "EXIT:" .ExitCode "OUTPUT:" .Output}}{{end}}' "$cid"
```

Lệnh dùng Go template của Docker, lần lượt in `Start`, `End`, `ExitCode` và `Output` của mỗi entry. Nếu output chứa ký tự xuống dòng, một lần probe có thể chiếm nhiều dòng. Với PowerShell, cú pháp template đặt trong dấu nháy đơn cũng giúp tránh việc shell mở rộng biểu thức trước.

Bạn cũng có thể xem riêng mảng:

```bash
docker inspect --format '{{json .State.Health.Log}}' "$cid"
```

### 5.3. Không coi `Health.Log` là kho lịch sử vô hạn

`.State.Health.Log` thường chỉ giữ **một số lượt kiểm tra gần nhất** (thông dụng là khoảng năm entry, phụ thuộc implementation). Nó không phải hệ thống nhật ký không giới hạn theo tuần/tháng.

Cần ghi nhớ:

- Các bản ghi cũ có thể bị thay thế khi probe mới chạy.
- `Output` của một lượt có thể bị giới hạn độ dài; đừng dựa vào nó để lưu toàn bộ stack trace.
- Timestamps giúp đối chiếu sự cố, nhưng phải chú ý múi giờ và đồng hồ host khi so với log ứng dụng.
- Khi container bị **xóa và tạo mới**, container ID và phần health history tương ứng thay đổi. Không thể dùng inspect trên container mới để đọc đầy đủ các lần probe của container đã bị xóa.
- Nếu cần chuỗi thời gian dài, hãy bổ sung thu thập metric, sự kiện và hệ thống log/monitoring phù hợp.

### 5.4. `docker compose logs` khác với `Health.Log`

`docker compose logs probe` đọc stdout/stderr của **tiến trình chính container** và các thông tin đi vào hệ thống log driver; nó **không nhất thiết chứa output của các lệnh healthcheck**. Đầu ra probe được Docker giữ trong `.State.Health.Log`. Vì vậy:

| Nguồn quan sát | Nó cho biết điều gì? | Giới hạn |
| --- | --- | --- |
| `docker compose ps` | Tình trạng container và health tổng hợp | Không giải thích probe lỗi vì sao |
| `docker compose logs` | Log của tiến trình ứng dụng | Không thay thế log healthcheck |
| `docker inspect .State.Health.Log` | Các lần probe gần nhất và exit/output | Lịch sử ngắn, không thay thế logging tập trung |
| `docker events` | Sự kiện lifecycle, trong đó có thay đổi health status | Không phải bản ghi từng lần probe; retention phụ thuộc daemon |
| Endpoint/metric ứng dụng | Đo khả năng phục vụ cụ thể | Tính đúng phụ thuộc thiết kế phép kiểm tra |

Nếu cần xác minh **tại sao chuyển unhealthy**, bắt đầu bằng inspect history rồi tương quan với application logs và tài nguyên hệ thống. Nếu cần xem **khi nào trạng thái đã chuyển**, quan sát events/monitoring.

## 6. Lab điều khiển trực tiếp các trạng thái health

Lab dùng **BusyBox** để tránh phụ thuộc vào mạng, database hoặc tốc độ khởi tạo ứng dụng. Bạn sẽ điều khiển một file tín hiệu trong container:

- File **không có / sai nội dung** → probe trả exit code `1`.
- File có dòng `READY` → probe trả exit code `0`.

Nhờ vậy, bạn tự tạo được chuỗi chuyển `starting → unhealthy → healthy → unhealthy → healthy` và xem chính xác các bản ghi trong `.State.Health.Log`.

### 6.1. Điều kiện

- Docker Engine đang chạy và Compose V2 hoạt động.
- Có thể pull image `busybox:1.36` lần đầu.
- Tạo thư mục riêng `health-history-lab/` và một file `compose.yaml`.
- Các lệnh sử dụng project `health-lab`, không tác động project khác.
- Lab không có database, cổng publish hay named volume; dữ liệu trong `/run/health` là **tmpfs tạm thời**.

### 6.2. Tạo `compose.yaml`

```yaml
services:
  probe:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        echo "Main process started"
        while :; do sleep 3600; done
    restart: unless-stopped
    volumes:
      - type: tmpfs
        target: /run/health
        tmpfs:
          size: 1048576
    healthcheck:
      test:
        - CMD-SHELL
        - |
          if test -f /run/health/ready.flag &&
             grep -qx READY /run/health/ready.flag; then
            echo "health: READY flag valid"
            exit 0
          fi
          echo "health: READY flag missing or invalid"
          exit 1
      interval: 3s
      timeout: 2s
      retries: 2
      start_period: 0s
    networks:
      - labnet

networks:
  labnet:
```

Điểm cần phân tích:

1. Tiến trình chính in `Main process started` rồi ngủ trong vòng lặp. Vì PID 1 không thoát, container tiếp tục `running`, dù probe báo thất bại.
2. Tmpfs ở `/run/health` không tạo bind path trên host và không bền vững qua việc tạo lại container. File `ready.flag` chỉ là **tín hiệu thử nghiệm**, không chứa secret hoặc dữ liệu cần giữ.
3. Probe kiểm tra file tồn tại và nội dung **chính xác `READY`**. `grep -qx` kiểm tra cả dòng, tránh coi chuỗi bất kỳ chứa chữ READY là đạt.
4. Probe ghi message ra stdout ở cả trường hợp đạt và không đạt. Chúng ta sẽ đọc message đó từ `.State.Health.Log`.
5. `retries: 2` giúp trạng thái dễ chuyển thành `unhealthy` sau đủ số lần probe thất bại được tính.
6. `start_period: 0s` bỏ ân hạn ban đầu để phép thử đơn giản. Ở ứng dụng thật có khởi tạo chậm, cần đặt ân hạn có lý do.
7. `restart: unless-stopped` được đưa vào cố ý: nó **không** tự restart một container chỉ vì `unhealthy` nếu tiến trình chính vẫn chạy.
8. Network `labnet` minh họa service nằm trong mạng Compose, dù lab không cần container thứ hai gọi nó.

### 6.3. Bước A — khởi động và chờ thấy `unhealthy`

Trong thư mục có file `compose.yaml`:

```bash
# Chỉ kiểm tra cấu hình; không tạo container
docker compose -p health-lab config --quiet

# Tạo/chạy container ở chế độ nền; KHÔNG dùng --wait tại bước này
docker compose -p health-lab up -d probe

# Quan sát sau khi Docker kịp thực hiện vài lượt probe
docker compose -p health-lab ps
docker compose -p health-lab ps -q probe
```

Do chưa có file `/run/health/ready.flag`, healthcheck luôn in `health: READY flag missing or invalid` rồi thoát với mã `1`. Trong điều kiện bình thường:

```text
Ngay sau tạo container:  running + starting
Sau đủ lượt thất bại:  running + unhealthy
```

Thời điểm chính xác phụ thuộc scheduler của Docker. Nếu `ps` vẫn hiển thị `health: starting`, hãy **đọc lại sau một số khoảng `interval`**. Không cần chỉnh trạng thái container bằng tay.

> **Vì sao không dùng `up --wait` ngay?** Trong lab, trạng thái ban đầu được thiết kế để **không healthy**, nên `up --wait` có thể thất bại hoặc chờ đến timeout. Chúng ta cần cho container chạy rồi quan sát tín hiệu health một cách độc lập.

### 6.4. Bước B — inspect health và lịch sử thất bại

Bash/zsh:

```bash
cid="$(docker compose -p health-lab ps -q probe)"

docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format '{{.State.Health.Status}}' "$cid"
docker inspect --format '{{.State.Health.FailingStreak}}' "$cid"
docker inspect --format '{{json .State.Health.Log}}' "$cid"
docker inspect --format '{{.RestartCount}}' "$cid"
```

PowerShell:

```powershell
$cid = docker compose -p health-lab ps -q probe

docker inspect --format '{{.State.Status}}' $cid
docker inspect --format '{{.State.Health.Status}}' $cid
docker inspect --format '{{.State.Health.FailingStreak}}' $cid
docker inspect --format '{{json .State.Health.Log}}' $cid
docker inspect --format '{{.RestartCount}}' $cid
```

Sau khi đủ hai lần thất bại, trạng thái mong đợi:

| Trường | Kết quả điển hình |
| --- | --- |
| `.State.Status` | `running` |
| `.State.Health.Status` | `unhealthy` |
| `.State.Health.FailingStreak` | Tối thiểu `2`; có thể tiếp tục tăng |
| `.State.Health.Log[*].ExitCode` | `1` ở các probe lỗi |
| `.State.Health.Log[*].Output` | `health: READY flag missing or invalid` |
| `.RestartCount` | Thường `0` khi tiến trình chính chưa thoát |

Hãy đọc `Start` và `End` trong từng entry để thấy các lần probe khác nhau được ghi nhận ở thời điểm riêng. Nếu chỉ xem `FailingStreak`, bạn biết “lỗi liên tiếp bao nhiêu lần” nhưng chưa biết lỗi xảy ra vì điều gì.

### 6.5. Bước C — tạo tín hiệu hợp lệ, đợi `healthy`

Không sửa file trên host. Tạo file trong **tmpfs của container** bằng `exec`:

```bash
docker compose -p health-lab exec -T probe \
  sh -c 'printf "READY\n" > /run/health/ready.flag'

# Xác minh nội dung file vừa tạo
docker compose -p health-lab exec -T probe cat /run/health/ready.flag

# Kiểm tra trạng thái sau lượt probe tiếp theo
docker compose -p health-lab ps
```

Sau khi probe kế tiếp chạy, healthcheck sẽ in `health: READY flag valid` và trả mã `0`. Mong đợi:

```text
.State.Status               = running
.State.Health.Status        = healthy
.State.Health.FailingStreak = 0
```

Đọc lại lịch sử:

```bash
cid="$(docker compose -p health-lab ps -q probe)"
docker inspect --format '{{range .State.Health.Log}}{{println "START:" .Start "END:" .End "EXIT:" .ExitCode "OUTPUT:" .Output}}{{end}}' "$cid"
```

Trong những lượt gần đây, bạn có thể thấy **cả `ExitCode=1` từ trước và `ExitCode=0` mới**. Khi chạy thêm nhiều lượt, bản ghi cũ bị đẩy khỏi cửa sổ log. Điều này giải thích vì sao cần thu thập lịch sử kịp thời khi điều tra lỗi chập chờn.

**Phép thử quan trọng:** Không cần tạo lại container để chuyển `unhealthy` thành `healthy`. Tiến trình chính vẫn chạy và probe tự cập nhật health status dựa trên điều kiện mới.

### 6.6. Bước D — làm mất readiness sau khi đã healthy

Đổi nội dung flag thành chuỗi không hợp lệ:

```bash
docker compose -p health-lab exec -T probe \
  sh -c 'printf "NOT_READY\n" > /run/health/ready.flag'

docker compose -p health-lab exec -T probe cat /run/health/ready.flag
docker compose -p health-lab ps
```

Khi probe chạy:

1. `grep -qx READY` thất bại vì file chứa `NOT_READY`.
2. Lần probe lỗi đầu làm `FailingStreak` tăng từ `0` lên `1`. Container vẫn có thể hiển thị `healthy` vì `retries=2` chưa bị vượt ngưỡng chuyển trạng thái.
3. Sau **lượt lỗi tiếp theo**, `FailingStreak` đạt ngưỡng; health status chuyển về `unhealthy`.
4. `.State.Status` **vẫn là `running`** vì vòng lặp PID 1 chưa dừng.

Kiểm tra:

```bash
cid="$(docker compose -p health-lab ps -q probe)"
docker inspect --format '{{.State.Status}} / {{.State.Health.Status}} / streak={{.State.Health.FailingStreak}} / restarts={{.RestartCount}}' "$cid"
docker inspect --format '{{json .State.Health.Log}}' "$cid"
```

Nếu health đã chuyển thành unhealthy nhưng `RestartCount` vẫn bằng `0`, đó là bằng chứng thực nghiệm rằng **Docker restart policy không tự kích hoạt chỉ vì healthcheck thất bại**.

### 6.7. Bước E — phục hồi và kiểm tra lại

```bash
docker compose -p health-lab exec -T probe \
  sh -c 'printf "READY\n" > /run/health/ready.flag'

# Kiểm tra lại khi đã có lượt probe thành công
docker compose -p health-lab ps

cid="$(docker compose -p health-lab ps -q probe)"
docker inspect --format '{{.State.Health.Status}} / streak={{.State.Health.FailingStreak}}' "$cid"
```

Mong đợi `healthy / streak=0`. Chuỗi thay đổi dự kiến trong lab:

```text
starting
   ↓  flag thiếu, probe ExitCode=1 đủ 2 lần
unhealthy
   ↓  viết READY, probe ExitCode=0
healthy
   ↓  viết NOT_READY, probe ExitCode=1 đủ 2 lần
unhealthy
   ↓  viết READY, probe ExitCode=0
healthy
```

Trong toàn bộ chuỗi, container có thể giữ **cùng container ID** và tiến trình chính luôn `running`. Đó là sự phân biệt giữa **health state** và **container restart**.

### 6.8. Bước F — tạo lại container và đánh giá vòng đời history

Để thấy lịch sử gắn với **container ID**, ghi lại ID hiện tại:

```bash
docker compose -p health-lab ps -q probe
```

Sau đó chủ động tạo container mới:

```bash
docker compose -p health-lab up -d --force-recreate --no-deps probe
docker compose -p health-lab ps -q probe
docker compose -p health-lab ps
```

ID mới thường **khác ID cũ**. Vì `/run/health` là tmpfs mới, flag `READY` không còn; health bắt đầu từ trạng thái đầu và sẽ chuyển unhealthy nếu bạn không tạo lại file hợp lệ.

**Không kết luận “Docker làm mất lịch sử vô cớ”.** Health log thuộc container cụ thể; khi container cũ đã bị xóa trong quá trình recreate, bạn không còn inspect được toàn bộ bản ghi probe trước đó qua ID container mới. Nếu cần lưu lịch sử dài hạn, phải thu thập sự kiện/metric/log ra ngoài container trước khi recreate.

### 6.9. Dọn lab

```bash
docker compose -p health-lab down
```

Lab không dùng named volume hay bind mount host, chỉ dùng tmpfs tạm. `down` gỡ container và network của project. Không cần `down --volumes` hoặc chạy lệnh xóa thư mục host nào để dọn health flag.

## 7. Tại sao restart policy không tự chữa unhealthy?

Docker có hai cơ chế **khác nhau**:

1. **Healthcheck** đánh giá một điều kiện ở mức ứng dụng và cập nhật `.State.Health.Status`.
2. **Restart policy** quyết định khởi động lại container dựa trên các điều kiện vòng đời của tiến trình/container, không phải mặc định dựa vào `unhealthy`.

Ví dụ:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/"]
      interval: 10s
      timeout: 3s
      retries: 3
```

Nếu tiến trình API **vẫn chạy** nhưng request healthcheck liên tục trả lỗi, container có thể ở tình trạng:

```text
Status = running
Health = unhealthy
RestartCount không tăng
```

Việc đặt `restart: unless-stopped` **không có nghĩa Docker tự kill/restart mỗi khi healthcheck báo unhealthy**. Muốn khôi phục dựa trên health, cần một cơ chế giám sát/điều phối có chính sách rõ ràng và kiểm chứng, hoặc ứng dụng phải tự phát hiện tình trạng không thể phục hồi rồi thoát với mã lỗi phù hợp. Không nên tự động kill container mỗi lần probe lỗi ngắn vì có thể tạo vòng lặp restart, gián đoạn lưu lượng và làm khó điều tra.

### 7.1. Phân biệt `restart` ở cấp service và `depends_on.restart`

Trong Compose:

```yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

- `services.api.restart` là restart policy của container API.
- `services.api.depends_on.db.restart: true` có ý nghĩa khi Compose thực hiện một số thao tác cập nhật/restart dependency **tường minh**; nó không phải cơ chế tổng quát “DB unhealthy thì restart API”.
- `condition: service_healthy` yêu cầu DB báo healthy trước khi API được Compose khởi động theo điều kiện phụ thuộc. Nó không tự bảo đảm DB luôn khỏe về sau.

Với ứng dụng nhiều service, cần bổ sung **timeout, retry, circuit breaker hoặc reconnect logic** khi mất dependency trong runtime; không nên dựa toàn bộ vào thứ tự khởi động.

### 7.2. Phân biệt `restart` và `up` khi sửa healthcheck

Nếu bạn thay:

```diff
 healthcheck:
-  interval: 10s
+  interval: 5s
```

thì `docker compose restart api` **không phải cách đáng tin cậy** để áp dụng cấu hình `healthcheck` mới từ YAML, vì lệnh này restart container hiện có. Hãy dùng:

```bash
docker compose config --quiet
docker compose up -d api
```

Compose sẽ đối chiếu cấu hình hiệu lực và tạo lại container khi cần. Dùng đúng project name, bộ file `-f` và nguồn biến như môi trường thật. Sau đó inspect `.Config.Healthcheck` để xác minh định nghĩa probe của container mới.

## 8. `up --wait` và `depends_on: service_healthy` dùng health status như thế nào?

### 8.1. Đợi service healthy trước khi tiếp tục

Với Compose V2 hỗ trợ `--wait`:

```bash
docker compose -p health-lab up -d --wait --wait-timeout 30 probe
```

Lệnh này yêu cầu Compose đợi service đạt **running/healthy** theo chính sách `up --wait`. Với service **có healthcheck** như `probe` của lab, muốn hoàn tất thành công thì probe cần đạt `healthy`; nếu flag `READY` đang thiếu ở container mới, lệnh có thể thất bại hoặc chạm timeout.

Vì vậy, **không dùng `up --wait` cho bước A của lab** nơi chúng ta cố ý thiết kế healthcheck thất bại để quan sát.

Với service không có healthcheck, trạng thái `running` có thể đủ cho `up --wait`. Do đó, `--wait` **không** tự phát minh một readiness probe cho ứng dụng của bạn.

### 8.2. `depends_on: service_healthy` yêu cầu probe của dependency

Ví dụ API phụ thuộc Redis:

```yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: example/api:1.0   # Image minh họa
    depends_on:
      cache:
        condition: service_healthy
```

Compose đợi `cache` đạt health `healthy` trước khi khởi chạy `api` theo phụ thuộc. Điều này khác với `service_started`, vốn chỉ chờ container dependency đã được khởi động.

**Giới hạn:** `redis-cli ping` trả PONG không chứng minh API có đủ quyền Redis, có dữ liệu cần thiết hay kết nối sẽ luôn ổn định. Khi Redis trở nên unhealthy về sau, Compose không tự giải quyết tất cả kết nối lỗi trong API; ứng dụng cần retry/timeout và monitoring.

### 8.3. `docker compose wait` không phải công cụ chờ healthy

`docker compose wait probe` **đợi container dừng**, không phải đợi health status chuyển thành healthy. Đừng dùng lệnh này cho web server chạy lâu dài rồi kết luận nó bị treo. Với job hữu hạn, `wait` có thể có ích để chờ job kết thúc, nhưng phải kiểm tra exit code của công việc.

| Mục đích | Công cụ/phương pháp phù hợp |
| --- | --- |
| Quan sát hiện trạng health | `docker compose ps`, `docker inspect .State.Health.Status` |
| Xem các lượt probe gần nhất | `docker inspect .State.Health.Log` |
| Chờ stack đạt running/healthy | `docker compose up -d --wait` với healthcheck phù hợp |
| Chờ một service phụ thuộc khỏe trước khi start | `depends_on: condition: service_healthy` |
| Chờ job kết thúc | `docker compose wait` hoặc lệnh job/exit-code phù hợp |
| Theo dõi lịch sử dài hạn | Hệ thống metrics/events/logging và giám sát ứng dụng |

## 9. Phân biệt lịch sử probe với sự kiện chuyển trạng thái

Mỗi lần probe thường tạo một entry `.State.Health.Log` gần đây, nhưng **không phải mỗi probe là một sự kiện `health_status`**. Sự kiện health status chủ yếu có ý nghĩa khi kết quả tổng hợp chuyển trạng thái, ví dụ `starting → healthy` hay `healthy → unhealthy`.

Để quan sát sự kiện container trong thời gian thực, từ terminal khác có thể chạy:

```bash
cid="$(docker compose -p health-lab ps -q probe)"
docker events --filter "container=$cid"
```

Giữ terminal này trong lúc thay đổi flag ở phần lab; xem các dòng sự kiện `health_status: healthy` và `health_status: unhealthy` khi có chuyển trạng thái. Dừng theo dõi bằng **Ctrl+C**.

Có thể yêu cầu sự kiện từ một khoảng thời gian trước, ví dụ:

```bash
docker events --filter "container=$cid" --since 10m
```

Nhưng daemon không bảo đảm lưu trữ một kho sự kiện lịch sử vô hạn; khả năng lấy lại phụ thuộc cửa sổ retention và trạng thái daemon. Nếu bạn cần truy vết sau nhiều ngày hoặc sau khi container đã bị recreate, hãy đẩy events/metrics/logs ra hệ thống quan sát tập trung.

### Nên điều tra theo chuỗi nào?

```mermaid
flowchart TD
    A["Compose ps: unhealthy"] --> B["Inspect .State.Status và .State.Health.Status"]
    B --> C["Inspect .State.Health.Log"]
    C --> D{"Output và ExitCode gợi ý lỗi nào?"}
    D -->|Lệnh không tồn tại / quyền lỗi| E["Sửa probe/image"]
    D -->|Connection refused / timeout| F["Kiểm tra listener, readiness, network, dependency"]
    D -->|HTTP 5xx / dữ liệu không sẵn sàng| G["Kiểm tra log app, DB, migration"]
    E --> H["Sửa Compose/Dockerfile, áp dụng lại bằng up"]
    F --> H
    G --> H
    H --> I["Quan sát healthy và history mới"]
```

Trong điều tra thực tế, cũng cần xem `docker compose logs`, biến môi trường, secrets, DNS service, host/container port, dữ liệu volume và giới hạn tài nguyên. Một entry probe cho bạn **dấu hiệu**, không nhất thiết là nguyên nhân gốc.

## 10. Các trường hợp khó: healthcheck sai, probe bị timeout và start period

### 10.1. Probe lỗi vì thiếu công cụ, ứng dụng vẫn phục vụ

Ví dụ một image không có `curl` nhưng Compose khai báo:

```yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8080/"]
```

Nếu shell thực thi báo `curl: not found`, healthcheck trả lỗi liên tiếp và container có thể `unhealthy` **ngay cả khi HTTP server phục vụ bình thường**. Cách sửa không phải tăng `retries` vô hạn; cần chọn phép kiểm tra có công cụ thực sự tồn tại, hoặc bổ sung một lệnh readiness nhỏ do ứng dụng cung cấp.

### 10.2. Probe luôn thành công nên che lỗi

```yaml
healthcheck:
  test: ["CMD-SHELL", "echo ok"]
```

Lệnh này gần như luôn trả exit code `0`, nên container nhanh chóng thành `healthy` mà không đo khả năng phục vụ. **Healthy không đủ giá trị khi probe sai mục tiêu.** Ưu tiên endpoint `/ready` hoặc thao tác nhẹ phù hợp với mục đích khởi động và sử dụng của service.

### 10.3. Probe mất quá lâu

Với:

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8080/"]
  timeout: 2s
  retries: 3
```

Nếu phép kiểm tra mất lâu hơn timeout, Docker có thể đánh dấu lần probe thất bại. Lịch sử `Health.Log` giúp đối chiếu `Start` và `End`; output có thể cho biết probe bị chấm dứt do timeout. Không giả định sự chậm trễ này luôn có nghĩa ứng dụng đã chết; có thể host bị quá tải CPU/I/O hoặc endpoint readiness phụ thuộc quá nhiều dịch vụ.

Healthcheck nên **nhanh, có giới hạn và ít tác dụng phụ**. Đừng chạy migration, query toàn bộ database, hoặc gọi một API bên ngoài chậm ở mọi lượt nếu nó không thật sự phản ánh điều kiện readiness cần kiểm tra.

### 10.4. `start_period` không phải thời gian chờ cố định

Ví dụ:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -f /run/app/ready"]
  interval: 5s
  timeout: 2s
  retries: 3
  start_period: 30s
```

`start_period: 30s` cung cấp khoảng ân hạn cho lỗi lúc khởi động, không bắt buộc Docker **đợi tròn 30 giây rồi mới cho healthy**. Nếu probe thành công sớm, container có thể đạt healthy sớm. Sau một lần thành công trong start period, các lỗi tiếp theo có thể bắt đầu được tính theo quy tắc của Docker.

Không nên dùng `start_period` như cách “sleep chờ database” không có tín hiệu. Hãy chọn probe thực sự phát hiện readiness, kết hợp `depends_on: service_healthy`, và viết retry trong ứng dụng.

### 10.5. Thay healthcheck có thể làm lộ lỗi cấu hình và secrets

Biến runtime có thể được nội suy từ `.env` hoặc `--env-file`. Nếu healthcheck sử dụng password/token, việc in toàn bộ `docker compose config` hoặc `Health.Log.Output` có thể vô tình làm lộ thông tin nhạy cảm. Tránh đưa secret trực tiếp vào lệnh probe hoặc output; ưu tiên lệnh tự kiểm tra không in credentials.

Nếu một service được cấu hình bằng `environment` hoặc `secrets`, không nên giả định probe sẽ tự có mọi giá trị/đường dẫn giống chương trình chính. Cần kiểm tra file secret có được mount và user chạy probe có quyền đọc khi thực sự cần thiết.

## 11. Mẫu kiểm tra đối với database và web service

### 11.1. PostgreSQL: chấp nhận kết nối chưa đồng nghĩa đã migrate

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: training_only_change_me
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

volumes:
  db_data:
```

Đây là **ví dụ minh họa**, không phải cấu hình password an toàn cho production. `pg_isready` cho biết PostgreSQL sẵn sàng chấp nhận kết nối theo phép kiểm tra đã viết. Nó không chứng minh migration của ứng dụng đã chạy xong, bảng đã tồn tại hoặc user nghiệp vụ có đủ quyền đọc/ghi.

Nếu database `running (unhealthy)`:

1. Đọc `.State.Health.Log` để xem `pg_isready` trả mã gì và output nào.
2. Xem `docker compose logs db` để biết container đang init, phục hồi WAL, gặp lỗi permission hay vấn đề storage.
3. Kiểm tra named volume `db_data` có dữ liệu cũ hay không; không xóa nó chỉ vì muốn DB khởi động “sạch”.
4. Kiểm tra CPU, disk, network và phiên bản image/schema tương thích.

**Không dùng `down --volumes` để xử lý theo phản xạ.** Thao tác này có thể xóa dữ liệu thật; cần backup/restore/migration có kiểm chứng.

### 11.2. Web: kiểm tra request tại container port

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 2s
      retries: 5
```

Probe chạy **trong container**, vì vậy nó gọi port `80` (container port), **không phải host port `8080`**. Host port mapping phục vụ truy cập từ Docker host; healthcheck không cần đi ra host rồi quay vào.

Nếu ứng dụng chỉ bind `127.0.0.1` bên trong container, một probe `localhost` có thể thành công trong khi service khác cùng Compose network **không gọi được** ứng dụng qua IP container. Khi đó cần kiểm tra listener `0.0.0.0`/IP phù hợp và thử request từ **container khác cùng network**, không chỉ tin một endpoint nội bộ.

### 11.3. Sử dụng kết quả health cho CI và tích hợp

Một quy trình CI phù hợp thường:

1. Build/pull đúng image, dùng project name riêng để tránh xung đột container/network/volume.
2. Chạy `docker compose up -d --wait --wait-timeout ...` với service có healthcheck hữu ích.
3. Kiểm tra trạng thái và `Health.Log` khi readiness thất bại; giữ logs để tìm nguyên nhân.
4. Chạy migration/seed/test riêng; dùng **exit code thực của test** để đánh giá pipeline.
5. Dọn project theo bước `finally/always`, không để cleanup che mã lỗi test.
6. Giữ dữ liệu/volume cần điều tra hoặc backup theo chính sách; không xóa dữ liệu production.

Healthcheck là một **tín hiệu gate** trong luồng này, không phải phép kiểm thử nghiệp vụ đầy đủ. CI còn cần test kết nối giữa các service bằng service DNS và container port, kiểm tra schema/database, secrets và đường dẫn volume.

## 12. Bảng chẩn đoán theo status và lịch sử probe

| Triệu chứng | Diễn giải có thể đúng | Bước điều tra tiếp |
| --- | --- | --- |
| `running / starting` sau khi `up` | Container mới tạo, probe chưa xác nhận | Xem `start_period`, `interval`, các entry `Health.Log` |
| `running / unhealthy` với `ExitCode=1` | Probe đủ số lần lỗi liên tiếp | Đọc `Output` và so với application logs |
| `unhealthy` nhưng app vẫn trả HTTP | Probe sai endpoint/công cụ/permission | Chạy lại đúng phép kiểm tra trong container, sửa probe |
| `healthy` nhưng API nghiệp vụ lỗi | Probe quá nông hoặc thiếu dependency | Kiểm thử endpoint thực, DB/schema/auth, cải thiện readiness |
| `FailingStreak=1` nhưng vẫn `healthy` | Chưa đạt ngưỡng `retries` | Quan sát thêm lượt tiếp theo, không suy đoán đã chuyển unhealthy |
| `unhealthy` rồi tự `healthy` | Một probe sau đó đã thành công | Đọc log gần đây, tương quan với lúc dependency hồi phục |
| `unhealthy` nhưng `RestartCount` không tăng | PID 1 vẫn running, restart policy không dựa mặc định vào health | Xem `.State.Status`/log ứng dụng; thiết kế recovery có kiểm soát |
| Không thấy `.State.Health` | Không có healthcheck hiệu lực | Xem `.Config.Healthcheck` và Compose model |
| `Output` báo `sh/curl/wget: not found` | Lệnh probe không có trong image | Sử dụng công cụ có sẵn hoặc probe do app cung cấp |
| `Output` báo connection refused | App chưa mở listener, sai cổng, sai IP | Kiểm tra port bên trong container, command, thời gian startup |
| `Output` báo timeout | Probe quá chậm, tài nguyên thiếu, dependency treo | So `Start/End`, CPU/RAM/I/O, timeout và endpoint |
| `Health.Log` chỉ còn các entry mới | Docker chỉ giữ lịch sử health gần đây | Dùng events/metrics/log tập trung cho điều tra dài hạn |
| Sau `up --force-recreate` không thấy lỗi trước đó | Container ID thay đổi, history cũ không còn trên container mới | Thu thập log/sự kiện trước recreate |
| `docker compose logs` không có thông báo probe lỗi | Output probe nằm trong `.State.Health.Log` | Dùng `docker inspect` để đọc history |
| Chỉnh healthcheck YAML rồi chỉ `restart` | Chưa áp dụng cấu hình container mới | `docker compose config` rồi `up -d` |
| DB healthy nhưng API vẫn không start | Có thể thiếu migration, sai `depends_on` hoặc image ứng dụng lỗi | Kiểm tra dependency graph, job completion, logs API |

### Quy trình điều tra đề xuất

```text
1. docker compose ps -a
          |
2. docker inspect: .State.Status + .State.Health.Status
          |
3. docker inspect: .State.Health.FailingStreak + .State.Health.Log
          |
4. So Start/End/ExitCode/Output với docker compose logs
          |
5. Xác nhận probe được chạy trong đúng image/container
          |
6. Kiểm tra app listener, DNS service, biến env, secrets, volume, tài nguyên
          |
7. Sửa nguyên nhân và chạy docker compose up để áp dụng nếu cấu hình đổi
          |
8. Quan sát history mới và chạy smoke/integration test
```

Khi sử dụng `docker inspect` hoặc `docker compose config` trong production, tránh gửi output chứa token, password hoặc địa chỉ nhạy cảm lên nơi công khai.

## 13. Bài tập tự kiểm tra

### Câu 1. Running và unhealthy có mâu thuẫn không?

`docker inspect` trả:

```text
.State.Status = running
.State.Health.Status = unhealthy
.RestartCount = 0
```

**Câu hỏi:** Có phải Docker báo sai vì container không thể vừa running vừa unhealthy?

**Đáp án:** Không. Running mô tả tiến trình chính còn hoạt động; unhealthy mô tả chuỗi probe đã thất bại. `RestartCount=0` cũng phù hợp vì restart policy không mặc nhiên restart container chỉ do unhealthy.

### Câu 2. FailingStreak chưa đạt ngưỡng

Service dùng `retries: 3`, hiện `healthy`. Một probe vừa thất bại, `FailingStreak=1`. Health status bắt buộc lập tức thành unhealthy không?

**Đáp án:** Không. Sau một lỗi, health có thể tiếp tục healthy khi chưa đạt ngưỡng thất bại. Nếu probe sau thành công, chuỗi thất bại được reset; nếu tiếp tục thất bại đủ ngưỡng, health mới chuyển unhealthy.

### Câu 3. Lịch sử không đầy đủ

Bạn biết container đã chạy nhiều giờ nhưng `.State.Health.Log` chỉ có vài entry trong vòng một phút gần nhất. Có phải healthcheck mới được bật một phút trước?

**Đáp án:** Không thể kết luận như vậy. Docker chỉ giữ một số lượt probe gần đây trong đối tượng health; các bản ghi cũ có thể đã bị thay thế. Muốn lịch sử dài hạn, cần metrics/events/logging tập trung.

### Câu 4. App hoạt động nhưng healthcheck không đạt

Service API trả HTTP 200 khi bạn gọi bằng công cụ trên host. Trong `Health.Log.Output` lại có `curl: not found`. Sửa bằng cách tăng `retries` từ 3 lên 99 có đúng không?

**Đáp án:** Không. Probe có lỗi công cụ trong image. Hãy dùng lệnh có sẵn hoặc health endpoint/CLI do ứng dụng cung cấp, rồi áp dụng cấu hình mới. Tăng retries chỉ che hoặc kéo dài nhận biết lỗi cấu hình.

### Câu 5. Đọc entry

Cho một entry:

```json
{
  "Start": "2026-01-01T10:00:00Z",
  "End": "2026-01-01T10:00:02Z",
  "ExitCode": 1,
  "Output": "connection refused\n"
}
```

**Câu hỏi:** Có thể rút ra điều gì? Có thể xác nhận server đã chết không?

**Đáp án:** Lượt probe bắt đầu lúc 10:00:00Z, kết thúc lúc 10:00:02Z, trả lỗi. Output gợi ý kết nối bị từ chối; cần kiểm tra listener/cổng/startup và log ứng dụng. Chưa thể khẳng định tiến trình đã chết; `.State.Status` có thể vẫn là `running`.

### Câu 6. Một lần probe thành công khi đang unhealthy

Container đang `unhealthy` vì không có `ready.flag`. Bạn tạo file đúng nội dung và probe kế tiếp trả mã 0. Có cần `docker compose restart` để chuyển healthy không?

**Đáp án:** Không. Docker có thể cập nhật `.State.Health.Status` thành `healthy` theo probe thành công, không cần tạo lại container.

### Câu 7. `up --wait` khi không có healthcheck

Một API chạy process ngay nhưng ngủ 20 giây trước khi bind HTTP port. Service không có healthcheck. `up -d --wait` có chắc chờ HTTP ready không?

**Đáp án:** Không. Khi không có healthcheck, trạng thái running có thể đủ. Muốn chờ readiness cần thêm probe phù hợp hoặc bước smoke test rõ ràng.

### Câu 8. Restart policy

Một service đặt `restart: unless-stopped`. HTTP healthcheck thất bại liên tục trong khi PID 1 vẫn chạy. Điều gì xảy ra theo cơ chế Docker restart policy mặc định?

**Đáp án:** Container có thể `running (unhealthy)` mà không tự restart chỉ vì health thất bại. Phải thiết kế cơ chế phục hồi có chủ đích và viết ứng dụng có timeout/retry; không kỳ vọng restart policy xử lý mọi lỗi về readiness.

### Câu 9. Health status và migration

`pg_isready` đã thành công nên DB `healthy`, nhưng API báo bảng chưa tồn tại. Lỗi ở healthcheck hay ở quy trình khởi tạo?

**Đáp án:** `pg_isready` chỉ đo khả năng PostgreSQL nhận kết nối. Có thể cần migration/seed riêng và ràng buộc `service_completed_successfully` cho job migration trước API; không giả định health DB chứng minh schema đã đúng.

### Câu 10. Phân biệt log ứng dụng và health log

`docker compose logs api` không có dòng `health: not ready` nhưng `docker inspect .State.Health.Log` lại có. Có thể xảy ra không?

**Đáp án:** Có. Output từ lệnh healthcheck được lưu trong `.State.Health.Log`, không phải mặc nhiên được đưa vào stdout/stderr của tiến trình chính. Cần kiểm tra cả hai nguồn để điều tra.

## 14. Checklist khi kiểm tra sức khỏe một stack Compose

- [ ] Tôi đọc `.State.Status` và `.State.Health.Status` **riêng biệt**.
- [ ] Tôi biết `starting`, `healthy` và `unhealthy` mô tả **healthcheck**, không phải tất cả đều là trạng thái container.
- [ ] Tôi kiểm tra `.State.Health.FailingStreak` và hiểu ngưỡng `retries`.
- [ ] Tôi dùng `docker inspect --format '{{json .State.Health}}'` để đọc lịch sử probe.
- [ ] Tôi biết ý nghĩa `Start`, `End`, `ExitCode` và `Output` của từng lần kiểm tra.
- [ ] Tôi không coi vài entry gần nhất trong `Health.Log` là lịch sử đầy đủ của nhiều ngày.
- [ ] Tôi phân biệt `docker compose logs` của ứng dụng với output của lệnh healthcheck.
- [ ] Tôi kiểm tra công cụ probe thực sự có trong image, đúng container port và đúng readiness condition.
- [ ] Tôi hiểu `start_period` là ân hạn, không phải sleep cứng.
- [ ] Tôi biết một lần probe thành công có thể phục hồi health từ unhealthy sang healthy.
- [ ] Tôi không kỳ vọng `restart: unless-stopped` tự restart container chỉ do healthcheck unhealthy.
- [ ] Tôi biết `depends_on: service_healthy` phối hợp startup, không thay thế retry khi dependency hỏng sau đó.
- [ ] Tôi dùng `up --wait` với healthcheck phù hợp và không dùng `docker compose wait` để chờ healthy.
- [ ] Tôi thu thập events/metrics/logs ngoài container nếu cần truy vết dài hạn hoặc sau recreate.
- [ ] Tôi không công khai secrets từ `config`, `inspect` hoặc probe output.
- [ ] Tôi không xóa named volume/dữ liệu production chỉ vì service unhealthy; có kế hoạch backup, migration và rollback.

**Ghi nhớ:** `running` phản ánh **vòng đời tiến trình**, còn `healthy`/`unhealthy` phản ánh **kết quả phép kiểm tra đã định nghĩa**. Khi điều tra, hãy đọc **`.State.Health.Status` + `FailingStreak` + `Log`**, đặc biệt là **`Start`, `End`, `ExitCode` và `Output`**. Lịch sử probe chỉ giữ một số lượt gần đây; kết hợp với log ứng dụng, sự kiện và metrics để tìm nguyên nhân. Một container `unhealthy` không tự động restart chỉ vì bạn đặt restart policy — muốn phục hồi đáng tin cậy cần healthcheck đúng, ứng dụng có retry, và kế hoạch vận hành rõ ràng.
