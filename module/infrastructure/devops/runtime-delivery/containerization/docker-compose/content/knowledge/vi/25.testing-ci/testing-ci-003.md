# Dùng project name riêng cho mỗi lần chạy CI trong Docker Compose

Docker Compose rất hữu ích để dựng môi trường kiểm thử tích hợp: tạo service API, database, cache, queue, network, volume; chờ dependency đạt healthcheck; chạy test runner; rồi dọn tài nguyên sau khi kiểm thử. Tuy nhiên, nếu **hai lần chạy CI cùng dùng một Docker Engine và cùng project name**, Compose có thể xem chúng là **cùng một project**. Job sau có thể tạo lại container của job trước, dùng chung named volume, làm sai kết quả test hoặc dọn mất môi trường đang chạy của job khác.

Giải pháp nền tảng là **cấp một project name riêng, ổn định trong suốt vòng đời của mỗi CI job/nhóm tài nguyên**, rồi truyền **cùng tên đó** vào tất cả lệnh `config`, `up`, `run`, `ps`, `logs` và `down`. Dùng tên riêng giúp Compose đặt tên và gắn nhãn tài nguyên mà nó quản lý theo từng project. Dù vậy, tên riêng **không cô lập mọi thứ trên Docker host**: host port cố định, bind mount, volume/network khai `external` hoặc `name` cố định, image tag dùng chung và quyền điều khiển Docker daemon vẫn có thể gây xung đột.

Bài học thuộc chương **Kiểm thử và CI** của module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ phân tích cách Compose đặt tên project, quy tắc ưu tiên, thiết kế project ID an toàn cho pipeline chạy song song, sau đó thực hành hai project độc lập cùng một file `compose.yaml` với Redis và Python test runner. Cuối cùng, bài đưa mẫu GitHub Actions, GitLab CI và cleanup bảo toàn exit code của test.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **project name** dùng để làm gì trong mô hình service, network và volume của Compose.
2. Phân biệt `-p`, `COMPOSE_PROJECT_NAME`, top-level `name:` và tên suy ra từ thư mục.
3. Tạo tên project **hợp lệ, duy nhất cho mỗi CI execution unit** từ những ID ổn định do CI cung cấp, không lấy nguyên branch name tùy ý.
4. Giữ cùng project name xuyên suốt **startup → test → thu thập kết quả → cleanup**.
5. Hiểu phạm vi cô lập của Compose và các trường hợp vẫn đụng nhau: host port, bind path, external resource, `container_name`, image tag.
6. Thiết kế test runner chạy one-off bằng `docker compose run --rm`, dependency có healthcheck và named volume tách biệt.
7. Kiểm chứng hai project cùng tồn tại nhưng có dữ liệu riêng, kể cả khi cùng khai một tên volume logic trong YAML.
8. Dọn CI bằng `down -v --remove-orphans` **chỉ với project disposable đã xác minh**, không xóa dữ liệu môi trường khác.
9. Bảo toàn mã thoát test khi cleanup có lỗi, tránh pipeline báo PASS giả.
10. Xử lý tình huống retry, parallel matrix, runner dùng chung và tài nguyên bỏ sót sau khi job bị hủy.

**Điều kiện:** Docker Engine/Docker Desktop, Docker Compose plugin v2 và quyền truy cập daemon. Lab dùng image `redis:7-alpine` và `python:3.12-alpine`; không cần Dockerfile hay cài thư viện Python ngoài. Mọi key/dữ liệu đều là **giả**, chỉ phục vụ học tập. Không áp dụng cách xóa volume của lab cho dữ liệu quan trọng.

## 2. Project name là đơn vị định danh của một ứng dụng Compose

Compose có khái niệm **project**: tập các service, container, network, volume và tài nguyên do cùng một mô hình Compose quản lý. Khi dùng hai project name khác nhau, Compose thường đặt tên các tài nguyên **do nó tạo và quản lý** dựa vào tên project tương ứng.

Ví dụ cùng một file:

```bash
docker compose -p ci-alpha up -d
docker compose -p ci-beta up -d
```

Lúc này về mặt logic có **hai project độc lập**:

```mermaid
flowchart TD
    Y["Cùng một compose.yaml"] --> A["Project ci-alpha"]
    Y --> B["Project ci-beta"]
    A --> AN["Network ci-alpha_default"]
    A --> AV["Volume ci-alpha_test-data"]
    A --> AC["Container cache của alpha"]
    B --> BN["Network ci-beta_default"]
    B --> BV["Volume ci-beta_test-data"]
    B --> BC["Container cache của beta"]
```

Dấu gạch nối hoặc dấu gạch dưới trong **tên container được tạo tự động** có thể khác theo phiên bản/cài đặt Compose. Đừng viết test phụ thuộc cứng vào tên container sinh tự động. Tìm bằng `docker compose -p NAME ps -q SERVICE` hoặc label Compose thay vì đoán tên.

### 2.1. Những tài nguyên thường được cô lập theo project

| Tài nguyên | Khi dùng project name khác nhau | Chú ý |
| --- | --- | --- |
| **Container của service** | Hai tập container khác nhau | Trừ khi ép `container_name` cố định gây trùng |
| **Default network** | Mỗi project có network riêng | Container chỉ tự phân giải service trên network nó tham gia |
| **Named volume do Compose tạo** | Thường có tên theo project + tên volume logic | Không đúng nếu cố ý đặt `name:` cố định hoặc dùng `external: true` |
| **Service DNS** | Tên `cache`/`db` phân giải trong network tương ứng | Không phải DNS toàn host |
| **Project labels** | Có nhãn `com.docker.compose.project` để tra cứu | Dùng khi kiểm tra ownership/dọn rác có kiểm soát |
| **Lifecycle với `down`** | Lệnh quản trị project được chọn | Tên sai có thể dọn nhầm hoặc bỏ sót project |

**Cô lập theo project là cách Compose tổ chức tài nguyên, không phải cơ chế bảo mật tương đương một Docker daemon riêng.** Ai có quyền điều khiển Docker daemon phù hợp có thể có khả năng xem hoặc thao tác container/volume của các project khác.

### 2.2. Vì sao project name giống nhau gây lỗi trong CI?

Giả sử hai job đồng thời chạy cùng thư mục mô hình Compose:

```text
Job A: docker compose -p ci-shared up -d
Job B: docker compose -p ci-shared up -d
Job A: docker compose -p ci-shared run --rm check
Job B: docker compose -p ci-shared down -v
```

Hai job dùng chung **cùng project** `ci-shared`. Khi job B gọi `down -v`, nó có thể xóa container, network và named volume mà job A vẫn cần. Nếu cả hai test cùng viết một database/Redis, kết quả có thể phụ thuộc thứ tự chạy.

**Đây là lỗi về định danh và phạm vi sở hữu tài nguyên**, không nhất thiết là lỗi cú pháp YAML hay lỗi healthcheck. Sửa bằng cách chọn project name riêng cho **mỗi đơn vị kiểm thử độc lập**, không phải chỉ thêm `sleep 10` để giảm khả năng đụng nhau.

## 3. Compose lấy project name từ đâu?

Docker Compose có nhiều nguồn đặt tên. Thứ tự ưu tiên thông dụng, từ **cao xuống thấp**:

1. Cờ CLI **`-p PROJECT`** hoặc `--project-name PROJECT`.
2. Biến môi trường **`COMPOSE_PROJECT_NAME`**.
3. Thuộc tính **`name:`** ở top-level của Compose model (khi ghép nhiều file, tên được xác định theo quy tắc ưu tiên của file).
4. Tên thư mục project chứa Compose file đầu tiên được chỉ định hoặc project directory tương ứng.
5. Tên thư mục làm việc hiện tại trong trường hợp phù hợp khi không xác định file cấu hình tường minh.

