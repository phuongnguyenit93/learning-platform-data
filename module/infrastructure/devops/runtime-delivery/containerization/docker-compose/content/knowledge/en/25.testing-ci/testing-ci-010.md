# Ngăn kiểm thử truy cập nhầm dữ liệu hoặc dịch vụ của môi trường thật

Trong Docker Compose, một lệnh kiểm thử có thể chạy đúng cú pháp nhưng tác động sai hệ thống. Ví dụ, `docker compose run --rm tests` tạo container test thành công, nhưng biến `DATABASE_URL` lại trỏ tới database staging đang dùng chung với người khác; `docker compose down --volumes` được chạy với nhầm project và xóa volume chứa dữ liệu quan trọng; hoặc một pipeline CI lấy nhầm Docker context production và triển khai stack thử nghiệm lên daemon thật. Trạng thái `healthy` hay exit code `0` không chứng minh kiểm thử đã **được cô lập an toàn**.

Đây là lỗi có tác động lớn vì phép thử thường **chủ động ghi, sửa hoặc xóa dữ liệu**: tạo bảng tạm, seed fixture, thay quyền, dọn queue, gọi API gửi email hay xóa object storage. Nếu endpoint, credential hoặc tài nguyên bị chia sẻ nhầm, một bài test tưởng như vô hại có thể làm mất dữ liệu hay kích hoạt nghiệp vụ thật.

Bài thuộc chương **Kiểm thử và CI** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là thiết kế nhiều lớp bảo vệ để stack phát triển/kiểm thử tích hợp có thể tái tạo nhưng **không chạm nhầm tài nguyên của môi trường thật**: kiểm tra Docker context/daemon, cô lập Compose project và named volume, dùng network nội bộ, chặn cấu hình trỏ ra ngoài, cấp credential test riêng, xác minh danh tính database trước mọi phép ghi, giới hạn quyền và dọn dẹp đúng phạm vi. Bạn sẽ thực hành trên một Compose stack PostgreSQL cục bộ và một container one-off dùng `psql` làm smoke test.

> **Quy tắc an toàn:** Mọi lệnh tạo/xóa dữ liệu trong bài chỉ dành cho project thử nghiệm do bạn sở hữu. Không chạy trên Docker daemon, volume, database, network hoặc account đang dùng bởi hệ thống thật. Các tên host, mật khẩu và dữ liệu mẫu dưới đây chỉ phục vụ lab. STEP 4 soạn nội dung hướng dẫn; không có kết quả chạy Docker thực tế được khẳng định.

## 1. “Cô lập kiểm thử” phải kiểm soát cả đường đi đến đích

Một request từ test có thể đi qua nhiều lớp:

```text
CI runner / laptop developer
     │ Docker CLI và biến DOCKER_HOST / DOCKER_CONTEXT
     ▼
Docker daemon được chọn
     │
     ├── Compose project name (container/network/volume)
     │       │
     │       ├── test runner container
     │       │       │ network / DNS / env / secrets
     │       │       ▼
     │       │    database hoặc service đích
     │       │       │
     │       │       ▼
     │       │    dữ liệu, queue, API, storage
     │       │
     │       └── named volume / bind mount
     │
     └── Các project KHÁC trên cùng daemon
             (có thể chứa dữ liệu thật)
```

Phải chặn rủi ro ở **mỗi lớp**. Một tên project có tiền tố `qa-` không đủ nếu container vẫn nhận `DATABASE_URL` của production. Một network riêng không đủ nếu test runner được mount Docker socket hoặc có credential cloud có quyền xóa tài nguyên thật. Một database có tên `test_db` không đủ nếu database đó nằm trên server production và account test có quyền rộng.

| Lớp | Sai sót điển hình | Biện pháp cần có |
| --- | --- | --- |
| Docker endpoint | CLI đang trỏ tới daemon production | Xác minh Docker context, endpoint và danh tính daemon; ưu tiên runner/daemon test độc lập |
| Compose project | Nhiều job dùng cùng `-p`, ghi chung container/volume | Project name duy nhất cho mỗi job; không dùng tên production |
| Network | Test truy cập URL/hostname của service thật | Network test riêng; không ghép external network production; kiểm soát egress |
| Storage | `external: true` hoặc `volumes.name` trùng volume thật | Named volume do project test sở hữu, không chia sẻ tài nguyên cố định |
| Credential | Nạp `.env.production`, cloud token hoặc DB password thật | Test-only secrets ít quyền; không cho CI job giữ credential production |
| Endpoint ứng dụng | `DATABASE_URL`, `REDIS_URL`, `S3_BUCKET` trỏ nhầm | Allowlist đích, fail-closed guard, kiểm chứng danh tính trước mọi thao tác ghi |
| Test data | Chạy `DROP`, `TRUNCATE` hay seed vào dữ liệu có người dùng | Schema/DB test riêng, fixtures có thể tái tạo; backup khi thích hợp |
| Cleanup | `down -v`/prune trên sai project/daemon | Chỉ dọn tài nguyên do job sở hữu sau khi xác minh scope |

**Defense in depth:** Mỗi biện pháp giảm một nhóm lỗi, không biện pháp nào thay thế tất cả những biện pháp còn lại. Đặc biệt, Docker Compose là công cụ quản lý ứng dụng container, **không tự tạo sandbox bảo mật hoàn chỉnh cho mọi kết nối ra ngoài**.

## 2. Nhận diện Docker context và daemon trước khi chạy

### `docker context show` chỉ là bước đầu

Trước mọi `up`, `run` hoặc lệnh dọn dữ liệu, thực hiện:

```bash
docker context show
docker context inspect "$(docker context show)" \
  --format '{{json .Endpoints.docker.Host}}'
docker info --format '{{.Name}}'
docker compose version
```

Các lệnh trên giúp nhận diện **context đang dùng**, endpoint cấu hình của context và tên daemon được kết nối. Với Docker Desktop, Docker Engine có thể chạy trong VM; với CI, CLI có thể đang trỏ tới một daemon khác hoặc dùng Docker-in-Docker. **Không suy từ hostname laptop hay thư mục làm việc rằng Docker daemon cũng nằm ở đó.**

Kiểm tra thêm các nguồn override:

- `DOCKER_HOST` có thể chỉ định Docker endpoint khác với context mặc định, tùy cách CLI được gọi.
- `DOCKER_CONTEXT` hoặc `docker --context ...` có thể đổi context; tùy chọn ở command line và biến môi trường có quy tắc ưu tiên riêng.
- `docker compose --project-directory`, `COMPOSE_FILE` và nhiều tùy chọn `-f` có thể khiến bạn nạp một Compose model khác dự kiến.
- `COMPOSE_PROJECT_NAME` hoặc `-p` có thể đổi danh tính tài nguyên của project; cần biết giá trị **hiệu lực**.

