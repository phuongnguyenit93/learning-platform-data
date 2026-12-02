# Điều tra crash loop, exit code và container bị thiếu bộ nhớ

## 1. Tình huống: container liên tục restart, biến mất hoặc bất ngờ bị kill

Một stack Docker Compose có API, gateway, PostgreSQL, Redis và worker đang phục vụ bình thường. Sau khi cập nhật image, một container API bắt đầu hiện `Restarting`, log chỉ có vài dòng rồi mất; lần khác một worker đột ngột `Exited (137)`. Có người kết luận ngay là “Docker thiếu RAM” và tăng giới hạn bộ nhớ, nhưng sự cố vẫn lặp lại.

Các hiện tượng này **không đồng nghĩa với nhau**:

- **Crash:** tiến trình chính trong container kết thúc bất thường, có thể vì exception, lỗi cấu hình, signal hoặc lỗi native code.
- **Crash loop/restart loop:** tiến trình chết nhiều lần và được **restart policy** hoặc cơ chế điều phối tạo/chạy lại.
- **Exit code:** mã kết thúc được ghi nhận cho tiến trình/container, giúp thu hẹp giả thuyết nhưng thường **chưa đủ để xác định nguyên nhân gốc**.
- **Out of memory (OOM):** tiến trình/container gặp áp lực bộ nhớ. Linux kernel/cgroup có thể kill tiến trình, nhưng cũng có trường hợp chương trình ném `MemoryError`/lỗi cấp phát rồi tự thoát.
- **Unhealthy:** healthcheck thất bại đủ ngưỡng trong khi container **có thể vẫn chạy**; Docker Engine không mặc định restart chỉ vì unhealthy.

Để điều tra đúng, người vận hành phải kết hợp **trạng thái**, **exit code**, **restart count**, **log ứng dụng**, **healthcheck**, **giới hạn tài nguyên** và **sự kiện Engine**.

Bài thuộc chương **Quan sát và chẩn đoán** của module **DEVOPS_DOCKER_COMPOSE**. Sau bài học, bạn sẽ có một quy trình ít phá dữ liệu để tìm nguyên nhân crash loop trong stack đa container, phân biệt exit `137` do OOM với `SIGKILL` chủ động, và thực hành các tình huống có kiểm soát bằng Docker Compose.

> **Điểm mấu chốt:** **Exit 137 không tự chứng minh OOM.** Hãy đối chiếu `.State.OOMKilled`, `docker events`, `HostConfig.Memory` và tình huống xảy ra trước khi đưa ra kết luận.

## 2. Chuỗi bằng chứng nên thu thập trước khi sửa lỗi

```mermaid
flowchart TD
    S["Triệu chứng: API 502 / container Restarting / Exited"]
    C["Đúng Docker Engine và Compose project?"]
    PS["docker compose ps -a<br/>trạng thái + exit"]
    INS["docker inspect container<br/>State / RestartCount / HostConfig"]
    LOG["docker compose logs<br/>thời gian và service"]
    EVENTS["docker events<br/>die / restart / oom / kill"]
    DEC{"Phân loại bằng chứng"}
    APP["Lỗi ứng dụng/config/permission"]
    MEM["Cgroup/host OOM hoặc memory allocation"]
    SIG["Stop/kill/signal/rollout"]
    HEALTH["Unhealthy nhưng process vẫn sống"]
    FIX["Sửa đúng nguyên nhân<br/>kiểm chứng lại và bảo vệ dữ liệu"]
    S --> C --> PS --> INS
    INS --> LOG --> EVENTS --> DEC
    DEC --> APP --> FIX
    DEC --> MEM --> FIX
    DEC --> SIG --> FIX
    DEC --> HEALTH --> FIX
```

Trong thực tế, bạn không cần chạy hết mọi lệnh nếu đã có bằng chứng quyết định. Nhưng **đừng bắt đầu bằng cách xóa container, xóa volume hoặc recreate hàng loạt**: các thao tác đó có thể xóa log/trạng thái của container thế hệ cũ, khiến mất dữ kiện quan trọng.

### 2.1. Kiểm tra đúng nơi mình đang điều khiển

Từ thư mục chứa `compose.yaml`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
```

- `docker compose version`: phiên bản Compose CLI.
- `docker context show` và `docker info`: Engine mà CLI hiện đang kết nối.
- `docker compose config --quiet`: kiểm tra mô hình YAML hợp lệ, **không** kiểm tra runtime hay memory.
- `docker compose ps -a`: hiển thị **cả container đã thoát**; chỉ dùng `ps` mặc định có thể bỏ sót service bị crash.
- Tên project phụ thuộc `-p`, `COMPOSE_PROJECT_NAME`, `name` trong Compose và các quy tắc khác; hãy xác minh project đang điều tra.

Nếu stack dùng project name cụ thể, phải dùng **nhất quán** ở mọi lệnh:

```bash
docker compose -p checkout-test ps -a
docker compose -p checkout-test logs --tail=50 api
```

`checkout-test` là tên ví dụ. Dùng nhầm context hoặc project có thể dẫn tới nhìn một stack khỏe mạnh trong khi sự cố xảy ra ở Engine khác.

### 2.2. Đừng để restart policy che mất lỗi

Container có `restart: always` hoặc `unless-stopped` có thể tự khởi động lại quá nhanh. Lệnh `docker compose ps` tại một thời điểm chỉ cho thấy `Up 2 seconds`, khiến bạn tưởng hệ thống ổn.

Hãy xem:

```bash
docker compose ps -a
docker compose ps --all --format json
docker compose logs --since=10m --tail=100 --timestamps api
```

`ps --format json` có thể cho thấy `State`, `Health`, `ExitCode` cùng container/project/service trong những bản Compose hỗ trợ. **ExitCode được trình bày trên một container đang chạy có thể là giá trị cũ hoặc mặc định**, không nên đọc nó như mã lỗi của một lần chết đang xảy ra; kết hợp với trạng thái hiện tại và metadata `StartedAt`/`FinishedAt`.

## 3. Exit code: đọc như dấu hiệu, không coi là chẩn đoán cuối cùng

### 3.1. Exit code đến từ đâu?

Một container thường kết thúc khi **PID 1 (tiến trình chính)** kết thúc. Docker Engine lưu mã kết thúc vào `.State.ExitCode` của container. Mã có thể đến từ:

- Chương trình chủ động `exit(N)` hoặc `sys.exit(N)`.
- Một exception không được xử lý và runtime thoát mã khác 0.
- Shell wrapper trả mã của lệnh cuối hoặc mã mà script chọn.
- Tiến trình bị kết thúc bởi signal.
- Lỗi start/exec/config khiến container không chạy được đúng chương trình mong muốn.

Trên Unix/Linux, shell thường biểu diễn quá trình chết vì signal bằng **128 + số signal**. Đây là **quy ước thường gặp**, không phải bằng chứng chắc chắn signal đó thực sự đã được phát; chương trình cũng có thể tự `exit(137)`.

### 3.2. Bảng diễn giải thường gặp

| Exit code | Giả thuyết thường gặp | Bằng chứng cần kiểm tra thêm |
|---|---|---|
| `0` | Kết thúc thành công, đặc biệt với job một lần | Service có phải công việc hữu hạn không? Nếu là web server thì kết thúc 0 vẫn có thể là bất thường về vận hành |
| `1` | Lỗi ứng dụng tổng quát | Exception, config thiếu, permission, connection, lỗi start |
| `2` | Lỗi cú pháp/tham số theo convention của chương trình | Help/log/entrypoint của image cụ thể |
| `42` | Mã do ứng dụng **tự quy ước**; dùng trong lab | Đọc nguồn chương trình và log trước khi thoát |
| `126` | Thường là command tồn tại nhưng không thể thực thi trong môi trường shell | Permission trên file, shebang, kiến trúc image, path/entrypoint |
| `127` | Thường là command không tìm thấy trong shell | Sai executable, PATH, image thiếu package, file mount che lấp binary |
| `130` | Thường liên quan `SIGINT` (2) | Có nhấn Ctrl+C/kill signal không? |
| `137` | Thường liên quan `SIGKILL` (9) | **OOMKilled true/false**, `docker events`, stop timeout, kill thủ công, host OOM |
| `139` | Thường liên quan `SIGSEGV` (11) | Native library/driver, core dump theo policy, runtime logs, host architecture |
| `143` | Thường liên quan `SIGTERM` (15) | Compose stop/down/recreate, deploy, graceful shutdown của process |

**Cẩn thận với 125/126/127:** một số mã lỗi này có thể là **mã của CLI `docker run`/launcher**, chứ không nhất thiết là `.State.ExitCode` của một container đã chạy. Luôn phân biệt **CLI báo lỗi** và **container đã tạo rồi tiến trình thoát**.

### 3.3. Tại sao 137 không được đồng nhất với OOM?

```mermaid
flowchart TD
    E["Container Exited (137)"]
    K["Tiến trình chính có thể đã nhận SIGKILL"]
    O{"Inspect .State.OOMKilled?"}
    Y["True: bằng chứng Docker ghi nhận OOM kill<br/>kiểm tra cgroup, memory, events"]
    N["False: không đủ bằng chứng OOM container<br/>xem kill/stop timeout/host"]
    H["Đối chiếu events, logs,<br/>thời điểm, resource limit"]
    E --> K --> O
    O -->|"true"| Y --> H
    O -->|"false"| N --> H