Ví dụ:

```yaml
name: local-default

services:
  cache:
    image: redis:7-alpine
```

Nếu chạy:

```bash
docker compose -p ci-123 up -d
```

thì **`-p ci-123` thắng `name: local-default`**. Điều này cho phép giữ một top-level name dễ dùng khi phát triển, nhưng CI vẫn chọn project name không va chạm.

### 3.1. So sánh các cách truyền tên

| Cách đặt | Lệnh/ví dụ | Dùng khi nào |
| --- | --- | --- |
| `-p` | `docker compose -p ci-123 up -d` | Tường minh nhất trong script/runbook |
| `COMPOSE_PROJECT_NAME` | `COMPOSE_PROJECT_NAME=ci-123 docker compose up -d` | CI truyền tên qua env cho nhiều lệnh |
| Top-level `name:` | `name: local-default` | Mặc định tiện cho phát triển một người |
| Tên thư mục | Không khai tên nào | Dễ bắt đầu, **không đủ tin cậy cho CI song song** |

**Đừng kết hợp tùy tiện** `-p ci-a` cho `up` với `COMPOSE_PROJECT_NAME=ci-b` cho `down`. Lệnh có `-p` sẽ dùng tên từ cờ đó; nếu lệnh cleanup thiếu cờ và dùng một nguồn tên khác, tài nguyên `ci-a` có thể còn nguyên, hoặc bạn vô tình dọn `ci-b`.

### 3.2. Quy tắc tên hợp lệ

Project name Compose cần:

- Bắt đầu bằng **chữ thường a–z hoặc chữ số 0–9**.
- Chỉ chứa **chữ thường a–z, chữ số 0–9, dấu gạch ngang `-` và dấu gạch dưới `_`**.

**Ví dụ hợp lệ:** `ci-42-103`, `test_9821`, `compose-ci-a7`.

**Ví dụ không nên dùng trực tiếp:** `Feature/Login` (chữ hoa và `/`), `fix bug` (dấu cách), `#123` (ký tự đầu không hợp lệ), `release.v2` (dấu chấm). Raw branch name, PR title và tên repository không được đảm bảo thỏa quy tắc.

Ưu tiên tạo tên từ **ID số đáng tin cậy của CI**, kèm prefix an toàn như `ci-`. Nếu phải dùng ref/branch/shard tùy ý, cần chuẩn hóa thành lowercase và thay ký tự không hợp lệ, tránh tên rỗng hoặc trùng sau khi chuẩn hóa. Cũng nên giới hạn độ dài thực tế để tránh tên tài nguyên quá dài ở những công cụ liên quan.

## 4. Dùng ID nào để mỗi lần chạy CI có tên riêng?

“Tên riêng cho mỗi lần chạy” cần được hiểu theo **đơn vị cần cô lập**:

- Một pipeline/job chạy độc lập cần một project riêng.
- Hai matrix shard chạy song song trên **cùng Docker Engine** cần hai project khác nhau.
- Một retry có thể cần môi trường mới để không dùng lại dữ liệu từ lần thất bại.
- Nhiều bước trong **cùng một job** phải dùng **cùng tên project** để tìm được service đã khởi động.

### 4.1. Công thức khuyến nghị

```text
project_name = "ci-" + repository_or_project_id
                    + "-" + run_or_pipeline_id
                    + "-" + attempt_or_job_id
                    + "-" + shard_id_if_parallel
```

Không nhất thiết dùng đủ mọi phần nếu nền tảng đã cung cấp **job ID toàn cục đủ duy nhất** trong phạm vi Docker host; quan trọng là bảo đảm **khác nhau giữa mọi job có thể đồng thời chạy trên cùng daemon**.

| Thành phần ID | Tác dụng | Sai lầm cần tránh |
| --- | --- | --- |
| Repository/project ID | Phân biệt nhiều repository dùng chung runner | Chỉ dùng tên repository thô có ký tự không hợp lệ |
| Pipeline/run ID | Phân biệt các đợt chạy | Dùng branch name cố định thay vì run ID |
| Attempt/job ID | Phân biệt retry hoặc job khác nhau | Retry dùng lại tên cũ trong khi volume/container còn tồn tại |
| Matrix/shard ID | Phân biệt những nhánh kiểm thử song song | Dùng một tên cho toàn bộ matrix chạy trên cùng Engine |

Ví dụ:

```text
ci-24-902101-1-alpha
ci-24-902101-1-beta
ci-24-902101-2-alpha
```

Các chuỗi trên đều hợp lệ. Hai shard khác nhau hay một attempt khác nhau sẽ không trỏ vào cùng project Compose, nếu các lệnh đều dùng đúng tên.

### 4.2. Tên phải ổn định trong phạm vi một job

**Sai:**

```bash
docker compose -p ci-job-101 up -d
docker compose -p ci-job-102 run --rm check
docker compose -p ci-job-103 down -v
```

Đây là **ba project khác nhau**, không phải ba bước của một project. Test có thể không thấy cache/database đã khởi động, còn cleanup không xóa đúng tài nguyên.

**Đúng:**

```bash
PROJECT=ci-job-101

docker compose -p "$PROJECT" config --quiet
docker compose -p "$PROJECT" up -d --wait cache
docker compose -p "$PROJECT" run --rm check
docker compose -p "$PROJECT" down -v
```

Các lệnh dùng **một giá trị `PROJECT`**. `down -v` chỉ phù hợp khi đây là **project CI disposable** và named volumes của nó thực sự được phép xóa. Với stack dev/production cần giữ dữ liệu, dùng `down` không `-v`.

## 5. Phạm vi cô lập: những gì project name KHÔNG giải quyết

Project name riêng là cần thiết, nhưng **không đủ** để bảo đảm hai CI job không gây ảnh hưởng lẫn nhau trên cùng Docker Engine.

| Trường hợp | Vì sao vẫn xung đột? | Cách xử lý |
| --- | --- | --- |
| `ports: ["8080:80"]` trong cả hai job | Host port 8080 là tài nguyên **chung của daemon/host** | Không publish nếu chỉ test nội bộ; hoặc dùng port động/riêng mỗi job |
| `container_name: my-api` | Tên container cố định là duy nhất trên daemon | **Không khai `container_name`** khi cần project song song |
| `volumes.dbdata.name: shared-db-data` | Tên volume được ép cố định, bỏ namespace mặc định theo project | Để Compose tự đặt tên hoặc dùng nguồn dữ liệu riêng có chủ đích |
| `volumes.dbdata.external: true` | Nhiều project tham chiếu **cùng external volume** | Tránh dùng chung cho integration tests độc lập |
| `networks.backbone.external: true` | Hai project cùng nối network ngoài | Tự kiểm soát quyền/truy cập và DNS name collisions |
| Bind mount `/shared/data:/data` | Hai project đều ghi **cùng host path** | Cấp workspace/path riêng mỗi job hoặc dùng named volume do project quản lý |
| `image: app:test` với hai job build khác code | Tag image thuộc **cùng image store** của daemon | Tag theo job/digest hoặc không chia sẻ mutable tag |
| `network_mode: host` | Bỏ network namespace riêng cho service liên quan | Không dùng cho lab CI song song nếu không thật sự cần |
| Docker daemon/socket được chia sẻ | Quyền quản trị daemon không phân tách theo project | Runner/daemon riêng hoặc mô hình quyền/tin cậy phù hợp |
| CPU/RAM/đĩa của host | Tài nguyên vật lý vẫn dùng chung | Giới hạn concurrency, resource limits, cleanup và giám sát |