Trong pipeline đáng tin cậy, runner nên dùng **daemon riêng chỉ dành cho test**, không cấp token có thể điều khiển production Docker host. Kiểm tra context/name là tín hiệu chẩn đoán, **không phải chứng thực bảo mật bất khả giả mạo**: context có thể bị đổi tên, và một endpoint production có thể mang tên nghe giống `test`. Với môi trường nhạy cảm, nên đối chiếu một định danh daemon/endpoint đã được phê duyệt và chặn kết nối production ở cấp hạ tầng.

### Một guard fail-closed đơn giản cho Bash CI

Ví dụ dưới đây **chỉ là đoạn kiểm tra trước khi deploy**, không tự tạo dữ liệu:

```bash
set -eu

: "${EXPECTED_TEST_DOCKER_CONTEXT:?must set approved test context}"
: "${TEST_JOB_ID:?must set unique job id}"

if [ -n "${DOCKER_HOST:-}" ]; then
  echo "REFUSE: DOCKER_HOST override is not allowed in this job" >&2
  exit 21
fi

actual_context="$(docker context show)"
if [ "$actual_context" != "$EXPECTED_TEST_DOCKER_CONTEXT" ]; then
  echo "REFUSE: Docker context differs from approved test context" >&2
  exit 22
fi

case "$TEST_JOB_ID" in
  ''|*[!a-zA-Z0-9_-]*)
    echo "REFUSE: invalid TEST_JOB_ID" >&2
    exit 23
    ;;
esac

project="qa-${TEST_JOB_ID}"
echo "Approved test project: $project"
```

Ý nghĩa:

1. `EXPECTED_TEST_DOCKER_CONTEXT` phải là giá trị do **cấu hình CI đáng tin cậy** cấp, không phải đọc từ input do người tạo pull request tự cung cấp.
2. `TEST_JOB_ID` là mã duy nhất mỗi job; guard giới hạn ký tự và đặt tiền tố `qa-`. Không cho một biến tùy ý thay đổi project thành tên production.
3. Chặn `DOCKER_HOST` ngoài ý định vì nó có thể chuyển hướng CLI; tùy kiến trúc CI, thay quy tắc này bằng allowlist endpoint tường minh nếu thực sự cần remote daemon.
4. Guard chưa đối chiếu danh tính daemon ở cấp hạ tầng và không ngăn một câu lệnh HTTP trong test gọi URL production. Cần những lớp bảo vệ tiếp theo.

**Quan trọng:** Không sao chép giá trị context `production` vào `EXPECTED_TEST_DOCKER_CONTEXT` chỉ để làm script “qua được”. Nếu không chắc daemon hiện tại có phải test hay không, **không chạy thao tác ghi/xóa** cho tới khi được xác minh.

## 3. Compose project, volume và network: cô lập đúng phạm vi

### Project name tách tài nguyên managed theo mặc định

Ví dụ mỗi CI job dùng:

```bash
docker compose -p qa-job-001 -f compose.test.yaml config --quiet
docker compose -p qa-job-001 -f compose.test.yaml up -d db
```

Với Compose dùng cách đặt tên tài nguyên mặc định, tên project tham gia vào tên container, network và named volume do project quản lý. Hai project `qa-job-001` và `qa-job-002` thông thường có những tài nguyên tách biệt.

Tuy nhiên, project name **không** cô lập tuyệt đối khi YAML chứa:

```yaml
# PHẢN VÍ DỤ: không dùng các nguồn cố định này trong test CI.
volumes:
  shared_data:
    external: true
    name: company-shared-db

networks:
  shared_net:
    external: true
    name: company-backbone
```

Hai tài nguyên `external: true` nằm ngoài vòng đời project. Nếu cùng trỏ tới volume/network đang dùng cho môi trường thật, chỉ thay `-p` **không** bảo vệ được dữ liệu.

Một cách gây chia sẻ ngoài ý muốn khác là khai báo `volumes.some_data.name: company-shared-db` mà **không** có project prefix. Tên cố định này có thể làm các project đụng nhau hoặc trỏ cùng một tài nguyên managed. Ngoài ra, hai project khác nhau vẫn có thể dùng cùng bind mount host `/srv/company-data`, hoặc hai service có thể kết nối đến cùng external database. Cần review **source thật của tất cả mount và hostname đích**, không chỉ tên project.

### Test network riêng và giới hạn kết nối ra ngoài

Với dịch vụ chỉ cần nói chuyện với nhau trong lab:

```yaml
networks:
  isolated_test_net:
    internal: true
```

Sau đó chỉ gắn `db` và `smoke` vào network này. Không khai báo `ports` cho database, không thêm `network_mode: host`, không gắn external network và không mount Docker socket. Điều này giúp giảm đường đi nhầm từ container test ra môi trường ngoài.

**Giới hạn cần hiểu:** `internal: true` giới hạn kết nối ngoài của **network đó**, nhưng không phải chính sách egress toàn hệ thống. Nếu container còn nối network khác, có quyền truy cập host/socket hoặc pipeline chạy lệnh trực tiếp trên runner, vẫn có đường truy cập tài nguyên thật. Với bảo vệ production, cần thêm network ACL/firewall, DNS/egress allowlist, phân quyền credential và runner độc lập.

## 4. Ngăn giá trị production lọt vào test từ biến môi trường và secrets

Một service test có thể vô tình đọc giá trị khác với dự kiến do môi trường người chạy:

```yaml
# PHẢN VÍ DỤ: giá trị kế thừa có thể nguy hiểm.
services:
  tests:
    image: alpine:3.20
    environment:
      DATABASE_URL: "${DATABASE_URL}"
```

Nếu CI nạp `DATABASE_URL` của production, container test sẽ nhận đúng URL nguy hiểm đó. Thậm chí một pipeline có `env_file: .env` có thể lấy nhầm tệp môi trường được tạo từ một job hoặc workspace khác. Việc đặt profile `test` không ngăn lỗi này.

Để hạn chế:

- **Không truyền URL production vào test job.** Cấu hình test phải định nghĩa hostname/container port cụ thể như `PGHOST=db`, database `qa_sandbox`, role `qa_user`; tránh dùng biến endpoint tùy ý từ shell.
- **Không reuse `.env.production` hoặc secret production** trong Compose file test. Cấp một file password test riêng, có vòng đời ngắn và quyền tối thiểu.
- **Không dùng cùng cloud credential** cho test và production. Nếu cần email/payment/object storage, dùng sandbox account, fake service hoặc endpoint test được allowlist.
- **Dùng `docker compose ... config --quiet` trước `up`** để bắt lỗi cấu hình; kiểm tra mô hình hiệu lực bằng `config` trong môi trường có kiểm soát. Output đầy đủ của `config` có thể lộ giá trị env/đường dẫn secret; không đẩy thẳng vào public CI logs.
- **Kiểm tra các biến có thể ghi đè network/name** như `COMPOSE_FILE`, `COMPOSE_PROJECT_NAME` và `DOCKER_HOST`, và dùng `-f`/`-p` tường minh cho bài test.

Một mẫu cho ứng dụng test không phụ thuộc vào URL do người chạy cung cấp:

```yaml
environment:
  PGHOST: db
  PGPORT: "5432"
  PGDATABASE: qa_sandbox
  PGUSER: qa_user
```

Ngay cả với mẫu này, nên kiểm tra **database thực đã kết nối** bằng SQL trước bất kỳ lệnh ghi dữ liệu nào; sai DNS, external network hoặc cấu hình ghép nhiều file vẫn có thể làm đích kết nối khác dự kiến.

## 5. Phòng lab: một DB test cục bộ, một smoke job và không có kết nối production

Lab này chỉ dùng:

1. `db`: PostgreSQL 16 trong named volume riêng của Compose project.
2. `smoke`: container one-off dùng `psql`, đọc secret test và chạy assertion.
3. Network `isolated_test_net` đặt `internal: true`, **không publish cổng DB ra host**, không có external network/volume.

Các lệnh viết trong phần này là cho **database test mới, do bạn sở hữu**. Dù lab không cố xóa dữ liệu, một số câu SQL sẽ tạo bảng và insert marker; đừng dùng Docker context production.

### Bước 1 — Chuẩn bị thư mục lab

```text
compose-qa-isolation/
├── compose.test.yaml
├── init/
│   └── 001-identity.sql
└── secrets/
    └── test_db_password.txt
```

Từ thư mục `compose-qa-isolation`, với Bash/Zsh hoặc WSL2:

```bash
mkdir -p init secrets
printf 'qa-password-for-local-lab-only\n' > secrets/test_db_password.txt
```

Trong PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\init', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\test_db_password.txt' -Value 'qa-password-for-local-lab-only'
```

Đây là password **công khai chỉ dành cho lab**. Không dùng trên máy chủ dữ liệu thật và không commit file chứa credential thực. Trong repository công ty, file secret từ CI nên được tạo qua cơ chế secret của job và xóa cùng workspace test, không tái sử dụng mật khẩu của môi trường thật.

### Bước 2 — Seed dấu nhận diện riêng cho DB test

Lưu tệp `init/001-identity.sql`:

```sql
CREATE TABLE qa_identity (
    id INTEGER PRIMARY KEY,
    marker TEXT NOT NULL
);

INSERT INTO qa_identity (id, marker)
VALUES (1, 'compose-qa-sandbox-v1');
```

Image PostgreSQL chính thức thực thi các script trong `/docker-entrypoint-initdb.d` khi khởi tạo **cluster mới**. Bảng `qa_identity` đóng vai trò dấu nhận diện để smoke test **đọc và kiểm tra trước khi ghi** vào database.

Dấu `compose-qa-sandbox-v1` chỉ là ví dụ dễ hiểu, **không phải chứng chỉ bảo mật**: một database khác có thể sao chép cùng marker. Trong CI nhạy cảm, nên cấp một marker/test-run identifier khó trùng từ quy trình tạo tài nguyên được kiểm soát, đồng thời đối chiếu daemon, network, database, role và endpoint bằng các hàng rào độc lập.

### Bước 3 — Viết `compose.test.yaml`

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: qa_user
      POSTGRES_DB: qa_sandbox
      POSTGRES_PASSWORD_FILE: /run/secrets/test_db_password
    secrets:
      - test_db_password
    networks:
      - isolated_test_net
    volumes:
      - test_pgdata:/var/lib/postgresql/data
      - type: bind
        source: ./init/001-identity.sql
        target: /docker-entrypoint-initdb.d/001-identity.sql
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U qa_user -d qa_sandbox"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

  smoke:
    image: postgres:16-alpine
    profiles: ["test"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: qa_sandbox
      PGUSER: qa_user
    secrets:
      - test_db_password
    networks:
      - isolated_test_net
    depends_on:
      db:
        condition: service_healthy
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/test_db_password)"

        # READ-ONLY identity check trước bất kỳ phép ghi nào.
        actual_db="$$(psql -X -At -v ON_ERROR_STOP=1 -c 'SELECT current_database()')"
        actual_user="$$(psql -X -At -v ON_ERROR_STOP=1 -c 'SELECT current_user')"
        if [ "$$actual_db" != "qa_sandbox" ] || [ "$$actual_user" != "qa_user" ]; then
          echo "REFUSE: unexpected database or account" >&2
          exit 31
        fi

        marker="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -c 'SELECT marker FROM qa_identity WHERE id = 1')"
        if [ "$$marker" != "compose-qa-sandbox-v1" ]; then
          echo "REFUSE: test database marker mismatch" >&2
          exit 32
        fi

        # Chỉ ghi sau khi đã kiểm tra đúng DB, role và marker.
        psql -X -v ON_ERROR_STOP=1 <<'SQL'
        BEGIN;
        CREATE TABLE IF NOT EXISTS qa_actions (
            id INTEGER PRIMARY KEY,
            note TEXT NOT NULL
        );
        INSERT INTO qa_actions (id, note)
        VALUES (1, 'written-only-in-qa')
        ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;
        COMMIT;
        SQL

        observed="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -c 'SELECT note FROM qa_actions WHERE id = 1')"
        if [ "$$observed" != "written-only-in-qa" ]; then
          echo "FAIL: expected QA write is missing" >&2
          exit 33
        fi
        echo "PASS: correct QA database and transactional write"

networks:
  isolated_test_net:
    internal: true

volumes:
  test_pgdata: {}

secrets:
  test_db_password:
    file: ./secrets/test_db_password.txt
```

**Điểm bảo vệ quan trọng trong mẫu:**

