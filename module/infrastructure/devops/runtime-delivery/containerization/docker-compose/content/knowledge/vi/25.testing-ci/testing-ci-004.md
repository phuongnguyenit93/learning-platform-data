# Chờ dịch vụ sẵn sàng trước khi thực hiện kiểm thử trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Kiểm thử và CI  
> **Bài học:** Chờ dịch vụ sẵn sàng trước khi thực hiện kiểm thử

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **container đã được tạo**, **tiến trình đang chạy**, **service healthy**, **service sẵn sàng phục vụ nghiệp vụ** và **bài integration test thực sự đạt**.
2. Giải thích vì sao `docker compose up -d` hoặc `depends_on` dạng ngắn chưa đủ bảo đảm PostgreSQL/API đã sẵn sàng khi bài test bắt đầu.
3. Khai báo healthcheck phù hợp cho PostgreSQL bằng `pg_isready` và cho Python HTTP API bằng endpoint `/ready`, sử dụng `interval`, `timeout`, `retries`, `start_period` có chủ đích.
4. Kết hợp `depends_on.condition: service_healthy` với `docker compose up -d --wait --wait-timeout ...` và biết giới hạn của mỗi cơ chế.
5. Dùng **polling có deadline**, thay vì một lệnh `sleep` cố định, để chờ trạng thái cần thiết ở môi trường không hỗ trợ `--wait` hoặc khi cần xác minh nghiệp vụ sâu hơn.
6. Chạy hai kiểm thử một lần: **HTTP/API smoke test** và **PostgreSQL SQL test có xác thực**, trả exit code đúng cho CI.
7. Phân biệt `docker compose run --rm --no-deps`, `up --exit-code-from`, `--abort-on-container-exit` và profile `test` để không vô tình khởi chạy job hoặc dừng môi trường dùng chung.
8. Chẩn đoán lỗi readiness bằng `ps -a`, logs có timestamp, `docker inspect .State.Health`, lỗi SQL/secret/network và Docker context.
9. Thiết kế CI pipeline có deadline, project name cô lập, lưu bằng chứng khi thất bại và cleanup an toàn, không xóa nhầm dữ liệu bền vững.
10. Hiểu rằng readiness **không phải cam kết tính sẵn sàng liên tục**: dependency có thể mất sau startup và ứng dụng vẫn phải xử lý kết nối lỗi.

## 1. Vấn đề: Container chạy rồi nhưng test vẫn thất bại

Một pipeline kiểm thử tích hợp thường có các bước:

~~~bash
docker compose up -d
docker compose run --rm integration-test
~~~

Vấn đề là `up -d` trả về sau khi Compose khởi động container ở chế độ detach, **không có nghĩa** PostgreSQL đã tạo cluster, migration đã xong hoặc API đã mở cổng và sẵn sàng phục vụ request.

Ví dụ dòng thời gian:

~~~text
T+0s  docker compose up -d
T+1s  Container db ở trạng thái running
T+2s  Container api bắt đầu khởi động
T+3s  CI gửi request kiểm thử
T+3s  API chưa ready → connection refused / HTTP 503
T+8s  PostgreSQL hoàn thành init
T+9s  API mở kết nối DB thành công, /ready bắt đầu trả 200
~~~

Nếu pipeline chạy lại lần thứ hai và thấy pass, người vận hành có thể tưởng đây là lỗi ngẫu nhiên. Thực ra **thứ tự quan sát** đã sai: kiểm thử bắt đầu trước khi hệ thống đạt điều kiện sẵn sàng.

Đây là một dạng **race condition** giữa khởi động service và thực thi test, đặc biệt phổ biến ở CI runner chậm, Docker Desktop, image phải pull lần đầu hoặc database có init scripts.

### Điều không nên làm

~~~bash
docker compose up -d
sleep 10
docker compose run --rm integration-test
~~~

`sleep 10` có thể đủ hôm nay nhưng quá ngắn trên CI có tải, quá dài trên máy nhanh và không cho biết **đang chờ điều kiện gì**. Nếu PostgreSQL sai password hoặc SQL init lỗi, chờ thêm cũng không chữa được nguyên nhân.

### Thay bằng một hợp đồng sẵn sàng

~~~text
Khởi tạo stack
      │
      ▼
DB healthy? ── không ──► chờ có deadline / ghi bằng chứng nếu lỗi
      │ có
      ▼
API healthy/readiness OK? ── không ──► chờ có deadline / ghi bằng chứng
      │ có
      ▼
Chạy test SQL có xác thực + test HTTP nghiệp vụ
      │
      ├─ test pass → CI pass
      └─ test fail → CI fail, lưu logs/inspect, dọn đúng project
~~~

**Chờ readiness là tiền điều kiện của test, không phải chính bài test.**

## 2. Năm mức trạng thái phải phân biệt

| Mức | Câu hỏi | Bằng chứng tiêu biểu | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **Created** | Container đã được tạo chưa? | `docker compose ps -a` có container | Tiến trình đã chạy |
| **Running** | PID 1 đang chạy không? | `State.Running=true`, `ps` | Ứng dụng đã mở cổng hoặc DB đã init |
| **Healthy** | Healthcheck đang đạt không? | `State.Health.Status=healthy` | Mọi yêu cầu nghiệp vụ đều thành công |
| **Ready** | App có nhận và xử lý loại request cần thiết không? | Endpoint `/ready`, thử SQL/HTTP có mục tiêu | Trạng thái sẽ khỏe mãi |
| **Test passed** | Điều kiện kiểm thử của phiên bản này đã đạt? | Test container trả exit code 0 và assertion đúng | Hệ thống production không bao giờ lỗi |

Một healthcheck tốt nên gần với readiness cần thiết của môi trường đó, nhưng **đừng đánh đồng** tín hiệu healthy đơn giản với kiểm thử đầy đủ của ứng dụng.

### 2.1. Liveness khác readiness

Ví dụ Python API có hai endpoint:

~~~text
GET /live  → 200 khi HTTP server còn hoạt động
GET /ready → 200 khi API có thể kết nối TCP tới PostgreSQL
             503 khi DB không thể truy cập
~~~

Khi database restart:

- `/live` vẫn có thể 200.
- `/ready` chuyển sang 503.
- API không nhất thiết phải bị giết hoặc restart; nó có thể phục hồi kết nối khi DB quay lại.

Trong Docker Compose local, healthcheck là **một bộ kiểm tra sức khỏe mỗi service**. Nó không có hai loại probe liveness/readiness độc lập như một số orchestrator khác. Ta cần chọn một phép kiểm tra phù hợp cho mục tiêu startup/test và thiết kế thêm kiểm thử nghiệp vụ khi cần.

### 2.2. Healthy chỉ là tín hiệu theo một phép thử

Nếu healthcheck DB là `pg_isready`, nó cho biết PostgreSQL đang chấp nhận kết nối theo cách công cụ kiểm tra. Nó **không xác nhận** user ứng dụng có mật khẩu đúng, bảng đã tồn tại hay giao dịch SQL sẽ thành công.

Nếu API `/ready` chỉ thử TCP tới DB, nó cũng không xác nhận schema và authorization. Lab phía dưới sẽ cố ý tách **readiness nhẹ** khỏi **SQL smoke test có xác thực** để bạn thấy rõ giới hạn này.

## 3. `depends_on`: thứ tự khởi động không giống chờ sẵn sàng

### 3.1. Dạng ngắn chỉ cho quan hệ phụ thuộc cơ bản

~~~yaml
services:
  api:
    image: example/api:tested
    depends_on:
      - db

  db:
    image: postgres:17-alpine
~~~

Ở mẫu cú pháp này, `example/api:tested` là tên image minh họa, không phải image được cấp cho bài lab. Compose biết API phụ thuộc DB nên sẽ xét **thứ tự tạo/khởi động**. Tuy nhiên **container DB running chưa chắc PostgreSQL ready**.

Nếu API ngay lập tức mở connection tới `db:5432` trong khi PostgreSQL đang init, nó có thể bị `connection refused`. Điều này không nhất thiết là lỗi Docker DNS.

