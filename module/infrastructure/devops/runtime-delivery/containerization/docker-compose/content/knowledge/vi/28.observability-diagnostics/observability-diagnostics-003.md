# Sử dụng `events` và thông tin tiến trình để phân tích vòng đời container

## Mục tiêu và bối cảnh

Trong chương **Quan sát và chẩn đoán** của module **DEVOPS_DOCKER_COMPOSE**, chúng ta dùng Docker Compose để khai báo, chạy và xử lý sự cố ứng dụng nhiều container: service API, database, cache, network, volume, biến môi trường, healthcheck và các dependency. Khi một API bỗng không trả lời hoặc container biến mất rồi xuất hiện trở lại, chỉ nhìn `docker compose ps` tại một thời điểm thường không đủ để biết **điều gì đã xảy ra**.

Một lần triển khai có thể liên quan đến nhiều loại thay đổi khác nhau:

- Container được **create** rồi **start** lần đầu.
- Tiến trình chính nhận `SIGTERM`, thoát sạch và container chuyển sang `exited`.
- Tiến trình lỗi với exit code khác 0, Docker Engine thử restart theo policy.
- Healthcheck chuyển từ `starting` sang `healthy`, rồi sang `unhealthy`, trong khi tiến trình vẫn **running**.
- Compose **recreate** container sau thay đổi model/image: ID cũ biến mất, ID mới xuất hiện.
- Docker Engine gửi `SIGKILL`, hoặc kernel/cgroup xảy ra OOM.
- Một service có nhiều replica, mỗi replica có vòng đời độc lập.

Để phân biệt những tình huống này, cần ghép **bằng chứng theo thời gian** từ event stream với **ảnh chụp trạng thái và tiến trình**.

Sau bài học, bạn có thể:

1. Dùng `docker compose events` và `docker events` đúng phạm vi; hiểu giới hạn của nguồn dữ liệu sự kiện.
2. Đọc `create`, `start`, `die`, `stop`, `restart`, `destroy`, `health_status` và `oom` mà không suy luận quá mức.
3. Sử dụng `docker compose top`, `docker compose ps --all`, `docker inspect` và `docker compose logs` để đối chiếu tiến trình, trạng thái và log.
4. Phân biệt **restart process trong cùng container** với **recreate thành container ID mới**.
5. Xác định PID 1, thời điểm bắt đầu/kết thúc, exit code, restart count và trạng thái health.
6. Giải thích tại sao `unhealthy` không tự động đồng nghĩa container bị restart.
7. Không kết luận OOM chỉ từ exit code `137`; biết tìm `OOMKilled`, sự kiện `oom` và chứng cứ tài nguyên.
8. Thực hành lab **Python API + Redis + fault worker** để quan sát vòng đời thực với cả dừng sạch, `SIGKILL`, healthcheck thất bại và tự restart khi lỗi.
9. Thiết lập quy trình thu thập chứng cứ an toàn, có thể tái tạo và đủ chi tiết cho hậu kiểm.

**Nguyên tắc:** `events` trả lời **“đã có chuyển trạng thái nào, lúc nào?”**; `ps`/`inspect` trả lời **“trạng thái hiện tại là gì?”**; `top` trả lời **“process nào còn sống?”**; `logs` trả lời **“ứng dụng và entrypoint đã ghi gì?”**. Một nguồn đơn lẻ hiếm khi chứng minh đầy đủ nguyên nhân gốc.

## 1. Bốn lớp quan sát cần ghép với nhau

| Công cụ | Dữ liệu chính | Phạm vi | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- | --- |
| `docker compose events` | Luồng sự kiện của container thuộc project Compose | Project/tập service đang được chọn | Thấy chuỗi tạo, khởi động, dừng, health, restart theo thời gian | Không phải kho audit/log lưu trữ lâu dài |
| `docker events` | Sự kiện Docker Engine theo object type | Toàn Engine, có bộ lọc | Có thể xem container, image, network, volume và nhiều project | Dễ lẫn sự kiện ngoài project; lịch sử có giới hạn |
| `docker compose ps --all` | Danh sách container và state/health/exit hiện tại | Project | Nhanh, có thể xuất JSON Lines | Không cho biết đầy đủ chuỗi sự kiện trước đó |
| `docker compose top` | Danh sách process đang chạy | Container/service còn chạy | Xem PID, PPID, command, nhận diện process chính/phụ | Chỉ là snapshot, không thấy process đã kết thúc |
| `docker inspect` | Metadata chi tiết một container/object | ID hoặc tên cụ thể | State, exit code, OOMKilled, StartedAt, FinishedAt, RestartCount, health logs | Container bị `destroy` thì không còn inspect được bằng ID cũ |
| `docker compose logs` | stdout/stderr ứng dụng hoặc entrypoint | Project/service | Gắn log nghiệp vụ với thời điểm lỗi | Chỉ có những gì process ghi; phụ thuộc logging driver và retention |
| `docker compose stats` / `docker stats` | CPU, RAM, I/O, PIDs tại runtime | Container đang hoạt động | Bổ sung dữ liệu tài nguyên | Không tự giải thích tại sao process đã chết |

~~~mermaid
flowchart TD
    Q["Sự cố: API không đáp ứng"] --> E["events<br/>Tìm trình tự chuyển trạng thái"]
    Q --> P["ps / inspect<br/>State, ID, exit code, health"]
    Q --> T["top / proc<br/>PID 1 và process thực tế"]
    Q --> L["logs<br/>Thông báo ứng dụng"]
    Q --> M["stats / metrics<br/>CPU, RAM, PIDs"]
    E --> C["Ghép bằng container ID + timestamp"]
    P --> C
    T --> C
    L --> C
    M --> C
    C --> D["Giả thuyết nguyên nhân<br/>và kiểm chứng tiếp"]
~~~

Một cách điều tra tốt phải **liên kết đúng container ID**. Service `api` có thể được recreate ba lần trong một giờ; nếu chỉ ghi lại tên `api` mà không ghi ID, bạn dễ ghép log của container mới vào sự kiện của container cũ.

## 2. Vòng đời container và các event thường gặp

Trạng thái của Docker container không giống trạng thái health của ứng dụng:

~~~mermaid
flowchart LR
    C["created"] --> S["running"]
    S -->|"process thoát / bị dừng"| X["exited"]
    X -->|"start lại"| S
    S -->|"restart policy sau lỗi"| R["restarting"]
    R --> S
    X -->|"remove / down"| D["destroyed"]
    S -->|"recreate"| D
    D --> N["create container ID mới"]
    N --> S2["start ID mới"]
~~~

Sơ đồ chỉ tóm tắt các nhánh thường gặp. Docker còn có `paused`, `removing`, `dead` và các trạng thái đặc thù khác; thời điểm/loại event phụ thuộc thao tác và Engine.

| Event / dấu hiệu | Ý nghĩa thường gặp | Không thể kết luận ngay |
| --- | --- | --- |
| `create` | Container object mới được tạo | Ứng dụng đã sẵn sàng nhận request |
| `start` | Container process được khởi chạy | Healthcheck đã healthy hoặc dependency đã đáp ứng lâu dài |
| `health_status: healthy` | Healthcheck của container chuyển sang healthy | Tất cả tính năng nghiệp vụ hoặc downstream đều tốt |
| `health_status: unhealthy` | Healthcheck thất bại đủ số lần theo cấu hình | Process đã chết hoặc Docker tự restart |
| `kill` với `signal=15` | Một signal, thường `SIGTERM`, được gửi tới container | Process chắc chắn đã dừng; cần xem tiếp `die` |
| `kill` với `signal=9` | `SIGKILL` được gửi | Nguyên nhân là OOM; có thể do người vận hành gửi kill |
| `die` | Tiến trình chính container đã thoát | Vì sao thoát chỉ từ event action |
| `stop` | Container hoàn tất quá trình dừng | Có được dừng có chủ đích hay lỗi ứng dụng từ trước |
| `restart` | Docker báo hoạt động restart container | Có container ID mới; restart thường có thể giữ ID |
| `destroy` | Container object bị xóa khỏi Engine | Volume dữ liệu cũng bị xóa |
| `oom` | Docker nhận được sự kiện liên quan out-of-memory | Mọi exit 137 đều là OOM hoặc nguyên nhân chỉ đến từ container đó |
| `exec_create`, `exec_start`, `exec_die` | Có lệnh được exec vào container | PID 1 của container đã restart |

**Thứ tự có thể khác** giữa Engine, loại hành động, healthcheck và các tiến trình được tạo song song. Đừng viết một bộ phân tích cứng đòi mọi vòng đời đều có chính xác `create → start → health_status → kill → die → stop → destroy`. Một service chưa có healthcheck sẽ không có sự kiện health tương tự, và một process tự thoát có thể không có tín hiệu stop từ người dùng.

## 3. `docker compose events`: quan sát theo project

Cú pháp chính thức:

~~~bash
docker compose events
docker compose events --json
docker compose events --since 10m --json
docker compose events app cache
~~~

Lệnh nhận sự kiện liên quan đến các container trong **Compose project**; có thể chọn những service cụ thể. Với `--json`, mỗi sự kiện là **một JSON object trên một dòng** (JSON Lines), không phải một JSON array.