### 5.1. Host port là lỗi đầu tiên dễ gặp

**Mẫu có nguy cơ xung đột:**

```yaml
services:
  api:
    image: nginx:stable-alpine
    ports:
      - "8080:80"
```

Hai project khác tên vẫn không thể cùng bind **host IP + host port + protocol** trên cùng máy. Thay project name không làm `8080` trở thành “cổng riêng của project”.

**Lựa chọn tốt cho CI integration test:**

```yaml
services:
  api:
    image: nginx:stable-alpine
    # Không publish ports nếu test runner nằm cùng Docker network.

  check:
    image: alpine:3.20
    # Gọi http://api:80 qua service name và container port.
```

Khi test chạy bên trong Compose network, **không cần publish cổng API ra host**. Nếu CI thực sự cần truy cập từ host, cân nhắc cổng publish động rồi tra cứu bằng `docker compose port`, hoặc dành dải cổng riêng có quản lý xung đột.

### 5.2. Ép name hoặc external có thể cố tình chia sẻ dữ liệu

```yaml
# Chỉ minh họa rủi ro, không dùng làm default cho CI song song.
services:
  db:
    image: postgres:16-alpine
    volumes:
      - data:/var/lib/postgresql/data

volumes:
  data:
    name: shared-data
```

Tên `shared-data` là một tên được đặt tường minh, không nhất thiết có prefix project như `ci-a_data`. Hai lần chạy dùng cùng file có thể tham chiếu **một nguồn dữ liệu**, làm mất tính độc lập của test.

Khai `external: true` còn thể hiện tài nguyên có vòng đời **bên ngoài project**; `down -v` không tự xóa external volume. Ngược lại, volume **không external nhưng ép cùng `name`** có thể xuất hiện lỗi nhãn ownership/cảnh báo hoặc vẫn tạo nguy cơ dùng chung. Đừng coi đây là thiết kế isolation.

### 5.3. Project name không phải security boundary

Không chạy pull request **không đáng tin** với quyền truy cập Docker socket của runner chứa dữ liệu/credential quan trọng chỉ vì đã đặt `-p` riêng. Người kiểm soát lệnh Docker trên daemon được chia sẻ có thể có quyền rất cao, không bị hạn chế bởi nhãn project.

Cần phân tách bằng **runner/daemon/VM được quản lý phù hợp**, hạn chế credentials, tránh mount Docker socket vào container, không sử dụng secrets production trong test và dọn host theo chính sách.

## 6. Lab: hai project Redis có named volume và network riêng

Thực hành sau chỉ dùng **một file `compose.yaml`**, không Dockerfile, không cần cổng host. Ta chạy **cùng một Compose model** hai lần với project name `ci-a` và `ci-b`. Mỗi project có Redis riêng, named volume riêng và test runner Python riêng.

Test runner ghi một **marker** vào key `ci:owner` ở Redis. Nếu key đã thuộc marker khác, nó báo lỗi để giúp phát hiện trường hợp dùng chung trạng thái không mong muốn. Cơ chế này chỉ là **bằng chứng học tập**; không phải biện pháp bảo mật hoặc chứng minh tuyệt đối về isolation.

### 6.1. Cấu trúc

```text
ci-project-lab/
└── compose.yaml
```

Tạo một thư mục `ci-project-lab` riêng, rồi lưu tệp `compose.yaml`:

```yaml
name: ci-project-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - test-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 20
      start_period: 3s

  check:
    image: python:3.12-alpine
    profiles: ["test"]
    environment:
      RUN_MARKER: "${RUN_MARKER:-local}"
    depends_on:
      cache:
        condition: service_healthy
    command:
      - python
      - -u
      - -c
      - |
        import os
        import socket

        marker = os.environ["RUN_MARKER"]
        if not marker:
            raise SystemExit("FAIL: RUN_MARKER is empty")

        def redis_command(sock, reader, *args):
            parts = [str(arg).encode("utf-8") for arg in args]
            payload = b"*" + str(len(parts)).encode() + b"\r\n"
            for part in parts:
                payload += (
                    b"$" + str(len(part)).encode()
                    + b"\r\n" + part + b"\r\n"
                )
            sock.sendall(payload)

            kind = reader.read(1)
            line = reader.readline().rstrip(b"\r\n")
            if kind == b"+":
                return line.decode("utf-8")
            if kind == b"$":
                size = int(line)
                if size < 0:
                    return None
                value = reader.read(size)
                if reader.read(2) != b"\r\n":
                    raise RuntimeError("invalid bulk reply")
                return value.decode("utf-8")
            if kind == b":":
                return int(line)
            raise RuntimeError("Redis command failed")

        with socket.create_connection(("cache", 6379), timeout=5) as sock:
            reader = sock.makefile("rb")
            assert redis_command(sock, reader, "PING") == "PONG"

            # SET NX nhận owner lần đầu theo cách atomic.
            result = redis_command(
                sock, reader, "SET", "ci:owner", marker, "NX"
            )
            if result is None:
                owner = redis_command(sock, reader, "GET", "ci:owner")
                if owner != marker:
                    raise SystemExit(
                        "FAIL: project state belongs to another run"
                    )
            elif result != "OK":
                raise SystemExit("FAIL: cannot set owner marker")

            assert (
                redis_command(sock, reader, "GET", "ci:owner")
                == marker
            )
            print("PASS: isolated run marker =", marker, flush=True)

volumes:
  test-data:
```

### 6.2. Vì sao ví dụ này có thể chạy?

- `redis:7-alpine` chứa Redis server và `redis-cli` để healthcheck.
- `python:3.12-alpine` có Python standard library, đủ để kết nối Redis bằng socket và gửi lệnh theo Redis serialization protocol (RESP). Không cần `pip install`.
- Redis có named volume `test-data:/data` và bật append-only để trạng thái thử nghiệm có thể tồn tại qua recreate/down-up trong cùng project.
- Không khai `ports:`, nên test runner gọi `cache:6379` qua **default network của project**.
- `check` nằm trong profile `test`, phù hợp làm one-off test. `docker compose run --rm check` vẫn có thể nhắm đích trực tiếp tới service đó.
- `depends_on: condition: service_healthy` chờ Redis qua `redis-cli ping` trong giai đoạn startup.
- Top-level `name: ci-project-lab` chỉ là **giá trị mặc định**; mọi lệnh có `-p ci-a` hoặc `-p ci-b` đều **ghi đè** tên đó.

**Bảo mật:** Redis trong lab không bật authentication. Nó không publish host port và chỉ được dùng cho môi trường thử nghiệm biệt lập. Đây **không phải** cách triển khai Redis production trên runner xử lý mã không đáng tin.

### 6.3. Preflight cho hai project

Trong thư mục `ci-project-lab`:

```bash
docker compose version
docker compose -p ci-a config --quiet
docker compose -p ci-b config --quiet
```

Cả hai lệnh `config --quiet` nên thành công. Tuy dùng **một** file YAML, tên project được cố định riêng theo từng lệnh. Nếu đang dùng Docker Engine chung với người khác, có thể đổi `ci-a` và `ci-b` thành tên mang prefix cá nhân/CI job để tránh đụng project có sẵn.

### 6.4. Khởi động project A

```bash
docker compose -p ci-a up -d --wait cache
docker compose -p ci-a ps
docker compose -p ci-a run --rm -e RUN_MARKER=A check
```

Kết quả mong đợi từ test runner:

```text
PASS: isolated run marker = A
```

Giải thích:

- `up -d --wait cache` khởi động **chỉ Redis** của project `ci-a` và chờ healthcheck.
- `run --rm -e RUN_MARKER=A check` tạo container one-off với marker A, chạy probe và **trả exit code test**; `--rm` xóa container one-off sau khi xong.
- `-e RUN_MARKER=A` ghi đè biến của riêng container test, không đổi project name hoặc nguồn dữ liệu của project khác.
- Không cần tạo file `.env`, vì marker được truyền trực tiếp cho container thử nghiệm.

### 6.5. Khởi động project B với cùng YAML

Không thay đổi file:

```bash
docker compose -p ci-b up -d --wait cache
docker compose -p ci-b ps
docker compose -p ci-b run --rm -e RUN_MARKER=B check
```

Kết quả:

```text
PASS: isolated run marker = B
```

Vì hai project được Compose tạo với tên khác nhau, container `check` của `ci-b` gọi hostname `cache` **trong network của ci-b**, không phải Redis của ci-a. Cùng một DNS service name `cache` vẫn dùng được ở cả hai project mà không yêu cầu hard-code IP.

### 6.6. Đọc lại project A để kiểm chứng dữ liệu không bị B ghi đè

```bash
docker compose -p ci-a run --rm -e RUN_MARKER=A check
docker compose -p ci-b run --rm -e RUN_MARKER=B check
```

Cả hai tiếp tục PASS khi mỗi project còn giữ marker của nó. Nếu cố tình gọi `ci-a` với `RUN_MARKER=B`, bài kiểm tra sẽ phát hiện key có owner khác:

```bash
# PHÉP THỬ ÂM TÍNH CÓ CHỦ ĐÍCH — dự kiến exit code khác 0.
docker compose -p ci-a run --rm -e RUN_MARKER=B check
```

Kết quả mong đợi:

```text
FAIL: project state belongs to another run
```

**Diễn giải cẩn thận:** đây là bằng chứng một test đang dùng **nhầm project ci-a**, không phải bằng chứng rằng Docker Compose bị lỗi isolation. Khi CI tạo project name riêng đúng cách, mỗi test sẽ nhận volume/network của riêng nó.

### 6.7. Xem tài nguyên thực sự thuộc mỗi project

```bash
docker compose -p ci-a ps -a
docker compose -p ci-b ps -a
docker compose ls
docker volume ls --filter label=com.docker.compose.project=ci-a
docker volume ls --filter label=com.docker.compose.project=ci-b
docker network ls --filter label=com.docker.compose.project=ci-a
docker network ls --filter label=com.docker.compose.project=ci-b
```

Các label Compose giúp bạn **quan sát** tài nguyên theo project mà không đoán tên container sinh tự động. Tên volume thường mang dạng `ci-a_test-data` và `ci-b_test-data`; tùy chọn cấu hình nâng cao có thể làm thay đổi quy tắc tên, nhưng lab không dùng các tùy chọn đó.

Đừng viết script dọn bằng lệnh xóa mọi volume “có chữ ci” trong tên. Hãy dùng `docker compose -p PROJECT down` với **đúng project ID**.

### 6.8. Dọn từng project riêng

Sau khi đã hoàn tất thử nghiệm và **không cần giữ dữ liệu giả của lab**:

```bash
docker compose -p ci-a down -v --remove-orphans
docker compose -p ci-b down -v --remove-orphans
```

Lệnh đầu tiên chỉ hướng đến tài nguyên thuộc project `ci-a`; lệnh thứ hai hướng đến `ci-b`, theo phạm vi mô hình Compose. Vì volume `test-data` là named volume **do Compose quản lý, không external**, `-v` sẽ xóa dữ liệu Redis thử nghiệm của từng project.

**Không dùng hai lệnh này trên project dev/production có volume cần giữ.** Khi muốn giữ dữ liệu, dùng `docker compose -p PROJECT down` **không có `-v`**.

## 7. Vòng đời CI chuẩn: tạo → kiểm tra → test → thu thập → dọn

Dùng một biến project name duy nhất cho cả workflow:

```mermaid
flowchart TD
    I["CI cấp ID riêng cho job/shard"] --> N["PROJECT=ci-..."]
    N --> C["docker compose -p PROJECT config --quiet"]
    C --> U["up -d --wait cache/DB/API"]
    U --> T["run --rm check"]
    T --> R["Ghi test result, logs đã làm sạch"]
    R --> D["down -v cho project disposable"]
    D --> E["Trả đúng exit code test"]
```

### 7.1. Bước nào làm gì?

| Bước | Ý nghĩa | Kết quả cần kiểm tra |
| --- | --- | --- |
| Generate name | Cấp tên không trùng theo job/matrix | Hợp lệ và ổn định suốt job |
| Config | Kiểm tra YAML và interpolation | `config --quiet` thành công |
| Up | Dựng service test cùng named volume/network riêng | Dependency healthy, không port conflict |
| Test | Chạy container one-off hoặc test command | Exit code phản ánh PASS/FAIL |
| Diagnostics | Thu test reports/log có kiểm soát | Không lộ secrets, đủ thông tin điều tra |
| Down | Gỡ đúng project disposable | Không ảnh hưởng job khác |
| Report | Trả exit status cuối cùng | Không che test failure bằng cleanup thành công |

### 7.2. Shell script có cleanup trong mọi nhánh thoát