```

Những nguyên nhân có thể tạo exit `137`:

1. **Container bị OOM kill** vì vượt giới hạn bộ nhớ cgroup.
2. Người vận hành gọi `docker kill -s SIGKILL` hoặc `docker compose kill -s SIGKILL`.
3. `docker compose stop` đã gửi `SIGTERM` nhưng process không thoát trong `stop_grace_period`, nên bị gửi `SIGKILL`.
4. Container bị kill trong sự cố daemon/host hoặc bởi công cụ quản lý khác.
5. Ứng dụng tự thoát với mã `137`, không có signal nào; ít phổ biến hơn nhưng hoàn toàn có thể.

Do đó, **chỉ một dòng `Exited (137)` không phải kết luận “thiếu RAM”**. Kiểm tra `.State.OOMKilled` và sự kiện `oom` sẽ tăng độ tin cậy; với host OOM hoặc container có nhiều process, diễn giải vẫn cần bối cảnh kernel/cgroup.

### 3.4. Exit 143 không đồng nghĩa ứng dụng lỗi

Khi Compose dừng container, mặc định nó thường gửi `SIGTERM` rồi chờ tiến trình xử lý. Một process kết thúc vì signal đó có thể có exit `143`; nếu ứng dụng bắt signal và kết thúc bình thường, exit có thể là `0` hoặc mã do ứng dụng chọn.

Nếu `FinishedAt` trùng với thời điểm deploy, `docker compose down` hoặc người quản trị stop container, hãy kiểm tra **lifecycle event** trước khi dán nhãn crash. Mã 143 sau một lần graceful stop có thể hoàn toàn bình thường.

## 4. Đọc trạng thái chính xác bằng docker inspect

### 4.1. Những field đáng quan sát

| Trường | Nội dung | Cách diễn giải |
|---|---|---|
| `.State.Status` | `created`, `running`, `restarting`, `exited`, ... | Trạng thái hiện tại |
| `.State.Running` | Tiến trình container hiện đang chạy? | Không nói được độ khỏe của API |
| `.State.Restarting` | Container đang trong quá trình restart? | Có thể đang vào vòng restart |
| `.State.ExitCode` | Mã kết thúc gần nhất | Chỉ diễn giải cùng thời điểm và lịch sử |
| `.State.OOMKilled` | Engine ghi nhận có process bị OOM kill từ lần start tương ứng | **Bằng chứng OOM**, nhưng không thay điều tra nguyên nhân |
| `.State.StartedAt` | Mốc bắt đầu gần nhất | Giúp đo thời gian sống giữa hai lần lỗi |
| `.State.FinishedAt` | Mốc kết thúc gần nhất | So với log và events |
| `.State.Error` | Lỗi runtime/Engine được ghi nhận nếu có | Thường rỗng ngay cả khi app exit 1 |
| `.RestartCount` | Số lần restart được Engine ghi nhận cho container | Nhìn tổng quan vòng restart; không coi là metric vĩnh viễn |
| `.HostConfig.RestartPolicy` | Chính sách restart thực tế của container | So sánh với YAML hiện hành |
| `.HostConfig.Memory` | Giới hạn memory hard theo byte; 0 thường là không có giới hạn cgroup được cấu hình qua trường đó | So với nhu cầu ứng dụng và host |
| `.HostConfig.MemorySwap` | Giới hạn memory+swap nếu dùng | Cần hiểu cấu hình swap/cgroup của Engine |
| `.State.Health` | Kết quả healthcheck khi có khai báo | Tách unhealthy khỏi exited/OOM |

### 4.2. Lấy ID kể cả container đã exited

Trên Bash/Zsh:

```bash
id="$(docker compose ps -a -q api)"

# Chỉ dùng inspect nếu id không rỗng.
docker inspect "$id" --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} RestartCount={{.RestartCount}}'
```

Nếu container chưa được tạo hoặc đã bị xóa, biến `id` rỗng; không chạy `docker inspect` với ID rỗng. Trước tiên xem output `docker compose up` và `ps -a`.

Trên PowerShell:

```powershell
$id = docker compose ps -a -q api
if ($id) {
    docker inspect $id --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} RestartCount={{.RestartCount}}'
}
```

### 4.3. Xem chi tiết thời điểm và lỗi runtime

```bash
docker inspect "$id" --format \
  'Started={{.State.StartedAt}} Finished={{.State.FinishedAt}} Error={{json .State.Error}}'
docker inspect "$id" --format \
  'RestartPolicy={{json .HostConfig.RestartPolicy}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}'
```

Đối chiếu với:

```bash
docker compose logs --since=15m --tail=200 --timestamps api
docker compose ps -a
```

**Đừng xem `RestartCount` như một bộ đếm toàn lịch sử của service.** Khi container bị recreate hoặc xóa, container mới có ID và bộ đếm mới. Muốn theo dõi restart lâu dài cần monitoring/events/collector có retention phù hợp.

### 4.4. Trạng thái container là một “ảnh chụp” tại thời điểm đọc

Với `restart: always`, trong khoảng giữa hai lần crash container có thể báo `running`. `.State.ExitCode` hoặc `.State.OOMKilled` có thể phản ánh trạng thái từ vòng chạy trước hoặc reset theo phiên bản/runtime và thời điểm bắt đầu lại.

Để không mất dữ kiện:

1. Ghi container ID, `StartedAt`, `FinishedAt` và thời điểm truy vấn.
2. Chụp `RestartCount` và log trong cửa sổ lỗi.
3. Đối chiếu `docker events` nếu còn sự kiện.
4. Tránh recreate trước khi thu thập thông tin cần thiết.
5. Khi nghi OOM trong một vòng restart nhanh, có thể cần telemetry/cgroup monitoring bên ngoài container.

## 5. Crash loop và các restart policies

### 5.1. Chính sách restart điều khiển việc “lặp”

```yaml
services:
  api:
    image: your-api-image:approved
    restart: unless-stopped
```

Compose có những lựa chọn chính:

| `restart` | Hành vi cơ bản | Cảnh báo |
|---|---|---|
| `"no"` | Không tự restart khi tiến trình kết thúc | Phù hợp migration/test job một lần cần giữ exit code |
| `on-failure` | Restart khi exit khác 0 | Có thể tạo vòng lỗi vô hạn nếu config thiếu |
| `"on-failure:3"` | Tối đa số lần retry restart theo Engine | Hữu ích khi thử nghiệm/kiểm soát phạm vi |
| `always` | Restart dù tiến trình kết thúc thành công hay lỗi, theo chính sách Engine | Không thích hợp cho job hữu hạn |
| `unless-stopped` | Tương tự always nhưng tôn trọng trạng thái dừng chủ động theo quy tắc Engine | Thích hợp một số service chạy dài hạn, không thay monitoring |

**Chi tiết quan trọng từ Docker Docs:** restart policy chỉ có hiệu lực sau khi container đã **start thành công** (Docker mô tả quá trình chạy ít nhất khoảng 10 giây để daemon bắt đầu giám sát). Vì vậy ứng dụng chết ngay lập tức có thể biểu hiện khác một ứng dụng chạy 12 giây rồi chết. Lab dùng khoảng 12 giây để thấy restart policy một cách rõ hơn.

`restart` của service trong Compose **khác** `depends_on.<dependency>.restart: true`. Tùy chọn thứ hai liên quan tới các thao tác Compose chủ động trên dependency, không phải một cơ chế auto-restart khi dependency unhealthy.

### 5.2. Healthcheck unhealthy không tự kích hoạt restart policy

```yaml
services:
  api:
    image: python:3.12-alpine
    restart: on-failure
    healthcheck:
      test: ["CMD", "python", "-c", "raise SystemExit(1)"]
      interval: 5s
      retries: 2
```

Đây là **mẫu minh họa unhealthy**, không dùng cho ứng dụng thật. Healthcheck liên tục exit `1`, nhưng process chính của service có thể vẫn sống. Docker đánh dấu `unhealthy` sau đủ lượt thất bại; `restart: on-failure` **không** tự restart chỉ vì probe trả nonzero.

Phân biệt:

- **Exit code của healthcheck**: đầu ra của một lệnh phụ dùng để đo health.
- **Exit code của PID 1/container**: trạng thái kết thúc của tiến trình chính.
- **Restart policy**: thường phản ứng với việc container/process chính kết thúc theo quy tắc Engine.

**Không** chẩn đoán một container `Up (unhealthy)` như một crash loop khi `RestartCount=0` và PID 1 vẫn chạy.

### 5.3. Cần sửa nguyên nhân, không chỉ tăng restart attempts

Nếu API crash vì sai `DB_HOST`, secret không đọc được, binary không tồn tại hoặc migration chưa chạy, tăng `on-failure:3` lên `always` chỉ khiến lỗi được lặp lại nhanh hơn và log bị nhiễu.

Quy trình đúng:

1. Giữ log và trạng thái hiện tại.
2. Xem lỗi ngay **trước mỗi lần exit**.
3. Kiểm tra image/tag/digest, `command`/`entrypoint`, environment, secrets/mounts, network và DB readiness.
4. Sửa nguyên nhân hoặc rollback release có kế hoạch.
5. Kiểm chứng runtime, readiness và endpoint nghiệp vụ, không chỉ thấy container `Up`.

## 6. Thiếu bộ nhớ: container OOM khác host OOM và app MemoryError

### 6.1. Bộ nhớ trong Docker có nhiều ranh giới

```mermaid
flowchart TD
    Host["Docker host / VM<br/>RAM + swap giới hạn"]
    CG["Container cgroup<br/>memory.max / swap settings"]
    P["Process ứng dụng<br/>heap + stack + native + buffers"]
    A["App cấp phát thất bại<br/>MemoryError / allocation error"]
    K["Kernel OOM killer<br/>có thể gửi SIGKILL"]
    Host --> CG --> P
    P --> A
    P --> K