- `db` là **container PostgreSQL thuộc chính project test**, không có `DATABASE_URL` trỏ ra ngoài, không publish `5432` và chỉ tham gia network nội bộ.
- `smoke` chạy như container one-off, có `profiles: [test]` để không tự khởi động cùng nhóm mặc định. Gọi đích danh `run smoke` vẫn chạy được theo hành vi explicit targeting của Compose V2.
- `PGHOST=db` buộc client dùng service DNS nội bộ. Không có external network hoặc tên service dạng `prod-db.company...` trong cấu hình.
- Hai service chỉ nhận **secret test**. Với Compose local, file-backed secret thường được cung cấp qua mount; file nguồn trên host vẫn cần quyền bảo vệ phù hợp.
- Dấu `$$` trong `command` yêu cầu **Compose để lại ký tự `$`** cho shell bên trong container. Nếu chỉ viết `$actual_db`, Compose có thể nội suy từ môi trường host trước khi chạy container; đây là một lỗi nguy hiểm khi script chứa guard.
- `PGPASSWORD` được đọc từ file secret vào môi trường của tiến trình test bên trong container. Điều này tránh đưa password vào câu lệnh CI, nhưng environment vẫn có thể đọc được bởi tiến trình có quyền phù hợp trong cùng container; không coi đây là mô hình secret production hoàn chỉnh.
- `psql -X -At -v ON_ERROR_STOP=1` giúp nhận giá trị truy vấn gọn, không đọc cấu hình `psqlrc` và dừng khi có lỗi SQL. Script có `sh -e` và mã lỗi riêng cho mismatch.
- Khối `BEGIN ... COMMIT` ghi dữ liệu test sau khi guard thành công; `ON CONFLICT` giúp cùng phép thử có thể chạy lại trên volume test mà không tạo bản ghi trùng.

**Lưu ý bảo mật:** Role `qa_user` được tạo làm role bootstrap của image, vì vậy có quyền cao trong cluster test. Trong hệ thống thật, nên phân tách role quản trị và role ứng dụng ít quyền. Đây là lý do càng phải bảo đảm database chỉ tồn tại trong môi trường thử nghiệm.

### Bước 4 — Kiểm tra model trước khi tạo bất kỳ container nào

Đứng tại thư mục có `compose.test.yaml`:

```bash
docker context show
docker compose version
docker compose -p qa-local-001 -f compose.test.yaml config --quiet
docker compose -p qa-local-001 -f compose.test.yaml config --services
docker compose -p qa-local-001 -f compose.test.yaml config --profiles
```

Kiểm tra thủ công rằng Docker context/endpoint là nơi **được phép chạy lab**, và file Compose **không có**:

- `network_mode: host`, `external: true` trên network/volume hoặc host port database.
- Bind mount vào thư mục dữ liệu thật, Docker socket, credential home directory hay cloud config.
- URL database/queue/storage của production trong biến môi trường.
- Thêm file `-f` không thuộc bộ test hoặc `COMPOSE_FILE` ngoài ý định.

`config --quiet` chỉ xác nhận mô hình được Compose chấp nhận; **không tự kiểm tra rằng Docker endpoint là test hoặc mọi hostname đều an toàn**. `config --services`/`config --profiles` cho biết các service/profile trong mô hình, không chứng minh service đã chạy.

### Bước 5 — Dựng DB cục bộ và chạy smoke job

Sau khi đã xác nhận daemon đúng:

```bash
docker compose -p qa-local-001 -f compose.test.yaml up -d db
docker compose -p qa-local-001 -f compose.test.yaml ps -a

docker compose -p qa-local-001 -f compose.test.yaml run --rm -T smoke
```

Kỳ vọng ở một volume test **mới**:

```text
PASS: correct QA database and transactional write
```

Nếu DB vừa tạo, entrypoint dùng secret test để bootstrap `qa_sandbox` và thực thi file `001-identity.sql`. Healthcheck kết nối TCP tới `127.0.0.1` từ trong DB container, tránh việc chỉ thấy PostgreSQL tạm lắng nghe Unix socket trong giai đoạn bootstrap. `smoke` đợi `db` healthy trước khi chạy.

`run --rm -T smoke` tạo **container one-off**. Mã thoát của command test quyết định mã thoát của lệnh; `--rm` xóa container one-off khi kết thúc, **không tự xóa named volume**. Trong CI, không thêm `|| true` sau lệnh test, vì làm vậy có thể biến test thất bại thành job xanh giả.

### Bước 6 — Xác minh từ database và nhận diện tài nguyên

```bash
docker compose -p qa-local-001 -f compose.test.yaml exec -T db \
  psql -U qa_user -d qa_sandbox \
  -c 'SELECT id, marker FROM qa_identity;'

docker compose -p qa-local-001 -f compose.test.yaml exec -T db \
  psql -U qa_user -d qa_sandbox \
  -c 'SELECT id, note FROM qa_actions;'

docker volume ls --filter label=com.docker.compose.project=qa-local-001
docker volume inspect qa-local-001_test_pgdata
```

Kỳ vọng thấy đúng marker `compose-qa-sandbox-v1` và note `written-only-in-qa`. Volume được đặt tên theo project, thông thường là `qa-local-001_test_pgdata`. Trên Docker Desktop, mountpoint của named volume có thể ở bên trong VM, không phải một thư mục trên host mà bạn có thể chỉnh sửa trực tiếp.

Những lệnh này xác minh **hệ quả thử nghiệm ở chính database test**. Tuy nhiên, để kết luận không hề chạm môi trường thật, còn cần log audit/network/CI environment và hàng rào quyền truy cập: chỉ một phép SELECT đúng không đủ để chứng minh mọi kết nối ngoài đã bị chặn.

### Bước 7 — Chạy lại và dọn đúng tài nguyên sở hữu

```bash
docker compose -p qa-local-001 -f compose.test.yaml run --rm -T smoke
docker compose -p qa-local-001 -f compose.test.yaml down
docker volume inspect qa-local-001_test_pgdata
```

Lần chạy lại dùng `ON CONFLICT` nên kết quả vẫn là một hàng với note như kỳ vọng. `down` thông thường gỡ container và network nhưng **giữ named volume**, thuận tiện khi cần điều tra kết quả test.

Nếu thực sự muốn xóa **volume riêng của lab**, chỉ sau khi xác nhận project `qa-local-001`, daemon và dữ liệu đã được phép mất:

```bash
# CHỈ dành cho project test disposable đã được kiểm chứng:
docker compose -p qa-local-001 -f compose.test.yaml down --volumes
```

