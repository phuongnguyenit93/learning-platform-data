# Theo dõi logs theo service, thời gian và số dòng cần thiết

## 1. Bài toán: hệ thống lỗi, nhưng màn hình log có hàng nghìn dòng

Một ứng dụng Docker Compose gồm API, worker, PostgreSQL và Redis đột ngột trả HTTP 503. Khi kiểm tra, người vận hành chạy:

```bash
docker compose logs
```

Lệnh này có thể in log của nhiều container và nhiều service, từ lúc chúng bắt đầu chạy, trộn lẫn thông báo khởi động, heartbeat, truy vấn, cảnh báo và stack trace. Trong đó chỉ một số ít dòng có liên quan đến sự cố hiện tại.

Cách điều tra hiệu quả hơn là đặt **ba câu hỏi trước khi đọc log**:

1. **Service nào?** Lỗi xuất hiện ở gateway, API, database hay worker? Có cần so sánh hai service?
2. **Khoảng thời gian nào?** Lỗi vừa xảy ra trong 5 phút gần đây hay vào một thời điểm cụ thể từ báo cáo sự cố?
3. **Cần bao nhiêu dòng?** Chỉ 20 dòng gần nhất để định hướng, 200 dòng cho một cửa sổ điều tra, hay cần theo dõi dòng mới liên tục?

Docker Compose cung cấp `docker compose logs` với các tùy chọn `SERVICE...`, `--tail`, `--since`, `--until`, `--follow`, `--timestamps` và `--index` để trả lời những câu hỏi đó.

Bài thuộc chương **Quan sát và chẩn đoán** trong module **DEVOPS_DOCKER_COMPOSE**. Nội dung tập trung vào **chọn đúng nguồn log, đúng thời gian và đúng lượng dữ liệu**, rồi kết hợp `docker compose ps`, healthcheck, Docker context, log rotation và request ID để điều tra stack phát triển hoặc kiểm thử tích hợp một cách có thể tái tạo.

> **Nguyên tắc:** Bắt đầu bằng **ít log nhưng đúng phạm vi**, mở rộng dần khi bằng chứng cho thấy cần thêm. `--tail` và `--since` giúp hạn chế dữ liệu hiển thị; chúng **không khôi phục** log đã bị xóa hoặc bị rotation.

## 2. Logs là gì trong Docker Compose?

### 2.1. Đường đi của một dòng log

```mermaid
flowchart LR
    A["Ứng dụng trong container"]
    STD["stdout / stderr"]
    D["Docker Engine<br/>logging driver"]
    L["docker compose logs<br/>theo project/service"]
    O["Người điều tra / terminal"]
    A -->|"print, logger, console"| STD
    STD --> D
    D --> L
    L --> O
```

Theo mô hình thường gặp:

- Ứng dụng ghi thông điệp ra **stdout** (thông tin thường) hoặc **stderr** (cảnh báo/lỗi); đây là cách phổ biến nhất để Docker thu log.
- **Docker Engine logging driver** nhận các luồng này, quản lý nơi lưu/chuyển và chính sách giữ lại.
- `docker compose logs` truy xuất log những **container thuộc service của project Compose đang chọn** theo khả năng đọc lại của logging driver.
- Tùy driver và retention policy, một phần log cũ có thể đã bị rotation hoặc không khả dụng cho lệnh đọc local.

Nếu ứng dụng chỉ ghi vào `/var/log/myapp.log` bên trong container mà **không ghi stdout/stderr**, `docker compose logs` có thể không thấy những dòng đó. Khi thiết kế image, ưu tiên cấu hình ứng dụng ghi ra stdout/stderr hoặc sử dụng log collector phù hợp; đừng nhầm log file trong volume với nguồn log mà Docker Engine đang thu thập.

### 2.2. Ba nguồn thông tin khác nhau

| Nguồn | Lệnh/điểm xem | Cho biết điều gì? |
|---|---|---|
| **Log ứng dụng/service** | `docker compose logs [SERVICE...]` | stdout/stderr của tiến trình container được Docker thu thập |
| **Trạng thái vòng đời** | `docker compose ps -a` | Container đang Up, exited, restarting, port và trạng thái health nếu có |
| **Healthcheck metadata** | `docker inspect ... --format '{{json .State.Health}}'` | Kết quả probe, exit code/output gần đây, thời điểm và tình trạng healthy/unhealthy |
| **Cấu hình thực tế của container** | `docker inspect` | Image, user, mounts, logging driver, environment metadata |
| **Log Docker daemon** | Công cụ của hệ điều hành/Engine theo cấu hình host | Lỗi Engine, network, tạo container, storage hoặc logging infrastructure |

**Quan trọng:** healthcheck chạy bằng Docker Engine không nhất thiết xuất hiện trong stdout/stderr của ứng dụng. Một service có thể `unhealthy` nhưng `docker compose logs api` không chứa thông báo lỗi probe. Khi đó phải xem thêm `.State.Health.Log`.

### 2.3. Service khác container

Một service `api` có thể có một hoặc nhiều container. Nếu scale:

```bash
docker compose up -d --scale api=3
```

thì `docker compose logs api` có thể đọc log từ **cả ba replica**. Trong trường hợp này, không được đồng nhất “20 dòng của service” với “20 dòng tổng cộng”, vì `--tail` được áp dụng **cho từng container**.

## 3. Cú pháp cơ bản: chỉ đọc service cần thiết

### 3.1. Xác nhận đúng project và Docker Engine trước

Từ thư mục có `compose.yaml`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
```

- `docker context show` cho biết Docker CLI đang kết nối tới Engine nào. Log trên Docker Engine từ xa **không giống** log từ Engine local dù project có cùng tên.
- `docker compose config --quiet` giúp kiểm tra mô hình YAML hợp lệ; nó không xác nhận ứng dụng đang chạy tốt.
- `docker compose ps -a` cho thấy cả container đã dừng; nếu chỉ dùng `ps` mặc định, một job đã thoát có thể bị bỏ khỏi màn hình.
- Tên project có thể được xác định bởi `-p`, `COMPOSE_PROJECT_NAME`, trường `name` hoặc tên thư mục theo quy tắc ưu tiên của Compose.

Nếu project chạy dưới tên khác, phải chỉ định đúng tên ngay khi xem:

```bash
docker compose -p my-test-stack ps -a
docker compose -p my-test-stack logs --tail=30 api
```

`my-test-stack` là tên minh họa, thay bằng project thật. Đừng tự đoán theo hostname hoặc tên image.

### 3.2. Lọc theo đúng service

```bash
# Tất cả service có log trong project:
docker compose logs

# Chỉ API:
docker compose logs api

# Chỉ Redis/cache:
docker compose logs cache

# Hai service liên quan cùng lúc:
docker compose logs api cache
```

Cú pháp chính:

```text
docker compose logs [OPTIONS] [SERVICE...]
```

Nếu không ghi `SERVICE`, Compose lấy log từ những service/container trong phạm vi project được chọn mà CLI có thể truy xuất. Nếu chỉ định một hoặc nhiều service, log được giới hạn theo những tên service đó.

**Không dùng tên image thay cho service.** Nếu YAML khai báo:

```yaml
services:
  db:
    image: postgres:17-alpine