```

Có ít nhất ba kiểu cần phân biệt:

1. **Container cgroup OOM:** container vượt hard memory limit đã cấu hình; kernel có thể kill process của cgroup. Docker thường ghi nhận OOM state/event.
2. **Host OOM:** cả host/VM chịu áp lực bộ nhớ nghiêm trọng; kernel có thể kill một process bất kỳ. Container có thể bị ảnh hưởng dù cấu hình riêng có giới hạn hoặc không.
3. **Application allocation failure:** runtime báo `MemoryError`, `OutOfMemoryError`, `ENOMEM` hoặc lỗi cấp phát; chương trình có thể tự thoát nonzero **mà không bị SIGKILL**. Khi đó `OOMKilled` có thể là `false`.

Với Docker Desktop, giới hạn RAM của VM/WSL còn là một tầng tài nguyên khác. Đừng cho rằng máy host còn RAM nghĩa là container không thể OOM ở cgroup.

### 6.2. mem_limit và mem_reservation không giống nhau

```yaml
services:
  api:
    image: your-api-image:approved
    mem_limit: 256m
    mem_reservation: 128m
```

- `mem_limit`: **hard memory limit** mà Docker Engine có thể thực thi với Linux cgroups. Vượt giới hạn có nguy cơ OOM kill.
- `mem_reservation`: **soft memory reservation/limit** theo cơ chế host/Engine; không phải cam kết container không bao giờ dùng quá mức đó.
- `deploy.resources.limits.memory` có thể được dùng theo Compose Deploy Specification, nhưng nếu khai báo song song với `mem_limit` thì cần **nhất quán**, không để các giá trị mâu thuẫn.
- Giới hạn thường là **theo container**, không phải tổng nhóm service. Scale từ một lên ba API nhân thêm các process và nhu cầu bộ nhớ.

Tăng `mem_limit` mà không đo nhu cầu ứng dụng chỉ có thể che một lỗi leak hoặc chuyển áp lực sang Docker host.

### 6.3. Swap có thể thay đổi kết quả thí nghiệm OOM

Docker Engine dùng `memswap_limit` trong Compose khi môi trường hỗ trợ. Theo cách hiểu của Docker Engine, giá trị dương của memory+swap là **tổng** RAM + swap được phép. Đặt `mem_limit: 64m` và `memswap_limit: 64m` nhằm **không cho container thêm không gian swap** ngoài giới hạn RAM, nếu runtime hỗ trợ.

Đừng dùng một kết quả duy nhất trên Docker Desktop/WSL/Linux khác cgroup để kết luận swap của mọi môi trường giống nhau. Kiểm tra:

```bash
docker info
docker inspect "$id" --format \
  'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}'
```

Nếu Docker báo kernel thiếu hỗ trợ memory/swap limits hoặc một runtime từ chối cài đặt giới hạn, **dừng thử OOM** trên môi trường đó. Không chạy stress memory “không giới hạn” để ép có exit 137.

### 6.4. Thông tin OOM ở Docker Engine

Những chỉ dấu đáng tin cậy hơn một mã 137:

- `docker inspect`: `.State.OOMKilled` có giá trị `true` ở tình huống phù hợp.
- `docker events`: event `oom`/`die`/`kill` theo container ID và cửa sổ thời gian, **nếu còn lưu**.
- Cấu hình `.HostConfig.Memory`, `.HostConfig.MemorySwap` đã áp dụng thật.
- `docker stats`/`docker compose stats` trước sự cố cho thấy xu hướng memory usage, nhưng là **snapshot/stream**, không tự có peak lịch sử.
- Log/kernel OOM tại **Docker host đúng** trong phạm vi quyền quan sát được cấp.
- Metrics có retention (Prometheus/cAdvisor/Engine metrics/monitoring khác) nếu tổ chức đã cấu hình.

Kết hợp nhiều nguồn giúp phân biệt **giới hạn container quá thấp**, **process leak/peak allocation**, **thiếu RAM host** hoặc **bộ nhớ cache hợp lệ tăng theo tải**.

### 6.5. Những việc không nên làm khi nghi OOM

- Không tự đặt `oom_kill_disable: true` để “tránh crash”; có thể khiến host rơi vào tình trạng thiếu bộ nhớ nghiêm trọng hơn. Docker Docs khuyến cáo không vô hiệu OOM killer bừa bãi.
- Không đặt `oom_score_adj` cực thấp để một container tránh bị kill nhưng đẩy rủi ro sang các process quan trọng khác.
- Không tăng memory limit đến mức vượt năng lực host.
- Không tắt swap/memory guardrail trên một máy dùng chung chỉ để có bài demo.
- Không xóa named volume/database hoặc rebuild toàn bộ stack khi chưa xác định nguyên nhân.

## 7. Điều tra đúng chuỗi trạng thái, logs và events

### 7.1. Logs ngay trước khi tiến trình thoát

```bash
docker compose logs --since=15m --tail=150 --timestamps api
docker compose logs --since=15m --tail=150 --timestamps api db cache
```

Bắt đầu chỉ với service crash. Mở rộng sang dependency khi log ứng dụng cho thấy lỗi DB/cache.

**Lưu ý:** process bị `SIGKILL`/OOM kill thường **không có cơ hội** chạy cleanup hoặc in dòng log “I am OOM”. Sự im lặng trước exit 137 không chứng minh thiếu RAM; cũng không chứng minh không có OOM.

Nếu ứng dụng dùng Python/Node/JVM/native:

- Python `MemoryError` có thể hiện stack trace nếu process còn đủ tài nguyên để ghi.
- JVM có thể ghi `OutOfMemoryError` hoặc dump theo cài đặt; OOM cgroup cũng có thể kill process trước khi JVM kịp ghi.
- Native process có thể `SIGSEGV` (139), cần điều tra core dump/binary/library.
- Lỗi config/permission thường hiện ở những dòng **đầu tiên lúc khởi động**, nên chỉ xem 5 dòng cuối đôi khi bỏ sót nguyên nhân.

### 7.2. Docker events từ Engine hiện tại

Docker Engine phát các event liên quan container như `create`, `start`, `die`, `restart`, `kill`, `oom` và `health_status`.

Theo dõi dựa trên container ID:

```bash
id="$(docker compose ps -a -q api)"

docker events --since 10m \
  --filter "type=container" \
  --filter "container=$id"
```

Lệnh có thể tiếp tục stream event mới; nhấn `Ctrl+C` khi đã đủ. Có thể lọc chỉ OOM:

```bash
docker events --since 10m \
  --filter "type=container" \
  --filter "container=$id" \
  --filter "event=oom"
