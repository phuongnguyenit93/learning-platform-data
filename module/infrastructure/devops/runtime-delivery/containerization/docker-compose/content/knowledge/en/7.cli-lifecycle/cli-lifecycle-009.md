# Theo dõi container kết thúc bằng `wait` và phân biệt với chờ trạng thái sẵn sàng

## 1. Hai câu hỏi khác nhau trong vòng đời container

Khi vận hành ứng dụng nhiều container bằng **Docker Compose**, cùng một từ “chờ” có thể mang hai ý nghĩa rất khác nhau:

- **“Khi nào service sẵn sàng để nhận yêu cầu?”** Ví dụ, Nginx phải trả HTTP thành công hoặc PostgreSQL phải chấp nhận kết nối trước khi bài kiểm thử bắt đầu. Đây là bài toán **readiness**, thường được xử lý bằng `healthcheck`, `depends_on: condition: service_healthy` và `docker compose up --wait`.
- **“Khi nào một công việc trong container kết thúc?”** Ví dụ, service chạy migration, import dữ liệu hoặc kiểm thử tích hợp phải hoàn tất trước khi pipeline đi tiếp. Đây là bài toán **completion**, và `docker compose wait` giúp **chặn việc thực thi tiếp cho đến khi container dừng**.

Hai trạng thái không tương đương. Một web server có thể đã **healthy** nhưng sẽ tiếp tục chạy nhiều ngày; chờ nó **kết thúc** thường không hợp lý. Ngược lại, một job kiểm thử có thể chạy xong với **exit code khác 0**; việc container đã dừng không đồng nghĩa bài kiểm thử đã thành công.

Bài học thuộc chương **Vòng đời và lệnh CLI** của module **DEVOPS_DOCKER_COMPOSE**. Sau bài này, bạn có thể:

1. Dùng `docker compose wait [SERVICE...]` để theo dõi một hoặc nhiều service **kết thúc**.
2. Dùng `docker compose up -d --wait` để chờ service **running/healthy** trước khi thực hiện bước tiếp theo.
3. Kiểm tra đúng **exit code của tiến trình chính** trong container và không nhầm nó với **trạng thái healthcheck**.
4. Xây dựng luồng phát triển hoặc kiểm thử tích hợp có thể tái tạo: khởi động phụ thuộc, đợi sẵn sàng, chạy job, lấy kết quả, lưu log và dọn đúng project.
5. Nhận diện bẫy thường gặp khi đợi service chạy dài hạn, khi job tự khởi động lại, khi container unhealthy, hoặc khi cấu hình có secrets và dữ liệu bền vững.

> **Phạm vi:** Ví dụ dùng cú pháp Docker Compose V2 (`docker compose`) trên một Docker Engine. Hãy thao tác trong project lab riêng. Không dùng lệnh xóa volume trên stack có dữ liệu cần giữ.

## 2. Sơ đồ vòng đời: “đã chạy”, “healthy” và “đã kết thúc”

Hãy tưởng tượng project có hai service:

- `web`: Nginx làm server HTTP, được kỳ vọng **tiếp tục chạy**.
- `job`: Một chương trình gọi `web`, thực hiện công việc ngắn rồi **thoát**.

```mermaid
flowchart TD
    A["Tạo và khởi động container"] --> B["Tiến trình chính đang chạy"]
    B --> C{"Có healthcheck?"}
    C -->|Có| D["starting → healthy hoặc unhealthy"]
    C -->|Không| E["running; không có tín hiệu healthy"]
    D --> F["Service tiếp tục hoạt động"]
    E --> F
    F --> G["Tiến trình chính kết thúc"]
    G --> H["Container stopped/exited<br/>ghi nhận exit code"]
    W["up --wait"] -.->|"Chờ running/healthy"| D
    X["compose wait"] -.->|"Chờ container dừng"| H
```

Sơ đồ là mô hình khái niệm: nếu tiến trình chính kết thúc trước khi healthcheck hoàn thành thì container có thể chuyển thẳng sang `exited`; healthcheck không phải một bước bắt buộc của mọi container.

