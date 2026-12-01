# Dọn tài nguyên cả khi kiểm thử lỗi hoặc job bị hủy

> **Chương:** Kiểm thử và CI  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck. Thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một pipeline integration test có thể tạo PostgreSQL, Redis, message broker, API, worker và một test runner bằng Docker Compose. Khi tất cả bài kiểm thử thành công, dọn môi trường có vẻ đơn giản: chạy `docker compose down`. Nhưng điều gì xảy ra khi `pytest` hoặc `psql` trả mã lỗi, developer **Cancel workflow**, runner bị ngắt mạng, hoặc máy CI bị kill giữa chừng?

Nếu cleanup chỉ được viết ở **dòng cuối của chuỗi lệnh thành công**, nó rất dễ bị bỏ qua. Hậu quả có thể là container mồ côi, named volume đầy đĩa, network rác, host port xung đột, dữ liệu thử nghiệm rò sang job sau, và các lần chạy CI thất bại không ổn định. Tệ hơn, một lệnh dọn thiếu giới hạn có thể xóa nhầm database của job khác.

Giải pháp phải đồng thời đáp ứng **bốn hợp đồng**:

1. **Trả đúng kết quả test:** test fail thì pipeline phải fail, không được bị `down` thành công che mất exit code.
2. **Dọn có chủ đích:** tài nguyên của job phải được đánh dấu bằng Compose project name riêng; chỉ xóa những gì job sở hữu.
3. **Thu bằng chứng trước khi dọn:** giữ logs, trạng thái và báo cáo test để có thể chẩn đoán lỗi sau khi container biến mất.
4. **Chấp nhận giới hạn của cleanup:** `trap`, `finally` hoặc CI cleanup step là **best effort**; khi máy chết hoặc tiến trình bị `SIGKILL`, cần TTL và quy trình thu gom tài nguyên tồn đọng.

Bài này kết hợp lý thuyết, ma trận lệnh, lab **PostgreSQL + test one-shot** có thể cố ý trả `exit 23`, script Bash bảo toàn exit code, ví dụ GitHub Actions/GitLab CI và runbook xử lý job bị hủy.

## 1. Mục tiêu học tập và phạm vi

Sau bài học, bạn có thể:

1. Phân biệt **test container exit**, **Compose command exit**, **CI step/job exit** và **cleanup exit**.
2. Dùng `docker compose up --exit-code-from tests` để nhận kết quả của service kiểm thử hữu hạn.
3. Viết Bash `trap ... EXIT` cùng xử lý `SIGINT`/`SIGTERM` để thu log và gọi cleanup ngay cả khi test trả khác 0.
4. Hiểu vì sao `set -e`, `|| true` hoặc một lệnh `down` cuối script có thể làm mất kết quả test nếu sử dụng sai.
5. Chọn `down`, `down --volumes`, `--remove-orphans` và `run --rm` theo ownership, tránh xóa dữ liệu chia sẻ.
6. Tạo **Compose project name riêng cho mỗi CI job**, không dùng cùng một tên project cố định cho các job song song.
7. Đặt bước cleanup với điều kiện kiểu `if: always()` trong CI, đồng thời mô tả trường hợp nó vẫn không thể chạy.
8. Phân biệt **hủy job mềm**, **process bị SIGKILL**, **runner mất máy** và cách thu gom tài nguyên tồn tại lâu hơn job.
9. Kiểm tra log/test report mà không vô tình thu thập secrets hoặc dữ liệu nhạy cảm vào artifact.
10. Thực hành hai nhánh pass/fail và xác minh sau đó không còn container, network hay volume **thuộc project lab**.

**Chuẩn bị:** Docker Engine/Docker Desktop và Docker Compose V2:

```bash
docker compose version
docker version
```

Lab dùng image `postgres:16-alpine` và shell Bash trên Linux/macOS/WSL/Git Bash. Ví dụ GitHub Actions dùng runner Ubuntu có Docker CLI; các hệ CI khác phải có Docker Engine và Compose được cấu hình sẵn. Không chạy lab trên project/database có dữ liệu thật.

## 2. Tại sao cleanup là một phần của kết quả kiểm thử?

Một pipeline điển hình:

```text
Checkout mã nguồn
      |
      v
docker compose up -d db cache broker
      |
      v
Chờ healthy / chạy migration
      |
      v
Chạy integration tests
      |
      +---- PASS --------+
      |                  |
      +---- FAIL --------+----> Thu logs/report
      |                  |            |
      +---- CANCEL ------+            v
                                  Dọn resources
                                       |
                                       v
                                Trả đúng exit code
```

Nếu viết:

```bash
set -e
docker compose up -d
docker compose run --rm tests
docker compose down
```

thì `set -e` có thể làm script thoát ngay khi `tests` trả khác 0, khiến dòng `docker compose down` không bao giờ chạy. Bỏ `set -e` cũng không tự giải quyết: nếu cleanup trở thành **lệnh cuối** và trả 0, một shell script có thể báo thành công dù test đã thất bại.

### 2.1. Bốn loại kết quả cần giữ tách biệt

| Kết quả | Ví dụ | Ý nghĩa |
|---|---|---|
| **Test exit code** | `tests` exit `23` | Có assertion/SQL lỗi được test runner báo |
| **Compose exit code** | `docker compose up --exit-code-from tests` trả khác 0 | CLI truyền/điều phối kết quả chạy test theo tùy chọn |
| **Cleanup exit code** | `down` trả 0 hoặc khác 0 | Việc xóa tài nguyên có thành công hay không |
| **CI job status** | success/failure/cancelled/timed out | Nền tảng CI tổng hợp tình trạng thực thi, có thể bao gồm tín hiệu hủy/timeout |

Một chiến lược đúng là **lưu exit code test trước**, dọn tài nguyên, rồi trả lại kết quả test. Nếu test pass nhưng cleanup fail, job thường cũng cần fail hoặc phát cảnh báo để tránh leak tài nguyên trên runner dùng chung.

### 2.2. Các tình huống dễ bỏ sót

| Kịch bản | Dòng cleanup nằm cuối script có đáng tin? | Điều cần làm |
|---|---|---|
| Test thành công | Thường chạy tới cuối | Vẫn kiểm tra cleanup exit |
| Test lỗi và `set -e` bật | **Không** | `EXIT trap` hoặc `finally` |
| Container test exit khác 0 nhưng Compose chạy detached | Dễ bị che bởi lệnh `up -d` | Thu đúng exit code service test |
| Người dùng nhấn Ctrl+C | Có thể gián đoạn script | Trap `SIGINT` + `EXIT`, để thời gian dọn |
| CI gửi `SIGTERM` | Có thể chạy trap **nếu process còn cơ hội** | Trap `TERM`, cleanup step CI riêng |
| CI job bị hủy cứng, `SIGKILL` | **Không** | Runner-level teardown và job quét tài nguyên tồn đọng |
| Runner/máy mất nguồn | **Không** | TTL, isolated runner, scheduled janitor |
| CI upload artifact lỗi | Không nên chặn cleanup | Cleanup step độc lập và `always`/tương đương |
| Hai job dùng cùng Compose project | Một cleanup có thể xóa resource của job kia | Project name duy nhất, tránh shared volumes/networks |