Dữ liệu có thể có các trường như:

~~~json
{
  "time": "2026-01-01T10:00:00.000000",
  "type": "container",
  "action": "start",
  "id": "container-id-example",
  "service": "app",
  "attributes": {
    "name": "project-app-1",
    "image": "python:3.12-alpine"
  }
}
~~~

**Đây là mẫu minh họa về cấu trúc, không phải event thực lấy từ lab.** Format/thuộc tính chính xác tùy phiên bản Compose và loại event; không dựa vào việc tất cả thuộc tính đều luôn xuất hiện.

### 3.1. Hãy mở stream **trước** khi kích hoạt tình huống

Dùng hai terminal cùng Docker context và thư mục Compose:

**Terminal A — quan sát:**

~~~bash
docker compose events --json
~~~

**Terminal B — hành động:**

~~~bash
docker compose up -d
docker compose stop app
docker compose start app
~~~

Terminal A có thể nhận các event `create`, `start`, `kill`, `die`, `stop` theo thời điểm hành động. Kết thúc stream bằng **Ctrl+C** khi không còn cần quan sát.

Một lỗi phổ biến là chạy `docker compose events` **sau** khi sự cố đã qua rồi chờ thấy lịch sử đầy đủ. `--since` có thể hỗ trợ xem các event gần đây theo khả năng nguồn dữ liệu và phiên bản, nhưng **không nên coi Docker events là hệ thống lưu trữ forensic dài hạn**.

### 3.2. Luôn dùng cùng ngữ cảnh Compose

Giả sử project vận hành bằng:

~~~bash
docker compose -p integration_lab -f compose.yaml -f compose.test.yaml up -d
~~~

Để xem event của đúng ứng dụng:

~~~bash
docker compose -p integration_lab -f compose.yaml -f compose.test.yaml events --json
~~~

Nếu bỏ `-p`, đổi thư mục hoặc dùng danh sách `-f` khác, CLI có thể xác định **project khác** và stream không có những sự kiện bạn đang tìm. Nếu deployment dùng profiles, hãy giữ cùng profile set khi những service tùy chọn cần được theo dõi.

### 3.3. Events và logs là hai dòng dữ liệu khác nhau

`docker compose events` cho bạn biết **Engine ghi nhận điều gì xảy ra với container**. Nó không tự mang stack trace Python, error SQL hay nội dung request HTTP.

Để ghép log:

~~~bash
docker compose logs --timestamps --since 10m --tail=100 app cache
~~~

`--timestamps` là điểm hữu ích khi sự cố chỉ kéo dài vài giây. Cần thống nhất múi giờ/UTC trong hệ thống quan sát và chú ý clock drift giữa máy chạy CLI, Docker host và ứng dụng.

**Bảo mật:** Event attributes, labels, command, log và `docker inspect` có thể chứa tên image, đường dẫn mount, hostname hoặc giá trị cấu hình nhạy cảm. Không tự đẩy output thô lên issue hoặc log CI công khai.

## 4. `docker events`: sự kiện ở mức Docker Engine

Lệnh:

~~~bash
docker events
~~~

tương đương nhóm lệnh `docker system events` và lấy sự kiện từ **Docker Engine đang kết nối**. Nó nhìn rộng hơn project Compose: container, network, volume, image và các object khác.

Để quan sát **chỉ container**:

~~~bash
docker events --filter type=container
~~~

Để chỉ nhận event của project Compose, dựa vào labels do Compose gắn:

~~~bash
docker events \
  --filter type=container \
  --filter label=com.docker.compose.project=events-process-lab
~~~

Để giới hạn vào service `app` trong project đó:

~~~bash
docker events \
  --filter type=container \
  --filter label=com.docker.compose.project=events-process-lab \
  --filter label=com.docker.compose.service=app
~~~

**Lưu ý về filter:** Các filter khác khóa thường được kết hợp theo logic AND. Lặp cùng một khóa filter có thể được hiểu là OR. Kiểm tra `docker events --help` nếu dùng bộ lọc nâng cao trên Engine khác.

### 4.1. Lọc theo loại event

~~~bash
docker events \
  --since 10m \
  --filter type=container \
  --filter event=die \
  --filter label=com.docker.compose.project=events-process-lab
~~~

Lệnh này hữu ích để tìm các lần container process thoát gần đây. Nhưng nếu cần một timeline đầy đủ, đừng chỉ lọc `die`: cần cả `start`, `stop`, `restart`, `destroy`, `health_status` và những event liên quan.

Một ví dụ khác:

~~~bash
docker events --since 10m \
  --filter type=container \
  --filter event=oom
~~~

Chỉ dùng bộ lọc global trên Docker Engine mà bạn có quyền quan sát; không nên vô tình thu thập dữ liệu của project khác nếu không cần.

### 4.2. JSON Lines và bộ lọc thời gian

~~~bash
docker events --since 10m --format json
~~~

Tùy phiên bản Engine, `--format '{{json .}}'` cũng dùng được để in từng event JSON. Nếu dùng `jq` để xử lý:

~~~bash
docker events --since 10m --format json |
  jq -c '{time: .time, type: .Type, action: .Action, id: .Actor.ID}'
~~~

Đây là ví dụ dùng **`jq` tùy chọn**; JSON event của Engine có thể có các trường viết hoa và alias viết thường tùy phiên bản API, vì thế cần xem một dòng thực tế trước khi cố định parser.

Docker Docs cho biết Engine chỉ cung cấp **một lượng lịch sử event gần đây có giới hạn (được mô tả là 256 events)**. Vì vậy:

- `--since 24h` **không hứa** cho đủ mọi event 24 giờ.
- Khi Engine nhận nhiều event, lịch sử cũ có thể không còn.
- Restart Engine, mất kết nối client hoặc thay Docker context có thể để lại khoảng trống chứng cứ.
- Events không phải hệ thống audit bất biến, không thay SIEM/log collector/metrics có retention.

Đối với sự cố production, cấu hình **streaming collector/alerting** được vận hành có độ bền phù hợp từ trước, không chờ sau khi lỗi mới thu thập.

### 4.3. Vì sao event từ `docker events` khác `docker compose events`?

- `docker compose events` thuận tiện cho **các container thuộc project Compose**, có trường `service` dễ đọc và JSON output riêng.
- `docker events` cho thấy các object Engine và network/volume operations, phù hợp khi cần xem **Docker daemon đã thực hiện gì** hoặc tìm vì sao một container không thuộc model hiện tại.
- Một event engine có thể đi kèm các labels như `com.docker.compose.project`, `com.docker.compose.service`; cần xác minh chúng có trên object.
- Không giả định schema JSON của **hai lệnh** giống nhau. Viết collector/parser riêng cho từng nguồn.

## 5. `docker compose ps --all`: ảnh chụp trạng thái

Sau khi một service bị dừng:

~~~bash
docker compose ps
docker compose ps --all
docker compose ps --all --format json
~~~

Theo Docker Docs, `docker compose ps` mặc định tập trung vào các container đang chạy; `--all` thêm các container stopped/exited. `--format json` in **JSON Lines**, mỗi container một object, thường có `ID`, `Name`, `Project`, `Service`, `State`, `Health`, `ExitCode` và `Publishers`.

Ví dụ khái niệm:

~~~json
{"Service":"app","State":"running","Health":"healthy","ExitCode":0}
{"Service":"fault_worker","State":"exited","Health":"","ExitCode":23}
~~~

Hai dòng trên chỉ là minh họa rút gọn, không phải toàn bộ schema/đầu ra thực tế.

### Đọc state và health như hai trục

| State của container | Health (nếu có) | Cách hiểu |
| --- | --- | --- |
| `running` | `starting` | Process sống, healthcheck chưa đủ kết quả xác nhận |
| `running` | `healthy` | Process sống, healthcheck hiện tại đạt |
| `running` | `unhealthy` | Process **vẫn sống** nhưng healthcheck thất bại |
| `running` | Rỗng/không có | Service không khai báo healthcheck hoặc dữ liệu chưa được cung cấp |
| `restarting` | Có thể thay đổi | Restart policy đang điều phối process sau exit |
| `exited` | Không còn health hiện hành có ý nghĩa | PID 1 đã kết thúc; xem exit code và log |
| `created` | Chưa có | Container object đã tạo nhưng chưa start |
| `dead` / `removing` | Không áp dụng trực tiếp | Trạng thái Engine đặc biệt, cần inspect và kiểm tra daemon |

**Không diễn giải `healthy` thành “toàn bộ hệ thống hoạt động tốt”.** Một healthcheck chỉ gọi `GET /healthz` có thể thành công khi Redis đã ngắt và endpoint nghiệp vụ vẫn trả 503. Phải hiểu **healthcheck đang đo điều gì**.

## 6. `docker inspect`: hồ sơ vòng đời của một container

Lấy container ID qua Compose:

~~~bash
docker compose ps -q app
~~~

Ví dụ trên shell POSIX, đặt:

~~~bash
CID="$(docker compose ps -q app)"
docker inspect --format '{{.Id}}' "$CID"
~~~