```

**Giới hạn:** Docker Docs cho biết `docker events` chỉ trả về số lượng event gần đây có hạn (tài liệu nêu **256 event cuối**), không phải kho lưu trữ vĩnh viễn. Nếu container bị xóa hoặc event trôi khỏi bộ nhớ, truy vấn về sau có thể không còn bằng chứng.

Tương ứng trong phạm vi Compose project:

```bash
docker compose events --json
```

`docker compose events` là stream sự kiện các container trong project; dùng khi điều tra lifecycle của nhiều service cùng lúc. Khi cần giới hạn thời gian, xem `docker compose events --help` để chọn `--since`/`--until` được CLI hỗ trợ. Đừng để một terminal stream sự kiện vô hạn trên CI mà không có timeout/điều phối.

### 7.3. docker stats để quan sát trước khi OOM

```bash
docker compose stats --no-stream api
docker stats --no-stream
```

`docker compose stats` giới hạn theo project/service khi phiên bản hỗ trợ. `docker stats --no-stream` lấy một snapshot tài nguyên các container đang chạy trên Engine.

Quan sát `MEM USAGE / LIMIT`, `MEM %`, CPU, PIDS và xu hướng qua nhiều phép đo. Khi một container đã `Exited`, `stats` **không hồi dựng peak usage của tiến trình đã chết**. Cần collector/tập dữ liệu trước lỗi nếu muốn phân tích chi tiết.

Với nhiều replica, từng container có số liệu riêng. Một replica 250 MiB trong limit 256 MiB có thể là dấu hiệu cần theo dõi, nhưng memory usage cũng có thể gồm cache hoặc khác nhau theo kernel/cgroup; đừng dùng một số % duy nhất để kết luận leak.

### 7.4. Phân biệt process crash với lỗi Engine tạo container

Nếu container **chưa được tạo**, đã bị xóa hoặc không thể start:

```bash
docker compose ps -a
docker compose config --quiet
docker compose up -d api
```

Lệnh `up` ở đây **có thể thay đổi trạng thái** nên chỉ chạy **sau khi đã thu thập bằng chứng** và trong môi trường được phép thao tác. Đối với điều tra ít xâm lấn, ưu tiên xem output thất bại của lệnh `up` trước đó, `ps -a`, image/mount/port và Docker daemon logs.

Ví dụ:

- `port is already allocated`: lỗi bind host port khi tạo/start, không phải OOM của PID 1.
- `executable file not found`: sai command/entrypoint, không phải crash do thiếu RAM.
- `permission denied` khi mount/exec: cần xem UID/GID/mode/capabilities, không phải tự tăng memory.
- `no space left on device`: thiếu disk/inodes, không phải memory.
- `depends_on service_healthy` chưa đạt: API có thể **chưa từng được start**, nên chưa có exit code của API.

## 8. Lab tự chứa: phân biệt crash 42, OOM 137, kill 137 và unhealthy

Lab sử dụng Docker Compose với:

- **cache**: Redis 7.4 Alpine, named volume, healthcheck.
- **api**: Python HTTP server ổn định, đọc file `ready.txt`, chờ Redis healthy lúc startup.
- **crash_loop**: service chủ động exit **42** sau 12 giây, có `restart: "on-failure:2"`.
- **oom_demo**: service cố tình cấp phát nhiều hơn hard memory limit **64 MiB**, không restart.
- **kill_demo**: process ngủ lâu, bị **SIGKILL thủ công** để tạo exit **137** không do OOM.
- **unhealthy_demo**: HTTP server vẫn chạy nhưng healthcheck trỏ đường dẫn không tồn tại → **unhealthy**, không exit.

Bốn service demo lỗi đều được đặt trong **profile `faults`**, tránh vô tình chạy khi chỉ gọi `docker compose up -d` mặc định.

**An toàn thí nghiệm:**

1. Chỉ chạy trên **Docker Engine thử nghiệm**, không trên production hoặc host dùng chung với workload quan trọng.
2. **Chỉ khởi động từng service lỗi được chỉ đích danh**, không dùng `--profile faults up -d` không có target vì nó sẽ chạy toàn bộ fault demos.
3. Thử OOM chỉ khi Engine **áp dụng được giới hạn memory**; đoạn mã có số vòng tối đa để tránh cấp phát vô hạn nếu giới hạn bị bỏ qua.
4. Lab **không** mount Docker socket/host root, không dùng `privileged`, không gửi request phá dữ liệu.
5. Dùng `restart: "no"` cho các demo OOM/KILL/unhealthy, `on-failure:2` cho crash để tránh vòng lặp vô hạn.

### 8.1. Tạo cấu trúc thư mục

```text
crash-diagnostics-lab/
├── compose.yaml
└── site/
    └── ready.txt
```

Trên Bash/Zsh:

```bash
mkdir -p site
printf 'READY\n' > site/ready.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path site
Set-Content -Path site/ready.txt -Value 'READY' -Encoding Ascii
```

Các lệnh tiếp theo giả định terminal đang đứng trong `crash-diagnostics-lab` và Docker context trỏ tới một Engine **cho phép thử nghiệm**.

### 8.2. Tệp compose.yaml hoàn chỉnh

```yaml
name: crash-diagnostics-lab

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

  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /site
    volumes:
      - type: bind
        source: ./site
        target: /site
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
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

  crash_loop:
    image: python:3.12-alpine
    profiles: ["faults"]
    restart: "on-failure:2"
    command:
      - python
      - -u
      - -c
      - |
        import os
        import sys
        import time

        print("[CRASH] pid=", os.getpid(), "start", flush=True)
        # Chạy >10s để Engine có cơ hội áp dụng restart policy.
        time.sleep(12)
        print("[CRASH] deliberately exit 42", flush=True)
        sys.exit(42)

  oom_demo:
    image: python:3.12-alpine
    profiles: ["faults"]
    restart: "no"
    mem_limit: 64m
    memswap_limit: 64m
    command:
      - python
      - -u
      - -c
      - |
        import time

        held = []
        # Bị chặn tối đa 16 x 8 MiB = 128 MiB trong mã demo.
        # Chỉ chạy khi mem_limit được Engine thực thi.
        for step in range(16):
            block = bytearray(8 * 1024 * 1024)
            for offset in range(0, len(block), 4096):
                block[offset] = 1
            held.append(block)
            print(
                "[OOM_DEMO] allocated_mib=",
                8 * len(held),
                flush=True,
            )
            time.sleep(0.15)

        print("[OOM_DEMO] NO_OOM_IN_LAB", flush=True)

  kill_demo:
    image: python:3.12-alpine
    profiles: ["faults"]
    restart: "no"
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("[KILL_DEMO] waiting for manual signal", flush=True)
        time.sleep(3600)

  unhealthy_demo:
    image: python:3.12-alpine
    profiles: ["faults"]
    restart: "no"
    command:
      - python
      - -u
      - -m
      - http.server
      - "8001"
      - --bind
      - 127.0.0.1
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/missing-health-path-7342', timeout=2).close()"
      interval: 3s
      timeout: 3s
      retries: 2
      start_period: 3s

volumes:
  cache_data: {}
```

**Giải thích thiết kế an toàn:**

| Service | Chạy mặc định? | Lỗi được tạo | Restart policy | Dữ liệu |
|---|---|---|---|---|
| `cache` | Có | Không cố ý | Mặc định không tự restart nếu process thoát | Named volume `cache_data` |
| `api` | Có | Không cố ý | Mặc định không tự restart | Bind mount `site` chỉ đọc |
| `crash_loop` | Không, thuộc `faults` | Exit `42` sau ~12 giây | `on-failure:2` | Không |
| `oom_demo` | Không, thuộc `faults` | Có thể bị cgroup OOM kill, thường exit `137` | `no` | Không |
| `kill_demo` | Không, thuộc `faults` | `SIGKILL` do operator gửi, thường exit `137` | `no` | Không |
| `unhealthy_demo` | Không, thuộc `faults` | Healthcheck 404 dẫn tới unhealthy | `no` | Không |

Profile `faults` không phải cơ chế phân quyền. Người có quyền Docker Engine vẫn có thể chạy service demo đích danh. Vì vậy **đừng lưu và chạy Compose này trên hệ thống production**.

### 8.3. Kiểm tra model và chạy stack khỏe mạnh

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose config --profiles
docker compose up -d
docker compose ps -a
```

Mặc định, chỉ `cache` và `api` được chọn. Các service `faults` không tự start nếu không bật profile/không được chỉ định.

Khi Docker Engine local và host port `18080` còn trống:

```bash
curl http://127.0.0.1:18080/ready.txt
```

Dự kiến:

```text
READY
```

Nếu context là remote Engine, `127.0.0.1:18080` thuộc Docker host từ xa. Có thể kiểm tra từ container API:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready.txt', timeout=3).read().decode().strip())"
```

**Không bật tất cả service `faults` chỉ để thử một tình huống.** Các bước sau sẽ luôn chọn **một** service cụ thể.

### 8.4. Thí nghiệm A — Crash loop có exit 42

Khởi động **chỉ** `crash_loop`:

```bash
docker compose --profile faults up -d --no-deps crash_loop
```

Container in log khi bắt đầu, chờ khoảng 12 giây, chủ động `sys.exit(42)`. Do policy `on-failure:2`, Docker Engine có thể restart tối đa **hai lần** sau lần chạy đầu nếu các điều kiện giám sát restart được đáp ứng.

Trong lúc theo dõi:

```bash
docker compose --profile faults ps -a crash_loop
docker compose --profile faults logs --tail=50 --timestamps crash_loop
```

Đọc metadata:

```bash
id="$(docker compose --profile faults ps -a -q crash_loop)"

docker inspect "$id" --format \
  'State={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}}'
```

Dự kiến sau khi hoàn tất các lần chạy, container có thể ở trạng thái `Exited (42)`, `OOM=false` và `RestartCount` phản ánh những lần restart. Trong lúc vòng lặp còn diễn ra, `State` có thể là `running` hoặc `restarting`; **không so sánh số lần restart ở một mốc cố định quá sớm**.

Log dự kiến có nhiều lần:

```text
[CRASH] pid= 1 start
[CRASH] deliberately exit 42
```

**Kết luận:** có một **lỗi được chương trình chủ động trả mã 42**, không phải OOM. Ngay cả khi log có cùng PID 1 ở nhiều lần chạy, đó là PID namespace của container được start lại, không chứng minh chỉ một process đã sống liên tục.

Nếu `RestartCount` không giống giá trị dự kiến, kiểm tra chính sách thực tế từ `.HostConfig.RestartPolicy`, thời gian chạy, phiên bản Engine và các thao tác stop/start do người vận hành thực hiện.

### 8.5. Thí nghiệm B — OOM có giới hạn trong container

**Chỉ làm bước này khi được phép thử memory fault trên Engine cô lập.** Đặt hard limit 64 MiB nhằm cô lập tác động lên host; mã Python demo có **trần 128 MiB** nếu môi trường không kill đúng như dự kiến.

Trước hết **chỉ tạo container, chưa start**:

```bash
docker compose --profile faults create oom_demo
docker compose --profile faults ps -a oom_demo
```

Kiểm tra giới hạn đã được Engine ghi nhận:

```bash
id="$(docker compose --profile faults ps -a -q oom_demo)"