## 3. Dùng đúng Compose project làm ranh giới sở hữu

### 3.1. Mỗi job nên có project name riêng

Compose gom tài nguyên theo project. Khi chạy:

```bash
docker compose -p ci-job-123 up -d
```

Compose đặt nhãn quản lý project lên container, network và named volume do nó tạo. Tên service `db` không cần đổi, nhưng tên tài nguyên thực tế thường mang tiền tố project. Điều này giúp các CI job có thể chạy cùng một Compose model mà không cùng xóa container/network của nhau.

Tương đương, có thể cấp:

```bash
export COMPOSE_PROJECT_NAME=ci-job-123
docker compose up -d
```

**Tuyệt đối không giả định rằng chỉ đổi profile, branch name hoặc working directory là đủ cách ly.** Hãy thiết kế một tên project riêng, **hợp lệ và ổn định trong toàn bộ các step của cùng job**.

### 3.2. Tên phải đủ duy nhất và nhất quán

Gợi ý khi ở CI:

```text
ci-<run-id>-<attempt>-<job-key>
```

Ví dụ `ci-981234567-2-integration`. Nếu pipeline chạy matrix song song, cần thêm matrix shard/job identifier khác nhau. Hạn chế dùng tên branch trực tiếp vì có thể chứa `/`, khoảng trắng, chữ hoa hoặc ký tự không được phép trong Compose project name.

**Không tạo project name ngẫu nhiên ở mỗi step**: bước test tạo project A nhưng cleanup lại dọn project B thì A vẫn tồn tại. Tốt nhất cấp qua **environment ở mức job** hoặc xuất giá trị chung rõ ràng.

### 3.3. Project name không cách ly mọi thứ

| Resource | Tự project-scoped thông thường? | Cạm bẫy |
|---|---|---|
| Container Compose quản lý | Có, dựa trên project | `container_name` cố định có thể xung đột |
| Network mặc định/được Compose tạo | Thường có | Network `external` dùng chung không cách ly |
| Named volume do Compose tạo | Thường có prefix project | `name: fixed_shared`/`external` có thể dùng chung |
| Host port publish cố định | **Không** | Hai project cùng bind `127.0.0.1:5432` sẽ xung đột |
| Bind mount host path | **Không** | Hai job cùng ghi vào một thư mục host có thể phá dữ liệu |
| Docker image/build cache | **Không hoàn toàn** | Cùng tag/cache có thể dùng chung giữa jobs |
| Secret từ host/CI | Tùy cấu hình | Không tự tách quyền chỉ nhờ project name |

Trong lab, database **không publish cổng** ra host và dùng named volume không đặt `name:` tùy chỉnh. Điều này giảm xung đột khi hai job chạy song song.

## 4. Lệnh cleanup nào xóa những gì?

| Lệnh | Container | Network Compose | Named volume | Image/build cache |
|---|---|---|---|---|
| `docker compose stop` | Dừng, **không xóa** | Giữ | Giữ | Giữ |
| `docker compose rm -f` | Xóa service container **đã dừng** theo phạm vi lệnh | Thường giữ | Giữ trừ tùy chọn riêng | Giữ |
| `docker compose down` | Dừng và xóa container thuộc project | Xóa network Compose quản lý khi phù hợp | **Giữ mặc định** | Giữ mặc định |
| `docker compose down --remove-orphans` | Như `down`, thêm container Compose mồ côi của project | Theo project | Giữ mặc định | Giữ |
| `docker compose down --volumes` | Như `down` | Theo project | **Xóa named volumes thuộc Compose model và anonymous volumes liên quan**, ngoại trừ external volume theo quy tắc quản lý | Giữ mặc định |
| `docker compose down --volumes --remove-orphans` | Kết hợp hai tùy chọn | Theo project | Xóa volumes thuộc phạm vi lệnh | Giữ mặc định |
| `docker compose run --rm tests` | Xóa **one-off test container** khi lệnh hoàn tất bình thường | Không tự hủy toàn project | Không tự xóa mọi volume | Giữ |
| `docker compose build` | Không cleanup | Không cleanup | Không cleanup | Tạo/cập nhật image và cache |

**Lưu ý ownership:**

- `--remove-orphans` nghĩa là xóa các container được Compose gắn nhãn project nhưng service **không còn** trong mô hình hiện tại. Nếu dùng chung project name, nó có thể xóa thứ không thuộc job hiện tại theo ý định con người.
- `--volumes` chỉ dùng khi bạn biết volume chứa **dữ liệu test có thể bỏ**, không phải PostgreSQL production hoặc dữ liệu được nhiều job chia sẻ.
- Volume khai báo `external: true` không bị Compose `down -v` quản lý/xóa theo thông thường. Tuy nhiên, điều đó không biến nó thành vùng dữ liệu an toàn trước các lệnh Docker thủ công khác.
- `down` không tự xóa toàn bộ build cache, image, bind source host hay mọi resource được tạo thủ công. Không dùng `docker system prune -a --volumes` trên runner dùng chung chỉ để “dọn sạch một job”.

### 4.1. Thứ tự cleanup: giữ bằng chứng trước

Thông thường:

```text
Test kết thúc (pass/fail)
       |
       v
Ghi exit status test/CI
       |
       v
Thu docker compose ps -a
       |
       v
Thu docker compose logs --no-color --timestamps
       |
       v
Thu test report (JUnit/coverage) nếu có
       |
       v
docker compose down [chỉ cờ được phép]
       |
       v
Trả status gốc / ghi nhận cleanup failure
```

Khi container đã bị xóa, logs qua Compose có thể không còn truy cập được. Nếu cần giữ logs phục vụ điều tra, phải thu **trước** khi gọi `down`, hoặc sử dụng logging backend bên ngoài theo chính sách.

## 5. Nhận exit code đúng từ container kiểm thử

### 5.1. Vì sao `up -d` chưa phải tín hiệu test pass?

```bash
docker compose up -d
```

Lệnh detached chủ yếu thao tác tạo/start service rồi trả về. Một service `tests` có thể bắt đầu, chạy vài giây và `exited (23)` **sau khi** lệnh `up -d` đã trả 0. CI không nên coi kết quả của `up -d` là kết luận các assertion đã pass.

### 5.2. Foreground mode với `--exit-code-from`

Với service one-shot `tests`:

```bash
docker compose up --abort-on-container-exit --exit-code-from tests
```

`--exit-code-from tests` yêu cầu Compose dùng **mã thoát của service `tests`** làm kết quả của lệnh, đồng thời hàm ý hành vi dừng stack khi container kết thúc (`--abort-on-container-exit`). Đừng ghép `-d` với `--abort-on-container-exit`: detached mode không phù hợp kiểu điều phối này.

Trong một bài kiểm thử mà dependency vô tình kết thúc trước test runner, hành vi điều phối và mã thoát có thể khác trường hợp bình thường; hãy đọc logs và trạng thái từng container, **không chỉ** nhìn mã cuối.

### 5.3. `docker compose run --rm` là lựa chọn khác

```bash
docker compose up -d db
docker compose run --rm tests
```