| Điều quan sát | Ý nghĩa | Dùng để kết luận gì? |
| --- | --- | --- |
| Container `running` | Tiến trình chính còn chạy | Không đủ để khẳng định ứng dụng đã phục vụ được |
| Health `starting` | Chưa đạt kết luận healthcheck | Chưa thể kết luận sẵn sàng |
| Health `healthy` | Lệnh healthcheck đã thành công theo chính sách cấu hình | Sẵn sàng **theo tiêu chí đã khai báo**, chưa chắc mọi chức năng nghiệp vụ đều tốt |
| Health `unhealthy` | Healthcheck thất bại liên tiếp đủ số lần | Cần điều tra nguyên nhân; tiến trình chính vẫn có thể `running` |
| Container `exited (0)` | Tiến trình chính đã kết thúc, exit code bằng 0 | Thường là hoàn tất thành công theo quy ước của chương trình |
| Container `exited (N)`, N khác 0 | Tiến trình chính đã kết thúc với mã khác 0 | Thường là lỗi; cần xem logs và ý nghĩa mã của chương trình |

**Hai trục phải tách riêng:** `healthy/unhealthy` nói về kiểm tra tình trạng phục vụ khi container còn chạy; `ExitCode` nói về kết quả kết thúc của tiến trình chính. Một job hợp lệ có thể `exited (0)` mà không bao giờ có trạng thái `healthy`, bởi nó không cần healthcheck.

## 3. `docker compose wait`: đợi container dừng

Cú pháp:

```bash
docker compose wait [SERVICE...]
```

Ý nghĩa: **Chặn lệnh tại terminal hiện tại cho đến khi các container thuộc tất cả hoặc các service được chỉ định dừng**. Nếu cung cấp tên service, bạn thu hẹp phạm vi theo dõi. Nếu bỏ qua tên service, phạm vi có thể gồm các container của toàn bộ project đang được Compose nhận diện; điều này thường không phù hợp với project có web server chạy dài hạn.

Ví dụ:

```bash
# Chờ job kết thúc; đặt tên project rõ ràng
docker compose -p wait-lab wait job
```

**Không được suy ra** chỉ từ việc lệnh `wait` hoàn tất rằng:

- Job đã thành công: container có thể dừng với mã lỗi.
- Service phụ thuộc đã sẵn sàng: container dừng có thể là do cấu hình sai hoặc crash.
- Stack đã được dọn: `wait` không phải lệnh thay thế `down`.

Để xác định thành công/thất bại của job, hãy **kiểm tra exit code của container**, hoặc dùng một phương án điều phối CI truyền mã thoát có chủ đích như `docker compose up --exit-code-from <service>` hay `docker compose run --rm <service>`. Không nên xây pipeline chỉ dựa vào việc lệnh `wait` trả quyền điều khiển.

### Điều xảy ra nếu chờ một server chạy dài hạn

```bash
# CHỈ minh họa — không chạy trong lúc bạn cần web hoạt động liên tục
docker compose -p wait-lab wait web
```

Nếu `web` vẫn chạy, lệnh trên **tiếp tục đợi**. Nó không trả về khi Nginx khỏe mạnh; nó cũng không tự biến healthcheck thành tín hiệu kết thúc. Điều này giải thích tại sao một quy trình triển khai có thể có vẻ “treo mãi” khi dùng `compose wait web` thay cho `up --wait`.

### Lưu ý về `--down-project`

Một số phiên bản Compose V2 hỗ trợ:

```bash
docker compose wait --help
```

Trong đó `--down-project` là tùy chọn gắn với việc **hạ project khi container dừng** theo ngữ nghĩa phiên bản CLI. Không sử dụng tùy chọn này trong lab vì nó có thể dừng cả service bạn vẫn đang cần để điều tra, thu log hoặc kiểm tra dữ liệu. Khi cần cleanup, hãy gọi `down` có chủ đích sau khi thu thập kết quả. Kiểm tra `--help` của phiên bản Compose đang chạy thay vì giả định mọi bản cài có cùng bộ cờ.

## 4. `docker compose up --wait`: đợi service đang chạy hoặc healthy

Cú pháp thường dùng:

```bash
docker compose up -d --wait --wait-timeout 60 web
```

Các thành phần:

- `up` tạo/chạy service theo cấu hình; có thể tạo lại container nếu cấu hình hoặc image thay đổi.
- `-d` chạy ở chế độ detached. `--wait` cũng hàm ý chế độ detached trong các phiên bản hỗ trợ.
- `--wait` chờ các service được khởi động đạt trạng thái **running** hoặc **healthy**, tùy việc service có khai báo healthcheck hay không.
- `--wait-timeout 60` giới hạn thời gian chờ theo giây; nếu service không đạt điều kiện trong thời gian yêu cầu, lệnh có thể thất bại.