### 3.2. Dạng dài chờ `service_healthy`

~~~yaml
services:
  api:
    image: example/api:tested
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
~~~

Ở đây Compose chờ **healthcheck của DB báo healthy** trong giai đoạn khởi tạo API, thay vì chỉ chờ container DB chạy.

**Hai điều kiện bắt buộc để thiết kế này có ý nghĩa:**

1. Service `db` phải có healthcheck thực sự kiểm tra tín hiệu cần thiết.
2. App/API cần được thiết kế chịu được DB mất kết nối **sau startup**; `depends_on` không tự reconnect database ở runtime.

### 3.3. Phân biệt ba điều kiện dependency

| Điều kiện | Đợi điều gì? | Ví dụ phù hợp |
| --- | --- | --- |
| `service_started` | Dependency đã được khởi động | Trường hợp không cần chờ readiness sâu |
| `service_healthy` | Dependency có healthcheck và đang healthy | API chờ PostgreSQL, test chờ API |
| `service_completed_successfully` | Job dependency kết thúc mã 0 | Migration/setup job phải hoàn tất trước khi API hoặc test chạy |

Ví dụ cho migration job đã được quản lý:

~~~yaml
services:
  api:
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

Đây là **mẫu thiết kế**, chưa phải stack chạy được vì `migrate` cần command và migration tool thật. Nó thể hiện khác biệt giữa **database đang nhận kết nối** và **migration đã hoàn tất thành công**.

Không gắn `service_completed_successfully` lên service DB chạy lâu dài: database server không được thiết kế để kết thúc ngay với exit code 0 trước khi API bắt đầu.

### 3.4. `depends_on.restart: true` không phải retry tự động khi DB crash

Một số dạng dài có thuộc tính `restart: true` ở cấp quan hệ `depends_on`. Thuộc tính này phục vụ những thao tác Compose chủ động với dependency theo ngữ nghĩa được hỗ trợ, **không đồng nghĩa** Compose tự restart API bất cứ khi nào DB unhealthy hoặc mất kết nối.

Hãy tách nó khỏi:

~~~yaml
services:
  api:
    restart: unless-stopped
~~~

Đây là **restart policy của container**, cũng không phải cơ chế chờ readiness trước test.

## 4. Healthcheck: test đúng điều cần chờ

### 4.1. PostgreSQL: dùng công cụ có sẵn trong image

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 20s
~~~

Đọc đúng:

- `test`: command chạy **bên trong container PostgreSQL**. Docker Official Image PostgreSQL có `pg_isready`.
- `interval`: thời gian giữa các chu kỳ healthcheck theo lịch của Engine.
- `timeout`: thời gian cho mỗi probe trước khi bị coi là fail.
- `retries`: ngưỡng probe lỗi liên tiếp để đánh dấu unhealthy theo điều kiện startup/grace liên quan.
- `start_period`: khoảng grace cho startup. Một probe thành công sớm có thể làm container được coi là đã khởi động, nên các lỗi sau đó được tính theo quy tắc bình thường.

**Không chọn các số này chỉ để làm nhãn `unhealthy` biến mất.** Đo thời gian khởi tạo ở CI, giữ deadline tổng và tìm nguyên nhân nếu service không ready.

### 4.2. API: dùng công cụ thật sự có trong image

Với image Python:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
  interval: 3s
  timeout: 3s
  retries: 8
  start_period: 10s
~~~

Probe dùng **thư viện chuẩn Python**, nên không phụ thuộc `curl` có sẵn trong image Alpine hay không.

Dùng `127.0.0.1:8000` từ **chính API container**, không dùng `localhost:8088` của host và không phụ thuộc published ports.

Với service viết bằng ngôn ngữ khác, chọn công cụ/probe phù hợp được đóng gói trong image. Tránh cài quá nhiều gói debug vào production image chỉ để chạy `curl`.

### 4.3. Chọn `/ready` hay `/live` làm Compose healthcheck?

Cho bài kiểm thử tích hợp, dùng `/ready` có lợi vì Compose chờ API và dependency TCP đạt điều kiện cơ bản. Nhưng ở production có nhiều upstream biến động, một healthcheck quá phụ thuộc vào upstream có thể liên tục thành unhealthy dù ứng dụng vẫn xử lý được chức năng khác.

Không có một endpoint tối ưu cho mọi workload. Thiết kế rõ:

- Liveness nhẹ, phát hiện tiến trình treo.
- Readiness phản ánh điều kiện tối thiểu để phục vụ request quan trọng.
- Integration test xác minh schema, credential, business behavior.
- Monitoring xác minh xu hướng theo thời gian chứ không chỉ snapshot.

**Docker Engine thông thường không tự restart container chỉ vì healthcheck unhealthy.** Nếu muốn một hệ thống tự thay unhealthy task theo chính sách, đó là cơ chế orchestration riêng cần thiết kế, không phải thuộc tính tự có của Compose healthcheck.

## 5. `docker compose up --wait`: cổng chờ ở cấp Compose

### 5.1. Cú pháp cơ bản

~~~bash
docker compose up -d --wait
~~~

Với Compose plugin hỗ trợ `--wait`, lệnh chờ các service được chọn đạt trạng thái **running hoặc healthy theo cấu hình**. Tùy service:

- Có healthcheck: Compose có thể chờ trạng thái healthy.
- Không có healthcheck: trạng thái running có thể đủ, dù ứng dụng chưa ready.

Vì vậy một stack chỉ có `up --wait` nhưng không khai báo healthcheck thích hợp **vẫn có race**.

### 5.2. Phải có deadline

~~~bash
docker compose up -d --wait --wait-timeout 90 db api
~~~

Ở đây:

- `-d`: chạy ở chế độ detach; `--wait` cũng hàm ý chạy detach theo CLI được hỗ trợ.
- `--wait`: chờ điều kiện runtime của các service.
- `--wait-timeout 90`: giới hạn thời gian chờ bằng giây.
- `db api`: tập service core cần khởi động; các service phụ thuộc của chúng được xét theo mô hình.

Khi hết thời hạn mà điều kiện chưa đạt, lệnh phải được **xử lý là thất bại của bước chờ**; không chạy test tiếp theo như thể service đã sẵn sàng.

### 5.3. `--wait` không thay SQL assertion

Với PostgreSQL:

~~~bash
docker compose up -d --wait --wait-timeout 90 db api
~~~

sau đó vẫn nên có:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT 1;"
~~~

và một bài SQL test phù hợp dữ liệu/schema thật. `pg_isready` có thể healthy trong khi mật khẩu ứng dụng hoặc schema migration sai.

### 5.4. Kiểm tra phiên bản

~~~bash
docker compose version
docker compose up --help
~~~

Cờ `--wait`/`--wait-timeout` cần Compose plugin có hỗ trợ. Nếu dùng bản cũ hoặc công cụ triển khai khác, chuyển sang **polling có deadline** ở mục 6; không giả vờ option đã có.

### 5.5. Đừng nhầm với lệnh `docker compose wait`

Ở các phiên bản có subcommand `docker compose wait`, lệnh này phục vụ **chờ container dừng**, không phải sự thay thế tương đương cho `docker compose up --wait`. Kiểm tra semantics của CLI thay vì đoán chỉ từ tên từ “wait”.

## 6. Khi không có `--wait`: polling có deadline và điều kiện rõ ràng

Polling là một vòng lặp:

1. Kiểm tra tín hiệu readiness thật.
2. Nếu đạt, dừng vòng và tiếp tục kiểm thử.
3. Nếu chưa đạt nhưng còn thời gian, đợi ngắn rồi kiểm tra lại.
4. Nếu quá deadline, **fail và thu thập bằng chứng**.

Khác với `sleep 20`, thời gian chờ tùy vào kết quả quan sát được.

### 6.1. Bash: poll endpoint từ bên trong API container

Giả định core đã được tạo:

~~~bash
docker compose up -d db api
~~~

Bash script:

~~~bash
deadline=$((SECONDS + 90))

until docker compose exec -T api python -c \
  "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)" \
  >/dev/null 2>&1