**Không dùng `docker inspect app` theo suy đoán**: `app` là service name, không nhất thiết là container name thật. Dùng ID trả về từ `docker compose ps -q app`.

Các trường quan trọng trong kết quả inspect container:

| Trường | Ý nghĩa |
| --- | --- |
| `.Id` | ID cụ thể, phân biệt các lần recreate |
| `.Created` | Thời điểm container object được tạo |
| `.State.Status` | `created`, `running`, `exited`, `restarting`... |
| `.State.Running` | Boolean tiến trình chính còn chạy |
| `.State.Pid` | PID của init/process chính container **từ góc nhìn Docker host/daemon** |
| `.State.StartedAt` | Thời điểm lần start gần nhất |
| `.State.FinishedAt` | Thời điểm lần exit gần nhất |
| `.State.ExitCode` | Mã thoát được ghi nhận |
| `.State.OOMKilled` | Docker ghi nhận container bị OOM kill hay không |
| `.State.Error` | Thông tin lỗi runtime nếu có |
| `.RestartCount` | Số lần Docker ghi nhận restart container, phù hợp để điều tra restart policy |
| `.State.Health.Status` | `starting`, `healthy`, `unhealthy` khi có healthcheck |
| `.State.Health.Log` | Một số kết quả healthcheck gần đây, có exit code và output |

Lệnh in gọn, dễ giữ cùng event timeline:

~~~bash
docker inspect --format 'id={{.Id}} status={{.State.Status}} running={{.State.Running}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' "$CID"
~~~

Kiểm tra health có điều kiện để không lỗi khi container không có healthcheck:

~~~bash
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$CID"
~~~

Nếu cần đọc log probe trong **lab không chứa secret**:

~~~bash
docker inspect --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}' "$CID"
~~~

**Bảo mật:** output `docker inspect` đầy đủ có thể chứa environment variables, command, labels, mount paths và dữ liệu cấu hình. Trong sự cố thật, chỉ lấy những trường cần thiết; không in toàn bộ JSON lên kênh công khai.

### 6.1. Restart cùng container và recreate container khác nhau

| Thao tác | Container ID | Process/PID | State timestamps | Dữ liệu volume |
| --- | --- | --- | --- | --- |
| `docker compose stop app` | Giữ | PID 1 kết thúc | `FinishedAt` thay đổi | Volume còn |
| `docker compose start app` | **Giữ ID** | Process mới chạy | `StartedAt` cập nhật | Volume còn |
| `docker compose restart app` | **Thường giữ ID** | PID 1 được dừng/start lại | `StartedAt` cập nhật | Volume còn |
| Process exit rồi Engine restart theo policy | **Giữ ID** | Process được khởi động lại | Restart count/timestamps thay đổi | Volume còn |
| `up --force-recreate app` | **ID mới** | Process mới | Container `.Created` mới | Named volume được gắn lại nếu cấu hình giữ nguyên |
| `docker compose down` | Object bị xóa | Không còn process | Không inspect được ID đã bị xóa | Named volume mặc định còn |
| `down --volumes` | Object bị xóa | Không còn | Không còn metadata container | **Có thể xóa named volume**; nguy cơ mất dữ liệu |

`docker compose restart` **không áp dụng những thay đổi Compose YAML** như environment, mounts hoặc command mới. Theo Docker Docs, muốn thay cấu hình cần `docker compose up` với mô hình thích hợp để recreate khi cần.

## 7. `docker compose top`: xem tiến trình còn hoạt động

~~~bash
docker compose top
docker compose top app
docker compose top app cache
~~~

`docker compose top` in những process đang chạy trong container của service được chọn, với các trường như `UID`, `PID`, `PPID`, `TIME`, `CMD` tùy host/runtime.

Điểm dễ nhầm:

- PID hiển thị bởi `docker compose top` có thể là **PID nhìn từ Docker host**, không giống PID bên trong PID namespace của container.
- Bên trong một container Linux thông thường, process chính thường là **PID 1**.
- `docker inspect --format '{{.State.Pid}}'` trả PID host của process chính container theo Engine.
- `docker compose exec app ps` chạy một command mới; process này có PID riêng và image có thể **không có** tiện ích `ps`.
- `docker compose top` chỉ thấy process **đang chạy tại lúc quan sát**, không tái hiện những process đã exit trước đó.

Với image Python Alpine trong lab, có thể xem `/proc` mà không phụ thuộc `ps`:

~~~bash
docker compose exec app sh -c 'tr "\000" " " </proc/1/cmdline; echo'
docker compose exec app sh -c 'grep -E "^(Name|Pid|PPid|Threads|State):" /proc/1/status'
~~~

Nhờ đó bạn có thể xác minh chương trình nào đang chạy dưới PID 1, số thread và trạng thái process theo Linux. `ThreadingHTTPServer` sử dụng threads khi xử lý request; **threads không nhất thiết được liệt kê thành từng process độc lập như cách người dùng mong đợi từ `top`**.

### 7.1. PID 1 và Unix signals

Một container có process chính PID 1. Khi Docker dừng container, nó thường gửi `SIGTERM`, chờ timeout rồi có thể dùng `SIGKILL` nếu process không kết thúc.

Nếu image dùng shell-form `ENTRYPOINT` hoặc `CMD` dạng `/bin/sh -c ...` mà không `exec`, signal có thể **không được chuyển tiếp đúng** tới ứng dụng con. Kết quả có thể là:

- App không nhận `SIGTERM` như mong đợi.
- Container bị `SIGKILL` sau timeout.
- Không hoàn thành request/flush/cleanup.
- Log thiếu dòng ứng dụng xác nhận shutdown.

Một mẫu thuận lợi:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/demo/app.py"]
    stop_grace_period: 15s
~~~

Dùng exec-form array để process Python trở thành tiến trình chính. **Dù vậy, ứng dụng vẫn cần xử lý signal** nếu muốn shutdown có kiểm soát. `init: true` có thể cung cấp một init process nhỏ để xử lý signal/reap process con, nhưng không tự sửa mọi lỗi lifecycle của ứng dụng.

### 7.2. Đừng chỉ nhìn `top` rồi suy “service healthy”

Process đang chạy là điều kiện cần, **không đủ**:

- Python có thể còn chạy nhưng đang deadlock.
- HTTP listener có thể không bind cổng.
- Worker có thể đang sống nhưng không lấy được job từ queue.
- PostgreSQL process có thể chạy nhưng database chưa ready.
- Healthcheck có thể báo unhealthy sau nhiều timeout.

Ghép `top` với health status, `logs`, network và phép thử endpoint/SQL thật.

## 8. Mã thoát và OOM: tránh kết luận sai

Exit code giúp xác định **process đã kết thúc theo cách nào**, nhưng không phải tất cả nguyên nhân được mã hóa trong một con số.

| Exit code / dấu hiệu | Cách đọc phổ biến | Việc cần xác minh |
| --- | --- | --- |
| `0` | Process thoát thành công | Có phải service dài hạn đã bị dừng ngoài ý muốn? |
| `1` hoặc số khác 0 | Ứng dụng/entrypoint báo lỗi | Log ứng dụng, config, dependency, traceback |
| `23` trong lab | Worker cố ý `SystemExit(23)` | Sự kiện `die` và `RestartCount` |
| `137` | Thường tương ứng process bị `SIGKILL` (128 + 9) | **Có `OOMKilled=true`/`oom` không? Hay do `docker kill`?** |
| `143` | Thường tương ứng `SIGTERM` (128 + 15) | App có signal handler thoát `0` thay vì 143 không? |
| `OOMKilled=true` | Docker ghi nhận OOM kill | Memory limit, cgroup/host events, `docker stats`, logs |
| `health_status: unhealthy` | Probe thất bại | Process có thể còn running; kiểm tra probe và HTTP |

**Không bao giờ tuyên bố “exit 137 chắc chắn do thiếu RAM”.** Một lệnh `docker compose kill app` dùng `SIGKILL` cũng có thể tạo `ExitCode=137` nhưng `OOMKilled=false`. Ngược lại, nếu `OOMKilled=true`, cần điều tra điều kiện bộ nhớ thực tế và phạm vi cgroup/Engine.

Không nên cố tình kích hoạt OOM trên host dùng chung chỉ để luyện bài. Lab chỉ dùng **SIGKILL có chủ đích trong project riêng** để thấy vì sao 137 không đủ chứng minh OOM.

## 9. Healthcheck không phải restart policy

Compose:

~~~yaml
services:
  app:
    image: example/app:1.0
    healthcheck:
      test: ["CMD", "some-probe"]
      interval: 5s
      retries: 3
    restart: unless-stopped
~~~

Hai cơ chế độc lập:

- **Healthcheck:** Docker chạy probe và cập nhật `starting`/`healthy`/`unhealthy`. Một container có thể `running` và `unhealthy` đồng thời.
- **Restart policy:** Docker Engine xem xét **process/container exit** theo chính sách `no`, `on-failure`, `always`, `unless-stopped`; nó **không tự restart chỉ vì chuyển thành unhealthy** ở Compose local thông thường.