`run --rm` thường truyền exit code của command trong one-off container và xóa container test khi lệnh kết thúc bình thường. Nhưng `db`, network, volume và các service hỗ trợ vẫn cần `down` riêng. Nếu runner bị kill trước khi `--rm` hoàn thành, one-off container có thể vẫn cần được thu gom.

Chọn `run --rm` khi muốn chạy riêng command test trên một stack đang hoạt động; chọn `up --exit-code-from tests` nếu muốn Compose điều phối vòng đời startup/teardown của một bài integration test one-shot.

## 6. Lab: PostgreSQL và test job có thể cố ý thất bại

Lab này **không cần code app ngoài**, chỉ sử dụng image PostgreSQL và client `psql` có sẵn trong image. Mục đích là tái tạo **một test pass**, **một test exit 23**, và quan sát cleanup giữ đúng exit code. Mọi database/credential đều là dữ liệu giả; không publish port.

### 6.1. Cấu trúc thư mục

```text
compose-ci-cleanup-lab/
  compose.yaml
  run-ci.sh
  artifacts/   # script sẽ tự tạo, không commit logs
```

Trên Bash hoặc WSL:

```bash
mkdir -p compose-ci-cleanup-lab
cd compose-ci-cleanup-lab
```

Trên Windows PowerShell có thể tạo thư mục tương đương rồi dùng **WSL/Git Bash** để chạy script `run-ci.sh`. Shell script trong phần 8 sử dụng cú pháp Bash, không chạy trực tiếp như file `.ps1`.

### 6.2. File `compose.yaml` hoàn chỉnh

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-not-a-secret
      POSTGRES_DB: labdb
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 5s
    restart: "no"

  tests:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGPASSWORD: lab-only-not-a-secret
      LAB_FAIL: "${LAB_FAIL:-0}"
    command:
      - /bin/sh
      - -ec
      - |
        echo "TEST_STARTED"
        psql -h db -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "SELECT 1 AS db_connected;"
        psql -h db -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "CREATE TABLE IF NOT EXISTS ci_marker (id integer PRIMARY KEY);" \
          -c "INSERT INTO ci_marker (id) VALUES (1) ON CONFLICT (id) DO NOTHING;"
        if [ "$$LAB_FAIL" = "1" ]; then
          echo "TEST_FAILED_INTENTIONALLY_EXIT_23" >&2
          exit 23
        fi
        echo "TEST_PASSED"
    restart: "no"

volumes:
  db_data: {}
```

**Giải thích chi tiết:**

- `db` có healthcheck TCP để Compose chờ server PostgreSQL nhận kết nối trước khi start `tests`.
- `tests` dùng `postgres:16-alpine` để có `psql`, kết nối với database bằng hostname **`db`** và cổng mặc định 5432 trong network Compose.
- `LAB_FAIL` được nội suy từ **môi trường của lệnh Compose**: `${LAB_FAIL:-0}` mặc định bằng `0`, khi bằng `1` test cố ý trả **23**.
- Trong `command`, phải viết `$$LAB_FAIL` thay vì `$LAB_FAIL` vì Compose cần chuyển **dấu dollar literal** cho shell chạy trong container. Nếu viết một dấu dollar, Compose có thể nội suy biến từ host quá sớm.
- `ON_ERROR_STOP=1` bảo đảm câu SQL có lỗi sẽ khiến `psql` báo mã khác 0. `/bin/sh -e` cũng kết thúc khi command thất bại ngoài các ngoại lệ của shell.
- `ci_marker` và câu `ON CONFLICT DO NOTHING` giúp thấy job đã ghi dữ liệu lên named volume, nhưng không tạo nhiều dòng khi lặp test trên cùng database.
- `restart: "no"` bảo đảm job hữu hạn không bị tự chạy lại vô hạn khi lỗi hoặc kết thúc thành công.
- Không có `container_name`, `ports` hoặc `volumes: name: fixed`; việc cách ly các lần chạy dựa vào **Compose project name**.

Lưu ý: password demo được viết trực tiếp trong YAML chỉ vì bài lab cần chạy độc lập và không có dữ liệu nhạy cảm. Production phải cấp credential qua secrets/identity an toàn hơn, không sao chép cách này.

### 6.3. Kiểm tra model trước khi chạy

```bash
docker compose config --quiet
docker compose config --services
```

Kỳ vọng hai service `db` và `tests`. Khi dự án thật có secrets, không upload nguyên `docker compose config` hoặc `docker inspect` vì output có thể chứa credential.

### 6.4. Chạy thủ công khi chưa viết trap

Để hiểu exit status, **chỉ dùng project lab tạm riêng**, ví dụ:

```bash
export COMPOSE_PROJECT_NAME=ci-lab-manual-demo
LAB_FAIL=0 docker compose up --abort-on-container-exit --exit-code-from tests
echo "compose exit: $?"
docker compose ps -a
docker compose down --volumes --remove-orphans
```

Kỳ vọng `tests` ghi `TEST_PASSED` và Compose trả mã 0. Vì đây là **bước thủ công** chưa có trap, bạn phải gọi `down` ngay cả khi thấy lỗi. Không dùng ví dụ thủ công làm workflow CI chính.

Nếu muốn xem failure theo cách thủ công:

```bash
export COMPOSE_PROJECT_NAME=ci-lab-manual-fail
LAB_FAIL=1 docker compose up --abort-on-container-exit --exit-code-from tests
echo "compose exit: $?"
docker compose ps -a
docker compose logs --no-color tests
docker compose down --volumes --remove-orphans
```

Trong trường hợp bình thường, mã lệnh Compose phản ánh **exit 23** từ test runner. Nhưng để bảo đảm cleanup dù câu lệnh trả khác 0 trong môi trường `set -e`, ta cần phần tiếp theo.

## 7. Mẫu Bash an toàn: ghi lại exit status trước khi cleanup

### 7.1. Tại sao cần `trap ... EXIT`?

Shell có thể thoát vì:

- Đã đi tới cuối script.
- Một command trả khác 0 và `set -e` có hiệu lực.
- Script gọi `exit`.
- Handler của một signal gọi `exit`.

`trap ... EXIT` giúp chạy hàm cleanup trước khi Bash thoát trong những trường hợp **shell còn sống và thực thi được trap**. Đây là cách tốt để bao phủ nhánh test fail thông thường, nhưng **không bắt được SIGKILL**, không tự xử lý host mất điện và không thể cam kết sẽ chạy kịp nếu runner sắp hết timeout.

### 7.2. Quy tắc bảo toàn exit code

```bash
cleanup() {
  result=$?
  # Thu log, docker compose down ...
  exit "$result"
}
trap cleanup EXIT
```

Biến `result` **phải được gán ngay đầu handler** để giữ status của command dẫn tới việc thoát. Nếu bạn gọi `docker compose down` rồi mới đọc `$?`, bạn sẽ lấy mã thoát của cleanup, có thể vô tình báo pass dù test fail.

Để tránh trap tự gọi lại khi `exit` trong cleanup, xóa handler `EXIT` trước khi rời hàm.

### 7.3. Signal handlers không thay được hệ thống thu gom bên ngoài

```bash
trap 'exit 130' INT
trap 'exit 143' TERM
trap cleanup EXIT
```

`130` thường biểu diễn việc kết thúc do `SIGINT` (128+2); `143` thường biểu diễn `SIGTERM` (128+15). Đây là quy ước exit status của shell; CI provider có thể ghi job là **cancelled** thay vì failure 130/143.

Khi Bash đang chờ một foreground child như `docker compose up`, việc xử lý trap có thể bị trì hoãn cho tới khi child thay đổi trạng thái. Nếu runner kết thúc cả process tree ngay lập tức, handler có thể không có đủ thời gian. Vì vậy **cần thêm cleanup step ở cấp CI** và cơ chế dọn tài nguyên tồn đọng trên runner bền vững.

## 8. File `run-ci.sh` hoàn chỉnh: pass/fail đều thu log và dọn

Tạo file `run-ci.sh` trong cùng thư mục với `compose.yaml`:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# Chỉ dùng cho lab. Ở CI, project name nên do job-level env cấp.
export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-ci-lab-$(date +%s)-$$}"

# Thu log theo project để tránh ghi đè giữa các lần chạy.
ARTIFACT_DIR="${ARTIFACT_DIR:-./artifacts/${COMPOSE_PROJECT_NAME}}"
mkdir -p "$ARTIFACT_DIR"

echo "Project: $COMPOSE_PROJECT_NAME"
echo "Diagnostics directory: $ARTIFACT_DIR"

cleanup() {
  local result=$?
  trap - EXIT INT TERM
  set +e

  echo "Collecting logs before cleanup..."
  docker compose ps -a >"$ARTIFACT_DIR/compose-ps.txt" 2>&1
  docker compose logs --no-color --timestamps >"$ARTIFACT_DIR/compose-logs.txt" 2>&1

  echo "Removing resources for project: $COMPOSE_PROJECT_NAME"
  docker compose down --volumes --remove-orphans
  local cleanup_result=$?

  if [ "$cleanup_result" -ne 0 ]; then
    echo "CLEANUP_FAILED code=$cleanup_result" >&2
    # Test pass mà cleanup fail: không báo job pass.
    if [ "$result" -eq 0 ]; then
      result=$cleanup_result
    fi
  fi

  echo "Final status: $result"
  exit "$result"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker compose config --quiet
docker compose up --abort-on-container-exit --exit-code-from tests
```