Với `web` có healthcheck HTTP, `up --wait` hữu ích để bảo đảm healthcheck đã báo healthy trước bước kế tiếp. Với service **không có healthcheck**, việc đạt `running` **chưa chứng minh** nó có thể kết nối database, xử lý request hay hoàn tất khởi tạo.

### Bảng so sánh quan trọng

| Lệnh | Đợi sự kiện nào? | Phù hợp với | Không tự đảm bảo |
| --- | --- | --- | --- |
| `docker compose wait job` | Container của `job` **dừng** | Job hữu hạn: migration, batch, kiểm thử | Exit code = 0, ứng dụng khác sẵn sàng |
| `docker compose up -d --wait web` | `web` đạt **running/healthy** | Khởi động server, database, hạ tầng phụ thuộc | Chờ job hữu hạn hoàn tất, kiểm thử nghiệp vụ toàn diện |
| `docker compose up -d web` | Lệnh gửi yêu cầu tạo/chạy rồi trả quyền điều khiển | Khởi động nền, sau đó tự quan sát | Sẵn sàng nếu không thêm bước kiểm tra |
| `docker compose restart web` | Khởi động lại container hiện tại | Restart tiến trình với cấu hình container đang có | Áp dụng YAML mới, xác nhận readiness |
| `docker compose up --exit-code-from job` | Chạy stack và trả **exit code** của service được chọn | Pipeline có service job/test | Tự lưu artifact hoặc tự xóa đúng dữ liệu cần giữ |
| `docker compose run --rm job` | Chạy một container one-off với lệnh của service và trả kết quả chạy | Job gọi theo nhu cầu, CI đơn giản | Tự dọn mọi service phụ thuộc/volume của project |

Hai lệnh có chữ “wait” nhưng **không thay thế nhau**. Trong quy trình hoàn chỉnh, bạn có thể dùng `up --wait` cho service phụ thuộc, rồi `compose wait` cho job.

## 5. Lab: một web server cần healthy và một job cần kết thúc

Lab này mô tả rõ hai luồng:

1. Khởi động Nginx và đợi HTTP healthcheck đạt `healthy`.
2. Khởi động một job BusyBox gọi Nginx, đợi job dừng, xem `ExitCode` và log.

### 5.1. Chuẩn bị

Yêu cầu Docker Engine đang hoạt động, Docker Compose V2 và kết nối đến registry để tải hai image. Tạo thư mục **`compose-wait-lab/`** riêng, bên trong lưu file `compose.yaml`:

```yaml
name: compose-wait-lab

services:
  web:
    image: nginx:stable-alpine
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  job:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        echo "Job started"
        sleep 5
        wget -qO- http://web/ > /dev/null || exit 5
        echo "Job completed"
        exit 0
    depends_on:
      web:
        condition: service_healthy
    restart: "no"
    networks:
      - backend

  failing-job:
    image: busybox:1.36
    profiles: ["failure"]
    command: ["sh", "-c", "echo 'Expected failure'; sleep 2; exit 7"]
    restart: "no"
    networks:
      - backend

networks:
  backend:
```

**Giải thích cấu hình:**

- `web` là service lâu dài, chạy Nginx trên cổng **80 nội bộ**. `wget` của image Nginx Alpine được dùng để kiểm tra HTTP ngay trong container. Nếu thay image, phải kiểm tra công cụ healthcheck có tồn tại.
- `job` là tác vụ hữu hạn: ghi log, chờ 5 giây, gửi HTTP đến `http://web/` qua DNS service trên network `backend`, rồi thoát 0 nếu thành công hoặc 5 nếu không gọi được web.
- `depends_on: condition: service_healthy` cho `job` yêu cầu Compose **đợi healthcheck của `web` thành công** khi dựng service phụ thuộc. Điều này phối hợp thứ tự khởi tạo; nếu kết nối hỏng sau đó, ứng dụng vẫn phải tự xử lý.
- `restart: "no"` tránh tự khởi chạy lại job sau khi đã kết thúc, giúp kiểm tra completion rõ ràng.
- `failing-job` thuộc profile `failure`, không chạy trong `up` bình thường. Nó có chủ ý trả mã 7 để minh họa **dừng không đồng nghĩa thành công**.
- Không khai báo `ports` vì `job` giao tiếp trực tiếp với `web` trên network Compose. Không cần publish cổng web ra host.