`depends_on: {db: {condition: service_healthy}}` giúp điều phối lần khởi động của service phụ thuộc; nó **không** biến Compose thành một controller liên tục phát hiện dependency unhealthy rồi restart toàn ứng dụng.

### Một số restart policy cần biết

| Policy | Khi nào thường restart? | Điều cần chú ý |
| --- | --- | --- |
| `"no"` | Không tự restart sau exit | Dễ kiểm chứng exit state trong lab |
| `on-failure` | Khi process thoát mã khác 0 | Không restart process thoát mã 0 |
| `"on-failure:2"` | Giới hạn số lần thử restart do lỗi | Cú pháp policy có max retry; quan sát số lần start thực tế |
| `always` | Sau khi process kết thúc theo semantics Engine | Manual stop có quy tắc riêng; không phải health controller |
| `unless-stopped` | Giống always nhưng tôn trọng trạng thái đã được dừng có chủ đích qua restart daemon | Cần kiểm tra chi tiết chính sách Engine |

Docker Docs nêu restart policy chỉ bắt đầu được áp dụng sau khi container **khởi động thành công và chạy đủ lâu** (được mô tả ở mức khoảng **10 giây**). Vì vậy trong lab fault worker sẽ chạy hơn 10 giây rồi mới cố ý exit, tránh nhầm một process chưa từng start thành công với restart loop đã được monitor.

Không suy đoán số restart từ số dòng log khi nhiều lần thử bị ngắt; xác nhận `RestartCount` và các event thực tế.

## 10. Lab đầy đủ: API + Redis + fault worker

Bài lab tách **bốn hiện tượng**:

1. `app` chạy, healthy và dừng sạch khi nhận `SIGTERM`.
2. `app` còn running nhưng healthcheck trở thành **unhealthy**.
3. `app` bị `SIGKILL` có exit 137 nhưng **không phải OOM**.
4. `fault_worker` tự thoát code 23 và được Docker restart theo policy giới hạn.
5. `app` được **recreate** nên ID khác, dù vẫn dùng tên service `app`.

Các service:

- **`cache`**: Redis, healthcheck `PING`, named volume `redis_data` giữ dữ liệu AOF qua `down` thông thường.
- **`app`**: Python HTTP server với `/healthz`, `/readyz`, `/`; xử lý `SIGTERM` có kiểm soát; `restart: "no"` để quan sát trạng thái sau kill.
- **`fault_worker`**: Python process trong profile `fault`, chạy khoảng 11 giây rồi exit 23, `restart: "on-failure:2"`. Không dùng service này trong production.

Không có cổng Redis publish ra host; API chỉ publish `127.0.0.1:18343:8000` cho máy Docker host. **Không dùng credential hoặc dữ liệu production trong lab.**

### Bước 1: Chuẩn bị và kiểm tra quyền truy cập

Yêu cầu Docker Engine/Desktop đang chạy **Linux containers**, Docker Compose V2, có thể pull `python:3.12-alpine` và `redis:7-alpine`; host port TCP 18343 chưa bị chiếm.

Tạo thư mục:

~~~text
events-process-lab/
├── compose.yaml
└── app.py
~~~

Dùng một thư mục riêng, không chạy các lệnh kill/down trong project đang có dữ liệu quan trọng. Ví dụ có thể thực hiện trên Linux/macOS/WSL; khi dùng PowerShell, lưu ý cú pháp biến shell và quoting khác.

### Bước 2: Tạo Python API `app.py`

~~~python
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UNHEALTHY_FLAG = Path("/tmp/force-unhealthy")


def redis_ready():
    try:
        with socket.create_connection(("cache", 6379), timeout=2) as connection:
            connection.settimeout(2)
            connection.sendall(b"*1\r\n$4\r\nPING\r\n")
            reply = connection.recv(64)
        return reply.startswith(b"+PONG")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Không in cookie, header, token hoặc toàn bộ request body.
        pass

    def send_text(self, status, body):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/healthz":
            if UNHEALTHY_FLAG.exists():
                self.send_text(503, "forced-unhealthy\n")
            else:
                self.send_text(200, "alive\n")
            return

        if self.path == "/readyz":
            if redis_ready():
                self.send_text(200, "ready\n")
            else:
                self.send_text(503, "cache-unavailable\n")
            return

        if self.path == "/":
            self.send_text(
                200,
                f"app-running pid={os.getpid()}\n"
                f"cache-ready={redis_ready()}\n"
            )
            return

        self.send_text(404, "not-found\n")


server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)


def handle_term(signum, frame):
    print("app: SIGTERM received", flush=True)
    # shutdown() phải được gọi từ thread khác serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, handle_term)
print(f"app: started pid={os.getpid()}", flush=True)
server.serve_forever(poll_interval=0.2)
server.server_close()
print("app: gracefully stopped", flush=True)
~~~

Điều gì được thiết kế có chủ đích?

- Python là process chính của container nhờ command dạng array `["python","-u","/opt/demo/app.py"]`.
- `/healthz` độc lập Redis và chỉ trả 503 khi có file cờ `/tmp/force-unhealthy`.
- `/readyz` thử Redis qua Docker network và trả 503 nếu cache không đáp ứng.
- Khi nhận `SIGTERM`, ứng dụng ghi log, yêu cầu HTTP server shutdown rồi thoát bình thường.
- Khi nhận `SIGKILL`, code **không thể xử lý** signal để ghi dòng shutdown; thường thấy exit 137.
- Không dùng process manager, không ghi secret và không lưu dữ liệu nghiệp vụ vào container filesystem.

**Giới hạn:** Đây là server demo, không có authentication/TLS/rate limiting, không phải ứng dụng phục vụ Internet. Health probe `/healthz` rất nhẹ; API `/readyz` mới kiểm tra Redis.

### Bước 3: Tạo `compose.yaml`

~~~yaml
name: events-process-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    restart: "no"

  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/demo/app.py"]
    volumes:
      - ./app.py:/opt/demo/app.py:ro
    ports:
      - "127.0.0.1:18343:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 2
      start_period: 5s
    restart: "no"
    stop_grace_period: 10s

  fault_worker:
    image: python:3.12-alpine
    profiles: [fault]
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time

        print("fault_worker: start pid=" + str(os.getpid()), flush=True)
        time.sleep(11)
        print("fault_worker: intentional exit 23", flush=True)
        raise SystemExit(23)
    restart: "on-failure:2"

volumes:
  redis_data:
~~~

Lưu ý:

- `cache` và `app` không có profile, luôn nằm trong mô hình mặc định.
- `fault_worker` chỉ được chọn khi bật profile `fault` hoặc target trực tiếp.
- `restart: "no"` giúp `app` giữ trạng thái exited khi bị `SIGKILL`, không tự hồi sinh và xóa dấu vết quan sát tức thời.
- `fault_worker` cố tình exit code 23 **sau 11 giây**, đủ để mô phỏng failure sau một lần start ổn định.
- `redis_data` là named volume; **không dùng `down --volumes` nếu muốn giữ Redis data**.
- Sự kiện `health_status` có thể xuất hiện sau một số probe chứ không phải ngay khi `start`.

### Bước 4: Validate model trước khi thử sự kiện

Trong thư mục lab:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

Kỳ vọng: `app`, `cache` là core; có profile `fault`; healthcheck hai service, app stop grace period 10 giây, port loopback 18343 và `fault_worker.restart` là `on-failure:2`.

**Đừng dùng `docker compose --profile fault up -d` ở bước này** nếu chưa chuẩn bị quan sát restart loop cố ý. Lệnh `config` chỉ kiểm tra cấu hình và không tạo container.

### Bước 5: Mở hai terminal để lưu timeline bằng mắt

**Terminal A**, trong đúng thư mục:

~~~bash
docker compose events --json
~~~

Để xem event từ Docker Engine thay vì chỉ project, có thể dùng **một terminal quan sát thay thế**:

~~~bash
docker events \
  --filter type=container \
  --filter label=com.docker.compose.project=events-process-lab
~~~

**Terminal B** dùng để thực hiện các thao tác trong những bước tiếp theo. Ghi lại thời điểm bạn bắt đầu mỗi tình huống. Nếu muốn lưu timeline lâu dài cho lab, có thể redirect stream vào một file ở thư mục lab riêng, nhưng chú ý quyền truy cập và retention; không lưu logs chứa secret thật.

Nếu không thể mở hai terminal, sau thao tác thử:

~~~bash
docker compose events --since 10m --json
~~~

Kết quả retrospective phụ thuộc lịch sử event còn được Engine giữ và phiên bản Compose; ưu tiên stream chạy sẵn để tránh bỏ lỡ.

### Bước 6: Khởi tạo app và cache; xem chuỗi create/start/health

**Terminal B:**

~~~bash
docker compose up -d
docker compose ps --all
docker compose top app cache
docker compose logs --timestamps --tail=30 app cache
~~~

Trên Docker host:

~~~bash
curl -i http://127.0.0.1:18343/healthz
curl -i http://127.0.0.1:18343/readyz
curl -i http://127.0.0.1:18343/
~~~

Khi cache ready, kỳ vọng HTTP 200 với `alive`, `ready`, và body `app-running pid=1` (PID có thể khác nếu cách chạy thay đổi).