```

thì lệnh đúng là `docker compose logs db`, không phải `docker compose logs postgres`, trừ khi thật sự có service tên `postgres`.

Để xác minh service được khai báo:

```bash
docker compose config --services
```

Chú ý: profiles và biến môi trường `COMPOSE_PROFILES` có thể ảnh hưởng mô hình service được chọn; khi nghi ngờ hãy xem `docker compose ps -a` và xác minh đúng model/project đang hoạt động.

### 3.3. Khi nào đọc nhiều service?

| Triệu chứng | Bắt đầu từ | Mở rộng nếu cần |
|---|---|---|
| HTTP 502 ở cổng gateway | `edge`/`gateway` | `api`, network/upstream |
| API trả HTTP 503 | `api` | `db`, `cache` nếu API nói dependency lỗi |
| Job queue đứng yên | `worker` | `queue`/`cache`, DB |
| PostgreSQL từ chối connection | `db` | `api` để xem SQLSTATE/timeout |
| Service liên tục restart | Service đó và `ps -a` | Healthcheck/Engine nếu app log trống |
| Migration thất bại | `migrate` | `db`, schema/version ledger |
| Chỉ một replica thất bại | Service đó + `--index` | So sánh replica healthy |

Đọc đa service giúp đối chiếu trình tự sự kiện, nhưng **các dòng từ container khác nhau có thể xen kẽ**. Muốn diễn giải nhân-quả, cần timestamp và request/correlation ID, không chỉ dựa vào thứ tự các dòng trên màn hình.

## 4. Giới hạn số dòng bằng --tail

### 4.1. Xem 20 dòng cuối thay vì toàn bộ lịch sử

```bash
docker compose logs --tail=20 api
```

Hoặc dạng ngắn:

```bash
docker compose logs -n 20 api
```

Docker Compose cung cấp `-n, --tail`. Giá trị mặc định là `all`: nếu không giới hạn, log có thể rất lớn.

Một số lựa chọn thường dùng:

| Lệnh | Mục đích |
|---|---|
| `docker compose logs --tail=10 api` | Đọc 10 dòng gần nhất của mỗi container API |
| `docker compose logs --tail=50 api cache` | Đọc tối đa 50 dòng của **mỗi container** thuộc hai service |
| `docker compose logs --tail=200 db` | Xem thêm ngữ cảnh startup/error của database |
| `docker compose logs --tail=0 -f api` | Theo dõi **dòng mới** từ thời điểm attach, không in backlog cũ |
| `docker compose logs --tail=all api` | Yêu cầu toàn bộ log hiện còn khả dụng; có thể lớn |

Nếu trong một project có 3 replica `api` và `--tail=20`, tối đa **60 dòng** log từ ba replica có thể được trả về, cộng phần định dạng hiển thị. Với service khác cũng được chọn, tổng số dòng còn tăng.

**`--tail` không phải sampling.** Nó chọn phần cuối của log được lưu, nên có thể bỏ qua nguyên nhân gốc xảy ra trước đó. Khi không thấy thông tin cần thiết, hãy nới phạm vi `--since` hoặc tăng số dòng một cách có chủ đích.

### 4.2. Bắt đầu bằng tail nhỏ, tăng dần

Quy trình thực dụng:

```bash
docker compose logs --tail=20 api
docker compose logs --tail=100 api
docker compose logs --tail=100 api cache
```

Không nhất thiết chạy cả ba lệnh; chỉ mở rộng khi kết quả bước trước không đủ. Ví dụ log API chứa `cache_unavailable` thì chuyển sang `cache`; nếu log API báo SQL authentication lỗi thì xem DB và cấu hình credential thay vì đọc tất cả service.

### 4.3. Tail không đồng nghĩa giữ log lâu hơn

`--tail=5000` không làm Docker Engine giữ lại 5000 dòng nếu logging driver đã rotation hoặc container cũ đã bị xóa. Tương tự, `--tail=all` không khôi phục lịch sử đã mất.

Khi cần điều tra sự cố nhiều ngày trước, phải biết chính sách retention của logging driver hoặc hệ thống tập trung đã được tổ chức cấu hình. `docker compose logs` là công cụ **xem log còn truy xuất được**, không phải một hệ thống archive.

## 5. Theo dõi liên tục bằng --follow (-f)

### 5.1. Xem những dòng mới trong lúc tái hiện lỗi

```bash
docker compose logs --follow api
```

Hoặc:

```bash
docker compose logs -f --tail=20 api cache
```

`-f, --follow` tiếp tục đợi và in những log mới từ các container đang được theo dõi. Kết hợp `--tail=20` giúp hiển thị **một ít ngữ cảnh gần nhất** rồi quan sát sự kiện mới.

**Để thoát:** nhấn `Ctrl+C` trong terminal đang xem log. Thao tác này dừng **lệnh xem log**, không có nghĩa phải dừng container. Đừng nhầm với việc nhấn Ctrl+C khi đang chạy `docker compose up` ở chế độ attached, vì vòng đời lệnh `up` có ngữ nghĩa riêng.

### 5.2. Follow chỉ dòng mới

```bash
docker compose logs --follow --tail=0 api
```

Mẫu này phù hợp khi bạn chuẩn bị gửi một request lỗi và **không muốn đọc lại hàng trăm dòng trước đó**.

Trình tự:

1. Mở Terminal A với lệnh `logs -f --tail=0 api`.
2. Mở Terminal B gửi một HTTP request lỗi có `request_id`.
3. Quan sát sự kiện mới xuất hiện trong Terminal A.
4. Dừng viewer bằng `Ctrl+C`; giữ stack chạy để điều tra tiếp.

Nếu ứng dụng chưa ghi dòng nào mới, terminal có thể **im lặng**. Im lặng không tự chứng minh service đã chết. Kiểm tra `ps`, health, endpoint thực tế và việc ứng dụng có ghi stdout/stderr hay không.

### 5.3. Follow không thay thế log collection dài hạn

Một terminal đang chạy `logs -f` có thể mất kết nối SSH, đóng cửa sổ hoặc bị mất mạng. Nó không phải nguồn lưu log bền vững. Với môi trường production, nên có hệ thống tập trung/retention, correlation ID và monitoring phù hợp.

Nếu một container bị recreate trong quá trình theo dõi, khả năng lệnh hiện tại bám theo container mới có thể khác theo CLI và trạng thái runtime; sau deployment quan trọng, hãy **kiểm tra lại `ps -a` và chạy lại lệnh logs** cho tập container mới thay vì giả định watcher luôn theo mọi thế hệ.

## 6. Chọn đúng khoảng thời gian bằng --since và --until

### 6.1. Khoảng tương đối: 5 phút, 30 phút, 2 giờ

```bash
# Log trong 5 phút gần đây:
docker compose logs --since=5m api

# Log trong 30 phút gần đây:
docker compose logs --since=30m api cache

# Log trong 2 giờ gần đây:
docker compose logs --since=2h db
```

`--since` chấp nhận timestamp hoặc độ dài tương đối như `5m`, `30m`, `2h`. Cách này tiện khi lỗi **vừa xảy ra** và người vận hành đang ở cùng một thời điểm quan sát.

Ví dụ để xem **khoảng từ 30 phút trước đến 10 phút trước**:

```bash
docker compose logs --since=30m --until=10m api
```

`--until` đặt mốc kết thúc. Với lệnh trên, cả hai mốc được hiểu **tương đối so với thời điểm thực thi**, nên nếu chạy lại sau 15 phút sẽ truy xuất một cửa sổ khác.

**Không nhầm** `--since=10m` với “xem 10 dòng”; một cái lọc **thời gian**, một cái giới hạn **số dòng**.

### 6.2. Khoảng tuyệt đối: dùng RFC3339 có múi giờ

Để tái hiện một incident report, nên ghi mốc bắt đầu và kết thúc **tuyệt đối**.

Ví dụ minh họa một cửa sổ từ 02:00 tới 02:15 **UTC** ngày 30/11/2026:

```bash
docker compose logs \
  --since="2026-11-30T02:00:00Z" \
  --until="2026-11-30T02:15:00Z" \
  --timestamps \
  api cache
```

Dấu `Z` chỉ UTC. Đây là **mốc minh họa**; khi thực hành, thay bằng thời gian thực sự xuất hiện trong log của bạn, nếu không output có thể rỗng.

Tương đương theo múi giờ UTC+07:00:

```bash
docker compose logs \
  --since="2026-11-30T09:00:00+07:00" \
  --until="2026-11-30T09:15:00+07:00" \
  --timestamps \
  api cache