Để không vô tình kiểm tra nhầm project ở thư mục khác, mọi lệnh bên dưới dùng `-p wait-lab`. Cờ này có ưu tiên cao hơn top-level `name: compose-wait-lab`.

### 5.2. Bước A — đợi web sẵn sàng

Trong thư mục có `compose.yaml`:

```bash
# Kiểm tra file trước khi áp dụng
docker compose -p wait-lab config --quiet

# Chỉ khởi động web và chờ running/healthy theo cấu hình
docker compose -p wait-lab up -d --wait --wait-timeout 60 web

# Quan sát trạng thái và log
docker compose -p wait-lab ps -a
docker compose -p wait-lab logs --tail=30 web
```

**Kết quả mong đợi:** `web` có trạng thái `running` và health `healthy`. `job` chưa được yêu cầu khởi động ở bước này. Lệnh `up --wait` trả quyền điều khiển khi điều kiện sẵn sàng được thỏa mãn; **Nginx vẫn tiếp tục chạy**.

Nếu `up --wait` trả về lỗi hoặc timeout, dùng `ps -a`, `logs web` và kiểm tra healthcheck trước khi tiếp tục. Không coi việc chạy đến dòng lệnh kế tiếp là bằng chứng web đã healthy nếu lệnh `up` đã thất bại.

### 5.3. Bước B — khởi chạy job và đợi nó kết thúc

```bash
# Khởi động job ở chế độ nền; web phụ thuộc đã chạy
docker compose -p wait-lab up -d job

# Chờ container của service job dừng
docker compose -p wait-lab wait job

# Xem container đã dừng và log của job
docker compose -p wait-lab ps -a job
docker compose -p wait-lab logs --tail=30 job
```

Tùy tốc độ máy và thời gian bạn gõ lệnh, `job` có thể đã kết thúc **trước lúc** gọi `wait`; việc kiểm tra một container đã dừng sẽ hoàn tất nhanh. Trong lần chạy này, `wait` **không đợi `web` dừng**, vì bạn đã chỉ định service `job`.

Kết quả mong đợi:

- Log `job` có `Job started` và `Job completed`.
- Container `job` kết thúc bằng exit code **0** nếu request đến Nginx thành công.
- `web` vẫn chạy và healthy sau khi `job` dừng.

Đối chiếu sau khi đợi:

```bash
docker compose -p wait-lab ps -a
docker compose -p wait-lab logs --tail=30 web
```

| Service | Trước khi đợi job | Sau khi `wait job` | Giải thích |
| --- | --- | --- | --- |
| `web` | `running (healthy)` | Thường vẫn `running (healthy)` | Server lâu dài không bị `wait job` dừng |
| `job` | `running` hoặc đã kịp `exited` | `exited (0)` trong lần chạy thành công | Job là công việc hữu hạn |
| Lệnh `wait job` | Đang chờ nếu job còn chạy | Trả quyền điều khiển khi job dừng | Đồng bộ theo **completion**, không theo HTTP readiness |

### 5.4. Bước C — kiểm tra mã thoát từ Docker Engine

`docker compose ps -a` hiển thị thông tin container đã kết thúc. Nếu cần kiểm tra chính xác bằng công cụ, lấy ID container theo **service và project**, sau đó dùng `docker inspect`.

Trên **bash/zsh**:

```bash
cid="$(docker compose -p wait-lab ps -a -q job)"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$cid"
```

Trên **Windows PowerShell**:

```powershell
$jobContainerId = docker compose -p wait-lab ps -a -q job
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' $jobContainerId
```

Với job chạy thành công, kết quả dự kiến chứa `exited 0`. `.State.Status` và `.State.ExitCode` là thuộc tính trạng thái container Docker, khác với trạng thái healthcheck.

Nếu không nhận được container ID, kiểm tra xem bạn có dùng đúng project, file Compose và Docker context không; service có thể chưa được tạo, hoặc container one-off đã bị xóa khi dùng `run --rm`.

**Lưu ý về exit code:** Chúng ta đọc `.State.ExitCode` của **container `job`** để xác định kết quả. Không mặc nhiên lấy exit code của bản thân lệnh `docker compose wait` làm kết quả kiểm thử nếu chưa kiểm chứng rõ hành vi CLI/phiên bản. Để chuyển kết quả test vào pipeline, phần 8 giới thiệu lệnh trả mã thoát theo service một cách tường minh.