docker inspect "$id" --format \
  'MemoryBytes={{.HostConfig.Memory}} MemorySwapBytes={{.HostConfig.MemorySwap}}'
```

Với `64m`, giá trị thường tương ứng **67.108.864 byte**. Nếu `MemoryBytes=0`, giới hạn không được áp dụng như mong muốn, hoặc Engine báo lỗi hỗ trợ memory/swap limits, **không start thí nghiệm OOM**. Xem môi trường trước, không bỏ limit để “thử xem”.

Khi đã xác minh giới hạn, chủ động start:

```bash
docker compose --profile faults start oom_demo
docker compose --profile faults ps -a oom_demo
docker compose --profile faults logs --tail=80 oom_demo
```

Kiểm tra sau khi chương trình kết thúc:

```bash
docker inspect "$id" --format \
  'State={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}'
```

Trong môi trường Linux cgroup hoạt động như mong đợi, quá trình cấp phát và chạm bộ nhớ lớn hơn giới hạn có thể dẫn tới:

```text
State=exited Exit=137 OOM=true
```

Đây là **kết quả kỳ vọng có điều kiện**, **không phải** kết quả đã được chạy kiểm thử trong bài này. Với môi trường có swap/cgroup khác, ứng dụng có thể kết thúc theo cách khác (bao gồm `NO_OOM_IN_LAB` hoặc lỗi cấp phát). Nếu không có OOM, đừng cố tăng vòng lặp vô hạn hoặc xóa cấu hình bảo vệ host để ép số 137.

Nếu có sự kiện còn lưu, đối chiếu:

```bash
docker events --since 10m \
  --filter "type=container" \
  --filter "container=$id" \
  --filter "event=oom"
```

Lệnh có thể tiếp tục theo dõi event mới; nhấn Ctrl+C khi xong. **OOMKilled=true cùng event oom và memory limit được xác minh** là bằng chứng mạnh hơn việc chỉ nhìn Exit 137.

### 8.6. Thí nghiệm C — SIGKILL thủ công cũng có thể exit 137

Khởi động **chỉ** `kill_demo`:

```bash
docker compose --profile faults up -d --no-deps kill_demo
docker compose --profile faults logs --tail=10 kill_demo
```

Xác minh container đã vào trạng thái `running` rồi gửi `SIGKILL` cho chính container demo:

```bash
docker compose --profile faults kill -s SIGKILL kill_demo
docker compose --profile faults ps -a kill_demo
```

Kiểm tra:

```bash
id="$(docker compose --profile faults ps -a -q kill_demo)"

docker inspect "$id" --format \
  'Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}'
```

Kết quả thường gặp:

```text
Exit=137 OOM=false
```

**Bài học quan trọng:** OOM demo và kill demo **có thể cùng exit 137** nhưng khác `OOMKilled` và ngữ cảnh event. Ở `kill_demo`, operator **biết chính xác** đã gửi SIGKILL, nên không có lý do mặc định để tăng memory limit.

Tuyệt đối không gọi `docker compose kill` lên API/DB production chỉ để xem một mã exit. Lệnh này **không** thực hiện graceful shutdown như `stop`.

### 8.7. Thí nghiệm D — Unhealthy nhưng không crash

Khởi động **chỉ** `unhealthy_demo`:

```bash
docker compose --profile faults up -d --no-deps unhealthy_demo
docker compose --profile faults ps -a unhealthy_demo
```

Đợi vài lượt healthcheck rồi đọc:

```bash
id="$(docker compose --profile faults ps -a -q unhealthy_demo)"

docker inspect "$id" --format \
  'State={{.State.Status}} OOM={{.State.OOMKilled}} RestartCount={{.RestartCount}} Health={{.State.Health.Status}}'
docker inspect "$id" --format '{{json .State.Health}}'
```

Dự kiến:

- Process HTTP server vẫn `running`.
- Healthcheck gọi đường dẫn cố tình không tồn tại, nhận HTTP 404 và báo lỗi.
- Sau số lần probe thất bại, `Health=unhealthy`.
- `RestartCount` thường vẫn 0 vì **chưa có process crash**.
- `OOMKilled=false` trong tình huống bình thường.

Dù lệnh healthcheck **exit nonzero**, `restart: "no"` của container và việc PID 1 tiếp tục chạy không làm Docker tự tạo crash loop. Không nhầm lỗi health với exit code 1 của service.

### 8.8. Một bảng so sánh kết quả lab

| Tình huống | Process chính | Exit code thường gặp | `OOMKilled` | `RestartCount` | Ý nghĩa |
|---|---|---|---|---|---|
| `api` baseline | Running | Không có exit mới | False | 0 | Trạng thái khỏe |
| `crash_loop` sau retries | Exited | 42 | False | Có thể >0 | Chương trình chủ động thoát lỗi |
| `oom_demo` nếu cgroup kill | Exited | 137 | **True** | 0 | Bằng chứng OOM của container |
| `kill_demo` bị SIGKILL | Exited | 137 | False | 0 | Kill thủ công, không phải OOM |
| `unhealthy_demo` | Running | Không có exit mới | False | 0 | Healthcheck thất bại, process vẫn chạy |

Các kết quả là **mốc mong đợi**, còn giá trị thực tế phải quan sát ở Engine của bạn. Mục đích bài là phương pháp **đọc chéo bằng chứng**, không buộc môi trường khác nhau phải cho ra cùng một dòng.

### 8.9. PowerShell: lấy ID và inspect không cần cú pháp Bash

Trên Windows PowerShell:

```powershell
$id = docker compose --profile faults ps -a -q crash_loop
if ($id) {
    docker inspect $id --format 'State={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}}'
}

$id = docker compose --profile faults ps -a -q oom_demo
if ($id) {
    docker inspect $id --format 'Memory={{.HostConfig.Memory}} OOM={{.State.OOMKilled}} Exit={{.State.ExitCode}}'
}
```

Nếu dùng Docker Desktop với Linux containers, lệnh Docker CLI vẫn kiểm tra trạng thái container **Linux**; PowerShell chỉ là shell ở phía client. Không sử dụng Bash `$(...)` hoặc dấu tiếp dòng `\` trực tiếp trong PowerShell nếu không điều chỉnh cú pháp.

### 8.10. Cleanup: giữ Redis volume và giữ bằng chứng cần thiết

Trước khi dọn, thu thập `ps -a`, log và inspect của những fault demos cần nghiên cứu. Khi container bị xóa, trạng thái `State` và bộ đếm restart tại container đó không còn truy cập bằng ID cũ.

Dừng/xóa stack lab khi đã hoàn tất:

```bash
docker compose --profile faults down
```

Lệnh trên dọn cả các service core/faults được Compose quản lý trong model, **không phải chỉ dừng fault demos**. Không gọi khi vẫn muốn giữ API/cache đang phục vụ nhu cầu khác.

Không dùng:

```bash
docker compose --profile faults down -v
```

nếu muốn giữ named volume `cache_data`. `down -v` có thể xóa dữ liệu Redis. **Crash loop hoặc OOM không phải lý do xóa named volume**.

## 9. Trường hợp thực tế: service không chạy vì lỗi config, permission hoặc dependency

Exit code không chỉ liên quan memory. Hãy xem một vài tình huống phổ biến trong stack Compose.

### 9.1. Entrypoint hoặc command sai

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "/app/missing.py"]
```

Nếu file không tồn tại, Python thường báo không mở được file và thoát lỗi. Đừng tăng `mem_limit`. Kiểm tra:

- Tên file trong image và `WORKDIR`.
- Bind mount có che đường dẫn đã được `COPY` vào image hay không.
- `entrypoint`/`command` có thay đổi do override Compose file không.
- Executable có tồn tại trong image, có quyền execute và đúng architecture không.

Đọc output `up` và `logs api` sẽ có ích hơn OOM speculation.

### 9.2. API crash vì secret hoặc UID/GID

Nếu container chạy non-root và không đọc được `/run/secrets/db_password`, runtime có thể ném `PermissionError` rồi exit 1. Điều này đòi điều tra quyền file, UID/GID mapping, secret source và image, không liên quan RAM.

Đừng đổi API sang `user: "0:0"` hoặc `privileged: true` như “fix nhanh”. Hãy cấp quyền đọc đúng phạm vi theo chính sách; không in secret vào logs.

### 9.3. DB chưa sẵn sàng, API chết vì connection refused

Ví dụ:

```yaml
services:
  api:
    image: your-api-image:dev
    depends_on:
      db:
        condition: service_healthy
```

`depends_on: service_healthy` giúp giảm race **lúc startup** nếu DB có healthcheck đúng, nhưng sau đó DB vẫn có thể mất kết nối. API phải có timeout/reconnect/retry an toàn; không để một lỗi kết nối tạm thời luôn làm PID 1 chết rồi dựa vào restart policy.