Trong event stream, thường có những sự kiện:

~~~text
cache: create → start → health_status: healthy
app:   create → start → health_status: healthy
~~~

Đây là **sơ đồ kỳ vọng**, không phải cam kết thứ tự event giữa hai container: Compose có thể tạo object song song, và health event phát sinh bất đồng bộ. Redis healthy là điều kiện để Compose start app nhờ `depends_on`, nhưng event `create` của app có thể xuất hiện trước lúc cache healthy tùy quy trình tạo container.

### Bước 7: Xem PID 1, process tree và metadata

~~~bash
docker compose top app cache
docker compose ps -q app
~~~

Trên shell POSIX:

~~~bash
CID="$(docker compose ps -q app)"
docker inspect --format 'id={{.Id}} status={{.State.Status}} pid={{.State.Pid}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$CID"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CID"
~~~

Đối chiếu process bên trong container:

~~~bash
docker compose exec app sh -c 'tr "\000" " " </proc/1/cmdline; echo'
docker compose exec app sh -c 'grep -E "^(Name|Pid|PPid|Threads|State):" /proc/1/status'
~~~

Cần phân biệt:

- `.State.Pid` và `docker compose top` có thể hiển thị PID theo host.
- `/proc/1/status` nhìn từ PID namespace của container có thể cho PID 1.
- `.State.StartedAt` là thời điểm process container gần nhất được khởi chạy; `.Created` là thời điểm object được tạo.
- Health state được tính từ probe chạy theo interval, không phải từ PID.

Ghi lại `CID` để so sánh với bước restart và recreate.

### Bước 8: Dừng có chủ đích bằng `SIGTERM`

~~~bash
docker compose stop app
docker compose ps --all
docker compose logs --timestamps --tail=20 app
~~~

Với Python signal handler trong lab, ứng dụng dự kiến ghi:

~~~text
app: SIGTERM received
app: gracefully stopped
~~~

và process thoát **exit code 0**. Trên event stream có thể thấy `kill(signal=15)`, `die(exitCode=0)`, `stop`. Dòng event/thuộc tính có thể khác theo Engine.

Kiểm tra inspect:

~~~bash
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} finished={{.State.FinishedAt}}' "$CID"
~~~

**Bài học:** Docker có thể đã gửi `SIGTERM`, nhưng exit code vẫn là `0` vì ứng dụng **chủ động xử lý tín hiệu và thoát sạch**. Không phải mọi thao tác stop đều dẫn đến exit 143.

### Bước 9: Start lại và chứng minh **ID giữ nguyên**

~~~bash
docker compose start app
docker compose ps --all
docker compose ps -q app
~~~

So sánh ID mới in ra với `CID` đã lưu: nó **phải là cùng container object** nếu bạn không `down`, xóa hoặc recreate container ở giữa.

~~~bash
docker inspect --format 'created={{.Created}} started={{.State.StartedAt}} pid={{.State.Pid}}' "$CID"
~~~

`.Created` giữ nguyên, `.State.StartedAt` và PID process có thể thay đổi. Sự kiện `start` mới xuất hiện mà không cần một `create` mới.

**Phân biệt:** `docker compose restart app` cũng dừng rồi start lại service container, nhưng **không áp các thay đổi YAML**. Dùng:

~~~bash
docker compose restart app
docker compose ps --all
~~~

và đọc event/log/inspect để đối chiếu thêm một vòng restart cùng object.

### Bước 10: Làm healthcheck thất bại nhưng giữ process running

Service `app` đọc một cờ thử nghiệm trong `/tmp`. Khi đang chạy:

~~~bash
docker compose exec app sh -c 'touch /tmp/force-unhealthy'
docker compose ps --all
~~~

Đợi đủ chu kỳ `interval: 4s` và `retries: 2`, sau đó kiểm tra:

~~~bash
docker compose ps --all
docker compose top app
docker compose logs --timestamps --tail=20 app
~~~

Kỳ vọng:

- `app` vẫn có **process Python đang chạy**.
- `/healthz` trả HTTP 503.
- Docker health state chuyển sang **`unhealthy`** và có thể phát sinh `health_status: unhealthy`.
- `restart: "no"` và kể cả nhiều restart policy thông thường **không tự restart** container chỉ vì healthcheck unhealthy.

Trên Docker host:

~~~bash
curl -i http://127.0.0.1:18343/healthz
curl -i http://127.0.0.1:18343/
~~~

`GET /` vẫn trả HTTP 200 do code demo, chứng minh **healthcheck là một nhận định của probe**, không phải công tắc tự tắt process.

Với ID đang có:

~~~bash
CID="$(docker compose ps -q app)"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CID"
docker inspect --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}' "$CID"
~~~

Health logs có thể cho thấy Python `urllib` nhận HTTP 503 và probe exit non-zero. Không đưa token/password thật vào healthcheck command hoặc response vì output có thể đi vào `inspect`.

**Khôi phục:**

~~~bash
docker compose exec app sh -c 'rm /tmp/force-unhealthy'
docker compose ps --all
~~~

Sau các probe tiếp theo, health chuyển lại `healthy` mà không cần restart/recreate. Theo dõi event và xác minh:

~~~bash
curl -i http://127.0.0.1:18343/healthz
docker compose ps --all
~~~

Đây là minh họa **health transition cùng container ID và process còn sống**.

### Bước 11: Dependency không sẵn sàng khác container app đã chết

Dừng riêng Redis:

~~~bash
docker compose stop cache
docker compose ps --all
~~~

Trên Docker host:

~~~bash
curl -i http://127.0.0.1:18343/healthz
curl -i http://127.0.0.1:18343/readyz
~~~

Kỳ vọng:

- `/healthz` vẫn HTTP 200: Python API đang sống.
- `/readyz` HTTP 503: Redis không trả `PING`.
- Healthcheck của app trong lab **chỉ gọi `/healthz`**, nên `app` có thể vẫn `healthy` dù mất dependency nghiệp vụ.

Khởi động lại cache:

~~~bash
docker compose start cache
docker compose ps --all
curl -i http://127.0.0.1:18343/readyz
~~~

Khi Redis healthy trở lại, `/readyz` chuyển về 200. Không kết luận “DNS đã hỏng” chỉ từ `readyz` 503; kiểm tra cache state, network và event timeline.

### Bước 12: Dùng `SIGKILL` có chủ đích — **không phải OOM**

**Chỉ trên lab riêng**, sau khi app đã healthy:

~~~bash
docker compose kill app
docker compose ps --all
~~~

`docker compose kill` mặc định gửi `SIGKILL`. Python signal handler **không được thực thi** cho signal này, nên log thường thiếu dòng `app: gracefully stopped`.

Lấy container ID đã có (vì `ps -q` có thể chỉ lấy container running theo ngữ cảnh, nên dùng ID `CID` đã lưu):

~~~bash
docker inspect --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} finished={{.State.FinishedAt}}' "$CID"
~~~

Kỳ vọng trong lab:

~~~text
exit=137 oom=false finished=...
~~~

Exit code 137 tương ứng process bị kill bằng `SIGKILL`, **không phải bằng chứng OOM**. Để xác minh đây là thao tác có chủ đích, đối chiếu event `kill` với signal 9 và thời điểm lệnh được gọi.

Khôi phục:

~~~bash
docker compose start app
docker compose ps --all
~~~

**Không thực hiện `docker compose kill` trên service đang xử lý giao dịch hoặc có dữ liệu chưa flush**; `SIGKILL` không cho process chạy cleanup thông thường.

### Bước 13: Recreate và nhận diện **container ID mới**

Ghi lại ID trước:

~~~bash
BEFORE="$(docker compose ps -q app)"
printf 'before=%s\n' "$BEFORE"
~~~

Tạo lại **chỉ app**, không cần tạo lại Redis:

~~~bash
docker compose up -d --no-deps --force-recreate app
~~~

Đọc ID mới:

~~~bash
AFTER="$(docker compose ps -q app)"
printf 'after=%s\n' "$AFTER"
docker compose ps --all
~~~

Kỳ vọng `BEFORE` và `AFTER` **khác nhau**. Trong event stream có thể thấy các bước dừng/xóa container cũ cùng `create`/`start` ID mới. Không buộc thứ tự mọi event giống nhau giữa các bản Compose.

So sánh:

~~~bash
docker inspect --format 'new-id={{.Id}} created={{.Created}} started={{.State.StartedAt}}' "$AFTER"
~~~

**Bẫy hậu kiểm:** Sau khi `destroy`, `docker inspect "$BEFORE"` có thể báo “No such object”, vì container cũ không còn. Nếu cần metadata cũ, phải **thu thập trước khi recreate** hoặc có hệ thống ghi nhận sự kiện và container lifecycle độc lập.

Named volume Redis vẫn được giữ vì bạn chỉ recreate app. Không suy ra `destroy` container đồng nghĩa xóa volume.

### Bước 14: Cố ý tạo process lỗi và quan sát restart policy

Bật profile `fault` và chạy riêng fault worker:

~~~bash
docker compose --profile fault up -d fault_worker
docker compose --profile fault ps --all
docker compose --profile fault logs --timestamps --tail=30 fault_worker
~~~