**Ý nghĩa các điểm then chốt:**

1. `COMPOSE_PROJECT_NAME` được tạo một lần nếu chưa có, với timestamp và PID Bash để giảm khả năng trùng trong lab. Trong CI thực, dùng một **job identifier ổn định** cho cả bước chạy và bước cleanup; không phụ thuộc vào PID khi các bước được thực thi trong shell khác.
2. `set -Eeuo pipefail` yêu cầu Bash xử lý lỗi chặt chẽ; không phải cú pháp PowerShell.
3. Trước khi cleanup, script thu `ps -a` và logs của project; không thu toàn bộ Docker daemon.
4. `docker compose down --volumes --remove-orphans` **chỉ hợp lý vì project lab là cô lập** và named volume `db_data` chỉ chứa dữ liệu test có thể bỏ.
5. Khi test exit 23, `result=23` được giữ; `down` thành công không biến mã test thành 0.
6. Nếu test pass nhưng `down` fail, script trả mã cleanup khác 0 để phát hiện rò rỉ tài nguyên.
7. Trong script này, lỗi thu logs được ghi lại bằng output file nhưng không làm ngừng bước `down`; logs là bằng chứng quan trọng, nhưng không nên chặn cleanup khi đang dọn cuối cùng.
8. Không gọi `docker compose down` trên project có shared/external volume nhạy cảm mà không kiểm tra ownership. Dù có project name riêng, volume/host path cố định vẫn có thể được chia sẻ.

### 8.1. Vì sao không dùng `docker compose down || true`?

Trong cleanup best effort, đôi khi bạn **không muốn** lỗi cleanup thay thế test failure. Nhưng thêm `|| true` vô điều kiện sẽ che luôn việc `down` không thành công khi test pass, dẫn đến báo xanh trong khi runner bị leak resource. Mẫu trên giữ exit code và nâng cleanup failure thành lỗi khi test vốn đã pass.

Nếu hệ CI muốn luôn giữ **test result** là failure chính và báo **cleanup failure** qua monitoring riêng, có thể chọn policy khác. Điều quan trọng là **quyết định minh bạch**, không để vô tình bị quyết định bởi thứ tự câu lệnh.

## 9. Chạy lab: so sánh nhánh pass và fail

### 9.1. Nhánh PASS

Trên Bash, từ thư mục lab:

```bash
LAB_FAIL=0 bash ./run-ci.sh
echo "script exit: $?"
```

Kỳ vọng:

```text
TEST_STARTED
...
TEST_PASSED
...
Removing resources for project: ci-lab-...
Final status: 0
script exit: 0
```

Sau khi script kết thúc, hai file chẩn đoán tồn tại trong thư mục `artifacts/<project>/`:

```text
compose-ps.txt
compose-logs.txt
```

`compose-logs.txt` có thể chứa log từ cả `db` và `tests`; hãy xem file bằng editor thích hợp. **Không đưa các file này lên public artifact khi dữ liệu thật có credential, token hoặc thông tin người dùng.**

### 9.2. Nhánh FAIL cố ý

```bash
LAB_FAIL=1 bash ./run-ci.sh
echo "script exit: $?"
```

Kỳ vọng log service `tests` chứa:

```text
TEST_FAILED_INTENTIONALLY_EXIT_23
```

và script in:

```text
Final status: 23
script exit: 23
```

Mã 23 là **mã lỗi giả do bài lab chủ động tạo**. Quan trọng hơn, cleanup vẫn được thực thi, logs đã thu trước đó và mã lỗi **không bị lệnh `down` trả 0 che mất**.

Không thực thi script trong một shell đã bật `set -e` rồi kỳ vọng luôn tới câu `echo "script exit: ..."` sau khi script trả 23; nếu shell bên ngoài cũng có `set -e`, lệnh `echo` đó có thể không chạy. CI nên tự nhận exit code khác 0 làm thất bại, còn log của script vẫn ghi `Final status: 23`.

### 9.3. Xác minh không còn container/volume của project vừa chạy

Tên project được script in và đặt trong tên thư mục artifact. Giả sử project vừa chạy có tên `ci-lab-123-456`, kiểm tra **sau khi script kết thúc**:

```bash
docker compose -p ci-lab-123-456 ps -a
docker volume ls --filter "label=com.docker.compose.project=ci-lab-123-456"
docker network ls --filter "label=com.docker.compose.project=ci-lab-123-456"
```

Thay tên ví dụ bằng tên thật mà script in. Thông thường không còn container/network/volume do lab tạo. Kết quả label filtering có thể phụ thuộc cách volume/network được tạo và phiên bản Compose/Engine; đối chiếu thêm output `down`, không giả định một filter duy nhất chứng minh sạch tuyệt đối.

Đừng xóa toàn bộ các volume xuất hiện trong `docker volume ls`. Nếu resource còn tồn tại, phải kiểm tra **project label, creator và owner** trước khi xóa thủ công.