Đừng nhầm `pg_isready` thành bằng chứng app DB password/migration đã đúng. Nếu API exit 1 vì login DB sai, tăng số retries hoặc memory không giải quyết.

### 9.4. Container nền chạy xong thì Exited (0)

Migration/test/seed job thường **nên thoát** với `0` sau khi hoàn thành. Nếu bạn đặt `restart: always` cho job một lần, nó có thể chạy lại và lặp tác động không mong muốn.

Phân biệt **long-running service** (API, worker, Redis) với **one-off job** (migration, smoke test). Dùng `restart: "no"` và `docker compose run --rm`/`service_completed_successfully` khi phù hợp; nhớ thu log/exit code trước khi container `--rm` bị xóa.

## 10. Tại sao tăng memory limit đôi khi giúp, đôi khi không?

### 10.1. Các nguyên nhân memory growth

| Kiểu tăng bộ nhớ | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Legitimate cache warm-up | Memory tăng rồi ổn định | Xác định cache budget, eviction, load |
| Memory leak của app | Usage tăng dần dù tải ổn định | Heap profiling, object retention, leak test |
| Spike do file/upload lớn | Tăng mạnh theo một loại request | Streaming thay vì đọc hết file vào RAM, giới hạn payload |
| Quá nhiều worker/process | Memory tăng theo concurrency/replica | Tính worker count, pool size, concurrency limits |
| DB connection pool quá lớn | Tăng connection và memory ở app/DB | Kiểm tra pool configuration và backend limits |
| Native library leak | RSS tăng mà heap quản lý ngôn ngữ không giải thích được | Native profiling và version/ABI |
| Page cache và memory accounting | Giá trị stats tăng vì I/O/cache | Xem cgroup counters, engine/kernel metrics phù hợp |
| Host/VM thiếu RAM | Nhiều container hoặc OS cùng bị áp lực | Kiểm tra Docker Desktop/host RAM/swap và workload khác |

### 10.2. Cách xác minh một thay đổi memory limit

Đừng sửa từ `mem_limit: 128m` sang `2g` rồi kết luận lỗi đã hết nếu chỉ một request thành công.

Quy trình:

1. Ghi version image, request load, container ID, `HostConfig.Memory`, số replica, bộ nhớ host.
2. Từ log/stats/monitoring, xác định memory usage/peak và thời gian tới crash.
3. Phân loại memory leak, peak hợp lệ hay giới hạn quá thấp.
4. Tối ưu app trước nếu có thể: stream payload, giảm batch/cache, giới hạn concurrency/pool.
5. Nếu cần tăng limit, kiểm tra capacity host và ngân sách các service khác.
6. Cập nhật Compose, recreate container theo quy trình kiểm soát để cài đặt mới có hiệu lực.
7. Đọc lại `docker inspect .HostConfig.Memory` và chạy load test phù hợp.
8. Theo dõi `OOMKilled`, restart count, p95 latency, error rate và memory trend theo thời gian.

**`docker compose restart` không tự thay đổi giới hạn memory đã được Engine cấu hình lúc tạo container**. Cập nhật YAML thường cần recreate container qua `up` để áp dụng HostConfig mới; thao tác đó có thể gián đoạn request và cần graceful shutdown.

### 10.3. Vì sao không chỉ nhìn memory của container đang chạy?

Nếu một replica OOM rồi được restart, snapshot `docker stats` sau đó có thể cho thấy chỉ 20 MiB. Số đó không phủ nhận việc nó vừa đạt 256 MiB ở vòng chạy trước. Tương tự, nếu container đã bị xóa/recreate, bạn có thể đang nhìn một **container mới với ID mới**.

Muốn phân tích peak cần:

- Thu thập/giám sát trước và trong lúc tái hiện.
- Phân biệt container ID và thế hệ deployment.
- Dùng metrics có retention để xem memory working set, RSS, faults, limits theo thời gian.
- Xem OOM events và kernel/cgroup metadata tại đúng Engine.

## 11. Dừng êm hay bị kill sau timeout: một nguồn exit 137 khác

Docker Compose thường gửi `SIGTERM` khi dừng service, sau đó đợi một khoảng grace rồi có thể gửi `SIGKILL` nếu process không kết thúc.

```yaml
services:
  api:
    image: your-api-image:approved
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

`stop_grace_period` nên dựa vào thời gian cần để API ngừng nhận request mới, hoàn tất in-flight và đóng connection/database transaction. Không đặt một giá trị rất lớn chỉ để che việc app không xử lý tín hiệu.

Nếu process:

- Nhận `SIGTERM` và tự thoát 0 → có thể ghi exit 0.
- Bị `SIGTERM` kết thúc theo convention → thường exit 143.
- Bỏ qua hoặc không nhận SIGTERM do shell wrapper/PID 1 sai, hết grace period rồi bị SIGKILL → thường exit 137 **dù không thiếu RAM**.

### 11.1. Sai lầm với shell wrapper

```dockerfile
# Mẫu dễ gây vấn đề về tín hiệu nếu shell không forward:
CMD python -m app
```

Dạng exec phù hợp hơn cho app có thể chạy trực tiếp:

```dockerfile
CMD ["python", "-m", "app"]
```

Với script entrypoint, dùng `exec` để process chính nhận signal:

```sh
#!/bin/sh
set -eu

# Làm setup có kiểm soát, sau đó nhường PID chính.
exec python -m app
```

`init: true` trong Compose có thể hỗ trợ signal forwarding và reaping child process khi phù hợp, nhưng không tự tạo graceful shutdown nếu chính ứng dụng không có logic xử lý SIGTERM.

### 11.2. Khi nào nên nghi stop timeout thay vì OOM?

Khi có exit 137 và:

- `OOMKilled=false`;
- log cho thấy “shutting down” nhưng không kết thúc kịp;
- `FinishedAt` trùng thời điểm `docker compose stop`/`down` hoặc rollout;
- có sự kiện kill sau timeout;

thì hãy xem `stop_grace_period`, signal handler, worker in-flight và dependency shutdown order trước khi chỉnh RAM.

## 12. Sự cố đa container: lỗi một service ảnh hưởng thế nào tới luồng?

### 12.1. API crash không tự làm Redis chết

Giả sử API, cache và DB chạy trên cùng Compose network. Khi API crash:

- Redis và DB có thể vẫn healthy.
- Gateway có thể trả 502/503 do backend không có process phục vụ.
- Nếu API được restart, DNS/IP có thể đổi sau recreate; reverse proxy cần routing/re-resolution đúng.
- `depends_on` điều phối startup nhưng không tự chữa mọi lỗi runtime hoặc kéo các dependency khác restart theo.
- Nếu API đã commit DB trước khi chết, client retry một POST có thể gây side effect trùng; cần idempotency.

Đừng khởi động lại cả database chỉ vì API exit 1; điều đó làm tăng phạm vi gián đoạn và có thể ảnh hưởng dữ liệu bền vững.

### 12.2. Worker OOM có thể làm message bị xử lý lại

Worker queue có thể:

1. Nhận một message.
2. Ghi dữ liệu ra DB hoặc gọi dịch vụ ngoài.
3. Bị OOM kill trước khi ack.
4. Sau restart, broker giao lại message.

Vì vậy, sửa giới hạn memory **không đủ**: cần transaction, idempotency key, deduplication, dead-letter queue và graceful retry phù hợp. Không dùng `restart: always` làm bằng chứng rằng job đã được hoàn thành đúng một lần.

### 12.3. PostgreSQL báo exit 137 là tình huống rủi ro cao

Không thử force kill database có dữ liệu thật chỉ để tái hiện. Nếu PostgreSQL/Redis/database stateful bị kill, cần:

- Giữ nguyên named volume/data directory, **không xóa** để “reset”.
- Xem DB logs và quá trình recovery/checkpoint/WAL.
- Kiểm tra disk space và quyền file bên cạnh memory pressure.
- Kiểm chứng tính nhất quán và backup nếu cần.
- Không scale nhiều database replica cùng ghi một `PGDATA`.
- Chỉ phục hồi theo quy trình quản trị DB đã được phê duyệt.

## 13. Mẫu playbook điều tra crash loop/OOM trong sự cố thật

### 13.1. Bước 1 — Khoanh vùng

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose ps -a
docker compose ps --all --format json
```

Ghi lại: project, service, container ID, image tag/digest, trạng thái, mốc thời gian và số replica bị ảnh hưởng.

### 13.2. Bước 2 — Chụp bằng chứng container trước recreate

```bash
id="$(docker compose ps -a -q api)"

docker inspect "$id" --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}}'
docker inspect "$id" --format \
  'Start={{.State.StartedAt}} End={{.State.FinishedAt}} Error={{json .State.Error}}'
docker inspect "$id" --format \
  'RestartPolicy={{json .HostConfig.RestartPolicy}} Memory={{.HostConfig.Memory}} Swap={{.HostConfig.MemorySwap}}'
```

Đừng chạy các lệnh inspect nếu ID rỗng; khi container chưa được tạo, quay lại output Compose/Engine.

### 13.3. Bước 3 — Lấy log trong đúng cửa sổ

```bash
docker compose logs --since=15m --tail=200 --timestamps api
docker compose logs --since=15m --tail=200 --timestamps api db cache
```