```

Hai lệnh chỉ cùng một khoảng thời gian. Cách ghi múi giờ rõ ràng tránh việc người vận hành ở các máy có local timezone khác nhau cùng ghi “09:00” nhưng đang nói tới những mốc khác nhau.

**Lưu ý đa nền tảng:** dấu `\` tiếp dòng trong các code block trên dành cho Bash/Zsh. Trong PowerShell, nên viết lệnh thành **một dòng** để tránh khác biệt về ký tự nối dòng:

```powershell
docker compose logs --since="2026-11-30T02:00:00Z" --until="2026-11-30T02:15:00Z" --timestamps api cache
```

### 6.3. Kết hợp mốc thời gian và tail sao cho hợp lý

```bash
docker compose logs --since=15m --tail=100 --timestamps api
```

Dùng mẫu trên khi bạn cần **log gần đây và giới hạn đầu ra**. Nhưng nếu điều tra cần **toàn bộ** sự kiện trong một cửa sổ đã xác định, hãy bỏ `--tail` hoặc đặt giới hạn đủ lớn, vì tail có thể làm mất một phần dữ liệu trong chính cửa sổ đó.

Một quy trình tốt:

1. Tìm **thời điểm lỗi đầu tiên** từ request, alert hoặc ticket.
2. Chọn khoảng `--since` trước lỗi vài phút để thấy nguyên nhân.
3. Chọn `--until` sau lỗi một khoảng hợp lý để thấy hậu quả và phục hồi.
4. Giới hạn `--tail` chỉ nếu cửa sổ vẫn quá nhiều dòng.
5. Khi cần tái lập điều tra, lưu mốc **tuyệt đối** thay vì “10 phút trước”.

### 6.4. Timestamp trên dòng log có hai nguồn

Khi dùng:

```bash
docker compose logs --timestamps api
```

Docker thêm timestamp liên quan đến **log record** do Engine lưu. Ứng dụng cũng có thể in trường `ts` trong JSON của chính nó.

Ví dụ minh họa:

```text
api-1  | 2026-11-30T02:00:05.123456789Z {"ts":"2026-11-30T02:00:05Z","level":"ERROR","event":"cache_unavailable"}
```

- Timestamp sau prefix `api-1 |` là mốc Docker hiển thị theo `--timestamps`.
- Trường `ts` bên trong JSON là mốc ứng dụng chủ động ghi, có thể có độ chính xác khác.
- Hai nguồn thời gian có thể lệch nhẹ do buffering, scheduling và đồng hồ hệ thống.
- Khi các service nằm trên nhiều host/Engine, clock skew và timezone là yếu tố cần kiểm tra.

**Đừng lấy thứ tự dòng trên terminal làm bằng chứng duy nhất về thứ tự nhân-quả giữa nhiều container.** Kết hợp timestamp, request ID, event và trạng thái dependency.

## 7. Chọn đúng replica với --index

### 7.1. Service có nhiều container

Giả sử service `worker` được scale:

```bash
docker compose up -d --scale worker=2
docker compose ps worker
```

Đọc log của cả hai:

```bash
docker compose logs --tail=10 worker
```

Lệnh có thể trả tới 20 dòng nếu mỗi replica có ít nhất 10 dòng.

Chỉ đọc replica **thứ hai**:

```bash
docker compose logs --index=2 --tail=20 worker
```

`--index` là chỉ số container của service có nhiều replica theo khả năng CLI. Nó đặc biệt hữu ích khi:

- Chỉ một worker gặp lỗi kết nối Redis.
- Một replica API luôn trả 500 còn những replica khác trả 200.
- Bạn cần đối chiếu startup logs của `worker-2` với `worker-1`.

**Đừng dùng `--index=2` rồi suy rằng đây là danh tính bất biến** qua recreate/scale down. Container ID/tên/index có thể thay đổi theo vòng đời. Khi cần bằng chứng chính xác, ghi lại thời điểm, project, container ID và image version.

### 7.2. Phân biệt logs --index và exec --index

```bash
docker compose logs --index=2 --tail=20 worker
docker compose exec --index=2 worker sh -c 'id'
```

Lệnh thứ nhất **đọc log** của replica. Lệnh thứ hai **chạy thêm một tiến trình** bên trong replica, chỉ dùng khi cần và image có shell phù hợp. Không cần `exec` chỉ để đọc những dòng stdout/stderr mà Docker đã thu.

Đối với debug production, hạn chế lệnh `exec` có quyền rộng; `logs`/`ps` là thao tác ít xâm lấn hơn.

## 8. Định dạng đầu ra: prefix, màu, timestamps và tìm kiếm

### 8.1. Prefix giúp biết dòng thuộc service/container nào

Khi đọc nhiều service:

```bash
docker compose logs --tail=20 api worker cache
```

Docker Compose thường đặt prefix nhận diện container/service trước các dòng, ví dụ:

```text
api-1     | {"level":"INFO","event":"request_completed"}
worker-1  | {"level":"INFO","event":"heartbeat"}
cache-1   | 1:M ... Ready to accept connections
```

Prefix giúp nhận biết **dòng đó do container nào** phát ra; đặc biệt quan trọng khi có nhiều replica.

### 8.2. Khi nào dùng --no-log-prefix?

```bash
docker compose logs --no-log-prefix --tail=20 api
```

`--no-log-prefix` bỏ phần prefix của Compose. Chỉ nên dùng khi:

- Đang đọc **một service/replica** hoặc mỗi dòng JSON đã tự chứa `service`/`replica` đủ tin cậy.
- Bạn muốn đưa log vào công cụ phân tích **JSON Lines** mà prefix Compose làm sai parser.
- Bạn không cần so sánh các container khác nhau trong cùng đầu ra.

**Không lạm dụng** `--no-log-prefix` khi gộp nhiều service không có correlation ID. Sau khi bỏ prefix, bạn có thể không còn biết dòng nào đến từ DB, API hay worker.

### 8.3. --no-color giúp xử lý và lưu kết quả

```bash
docker compose logs --no-color --timestamps --tail=100 api
```

Màu ANSI hữu ích để đọc trên terminal tương thích, nhưng có thể làm tệp đầu ra hoặc bộ lọc text khó xử lý. `--no-color` yêu cầu output đơn sắc, phù hợp khi tạo log artifact cho CI và chia sẻ trong phạm vi được phép.

Một lệnh có cả ba bộ lọc:

```bash
docker compose logs --no-color --timestamps --since=10m --tail=100 api
```

Đây là mẫu thực dụng khi cần **đúng service, thời gian gần và lượng dòng có giới hạn**.

### 8.4. grep hoặc Select-String chỉ là bước lọc thêm

Giả sử ứng dụng ghi trường `request_id` vào mỗi event:

```bash
docker compose logs --no-color --tail=200 api | grep 'REQ-DEMO-42'
```

Bash/Zsh thường có `grep`. Trên PowerShell:

```powershell
docker compose logs --no-color --tail=200 api | Select-String 'REQ-DEMO-42'
```

Đây là **lọc ở phía terminal**, không phải điều kiện lọc server-side trong Docker Engine. CLI trước tiên truy xuất log được yêu cầu, rồi công cụ lọc chuỗi. Khi số lượng log rất lớn, nên **giới hạn `--since` và service trước**, rồi mới grep.

**Không dùng** `grep` làm giải pháp bảo mật: nếu stdout của lệnh đã được capture bởi CI/log collector, những dòng không khớp có thể vẫn đi qua pipeline hoặc tồn tại ở nơi khác. Giữ secret khỏi log từ đầu.

### 8.5. JSON log per line và correlation ID

Một event tốt cho điều tra có thể là:

```json
{
  "ts": "2026-11-30T02:00:05Z",
  "level": "ERROR",
  "service": "api",
  "event": "cache_unavailable",
  "request_id": "REQ-DEMO-42",
  "status": 503,
  "error_type": "ConnectionRefusedError"
}
```

Trong thực tế nên ghi **một đối tượng JSON trên một dòng** để công cụ có thể parse từng event; ví dụ được trình bày nhiều dòng ở trên chỉ để dễ đọc.

Các trường thường hữu ích:

| Trường | Câu hỏi trả lời |
|---|---|
| `ts` | Ứng dụng ghi sự kiện lúc nào? |
| `level` | INFO/WARN/ERROR hay mức khác? |
| `service` | Thành phần nào phát log? |
| `event` | Hành động/lỗi thuộc loại nào? |
| `request_id`/`trace_id` | Các sự kiện thuộc cùng yêu cầu nào? |
| `replica`/`hostname` | Container/instance nào xử lý? |
| `duration_ms` | Operation mất bao lâu? |
| `status` | HTTP/exit/result code? |
| `error_type` | Lớp lỗi, không cần in toàn bộ nội dung nhạy cảm? |

Không ghi access token, Cookie, password, private key, connection URI chứa credential hoặc dữ liệu cá nhân nhạy cảm vào trường log. Với request ID nhận từ client, cần kiểm soát độ dài/ký tự để giảm nguy cơ **log injection**.

## 9. Lab tự chứa: xem log API, worker và Redis theo phạm vi

Lab dùng ba service:

- **api:** Python HTTP server ghi mỗi event thành **một dòng JSON** ra stdout/stderr; có endpoint `/ok`, `/fail` và `/ready`.
- **worker:** tiến trình Python ghi heartbeat định kỳ và thử kết nối Redis; có thể scale thành hai replica để thử `--index`.
- **cache:** Redis có healthcheck và named volume giữ dữ liệu; khi tạm dừng sẽ tạo ra log lỗi ở API/worker.

Lab không cần pip install hoặc Dockerfile; Python chỉ dùng thư viện chuẩn, Redis dùng `redis-cli` có sẵn. Các image được chọn:

```text
python:3.12-alpine
redis:7.4-alpine
```

**Mục tiêu đo được:**

1. Chỉ thấy log của `api` khi chỉ định `docker compose logs api`.
2. Giới hạn được **20 dòng**, **10 phút** và quan sát log mới với `-f`.
3. Tìm cùng `request_id` trong log JSON.
4. Scale worker thành hai replica và chỉ đọc `worker-2` bằng `--index=2`.
5. Khi Redis bị dừng, log API/worker xuất hiện lỗi; khi khởi động lại, log cho biết recovery.
6. Phân biệt log ứng dụng với healthcheck và thấy tác động của log rotation.

### 9.1. Cấu trúc thư mục

Tạo một workspace thực hành riêng:

```text
compose-logs-lab/
├── compose.yaml
└── app/
    ├── api.py
    └── worker.py