### 9.4. Nếu muốn chạy từ Windows PowerShell

Bạn vẫn có thể chạy `run-ci.sh` bằng WSL hoặc Git Bash. Để truyền biến khi dùng WSL/Git Bash riêng:

```powershell
# Ví dụ khi bash có sẵn trong PATH và dùng chung Docker context.
$env:LAB_FAIL = "1"
bash ./run-ci.sh
$LASTEXITCODE
Remove-Item Env:LAB_FAIL
```

Không nhập nguyên cú pháp Bash `LAB_FAIL=1 bash ...` vào PowerShell 5.1 rồi coi đó là tương đương. `trap EXIT` của Bash cũng không phải `finally` của PowerShell; hãy sử dụng đúng shell khi áp dụng script.

## 10. Hủy job: SIGINT, SIGTERM, SIGKILL và runner crash

### 10.1. Hủy mềm và hủy cứng không giống nhau

| Tình huống | Có cơ hội cleanup trong process? | Có chắc không? |
|---|---|---|
| Test assertion lỗi, shell còn chạy | **Có**, bằng `EXIT trap`/`finally` | Cao nếu script/runner hoạt động |
| Người dùng nhấn Ctrl+C | Có thể, qua `SIGINT` | Không tuyệt đối, tùy process group/terminal |
| Runner gửi SIGTERM và chờ grace period | Có thể, qua `SIGTERM` | Phụ thuộc giới hạn thời gian và child process |
| Runner gửi SIGKILL | **Không** | Trap không chạy |
| Host mất nguồn / daemon crash / disk đầy | Không đáng tin | Cần recovery/cleanup từ hệ thống khác |
| CI job bị cancel nhưng runner vẫn sống | CI có thể chạy cleanup step | Phụ thuộc CI provider, timeout và trạng thái runner |

Một signal handler chỉ chạy nếu process **nhận tín hiệu, còn có CPU và được phép hoàn tất**. Không có lệnh Bash nào đảm bảo cleanup 100% sau `SIGKILL`.

### 10.2. Đừng thử kill Docker daemon dùng chung để kiểm tra

Nếu cần kiểm thử việc cancel, hãy chạy lab trên runner/VM dùng riêng và mô phỏng **cancel workflow** qua UI CI, sau đó xác minh container/volume còn không. Không reboot hoặc kill Docker daemon trên máy có nhiều team/project chỉ để “test trap”.

### 10.3. Bảo vệ khỏi runner crash bằng nhiều lớp

Thiết kế tốt thường có:

1. **Project name duy nhất** để không xóa nhầm job khác.
2. **EXIT trap/finally** trong script khi còn thực thi được.
3. **Cleanup step cấp CI** chạy ngay cả khi bước test fail/cancel, theo khả năng của nền tảng.
4. **Timeout** cho job và cho cleanup để không treo vô hạn.
5. **Runner ephemeral** khi có thể: VM/host được hủy toàn bộ sau job, giảm nguy cơ leak tài nguyên.
6. **Janitor định kỳ** trên runner bền vững, chỉ chọn project có nhãn/ownership/TTL được xác minh và không còn active.
7. **Giám sát dung lượng/ports/volume** và cảnh báo nếu số project CI tồn đọng tăng.

Layer cuối không phải là “cron chạy `docker system prune`”: đó là một công việc thu gom có phạm vi và điều kiện được xác định, tránh đụng môi trường người khác.

## 11. GitHub Actions: cleanup step dù test thất bại

Ví dụ workflow cho repository chứa `compose.yaml` lab ở **root repository** (nếu file nằm trong subfolder, thêm `working-directory` cho các bước liên quan):

```yaml
name: Compose integration test

on:
  push:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      COMPOSE_PROJECT_NAME: ci-${{ github.run_id }}-${{ github.run_attempt }}-integration

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Validate Compose model
        run: docker compose config --quiet

      - name: Run integration tests
        run: docker compose up --abort-on-container-exit --exit-code-from tests

      - name: Collect diagnostics
        if: ${{ always() }}
        run: |
          mkdir -p artifacts
          docker compose ps -a > artifacts/compose-ps.txt 2>&1 || true
          docker compose logs --no-color --timestamps > artifacts/compose-logs.txt 2>&1 || true

      - name: Upload diagnostics
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: compose-diagnostics
          path: artifacts/
          if-no-files-found: ignore

      - name: Cleanup Compose project
        if: ${{ always() }}
        run: docker compose down --volumes --remove-orphans
```

**Tại sao workflow này được tổ chức như vậy?**

- `COMPOSE_PROJECT_NAME` là **job-level env**; các bước tạo, ghi log và cleanup cùng trỏ đến một project.
- `github.run_id` và `github.run_attempt` giảm nguy cơ trùng khi workflow được rerun; một job integration độc lập có hậu tố `integration`. Với matrix jobs, thêm shard identifier khác nhau.
- Bước test không có `continue-on-error: true`, vì làm vậy dễ khiến kết quả job không phản ánh lỗi.
- Bước `Collect diagnostics` nằm **trước** bước cleanup để tránh mất logs.
- `if: always()` yêu cầu GitHub Actions xét chạy những bước này kể cả khi bước trước thất bại hoặc workflow bị cancel, **miễn runner/job còn cơ hội thực thi bước**.
- Bước `Cleanup` là bước riêng; nếu upload artifact thất bại, việc cố dọn tài nguyên không bị phụ thuộc trực tiếp vào thành công của upload.
- `--volumes` ở đây **chỉ dành cho database lab có dữ liệu bỏ được và project cô lập**.

### 11.1. Giới hạn của `always()`

Không nên viết trong tài liệu vận hành rằng `if: always()` “bảo đảm cleanup kể cả khi runner chết”. Khi máy mất nguồn, runner bị kill cưỡng bức, workflow hết hard timeout, hoặc tổ chức chặn job/runner từ trước, các step có thể **không được thực thi**. Cần nguồn cleanup bên ngoài hoặc runner ephemeral.

`always()` trong một số cấu hình còn có thể khiến cleanup/hành động dài tiếp tục sau khi cancel và bị giới hạn bởi thời gian nền tảng cho phép. Với các job có điều kiện phụ thuộc phức tạp, cần đánh giá tương tác giữa `success()`, `failure()`, `cancelled()` và `always()` theo tài liệu nền tảng CI.

### 11.2. Bảo vệ artifacts chứa logs

Workflow trên minh họa kỹ thuật thu logs. Trên dự án thật, logs có thể chứa PII, token, connection strings hoặc truy vấn với dữ liệu khách hàng. Trước khi upload:

- Giới hạn nội dung và số ngày retention của artifacts.
- Chặn in secrets ngay từ ứng dụng/test.
- Redact thông tin nhạy cảm; không chỉ dựa vào masking của CI khi nội dung log phức tạp.
- Kiểm soát ai có quyền tải artifact và chia sẻ trong issue/public PR.
- Có thể bỏ hẳn bước upload logs nếu policy bảo mật không cho phép.

Không nên thêm `docker compose config` đầy đủ vào artifact khi Compose đã nội suy secrets.

## 12. GitLab CI và nguyên tắc `after_script`