## 6. Thí nghiệm lỗi: container dừng với exit code khác 0

Để thấy rằng hoàn tất không đồng nghĩa thành công, chạy service `failing-job` đã khai báo trong profile `failure`:

```bash
docker compose -p wait-lab --profile failure up -d failing-job
docker compose -p wait-lab --profile failure wait failing-job
docker compose -p wait-lab --profile failure ps -a failing-job
docker compose -p wait-lab --profile failure logs failing-job
```

Service này chờ 2 giây rồi `exit 7`. Kết quả mong đợi:

- `wait failing-job` hoàn tất khi container dừng.
- `ps -a` cho thấy service `failing-job` đã kết thúc.
- `docker inspect` cho biết `ExitCode` là **7**, tức công việc thất bại theo mã mà ví dụ chủ động tạo ra.

Kiểm tra mã thoát bằng bash/zsh:

```bash
cid="$(docker compose -p wait-lab --profile failure ps -a -q failing-job)"
docker inspect --format '{{.State.ExitCode}}' "$cid"
```

Điểm cần nhận ra: nếu chỉ viết “`docker compose wait failing-job` chạy xong thì test PASS”, bạn sẽ báo thành công sai. Quy trình đúng cần **đợi dừng và phân loại kết quả**; hai nhiệm vụ này có thể được thực hiện bằng các lệnh khác nhau.

## 7. Healthcheck và phụ thuộc: vì sao “sẵn sàng” khó hơn “running”

### 7.1. Healthcheck đo một tiêu chí cụ thể

Với `web` trong lab:

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
  interval: 5s
  timeout: 3s
  retries: 5
  start_period: 5s
```

Docker định kỳ chạy lệnh trong container:

- Lệnh trả mã **0** → lần kiểm tra được coi là thành công.
- Lệnh lỗi nhiều lần theo `retries` và các quy tắc thời gian → có thể thành `unhealthy`.
- `start_period` tạo khoảng ân hạn khi service mới khởi động; các thất bại trong giai đoạn này không được tính giống giai đoạn ổn định.

Healthcheck báo healthy **không có nghĩa** database đã migrate xong, người dùng có thể đăng nhập hay mọi đường dẫn HTTP đều ổn. Với service thật, thiết kế endpoint readiness phản ánh điều kiện thiết yếu trước khi nhận traffic hoặc chạy test.

### 7.2. `depends_on` chờ đúng service

Trong lab:

```yaml
job:
  depends_on:
    web:
      condition: service_healthy
```

Tham chiếu `web` là **tên service**, không phải container ID hoặc hostname. Khi dựng `job` cùng dependency, Compose đợi healthcheck của `web` đáp ứng điều kiện đã khai báo. Sau khi job bắt đầu, `depends_on` **không tự xử lý lỗi HTTP trong quá trình job đang chạy**. Bởi vậy command của `job` vẫn xử lý `wget` thất bại bằng `exit 5`.

Nếu service phụ thuộc là PostgreSQL, `pg_isready` thường chỉ kiểm tra database đang nhận kết nối; migration, seed dữ liệu và schema cần có bước riêng. Nếu là Redis, `redis-cli ping` thể hiện khả năng phản hồi cơ bản, không bảo đảm logic nghiệp vụ của ứng dụng.

### 7.3. Tại sao không dùng `up --wait` để chờ job kết thúc?

Giả sử job chỉ mất vài giây:

```bash
# Không dùng như một cơ chế bảo đảm job đã hoàn thành
docker compose -p wait-lab up -d --wait job
```

`up --wait` chủ yếu đợi service **đang chạy/healthy**. Một job hữu hạn có thể đang `running` vào lúc lệnh trả quyền điều khiển, nhưng **chưa hoàn tất**. Nếu job kết thúc quá nhanh trước khi đạt điều kiện chờ, lệnh có thể báo lỗi thay vì xác nhận job thành công. Vì vậy, nó không thay thế `wait job` hoặc cơ chế đọc exit code.

Ngược lại, lệnh `docker compose wait web` có thể chặn vô hạn trong thời gian Nginx hoạt động ổn định; nó không giúp biết web đã sẵn sàng.

## 8. Dùng đúng công cụ trong CI/CD và kiểm thử tích hợp

Trong pipeline, ngoài việc xác nhận container dừng, quan trọng nhất là **truyền kết quả thành công/thất bại cho hệ thống CI**. Có ít nhất hai cách triển khai phổ biến, tùy bạn muốn điều phối toàn stack hay chạy một job riêng.

### 8.1. Chạy toàn stack với `--exit-code-from`

Trên một project CI mới, không dùng trùng project của lab đang hoạt động:

```bash
docker compose -p wait-ci-001 \
  up --abort-on-container-exit --exit-code-from job