Worker:

1. In `fault_worker: start pid=...`.
2. Chạy khoảng 11 giây.
3. In `intentional exit 23`.
4. Thoát với mã 23.
5. Docker Engine áp dụng `restart: "on-failure:2"`, có thể khởi động lại theo số lần retry được cấu hình.

Để thấy đầy đủ, theo dõi **Terminal A** ngay từ trước bước này hoặc dùng:

~~~bash
docker compose --profile fault events --json
~~~

ở terminal riêng và lặp lại tình huống khi có thể reset container fault trong lab.

Kiểm tra trạng thái sau các lần chạy:

~~~bash
docker compose --profile fault ps --all
docker compose --profile fault logs --timestamps --tail=50 fault_worker
docker compose --profile fault ps -q --all fault_worker
~~~

Trên POSIX shell, lấy ID (từ `ps --all -q` khi container đã exited):

~~~bash
FAULT_CID="$(docker compose --profile fault ps --all -q fault_worker)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$FAULT_CID"
~~~

Kỳ vọng với container được tạo mới và policy được Engine áp dụng: những lần `die(exitCode=23)` đan xen với `restart`/`start`; số lần retry bị giới hạn. Nếu chưa thấy đủ, worker có thể **vẫn ở giai đoạn chờ 11 giây** hoặc retry chưa hoàn tất; kiểm tra log/event ở thời điểm hiện tại.

**Không đọc `RestartCount` một mình rồi suy ra toàn bộ nguyên nhân**: cần ghép `die` exit code và log ứng dụng. Nếu Docker Engine/runtime áp dụng chính sách khác hoặc container không chạy đủ lâu để policy được monitor, kết quả có thể khác dự kiến.

### Bước 15: Gắn các mảnh bằng chứng vào một timeline

Ví dụ cách ghi nhận hậu kiểm (giá trị thời gian và ID chỉ minh họa):

| Thời điểm tương đối | Service / container ID | Event hoặc snapshot | Diễn giải có kiểm chứng |
| --- | --- | --- | --- |
| T+0 | cache / ID-A | `create` và `start` | Redis container được tạo/start |
| T+5s | cache / ID-A | `health_status: healthy` | Probe Redis đạt |
| T+6s | app / ID-B | `start` | Python app được chạy |
| T+10s | app / ID-B | `health_status: healthy` | HTTP health probe đạt |
| T+20s | app / ID-B | `kill signal=15`, `die exit=0` | Lệnh stop; app có SIGTERM handler |
| T+25s | app / ID-B | `start` với cùng ID | Start lại, **không recreate** |
| T+35s | app / ID-B | `health_status: unhealthy` | Cờ thử nghiệm khiến probe 503, process vẫn sống |
| T+50s | app / ID-B | `health_status: healthy` | Gỡ cờ, không restart |
| T+60s | app / ID-B | `kill signal=9`, `die exit=137` | `docker compose kill`, `OOMKilled=false` |
| T+70s | app / ID-C | `create`, `start` | Force-recreate tạo ID mới |
| T+80s | fault_worker / ID-D | `die exit=23`, `restart` | Ứng dụng thoát lỗi, Engine thử restart |

**Không coi bảng này là event log thực tế.** Nó minh họa phương pháp ghép: **thời điểm + project/service + container ID + action + trạng thái + chứng cứ từ process/log**.

### Bước 16: Dọn đúng profile và bảo vệ volume

Khi đã quan sát xong, dừng stream Terminal A bằng **Ctrl+C**, rồi trong Terminal B:

~~~bash
docker compose --profile fault down
~~~

Dùng profile `fault` khi dọn để phạm vi thao tác bao gồm cả worker đã được tạo. **Named volume `redis_data` được giữ theo mặc định.**

Chỉ khi xác định rõ dữ liệu Redis lab có thể xóa:

~~~bash
docker compose --profile fault down --volumes
~~~

`--volumes` có thể xóa Redis named volume và dữ liệu đã lưu. Không dùng nó để sửa lỗi event, process hoặc health. Sau khi `down`, những container đã bị xóa sẽ không còn trong `docker compose top`/`inspect` của project; muốn giữ timeline phải lưu chứng cứ **trước đó**.

## 11. Kịch bản chẩn đoán có hệ thống

### Kịch bản A: “Container tự biến mất rồi quay lại”

Các giả thuyết chính:

- Process exit non-zero, restart policy tự chạy lại.
- Người vận hành hoặc automation gọi `docker compose restart`.
- `docker compose up` mới phát hiện cấu hình thay đổi rồi recreate.
- Docker Engine hoặc host được restart.
- Một scheduler/orchestrator ngoài Compose đang quản lý container.

Thứ tự kiểm tra:

~~~bash
docker compose ps --all
docker compose events --since 10m --json
docker compose logs --timestamps --since 10m --tail=100 app
docker compose ps -q app
~~~

Nếu ID vẫn giống trước và `RestartCount` tăng, nghiêng về **restart process trong cùng container**. Nếu container ID thay và có `destroy/create`, nghiêng về **recreate**. Cần kiểm tra hành động deploy, config change và Docker host events để biết tác nhân thực sự.

**Đừng khẳng định “Docker tự restart” chỉ vì thấy một event `start`.** Lệnh `docker compose start` của người vận hành cũng tạo event start.

### Kịch bản B: “Container running nhưng không nhận traffic”

Đối chiếu:

1. `docker compose ps --all`: running, healthy hay unhealthy?
2. `docker compose top`: process chính nào đang chạy?
3. `docker inspect .State.Health.Log`: probe đang fail ở đâu?
4. `docker compose logs --timestamps`: app có bind port, lỗi config, exception?
5. Truy cập trong container qua `localhost:<container-port>`, rồi qua service name từ container khác.
6. `docker compose config`: `ports`, `networks`, `depends_on` và hostname có đúng?

**Healthcheck có thể chỉ đo `/healthz`**, còn endpoint `/readyz` phụ thuộc database/cache. Cần phân biệt liveness với readiness.

### Kịch bản C: “Exit 137, có phải thiếu RAM?”

Không vội tăng memory limit. Làm theo thứ tự:

~~~bash
docker compose ps --all
docker compose logs --timestamps --tail=100 app
~~~

Với container ID vẫn còn:

~~~bash
docker inspect --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' <CONTAINER_ID>
~~~

Sau đó tìm event `oom`/signal liên quan và xem metrics/host logs/cgroup. Nếu có `OOMKilled=true`, ưu tiên kiểm tra cgroup memory limit, memory peaks, memory leak, process count, kernel events và các container khác. Nếu `OOMKilled=false` và có event `kill signal=9` do thao tác admin, **không** gọi đó là OOM.

Lỗi 137 có thể có nhiều bối cảnh; Docker events chỉ là một trong các nguồn chứng cứ.

### Kịch bản D: “Health chuyển unhealthy nhưng container không restart”

Đó có thể là **hành vi bình thường**. Docker Compose local không có một health controller mặc định để restart mọi container unhealthy. Xác định:

- Healthcheck command có quá nặng/timeout?
- Probe có được chạy trong container với binary/cổng đúng?
- HTTP 503 là lỗi dependency, hay lỗi chính process?
- Restart policy hiện tại là gì?
- Ứng dụng có cần một cơ chế tự hồi phục bên ngoài Compose hay không?

Đừng bật `restart: always` rồi kỳ vọng mọi health failure tự được chữa. Một container process vẫn running thường không bị Engine restart chỉ vì health state.

### Kịch bản E: “PID đổi nhưng ID không đổi”

Điều đó phù hợp với restart hoặc stop/start cùng container object. Xem:

~~~bash
docker inspect --format 'id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restarts={{.RestartCount}}' <CONTAINER_ID>
~~~

Ghép `start`/`die` theo thời điểm. `RestartCount` hữu ích khi Engine tự retry; không coi mọi PID đổi đều tăng trường này theo cùng quy tắc.

### Kịch bản F: “Lệnh ps không thấy container cũ”

Có thể vì:

- `docker compose ps` mặc định không hiện container đã dừng; thử `--all`.
- Container đã bị `down`, `rm` hoặc `force-recreate`.
- CLI đang dùng **project name** hoặc Docker context khác.
- Profile hoặc danh sách `-f` khác khiến bạn đang xem không đúng project.
- Một process hoặc automation đã xóa container.

Trước khi kết luận:

~~~bash
docker context show
docker compose ls --all
docker compose ps --all
docker ps -a --filter label=com.docker.compose.project=events-process-lab
~~~

Nếu container thật sự đã `destroy`, metadata inspect cũ không còn; tìm log/event đã được lưu trước hoặc hệ thống quan sát ngoài Docker.

## 12. Cách thu thập chứng cứ có thể tái tạo

Một báo cáo sự cố nên ghi ít nhất:

| Loại chứng cứ | Điều cần ghi |
| --- | --- |
| Môi trường | Docker context/host, Compose version, Engine version, project name |
| Mô hình | Danh sách `-f`, `--profile`, image/tag/digest, restart policy, healthcheck |
| Container identity | Service, container ID, image ID, replica index nếu có |
| Thời gian | UTC/RFC3339 khi có thể, thời điểm deploy/stop/restart, timezone |
| Event timeline | Action/type/ID/attributes cần thiết theo thứ tự |
| Trạng thái | `Status`, `ExitCode`, `OOMKilled`, `RestartCount`, `StartedAt`, `FinishedAt` |
| Process | PID chính, command, UID, các child processes, trạng thái thread |
| Logs | Một cửa sổ thời gian trước/trong/sau sự cố, đã loại secrets |
| Health | Probe command, interval/timeout/retries, status và output gần đây |
| Tài nguyên | RAM/CPU/PIDs, memory limit, volume usage, OOM/cgroup events |
| Tác động | Endpoint/DB/job nào lỗi, dữ liệu có mất hay không |
| Hành động | Lệnh của người vận hành hoặc automation có thể tạo sự kiện |
| Giả thuyết | Mỗi nhận định có chứng cứ; điều gì vẫn chưa xác minh |

### 12.1. Dùng timestamp phù hợp

Ví dụ thu hẹp cửa sổ log:

~~~bash
docker compose logs --timestamps --since 15m --tail=200 app cache
~~~

Engine events:

~~~bash
docker events --since 15m \
  --filter type=container \
  --filter label=com.docker.compose.project=events-process-lab
~~~

**Cảnh báo về clock:** log ứng dụng, Engine events, API client và công cụ giám sát có thể dùng timezone khác nhau. Một vài giây sai lệch đủ khiến bạn nhầm rằng app lỗi trước khi Redis bị dừng. Chuẩn hóa timestamp, đừng suy nguyên nhân chỉ từ thứ tự các dòng hiển thị khi có nhiều nguồn bất đồng bộ.

### 12.2. Đừng làm mất chứng cứ bằng thao tác “sửa nhanh”

Khi sự cố xảy ra:

- **Đừng lập tức `down`** nếu chưa lấy `ps --all`, `inspect` và log cần thiết; `down` xóa container object.
- **Đừng `down --volumes`** để chữa lỗi process; có thể phá database.
- **Đừng `docker system prune`** trên Engine dùng chung khi đang điều tra.
- **Đừng restart nhiều lần** chỉ để “thấy chạy”, vì làm thay đổi `StartedAt` và timeline.
- **Đừng in toàn bộ `docker inspect`** ra chat công khai nếu env/secrets nhạy cảm.
- **Đừng bỏ qua nhiều replica**: một service `api` có thể có container 1 healthy và container 2 unhealthy.

Khi hệ thống cần khôi phục khẩn cấp, ưu tiên an toàn dịch vụ nhưng vẫn nên thu thập snapshot tối thiểu có thể trước khi thao tác phá hủy; nếu không kịp, ghi rõ lỗ hổng bằng chứng trong báo cáo.

## 13. Quan sát nhiều replica và tiến trình con

Một Compose service `worker` có thể được scale:

~~~bash
docker compose up -d --scale worker=3
docker compose ps --all worker
docker compose top worker
docker compose logs --timestamps --tail=100 worker
~~~

Các replica dùng **cùng service name** nhưng có container ID/PID riêng. Sự kiện từ replica số 2 không nhất thiết ảnh hưởng replica số 1.

Nếu CLI hỗ trợ, dùng:

~~~bash
docker compose logs --index 2 --timestamps --tail=50 worker
docker compose exec --index 2 worker sh
~~~

**Không đưa `container_name` cố định** vào service cần scale >1, vì Docker Compose không cho scale quá một container khi khai báo tên container duy nhất.

Tại sao cần thêm process view?

- Một container có thể có shell wrapper PID 1 và một app child; nếu shell không forward signal, app không nhận SIGTERM.
- Một worker có thể tạo child process rồi child chết, nhưng PID 1 vẫn running, container không có event `die`.
- Một server dùng nhiều threads, `top`/process list không luôn biểu diễn từng thread riêng.
- Một tiến trình zombie có thể tồn tại nếu PID 1 không reap child; cân nhắc `init: true` và sửa process management.
- Với resource limit `pids_limit`, chạm giới hạn có thể làm app không tạo được process/thread dù PID 1 vẫn còn.

**Kết luận thực hành:** Event container thường theo vòng đời **PID 1/container object**, còn lỗi của một child process có thể chỉ xuất hiện ở application logs hoặc process metrics. Không phải mọi lỗi ứng dụng đều sinh event `die`.

## 14. Automation và giới hạn bảo mật

Khi dùng `events` để tự động hóa:

- **Filter sớm** theo project/service và object type để giảm noise.
- **Xử lý stream như dữ liệu có thể thiếu**, không phải nhật ký giao dịch exactly-once.
- Nếu client/collector mất kết nối, có cơ chế resync bằng `ps`/`inspect` và theo dõi event gap.
- Dùng container ID làm correlation key; không dựa vào tên tạm được tái sử dụng.
- Không tự restart/xóa mọi container khi gặp `unhealthy` mà chưa xét loại workload và ảnh hưởng dữ liệu.
- Giới hạn quyền truy cập Docker socket/Engine API của collector; tài khoản có thể điều khiển daemon là quyền nhạy cảm.
- Đặt retention phù hợp và redaction cho logs, labels, command, env, mount paths.
- Cảnh báo phân biệt `OOMKilled`, `health_status: unhealthy`, `die` và `recreate`, không gom thành cùng một “container down” không rõ nguồn.
- Thu thập metrics dài hạn để điều tra peak memory/CPU; `docker stats --no-stream` chỉ là ảnh chụp tức thời.

Các lệnh thường dùng:

~~~bash
# Snapshot resource, không phải lịch sử metrics dài hạn.
docker stats --no-stream

# Xem logs có thời gian và giới hạn số dòng.
docker compose logs --timestamps --since 10m --tail=100

# Xem event cấp Engine sau khi lọc.
docker events --since 10m --filter type=container

# Xem trạng thái hiện tại theo service.
docker compose ps --all --format json

# Xem tiến trình hiện tại.
docker compose top
~~~

## 15. Bảng chẩn đoán nhanh

| Triệu chứng | Có thể là gì? | Bằng chứng nên lấy |
| --- | --- | --- |
| `ps` không thấy service | Container đã stopped hoặc removed | `ps --all`, `docker ps -a`, events `stop/destroy` |
| `running` nhưng client lỗi | Process sống nhưng app/network/dependency chưa sẵn sàng | `top`, logs, health, `readyz`, DNS |
| `unhealthy` nhưng PID vẫn có | Healthcheck thất bại, process vẫn chạy | `State.Health.Log`, `top`, endpoint probe |
| `die exit=0` | Process thoát sạch, có thể stop có chủ đích | `kill signal=15`, log SIGTERM, hành động vận hành |
| `die exit=23` ở fault worker | Ứng dụng cố ý báo lỗi | Worker log, policy `on-failure`, restart events |
| `die exit=137` | SIGKILL hoặc OOM trong một số trường hợp | `OOMKilled`, `oom`, signal event, kernel/host metrics |
| `restart` nhưng ID không đổi | Engine restart process trong cùng container | `RestartCount`, `StartedAt`, event timeline |
| ID mới xuất hiện sau deploy | Container được recreate | `destroy/create`, config/image change, deployment log |
| `docker compose restart` không áp env mới | Restart không recreate theo config mới | `docker compose config`, `up -d` đúng cấu hình |
| Child process chết nhưng service vẫn running | PID 1 vẫn còn sống | `top`, logs, process supervisor, app metrics |
| API readyz lỗi khi cache stopped | Dependency không ready | `ps cache`, Redis `PING`, network và logs |
| Healthcheck không có event | Service không có probe, stream bắt đầu muộn hoặc lịch sử không đủ | `config`, `inspect .State.Health`, kiểm tra observer |
| `events` stream trống | Sai project/context, chưa có event mới, profile khác | `docker context show`, `compose ps`, đúng `-p`/`-f` |
| `docker events --since 24h` thiếu dữ liệu | Engine event retention/historical buffer giới hạn | Collector dài hạn, log/metrics tập trung |
| `top` PID không khớp `/proc/1` | PID namespace và host PID khác nhau | `inspect .State.Pid`, container `/proc/1/status` |
| Lệnh `inspect` báo No such object | Container đã bị remove/recreate | Event archive/previous ID, thu thập trước `down` |
| `RestartCount` không tăng như đoán | Manual start/recreate khác automatic restart | Phân biệt ID, policy, event `restart/start` |
| OOMKilled=false nhưng app đã exit 137 | Có thể SIGKILL từ operator/automation | `docker compose kill` event, signal 9 và audit actions |
| Dữ liệu Redis còn sau recreate app | Redis volume/service tách biệt | `docker compose config --volumes`, Redis GET, mounts |
| Lệnh `down --volumes` làm mất database | Named volumes bị xóa | Backup/restore, tránh cleanup phá hủy |
| Log thiếu dòng shutdown | SIGKILL, shell không forward signal hoặc buffer chưa flush | PID 1, exec form, signal event, `stop_grace_period` |
| Nhiều API replicas có kết quả khác | Container/process/health không đồng nhất | `ps --all`, `logs --index`, `top`, từng container ID |

## 16. Checklist thao tác tại hiện trường