Trên một GitLab runner **đã được cấu hình sẵn** Docker Engine và Docker Compose (ví dụ runner chuyên dụng, không cần mở Docker socket công khai), có thể dùng:

```yaml
integration:
  stage: test
  variables:
    COMPOSE_PROJECT_NAME: "ci-${CI_JOB_ID}"
  script:
    - docker compose config --quiet
    - docker compose up --abort-on-container-exit --exit-code-from tests
  after_script:
    - docker compose ps -a || true
    - docker compose logs --no-color --timestamps || true
    - docker compose down --volumes --remove-orphans
```

**Chú ý:**

- `after_script` là pha riêng của GitLab Runner và không nên giả định nó giữ nguyên mọi biến tạm hoặc thay đổi working directory do `script` thực hiện. Vì vậy project name được khai báo **ở mức job**, không chỉ `export` trong script.
- Hành vi `after_script` khi **cancel** phụ thuộc phiên bản runner/GitLab, job state và giới hạn timeout; khi runner bị hard-kill hoặc host chết, bước này vẫn có thể không chạy.
- Status của `after_script` và việc cleanup thất bại không nhất thiết thay đổi job exit code theo cách bạn mong muốn. Nếu cleanup failure cần làm job fail, hãy kiểm tra quy tắc GitLab và thiết kế bước kiểm chứng hoặc giám sát riêng.
- Ví dụ không tự cài Docker-in-Docker và không mở Docker daemon qua TCP không TLS; việc cấp quyền Docker phải tuân thủ chính sách runner của tổ chức.

Tương tự GitHub Actions, phải xem `after_script` là **lớp cleanup bổ sung**, không phải cơ chế bảo đảm thu gom khi runner không còn hoạt động.

## 13. Đừng để cleanup của job A phá job B

### 13.1. Anti-pattern: project name cố định

Hai job chạy song song:

```text
Job A: COMPOSE_PROJECT_NAME=integration
Job B: COMPOSE_PROJECT_NAME=integration

Job A: docker compose up -d
Job B: docker compose up -d
Job A: docker compose down --volumes
Job B: test suddenly fails: database disconnected / volume removed
```

Docker Compose xem hai job cùng project `integration` là **một nhóm resource**, dù chúng đến từ hai pipeline khác nhau. Lỗi sẽ rất khó tái tạo: mỗi job riêng có thể pass, nhưng chạy song song thì xung đột.

### 13.2. Thiết kế chống phá chéo

| Rủi ro | Biện pháp |
|---|---|
| Cùng project name | Job-unique `COMPOSE_PROJECT_NAME` |
| Cùng host port | Không publish port nếu không cần; cấp port động hoặc runner cô lập |
| `container_name` cố định | Bỏ `container_name` nếu không có yêu cầu đặc biệt |
| Volume `name: shared_data` | Dùng volume project-scoped hoặc external volume có ownership rõ |
| Bind `/tmp/test-data` dùng chung | Dùng thư mục riêng cho từng job hoặc test container chỉ dùng named volume |
| Shared Docker socket trên runner | Giới hạn quyền/trust; runner ephemeral cho workload không tin cậy |
| Cùng DB external | Tạo database/schema/user riêng theo job và có cleanup cấp DB, không chỉ Compose down |
| Hai job cùng build/push một image tag | Dùng tag/digest theo commit/build ID, không ghi đè tùy tiện |

**Project isolation** chỉ là một lớp. Nếu một service dùng database cloud chung, Compose cleanup **không tự xóa dữ liệu thử nghiệm trên database cloud**. Cần thao tác rollback/teardown qua API hoặc job riêng của hệ thống đó.

### 13.3. `--remove-orphans` không có nghĩa “xóa mọi container Docker”

Orphan ở đây là container Compose được gắn với **project đang chọn** nhưng service không có trong mô hình Compose hiện tại. Đừng dùng tên project trùng với một stack của nhóm khác và nghĩ `--remove-orphans` chỉ xóa container do job này tạo.

Ngược lại, Docker container được tạo thủ công không có nhãn project phù hợp **không tự được dọn** bởi `down --remove-orphans`. Nếu test tạo thêm container bằng lệnh Docker thủ công, phải có kế hoạch cleanup riêng theo nhãn/ownership của job.

## 14. Dữ liệu test, volume và giới hạn của `down --volumes`

### 14.1. Khi nào nên dùng `down --volumes`?

**Hợp lý** khi:

- Project/runner là **môi trường test tạm thời** và tên project duy nhất.
- Named volume do Compose tạo chỉ chứa dữ liệu test **có thể bỏ**.
- Không có external/bind resource đang được ứng dụng khác sử dụng.
- Mỗi lần test được yêu cầu bắt đầu từ trạng thái sạch, không phụ thuộc database của job trước.

**Không phù hợp** khi:

- Đang vận hành PostgreSQL, broker hoặc volume có dữ liệu cần giữ.
- Các job chia sẻ volume hay network bên ngoài.
- Cần giữ data forensics sau failure mà chưa có snapshot/backup phù hợp.
- Không biết chắc đang kết nối tới Docker context hoặc Compose project nào.

Nếu chỉ cần giữ DB test sau failure để debug trong môi trường tách biệt, có thể **không dùng `--volumes` ngay** và thay bằng TTL/manual cleanup đã quản lý; phải giới hạn retention, quyền truy cập và chi phí.

### 14.2. Một lần `down` có chắc xóa mọi tài nguyên không?

Không. Những loại tài nguyên có vòng đời khác nhau:

- **Compose container/network**: phần lớn được `down` xử lý trong project.
- **Named/anonymous volumes**: cần `--volumes` nếu được phép xóa.
- **External volumes/networks**: Compose không được coi là owner; cần quy trình riêng.
- **Bind mount host directories**: `down` không xóa source host; dữ liệu đã ghi vào host vẫn tồn tại.
- **Images/build cache**: `down` không tự dọn tất cả; tránh global prune trên shared runner.
- **Cloud resources**: database/queue/bucket được tạo qua API không có quan hệ cleanup tự động với Compose.
- **Test artifacts**: thư mục artifact trên runner có chính sách retention riêng.

Như vậy, “job xong đã chạy `down`” mới là **một phần** của cleanup. Thiết kế teardown theo tài nguyên thực sự được tạo.

### 14.3. Đừng dọn project sai khi đổi thư mục/file Compose

Trong CI, có thể có nhiều file `-f compose.yaml -f compose.ci.yaml` hoặc thư mục con. Nếu bước cleanup chạy từ đường dẫn khác, Compose có thể load **mô hình khác** hoặc project name khác và không tìm được resource.

Một cách phòng tránh:

```bash
docker compose -f compose.yaml -f compose.ci.yaml -p ci-123 up -d
docker compose -f compose.yaml -f compose.ci.yaml -p ci-123 down
```

Đây chỉ là ví dụ về **tính nhất quán của CLI arguments**; file `compose.ci.yaml` không thuộc lab. Trong pipeline thật, lưu file path và project name ở môi trường/job config, tránh mỗi step tự suy lại.

## 15. Cleanup khi runner biến mất: janitor, TTL và bằng chứng ownership

### 15.1. Vì sao cần janitor?