Chọn những service thực sự liên quan; không nhất thiết dùng cả stack. Nếu incident có timestamp tuyệt đối, dùng `--since=... --until=...` có UTC offset để tái hiện được trên máy khác.

### 13.4. Bước 4 — Tìm sự kiện die/restart/oom/kill

```bash
docker events --since 15m \
  --filter "type=container" \
  --filter "container=$id"
```

Chú ý event log Engine có số lượng lịch sử hạn chế. Nếu sự cố xảy ra từ lâu, dùng hệ thống observability có retention hoặc kernel logs phù hợp, không suy rằng thiếu event nghĩa là không có OOM.

### 13.5. Bước 5 — Phân nhánh xử lý

| Bằng chứng | Nhánh ưu tiên |
|---|---|
| Exit 1/42, log rõ exception/config | Sửa code/config/dependency, không tăng RAM |
| Exit 127, báo executable không tồn tại | Kiểm tra image, command, PATH, bind mount |
| Exit 137, OOMKilled **true**, có oom event | Memory limit/peak, host/VM RAM, leak/batch/concurrency |
| Exit 137, OOMKilled false, có kill event | Operator/automation SIGKILL, stop timeout, lifecycle |
| Exit 143 trùng thao tác down | Graceful stop/release, không tự coi crash |
| Running nhưng unhealthy, RestartCount không tăng | Sửa healthcheck hoặc dependency readiness |
| Container không được tạo, port/mount lỗi | Cấu hình Compose/Engine, không phải crash process |
| API restart nhiều nhưng DB vẫn healthy | Xem API entrypoint/config/secret/exception; không restart DB vô cớ |

### 13.6. Bước 6 — Sửa, kiểm chứng và giữ dữ liệu

Sau khi đã xác định nhánh:

1. Ưu tiên thao tác ít phá hủy nhất.
2. Thay đổi image/config/limit có kiểm soát.
3. Recreate **service cần thiết**, không toàn bộ stack nếu không có lý do.
4. Chờ healthcheck và test endpoint nghiệp vụ end-to-end.
5. So sánh `RestartCount`, error rate, memory trend, OOM events sau thay đổi.
6. Kiểm tra DB/cache state và dữ liệu bền vững.
7. Ghi postmortem gồm timeline, nguyên nhân, cách phát hiện và phương án ngăn lặp lại.

**Không dùng `docker compose down -v`, `docker volume rm` hoặc prune tùy tiện** để chữa crash loop. Chúng có thể xóa dữ liệu PostgreSQL/Redis và cả bằng chứng cần điều tra.

## 14. Bảng lỗi chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và hành động |
|---|---|---|
| API `Restarting` liên tục | Restart policy + process exit nonzero | `ps -a`, `RestartCount`, logs trước exit |
| API `Exited (1)` ngay lúc startup | Exception/config/permission | `logs`, entrypoint, env, secrets, mount |
| `Exited (137)` nhưng không thấy OOM log | SIGKILL hoặc OOM kernel-level | Inspect `OOMKilled`, events, stop timeline |
| `OOMKilled=true`, mem_limit rất thấp | Cgroup memory limit không đủ hoặc leak | Inspect hard limit, stats trend, heap/native profiling |
| `Exited (137)` sau `stop` | Grace timeout, SIGKILL | Xem stop signal/grace, PID 1, draining |
| `Exited (143)` sau deploy | SIGTERM bình thường | Kiểm tra lịch deploy, handler và request error rate |
| `Exited (139)` | SIGSEGV/native crash | Native libs, core dump theo policy, architecture |
| `Exited (0)` với worker dài hạn | Job kết thúc tự nguyện hoặc command sai | Xác định lifecycle mong muốn; logs cuối |
| Migration `Exited (0)` và restart liên tục | `restart: always` sai cho one-off | Đổi `restart: "no"`, kiểm tra idempotency |
| `Up (unhealthy)` nhưng API vẫn chạy | Healthcheck lỗi, path sai hoặc dependency không ready | Inspect `State.Health`, probe port/binary |
| `OOMKilled=false` nhưng Python MemoryError | Lỗi cấp phát do runtime, không bị kernel SIGKILL | Stacktrace và app memory strategy |
| Không có container ID để inspect | Container chưa tạo hoặc đã bị xóa | `ps -a`, output `up`, Docker Engine logs |
| Host còn RAM nhưng container OOM | Cgroup/VM memory cap nhỏ hơn host | `HostConfig.Memory`, Docker Desktop/WSL limits |
| Cùng image nhưng một replica hay OOM | Workload không đều, memory cache, connection count | Per-replica metrics, request distribution |
| Sửa YAML mem_limit nhưng inspect vẫn cũ | Container chưa recreate | Apply có kiểm soát bằng `up`, inspect lại |
| OOM event không còn trong `docker events` | Event history hữu hạn hoặc nhầm Engine/ID | Collector/host logs có retention, timeline |
| Docker logs không có dòng cuối trước chết | Process bị SIGKILL không flush stdout | Timestamp/events/metrics; dùng unbuffered logging |
| Container crash sau khi đổi user | UID/GID không đọc được config/secret | Owner/mode/mount/ACL; không tăng RAM |
| PostgreSQL báo recovery sau kill | Stateful process dừng bất thường | DB logs/WAL/backup, không xóa volume |
| `down -v` làm DB trống | Named volume bị xóa | Khôi phục backup; sửa quy trình dọn dẹp |

## 15. Những giới hạn và trường hợp khó

### 15.1. OOMKilled=false không phải bằng chứng toàn hệ thống đủ RAM

`OOMKilled=false` có thể có khi:

- Tiến trình tự thoát vì một lỗi cấp phát và **không** bị OOM killer.
- Kernel kill một process khác trên host, gây lỗi dây chuyền ở app.
- Sự kiện đã xảy ra ở container khác hoặc thế hệ container đã bị recreate.
- Bằng chứng bị mất do restart nhanh, container bị xóa hoặc phiên bản/runtime khác.
- Exit 137 thực sự do SIGKILL thủ công, không phải memory.

Vì vậy, xét bối cảnh giới hạn, host OOM logs, cgroup counters và toàn bộ tiến trình, không chỉ một boolean.

### 15.2. Một container có nhiều process

Nếu container chạy supervisor với child workers, một child có thể bị OOM kill nhưng PID 1 **vẫn sống**. Ứng dụng có thể mất một worker trong khi `docker compose ps` vẫn báo `Up`.

Cần giám sát worker process count, application health, logs và `State.OOMKilled`/events phù hợp. Restart container không tự bảo đảm dữ liệu của một request đang xử lý đúng hoặc message được ack.

### 15.3. Memory limit chỉ là một ranh giới

Khi `mem_limit` ở mức 256 MiB, bộ nhớ ứng dụng gồm heap, native allocations, stack, buffers, page cache và phần do kernel/cgroup tính theo môi trường. Một ứng dụng có “heap max 200 MiB” chưa chắc vừa trong cgroup 256 MiB.

Tương tự, khi scale từ một lên bốn container, số worker và kết nối DB/Redis có thể tăng mạnh, làm host RAM và downstream capacity căng hơn. Cần capacity planning theo **tổng stack**, không chỉ một service.

### 15.4. Logging driver và vòng đời container

Một container đã bị `down` hoặc recreate có thể mất log local theo chính sách Engine/driver. `docker compose logs --tail=all` không khôi phục log đã rotation hoặc container đã bị xóa. Khi điều tra lâu dài, cần collector/monitoring/retention có kiểm soát.

Không in secrets, tokens, request body nhạy cảm hoặc connection URI chứa mật khẩu ra log chỉ để “dễ debug”. Lưu bằng chứng sự cố theo quyền truy cập và retention được phê duyệt.

## 16. Checklist điều tra trước khi cho phép restart/redeploy

1. **Xác định đúng Engine và project** — không đoán theo tên container.
2. **Dùng `ps -a`** để thấy cả container đã exited.
3. **Ghi ID/image/tag/digest** trước khi recreate.
4. **Đọc `Status` và `ExitCode`** cùng mốc `StartedAt/FinishedAt`.
5. **Kiểm tra `OOMKilled`**, không suy OOM từ 137.
6. **Đọc `RestartCount` và restart policy** thực tế.
7. **Lấy log đúng thời gian/service**, gồm các dòng trước crash.
8. **Đối chiếu docker events** với container ID, chú ý lịch sử hữu hạn.
9. **Kiểm tra hard memory và swap limit** đã áp dụng trên Engine.
10. **Xem stats/metrics trước khi chết** nếu có, không dùng snapshot sau restart thay peak.
11. **Phân biệt process exited với healthcheck unhealthy**.
12. **Kiểm tra config/secret/UID/command/volume** trước khi tăng memory.
13. **Phân biệt SIGTERM bình thường và SIGKILL sau timeout**.
14. **Nếu là OOM, phân loại leak, spike hay giới hạn quá thấp**.
15. **Không tắt OOM killer hoặc tăng RAM vô hạn** trên host dùng chung.
16. **Với DB/cache/queue stateful, giữ named volumes** và kiểm tra khôi phục dữ liệu.
17. **Nếu là job one-off, dùng restart phù hợp**, không tạo infinite loop.
18. **Không dùng `down -v` hoặc prune để sửa crash**.
19. **Thử lại có kiểm soát và đo end-to-end**, không chỉ nhìn trạng thái `Up`.
20. **Ghi timeline/nguyên nhân/biện pháp ngăn tái diễn** để lần sau điều tra nhanh hơn.