do
  if (( SECONDS >= deadline )); then
    echo "ERROR: API readiness deadline exceeded" >&2
    docker compose ps -a
    docker compose logs --timestamps --tail=100 db api
    exit 1
  fi
  sleep 2
done

echo "PASS: API readiness"
~~~

**Điểm cần hiểu:**

- `SECONDS` là biến do Bash hỗ trợ; đoạn này không phải shell script POSIX thuần.
- `exec -T` tránh cấp pseudo-TTY, thích hợp trong CI hoặc script.
- Polling chạy trong container API, không cần publish host port.
- `sleep 2` ở đây **không phải chờ mù**: nó nằm giữa những lần probe và bị giới hạn bởi deadline.
- Nếu container API chưa chạy, `docker compose exec` thất bại; vòng lặp tiếp tục cho đến deadline, thay vì giả định API đã ready.

### 6.2. PowerShell: poll có giới hạn

Sau khi chạy:

~~~powershell
docker compose up -d db api
~~~

Dùng:

~~~powershell
$deadline = (Get-Date).AddSeconds(90)
$ready = $false

while ((Get-Date) -lt $deadline) {
    docker compose exec -T api python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
    if ($LASTEXITCODE -eq 0) {
        $ready = $true
        break
    }
    Start-Sleep -Seconds 2
}

if (-not $ready) {
    docker compose ps -a
    docker compose logs --timestamps --tail=100 db api
    throw "API readiness deadline exceeded"
}

Write-Output "PASS: API readiness"
~~~

Chú ý kiểm tra `$LASTEXITCODE` của **lệnh Docker được gọi trong vòng lặp**, không dựa vào việc PowerShell có in ra stderr hay không.

### 6.3. Poll lệnh nào?

| Đối tượng | Tín hiệu đơn giản | Tín hiệu sâu hơn |
| --- | --- | --- |
| PostgreSQL | `pg_isready` | `psql` đăng nhập đúng role và chạy SQL có assertion |
| API | HTTP `/ready` | Endpoint nghiệp vụ, gọi database/queue thật nếu cần |
| Queue | TCP/listener hoặc health endpoint | Consumer có thực sự nhận/ack message đúng không? |
| Cache | Ping theo protocol | Đọc/ghi key tạm có namespace riêng |
| Migration job | Exit code 0 của job | Kiểm tra schema version đã cập nhật |

Một readiness probe không nên làm biến đổi dữ liệu nhạy cảm ngoài dự kiến. Những kiểm thử ghi dữ liệu nên dùng namespace test/transaction rollback hoặc seed dữ liệu riêng.

## 7. Chọn quy trình CI: chờ core rồi chạy test một lần

Với một stack gồm DB, API và một test job, có hai kiểu phổ biến.

### 7.1. Kiểu A — Start/wait core, chạy test bằng `run --rm`

~~~bash
docker compose up -d --wait --wait-timeout 90 db api
docker compose --profile test run --rm --no-deps integration-test
~~~

Ý nghĩa:

- Core luôn chạy trước.
- Test là một **one-off container** có exit code.
- `--rm` dọn container test sau khi kết thúc.
- `--no-deps` nói rằng dependencies đã được khởi động và kiểm tra; không yêu cầu `run` tự start dependency.
- `--profile test` khai báo mục đích, dù việc chỉ định trực tiếp service có profile cũng có thể cho phép chạy nó.

Đây là mô hình dễ hiểu, đặc biệt khi có nhiều job kiểm thử chạy **tuần tự** và mỗi job cần exit code độc lập.

### 7.2. Kiểu B — Dùng `up --exit-code-from` trong CI cô lập

~~~bash
docker compose --profile test up --build \
  --abort-on-container-exit \
  --exit-code-from integration-test
~~~

Trong một project CI riêng có một test job hoàn tất và các dependency chạy lâu dài, `--exit-code-from` cho phép lệnh `up` trả exit code của test được chỉ định. `--abort-on-container-exit` dừng các service trong phiên `up` khi một container kết thúc; cờ exit-code-from đã hàm ý hành vi abort-on-container-exit theo Compose CLI.

Cần thận trọng:

- Nếu profile test có **nhiều one-off jobs**, job hoàn tất đầu tiên có thể khiến cả phiên `up` dừng trước khi các job khác hoàn thành.
- Nếu chạy trong một môi trường dev dùng chung, `--abort-on-container-exit` có thể dừng các service mà người khác vẫn đang dùng.
- Không dùng `up -d` cho test job nếu mục tiêu là **CI nhận exit code của test**.

Với nhiều bài kiểm thử độc lập, luồng `up -d --wait` rồi `run --rm` từng test thường dễ kiểm soát hơn.

### 7.3. Vì sao job test không nên `restart: always`?

Test là một chương trình chạy xong thì trả `0` nếu pass và khác 0 nếu fail. Cấu hình:

~~~yaml
restart: "no"
~~~

giúp giữ rõ ngữ nghĩa **mỗi invocation là một kết quả test**. Không ép test script chạy vòng lặp vô tận bằng restart policy để “giữ container xanh”.

## 8. Lab đầy đủ: PostgreSQL + Python API + hai smoke tests

Lab sử dụng:

- `db`: PostgreSQL 17, named volume, file secret, healthcheck bằng `pg_isready`.
- `api`: Python HTTP server, có `/live` và `/ready`, chỉ truy cập database qua Docker network.
- `api-smoke`: Python client kiểm tra HTTP response và nội dung JSON.
- `db-smoke`: PostgreSQL client dùng `psql` với mật khẩu từ secret để xác minh **SQL và dữ liệu seed**, không chỉ TCP.
- Hai test service được đặt trong profile `test`; chúng **không chạy cùng `up -d` mặc định**.

Không publish database hoặc API ra host trong cấu hình lõi. Tất cả smoke tests chạy trong cùng Compose network. Điều này giảm xung đột host ports giữa các CI jobs.

### 8.1. Cấu trúc thư mục

~~~text
readiness-ci-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── db/
│   └── init/
│       └── 001_seed.sql
├── tests/
│   └── http_smoke.py
└── secrets/
    └── db_password.txt
~~~

Bash/Zsh:

~~~bash
mkdir -p readiness-ci-lab/api readiness-ci-lab/db/init readiness-ci-lab/tests readiness-ci-lab/secrets
cd readiness-ci-lab
printf '%s' 'local-lab-only-change-me' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force readiness-ci-lab\api | Out-Null
New-Item -ItemType Directory -Force readiness-ci-lab\db\init | Out-Null
New-Item -ItemType Directory -Force readiness-ci-lab\tests | Out-Null
New-Item -ItemType Directory -Force readiness-ci-lab\secrets | Out-Null
Set-Location readiness-ci-lab
[System.IO.File]::WriteAllText(
    (Join-Path (Get-Location) "secrets/db_password.txt"),
    "local-lab-only-change-me",
    (New-Object System.Text.UTF8Encoding($false))
)
~~~

Tệp `.gitignore`:

~~~gitignore
secrets/
.env
__pycache__/
*.pyc
~~~

Mật khẩu trong lab chỉ để học, không dùng làm credential production. Không commit secret thật hoặc in giá trị vào CI output.

### 8.2. SQL seed: `db/init/001_seed.sql`