Nếu một job bị kill đột ngột, nó có thể để lại:

- Container đang chạy, tiêu tốn CPU/RAM.
- Network và volume chứa dữ liệu test.
- Host port đang bị giữ.
- Dữ liệu trong bind source hoặc cache.

Trên **ephemeral runner**, toàn bộ VM có thể được hủy sau job, giảm nguy cơ tích tụ. Trên **persistent runner**, cần một cơ chế có thể phát hiện và dọn resource đã quá hạn **mà không ảnh hưởng job đang chạy**.

### 15.2. Chiến lược đánh dấu và thu gom

Nguyên tắc cho janitor:

1. Chỉ xem xét tài nguyên có nhãn/tiền tố **thuộc nhóm CI được ủy quyền**.
2. Lưu **job ID, owner, timestamp hoặc TTL** trong metadata đáng tin cậy.
3. Tra CI provider để xác định job đã **kết thúc/hủy/không còn chạy**; không chỉ dựa vào việc “container lâu rồi”.
4. Có grace period vì CI cancel/runner mất kết nối có thể khiến trạng thái cập nhật chậm.
5. Liệt kê (dry run) candidate trước khi xóa, ghi audit log.
6. Dùng quyền hẹp và kiểm tra Docker context/host, tránh gọi global `prune`.
7. Nếu cần dọn volume, kiểm tra rõ volume đó do test job sở hữu, không có owner khác.

Ví dụ quan sát read-only:

```bash
docker ps -a --filter "label=com.docker.compose.project"
docker volume ls --filter "label=com.docker.compose.project"
docker network ls --filter "label=com.docker.compose.project"
```

Đây là **lệnh liệt kê**, chưa phải thuật toán xác định resource nào có thể xóa. Không tự động parse toàn bộ kết quả rồi chạy `docker rm -f`/`docker volume rm`, vì Compose labels có thể thuộc cả các project thật.

### 15.3. Không xóa chỉ dựa vào pattern tên

Một tên `ci-2024-old` chưa đủ chứng minh job đã kết thúc hoặc dữ liệu không cần giữ. Nếu một human đang debug hoặc job đã được giữ lại theo quy trình retention, janitor phải tôn trọng trạng thái đó.

Khi phát hiện resource tồn đọng mà chưa xác định owner, **báo cáo cảnh báo** thay vì xóa. An toàn của cleanup quan trọng ngang với việc trả lại tài nguyên.

## 16. Thu logs và báo cáo test mà không rò rỉ thông tin

### 16.1. Những artifact thường có ích

| Artifact | Giá trị điều tra | Nguy cơ |
|---|---|---|
| `docker compose ps -a` trước cleanup | Biết container nào exited/restarting/unhealthy | Tên project/service có thể tiết lộ nội bộ |
| `docker compose logs --timestamps` | Lỗi startup, SQL, healthcheck, timing | Có thể chứa credential, token, payload, PII |
| JUnit XML/pytest report | Test nào fail và stack trace | Có thể chứa fixture nhạy cảm |
| Metrics/health status | Nhận diện timeout/OOM/restart loop | Có thể chứa hostname/ID nội bộ |
| Manifest image digest/Compose version | Tái tạo điều kiện chạy | Không nên chứa secret nội suy |

Ưu tiên ghi logs ra file rồi upload bằng chức năng artifact của CI với retention và ACL hợp lý. Tránh dump `docker inspect` toàn bộ, `env` hoặc `docker compose config --environment` ra log công khai.

### 16.2. Bảo toàn kết quả test khi thu logs thất bại

Đừng viết:

```bash
docker compose up --exit-code-from tests
docker compose logs
docker compose down
```

rồi lấy exit code **của lệnh cuối** làm kết quả test. Nếu lệnh test báo 23 nhưng `down` thành công, pipeline có thể báo xanh. Hãy dùng:

```bash
set +e
docker compose up --exit-code-from tests
test_rc=$?
docker compose logs --no-color --timestamps
docker compose down
exit "$test_rc"
```

Đoạn ngắn này minh họa việc **lưu exit code**, nhưng **chưa xử lý signal/cancel** và chưa phân biệt cleanup failure. Dùng `run-ci.sh` ở phần 8 hoặc cleanup step CI độc lập cho workflow thực tế.

### 16.3. Giới hạn thời gian thu log

Trên một job sắp hết timeout, thao tác thu logs không nên chạy vô hạn rồi làm mất cơ hội cleanup. Giới hạn lượng log bằng `--tail` hoặc công cụ timeout **có sẵn trên runner**; có thể tăng retention cho job lỗi được cho phép, nhưng không hy sinh việc dọn tài nguyên quan trọng.

Ví dụ:

```bash
docker compose logs --no-color --timestamps --tail=500
```

Với service nhiều log, cân nhắc giới hạn theo service/size và thu báo cáo test trực tiếp từ framework thay vì toàn bộ stdout.

## 17. Troubleshooting: cleanup không chạy hoặc dọn chưa sạch

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra/sửa |
|---|---|---|
| Test fail nhưng `down` không chạy | `set -e` thoát trước dòng cleanup | Đặt `EXIT trap` hoặc `finally` |
| Test fail nhưng CI báo success | `|| true` che lỗi, cleanup là command cuối | Lưu test rc và trả lại; bỏ `continue-on-error` không cần thiết |
| `up -d` trả 0 nhưng test service `exited (23)` | Detached không chờ test kết thúc | Dùng `--exit-code-from tests` hoặc kiểm tra test exit riêng |
| Job cancel xong container vẫn chạy | Runner hard-kill, không đủ grace period hoặc cleanup step không chạy | CI cleanup layer, ephemeral runner, janitor |
| Job A bị mất DB khi job B dọn | Chung project name/volume | Project name riêng theo job; audit shared resources |
| `down -v` xóa dữ liệu cần giữ | Nhầm test volume với shared data | Chỉ xóa volume job-owned, xem mounts/labels trước |
| `down` xong volume vẫn còn | Không dùng `--volumes` | Với lab tạm: `down --volumes` có kiểm soát |
| `down` xong image/cache vẫn còn | `down` không tự prune build cache/image | Dùng cache retention riêng; tránh global prune |
| `docker compose ps` không thấy container | Cleanup chạy với project name/cwd/file khác | Giữ `COMPOSE_PROJECT_NAME` và `-f` nhất quán |
| `--remove-orphans` xóa container không mong muốn | Nhiều workflow dùng chung Compose project | Không chia sẻ project name |
| Lệnh `down` báo resource in use | Volume/network đang được container khác sử dụng | Xác định owner, không buộc xóa dữ liệu đang dùng |
| Healthcheck DB không healthy | DB init chậm/permission/volume lỗi | Xem DB logs và probe, không xóa volume ngay |
| Test không biết DB ở đâu | Dùng `localhost` từ test container | Kết nối bằng hostname service `db` |
| `LAB_FAIL=1` không có tác dụng | Biến không tới Compose hoặc shell bị nội suy sai | Kiểm tra `environment` và `$$LAB_FAIL` trong command |
| Artifact log trống | Thu sau `down` hoặc sai project | Thu logs trước cleanup, cùng project |
| Sau retry CI vẫn có dữ liệu lần trước | Project/volume dùng chung, cleanup trước thất bại | Project name theo run/attempt, test volume mới |
| GitLab `after_script` dọn sai project | Env tạm trong `script` không tồn tại ở `after_script` | Cấp tên project ở job-level variables |
| GitHub `always()` không chạy sau runner crash | Runner không còn cơ hội chạy steps | Sử dụng ephemeral runner và janitor |