Không chạy `down --volumes` hoặc `docker volume prune` trên daemon chứa dữ liệu không thuộc quyền quản lý của bạn. Với tài nguyên `external: true`, `down --volumes` không xóa external volume theo cơ chế Compose, nhưng một thao tác `docker volume rm` thủ công vẫn có thể xóa nếu điều kiện của Engine cho phép.

## 6. Kiểm tra đúng đích database **trước** khi thực hiện SQL ghi

Một pattern test có sức bảo vệ cao hơn `SELECT 1` là **pre-write identity assertion**:

```text
1. Kết nối tới hostname đã cho phép (db nội bộ)
2. Đọc current_database(), current_user, server identity/marker
3. Nếu sai bất kỳ điều kiện nào → exit != 0, KHÔNG ghi
4. Nếu đúng → mới chạy INSERT/UPDATE/DELETE phục vụ test
5. Đọc lại dữ liệu và assert postcondition
```

Khi có địa chỉ server bên ngoài, chỉ tên database `test` thường **không đủ**. Một endpoint thật có thể chứa database tên `test` để QA sử dụng, hoặc một user test có quyền trên schema production. Nên xác minh:

| Tín hiệu | Ví dụ | Giới hạn |
| --- | --- | --- |
| Đúng hostname được allowlist | `db` trên network Compose riêng | DNS/alias có thể bị thay nếu dùng network bên ngoài |
| Đúng database và role | `current_database() = qa_sandbox`, `current_user = qa_user` | Cùng tên có thể có ở một server khác |
| Marker tạo khi provision | `qa_identity.marker` khớp dự kiến | Marker copy được; nên dùng giá trị duy nhất cho job nếu rủi ro cao |
| Đúng server/daemon | Docker context/endpoint đã phê duyệt | Tên context có thể đổi; cần đối chiếu hạ tầng |
| Đúng quyền | Role test không có quyền tới production | Một role quyền rộng có thể vượt qua guard lỗi |
| Không có egress production | Network ACL hoặc runner tách biệt | `internal: true` một mình không ngăn mọi đường truy cập |

**Không dựa vào một biện pháp duy nhất.** Nếu một script có lỗi khiến guard không chạy, credential test **cũng không được có quyền sửa production**. Đây là lợi ích quan trọng của quyền tối thiểu và môi trường CI riêng.

### Test marker khác với dữ liệu seed nghiệp vụ

Marker không phải thứ được phép thay đổi bởi chức năng đang kiểm thử. Nếu một test tự `INSERT` marker vào bất kỳ database nào mà nó kết nối được **rồi mới kiểm tra marker**, guard sẽ vô dụng: nó có thể vừa ghi dấu vào DB thật. Marker phải được provision **trước** bằng quy trình tạo môi trường test đã kiểm soát, hoặc được đối chiếu với định danh hạ tầng đã tin cậy. Lab đặt marker trong init SQL của chính cluster test mới để diễn giải ý này.

## 7. Chặn truy cập đến API thật, email, thanh toán, queue và object storage

Không phải test nào cũng chỉ dùng PostgreSQL. Một test tích hợp có thể gọi webhook, gửi email, trừ tiền giả lập, tạo ticket hoặc xóa object storage. Các endpoint này thường được quyết định bởi environment:

```text
PAYMENT_API_URL
EMAIL_SMTP_HOST
WEBHOOK_BASE_URL
REDIS_URL
KAFKA_BOOTSTRAP_SERVERS
S3_BUCKET
AWS_PROFILE
KUBECONFIG
```

Khi test chạy trong container có network ra ngoài và vô tình nhận credential production, một request có thể gây side effect dù **database test hoàn toàn cô lập**.

Biện pháp:

1. **Fake/stub service:** thay payment/email bằng fake container trong Compose, theo dõi request gửi tới fake thay vì dịch vụ thật.
2. **Sandbox account do nhà cung cấp hỗ trợ:** dùng endpoint và credential được giới hạn ở sandbox; không dựa vào việc URL có chữ `sandbox` nếu quyền account vẫn bao trùm production.
3. **Network allowlist/deny egress:** chặn lưu lượng từ test runner tới địa chỉ thật ở cấp runner/cluster/firewall; tránh chỉ tin vào quy ước của source code.
4. **Credential scope:** test account không được phép truy cập resource production, ngay cả khi ai đó cấu hình sai URL.
5. **Assertion trước thao tác:** kiểm tra endpoint, tenant/account ID, bucket/queue namespace, marker dữ liệu trước request có side effect.
6. **Quan sát và audit:** ghi request ID, đích gọi và event category không chứa secret, đồng thời thiết lập cảnh báo nếu test identity xuất hiện ở môi trường thật.

Ví dụ, thay vì để `PAYMENT_API_URL` mặc định trỏ tới hệ thống thật khi biến rỗng, ứng dụng trong chế độ test nên **từ chối khởi động** nếu không có endpoint sandbox được chấp nhận. **Fail closed** tốt hơn việc ngầm fallback sang production.

### Tránh mount Docker socket và credential host vào test container

Không cấp `/var/run/docker.sock`, `~/.aws`, `~/.kube` hoặc SSH agent cho test runner nếu không bắt buộc. Socket Docker có thể trao quyền mạnh tới daemon; credential cloud/Kubernetes có thể vượt ra ngoài network Compose. Một container bị giới hạn bằng `internal: true` nhưng có Docker socket vẫn có thể yêu cầu daemon thực hiện các hành động khác nếu được phép. Cần kiểm soát khả năng này ở cấp runner thay vì chỉ chỉnh YAML.

## 8. Phân biệt kiểm thử có quyền ghi và kiểm thử chỉ đọc

Không phải kiểm thử nào cũng cần quyền tạo/xóa dữ liệu. Tách các cấp quyền:

| Loại test | Quyền được cấp | Môi trường phù hợp |
| --- | --- | --- |
| Unit test không truy cập network | Không cần Docker secrets hoặc DB quyền ghi | Test runner độc lập, không kết nối production |
| Smoke test read-only | Chỉ `SELECT`/HTTP GET an toàn theo hợp đồng | Môi trường test; nếu chạy gần production phải có phê duyệt rõ |
| Integration test ghi dữ liệu | DB/queue/storage test riêng, quyền ghi giới hạn | Project/daemon test và dữ liệu disposable |
| Migration test | Role quyền DDL trong **cluster test riêng** | Ephemeral DB với backup/fixtures kiểm soát |
| Destructive/chaos test | Quyền cao nhưng **chỉ trên môi trường disposable** | Sandbox cô lập và có người chịu trách nhiệm cleanup |