~~~sql
CREATE TABLE IF NOT EXISTS ci_markers (
    name text PRIMARY KEY,
    value text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO ci_markers (name, value)
VALUES ('schema', 'ready')
ON CONFLICT (name) DO NOTHING;
~~~

Docker Official Image PostgreSQL chạy các script init phù hợp trong `/docker-entrypoint-initdb.d` **khi cluster được tạo lần đầu**, không tự chạy lại mỗi lần container restart/recreate.

Vì vậy CI cần project/volume test sạch theo chủ đích hoặc migration/seed mechanism rõ ràng. Nếu bạn tái dùng một named volume đã có cluster nhưng chưa chứa bảng `ci_markers`, `db-smoke` sẽ fail **đúng**, giúp phát hiện giả định sai về trạng thái dữ liệu.

### 8.3. API image: `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

File `api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__/
*.pyc
secrets/
~~~

Image chỉ cần Python standard library, không phải cài thêm `curl` hoặc package database client. `EXPOSE` là metadata; vì Compose không khai báo `ports` cho API, endpoint API chỉ được dùng qua Docker network trong lab.

### 8.4. API code: `api/app.py`

~~~python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
BOOT_DELAY_SECONDS = float(os.environ.get("BOOT_DELAY_SECONDS", "0"))


def database_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status = 200
            payload = {"service": "api", "live": True}

        elif self.path == "/ready":
            db_ok = database_tcp_reachable()
            status = 200 if db_ok else 503
            payload = {
                "service": "api",
                "ready": db_ok,
                "dbTcpReachable": db_ok,
            }

        elif self.path == "/":
            status = 200
            payload = {"service": "api", "message": "hello from Compose"}

        else:
            status = 404
            payload = {"error": "not found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    if BOOT_DELAY_SECONDS > 0:
        print(f"API warming up for {BOOT_DELAY_SECONDS}s", flush=True)
        time.sleep(BOOT_DELAY_SECONDS)

    print(f"API listening at :8000; DB={DB_HOST}:{DB_PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Giải thích:

- `/live` kiểm tra HTTP server còn đáp ứng.
- `/ready` thử mở TCP tới `db:5432`, trả HTTP 503 nếu DB không thể kết nối.
- `/` là endpoint nghiệp vụ tối giản để smoke test xác minh payload dự kiến.
- `BOOT_DELAY_SECONDS` mặc định bằng 0, có thể tăng trong **lab riêng** để mô phỏng startup chậm và kiểm tra `--wait-timeout`.
- API bind `0.0.0.0:8000` **bên trong container** để `api-smoke` cùng network có thể gọi qua `api:8000`.

**Giới hạn chủ đích:** code API không đọc dữ liệu SQL; phép readiness TCP **không xác minh** credential/schema. `db-smoke` sẽ kiểm tra phần đó bằng `psql` ở bước riêng.

### 8.5. HTTP test: `tests/http_smoke.py`

~~~python
import json
import sys
import urllib.request

BASE = "http://api:8000"


def get_json(path):
    with urllib.request.urlopen(BASE + path, timeout=5.0) as response:
        if response.status != 200:
            raise AssertionError(f"{path}: HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


try:
    live = get_json("/live")
    if live.get("live") is not True:
        raise AssertionError("/live did not report true")
    print("PASS /live")

    ready = get_json("/ready")
    if ready.get("ready") is not True:
        raise AssertionError("/ready did not report true")
    print("PASS /ready")

    root = get_json("/")
    if root.get("message") != "hello from Compose":
        raise AssertionError("Unexpected application payload")
    print("PASS application response")

except Exception as exc:
    print(f"FAIL api-smoke: {type(exc).__name__}: {exc}", file=sys.stderr)
    sys.exit(1)

print("PASS API smoke suite")
~~~

Test có **assertion cụ thể** về HTTP status và JSON content; nó không chỉ thử “cổng đã mở”. Mọi exception trong kiểm tra sẽ làm tiến trình thoát mã khác 0, để Docker Compose và CI ghi nhận thất bại.

### 8.6. `compose.yaml` đầy đủ

~~~yaml
name: readiness_ci_lab

services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
      - type: bind
        source: ./db/init
        target: /docker-entrypoint-initdb.d
        read_only: true
        bind:
          create_host_path: false
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U app -d appdb"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: readiness-api:dev
    restart: unless-stopped
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      BOOT_DELAY_SECONDS: "0"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 3s
      timeout: 3s
      retries: 8
      start_period: 10s

  api-smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    command: ["python", "/tests/http_smoke.py"]
    restart: "no"
    volumes:
      - type: bind
        source: ./tests/http_smoke.py
        target: /tests/http_smoke.py
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      api:
        condition: service_healthy
    networks:
      - backend

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -h db -U app -d appdb \
          -c "SELECT value FROM ci_markers WHERE name = 'schema';")"
        test "$$result" = "ready" || {
          echo "FAIL database seed/schema assertion" >&2
          exit 1
        }
        echo "PASS database SQL assertion"
    restart: "no"
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

networks:
  backend: {}

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 8.7. Ý nghĩa quan trọng của file Compose

| Thành phần | Tại sao cần? |
| --- | --- |
| `db.healthcheck` | Cho Compose tín hiệu sẵn sàng ở tầng PostgreSQL listener |
| `api.depends_on.db.service_healthy` | API được khởi tạo sau khi DB healthy |
| `api.healthcheck` | Cho `up --wait` tín hiệu API readiness cơ bản |
| `api-smoke.depends_on.api.service_healthy` | Test job không chạy trước khi API healthy nếu Compose tự xét dependency |
| `db-smoke.depends_on.db.service_healthy` | SQL job phụ thuộc DB healthy |
| `profiles: ["test"]` | One-off jobs không chạy cùng `up -d` mặc định |
| `restart: "no"` trên smoke jobs | Exit code của bài test không bị restart policy che khuất |
| `backend` | Service dùng Docker DNS `api` và `db`, không cần publish host ports |
| `pg_data` | Cluster PostgreSQL giữ dữ liệu qua recreate trong cùng project/volume |
| `db_password` | Cấp secret file cho DB và SQL test, không hardcode password vào YAML |
| `/docker-entrypoint-initdb.d` | SQL seed chạy khi cluster khởi tạo lần đầu |

### 8.8. Vì sao có `$$` trong lệnh `db-smoke`?

Trong Compose YAML:

~~~yaml
command:
  - |
    export PGPASSWORD="$$(cat /run/secrets/db_password)"
    result="$$(psql -At -c "SELECT 1;")"
    echo "$$result"
~~~

`$$` giúp Compose giữ lại dấu `$` để **shell bên trong test container** thực hiện `$(...)`. Nếu viết `$` trực tiếp trong trường có interpolation, Compose có thể tìm cách nội suy biến từ host trước khi tạo container.

Lệnh test thật còn sử dụng `-v ON_ERROR_STOP=1` để `psql` thoát lỗi khi một câu SQL thất bại, và `test "$$result" = "ready"` để kiểm tra **giá trị dữ liệu**, tránh false positive từ một câu `SELECT` trả về hàng rỗng nhưng exit code 0.

Không in mật khẩu hoặc toàn bộ environment vào CI logs. `PGPASSWORD` là cơ chế đơn giản cho container test; với hệ thống thật cần cân nhắc `PGPASSFILE`/secret provider và policy process environment.

## 9. Thực hành 1 — Chờ core healthy rồi chạy hai bài test

### 9.1. Kiểm tra cấu hình

Đặt terminal trong `readiness-ci-lab`:

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --profiles
~~~

`config --quiet` chỉ kiểm tra **mô hình Compose**, không pull image, không xác minh SQL seed đã chạy hoặc API đang healthy.

`config --profiles` liệt kê profile **được định nghĩa**. Sự xuất hiện của `test` không có nghĩa test jobs sẽ chạy cùng `up -d`.

### 9.2. Build API và start/wait core

~~~bash
docker compose build api
docker compose up -d --wait --wait-timeout 90 db api
docker compose ps -a
~~~

Với plugin hỗ trợ cờ tương ứng, Compose chờ `db` và `api` healthy. Nếu lệnh hết hạn hoặc một service lỗi, **không tiếp tục chạy test**, chuyển sang bước chẩn đoán.

Trong terminal PowerShell, các lệnh Docker trên cũng dùng được như trên; cần kiểm tra `$LASTEXITCODE` sau lệnh trong script CI PowerShell, vì một command external trả non-zero không luôn tự thành exception.

### 9.3. Truy vấn seed từ trong DB container

~~~bash
docker compose exec -T db psql -U app -d appdb \
  -c "SELECT name, value FROM ci_markers ORDER BY name;"
~~~

Kỳ vọng:

~~~text
  name  | value
--------+-------
 schema | ready
(1 row)
~~~

Đây là ví dụ truy cập qua local socket trong DB container theo chính sách authentication mặc định của image lab. Phép kiểm tra **có mật khẩu qua network** được thực hiện bởi `db-smoke` ở bước kế tiếp.

### 9.4. Chạy SQL smoke test có xác thực

~~~bash
docker compose --profile test run --rm --no-deps db-smoke
~~~

Kỳ vọng:

~~~text
PASS database SQL assertion
~~~

Lệnh này sử dụng password từ secret, kết nối tới hostname `db` qua `backend`, chạy SQL và so sánh kết quả với `ready`. Nếu table không tồn tại, mật khẩu sai hoặc DB lỗi, `psql`/shell trả exit code non-zero.

### 9.5. Chạy HTTP smoke test

~~~bash
docker compose --profile test run --rm --no-deps api-smoke
~~~

Kỳ vọng:

~~~text
PASS /live
PASS /ready
PASS application response
PASS API smoke suite
~~~

Cả hai one-off tests có exit code riêng. Việc dùng `--no-deps` **ở đây có chủ đích** vì core đã được `up --wait` xác minh trước; nếu gọi job trên một project chưa khởi động DB/API, `--no-deps` không tự tạo dependency để cứu bài test.

### 9.6. Không cần published port

Trong lab không có:

~~~yaml
ports:
  - "5432:5432"
  - "8000:8000"
~~~

Client test nằm trong cùng network và dùng `db:5432`, `api:8000`. Host port không cần thiết cho integration test kiểu này và có thể gây xung đột giữa nhiều CI jobs trên cùng Docker Engine.

Muốn quan sát API từ host lúc phát triển, có thể bổ sung **file override dev** publish loopback theo mục đích, nhưng đừng mặc định mở cổng DB ra Internet chỉ để chạy test.

## 10. Thực hành 2 — Chứng minh vì sao `sleep` cố định dễ gây race

### 10.1. Mô phỏng API warm-up chậm

Trong lab riêng, tạo một override file `compose.slow.yaml`:

~~~yaml
services:
  api:
    environment:
      BOOT_DELAY_SECONDS: "15"
~~~

Compose merge mapping `environment` giữa các file, nên `DB_HOST` và `DB_PORT` từ file nền vẫn còn.

Khởi động có ép recreate API với hai file:

~~~bash
docker compose -f compose.yaml -f compose.slow.yaml \
  up -d --force-recreate api
~~~

Nhờ `BOOT_DELAY_SECONDS=15`, API chưa mở port ngay khi container vừa `running`.

### 10.2. So sánh ba phép kiểm tra

~~~bash
docker compose -f compose.yaml -f compose.slow.yaml ps -a
~~~

Có thể thấy API ở trạng thái running nhưng healthcheck `starting`. Nếu lúc này chạy test HTTP, nó có thể thất bại vì API chưa lắng nghe.

Thử chờ có deadline quá ngắn:

~~~bash
docker compose -f compose.yaml -f compose.slow.yaml \
  up -d --wait --wait-timeout 5 api
~~~

Nếu API đang trong giai đoạn warm-up 15 giây, deadline 5 giây có thể thất bại. Nhưng kết quả còn phụ thuộc thời điểm chạy: nếu bạn gọi lệnh sau khi app đã warm-up xong thì nó sẽ pass. Để có phép thử nhất quán, **recreate API ngay trước mỗi lần đo**.

Sau đó dùng deadline phù hợp:

~~~bash
docker compose -f compose.yaml -f compose.slow.yaml \
  up -d --wait --wait-timeout 90 api
~~~

Kỳ vọng API healthy khi warm-up hoàn tất và DB vẫn reachable.

### 10.3. Kết luận

- `sleep 5` không cho biết app đã ready; nó chỉ tiêu thụ 5 giây.
- `up --wait-timeout 5` có thể fail sớm và cung cấp tín hiệu test precondition chưa đạt.
- `up --wait-timeout 90` có thể pass khi readiness thật đạt.
- Deadline nên dựa trên thời gian startup đo được ở môi trường thực tế, không phải cứ tăng vô hạn.

### 10.4. Khôi phục file Compose chính

~~~bash
docker compose -f compose.yaml \
  up -d --force-recreate api
docker compose -f compose.yaml ps
~~~

Không chạy tiếp các lệnh khác với override chậm nếu mục tiêu là test stack mặc định. Dùng cùng tập file `-f` khi điều tra để biết cấu hình nào đang có hiệu lực.

## 11. Thực hành 3 — Healthcheck sai khiến `--wait` không thể pass

### 11.1. Tạo một cấu hình probe sai có chủ đích

Tệp `compose.bad-health.yaml`:

~~~yaml
services:
  api:
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9999/ready', timeout=1)"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 5s
~~~

HTTP server thật lắng nghe cổng **8000**, không phải 9999.

### 11.2. Recreate API với bad probe

~~~bash
docker compose -f compose.yaml -f compose.bad-health.yaml \
  up -d --force-recreate api

docker compose -f compose.yaml -f compose.bad-health.yaml \
  ps -a
~~~

Sau đủ các chu kỳ, trạng thái health của API có thể thành `unhealthy`, mặc dù tiến trình HTTP vẫn chạy.

### 11.3. Inspect health log

Lấy ID API từ đúng project:

~~~bash
docker compose ps -q api
~~~

Bash:

~~~bash
CID="$(docker compose ps -q api)"
docker inspect "$CID" --format '{{json .State.Health}}'
docker inspect "$CID" --format 'status={{.State.Status}} restarts={{.RestartCount}}'
~~~

PowerShell:

~~~powershell
$cid = docker compose ps -q api
docker inspect $cid --format '{{json .State.Health}}'
docker inspect $cid --format 'status={{.State.Status}} restarts={{.RestartCount}}'
~~~

Kỳ vọng health log mô tả probe lỗi kết nối đến cổng 9999. `RestartCount` không nhất thiết tăng vì **healthcheck unhealthy không tự động làm Engine restart container**.

### 11.4. Kiểm tra app thật vẫn phản hồi

~~~bash
docker compose exec -T api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2).status)"
~~~

Kỳ vọng HTTP 200. Như vậy nguyên nhân là **healthcheck URL sai**, không phải API process đã chết.

### 11.5. Sửa gốc lỗi, không tăng `retries`

Bỏ override bad health, áp dụng lại file gốc:

~~~bash
docker compose -f compose.yaml up -d --force-recreate api
docker compose -f compose.yaml up -d --wait --wait-timeout 90 api
~~~

Tăng `retries` từ 3 lên 30 chỉ làm chậm thời điểm đánh dấu unhealthy; nó không đổi cổng 9999 thành 8000. Chờ readiness tốt là **đo đúng tín hiệu**, không phải làm yếu tín hiệu báo lỗi.

## 12. Thực hành 4 — DB biến mất sau startup: `depends_on` không tự chữa

Khi stack đang khỏe, chạy trên môi trường lab độc lập:

~~~bash
docker compose stop db
docker compose ps -a
~~~

API có thể vẫn chạy, vì code demo không thoát khi DB mất kết nối.

Kiểm tra trong API container:

~~~bash
docker compose exec -T api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2).status)"
~~~

`/live` có cơ sở vẫn trả 200.

Còn `/ready`:

~~~bash
docker compose exec -T api python -c \
  "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
~~~

sẽ trả lỗi HTTP 503 khi DB không reachable. Đây là **kết quả chẩn đoán hợp lệ**, không phải dấu hiệu bạn cần tăng healthcheck retries mãi mãi.

Khôi phục:

~~~bash
docker compose start db
docker compose up -d --wait --wait-timeout 90 db api
docker compose --profile test run --rm --no-deps api-smoke
~~~

Nếu API có connection pool thật, nó cần cơ chế reconnect và xử lý transaction lỗi sau khi DB hồi phục; demo `socket.create_connection` không mô phỏng toàn bộ vòng đời SQL client.

**Ghi nhớ:** `depends_on.condition: service_healthy` xử lý readiness trong **thời điểm startup do Compose điều phối**, không duy trì tính khỏe liên tục của toàn bộ hệ thống và không tự thử lại business request thất bại.

## 13. Những sự cố readiness dễ bị che bởi timeout và retry

| Triệu chứng | Nguyên nhân có thể | Bằng chứng nên đọc | Hướng sửa |
| --- | --- | --- | --- |
| API test `Connection refused` ngay sau `up -d` | API chưa mở listener | `ps -a`, API logs, health state | `--wait`, healthcheck, deadline |
| DB đang `running` nhưng test SQL lỗi | PostgreSQL còn init hoặc credential/schema sai | DB logs, `pg_isready`, `psql` | Chờ đúng tín hiệu, sửa init/auth |
| `--wait` hết timeout | Khởi động chậm hoặc service không bao giờ healthy | `State.Health.Log` và timestamp logs | Phân loại lỗi trước khi tăng timeout |
| API healthy nhưng SQL test fail | Healthcheck chỉ kiểm TCP | `db-smoke` stderr/exit code | SQL migration, role, seed |
| `curl: not found` trong health log | Image không có curl | Probe output | Dùng Python/std library hoặc công cụ có thật |
| `pg_isready` healthy nhưng password sai | Probe không xác thực đầy đủ | `psql` qua network với credential thật | Sửa secret/role |
| Init SQL có syntax error | First-run script thất bại, cluster có thể đã tồn tại một phần | DB logs theo timestamp | Sửa SQL/migration; reset test volume có kiểm soát |
| API chỉ bind `127.0.0.1` | Test container không gọi được service IP | Listener/config API | Bind `0.0.0.0` trong container nếu cần peer access |
| Test dùng `localhost` để gọi DB | `localhost` là chính test container | Test command/hostname | Dùng `db:5432` qua Docker network |
| Test chạy được local nhưng không ở CI | Race, runner CPU/storage khác, secret/path/ports khác | Timeline, Compose version, context | Deadline, isolation, đúng nguồn config |
| CI báo pass nhưng test job thực ra exit 1 | Dùng `up -d` hoặc bỏ qua exit code | Pipeline shell status/log | Dùng `run --rm`/`--exit-code-from` |
| `unhealthy` nhưng PID vẫn sống | Probe sai, dependency lỗi; Engine không auto restart | `State.Health`, `RestartCount` | Sửa probe/ứng dụng, không restart mù |
| Restart loop khi app boot | App process thoát do config, permission, binary lỗi | `ExitCode`, `OOMKilled`, logs | Sửa nguyên nhân gốc |
| Test fail ngẫu nhiên khi nhiều jobs | Dùng chung project name/volume/host port | `docker compose config`, resource labels | Project name riêng, no host ports |
| DB “trống” khi chạy CI | New project/new volume hoặc first-run init chưa chạy | Volume inspect, SQL marker | Seed dữ liệu theo job, test schema |
| CI cleanup xóa DB dev | Dùng nhầm Docker context/project hoặc `down -v` | Command/env, volume labels | Namespace và quyền cleanup rõ |
| One-off test chạy mãi | Đặt `restart: always` hoặc command không kết thúc | `ps -a`/logs/command | Job có kết quả và exit code xác định |
| Startup bị treo trong migration | Deadlock, SQL dài hoặc lock contention | DB logs, migration logs/locks | Deadline, migration runbook, rollback |
| Test mất kết nối sau khi đã pass readiness | Dependency mất sau startup | Runtime metrics, app logs | Retry có backoff, idempotency, monitoring |

### 13.1. Chuỗi chẩn đoán theo lớp

~~~text
1. docker context show
       │
       ▼
2. docker compose config --quiet
       │
       ▼
3. docker compose ps -a
       │
       ▼
4. docker compose logs --timestamps --tail=...
       │
       ▼
5. docker inspect .State.Health / ExitCode / RestartCount
       │
       ▼
6. Network + ports + secret + volume/PGDATA
       │
       ▼
7. Thử readiness bằng đúng client trong container/network
       │
       ▼
8. Chạy SQL/HTTP assertion và ghi exit code
       │
       ▼
9. Sửa nguyên nhân; chỉ điều chỉnh timeout khi có bằng chứng
~~~

### 13.2. Lệnh chẩn đoán

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=150 db api
docker compose ps -q db
docker compose ps -q api
~~~

Sau khi lấy ID thực:

~~~bash
docker inspect API_CID --format '{{json .State.Health}}'
docker inspect DB_CID --format '{{json .State.Health}}'
docker inspect API_CID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
docker inspect DB_CID --format '{{json .Mounts}}'
~~~

- `Health.Log` chứa các probe gần đây, nhưng không nhất thiết là lịch sử dài hạn.
- `ExitCode=137` không **tự chứng minh** OOM; cần `OOMKilled` và evidence bổ sung.
- Một container mới sau `recreate` có thể có `RestartCount=0` dù service đã được thay container nhiều lần.
- `docker compose logs` phản ánh stdout/stderr theo logging driver; một lỗi runtime xảy ra trước khi app chạy có thể cần `State.Error`/Engine logs.

Đừng chia sẻ toàn bộ `docker inspect` công khai nếu trong model có biến môi trường hoặc đường dẫn nhạy cảm.

## 14. Đặt timeout/retry có lý do, không làm CI chờ mãi

### 14.1. Ba tầng timeout

| Tầng | Ví dụ | Mục đích |
| --- | --- | --- |
| **Probe timeout** | `healthcheck.timeout: 3s` | Một lần kiểm tra không được treo quá lâu |
| **Readiness deadline** | `--wait-timeout 90` | Toàn bộ bước khởi động phải hoàn tất trong khoảng thời gian có giới hạn |
| **Test/CI job timeout** | Deadline của test và runner | Ngăn cả pipeline treo vô hạn khi nghiệp vụ/test lỗi |

Ngoài ba tầng đó còn có connection/read timeout trong code client, thời gian migration và thời hạn dừng container. Chúng phải được **thiết kế tương thích**, không sao chép một giá trị cho mọi nơi.

### 14.2. Phải đo thời gian startup thực tế

Khi chọn deadline, ghi nhận:

- Thời gian pull/build image (có thể tách khỏi `up --wait`).
- Thời gian initdb/seed/migrate dữ liệu.
- Thời gian API warm-up và mở listener.
- Thời gian để healthcheck quan sát trạng thái healthy.
- Độ biến thiên trên runner đang tải và các nền tảng Docker khác nhau.

Ví dụ, nếu startup p99 của test stack khoảng 35 giây, deadline 90 giây có thể tạo khoảng dự phòng phù hợp **trong bối cảnh cụ thể**, nhưng không phải một quy tắc bắt buộc cho mọi dự án.

### 14.3. Tăng retries khi nào hợp lý?

Có cơ sở khi:

- Service khởi động chậm **đã được đo** và có tiến triển.
- Probe chưa ổn định trong một khoảng warm-up ngắn, có log/metrics giải thích.
- Hệ thống chấp nhận một số lỗi tạm thời và vẫn cần cảnh báo kịp thời.

Không hợp lý khi:

- Healthcheck URL/port sai.
- Image thiếu command probe.
- Secret/mật khẩu sai.
- DB bị lỗi data directory/SQL init.
- API crash ngay khi start.
- Test sử dụng nhầm `localhost`.

Đối với kết nối runtime có thể lỗi thoáng qua, ứng dụng cần timeout, bounded retry, exponential backoff/jitter và xử lý idempotency. Những thứ đó **không đồng nhất** với `healthcheck.retries`.

## 15. CI script tham khảo: fail-fast, thu logs và cleanup đúng project

Mẫu dưới đây dùng **Bash** trên runner có Docker/Compose plugin hiện đại và có checkout repository chứa các file lab. CI phải cấp file `secrets/db_password.txt` trước khi chạy, qua cơ chế quản lý secret của runner.

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

# CI_JOB_ID trong ví dụ là định danh ngắn chỉ gồm chữ/số hợp lệ.
PROJECT="readiness_ci_${CI_JOB_ID:-$RANDOM}"
COMPOSE=(docker compose -p "$PROJECT")

cleanup() {
  code=$?
  trap - EXIT

  if (( code != 0 )); then
    echo "=== Compose failure diagnostics ===" >&2
    "${COMPOSE[@]}" ps -a || true
    "${COMPOSE[@]}" logs --timestamps --tail=150 || true
  fi

  # Chỉ xóa volumes vì project này là test ephemeral, riêng cho job.
  "${COMPOSE[@]}" down -v --remove-orphans || true
  exit "$code"
}

trap cleanup EXIT

"${COMPOSE[@]}" config --quiet
"${COMPOSE[@]}" build api
"${COMPOSE[@]}" up -d --wait --wait-timeout 90 db api

# Từng test có exit code riêng; lệnh nonzero dừng script.
"${COMPOSE[@]}" --profile test run --rm --no-deps db-smoke
"${COMPOSE[@]}" --profile test run --rm --no-deps api-smoke

echo "PASS integration suite"
~~~

### 15.1. Vì sao script này rõ ràng?

- `set -Eeuo pipefail` giúp shell xử lý lỗi nghiêm ngặt hơn.
- `PROJECT` được chọn theo **job**, tránh xung đột volume/network với CI job khác.
- `COMPOSE` là Bash array, giúp tất cả lệnh dùng cùng `-p`.
- `--wait --wait-timeout` fail trước khi chạy test nếu core chưa sẵn sàng.
- `db-smoke` và `api-smoke` trả exit code trực tiếp cho runner.
- `trap cleanup EXIT` chạy cleanup ngay cả khi lệnh test thất bại; khi lỗi, nó thu `ps` và logs **trước** khi xóa container.
- `down -v` **chỉ chấp nhận được** ở đây vì giả định project mới, volume test được sở hữu riêng và dữ liệu không cần giữ. Không chuyển nguyên lệnh cleanup này sang máy phát triển hoặc môi trường có database quan trọng.

### 15.2. Những giả định cần hiện thực hóa trong CI thật

- `CI_JOB_ID` phải tạo ra project name hợp lệ và đủ duy nhất; nếu runner chạy nhiều job song song, dùng định danh của hệ thống CI thay vì chỉ dựa vào mặc định ngẫu nhiên.
- Test secret file được tạo ở thư mục đúng và có quyền phù hợp; không commit secret thật.
- Runner có quyền truy cập Docker Engine được quản trị, image registry và build context.
- Script đang đứng trong đúng project directory.
- Các image tags/digests, Compose version và CPU/architecture được kiểm soát phù hợp yêu cầu tái tạo.
- Đặt CI job timeout lớn hơn ngân sách startup + test + cleanup.
- Nếu cần lưu logs/artifacts lâu dài, ghi chúng vào cơ chế CI artifact sau khi đã lọc dữ liệu nhạy cảm.

### 15.3. Không dùng chung named volume giữa nhiều PostgreSQL servers

Ngay cả khi hai jobs có tên project khác nhau, việc khai báo một volume cố định:

~~~yaml
volumes:
  pg_data:
    name: global-postgres-data
~~~

có thể khiến các project dùng **chung nguồn dữ liệu**, không còn tách biệt. Hai PostgreSQL instances cùng dùng một data directory không phải replication và có thể gây lỗi nặng.

Trong lab, giữ:

~~~yaml
volumes:
  pg_data: {}
~~~

để Compose gắn volume theo project name. Nếu cần external volume, phải có ownership/lifecycle rõ và không đồng thời ghi vào database cluster ngoài cơ chế database hỗ trợ.

## 16. Dữ liệu bền vững và test isolation: đừng để lần test trước ảnh hưởng lần sau

### 16.1. Initialization chỉ chạy khi data directory còn trống

Với PostgreSQL official image, SQL trong `/docker-entrypoint-initdb.d` chạy trong lần khởi tạo cluster. Nếu volume đã có cluster, thay file `001_seed.sql` không tự tạo lại schema.

Khi CI muốn **cùng dữ liệu ban đầu**, nên:

1. Dùng project/volume **mới** cho mỗi job hoặc một cơ chế reset có kiểm soát.
2. Chạy migration/seed được version hóa.
3. Xác minh schema và marker qua SQL test.
4. Dọn volume test theo chính sách sau khi thu artifact.

Không dựa vào việc `docker compose up -d` sẽ chạy init SQL trong mọi lần.

### 16.2. Readiness thành công nhưng data khác nhau vẫn làm test flaky

Hai CI jobs cùng dùng một DB volume có thể tranh chấp seed data, lock, sequence ID hoặc transaction. `pg_isready` vẫn healthy, nhưng test A có thể xóa record mà test B cần.

Vì vậy readiness **không thay** data isolation. Có thể dùng database/schema riêng mỗi job, transactions rollback hoặc container project/volume riêng tùy mục tiêu test.

### 16.3. Kiểm tra data trước khi cleanup

Trong lab, để quan sát persistence qua recreate:

~~~bash
docker compose exec -T db psql -U app -d appdb \
  -c "SELECT name, value FROM ci_markers ORDER BY name;"

docker compose up -d --force-recreate db
docker compose up -d --wait --wait-timeout 90 db api

docker compose exec -T db psql -U app -d appdb \
  -c "SELECT name, value FROM ci_markers ORDER BY name;"
~~~

Khi container DB được thay nhưng cùng volume được tái gắn đúng `/var/lib/postgresql/data`, marker có cơ sở còn. Đó là test persistence, **không phải backup/restore test**.

Lệnh:

~~~bash
docker compose down
~~~

thường giữ named volume. Ngược lại:

~~~bash
docker compose down -v
~~~

có thể xóa named volume thuộc project. Không chạy `down -v` với dữ liệu cần giữ; trong CI ephemeral thì chỉ được dùng khi đã xác nhận đúng project/context và ownership.

## 17. Sự sẵn sàng khi phụ thuộc thay đổi ở runtime

Readiness tại thời điểm CI bắt đầu không bảo đảm quá trình kiểm thử 20 phút tiếp theo luôn có DB.

### 17.1. Điều gì xảy ra khi DB mất giữa test?

- Kết nối mới tới DB có thể fail.
- Kết nối cũ trong pool có thể trở nên không dùng được.
- API có thể vẫn chạy và trả `/live` 200.
- `/ready` có thể chuyển 503 theo cách được thiết kế.
- Docker Engine không mặc nhiên restart API chỉ vì healthcheck unhealthy.

Ứng dụng cần xử lý timeout/reconnect và transaction failure. Nếu request ghi dữ liệu có thể đã được commit trước khi client timeout, việc retry cần idempotency để tránh ghi trùng.

### 17.2. CI cần phân biệt test infrastructure failure và test assertion failure

| Lỗi | Cách phân loại | Phản ứng |
| --- | --- | --- |
| Image pull thất bại do registry outage | Infrastructure/setup | Fail pipeline, thu metadata, thử lại theo chính sách CI nếu phù hợp |
| DB không healthy trước deadline | Startup/readiness failure | Fail trước khi chạy test, thu logs/health |
| Test kết nối DB bị auth fail | Configuration/security | Sửa credential/role, không chỉ retry |
| HTTP trả payload sai | Application assertion | Báo test fail đúng tính năng |
| API crash trong test | Runtime/application failure | Thu exit code, OOM, logs và request timeline |
| DB mất kết nối giữa request | Runtime transient hoặc systemic | Retry có giới hạn và xác minh idempotency |
| Data test bị can thiệp bởi job khác | Isolation defect | Tách project/database/volume, không tăng health timeout |

### 17.3. Tránh “test xanh giả”

Những mẫu dễ tạo false positive:

~~~bash
docker compose up -d
echo "PASS"  # Không hề kiểm tra ứng dụng
~~~

~~~bash
curl http://api:8000/ready || true  # Nuốt lỗi, CI vẫn có thể pass
~~~

~~~bash
psql -c "SELECT count(*) FROM ci_markers;"
# Exit code 0 có thể đi kèm count=0; không có assertion giá trị.
~~~

Hãy tạo assertion rõ về status, payload, row value và mã thoát; khi điều kiện không đạt thì **process test phải trả nonzero**.

## 18. Checklist review trước khi đưa vào pipeline

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Core service nào cần có trước test? | Dependency graph DB → API → test |
| `depends_on` chờ running hay healthy? | `condition: service_healthy` khi cần |
| DB healthcheck dùng tool có thật? | `pg_isready` trong image PostgreSQL |
| API healthcheck dùng URL/port đúng? | `/ready` trên `127.0.0.1:8000` trong container |
| Phân biệt liveness/readiness? | `/live` không kiểm DB; `/ready` có kiểm |
| Healthcheck có deadline hữu hạn? | Interval/timeout/retries/start period được đo |
| Compose có hỗ trợ `--wait`? | `docker compose version` và `up --help` |
| Có `--wait-timeout`? | Deadline cho startup |
| Nếu không hỗ trợ, có polling? | Probe lặp có deadline, không `sleep` mù |
| API/DB có cần publish host port? | Không, test client chạy nội bộ network |
| Test có xác minh SQL thật? | `psql` với đúng user/password và assertion |
| Test có xác minh nghiệp vụ HTTP? | Status + JSON payload assertion |
| Test container có exit code rõ? | `restart: "no"`, `run --rm` |
| `up -d` có bị dùng thay test command? | Không |
| Có dùng `--no-deps` đúng thời điểm? | Chỉ sau khi core đã được start/wait |
| Secrets có được quản lý an toàn? | Không in mật khẩu/commit secret |
| Có migration/seed strategy? | Không trông chờ init SQL chạy lại |
| CI có project riêng mỗi job? | `-p`/`COMPOSE_PROJECT_NAME` ổn định và duy nhất |
| Volume có bị dùng chung giữa jobs? | Không dùng name cố định ngoài chủ đích |
| Khi thất bại có đủ logs? | `ps -a`, timestamps, health inspect |
| Cleanup có đúng project? | Có, không xóa nhầm DB/volume khác |
| Có test khả năng phục hồi? | Phân biệt startup readiness và runtime outage |
| Có ngân sách thời gian tổng? | CI timeout lớn hơn startup/test/cleanup |

## 19. Câu hỏi và bài tập thực hành

**Bài 1 — Running khác healthy.** PostgreSQL container có `State.Running=true` nhưng healthcheck là `starting`. Tại sao một test SQL vẫn có thể gặp `connection refused`? Phải chờ điều kiện nào?

**Bài 2 — `depends_on`.** So sánh `depends_on: [db]` với dạng dài `condition: service_healthy`. Điều kiện nào hợp lý khi API phải mở kết nối DB ngay lúc startup?

**Bài 3 — Liveness/readiness.** DB đã dừng nhưng API process vẫn chạy. Vì sao `/live` có thể 200 còn `/ready` là 503? Healthcheck nên dùng endpoint nào nếu mục tiêu là chờ API phục vụ request phụ thuộc DB trước test?

**Bài 4 — PostgreSQL healthcheck.** `pg_isready` xác minh được gì? Vì sao phải chạy thêm `psql` có mật khẩu và assertion SQL nếu muốn đảm bảo schema seed đúng?

**Bài 5 — Phân tích timeout.** `interval=5s`, `timeout=3s`, `retries=10`, `start_period=20s` ảnh hưởng đến health status thế nào? Vì sao không nên tính thời gian unhealthy bằng một phép nhân cứng cho mọi phiên bản/điều kiện startup?

**Bài 6 — Lệnh chờ.** Giải thích ý nghĩa của `docker compose up -d --wait --wait-timeout 90 db api`. Nếu một service không có healthcheck, `--wait` có thể xác minh đầy đủ business readiness không?

**Bài 7 — Polling.** Viết Bash loop kiểm tra `/ready` mỗi hai giây với deadline 90 giây. Khác biệt quan trọng giữa loop đó với một lệnh `sleep 90` là gì?

**Bài 8 — Thực hành lab.** Tạo `compose.yaml`, API và seed SQL ở mục 8. Build, chạy `up --wait` rồi quan sát `docker compose ps`, logs DB/API và seed row.

**Bài 9 — HTTP smoke.** Chạy `api-smoke` qua `run --rm --no-deps`. Vì sao script phải kiểm tra JSON payload ngoài HTTP 200?

**Bài 10 — SQL smoke.** Chạy `db-smoke` và giải thích vì sao kiểm tra `result=ready` giúp tránh một truy vấn trả zero rows nhưng vẫn có exit code 0.

**Bài 11 — Profile test.** Vì sao `api-smoke` và `db-smoke` dùng `profiles: ["test"]`? Sự khác nhau giữa gọi một test service trực tiếp với chạy `--profile test up -d` là gì?

**Bài 12 — CLI exit code.** Nếu một script test thoát mã 1, vì sao `docker compose run --rm` hữu ích cho CI? Nếu dùng `up --exit-code-from`, cần lưu ý gì khi profile có nhiều one-off jobs?

**Bài 13 — Warm-up chậm.** Dùng `compose.slow.yaml` cho API chờ 15 giây trước khi mở port. Hãy so sánh `sleep 5`, `--wait-timeout 5` và `--wait-timeout 90`, kèm cách tạo test repeatable.

**Bài 14 — Probe sai.** Healthcheck API gọi cổng 9999, app nghe 8000. Vì sao `retries: 30` không sửa được lỗi? Lấy log healthcheck ở đâu?

**Bài 15 — Dependency outage.** Dừng DB sau khi stack healthy, kiểm tra `/live` và `/ready`, rồi khởi động lại DB. `depends_on` có làm app reconnect đúng không? Ứng dụng cần gì thêm?

**Bài 16 — CI isolation.** Hai jobs đều dùng PostgreSQL trong Docker Compose. Vì sao chỉ có profile test chưa đảm bảo data isolation? Dùng `-p` và volume name thế nào?

**Bài 17 — Cleanup.** Khi nào `docker compose down -v` được phép trong CI? Vì sao không nên sao chép nguyên lệnh đó sang môi trường dev hoặc database thật?

**Bài 18 — Điều tra readiness timeout.** Lập quy trình từ Docker context, `config`, `ps -a`, logs timestamp, inspect `Health.Log`, network/secret/volume đến SQL/API test; nêu những bằng chứng cần có trước khi tăng timeout.

**Bài 19 — Migration.** `pg_isready` healthy nhưng schema chưa được migration, `db-smoke` fail. Đề xuất migration job dùng `service_completed_successfully` và cách xác minh trước khi bắt đầu integration tests.

**Bài 20 — False positive.** Chỉ ra sai lầm trong ba mẫu: `up -d; echo PASS`, `curl ... || true`, và `SELECT count(*)` không assert giá trị. Viết tiêu chí pass/fail cho từng trường hợp.

**Tiêu chí hoàn thành:** Bạn dùng được `service_healthy` và `up --wait --wait-timeout`, có phương án polling với deadline, kiểm chứng **SQL có xác thực và HTTP assertion** bằng test container trả exit code, cô lập CI project/volume và biết thu bằng chứng khi readiness không đạt trước khi thay retries/timeout.

## Kết luận

Trong Docker Compose, **“container đã running” không đồng nghĩa “service đã sẵn sàng để kiểm thử”**. Để giảm race condition trong CI, hãy thiết kế healthcheck đúng đối tượng, dùng `depends_on.condition: service_healthy` cho thứ tự khởi tạo, chờ bằng `docker compose up --wait --wait-timeout` hoặc polling có deadline, rồi **chạy kiểm thử SQL và HTTP thực sự có assertion** bằng các container một lần và trả exit code. `pg_isready`, HTTP `/ready` và `--wait` là những tín hiệu hữu ích nhưng không thay thế schema validation, credential verification hay business tests. Cùng với network nội bộ, secret file, named volume, project name riêng cho CI và cleanup có kiểm soát, quy trình này giúp stack nhiều container có thể tái tạo, dễ quan sát khi lỗi và không phải phụ thuộc vào các lệnh `sleep` đoán mò.