```

Các đặc điểm:

- `up` chạy ở chế độ attached để theo dõi các container thuộc stack.
- `--exit-code-from job` chỉ định dùng **exit code của container service `job`** làm kết quả lệnh `up`; tùy chọn này cũng kéo theo hành vi dừng khi container kết thúc.
- `--abort-on-container-exit` yêu cầu dừng các container còn lại khi một container thuộc stack kết thúc. Trong mô hình `web` lâu dài + `job` ngắn hạn, thường là job kết thúc và Compose dừng web.
- Vì `job` có `depends_on: service_healthy`, Compose chờ web healthy trước khi tạo/chạy job theo điều kiện.

Sau lệnh, lưu log hoặc báo cáo trước khi dọn:

```bash
docker compose -p wait-ci-001 ps -a
docker compose -p wait-ci-001 logs --no-color --timestamps job
docker compose -p wait-ci-001 down
```

**Trong CI thật:** Bước cleanup cần chạy **kể cả khi test thất bại**, còn exit code của bước test phải được giữ nguyên làm kết quả job. Nhiều nền tảng CI cung cấp `finally`, `always()` hoặc bước hậu xử lý tương đương. Nếu shell pipeline được cấu hình dừng ngay ở lỗi, hãy đặt cleanup trong cơ chế bảo đảm chạy cuối, và không để exit code của `down` ghi đè kết quả kiểm thử.

Lưu ý nếu một container khác **crash trước `job`**, điều đó cũng có thể khiến `--abort-on-container-exit` kết thúc stack. Thiết kế test phải giám sát phụ thuộc và đánh giá kết quả chính xác; không chỉ xem job có được tạo hay không. Khi nhiều service cần hoàn thành độc lập, hãy tổ chức chúng thành các bước/job rõ ràng.

### 8.2. Chạy một tác vụ one-off với `run --rm`

Khi muốn CI chạy một container `job` và nhận trực tiếp mã thoát của tác vụ:

```bash
docker compose -p wait-ci-run-001 run --rm job
```

`run` tạo container one-off từ khai báo service `job`. Theo mặc định, Compose có thể khởi động các service phụ thuộc đã khai báo nếu chưa chạy (trừ khi chọn bỏ phụ thuộc); `--rm` xóa **container one-off** khi nó thoát, không có nghĩa xóa volume hoặc toàn bộ project.

Ưu điểm: CLI trả kết quả của lần chạy job một cách trực tiếp, phù hợp với kiểm thử hoặc migration ngắn. Tuy nhiên, nếu bạn đã chạy `up -d job` rồi tiếp tục `run --rm job`, bạn sẽ thực thi **thêm một lần job** trong container mới. Chọn một chiến lược thực thi để tránh import/migration bị chạy trùng.

Sau khi lưu kết quả, dọn riêng project CI:

```bash
docker compose -p wait-ci-run-001 down
```

Nếu pipeline cần **database sạch mỗi lượt**, dùng project name duy nhất cho từng job và quản lý volume test riêng. Chỉ dùng `down --volumes` sau khi chắc chắn volume là dữ liệu test tạm thời và đã lưu artifact cần giữ. Không áp dụng quy tắc xóa dữ liệu test cho stack triển khai trên máy chủ thật.

### 8.3. Lựa chọn nhanh theo mục đích

| Nhu cầu | Gợi ý thao tác | Vì sao? |
| --- | --- | --- |
| Dev muốn web và DB sẵn sàng để bắt đầu gõ API | `up -d --wait` + healthcheck | Chờ điều kiện phục vụ |
| Script muốn biết batch import đã chạy xong | `up -d import` → `wait import` → kiểm tra `ExitCode` | Theo dõi kết thúc rồi phân loại kết quả |
| CI muốn mã thoát của job test trực tiếp | `up --exit-code-from test` hoặc `run --rm test` | Đưa pass/fail vào pipeline |
| Giám sát service chạy liên tục | Healthcheck + logs + giám sát/alerts | `wait` chỉ báo lúc dừng, không phát hiện mọi lỗi chất lượng phục vụ |
| Dừng stack sau khi có kết quả test | Thu log/artifact → `down` đúng project | Tránh dọn quá sớm hoặc làm mất dữ liệu |

## 9. Những lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `docker compose wait web` chờ mãi | `web` là server chạy dài hạn, chưa dừng | Dùng `up --wait` để chờ readiness; dùng healthcheck/giám sát cho service lâu dài |
| `up --wait` xong nhưng API vẫn lỗi | Không có healthcheck hoặc healthcheck quá nông | Định nghĩa readiness thực sự, thử request end-to-end và xử lý phụ thuộc |
| `up --wait` timeout dù container `running` | Healthcheck thất bại hoặc chưa đạt yêu cầu trước timeout | Xem `ps -a`, `logs`, healthcheck, timeout/start_period |
| `wait job` xong mà job thất bại | Job dừng với mã khác 0 | Dùng `ps -a`/`docker inspect` và logs; truyền exit code đúng cho CI |
| Job không bao giờ dừng | Lệnh job chạy vòng lặp vô hạn, tiến trình không thoát hoặc restart policy | Kiểm tra command/entrypoint, log và `restart`; dùng timeout cấp job/pipeline |
| `wait` theo dõi sai stack | Khác `-p`, file `-f` hoặc Docker context so với khi `up` | Dùng cùng project, cùng file config và cùng Engine |
| `wait job` báo không có container để theo dõi | Service chưa được tạo hoặc container đã bị `run --rm` dọn | Dựng đúng service bằng `up`, hoặc theo dõi kết quả trực tiếp từ `run` |
| Health `unhealthy` nhưng tiến trình vẫn chạy | Healthcheck và trạng thái chạy là hai cơ chế khác nhau | Kiểm tra lệnh healthcheck ngay trong image và dependency |
| CI báo PASS khi test đã lỗi | Chỉ chờ hoàn tất, không kiểm tra exit code, hoặc cleanup che mất mã lỗi | Dùng `--exit-code-from`/`run --rm`; lưu mã thoát trước cleanup |
| Job chạy lại nhiều lần sau khi kết thúc | `restart: always`, `unless-stopped` hoặc cơ chế retry bên ngoài | Job hữu hạn nên dùng restart policy phù hợp và retry có kiểm soát |
| Báo cáo test biến mất sau cleanup | Artifact nằm trong container/volume bị xóa | Xuất hoặc lưu artifact trước `down`; có chính sách volume/backup rõ ràng |

### Bộ lệnh điều tra hữu ích

```bash
# Xác nhận model Compose hiệu lực
docker compose -p wait-lab config