1. **Xác định đúng Docker context và project name**, nhất là khi có nhiều stack trên cùng Engine.
2. **Ghi thời điểm bắt đầu điều tra** và timezone; đồng bộ log/event theo cùng cửa sổ thời gian.
3. **Dùng `docker compose ps --all`** trước khi thay đổi container.
4. **Ghi container ID và image** cho từng service/replica liên quan.
5. **Dùng `events` và `docker events` có filter**, không trộn noise của project khác.
6. **Đọc `inspect State`**: Status, Running, ExitCode, OOMKilled, StartedAt, FinishedAt, RestartCount.
7. **Đọc Health.Status và Health.Log** nếu có probe; phân biệt liveness/readiness.
8. **Dùng `top`/`/proc`** để thấy PID 1, process tree và khả năng signal forwarding.
9. **Đọc logs có timestamps**, kiểm tra phần trước và sau sự kiện `die`/health transition.
10. **Không suy 137 = OOM**, cũng không suy running = ready.
11. **Phân biệt stop/start, restart và recreate** qua container ID và event sequence.
12. **Xác minh restart policy** và tránh nhầm nó với cơ chế tự khôi phục unhealthy.
13. **Kiểm tra dependency** theo service DNS, network và healthcheck thay vì chỉ host published port.
14. **Không làm mất bằng chứng** bằng `down`/`prune` trước khi thu thập.
15. **Không in secrets** từ environment/inspect/healthcheck outputs lên log công khai.
16. **Giữ named volumes** khi khôi phục service; chỉ `down --volumes` khi được phép xóa dữ liệu.
17. **Tách kiểm thử runtime khỏi model validation**: `config --quiet` không tạo event hoặc đảm bảo process chạy.
18. **Viết báo cáo theo chứng cứ**, nêu rõ giả thuyết nào đã xác nhận và chỗ nào còn thiếu event lịch sử.

## 17. Tự kiểm tra kiến thức

**Câu 1.** `docker compose events` và `docker events` khác nhau chủ yếu ở đâu?  
**Đáp án:** Compose events tập trung vào container thuộc project Compose; Docker events lấy sự kiện toàn Engine và có thể lọc theo object type/label.

**Câu 2.** `docker compose events --json` in một JSON array hay nhiều JSON object theo dòng?  
**Đáp án:** Nhiều JSON object, mỗi dòng một event (JSON Lines).

**Câu 3.** Vì sao nên chạy stream sự kiện trước khi khởi động hoặc dừng service?  
**Đáp án:** Để nhận thay đổi theo thời gian thực; lịch sử events phía Engine có giới hạn và không phải kho audit bền vững.

**Câu 4.** `docker compose ps` không thấy fault worker đã exit; dùng cờ gì?  
**Đáp án:** `--all` hoặc `-a` để gồm container stopped/exited.

**Câu 5.** `docker compose top` giúp xác minh điều gì?  
**Đáp án:** Những process còn đang chạy, PID/PPID/command tại thời điểm kiểm tra; không cho biết đầy đủ lịch sử process trước đó.

**Câu 6.** PID trong `docker compose top` và PID 1 trong container khác nhau có nhất thiết là lỗi không?  
**Đáp án:** Không. PID namespaces có thể khiến PID nhìn từ host khác PID trong container.

**Câu 7.** Container `running` và `unhealthy` cùng lúc có hợp lệ không?  
**Đáp án:** Có. Healthcheck thất bại không làm PID 1 tự biến mất.

**Câu 8.** Khi `app` trở lại `healthy` sau khi xóa cờ thử nghiệm, Docker có bắt buộc recreate container không?  
**Đáp án:** Không. Health status có thể đổi ngay trên cùng container và process.

**Câu 9.** Sự kiện `die` có đủ chứng minh OOM không?  
**Đáp án:** Không. Cần xem exit code, `OOMKilled`, event `oom`, resource metrics và log.

**Câu 10.** Exit 137 có thể do thao tác nào khác OOM?  
**Đáp án:** `SIGKILL` từ `docker compose kill`/operator/automation; cần kiểm tra event signal và `OOMKilled`.

**Câu 11.** Tại sao `docker compose stop app` trong lab có thể exit code 0 thay vì 143?  
**Đáp án:** Python app xử lý `SIGTERM`, shutdown sạch và tự thoát 0.

**Câu 12.** `docker compose start app` sau `stop` có tạo container ID mới không?  
**Đáp án:** Không, nếu container object vẫn còn; nó start process trong cùng ID.

**Câu 13.** Thao tác nào của lab chủ đích tạo container ID mới?  
**Đáp án:** `docker compose up -d --no-deps --force-recreate app`.

**Câu 14.** Vì sao `docker inspect` trên ID cũ có thể lỗi sau force-recreate?  
**Đáp án:** Container object cũ đã bị xóa; phải thu thập trước hoặc dựa vào event archive.

**Câu 15.** `restart: on-failure` có tự restart khi container `unhealthy` nhưng PID 1 vẫn sống không?  
**Đáp án:** Thông thường không. Restart policy dựa vào process/container exit, khác health status.

**Câu 16.** `restart: "on-failure:2"` dùng trong lab fault worker để làm gì?  
**Đáp án:** Giới hạn số lần Engine thử restart sau lỗi khác 0; worker cố ý exit 23 để quan sát.

**Câu 17.** `docker compose restart` có áp dụng cấu hình environment/mount mới sau khi sửa YAML không?  
**Đáp án:** Không. Cần `docker compose up` đúng model để recreate khi cần.

**Câu 18.** `/healthz` 200 nhưng `/readyz` 503 sau khi stop Redis có mâu thuẫn không?  
**Đáp án:** Không. Liveness của app có thể tốt trong khi dependency Redis không sẵn sàng.

**Câu 19.** `docker events --since 24h` có bảo đảm trả đủ mọi event 24 giờ không?  
**Đáp án:** Không. Engine có giới hạn lịch sử; cần collector bền vững để lưu dài hạn.

**Câu 20.** Vì sao cần `docker compose logs --timestamps`?  
**Đáp án:** Để đối chiếu thông báo app/entrypoint với các event `die`, `start`, health và thời điểm thao tác.

**Câu 21.** Tại sao `docker compose top` không cho biết mọi lỗi của child process?  
**Đáp án:** Nó chỉ là snapshot; child process có thể đã thoát trong khi PID 1 vẫn running, không tạo event container `die`.

**Câu 22.** Một service có ba replica cần correlation key gì khi điều tra?  
**Đáp án:** Container ID của từng replica, service/project labels, timestamps và khi cần index.

**Câu 23.** Vì sao không nên chạy `docker compose down` trước khi lấy inspect của container lỗi?  
**Đáp án:** `down` có thể xóa container object và metadata cần điều tra.

**Câu 24.** `docker compose down --volumes` có phải cách sửa event stream bị thiếu không?  
**Đáp án:** Không. Nó có thể xóa dữ liệu bền vững và không khôi phục lịch sử event.

**Ghi nhớ:** Phân tích vòng đời container là **ghép timeline của events với trạng thái hiện tại, tiến trình, log và tài nguyên**. Luôn phân biệt **container ID** và **service name**, **running** và **healthy**, **stop/start** và **recreate**, **SIGKILL** và **OOM**. Thu thập chứng cứ trước khi sửa và không để thao tác cleanup xóa dữ liệu hoặc dấu vết sự cố.

## Tài liệu tham khảo

- Docker Docs — [`docker compose events`](https://docs.docker.com/reference/cli/docker/compose/events/): project-scoped event stream, `--json`, `--since`, `--until` và định dạng event.
- Docker Docs — [`docker system events` / `docker events`](https://docs.docker.com/reference/cli/docker/system/events/): object events, bộ lọc, JSON và giới hạn lịch sử.
- Docker Docs — [`docker compose top`](https://docs.docker.com/reference/cli/docker/compose/top/): xem process đang chạy trong service containers.
- Docker Docs — [`docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/): `--all`, `--format json`, state và health.
- Docker Docs — [`docker inspect`](https://docs.docker.com/reference/cli/docker/inspect/): truy xuất metadata và `--format`.
- Docker Engine API — [ContainerState](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/ContainerState/): `ExitCode`, `FinishedAt`, `StartedAt`, `OOMKilled`, `Health`.
- Docker Docs — [`docker compose logs`](https://docs.docker.com/reference/cli/docker/compose/logs/): `--timestamps`, `--since`, `--tail`, `--follow`.
- Docker Docs — [`docker compose restart`](https://docs.docker.com/reference/cli/docker/compose/restart/): restart không áp cấu hình Compose mới.
- Docker Docs — [Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/): `on-failure`, `always`, `unless-stopped` và điều kiện áp dụng.
- Docker Docs — [`docker compose kill`](https://docs.docker.com/reference/cli/docker/compose/kill/): signal mặc định `SIGKILL`.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): recreate, `--no-deps` và `--force-recreate`.
- Docker Docs — [Startup order with healthchecks](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on.condition: service_healthy`.
- Docker Docs — [`docker stats`](https://docs.docker.com/reference/cli/docker/container/stats/): resource usage snapshot/stream.