Một service `tests` có `profiles: [test]` không tự giảm SQL privileges; `profiles` chỉ quyết định **khi nào service được chọn chạy**. Tương tự, `depends_on` chỉ điều phối start/health, không cấp quyền hoặc xác minh đích database.

Với bài test ghi dữ liệu, nên giới hạn:

- Tên schema/table test, quyền DDL/DML cần thiết và database cụ thể.
- Thời hạn sống của credential, cơ chế rotate/revoke sau job.
- Số bản chạy đồng thời; tránh hai job tranh cùng một DB/queue hoặc cập nhật cùng key.
- Thao tác cleanup rõ ràng và có cách khôi phục khi test bị dừng giữa chừng.

Mục tiêu là kể cả khi một test case quên guard, credential và network vẫn khiến việc truy cập production **không thể hoặc khó xảy ra ở mức hạ tầng**, thay vì chỉ tin vào ý thức của người viết test.

## 9. CI: fail-closed preflight, test, thu bằng chứng và cleanup an toàn

Một pipeline có thể dùng thứ tự:

```text
CI job trên runner/daemon TEST riêng
   │
   ├─ Kiểm tra context/endpoint/daemon identity
   ├─ Kiểm tra quyền và nguồn biến/secrets
   ├─ Chọn project name duy nhất, chỉ nạp compose.test.yaml
   ├─ docker compose config --quiet
   ├─ Kiểm tra model: không có external prod network/volume/host mount
   ├─ docker compose up -d db
   ├─ docker compose run --rm -T smoke
   │       ├─ xác minh DB identity trước SQL write
   │       └─ assert business result sau write
   ├─ Thu logs/exit code nếu lỗi (không lộ credential)
   └─ Dọn CHỈ tài nguyên test job sở hữu
```

### Mẫu Bash có guard và trap

Ví dụ này giả định runner đã được phê duyệt là **Docker daemon riêng cho CI test**, các biến `EXPECTED_TEST_DOCKER_CONTEXT` và `TEST_JOB_ID` được cấp bởi hệ thống CI đáng tin cậy, cùng ba file lab đã chuẩn bị:

```bash
set -eu

: "${EXPECTED_TEST_DOCKER_CONTEXT:?missing approved context}"
: "${TEST_JOB_ID:?missing unique job id}"

if [ -n "${DOCKER_HOST:-}" ]; then
  echo "REFUSE: unexpected DOCKER_HOST" >&2
  exit 40
fi

if [ "$(docker context show)" != "$EXPECTED_TEST_DOCKER_CONTEXT" ]; then
  echo "REFUSE: wrong Docker context" >&2
  exit 41
fi

case "$TEST_JOB_ID" in
  ''|*[!a-zA-Z0-9_-]*)
    echo "REFUSE: invalid job id" >&2
    exit 42
    ;;
esac

project="qa-${TEST_JOB_ID}"
file="compose.test.yaml"

# Chỉ dùng file test; không nhận file/profile từ shell không đáng tin cậy.
unset COMPOSE_FILE COMPOSE_PROFILES COMPOSE_PROJECT_NAME

cleanup() {
  rc=$?
  trap - EXIT
  # Trên daemon test riêng, project này chỉ thuộc job hiện tại.
  docker compose -p "$project" -f "$file" ps -a || true
  docker compose -p "$project" -f "$file" logs --no-color --tail=60 db || true
  docker compose -p "$project" -f "$file" down --volumes --remove-orphans || true
  exit "$rc"
}
trap cleanup EXIT

docker compose -p "$project" -f "$file" config --quiet
docker compose -p "$project" -f "$file" up -d db
docker compose -p "$project" -f "$file" run --rm -T smoke
echo "PASS: isolated Compose CI smoke"
```

**Giới hạn quan trọng của đoạn script:**

- Nó minh họa **thứ tự bảo vệ**, không thay việc phê duyệt daemon/endpoint và review nội dung Compose file. Một tên context đúng nhưng bị trỏ sang endpoint production vẫn nguy hiểm.
- `unset COMPOSE_FILE ...` làm giảm nguy cơ môi trường shell vô tình chọn file/profile/project khác; các cờ `-f` và `-p` vẫn được truyền trực tiếp.
- `down --volumes --remove-orphans` trong `cleanup` **chỉ chấp nhận được vì giả định project name duy nhất, tài nguyên test do job sở hữu và daemon tách biệt**. Không sao chép nguyên cleanup này sang shared runner với dữ liệu production. Nếu không chứng minh được toàn bộ giả định, **bỏ bước xóa volume và yêu cầu can thiệp có kiểm soát**.
- Một số hệ CI chạy trap không đầy đủ khi job bị kill cưỡng bức; cần cơ chế TTL/garbage collection **có phạm vi theo label/job** do nền tảng test quản lý, không dùng `docker system prune` bừa bãi.
- Để không lộ dữ liệu nhạy cảm, log cần được redacted; `docker compose logs` có thể chứa thông tin do ứng dụng tự in.
- Script ở đây không triển khai allowlist endpoint mạng ở cấp firewall. Trong CI thật nên cấu hình bảo vệ đó độc lập với YAML của test.

### Vấn đề khi nhiều CI job chạy đồng thời

Nếu các job cùng dùng daemon, một `-p qa-test` cố định sẽ gây đụng container, volume và network. Mỗi job cần ID thực sự duy nhất. Tuy nhiên **project name khác không tách được host port cố định** như `127.0.0.1:8080:80`, cũng không tách một shared external volume, bind mount hoặc external API. Tránh publish host port khi không cần; dùng test client nằm trong cùng Compose network để kiểm tra nội bộ.

Nếu test cần kiểm chứng ingress HTTP qua gateway, có thể cho một one-off HTTP client tham gia network của gateway rồi gọi `http://gateway:80`; cách này không cần publish cổng ra host nhưng vẫn kiểm chứng luồng proxy → API → DB. Nếu yêu cầu kiểm thử chính xác host-port/TLS bên ngoài, dùng một môi trường test có địa chỉ và port được cấp riêng, không tận dụng port production.

## 10. Kiểm tra cấu hình Compose hiệu lực để bắt đường đi nguy hiểm

Trước khi cho một file test chạy, cần review:

| Trường/tính năng Compose | Rủi ro | Câu hỏi bắt buộc |
| --- | --- | --- |
| `-f` / `COMPOSE_FILE` | Ghép file production hoặc override khác | File thực dùng là những file nào, theo thứ tự nào? |
| `-p` / `COMPOSE_PROJECT_NAME` | Trỏ nhầm project đang chạy | Project cuối cùng có ID test duy nhất không? |
| `services.*.environment` | URL, token, tenant production bị kế thừa | Có biến nào trỏ ngoài allowlist test không? |
| `env_file` / `.env` | Nạp nhầm cấu hình production | File nguồn từ đâu, ai có thể sửa và giá trị cuối cùng ra sao? |
| `secrets` / `configs` | Mount dữ liệu thật vào container test | Các source có thuộc môi trường test và được cấp đúng service không? |
| `volumes` | Bind mount vào dữ liệu host, external volume cố định | Source, mount target và quyền ghi có an toàn không? |
| `networks` / `external` | Container test chung network với service thật | Mạng có phải do project test sở hữu, cần giới hạn egress không? |
| `network_mode: host` | Bỏ cơ chế network namespace riêng như mong muốn | Có lý do thật sự phải dùng host network không? |
| `ports` | Publish DB hoặc test tool ra host | Có port không cần thiết, bind address quá rộng hay collision không? |
| `depends_on` / `healthcheck` | Chỉ chứng minh ready, không chứng minh đúng target | Có assertion kiểm tra danh tính hệ thống trước write không? |
| `profiles` | Vô tình bật migration/debug tool có quyền mạnh | Test target cụ thể hay bật cả profile, ai được phép chạy? |
| `container_name` / resource `name` | Bỏ prefix project, dễ đụng tài nguyên | Có tên cố định hoặc trùng container/volume khác không? |

**Đừng dùng `docker compose config` như công cụ cho phép một file nguy hiểm chạy chỉ vì YAML hợp lệ.** Parser kiểm tra cấu trúc, không xác thực rằng `DATABASE_URL` đang trỏ tới máy test. Khi review file phức tạp, có thể kết hợp policy-as-code/OPA/CI rule để chặn `external: true`, `network_mode: host`, Docker socket, source bind mount nhạy cảm, privileged mode và endpoint ngoài allowlist.

Ngoài ra, một service có thể hard-code URL trong code ứng dụng, không xuất hiện trong Compose YAML. Vì vậy vẫn cần network egress policy, credential isolation và kiểm thử runtime để kiểm soát đường đi thật.

## 11. Dấu hiệu sự cố và cách xử lý khi nghi test đã chạm môi trường thật

| Dấu hiệu | Nguyên nhân có thể | Hành động an toàn |
| --- | --- | --- |
| Test trả dữ liệu giống production dù dùng project `qa-*` | `DATABASE_URL`/secret/external network dùng chung | Dừng các tác vụ ghi, kiểm tra endpoint và credential; không xóa dữ liệu để “làm sạch” |
| `docker compose down -v` báo xóa volume không mong muốn | Sai project/context hoặc tài nguyên thuộc job khác | Ngừng cleanup tự động, giữ log và đối chiếu volume/backup |
| CI smoke chạy được dù DB container test chưa khởi động | Client đang dùng endpoint khác hoặc test chỉ mock mà không biết | Kiểm tra `PGHOST`, actual DB identity và DNS của container |
| DB marker khác, script dừng trước SQL | Đúng hành vi fail-closed, có thể kết nối sai DB hoặc volume cũ | Điều tra `-p`, volume, init SQL và nguồn endpoint; không ghi thử để “sửa marker” |
| Job test email thật cho người dùng | SMTP endpoint hoặc token production được cấp | Dừng job, khóa credential/đích, thông báo đúng đội vận hành và kiểm tra audit |
| Payment giả lập gây giao dịch thật | Dùng live credential hoặc sai endpoint | Dừng ngay, kích hoạt incident response theo quy trình thanh toán, đối soát giao dịch |
| Test runner có thể đọc `/var/run/docker.sock` | Socket host/daemon được mount | Loại bỏ mount, thu hẹp quyền runner và rà soát các thao tác đã xảy ra |
| Bật profile `test` nhưng thấy container khác còn chạy | Container từ lượt cũ hoặc project trùng tên | Dùng `ps -a`/labels theo đúng daemon và project; không prune toàn cục |
| Job CI fail nhưng resource không được xóa | Trap không chạy do timeout/kill hoặc daemon lỗi | Dọn theo label/project test sau khi xác minh sở hữu, lưu log cần thiết |
| Job test làm queue/DB sản xuất tăng tải | Network/credential không bị giới hạn | Ngăn đường truy cập ở tầng hạ tầng, không chỉ sửa tên biến |

Nếu có bằng chứng khả tín rằng test **đã ghi vào dữ liệu thật**:

1. **Dừng ngay những công việc có thể tiếp tục ghi**, nhưng tránh chạy lệnh xóa/truncate/prune phản xạ.
2. Ghi lại **thời điểm, Docker context/daemon, Compose project, endpoint, role, request ID, job ID và lệnh đã chạy**; không phát tán secrets vào ticket.
3. Báo nhóm sở hữu hệ thống và làm theo quy trình incident response; kiểm tra audit/database logs và phạm vi ảnh hưởng.
4. Thu hồi hoặc rotate credential test nếu có quyền production; chặn egress/đích truy cập nguy hiểm.
5. Đánh giá dữ liệu bị thay, dùng backup/transaction log hoặc cơ chế đối soát phù hợp để khôi phục **có kiểm soát**.
6. Sau khi đã giữ bằng chứng, sửa nguyên nhân gốc bằng rào chắn hạ tầng, policy và test guard. Không coi việc đổi một tên file `compose.test.yaml` là đủ.

**Không tự chạy SQL rollback hay xóa bản ghi trên production khi chưa biết transaction nào đã phát sinh.** Một thao tác sửa vội có thể khiến mất dữ liệu nhiều hơn.

## 12. Quy trình review trước khi cho phép một test ghi dữ liệu

Một người review hoặc pipeline nên trả lời lần lượt:

1. **Đúng hệ thống chạy:** Docker endpoint có thuộc sandbox test và được xác nhận độc lập, không chỉ qua tên context?
2. **Đúng Compose model:** lệnh dùng đúng tập `-f` và đúng `-p` duy nhất cho job? Có file override từ môi trường shell không?
3. **Đúng tài nguyên lưu trữ:** volume, bind source và network có thuộc project test? Có `external: true`, tên cố định hoặc host mount nhạy cảm không?
4. **Đúng credential:** test không được cấp password/key/token production, kể cả credential có trong runner host hay secret manager?
5. **Đúng địa chỉ đích:** DB/API/queue/storage endpoint có allowlist được kiểm chứng và egress production bị chặn không?
6. **Đúng dữ liệu:** schema/DB chỉ dành cho test, đủ marker để phát hiện nhầm đích trước write?
7. **Đúng quyền:** account test bị giới hạn ở môi trường disposable, không có quyền thay production?
8. **Đúng assertion:** test fail khi sai DB role/identity hoặc kết quả nghiệp vụ; không nuốt mã lỗi?
9. **Đúng cleanup:** tài nguyên nào sẽ bị xóa, và chỉ job test sở hữu chúng? Có backup/artifact cần giữ?
10. **Đúng đối sách khi lỗi:** nếu phát hiện sai đích, pipeline dừng trước phép ghi, báo lỗi rõ và không tự “sửa” bằng xóa volume?