### 17.1. Quy trình điều tra rò rỉ tài nguyên

```text
CI job đã kết thúc, nghi còn resource?
    |
    +-- Job thực sự dùng Compose project nào?
    |      project env/-p, host/context, -f files
    |
    +-- Resource có project label đúng không?
    |      docker ps / network ls / volume ls --filter label
    |
    +-- Job đó chắc chắn không còn active?
    |      kiểm tra CI provider, cancel timestamp, grace period
    |
    +-- Có external/shared volume/network/bind không?
    |      nếu có: KHÔNG xóa mặc định
    |
    +-- Có logs/evidence cần giữ không?
    |      thu theo data policy trước cleanup
    |
    +-- Được phép dọn?
           |-- Có --> docker compose -p <project> down ... đúng scope
           |-- Chưa --> báo owner/điều tra
```

### 17.2. Những hành động cần tránh trên runner chung

- Không chạy `docker system prune -a --volumes` để xử lý một job.
- Không xóa mọi container có chữ `test` hoặc `ci` trong tên.
- Không chạy `down -v` với project name không chắc chắn hoặc external resource chưa kiểm tra.
- Không in toàn bộ `docker inspect`, `env` hay credential trong artifacts.
- Không dùng cùng `COMPOSE_PROJECT_NAME` cho nhiều pipeline đồng thời.
- Không khẳng định job cancel luôn chạy `trap`/`finally`/`after_script`.
- Không coi container đã `exited` là tự biến mất: container, network và volume có vòng đời riêng.

## 18. Checklist bàn giao pipeline Compose an toàn

- [ ] Tôi đã xác định đúng **resource scope** của mỗi CI job và Docker context/runner.
- [ ] Mỗi job/matrix shard có Compose project name duy nhất; mọi step dùng cùng giá trị.
- [ ] Không dùng `container_name`, host port, bind path hoặc named volume cố định gây xung đột ngoài ý muốn.
- [ ] Test service hữu hạn có `restart: "no"` và trả exit code đúng (không nuốt lỗi).
- [ ] CI lấy exit code thực từ test bằng `--exit-code-from tests` hoặc `run --rm`/cơ chế tương đương.
- [ ] Không dùng `up -d` thành công làm bằng chứng integration test đã pass.
- [ ] Có `EXIT trap`/`finally` hoặc CI cleanup step chạy khi test fail.
- [ ] Handler signal được thử ở runner phù hợp; không hứa xử lý được SIGKILL/host crash.
- [ ] Logs, trạng thái container và report được thu **trước** khi xóa container.
- [ ] Secret/PII được redact; artifact có quyền truy cập, retention và chính sách phù hợp.
- [ ] Tôi giữ nguyên test exit code; nếu cleanup fail khi test pass, có cảnh báo/failure rõ.
- [ ] `down --volumes` chỉ dùng cho **volume test có thể bỏ** thuộc job.
- [ ] `--remove-orphans` chỉ dùng khi project name là của riêng job.
- [ ] Không dùng global `prune` trên Docker Engine được nhiều nhóm sử dụng.
- [ ] Có timeout cho pipeline và đủ thời gian dành cho cleanup, logs và graceful stop.
- [ ] Có biện pháp fallback khi runner bị hard-kill: ephemeral runner hoặc TTL janitor có ownership check.
- [ ] Tôi đã thử cả `LAB_FAIL=0` lẫn `LAB_FAIL=1` và quan sát không còn resource project tương ứng.
- [ ] CI job bị cancel/timeout có quy trình kiểm tra tài nguyên tồn đọng riêng.
- [ ] Với database/broker dùng trong test, đã xác định named volume, backup/retention và tránh xóa dữ liệu thật.
- [ ] Những tài nguyên bên ngoài Compose (cloud DB, test buckets, ephemeral accounts) có teardown độc lập.

**Câu hỏi tự kiểm tra**

1. Vì sao `set -e` có thể khiến `docker compose down` ở cuối script không chạy sau khi test fail?
2. Nếu lệnh test trả 23 nhưng `down` trả 0, script nên trả mã nào để CI không báo xanh giả?
3. `docker compose up -d` khác `up --exit-code-from tests` thế nào về kết quả test?
4. Vì sao mỗi matrix job cần `COMPOSE_PROJECT_NAME` riêng?
5. `--remove-orphans` dọn resource theo khái niệm nào và có thể nguy hiểm khi nào?
6. `down` và `down --volumes` khác nhau về named volume?
7. Vì sao không nên dùng `docker system prune -a --volumes` trên shared runner?
8. Khi test fail, nên thu `docker compose logs` trước hay sau `down`?
9. `trap ... EXIT` có chạy khi Linux gửi SIGKILL không? Vì sao?
10. `if: always()` trong GitHub Actions có bảo đảm cleanup khi runner mất điện không?
11. Vì sao `after_script` của GitLab nên nhận project name từ job-level variable thay vì `export` tạm trong `script`?
12. Nếu CI job để lại volume nhưng không còn container, bạn xác định volume đó thuộc ai trước khi xóa bằng cách nào?
13. Vì sao lệnh `docker compose run --rm tests` không thay thế cleanup của database/network?
14. Trong lab, tại sao phải viết `$$LAB_FAIL` trong command của `compose.yaml`?
15. Nếu một workflow đã pass nhưng cleanup thất bại, nên báo job pass hay fail? Những dữ kiện nào quyết định policy?

## Tài liệu tham khảo chính thức

- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose CLI — logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Compose — Project name](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Compose — Startup order and healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose file reference — services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Engine — Resource labels](https://docs.docker.com/engine/manage-resources/labels/)
- [Docker Engine — Prune unused objects](https://docs.docker.com/engine/manage-resources/pruning/)
- [Bash manual — Traps](https://www.gnu.org/software/bash/manual/html_node/Signals.html)
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub Actions — Status check functions: always](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#always)
- [GitHub Actions — Workflow cancellation](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/cancel-a-workflow-run)
- [GitLab CI — after_script](https://docs.gitlab.com/ci/yaml/#after_script)
- [GitLab Runner — Executor and job lifecycle](https://docs.gitlab.com/runner/executors/)

**Ghi nhớ:** Một pipeline Compose đáng tin phải **giữ nguyên kết quả test**, **thu logs trước khi dọn**, **xóa chỉ resource mà job sở hữu** và **có phương án cho runner bị kill**. `EXIT trap`, `finally`, `if: always()` hay `after_script` xử lý nhiều nhánh fail/cancel thông thường, nhưng **không phải bảo đảm tuyệt đối khi host hoặc runner ngừng hoạt động**. Hãy dùng Compose project name riêng cho mỗi job, `down --volumes` chỉ với dữ liệu test bỏ được, và có cơ chế thu gom quá hạn được kiểm soát.