```

Trên Bash/Zsh:

```bash
mkdir -p app
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path app
```

Không đặt những file lab trong đường dẫn Markdown bài học. Các đoạn dưới đây là nội dung để **người học tự tạo trong workspace riêng**.

### 9.2. Tệp app/api.py

```python
import json
import os
import re
import socket
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    ).replace("+00:00", "Z")


def emit(level, event, **details):
    payload = {
        "ts": utc_now(),
        "level": level,
        "service": "api",
        "event": event,
        **details,
    }
    output = sys.stderr if level == "ERROR" else sys.stdout
    print(json.dumps(payload, ensure_ascii=False), file=output, flush=True)


def cache_ping():
    with socket.create_connection(("cache", 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        answer = conn.recv(64)
        if not answer.startswith(b"+PONG"):
            raise RuntimeError("unexpected cache response")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Lab dùng JSON events; tránh log HTTP access mặc định
        # và không in raw query string của người gọi.
        pass

    def respond(self, status, data):
        body = (json.dumps(data) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlsplit(self.path)
        request_id = parse_qs(parsed.query).get(
            "request_id", ["no-id"]
        )[0]
        # Không cho chuỗi từ client tự ý tạo log line mới.
        request_id = re.sub(
            r"[^A-Za-z0-9_.-]", "_", request_id
        )[:48]

        if parsed.path == "/ready":
            try:
                cache_ping()
                self.respond(200, {"ready": True})
            except (OSError, RuntimeError):
                self.respond(503, {"ready": False})
            return

        if parsed.path == "/fail":
            emit(
                "ERROR",
                "synthetic_failure",
                request_id=request_id,
                status=500,
            )
            self.respond(500, {"error": "synthetic_failure"})
            return

        if parsed.path == "/ok":
            try:
                cache_ping()
            except (OSError, RuntimeError) as exc:
                emit(
                    "ERROR",
                    "cache_unavailable",
                    request_id=request_id,
                    status=503,
                    error_type=type(exc).__name__,
                )
                self.respond(503, {"error": "cache_unavailable"})
                return

            emit(
                "INFO",
                "request_completed",
                request_id=request_id,
                status=200,
            )
            self.respond(200, {"status": "ok"})
            return

        emit(
            "WARN",
            "unknown_path",
            request_id=request_id,
            status=404,
        )
        self.respond(404, {"error": "not_found"})


emit("INFO", "server_started", pid=os.getpid(), port=8000)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Điểm quan trọng của API demo:**

- Hàm `emit` tạo JSON record có `ts`, `level`, `service` và `event`.
- `print(..., flush=True)` cùng `python -u` giúp giảm độ trễ buffering của stdout/stderr.
- Lỗi được ghi ra `stderr`, nhưng Docker có thể thu cả stdout và stderr cho `compose logs`.
- `request_id` chỉ chứa tập ký tự đã giới hạn và tối đa 48 ký tự, tránh đưa raw newline hoặc query dữ liệu tùy ý vào log.
- `/ready` kiểm tra Redis nhẹ, **không sinh event mỗi vài giây** để tránh spam log từ healthcheck.
- `/fail` cố ý tạo HTTP 500 cho mục đích thực hành, không tác động Redis.
- `/ok` thử Redis PING, ghi event hoàn thành hoặc `cache_unavailable`.
- Không ghi toàn bộ request body/header hoặc secret; việc lưu log vẫn phải có chính sách truy cập phù hợp.

Đây là server minh họa, không thay thế HTTP stack production, authentication, rate limit hoặc telemetry collector.

### 9.3. Tệp app/worker.py

```python
import json
import signal
import socket
import sys
import time
from datetime import datetime, timezone


stopping = False
replica = socket.gethostname()


def emit(level, event, **details):
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        ).replace("+00:00", "Z"),
        "level": level,
        "service": "worker",
        "replica": replica,
        "event": event,
        **details,
    }
    output = sys.stderr if level == "ERROR" else sys.stdout
    print(json.dumps(payload), file=output, flush=True)


def stop(signum, frame):
    global stopping
    stopping = True


def cache_ping():
    with socket.create_connection(("cache", 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        answer = conn.recv(64)
        if not answer.startswith(b"+PONG"):
            raise RuntimeError("unexpected cache response")


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)

emit("INFO", "worker_started")

while not stopping:
    try:
        cache_ping()
        emit("INFO", "heartbeat", cache="PONG")
    except (OSError, RuntimeError) as exc:
        emit(
            "ERROR",
            "cache_unreachable",
            error_type=type(exc).__name__,
        )

    # Ngủ chia nhỏ để phản ứng với SIGTERM nhanh hơn.
    for _ in range(30):
        if stopping:
            break
        time.sleep(0.1)

emit("INFO", "worker_stopped")
```

Worker này không xử lý message thật: nó dùng Redis PING làm dấu hiệu có/không kết nối và ghi heartbeat mỗi khoảng ba giây. Khi scale worker thành hai replica, trường `replica` giúp phân biệt event theo hostname. Sau khi Redis tắt, worker ghi `cache_unreachable`; sau khi Redis phục hồi, heartbeat `PONG` quay lại.

### 9.4. compose.yaml đầy đủ

```yaml
name: compose-logs-lab

services:
  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/api.py"]
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:18080:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

  worker:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/worker.py"]
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      cache:
        condition: service_healthy
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

volumes:
  cache_data: {}
```

**Phân tích cấu hình:**

| Service | Log chủ yếu | Healthcheck | Cổng host | Lưu dữ liệu |
|---|---|---|---|---|
| `api` | JSON request event theo `request_id` | Python GET `/ready` trên 8000 | `127.0.0.1:18080` | Không ghi dữ liệu bền |
| `worker` | JSON heartbeat và cache error | Không khai báo riêng | Không publish | Không ghi dữ liệu bền |
| `cache` | Log Redis server | `redis-cli ping` | Không publish | Named volume `cache_data` |

- `logging.driver: local` yêu cầu Docker Engine dùng driver `local`, có cơ chế log rotation. Cặp `max-size: "5m"` và `max-file: "3"` giới hạn lượng log **theo container** của lab; chúng không giới hạn dữ liệu Redis trong named volume.
- Các giá trị trong `logging.options` được viết **dạng chuỗi**, theo cách Docker Engine chấp nhận log opts.
- `api` publish host port chỉ trên loopback; `worker` và `cache` liên lạc bằng tên service trong Docker network.
- `depends_on: service_healthy` giúp API/worker chờ Redis sẵn sàng **lúc startup**, không ngăn lỗi runtime khi Redis tắt sau đó.
- Không chứa secrets; với stack thật, không in mật khẩu DB/Redis hoặc token vào log để chẩn đoán.

### 9.5. Khởi động stack và xác minh

Đứng trong thư mục `compose-logs-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d
docker compose ps -a
```

Đợi Redis và API sẵn sàng. Nếu Compose hỗ trợ `--wait`, có thể dùng:

```bash
docker compose up -d --wait --wait-timeout 90
```

Kiểm tra API từ Docker host local:

```bash
curl -i http://127.0.0.1:18080/ready
```

Dự kiến HTTP 200 và `{"ready":true}`. Nếu Docker context trỏ tới Engine từ xa, `127.0.0.1:18080` là loopback của **Docker host**; hãy dùng một cách truy cập hợp lệ hoặc kiểm tra nội bộ:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3).read().decode())"
```

### 9.6. Bước 1 — Đọc log ít dòng và đúng service

```bash
docker compose logs --tail=5 api
docker compose logs --tail=10 worker
docker compose logs --tail=10 cache
```

Bạn nên thấy:

- `api`: event `server_started`.
- `worker`: `worker_started` và một số `heartbeat`.
- `cache`: dòng startup của Redis.

Để so sánh **hai service có liên quan**:

```bash
docker compose logs --tail=10 --timestamps api worker
```

Không đọc toàn bộ lịch sử ngay từ đầu. Số log xuất hiện tùy thời gian từ khi khởi động và số lượt heartbeat.

### 9.7. Bước 2 — Gắn request ID và tìm lại lỗi

Trên Docker host local:

```bash
curl -i 'http://127.0.0.1:18080/ok?request_id=REQ-DEMO-42'
curl -i 'http://127.0.0.1:18080/fail?request_id=REQ-DEMO-42'
```

Dự kiến:

- `/ok` trả HTTP **200** vì Redis còn hoạt động.
- `/fail` trả HTTP **500** theo thiết kế, dù Redis healthy.

Tìm hai event có cùng request ID:

```bash
docker compose logs --no-color --tail=50 api | grep 'REQ-DEMO-42'
```

Trên PowerShell:

```powershell
docker compose logs --no-color --tail=50 api | Select-String 'REQ-DEMO-42'
```

Output minh họa:

```json
{"ts":"2026-11-30T02:00:05Z","level":"INFO","service":"api","event":"request_completed","request_id":"REQ-DEMO-42","status":200}
{"ts":"2026-11-30T02:00:06Z","level":"ERROR","service":"api","event":"synthetic_failure","request_id":"REQ-DEMO-42","status":500}
```

Mốc thời gian chỉ minh họa; runtime thực tế dùng giờ tại thời điểm chạy. Với output từ `docker compose logs` mặc định còn có **prefix container**, nên dòng hiển thị có thể không bắt đầu trực tiếp bằng `{`.

Muốn một dòng JSON sạch để parser xử lý, với **chỉ service API**:

```bash
docker compose logs --no-log-prefix --no-color --tail=50 api
```

Không thêm `--timestamps` vào lệnh này khi parser yêu cầu đầu dòng là `{`, vì timestamp Docker cũng sẽ được prepend. Trường `ts` trong JSON đã cung cấp timestamp ứng dụng.

### 9.8. Bước 3 — Theo dõi dòng mới trong lúc gửi request

Mở **Terminal A**:

```bash
docker compose logs --follow --tail=0 --timestamps api
```

Trong **Terminal B**:

```bash
curl -i 'http://127.0.0.1:18080/ok?request_id=REQ-FOLLOW-1'
curl -i 'http://127.0.0.1:18080/fail?request_id=REQ-FOLLOW-2'
```

Terminal A dự kiến xuất hiện các event `request_completed` và `synthetic_failure` tương ứng. Nhấn `Ctrl+C` ở Terminal A để ngừng xem; API vẫn chạy.

Nếu không thấy event:

1. Kiểm tra request có thực sự đến đúng host/context không.
2. Kiểm tra `docker compose ps api` và API logs ban đầu.
3. Đảm bảo Terminal A đang ở **cùng project**.
4. Kiểm tra ứng dụng có ghi stdout/stderr hay không.
5. Không tăng `--tail` để chữa lỗi request không đến API.

### 9.9. Bước 4 — Lọc theo mốc thời gian

Ví dụ lấy log API và worker trong 10 phút gần đây:

```bash
docker compose logs --since=10m --timestamps api worker
```

Nếu log nhiều, giới hạn thêm:

```bash
docker compose logs --since=10m --tail=30 --timestamps api worker
```

Để quan sát **cửa sổ trước thời điểm hiện tại**, ví dụ từ 10 phút trước tới 2 phút trước:

```bash
docker compose logs --since=10m --until=2m --timestamps api
```

Đối với một báo cáo incident cần tái hiện được, lấy timestamp thực từ kết quả `--timestamps` rồi chuyển sang cặp `--since`/`--until` **tuyệt đối**. Đừng dùng ngày giờ mẫu trong mục 6 nếu không trùng thời gian log đang có.

### 9.10. Bước 5 — Scale worker và chọn replica thứ hai

Worker không publish host port cố định nên có thể scale:

```bash
docker compose up -d --scale worker=2
docker compose ps worker
```

Chờ mỗi worker ghi ít nhất vài heartbeat, rồi chạy:

```bash
docker compose logs --tail=5 worker
docker compose logs --index=2 --tail=10 worker
```

Lệnh đầu có thể hiển thị **5 dòng mỗi replica**; lệnh sau chỉ xem log replica có index 2.

Nếu muốn biết chính xác một hostname trong log tương ứng với container nào:

```bash
docker compose exec --index=2 worker python -c "import socket; print(socket.gethostname())"
```

Trường `replica` trong JSON worker chính là hostname được in tại startup. Không dùng hostname/container index này như định danh người dùng hoặc khóa dữ liệu bền vững.

### 9.11. Bước 6 — Tiêm lỗi Redis để có log liên quan nhiều service

Chỉ thực hiện trên **lab**, không trên Redis production:

```bash
docker compose stop cache
```

Chờ worker có một vài vòng kiểm tra cache. Gửi request lỗi dependency:

```bash
curl -i 'http://127.0.0.1:18080/ok?request_id=REQ-CACHE-DOWN'
```

Dự kiến HTTP **503** vì API không kết nối Redis, kèm event `cache_unavailable`.

Đọc có phạm vi:

```bash
docker compose logs --since=5m --tail=50 --timestamps api worker cache
```

Kết quả cần tìm:

- `cache`: log dừng server.
- `api`: một event `cache_unavailable` với `REQ-CACHE-DOWN`.
- `worker`: một hoặc vài event `cache_unreachable` theo `replica`.

Thử lại API và quan sát log sau khi phục hồi:

```bash
docker compose start cache
curl -i 'http://127.0.0.1:18080/ok?request_id=REQ-CACHE-UP'
docker compose logs --since=5m --tail=60 --timestamps api worker cache
```

Có thể cần chờ Redis startup xong trước khi `/ok` trả HTTP 200. Khi cache phục hồi, worker quay lại event `heartbeat` với `cache=PONG`. Đây là bài tập **đối chiếu mốc và nguồn log**, không phải hứa rằng một request đến giữa thời điểm tắt/mở sẽ luôn thành công.

### 9.12. Bước 7 — So sánh application logs và health logs

Khi Redis đang dừng hoặc vừa được bật lại, xem:

```bash
docker compose ps -a
docker compose logs --tail=30 api
```

Rồi xem health metadata:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

Với PowerShell:

```powershell
$id = docker compose ps -q api
docker inspect $id --format '{{json .State.Health}}'
```

Health state có thể là `unhealthy` sau số lần probe thất bại; API vẫn có thể đang chạy và `docker compose logs api` chỉ in event liên quan request thực tế. Vì API `/ready` chủ ý không ghi log mỗi probe, **không thấy log lỗi healthcheck ở API là hành vi bình thường**.

Nếu container chưa được tạo hoặc `docker compose ps -q api` rỗng, không có ID để inspect; đọc lỗi `up`/`ps -a` trước.

### 9.13. Bước 8 — Trở về một worker và dọn an toàn

```bash
docker compose up -d --scale worker=1
docker compose ps -a
docker compose down
```

`down` thông thường dừng/xóa container và network của project, **giữ named volume `cache_data`**.

**Không dùng**:

```bash
docker compose down -v
```

trừ khi bạn chủ ý xóa dữ liệu trong named volume lab. Lưu ý thêm: khi container bị xóa vì `down` hoặc scale down, log cục bộ gắn với container đã bị xóa có thể **không còn truy xuất qua `docker compose logs`**. Nếu cần làm bằng chứng incident, hãy thu thập trong phạm vi được phép **trước khi dọn container**, hoặc dùng log aggregation/retention đã được thiết lập.

## 10. Logging driver và retention: --tail không giải quyết dung lượng

### 10.1. Xem driver đang sử dụng

Trên Docker Engine:

```bash
docker info --format '{{.LoggingDriver}}'
```

Đây là logging driver **mặc định cho container mới**, không bảo đảm mọi container đã tồn tại dùng cùng driver.

Với một container API hiện có:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .HostConfig.LogConfig}}'
```

Nếu trong Compose service khai báo `logging:`, container có thể sử dụng driver/options riêng, khác mặc định Engine.

### 10.2. Các driver thường gặp

| Driver | Ý nghĩa vận hành | Điều cần nhớ khi đọc Compose logs |
|---|---|---|
| `json-file` | Lưu log dạng JSON file do Docker quản lý; là mặc định lâu đời | Có thể chiếm disk lớn nếu không cấu hình rotation |
| `local` | Lưu log cục bộ theo định dạng tối ưu và có rotation mặc định | Phù hợp nhiều môi trường Docker Engine; chỉ giữ lịch sử trong hạn mức |
| `journald` | Ghi vào systemd journal trên host tương thích | Retention/quyền xem chịu ảnh hưởng journald |
| `none` | Không ghi log bằng driver | `docker compose logs` không có stdout/stderr lịch sử để đọc từ driver này |
| Driver gửi từ xa | Chuyển log tới hệ thống tập trung | Khả năng đọc local tùy driver và cơ chế dual logging/cache |

Docker Engine có thể dùng **dual logging** để giữ cache local khi driver từ xa không hỗ trợ đọc log. Nhưng cache này có giới hạn, có thể bị tắt và không bảo đảm mọi dòng đã được lưu. **Không dựa vào `docker compose logs` như một kho chứng cứ bất biến**.

### 10.3. Rotation theo container trong Compose

Ví dụ với `local`:

```yaml
services:
  api:
    image: your-api-image:approved
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

`max-size` là kích thước mỗi file log trước khi rotate; `max-file` là số file log giữ lại theo chính sách của driver. Những giá trị này áp dụng **theo container** và không phải kích thước của dữ liệu trong volume ứng dụng.

Với `json-file`:

```yaml
services:
  api:
    image: your-api-image:approved
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

Phần lớn môi trường nên cấu hình một retention policy hợp lý thay vì để `json-file` tăng không giới hạn. Nhưng đặt hạn mức quá thấp có thể làm mất phần log cần cho điều tra trước khi kịp thu thập.

**Quan trọng:** thay cấu hình logging driver/options của một container đang chạy thường cần **recreate container** để áp dụng cấu hình mới. `docker compose restart` đơn thuần không thay các thuộc tính đã được Engine ghi nhận lúc tạo container. Việc recreate cũng có tác động tới request đang chạy, nên cần quy trình phù hợp.

### 10.4. Không tự chỉnh file log của Docker daemon

Các file do `json-file` hoặc `local` quản lý trên host là dữ liệu nội bộ của Docker Engine. **Không dùng `truncate`, xóa file bằng tay, sửa JSON hoặc tail trực tiếp vào đường dẫn nội bộ** như một cơ chế rotation thường xuyên. Việc này có thể khiến Docker logging behavior bị hỏng hoặc khó dự đoán.

Cần cấu hình driver và chính sách retention bằng Docker/Compose, hoặc thu thập qua hệ thống log tập trung được hỗ trợ.

## 11. Các giới hạn cần hiểu khi điều tra sự cố

### 11.1. Log còn hay mất sau stop, restart, recreate và down?

| Thao tác | Container | Log từ container đó |
|---|---|---|
| `docker compose stop api` | Container được dừng nhưng thường còn tồn tại | Log có thể xem lại nếu driver còn giữ và hỗ trợ đọc |
| `docker compose start api` | Khởi động lại container hiện có | Log mới tiếp tục được ghi theo logging driver |
| `docker compose restart api` | Restart container hiện có | Không tự thay logging config; log cũ có thể vẫn đọc được theo retention |
| `docker compose up -d` phải recreate service | Container cũ có thể bị xóa/thay | Log cục bộ của container cũ có thể mất khỏi phạm vi `compose logs` |
| `docker compose down` | Dừng và xóa container/network project | Không nên trông chờ đọc log của container đã xóa qua `compose logs` |
| `docker compose run --rm job` | Xóa container one-off khi thoát | Log one-off nên được capture trong lúc chạy nếu cần lưu |
| Rotation theo driver | Container có thể vẫn sống | Các phần log cũ bị rotate khỏi retention không tự phục hồi |

`docker compose logs` không phải công cụ time travel. Ngay cả khi còn tên service trong YAML, một container thế hệ cũ đã bị xóa không còn là nguồn log local chắc chắn.

### 11.2. “Không có log” có nhiều nguyên nhân

Khi lệnh:

```bash
docker compose logs --tail=50 api
```

không trả dòng nào, chưa thể kết luận “ứng dụng không gặp lỗi”. Các khả năng gồm:

- Sai Docker context/project/service.
- Container chưa được tạo vì lỗi YAML, build, image pull hoặc port conflict.
- Container đã bị remove.
- App không ghi stdout/stderr hoặc stdout bị buffering.
- App chỉ ghi file nội bộ, không forward ra stdout/stderr.
- Logging driver là `none` hoặc chính sách đọc local không khả dụng.
- `--since`/`--until` chọn nhầm cửa sổ thời gian.
- `--index` đang chọn replica khác.
- Driver rotation đã loại phần log cũ.
- Quá trình phát sinh sự kiện chưa xảy ra; `-f` đang chờ dòng mới.

Trình tự điều tra đầu tiên nên là:

```bash
docker context show
docker compose ps -a
docker compose config --services
docker compose logs --tail=20 api
```

Sau đó mới xem container metadata, ứng dụng logging config hoặc logging driver.

### 11.3. Log có thể chứa stdout, stderr nhưng không tự hiển thị health probe

Nếu healthcheck thất bại:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

Điều này giúp phân biệt:

- Ứng dụng trả 200 cho request nghiệp vụ nhưng healthcheck test gọi sai port.
- Healthcheck chạy lệnh thiếu binary (`curl` không có trong image).
- API trả 503 vì Redis/DB mất kết nối.
- Container ở trạng thái `starting`, chưa đủ ngưỡng để coi là unhealthy.

Đừng sửa log format khi vấn đề thật là healthcheck sai lệnh; và đừng sửa healthcheck khi ứng dụng thực sự lỗi DB.

### 11.4. Log mức ERROR không phải luôn là nguyên nhân gốc

Một lỗi kết nối Redis trong API có thể là **hệ quả** của Redis đã bị dừng 10 giây trước đó. Nếu chỉ đọc log API, bạn sẽ thấy lỗi ở API mà không thấy sự kiện nguyên nhân ở `cache`. Hãy mở cửa sổ thời gian trước khi API lỗi, rồi đối chiếu các service liên quan.

Ngược lại, đọc mọi log không giới hạn có thể gây quá tải thông tin. Chỉ mở rộng theo giả thuyết đã xuất hiện từ bằng chứng.

## 12. Quy trình chẩn đoán theo ba chiều: service, time, lines

### 12.1. Từ một triệu chứng cụ thể

Giả sử một người dùng báo: “`/ok` trả 503 vào khoảng 09:02 UTC+07:00, request ID `REQ-731`”.

Một quy trình gọn:

```mermaid
flowchart TD
    Inc["Báo lỗi: 503, request ID, giờ"]
    Context["Xác minh project / Engine<br/>docker compose ps -a"]
    API["Log API: --since, --until<br/>--tail, --timestamps"]
    Related{"API có báo dependency?"}
    Cache["Đọc thêm cache/DB<br/>cùng time window"]
    App["Nếu lỗi code/request:<br/>xem event cùng request_id"]
    Health["Đối chiếu healthcheck<br/>và trạng thái container"]
    Act["Kết luận + kiểm chứng fix<br/>không xóa volume"]
    Inc --> Context --> API --> Related
    Related -->|"Có"| Cache --> Health
    Related -->|"Không"| App --> Health
    Health --> Act
```

Trong ví dụ, cửa sổ khoảng 09:00–09:05 UTC+07:00 tương đương 02:00–02:05 UTC. Người điều tra có thể chạy (sửa ngày cho đúng sự cố):

```bash
docker compose logs \
  --since="2026-11-30T02:00:00Z" \
  --until="2026-11-30T02:05:00Z" \
  --timestamps --no-color \
  api
```

Nếu API ghi `cache_unavailable`, mở rộng sang Redis trong **cùng cửa sổ**:

```bash
docker compose logs \
  --since="2026-11-30T02:00:00Z" \
  --until="2026-11-30T02:05:00Z" \
  --timestamps --no-color \
  api cache
```

Nếu muốn grep request ID:

```bash
docker compose logs --since=30m --tail=500 --no-color api \
  | grep 'REQ-731'
```

**Không dùng request ID duy nhất làm điều kiện thời gian:** nếu log vượt retention hoặc bị cắt bởi `--tail` quá nhỏ, grep không tìm thấy không có nghĩa request chưa xảy ra.

### 12.2. Mức thu thập tăng dần

| Vòng điều tra | Phạm vi | Mục đích |
|---|---|---|
| 1 | `--tail=20 api` | Biết API đang báo gì gần nhất |
| 2 | `--since=10m --tail=100 api` | Thu hẹp thời gian lỗi |
| 3 | `--since=10m --tail=100 api cache` | So sánh API với dependency |
| 4 | `--timestamps --since=... --until=...` | Tái hiện thứ tự sự kiện với mốc tuyệt đối |
| 5 | `--index=2 worker` hoặc container ID cụ thể | Tìm lỗi chỉ ảnh hưởng một replica |
| 6 | `docker inspect .State.Health` và DB/Redis probe thật | Xem health và service readiness ngoài log ứng dụng |
| 7 | Collector/central log có retention dài | Điều tra lịch sử vượt phạm vi container hiện có |

Đây là **khung hướng dẫn**, không bắt buộc làm đủ bảy vòng cho một lỗi nhỏ. Nếu đã thấy rõ `port is already allocated` trong output của `up`, không cần đọc hàng nghìn dòng log DB để giải thích.

## 13. Lưu và chia sẻ log khi cần bằng chứng incident

### 13.1. Thu gọn một cửa sổ thành artifact

Ví dụ trên Bash/Zsh:

```bash
docker compose logs --no-color --timestamps \
  --since="2026-11-30T02:00:00Z" \
  --until="2026-11-30T02:10:00Z" \
  api cache > incident-api-cache.log
```

File `incident-api-cache.log` sẽ được tạo **ở thư mục người học thực thi lệnh**. Đây chỉ là ví dụ; phải thay timestamp và service theo sự cố thật.

Trên PowerShell:

```powershell
docker compose logs --no-color --timestamps --since="2026-11-30T02:00:00Z" --until="2026-11-30T02:10:00Z" api cache | Out-File -FilePath incident-api-cache.log -Encoding utf8
```

**Bảo mật:** trước khi lưu, chia sẻ hoặc upload log, áp dụng chính sách bảo vệ dữ liệu, rà soát secrets/PII và chỉ cấp quyền xem cho người được phép. `--no-color` chỉ bỏ mã màu, **không tự redaction**.

### 13.2. Kèm metadata tối thiểu

Một mẫu ghi chú incident tốt:

```text
Project: compose-logs-lab
Docker context / Engine: <tên được xác minh>
Services: api, cache
Window: 2026-11-30T02:00:00Z..02:10:00Z
Command: docker compose logs --no-color --timestamps --since=... --until=... api cache
Symptom: HTTP 503 /ok
Request ID: REQ-DEMO-42
Container IDs / image tags: <giá trị được xác minh>
Health status: <đọc từ compose ps và inspect>
Notes: logs có thể bị rotation; không đính kèm secret
```

Đặt `<...>` là **placeholder cần thay**, không phải dữ liệu để chạy. Khi có nhiều người phân tích, metadata này giúp tránh nhầm Engine, project, thời gian và phiên bản container.

### 13.3. Không biến logs thành nguồn rò rỉ

- Không ghi plaintext password, access token, session cookie, private key hoặc connection string có mật khẩu.
- Không ghi toàn bộ HTTP headers/body theo mặc định.
- Gắn request ID/trace ID, mã lỗi, lớp exception và mốc thời gian thay cho việc dump dữ liệu nhạy cảm.
- Giới hạn thời gian lưu, quyền truy cập, nơi truyền và phạm vi chia sẻ.
- Không bật DEBUG log vô hạn trên hệ có dữ liệu thật mà chưa đánh giá chi phí, bảo mật và retention.
- Với việc cần điều tra dài hạn, dùng log collection/central storage phù hợp và chính sách audit/rotation rõ ràng.

## 14. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| `docker compose logs api` không có dòng nào | Sai project/Engine, app không ghi stdout, container chưa tạo | `context show`, `ps -a`, output `up`, logging driver |
| Chỉ thấy Redis, không thấy API | Chưa chọn đúng service hoặc API chưa start | `config --services`, `ps -a`, logs API |
| Log quá nhiều khiến terminal khó dùng | Không giới hạn tail/service/time | Bắt đầu `--tail=20 api`, rồi `--since=10m` |
| `--tail=10` vẫn trả 30 dòng | API có 3 replica | `--tail` áp dụng cho **mỗi container** |
| `--since=5m` trả rỗng | Không có log mới, timezone/clock sai hoặc container đã thay | Xem `--timestamps`/`ps -a`/retention; nới mốc có lý do |
| `--until` làm mất log vừa xuất hiện | Cửa sổ kết thúc trước thời điểm hiện tại | Kiểm tra mốc kết thúc và UTC offset |
| Lọc theo request ID không thấy | App không ghi ID, tail quá nhỏ hoặc nhầm service | Kiểm tra log raw, correlation propagation, time window |
| `logs -f` im lặng | Chưa có event mới, app buffering hoặc viewer sai project | Gửi request lab, kiểm tra `python -u`/flush, `ps` |
| Chỉ replica 2 lỗi nhưng logs trộn | Chưa chọn index/container cụ thể | `logs --index=2 worker`, đối chiếu container IDs |
| Parser JSON lỗi | Có prefix Compose hoặc timestamp phía trước JSON | `--no-log-prefix --no-color` cho một nguồn JSON Lines |
| API unhealthy nhưng logs sạch | Health probe lỗi không tự đi vào stdout app | `docker inspect .State.Health` |
| Sau `down` không xem được log cũ | Container đã xóa; log cục bộ không còn | Collector/retention/artifact đã lưu trước khi dọn |
| Log file trên host phình lớn | `json-file` chưa cấu hình rotation | Đặt `logging.options`/daemon policy phù hợp, recreate có kế hoạch |
| `docker compose logs` không đọc được remote logs | Driver/plugin/cache không hỗ trợ hoặc retention đã hết | Inspect LogConfig; xem hệ thống log từ xa theo quy định |
| Lỗi `port already allocated` nhưng app logs trống | Container chưa start được | Đọc stderr của `up`, `ps -a` và Engine events |
| Lỗi trong worker nhưng API bình thường | Tách nhầm hai luồng khác nhau | Đọc `worker` theo index/time và queue dependencies |
| Chia sẻ log xong lộ credential | App log raw header/query/URI, chưa redact | Sửa logging code, kiểm soát quyền, xoay secret nếu bị lộ |
| Tăng `--tail` nhưng vẫn thiếu lịch sử | Log đã rotation hoặc container cũ đã bị remove | Dùng retention/collector; không thể khôi phục bằng tail |
| Cấu hình logging mới không áp dụng | Chỉ restart container, chưa recreate | Inspect HostConfig.LogConfig, deploy/recreate có kiểm soát |
| Dữ liệu Redis mất sau cleanup | Dùng `down -v` nhầm | Kiểm tra backup; không dùng `-v` khi chỉ muốn dọn container |

### 14.1. Lệnh kiểm tra nhanh, ít rủi ro

```bash
docker context show
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=20 api
docker compose logs --since=10m --tail=100 --timestamps api cache
docker info --format '{{.LoggingDriver}}'
```

Không chạy `docker compose down`, `down -v`, `docker system prune` hoặc xóa volume chỉ để giải quyết chuyện log quá nhiều trên terminal. Thay vào đó, giới hạn truy vấn và cấu hình retention đúng nơi.

## 15. Checklist theo dõi log cho Docker Compose stack

1. **Đúng Docker Engine chưa?** Kiểm tra `docker context show` và Engine name.
2. **Đúng project chưa?** Xác nhận `-p`/`COMPOSE_PROJECT_NAME`/Compose `name`.
3. **Service nào liên quan?** Bắt đầu với `api` hoặc service xảy ra triệu chứng, mở rộng theo dependency.
4. **Container đã được tạo chưa?** Dùng `docker compose ps -a`, không dựa vào `ps` mặc định.
5. **Cần bao nhiêu dòng?** Bắt đầu `--tail=20` hoặc `50`, rồi tăng có chủ đích.
6. **Lỗi xảy ra khi nào?** Dùng `--since`/`--until`, ưu tiên RFC3339 có offset khi cần chia sẻ điều tra.
7. **Có cần quan sát trực tiếp không?** `--follow --tail=0` khi chuẩn bị tái hiện lỗi.
8. **Có nhiều replica không?** Nhớ `--tail` theo từng container và `--index`.
9. **Có cần so sánh container không?** Giữ prefix và bật `--timestamps`.
10. **Có cần parse JSON Lines không?** Chọn `--no-color --no-log-prefix` khi phù hợp.
11. **Đã có request ID/trace ID chưa?** Tránh suy nhân-quả chỉ từ thứ tự dòng.
12. **App có thực sự ghi stdout/stderr không?** Kiểm tra buffering/log file nội bộ.
13. **Healthcheck được đọc riêng chưa?** `docker inspect .State.Health` không trùng app log.
14. **Logging driver và retention là gì?** Xem cấu hình thực tế của container; không mặc định lịch sử tồn tại mãi.
15. **Đừng xóa container trước khi cần bằng chứng log**, nhất là one-off job có `--rm`.
16. **Bảo vệ secrets và dữ liệu cá nhân** khi ghi, lưu và chia sẻ log.
17. **Không chỉnh file log nội bộ Docker bằng tay**; dùng cấu hình driver/collector được hỗ trợ.
18. **Kết luận bằng cả log và phép thử thực tế**, không chỉ một dòng INFO “started”.
19. **Đối với CI/test**, lưu log có giới hạn, exit code và metadata phiên bản khi bài kiểm thử thất bại.
20. **Không làm mất named volume** chỉ để xử lý lỗi quan sát/chẩn đoán.

## 16. Bài tập tự kiểm tra

### Câu 1 — Lọc một service

Project có `edge`, `api`, `db` và `cache`. Bạn chỉ muốn xem 30 dòng gần nhất của API. Lệnh nào phù hợp?

**Đáp án:** `docker compose logs --tail=30 api`. Chỉ định service trước, không cần in log của toàn bộ stack.

### Câu 2 — Tail trên nhiều replica

Service `worker` có 4 container. Bạn chạy `docker compose logs --tail=10 worker`. Số dòng log có thể lên đến bao nhiêu?

**Đáp án:** Có thể **40 dòng log** nếu cả 4 container đều có ít nhất 10 dòng, chưa tính phần định dạng. `--tail` áp dụng theo container.

### Câu 3 — Theo dõi chỉ dòng mới

Bạn chuẩn bị tái hiện một lỗi HTTP và muốn xem đúng những event mới của API. Lệnh nào hữu ích?

**Đáp án:** `docker compose logs -f --tail=0 api`. Khi xong nhấn `Ctrl+C` để thoát viewer; không cần dừng container.

### Câu 4 — Since khác tail thế nào?

`--since=10m` và `--tail=10` có cùng nghĩa không?

**Đáp án:** Không. `--since=10m` chọn log từ **10 phút gần đây**; `--tail=10` chọn **10 dòng cuối mỗi container**. Có thể kết hợp để giới hạn cả thời gian và số dòng.

### Câu 5 — Lọc một cửa sổ lịch sử

Một incident xảy ra trong khoảng 02:00–02:15 UTC. Bạn muốn có câu lệnh tái hiện được sau một tuần. Nên dùng `--since=15m` hay timestamp tuyệt đối?

**Đáp án:** Dùng `--since="...T02:00:00Z" --until="...T02:15:00Z"` với ngày cụ thể. Khoảng tương đối sẽ dịch chuyển khi chạy lại.

### Câu 6 — UTC và UTC+7

Hai timestamp `2026-11-30T02:00:00Z` và `2026-11-30T09:00:00+07:00` có biểu diễn cùng thời điểm không?

**Đáp án:** Có. Một mốc UTC 02:00 tương đương 09:00 ở UTC+07:00; luôn ghi offset để tránh hiểu nhầm.

### Câu 7 — Chọn replica thứ hai

Worker scale thành ba replica, nhưng chỉ replica thứ hai báo lỗi. Lệnh nào giới hạn đúng container đó?

**Đáp án:** `docker compose logs --index=2 --tail=100 worker`, sau khi xác minh số replica và đúng project.

### Câu 8 — Vì sao parser JSON lỗi?

App in một JSON object trên mỗi dòng, nhưng bộ parse báo ký tự đầu dòng không phải `{`. Bạn vừa gọi `docker compose logs api`. Có thể nguyên nhân gì?

**Đáp án:** Prefix container do Compose chèn trước dòng. Dùng `docker compose logs --no-log-prefix --no-color api` cho một nguồn JSON Lines, và không thêm `--timestamps` nếu parser cần bắt đầu trực tiếp bằng `{`.

### Câu 9 — Healthcheck unhealthy nhưng logs không có lỗi

API có healthcheck thất bại, nhưng `docker compose logs --tail=100 api` không thấy probe output. Nên xem đâu?

**Đáp án:** `docker inspect <container-id> --format '{{json .State.Health}}'`. Healthcheck metadata không mặc nhiên được chuyển thành log ứng dụng.

### Câu 10 — Log bị mất sau down

Bạn chạy `docker compose down` rồi muốn xem log 2 giờ trước của các container đã bị xóa. Tăng `--tail=all` có giúp không?

**Đáp án:** Không đảm bảo, thường không. Container/log history cũ có thể không còn được đọc qua Compose. Cần capture trước khi dọn hoặc có hệ thống aggregation/retention.

### Câu 11 — Logging driver none

Service khai báo `logging: {driver: none}`. Lệnh `docker compose logs api` có lấy stdout/stderr lịch sử từ Docker logging driver không?

**Đáp án:** Không. Driver `none` không lưu log stdout/stderr theo cơ chế Docker log đọc local này. Muốn quan sát, phải thay chính sách logging rồi tạo container phù hợp.

### Câu 12 — Rotation và --tail

API log rất nhiều; driver chỉ giữ tổng một số file đã rotation. Bạn chạy `--tail=10000` để tìm một lỗi tuần trước. Có bảo đảm không?

**Đáp án:** Không. `--tail` không vượt qua retention và không khôi phục phần log đã bị rotate. Dùng log collector/backup đã có nếu cần lịch sử dài.

### Câu 13 — Sai Docker context

Một người ở laptop gọi `docker compose logs api` không thấy lỗi; người khác dùng remote Engine lại thấy API đang 503. Có thể do đâu?

**Đáp án:** Hai người đang xem **Docker contexts/Engines khác nhau**, dù project cùng tên. Kiểm tra `docker context show`, Engine name và project.

### Câu 14 — Log cho thấy cache lỗi, có nên restart API ngay?

API ghi `cache_unavailable` lúc Redis đang stop, trong khi API vẫn Up. Có nên ngay lập tức `docker compose restart api` mà chưa xem Redis?

**Đáp án:** Không. Trước hết xem log/trạng thái `cache` và phép thử kết nối; sửa đúng dependency. Restart API có thể tạo gián đoạn không cần thiết và không sửa Redis đang tắt.

### Câu 15 — Chia sẻ log không có mã màu đã an toàn chưa?

Bạn dùng `docker compose logs --no-color api > report.log` rồi định gửi file ra bên ngoài. `--no-color` đã tự xóa secrets/PII chưa?

**Đáp án:** Chưa. Nó chỉ bỏ màu ANSI. Cần không ghi dữ liệu nhạy cảm từ đầu, kiểm tra/redact theo chính sách và chỉ chia sẻ tới người được phép.

---

## Tài liệu tham khảo

- [Docker Docs — docker compose logs: service, --follow, --tail, --since, --until, --timestamps, --index](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker compose ps và --all](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/)
- [Docker Docs — Local logging driver và log rotation](https://docs.docker.com/engine/logging/drivers/local/)
- [Docker Docs — JSON-file logging driver](https://docs.docker.com/engine/logging/drivers/json-file/)
- [Docker Docs — Dual logging cho remote drivers](https://docs.docker.com/engine/logging/dual-logging/)
- [Docker Docs — Inspect container health state](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Docs — Compose services: logging và healthcheck](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)

**Ghi nhớ:** để theo dõi log của một stack nhiều container mà không bị nhiễu, hãy xác minh **đúng Docker Engine/project**, chọn **đúng service**, giới hạn **số dòng bằng `--tail`**, khoanh **thời gian bằng `--since`/`--until`** và dùng **`--follow`** khi cần xem event mới. Khi service có nhiều replica, `--tail` tính **theo container** và `--index` giúp chọn đúng replica. Giữ prefix/timestamp để so sánh nguồn, dùng request ID để liên kết sự kiện, kiểm tra healthcheck riêng và hiểu giới hạn của logging driver/rotation. Log chỉ hữu ích khi ứng dụng thực sự ghi stdout/stderr **mà không làm lộ dữ liệu nhạy cảm**, và không phải lý do để dừng hoặc xóa dữ liệu của stack.