Ví dụ sau dành cho **shell Bash trên CI runner đã có Docker daemon**. Giả sử nền tảng cấp hai ID số `CI_PROJECT_ID` và `CI_JOB_ID`. Không chạy khi chưa có hai biến này:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${CI_PROJECT_ID:?CI_PROJECT_ID is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

PROJECT="ci-${CI_PROJECT_ID}-${CI_JOB_ID}"

cleanup() {
  original_status=$?
  trap - EXIT
  set +e

  # Chỉ dành cho job CI disposable sở hữu project này.
  docker compose -p "$PROJECT" down -v --remove-orphans
  cleanup_status=$?

  if [ "$cleanup_status" -ne 0 ]; then
    echo "WARNING: Compose cleanup failed for this CI project" >&2
    if [ "$original_status" -eq 0 ]; then
      original_status="$cleanup_status"
    fi
  fi
  exit "$original_status"
}
trap cleanup EXIT

docker compose -p "$PROJECT" config --quiet
docker compose -p "$PROJECT" up -d --wait --wait-timeout 120 cache
docker compose -p "$PROJECT" run --rm -e RUN_MARKER="$PROJECT" check
```

**Giải thích thiết kế:**

1. `set -Eeuo pipefail` giúp script phát hiện nhiều loại lỗi sớm, thay vì tiếp tục như không có gì.
2. Hai ID được kiểm tra trước khi dựng project name; chuỗi `ci-<số>-<số>` hợp lệ nếu nguồn ID đúng như quy ước.
3. `PROJECT` được tính **một lần** rồi dùng trong mọi lệnh.
4. `trap cleanup EXIT` cố chạy cleanup khi script kết thúc, kể cả khi test báo non-zero trong các tình huống shell vẫn thực thi được trap.
5. `original_status=$?` lưu **mã thoát trước cleanup**. Nếu test thất bại và cleanup thành công, script vẫn trả **mã lỗi test**.
6. Nếu test thành công nhưng cleanup thất bại, script báo lỗi cleanup và trả non-zero; không để tài nguyên tồn đọng bị xem là hoàn toàn bình thường.
7. Cờ `-v` chỉ phù hợp vì Redis volume ở đây là **dữ liệu CI có thể xóa**. Tùy môi trường, cần đưa logs/test artifacts ra chỗ lưu hợp lệ **trước khi down**.

**Giới hạn của trap:** nếu runner bị kill cứng, mất nguồn, Docker daemon treo hoặc host bị hủy, Bash trap có thể **không được chạy**. Runner dùng chung nên có thêm cơ chế phát hiện project quá hạn theo **label/ID/age**, với quy trình kiểm soát ownership và tránh xóa nhầm job còn hoạt động.

### 7.3. Không để cleanup che kết quả test

**Anti-pattern:**

```bash
docker compose -p "$PROJECT" run --rm check
docker compose -p "$PROJECT" down -v
# Nếu script không dùng cơ chế fail-fast/giữ exit code,
# mã thành công của down có thể che mã lỗi test.
```

Trong shell/script thiếu xử lý mã thoát, lệnh cuối cùng `down` có thể trả `0` khiến pipeline báo PASS dù test thực sự lỗi. Cần capture exit code hoặc dùng `set -e` với trap phù hợp; với nhiều bước và cleanup, mẫu phần trước rõ hơn.

### 7.4. Thu logs trước khi dọn mà không in secret

Khi test fail, có thể thu log **đã được làm sạch** hoặc artifact chứa kết quả kiểm thử:

```bash
docker compose -p "$PROJECT" ps -a
docker compose -p "$PROJECT" logs --no-color --tail=100 cache
```

Không chạy `docker compose config` đầy đủ hoặc `docker inspect` rồi upload output thô lên artifact public khi có biến môi trường/credential nhạy cảm. Compose secrets dạng file giúp tránh đưa giá trị trực tiếp vào YAML, nhưng ứng dụng vẫn có thể vô tình in token hoặc dữ liệu riêng tư vào logs.

CI thực tế nên có bước lưu JUnit XML, coverage và log đã scrub, rồi **cleanup luôn chạy**, kể cả khi test fail.

## 8. Mẫu GitHub Actions: project riêng cho từng matrix shard

Ví dụ minh họa một workflow GitHub Actions trên runner có Docker Engine:

```yaml
name: compose-integration

on:
  push:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        shard: [alpha, beta]

    env:
      COMPOSE_PROJECT_NAME: ci-${{ github.repository_id }}-${{ github.run_id }}-${{ github.run_attempt }}-${{ matrix.shard }}

    steps:
      - uses: actions/checkout@v4

      - name: Validate Compose model
        run: docker compose -p "$COMPOSE_PROJECT_NAME" config --quiet

      - name: Start Redis dependency
        run: docker compose -p "$COMPOSE_PROJECT_NAME" up -d --wait --wait-timeout 120 cache

      - name: Run integration check
        run: docker compose -p "$COMPOSE_PROJECT_NAME" run --rm -e RUN_MARKER="$COMPOSE_PROJECT_NAME" check

      - name: Cleanup Compose project
        if: always()
        run: docker compose -p "$COMPOSE_PROJECT_NAME" down -v --remove-orphans
```

**Các ID có vai trò riêng:**

- `github.repository_id` phân biệt repository dùng chung hạ tầng.
- `github.run_id` phân biệt workflow run.
- `github.run_attempt` phân biệt lần chạy lại/retry ở cấp workflow.
- `matrix.shard` phân biệt các nhánh chạy song song (ở đây cố ý dùng `alpha`/`beta` chỉ có ký tự hợp lệ).

Hai shard có thể chạy trên hai runner độc lập, nhưng vẫn nên **đặt tên riêng**: không phụ thuộc giả định runner luôn tách biệt về Docker host. Nếu tạo thêm nhiều job Compose khác trong cùng workflow trên một daemon chung, hãy thêm **job identity** để không trùng tên giữa các job cũng có shard `alpha`.

**Lưu ý:** `if: always()` giúp bước cleanup chạy khi bước trước fail theo cơ chế workflow, nhưng không bảo đảm chạy nếu runner bị hủy hoặc host mất kết nối. GitHub-hosted runner có vòng đời môi trường riêng; self-hosted runner càng cần kiểm soát tài nguyên tồn đọng.

### 8.1. Workflow nào thật sự cần matrix?

Nếu chỉ có **một** job test và không có matrix, có thể bỏ `matrix.shard` khỏi công thức. Nếu có matrix với tên phiên bản chứa dấu chấm như `3.12`, **không đưa nguyên chuỗi này vào project name**; hãy chuyển thành ví dụ `py312` hoặc dùng mã shard đã chuẩn hóa.

Với matrix lớn, nếu shard ID quá dài hoặc có ký tự tùy ý, cách bền vững là dùng **ID số/index do CI cung cấp** hoặc hàm chuẩn hóa riêng, thay vì nối mọi giá trị vào tên.

## 9. Mẫu GitLab CI: project riêng theo job ID

Với GitLab runner đã được cấu hình để chạy Docker/Compose bằng Docker daemon phù hợp, có thể dùng các biến CI sẵn có:

```yaml
stages:
  - test

compose_integration:
  stage: test
  script:
    - export COMPOSE_PROJECT_NAME="ci-${CI_PROJECT_ID}-${CI_JOB_ID}"
    - docker compose -p "$COMPOSE_PROJECT_NAME" config --quiet
    - docker compose -p "$COMPOSE_PROJECT_NAME" up -d --wait cache
    - docker compose -p "$COMPOSE_PROJECT_NAME" run --rm -e RUN_MARKER="$COMPOSE_PROJECT_NAME" check
  after_script:
    - export COMPOSE_PROJECT_NAME="ci-${CI_PROJECT_ID}-${CI_JOB_ID}"
    - docker compose -p "$COMPOSE_PROJECT_NAME" down -v --remove-orphans
```

**Điều kiện quan trọng:** đây là **đoạn cấu hình minh họa quy trình**, không phải cấu hình runner toàn diện. Nếu dùng Docker-in-Docker, remote Docker host hoặc runner container, còn phải cấu hình Docker daemon, network/TLS và quyền truy cập theo quy tắc CI platform; không được mặc định có Docker socket chỉ vì YAML có lệnh `docker compose`.

Trong GitLab, `after_script` có ngữ cảnh shell riêng, nên ví dụ **tính lại đúng project name** từ các ID CI ổn định thay vì trông chờ biến `export` của phần `script` còn tồn tại. Với pipeline có nhiều runner/daemon, cleanup còn phải sử dụng **đúng Docker context/endpoint** đã dùng khi tạo stack.

Khi job retry, `CI_JOB_ID` mới thường giúp tạo project riêng. Cần theo dõi trường hợp job cũ bị kill và để lại tài nguyên trên runner, thay vì để một job retry vô tình dọn project cũ chỉ vì tên trùng.

## 10. Thiết kế cho CI song song, retry và Docker host dùng chung

### 10.1. Một pipeline nhiều job không nên dùng chung project vô tình

Ví dụ:

```text
pipeline #204:
  job unit-test          -> ci-204-unit
  job integration-api    -> ci-204-api
  job integration-worker -> ci-204-worker
```

Nếu cả ba chạy đồng thời trên một Docker daemon, tên riêng cho từng job giúp tránh việc job này gọi `down` trên container job kia.

**Ngoại lệ có chủ đích:** một job duy nhất gồm nhiều bước (khởi động DB → chạy API test → chạy migration test) có thể **dùng chung project trong suốt job đó** vì cần chia sẻ môi trường. Không nên đổi tên project ở **mỗi bước**, vì như vậy lại tạo nhiều stack không liên quan.

### 10.2. Retry nên có lựa chọn rõ ràng

Có hai chiến lược:

| Chiến lược | Cách đặt tên | Đánh đổi |
| --- | --- | --- |
| Retry **môi trường mới** | Thêm attempt hoặc job ID mới | Tránh state cũ; cần cleanup project cũ bằng quy trình riêng nếu bị bỏ lại |
| Retry **cùng môi trường** | Giữ project name cũ theo chủ đích | Hữu ích khi debug dữ liệu cũ, nhưng test có thể phụ thuộc state còn sót; không phải mặc định CI sạch |

Với integration test độc lập, **môi trường mới cho retry** thường dễ tái tạo và dễ so sánh hơn. Nếu muốn giữ môi trường cũ để debug, cần đánh dấu ownership/TTL rõ ràng và không để một job khác sử dụng lại vì vô tình trùng tên.

### 10.3. Khởi động nhiều project vẫn phải giới hạn tải

Tên riêng không cấp thêm CPU, RAM hoặc dung lượng đĩa. Một runner chạy 30 stack PostgreSQL/RabbitMQ đồng thời vẫn có thể hết tài nguyên, làm healthcheck timeout và test flaky.

Cần kết hợp:

- Concurrency limit theo Docker host/runner.
- Giới hạn tài nguyên service theo phiên bản Compose/Engine phù hợp.
- Test tối thiểu số service thật sự cần; không dựng toàn bộ production topology cho mỗi unit test.
- Theo dõi dung lượng image/volume, I/O, network và thời gian healthcheck.
- Cleanup đúng job và cơ chế thu hồi tài nguyên bỏ sót theo chính sách.

Project name giải quyết **va chạm định danh**, không giải quyết toàn bộ **resource contention**.

## 11. Kiểm tra isolation bằng nhãn và lệnh Compose

Compose tự gắn nhãn metadata hữu ích, như `com.docker.compose.project` và `com.docker.compose.service`, để quản lý tài nguyên theo project.

Ví dụ:

```bash
docker compose -p ci-a ps -a
docker compose -p ci-b ps -a

docker ps -a --filter label=com.docker.compose.project=ci-a
docker volume ls --filter label=com.docker.compose.project=ci-a
docker network ls --filter label=com.docker.compose.project=ci-a
```

Lệnh `docker compose -p NAME ps -q cache` giúp lấy **ID thực tế của container cache** thay vì hard-code tên container.

Với Docker host được chia sẻ, cần cẩn thận khi dùng các lệnh dọn toàn cục:

```bash
# KHÔNG DÙNG như cleanup mặc định cho một job:
docker system prune
docker volume prune
docker container prune
```

Những lệnh đó hoạt động trên phạm vi **daemon**, không được giới hạn theo project CI đang chạy. Một volume “không có container gắn” vẫn có thể chứa dữ liệu một job khác muốn giữ để điều tra.

### 11.1. Tránh nhầm scope giữa project và thư mục

Ngay cả khi hai CI checkout vào cùng tên thư mục `repo` nhưng ở hai workspace khác nhau, nếu không dùng `-p` và Compose suy tên từ thư mục, cả hai **có thể cùng lấy project name `repo`**.

Ngược lại, hai checkout cùng file `compose.yaml` nhưng chạy `-p ci-a` và `-p ci-b` sẽ có hai project riêng (trừ khi cố tình chia sẻ tài nguyên ngoài project như external volume/bind path).

Vì vậy, **đừng dựa vào tên thư mục checkout** để phân biệt jobs; tên project phải được cấp theo **execution ID**.

### 11.2. Compose profiles và project names là hai chiều khác nhau

```yaml
services:
  cache:
    image: redis:7-alpine

  check:
    image: python:3.12-alpine
    profiles: ["test"]
```

- **Project name** xác định một **nhóm tài nguyên riêng**: `ci-a`, `ci-b`.
- **Profile** quyết định service **nào được chọn** trong một project đó.
- `docker compose -p ci-a run --rm check` không tạo một project mới chỉ vì `check` có profile; nó chạy test trong phạm vi `ci-a`.

Đừng dùng tên profile `test` làm tên project chung cho mọi job rồi nghĩ các lần chạy được cô lập.

## 12. Cleanup an toàn và các trường hợp bị bỏ sót

### 12.1. down không xóa named volumes theo mặc định

```bash
docker compose -p ci-a down
```

Lệnh này xóa các container/network do project quản lý nhưng **giữ named volume** như `ci-a_test-data`. Đây là hành vi phù hợp khi bạn muốn giữ dữ liệu để debug hoặc khi là môi trường phát triển lâu dài.

Tuy nhiên, CI cần **test độc lập từ trạng thái sạch**. Nếu retry trùng tên và volume từ lần trước còn đó, test có thể đọc dữ liệu cũ; vì thế **tên mới mỗi job** và cleanup volume khi được phép đều quan trọng.

### 12.2. down -v dành cho dữ liệu thật sự disposable

```bash
docker compose -p ci-a down -v --remove-orphans
```

Dùng khi:

- `ci-a` là project **chỉ dành cho CI job vừa kết thúc**.
- Named volumes của project chứa **dữ liệu kiểm thử được phép xóa**, không phải dữ liệu dev/production.
- Không có mount/volume external dùng chung mà bạn đang nhầm là tài nguyên riêng.
- Project name được giữ chính xác, không bị trùng với job khác.

`-v` có thể xóa named volume **không external** được khai trong mô hình Compose và anonymous volumes liên quan. Nó **không xóa bind mount source** trên host, không xóa external volume, không tự xóa image và không thay thế chính sách làm sạch workspace/credential CI.

### 12.3. Orphan containers cần được xét theo ownership

`--remove-orphans` có thể gỡ container thuộc **cùng project** nhưng không còn có mặt trong Compose model đang dùng. Nó phù hợp khi CI project là **duy nhất và thuộc trọn về job đó**.

Nếu nhiều job vô tình chia sẻ project name, `--remove-orphans` có thể trở thành một cách làm lỗi trở nên nghiêm trọng hơn. Cần giải quyết **project name collision trước**, không chỉ thay lựa chọn cleanup.

### 12.4. Job bị kill cứng: phải có cơ chế điều tra tài nguyên quá hạn

Bash trap, GitHub Actions `if: always()` và GitLab `after_script` là các cơ chế cleanup bình thường, **không bảo đảm 100% khi runner mất kết nối/host sập/SIGKILL**.

Với self-hosted runners, một quy trình bảo trì có thể:

1. Liệt kê project CI theo label hoặc quy ước tên.
2. Đối chiếu ID job với hệ thống CI xem còn hoạt động không.
3. Đặt khoảng grace đủ dài cho job chậm và phép giữ lại để debug.
4. Xác định container/volume/network nào thực sự thuộc project đã hết hạn.
5. Chỉ dọn khi có bằng chứng ownership và job không còn hoạt động.
6. Ghi audit và cảnh báo nếu cleanup thất bại.

**Không chạy tự động một lệnh xóa tất cả project có prefix `ci-` mà không kiểm tra tuổi tài nguyên/trạng thái job.** Project prefix là chỉ dấu để tìm, không phải bằng chứng mọi tài nguyên đó được phép xóa.

## 13. Những lỗi thường gặp khi dùng project name trong CI

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Job B làm database của job A trống | Cùng project name hoặc external volume dùng chung | Kiểm tra `-p`, volume labels, `external`/`name` cố định |
| `down` không dọn stack đã chạy | Cleanup dùng project name khác startup | Log project ID **không nhạy cảm** ở từng bước; dùng một biến duy nhất |
| `port is already allocated` dù `-p` khác | Cùng host published port | Bỏ `ports` khi test nội bộ hoặc cấp port riêng |
| `Conflict. The container name ... is already in use` | Khai `container_name` cố định | Bỏ `container_name` để Compose tự đặt theo project |
| Dùng `CI_COMMIT_REF_NAME` tạo tên lỗi | Branch có chữ hoa, slash, dấu chấm | Dùng ID số hoặc normalize ref; không dùng raw string |
| Test chạy lại bỗng thấy dữ liệu cũ | Retry dùng cùng project/volume và `down` không có `-v` | Tên mới mỗi attempt hoặc reset disposable volume có kiểm soát |
| Matrix shard A/B dùng chung cache | Công thức thiếu shard/job identity | Bổ sung shard ID an toàn trong tên |
| `COMPOSE_PROJECT_NAME` không có hiệu lực | Lệnh có `-p` ưu tiên hơn | Kiểm tra precedence, thống nhất một nguồn đặt tên |
| Top-level `name: dev` làm tất cả CI collision | Pipeline không truyền `-p`/env riêng | Sinh project name từ CI ID và dùng trong mọi lệnh |
| Có hai project nhưng test runner gọi DB sai | Kết nối vào external network/địa chỉ host cố định | Dùng service DNS trên network riêng; rà soát `external`/host IP |
| Shared image tag bị overwrite | Hai job build/push cùng `image: app:test` | Dùng immutable tag/digest/job-scoped tag |
| `docker compose run` pass nhưng CI báo FAIL | Cleanup thất bại hoặc script xử lý exit code sai | Thu kết quả, phân biệt lỗi test với lỗi cleanup |
| Test fail nhưng CI báo PASS | Cleanup trả exit code 0 che lỗi test | Lưu exit code trước cleanup, dùng trap/always |
| `down -v` xóa dữ liệu cần giữ | Volume không thực sự disposable hoặc project trùng | Kiểm kê ownership, tách CI data khỏi dev/production |
| CI hết dung lượng dù project đều có tên riêng | Chạy song song nhiều image/volume hoặc cleanup bị bỏ sót | Giới hạn concurrency, audit tài nguyên cũ, cleanup theo owner |
| `ps` không thấy container của job trước | Đang xem project/daemon khác | Kiểm tra `-p`, Docker context/host và nhãn project |
| Lệnh `config` pass nhưng test không kết nối được | Model hợp lệ chưa chắc service healthy hoặc network đúng | `ps`, `logs`, healthcheck và test service-to-service |

### 13.1. Trình tự điều tra nhanh

1. **Chốt Docker context/daemon:** các bước có chạy trên cùng Docker host như dự kiến không?
2. **In project ID không nhạy cảm:** `echo "$PROJECT"` (chỉ ID, không in token).
3. **Kiểm tra tên hợp lệ:** không có slash, dấu chấm, chữ hoa hoặc khoảng trắng.
4. **Xác nhận cùng ID mọi bước:** lệnh `config/up/run/down` đều dùng `-p "$PROJECT"`.
5. **Xem mô hình:** `docker compose -p "$PROJECT" config --quiet`; nếu xem full config phải tránh lộ secrets.
6. **Xem container/network/volume theo label:** so sánh tài nguyên thực tế và project ownership.
7. **Kiểm tra shared resources:** host ports, bind mounts, external volume/network, fixed image tags.
8. **Kiểm tra log/health/test exit code:** phân biệt lỗi cấu hình, dependency, test và cleanup.
9. **Chỉ dọn khi xác nhận ownership:** không `prune` toàn daemon hoặc xóa nhầm project khác.

## 14. Hướng dẫn chọn project ID cho những hệ thống CI khác nhau

Đừng sao chép nguyên cú pháp biến của một CI platform sang platform khác.

| Môi trường | Nguồn ID thường dùng | Công thức minh họa |
| --- | --- | --- |
| GitHub Actions | Repository ID, run ID, run attempt, job/matrix identity | `ci-<repo>-<run>-<attempt>-<shard>` |
| GitLab CI | Project ID và job ID | `ci-<project>-<job>` |
| Jenkins | Job name đã chuẩn hóa + build number + executor khi cần | `ci-<job-id>-<build>-<executor>` |
| CI nội bộ | ID workspace/pipeline/job do orchestrator cấp | `ci-<tenant>-<execution-id>` |
| Local test song song | Prefix cá nhân + ID thử nghiệm riêng | `ci-user-a` và `ci-user-b` |

**Điều kiện tiên quyết:** những ID này phải hợp lệ theo quy tắc tên Compose và thực sự phân biệt mọi execution có thể dùng cùng daemon. Với Jenkins, `JOB_NAME` có thể chứa slash/space, nên cần normalize hoặc dùng ID đã được pipeline sinh an toàn. Nếu dùng executor index nhưng hai Jenkins controller cùng truy cập một Docker host, còn phải có namespace controller/tenant để tránh trùng.

### 14.1. Không ghép secret vào project name

Đây là lựa chọn **sai**:

```text
ci-<api-token>-<run-id>
```

Project name xuất hiện trong tên tài nguyên, label, log và lệnh quản trị. Nó **không phải nơi chứa bí mật**. Chỉ dùng ID định danh không nhạy cảm như số job, số run, shard hoặc hash đã được kiểm soát.

### 14.2. Giới hạn việc chạy code không đáng tin

Project-scoped resources giúp giảm va chạm vận hành nhưng **không chặn** mã trong container khỏi khai thác những quyền mà runner/daemon đã cấp. Với pull request từ fork hoặc nguồn không đáng tin:

- Không cấp production secrets cho workflow không được tin cậy.
- Không mount Docker socket/host path nhạy cảm vào test container.
- Ưu tiên runner disposable/VM/daemon riêng, có chính sách network và credential.
- Chỉ cấp quyền tối thiểu cho CI identity, hạn chế push image hoặc sửa registry.
- Không giả định `-p ci-unique` là sandbox an toàn.

## 15. Checklist trước khi merge cấu hình CI

- [ ] Project name được tạo từ **CI execution ID**, không dựa duy nhất vào tên thư mục hoặc branch.
- [ ] Tên chỉ có `a-z`, `0-9`, `_`, `-` và bắt đầu đúng ký tự.
- [ ] Các matrix shard/job có thể chạy đồng thời trên cùng daemon đều có **tên riêng**.
- [ ] Retry được phân biệt nếu cần môi trường mới.
- [ ] Mọi lệnh `config/up/run/ps/logs/down` dùng **cùng project name** trong một job.
- [ ] Không dùng `container_name` cố định trong Compose file cho CI song song.
- [ ] Không publish host port cố định khi test runner chỉ cần service DNS nội bộ.
- [ ] Không vô tình dùng `external` volume/network hoặc `name` cố định khiến dữ liệu/network bị chia sẻ.
- [ ] Bind mount và workspace được tách đúng theo job, không chia sẻ đường dẫn ghi chung ngoài ý muốn.
- [ ] Image tag không bị nhiều job ghi đè; đã kiểm soát build cache và version.
- [ ] Có healthcheck meaningful cho dependency và test runner trả exit code chuẩn.
- [ ] Có cleanup ở bước always/finally/trap kể cả khi test lỗi.
- [ ] Cleanup giữ **mã lỗi test** và báo khi cleanup tự thất bại.
- [ ] `down -v` chỉ áp dụng khi **toàn bộ named volume thuộc project được phép xóa**.
- [ ] Không dùng `docker system prune` hoặc `docker volume prune` như cleanup theo job.
- [ ] Có phương án tìm và xử lý tài nguyên orphan khi runner bị kill cứng.
- [ ] Không in secrets hoặc URL nhạy cảm vào project name, config hay CI logs.
- [ ] Đã thử hai project chạy đồng thời để kiểm tra cô lập về network/data/host port.

## 16. Câu hỏi tự kiểm tra và đáp án

**Câu 1.** Hai CI job đều chạy `docker compose up -d` từ hai workspace khác nhau nhưng cùng tên thư mục `repo`, trên cùng Docker daemon. Có nguy cơ gì?

**Đáp án:** Nếu Compose suy project name từ tên thư mục và các nguồn tên khác không được đặt riêng, cả hai có thể cùng project `repo`, gây dùng chung container/volume/network hoặc dọn nhầm tài nguyên. Cần `-p` hoặc `COMPOSE_PROJECT_NAME` riêng theo job.

**Câu 2.** `-p ci-123` hay top-level `name: local-default` được ưu tiên khi cùng có mặt?

**Đáp án:** `-p ci-123` ưu tiên cao hơn.

**Câu 3.** Project name `Feature/Login` có hợp lệ không?

**Đáp án:** Không. Có chữ hoa và dấu `/`. Dùng ID số hoặc chuỗi đã chuẩn hóa như `ci-123-456`.

**Câu 4.** Hai project `ci-a` và `ci-b` đều khai `ports: ["8080:80"]` trên cùng Docker host. Có thể chạy song song không?

**Đáp án:** Không cùng bind được host port/IP/protocol 8080 nếu cả hai thực sự dùng cùng địa chỉ. Project name khác không namespace host port. Hãy bỏ publish hoặc dùng host port riêng/dynamic.

**Câu 5.** Tại sao volume `test-data:` trong lab có thể tồn tại riêng cho hai project?

**Đáp án:** Đây là named volume do Compose tạo không có `name` cố định hay `external: true`; Compose thường gắn tiền tố project trong tên thực tế, nên mỗi project có nguồn dữ liệu riêng.

**Câu 6.** Nếu thêm `container_name: fixed-cache`, tác động gì?

**Đáp án:** Tên container cố định là namespace chung của Docker daemon, khiến hai project cùng tạo container tên đó có thể xung đột. Tránh dùng trong CI song song.

**Câu 7.** Vì sao `docker compose -p ci-a run --rm -e RUN_MARKER=B check` trong lab dự kiến FAIL?

**Đáp án:** Project `ci-a` đã có marker A trong Redis. Test B được gọi **nhầm project ci-a**, phát hiện dữ liệu thuộc marker khác và trả non-zero.

**Câu 8.** Nếu test chỉ chạy từ container `check` tới `cache:6379`, có cần publish Redis port 6379 ra host không?

**Đáp án:** Không. Service DNS và network mặc định của từng project đủ cho kết nối nội bộ.

**Câu 9.** `docker compose -p ci-a down` có xóa named volume `test-data` mặc định không?

**Đáp án:** Không. `down` thông thường giữ named volume; `down -v` có thể xóa volume không external thuộc project.

**Câu 10.** Vì sao không được dùng cùng project name cho hai matrix shard chạy song song?

**Đáp án:** Chúng có thể cùng quản lý container/volume/network và dọn tài nguyên của nhau; phải thêm shard/job identity vào project ID.

**Câu 11.** Retry một job nên dùng tên project cũ hay tên mới?

**Đáp án:** Với integration test độc lập, thường nên dùng tên mới theo attempt/job ID để tránh trạng thái cũ; tái sử dụng có chủ đích chỉ khi muốn debug và đã kiểm soát ownership.

**Câu 12.** Một job test fail nhưng cleanup `down -v` trả 0. Làm sao tránh pipeline báo PASS?

**Đáp án:** Lưu exit code của test hoặc dùng shell trap phù hợp để cleanup chạy nhưng script cuối cùng vẫn trả mã lỗi test. Không để lệnh cuối che kết quả kiểm thử.

**Câu 13.** Nếu job bị SIGKILL trước cleanup, `trap EXIT` có bảo đảm xóa project không?

**Đáp án:** Không. Phải có chính sách xử lý tài nguyên quá hạn/runner disposable và xác minh job đã ngừng trước khi thu hồi project.

**Câu 14.** Một external volume được gắn vào hai project có riêng biệt nhờ `-p` không?

**Đáp án:** Không. `external: true` tham chiếu tài nguyên ngoài phạm vi Compose quản lý; nếu cùng tên external volume, hai project có thể chia sẻ dữ liệu.

**Câu 15.** Vì sao project name không phải ranh giới bảo mật?

**Đáp án:** Nó dùng để đặt tên và quản lý tài nguyên, nhưng Docker daemon/host/socket, network external, bind paths và quyền truy cập vẫn có thể được chia sẻ. Cần runner/daemon isolation và phân quyền thực tế cho mã không đáng tin.

**Câu 16.** Khi GitHub Actions matrix dùng shard `alpha`/`beta`, vì sao công thức tên gồm cả `run_id`, `attempt` và `shard`?

**Đáp án:** Để phân biệt các lần chạy, lần thử lại và hai nhánh song song, tránh cả collision khi chạy cùng lúc lẫn dữ liệu cũ khi retry.

**Câu 17.** Có nên đưa API token hoặc mật khẩu vào project name để bảo đảm nó “duy nhất tuyệt đối” không?

**Đáp án:** Không. Project name xuất hiện trong metadata/tên tài nguyên/log và không được dùng cho bí mật. Dùng ID CI không nhạy cảm đủ duy nhất.

**Câu 18.** Đặt `-p` riêng có giải quyết việc hai job build cùng mutable image tag `app:test` không?

**Đáp án:** Không. Image/tag nằm trong image store chung của daemon; cần tag/digest riêng hoặc chiến lược build/pull không ghi đè nhau.

## 17. Tổng kết

- **Project name là ranh giới quản lý tài nguyên của Compose**, giúp phân biệt container, network và named volume của từng stack.
- Trong CI song song, **mỗi job/shard có thể chạy độc lập trên cùng daemon phải có project name riêng**.
- **`-p` ưu tiên cao nhất**, sau đó đến `COMPOSE_PROJECT_NAME`, top-level `name:` và tên suy từ thư mục.
- **Cấp tên từ ID CI** như project/repository, run/pipeline, attempt/job và matrix shard; giữ tên hợp lệ, ổn định từ start tới cleanup.
- **Không dựa vào tên thư mục hoặc branch name** để tránh va chạm và ký tự không hợp lệ.
- **Không giả định mọi tài nguyên được cô lập:** host ports, bind mounts, external resources, fixed `container_name`, image tags và Docker daemon vẫn dùng chung.
- **Test nội bộ không cần host port.** Dùng Docker service DNS và container port trên network project.
- **`up --wait` + `run --rm`** hỗ trợ startup và test có exit status; **`down -v`** chỉ dùng khi volume CI chắc chắn disposable.
- **Cleanup phải luôn chạy khi có thể và không được che exit code test.** Runner bị kill vẫn có thể để lại orphan resources.
- **Project name không phải sandbox bảo mật.** Với mã không đáng tin, cần phân tách quyền/runner/daemon, không chỉ đặt prefix `ci-`.

### Tài liệu chính thức để tham khảo

- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — Compose application model](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Docker Compose volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Docker Compose networks](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [GitHub Docs — Contexts reference](https://docs.github.com/en/actions/reference/contexts-reference)
- [GitLab Docs — Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)

Một CI workflow Docker Compose đáng tin cậy cần hai sự nhất quán: **khác project giữa những job độc lập**, nhưng **cùng project ở mọi bước của một job**. Khi kết hợp tên riêng từ CI ID, test nội bộ theo service DNS, volume disposable có kiểm soát và cleanup bảo toàn lỗi, bạn sẽ giảm đáng kể các ca kiểm thử chập chờn và nguy cơ một pipeline ảnh hưởng đến dữ liệu hoặc tài nguyên của pipeline khác.