## 17. Bài tập tự kiểm tra

### Câu 1 — 137 có chắc là OOM?

Một worker báo `Exited (137)`. Người khác muốn tăng `mem_limit` ngay. Có đủ bằng chứng không?

**Đáp án:** Không. 137 thường liên quan SIGKILL, có thể do OOM, kill chủ động hoặc stop timeout. Cần đọc `OOMKilled`, events, limits, log và timeline.

### Câu 2 — Cùng 137, khác nguyên nhân

Hai container cùng exit 137. Container A có `OOMKilled=true` và `oom event`; B có `OOMKilled=false` và lệnh `docker compose kill -s SIGKILL` do operator thực hiện. Kết luận?

**Đáp án:** A có bằng chứng mạnh về OOM kill; B bị kill có chủ đích. Không xử lý hai trường hợp bằng cùng hành động tăng RAM.

### Câu 3 — Restart count tăng, app log chỉ có một lỗi

API báo `RestartCount=8`, lặp “missing config” trong log. Tăng restart policy có giúp không?

**Đáp án:** Không. Sửa file config/secret/mount hoặc đường dẫn thực; restart nhiều lần chỉ lặp cùng lỗi.

### Câu 4 — Healthcheck exit 1 nhưng process chưa chết

`docker compose ps` báo `Up (unhealthy)`, `RestartCount=0`, `State.Running=true`. Đây có phải crash loop không?

**Đáp án:** Không. Healthcheck thất bại không phải container PID 1 đã exit. Cần kiểm tra `State.Health.Log` và dependency readiness.

### Câu 5 — Tại sao dùng ps -a?

Một migration job hoàn tất với exit 0 rồi không thấy trong `docker compose ps`. Làm sao quan sát?

**Đáp án:** Dùng `docker compose ps -a` để thấy stopped/exited containers. Nếu chạy với `run --rm` thì container có thể đã bị xóa; cần capture exit code/log trong lúc chạy.

### Câu 6 — Thời gian sống 2 giây và on-failure

Một chương trình exit 1 sau 2 giây dù có `restart: on-failure`. Có được mặc định khẳng định Engine sẽ restart vô hạn ngay không?

**Đáp án:** Không. Docker Docs nêu restart policy chỉ có hiệu lực sau khi container start thành công và được daemon giám sát (khoảng 10 giây). Kiểm tra thời gian chạy, policy thực tế và logs/Engine behavior.

### Câu 7 — MemoryError với OOMKilled=false

Python app ghi stack trace `MemoryError` rồi exit 1; inspect `OOMKilled=false`. Có mâu thuẫn không?

**Đáp án:** Không. Chương trình có thể thất bại cấp phát và tự thoát mà không bị kernel gửi SIGKILL. Điều tra allocation/runtime và memory budget.

### Câu 8 — Mem reservation là hard limit?

`mem_limit=256m` và `mem_reservation=128m`. Container có bắt buộc bị kill ngay khi dùng 129 MiB không?

**Đáp án:** Không. `mem_reservation` là mức mềm, khác hard limit `mem_limit`. Hành vi còn phụ thuộc Linux cgroups/host pressure.

### Câu 9 — Host còn nhiều RAM, container vẫn OOM

Máy có RAM trống nhưng `OOMKilled=true` tại container `mem_limit: 64m`. Điều này có thể xảy ra không?

**Đáp án:** Có. Hard cgroup limit của container có thể nhỏ hơn RAM vật lý còn trống. Kiểm tra HostConfig.Memory, ứng dụng allocation và swap policy.

### Câu 10 — Tăng limit trong YAML rồi chỉ restart

Bạn đổi `mem_limit: 256m` thành `512m`, sau đó chạy `docker compose restart api`. Limit đã chắc đổi chưa?

**Đáp án:** Chưa. Restart giữ cấu hình container lúc tạo; cần apply/recreate thích hợp và đọc lại `HostConfig.Memory` của container mới.

### Câu 11 — Exit 143 trong lúc deploy

API exit 143 ngay khi người vận hành gọi `docker compose down`. Có cần coi đó là crash ứng dụng không?

**Đáp án:** Không tự động. 143 thường liên quan SIGTERM bình thường trong quá trình stop. So thời điểm deploy, signal handling và request impact trước khi kết luận.

### Câu 12 — Exit 137 sau stop_grace_period

Ứng dụng bỏ qua SIGTERM, sau 10–30 giây bị SIGKILL và exit 137, `OOMKilled=false`. Nên kiểm tra gì?

**Đáp án:** `stop_signal`, `stop_grace_period`, PID 1/shell wrapper, handler/graceful draining; không tăng memory theo phản xạ.

### Câu 13 — Một child worker bị OOM nhưng main còn Up

Container chạy supervisor có 4 worker. Một worker chết, main vẫn chạy. `docker compose ps` có chắc báo `Exited` không?

**Đáp án:** Không. Trạng thái container gắn với PID 1; child có thể chết trong khi container vẫn Up. Cần app health/worker metrics/events và logs.

### Câu 14 — Vì sao không restart DB theo API?

API exit 1 vì sai environment, Redis và PostgreSQL vẫn healthy. Có nên `docker compose down -v` rồi up lại để sửa không?

**Đáp án:** Không. Làm vậy có thể xóa database/cache data và mất bằng chứng. Sửa environment/secret/command của API, áp dụng có kiểm soát.

### Câu 15 — Docker events có phải archive?

Bạn truy vấn `docker events --since 1w` nhưng không thấy sự kiện `oom` của tuần trước. Có chứng minh không xảy ra OOM không?

**Đáp án:** Không. Docker events có lịch sử hữu hạn, có thể đã trôi khỏi buffer hoặc ở Engine/container ID khác. Cần collector/kernel logs/metrics có retention.

### Câu 16 — Một job kết thúc 0 và liên tục restart

Service `seed` thực thi xong exit 0 nhưng `restart: always` làm nó chạy lại. Đây có phải crash loop do lỗi code không?

**Đáp án:** Không. Đó là vòng restart do policy không phù hợp với one-off job. Đặt restart `no`, quản lý idempotency và điều phối job đúng mục đích.

### Câu 17 — Có nên tắt OOM killer để “không bị kill”?

Một container tiêu thụ RAM tăng liên tục. Người vận hành đề nghị `oom_kill_disable: true`, không giới hạn memory. Có an toàn không?

**Đáp án:** Không. Điều đó có thể chuyển rủi ro sang Docker host hoặc tiến trình khác. Docker Docs khuyến cáo không vô hiệu OOM killer bừa bãi; cần profiling, hard limit hợp lý và capacity planning.

### Câu 18 — Số liệu stats sau restart

Worker vừa OOM và restart; `docker stats` hiện 18 MiB. Có chứng minh lúc trước worker không vượt 256 MiB không?

**Đáp án:** Không. Stats hiện tại không chứa peak lịch sử của process vừa chết. Cần memory timeline/monitoring và sự kiện OOM tương ứng.

---

## Tài liệu tham khảo

- [Docker Docs — docker compose ps: --all, --format json, ExitCode](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — docker compose logs: --since, --tail, --timestamps](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker inspect và các field container](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Engine API — ContainerState: ExitCode, OOMKilled, StartedAt, FinishedAt](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/ContainerState/)
- [Docker Docs — Docker restart policies và quy tắc 10 giây](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Docs — Compose services: restart](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Compose container spec: mem_limit, memswap_limit, stop_grace_period](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Resource constraints, memory, swap và OOM risks](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Docs — docker events: die, restart, oom, kill](https://docs.docker.com/reference/cli/docker/system/events/)
- [Docker Docs — docker compose events](https://docs.docker.com/reference/cli/docker/compose/events/)
- [Docker Docs — docker compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/)
- [Docker Docs — docker stats và memory accounting](https://docs.docker.com/reference/cli/docker/container/stats/)
- [Docker Docs — docker container ls: filtering exit 137 và SIGKILL](https://docs.docker.com/reference/cli/docker/container/ls/)
- [Docker Docs — Troubleshooting Docker daemon: Out of memory](https://docs.docker.com/engine/daemon/troubleshoot/)

**Ghi nhớ:** khi container Compose liên tục restart hoặc exit `137`, hãy **giữ bằng chứng trước khi recreate**, xác minh đúng Engine/project, đọc `ps -a`, `logs`, `inspect` với `ExitCode`, `OOMKilled`, `RestartCount`, memory limit và `StartedAt/FinishedAt`, rồi đối chiếu `docker events`. **137 có thể do OOM hoặc SIGKILL không liên quan RAM**; `unhealthy` khác `exited`, và `143` có thể là stop bình thường. Nếu thực sự OOM, điều tra cgroup/host memory, leak, spike, concurrency và swap trước khi chỉnh giới hạn. Khi xử lý lỗi, tránh vòng restart vô hạn, giữ secrets và **tuyệt đối không dùng `down -v` để “chữa crash”** vì có thể xóa dữ liệu bền vững.