Nếu câu trả lời quan trọng chưa được chứng minh, **chưa chạy phép thử có side effect**.

### Một hợp đồng kiểm thử an toàn cần có

```text
TRƯỚC KHI GHI:
  expected Docker endpoint == actual approved test endpoint
  Compose project == unique qa-<job-id>
  mounted storage/network == test-owned resources
  DB host / account / database / marker == known test identity
  credentials cannot authorize production writes

SAU KHI GHI:
  SQL/API exit code == success
  observed business state == expected state
  no unexpected external side effect
  logs/audit are available without leaking secrets

KHI DỌN:
  target project == job-owned project
  target volumes == disposable test volumes
  preserve evidence before deletion if failed
```

## 13. Checklist và câu hỏi tự kiểm tra

- [ ] Biết project name riêng **không** tự cô lập external networks, external volumes, bind mounts hoặc endpoint cloud.
- [ ] Kiểm tra Docker context, endpoint và quyền truy cập daemon **trước** lệnh `up`/`run`/`down -v`.
- [ ] Truyền `-p` và `-f` tường minh; không dựa vào `COMPOSE_PROJECT_NAME`/`COMPOSE_FILE` từ môi trường không rõ nguồn.
- [ ] Mỗi CI job có project/volume/network độc lập, không dùng tên tài nguyên cố định trùng production.
- [ ] Không cấp Docker socket, SSH/cloud/Kubernetes credential thật cho test container nếu không có lý do được kiểm soát.
- [ ] Test database không publish cổng host không cần thiết; runtime network được giới hạn theo nguyên tắc tối thiểu.
- [ ] Hiểu `internal: true` **không phải** hàng rào egress tuyệt đối nếu còn đường truy cập khác.
- [ ] Không dùng `DATABASE_URL` từ `.env.production` hoặc bí mật production trong Compose file test.
- [ ] Test xác minh database/role/marker/endpoint **trước** câu SQL ghi dữ liệu.
- [ ] Dấu nhận diện test được provision trước, không do chính câu lệnh test tạo trên DB chưa xác minh.
- [ ] Credential test không có quyền ghi production, ngay cả khi code test có lỗi.
- [ ] Mỗi phép thử assert cả exit code lẫn trạng thái sau thao tác, không chỉ lệnh `up -d` thành công.
- [ ] Chỉ dùng `down --volumes` khi đã kiểm chứng project và volume **được phép xóa**.
- [ ] Có log/alert khi test identity gọi endpoint thật, không log nội dung secrets.
- [ ] Có cách dừng và xử lý sự cố khi nghi test đã gây side effect trên môi trường thật.

**Câu hỏi 1:** Hai job CI dùng `-p qa-1` và `-p qa-2` nhưng cùng khai báo `volumes.db.name: shared-prod-data`. Có chắc dữ liệu đã tách không? **Không.** Tên volume cố định bỏ đi lợi ích project prefix; phải kiểm tra tài nguyên thực và tránh chia sẻ với production.

**Câu hỏi 2:** Test runner nằm trên network `internal: true`. Liệu có thể khẳng định test không thể truy cập production trong mọi trường hợp không? **Không.** Container có thể có network khác, mount socket/credential; script trên runner host cũng có thể truy cập bên ngoài. Cần network ACL và tách quyền hạ tầng.

**Câu hỏi 3:** `docker compose config --quiet` thành công, vậy `DATABASE_URL` chắc chắn an toàn? **Không.** Lệnh này xác nhận cấu hình hợp lệ, không chứng thực đích network/database là sandbox.

**Câu hỏi 4:** Test dùng `PGHOST=db`, `PGDATABASE=qa_sandbox`. Vì sao vẫn nên kiểm tra `current_database()`, `current_user` và marker? **Vì DNS, project và dữ liệu có thể bị cấu hình nhầm**; xác minh trong database giảm nguy cơ viết vào đích sai.

**Câu hỏi 5:** Bạn định kiểm tra DB test bằng cách tạo bảng `qa_identity` rồi xem bảng có tồn tại không. Đây có phải pre-write guard tốt không? **Không.** Tạo marker đã là hành động ghi; có thể đã ghi vào production trước khi biết mình sai đích. Marker phải được chuẩn bị bởi quy trình provision test đáng tin cậy.

**Câu hỏi 6:** `docker compose run --rm smoke` thành công có nghĩa task không để lại dữ liệu không? **Không.** `--rm` chỉ xóa container one-off; các transaction ở DB và thay đổi trong named volume/external service vẫn còn.

**Câu hỏi 7:** Pipeline định chạy `down --volumes` sau test. Khi nào chấp nhận được? **Chỉ khi đã xác minh daemon/project đúng, volume thuộc job thử nghiệm disposable, không có tài nguyên production hoặc shared quan trọng, và đã giữ artifact/backup cần thiết.**

**Câu hỏi 8:** Test gửi nhầm email hoặc giao dịch thanh toán thật. Nên chạy cleanup để xóa dấu vết ngay không? **Không.** Dừng side effect, giữ log/audit, báo nhóm phụ trách và xử lý sự cố có kiểm soát. Xóa container/volume phản xạ có thể phá bằng chứng mà không đảo ngược giao dịch thật.

**Kết luận:** Muốn ngăn kiểm thử Docker Compose chạm nhầm dữ liệu hoặc dịch vụ của môi trường thật, phải **cô lập đồng thời daemon, project, network, volume, endpoint, credential và quyền ghi**. Cài đặt tên project `qa-*`, profile `test` hoặc healthcheck là hữu ích nhưng **không đủ**. Hãy kiểm tra danh tính database **trước thao tác ghi**, cấp quyền test không thể sửa production, giữ đường kết nối ra ngoài trong allowlist và chỉ dọn những tài nguyên mà job thật sự sở hữu. Khi những ranh giới này được thực thi và quan sát được, bài test tích hợp mới đáng tin cậy cả về kết quả lẫn độ an toàn vận hành.