# Xem cả container đã dừng
docker compose -p wait-lab ps -a

# Log các service liên quan
docker compose -p wait-lab logs --tail=100 web
docker compose -p wait-lab logs --tail=100 job

# Lấy ID container job đã dừng
docker compose -p wait-lab ps -a -q job

# Kiểm tra phiên bản và các cờ CLI đang hỗ trợ
docker compose version
docker compose wait --help
docker compose up --help
```

Các lệnh `config` và `logs` có thể hiển thị dữ liệu nhạy cảm nếu ứng dụng in secrets hoặc cấu hình nội suy credentials. Không công khai output chứa mật khẩu, token hoặc thông tin nội bộ. Với kết nối service-to-service, dùng DNS tên service trong network Compose; publish cổng host chỉ khi thực sự cần.

## 10. Tự luyện tập phân biệt completion và readiness

### Câu 1. Service web khỏe mạnh nhưng lệnh không trả về

Một developer chạy `docker compose wait web`. Service Nginx vẫn healthy và phục vụ request, nhưng terminal tiếp tục chờ. Nguyên nhân và lệnh phù hợp hơn là gì?

**Gợi ý đáp án:** `wait` đang đợi **container dừng**, nên hành vi này đúng với server chạy dài hạn. Nếu mục tiêu là chờ web sẵn sàng, dùng `docker compose up -d --wait web` với healthcheck phản ánh readiness.

### Câu 2. Job đã kết thúc có chắc thành công?

Job migration kết thúc và `docker compose wait migrate` trả quyền điều khiển. `docker inspect` cho thấy `.State.ExitCode = 42`. Có nên báo pipeline thành công không?

**Gợi ý đáp án:** Không. `wait` chỉ đồng bộ theo **kết thúc**; mã 42 khác 0 thường biểu thị lỗi theo quy ước chương trình. Phải điều tra log và đưa đúng exit code vào pipeline. Có thể dùng `--exit-code-from migrate` hoặc `run --rm migrate` trong luồng phù hợp.

### Câu 3. `running` khác `healthy` thế nào?

PostgreSQL container đang `running`, nhưng ứng dụng không kết nối được; healthcheck `pg_isready` còn thất bại. Có nên bắt đầu test tích hợp chỉ vì container running không?

**Gợi ý đáp án:** Chưa. `running` chỉ cho biết tiến trình còn chạy. Dùng healthcheck và `depends_on: condition: service_healthy`, hoặc `up --wait` để phối hợp readiness; sau đó còn phải bảo đảm migration/fixture sẵn sàng và code xử lý mất kết nối.

### Câu 4. Vì sao `up --wait job` không thay cho `wait job`?

Job xử lý dữ liệu mất 40 giây, không có healthcheck. `up --wait job` trả về khi job mới chạy được vài giây. Có thể coi job đã hoàn tất không?

**Gợi ý đáp án:** Không. `up --wait` chỉ nhắm đến `running/healthy`; job còn đang chạy. Cần theo dõi đến khi container dừng và kiểm tra exit code.

### Câu 5. Chạy nhiều job CI trên cùng một Engine

Job CI A và B đều có service `web + test`, phụ thuộc database và dùng named volume. Làm sao tránh ảnh hưởng nhau và bảo toàn kết quả?

**Gợi ý đáp án:** Mỗi lượt CI có project name duy nhất qua `-p`; tránh host port, `container_name` và external volume trùng; chờ dependencies healthy, chạy test rồi truyền exit code; thu log/artifact trước cleanup; chỉ xóa volume test tạm thuộc project đó.

### Câu 6. Thêm tùy chọn `--down-project` có lợi hay hại?

Nhóm muốn giữ Nginx hoạt động để kiểm tra một job thất bại, nhưng định dùng `docker compose wait --down-project`. Có nên dùng không?

**Gợi ý đáp án:** Không phù hợp mục tiêu quan sát vì việc hạ project có thể dừng Nginx và gỡ tài nguyên phục vụ điều tra. Đợi job kết thúc, thu trạng thái, exit code và logs; sau đó chủ động `down` đúng project khi đã xong.

## 11. Checklist áp dụng trong thực tế

- [ ] Tôi phân biệt mục tiêu **đợi sẵn sàng** với mục tiêu **đợi hoàn tất**.
- [ ] Với server chạy dài hạn, tôi dùng healthcheck phù hợp và `up --wait` khi cần.
- [ ] Với job hữu hạn, tôi dùng `wait <service>` hoặc cơ chế one-off và kiểm tra exit code.
- [ ] Tôi không coi `wait` kết thúc là bằng chứng kiểm thử thành công.
- [ ] Tôi không coi trạng thái `running` là bằng chứng mọi endpoint đã sẵn sàng.
- [ ] Tôi hiểu `depends_on: condition: service_healthy` chỉ phối hợp điều kiện khởi tạo và không thay thế retry trong ứng dụng.
- [ ] Pipeline giữ nguyên exit code của test khi thực hiện các bước lấy log và cleanup.
- [ ] Tôi giữ tên project, bộ file Compose và Docker context nhất quán giữa `up`, `wait`, `ps`, `logs` và `down`.
- [ ] Tôi không vô tình đặt restart policy khiến job hữu hạn chạy lại liên tục.
- [ ] Tôi bảo vệ secrets, báo cáo test và volume chứa dữ liệu cần giữ trước khi xóa project.

**Ghi nhớ:** `docker compose wait` là công cụ **chờ container dừng**; `docker compose up --wait` là công cụ **chờ service đang chạy hoặc healthy**. Để quyết định một tác vụ đã **thành công**, phải đọc **exit code** hoặc dùng lệnh điều phối truyền exit code phù hợp. Phân biệt đúng ba điều kiện — *đã chạy*, *đã sẵn sàng*, *đã kết thúc thành công* — giúp stack phát triển, kiểm thử tích hợp và triển khai một máy chủ hoạt động đáng tin cậy hơn.
