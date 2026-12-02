# Kiểm tra ứng dụng từ một bản dựng sạch và dữ liệu được quản lý rõ ràng

Một ứng dụng chạy ổn trên máy của lập trình viên nhưng thất bại trên máy CI. Sau khi điều tra, nhóm phát hiện bản build ở máy dev vô tình sử dụng thư mục `node_modules` có sẵn, file cấu hình `.env` không được khai báo, hoặc một file dữ liệu được tạo từ lần chạy trước và bị `COPY . .` đóng gói vào image. Trong trường hợp khác, ứng dụng triển khai được, nhưng mỗi lần `docker compose up --force-recreate` thì lịch sử người dùng “biến mất” vì nó được ghi vào **writable layer** của container thay vì volume đã quản lý.

Hai nhóm lỗi trên có điểm chung: **đầu vào tạo image và nơi lưu trạng thái runtime chưa được xác định đầy đủ**. Để container hóa ứng dụng đáng tin cậy, cần chứng minh cùng một bộ source và dependency được khai báo có thể tạo image trong môi trường không phụ thuộc artefact cũ; đồng thời mọi dữ liệu phải có đường dẫn, vòng đời, quyền sở hữu và phương án bảo vệ rõ ràng.

Bài thuộc chương **Container hóa ứng dụng** của module Docker. Bài kết nối Dockerfile, BuildKit, Compose, image, container, volume, mạng, resource limits, healthcheck và vận hành nhằm xây một quy trình kiểm chứng **clean build + managed data** có thể áp dụng cho môi trường phát triển, kiểm thử và phát hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **bản dựng sạch** (*clean build*) với container mới, cache được làm trống, volume mới và môi trường runtime được tạo lại.
2. Xác định **build inputs** gồm source, Dockerfile, build context, `.dockerignore`, base image, package lockfile, toolchain và cấu hình BuildKit.
3. Kiểm tra image không phụ thuộc file chưa được commit, cache hoặc secret vô tình có trên host.
4. Phân loại dữ liệu runtime thành **stateless**, **ephemeral**, **persistent** và **external state**; đặt đúng vào writable layer, tmpfs, volume, bind mount hoặc dịch vụ ngoài.
5. Viết hợp đồng cấu hình/đường dẫn dữ liệu rõ ràng và kiểm tra quyền ghi khi root filesystem ở chế độ read-only.
6. Dùng `docker compose config`, `docker compose build --no-cache --pull`, `docker compose up --wait`, `docker inspect` và các phép thử API để thu bằng chứng.
7. Thực hành một app Python HTTP lưu SQLite vào named volume, kiểm chứng dữ liệu **tồn tại qua recreate** nhưng **tách biệt với project/volume mới**.
8. Thiết kế checklist CI/release về tính tái lập, dữ liệu, sức khỏe, bảo mật và dọn tài nguyên mà không xóa nhầm thông tin nghiệp vụ.

## 1. Thế nào là “bản dựng sạch”?

Cụm từ *clean build* không phải một nút duy nhất trong Docker. Nó có thể được dùng ở nhiều mức độ:

| Mức kiểm tra | Bạn đã loại bỏ phụ thuộc nào? | Điều chưa được bảo đảm |
| --- | --- | --- |
| `docker compose up -d --build` | Yêu cầu build image trước khi chạy | Builder vẫn có thể tái dùng các cache hợp lệ |
| `docker compose build --no-cache` | Không tái dùng cache của các bước build theo cơ chế hỗ trợ | Base image có thể vẫn là bản local cũ; dữ liệu runtime chưa được xóa |
| `docker compose build --no-cache --pull` | Build không tái dùng instruction cache và thử lấy base image mới hơn | **Không đảm bảo byte-for-byte reproducibility**, không tạo volume mới |
| Build trên **CI runner mới** | Giảm ảnh hưởng từ filesystem và environment từng tồn tại trên runner trước | Network, registry/tag mutable, clock và các nguồn không pin vẫn có thể thay đổi |
| Build với base digest, lockfiles, toolchain được khóa | Kiểm soát đầu vào mạnh hơn | Build scripts không quyết định, timestamp, external API và platform vẫn có thể làm khác artifact |
| Kiểm tra runtime với **project và data volume mới** | Phát hiện cấu hình thiếu và giả định dữ liệu cũ | Không thay việc kiểm tra upgrade/migration trên dữ liệu đã tồn tại |

Vì vậy, câu “đã chạy `--no-cache` nên hệ thống hoàn toàn sạch” là **không chính xác**. `--no-cache` nói về cache trong **quá trình build**; nó không xóa named volumes, không reset database, không gỡ container đang chạy và không chứng minh image reproducible.

### Ba trục phải kiểm chứng độc lập

```mermaid
flowchart TD
    S["Source + Dockerfile + dependencies"] --> B["Clean build → Image"]
    B --> R["Runtime config + network + secrets"]
    R --> C["Container mới / healthcheck / smoke test"]
    D["Persistent/external state được quản lý"] --> C
    C --> T["Đạt hành vi nghiệp vụ?"]
    T --> P["Ghi nhận evidence: image, config, state, logs"]
```

Một kết quả tốt phải trả lời đồng thời:

- **Build:** image có thể được tạo lại từ đầu vào đã công bố không?
- **Runtime:** image khởi động được với cấu hình tường minh, không dựa vào tiến trình/file ngầm ở host không?
- **Data:** khi thay container hoặc image, dữ liệu cần giữ còn nguyên và dữ liệu cần tách biệt không bị dùng nhầm không?

## 2. Build context là nguồn đầu vào thực sự, không chỉ Dockerfile

Docker build nhận một **build context**. Với:

```bash
docker build -t demo-app:dev .
```

dấu chấm cuối biểu thị thư mục context. Các lệnh `COPY` và `ADD` (trong phạm vi hỗ trợ) truy cập nội dung context, không phải mọi file tùy ý trên máy.

Vấn đề xảy ra khi context chứa file ngoài ý định:

```text
project/
  Dockerfile
  src/
  tests/
  package-lock.json
  node_modules/         # có thể khác giữa máy dev và CI
  .env                  # có thể chứa credential
  local.db              # dữ liệu từ lần chạy cũ
  tmp/generated.bin     # artifact cũ
  .git/
```

Nếu Dockerfile ghi `COPY . /app` mà không có `.dockerignore` phù hợp, image có thể chứa cả dữ liệu không cần thiết, artefact của host hoặc file nhạy cảm.

### Dùng `.dockerignore` như hàng rào kiểm soát đầu vào

Ví dụ khái quát:

```dockerignore
.git
.env
.env.*
node_modules/
__pycache__/
*.pyc
*.db
*.sqlite3
data/
tmp/
dist/
build/
coverage/
*.log
```

Đây là **ví dụ**, không phải danh sách dùng nguyên xi cho mọi dự án. Có ứng dụng cần đưa `dist/` do pipeline tạo vào context; có dự án cần `.env.example` làm tài liệu. Vì thế nên xem Dockerfile và build contract trước khi loại trừ.

Mục tiêu của `.dockerignore`:

- Ngăn artefact local không kiểm soát ảnh hưởng build.
- Giảm lượng dữ liệu truyền cho builder và thời gian kiểm tra cache.
- Tránh `COPY` nhầm credential, database hoặc file log vào image.
- Giảm nguy cơ source/artefact khác nhau giữa developer và CI.

**Lưu ý:** `.dockerignore` là kiểm soát **build context**, không phải cơ chế bảo vệ secret duy nhất. Một secret đã bị commit hoặc được truyền qua build args/log vẫn có thể lộ. Không gửi secret vào `ARG` hay `COPY`; nếu build cần token, dùng BuildKit secret mounts theo chính sách.

## 3. Khóa dependency và nguồn gốc image

Một build muốn tái lập cần kiểm soát cả thứ Dockerfile tải về:

| Đầu vào | Rủi ro khi không khóa | Cách kiểm soát |
| --- | --- | --- |
| Base image `python:3.12-alpine` | Tag có thể trỏ tới bản patch khác ở thời điểm khác | Chọn digest đã xác minh trong phát hành cần reproducibility |
| npm/pip/Maven/Go dependencies | Phiên bản transitive thay đổi hoặc registry trả artifact khác | Lockfile/checksums, registry đáng tin, xác minh integrity |
| OS packages | Repository có bản mới hoặc package bị gỡ | Chính sách version snapshot, mirror/lock khi yêu cầu |
| Build args và env | Tạo output khác trên máy/CI | Danh sách đầu vào bắt buộc, ghi metadata phi nhạy cảm |
| Target platform | Native libraries và artifact khác `amd64/arm64` | Chỉ định platform cần xây/kiểm tra và kiểm chứng manifest |
| Build context và generated files | Artifact dev không được khai báo lọt vào image | `.dockerignore`, build từ checkout sạch |
| Toolchain/BuildKit | Frontend/build behavior, timestamp có thể khác | Ghi version, chọn builder/CI image phù hợp |

### `--pull` không làm tag biến thành bất biến

`docker compose build --pull --no-cache app` yêu cầu builder cố gắng lấy base image mới hơn và không dùng cache build cũ. Nếu tag base `python:3.12-alpine` thay đổi giữa hôm nay và tuần sau, hai bản build đều “sạch” nhưng **không nhất thiết giống nhau**.

Với release đòi kiểm soát cao:

```dockerfile
# Mẫu cú pháp, không phải digest có thể chạy nguyên xi.
FROM python:3.12-alpine@sha256:<DIGEST_DA_XAC_MINH>
```

Phải thay placeholder bằng **digest thực đã được xác minh** cho image/platform phù hợp. Bài lab bên dưới dùng tag để dễ thực hành; đừng nhầm sự tiện lợi đó với khóa chặt chuỗi cung ứng production.

### Cùng image chưa đủ chứng minh cùng kết quả

Kể cả image digest giống nhau, ứng dụng có thể hành xử khác vì:

- Environment variables hoặc secrets khác.
- Volume chứa schema/data khác.
- DNS, network policy, TLS CA, clock/timezone khác.
- Resource limits hoặc kernel/architecture khác.
- External services và feature flags có trạng thái khác.

Đó là lý do bài kiểm tra **runtime contract** phải đi kèm clean build.

## 4. Image bất biến và dữ liệu runtime là hai vòng đời

Trong mô hình Docker, image cung cấp phần mềm, dependency và cấu hình mặc định. Khi container chạy, nó có filesystem hợp nhất với một **writable layer**, và có thể gắn **volumes**, **bind mounts** hoặc **tmpfs**.

```mermaid
flowchart TB
    I["Image (code, dependencies, default config)"] --> C["Container root filesystem"]
    W["Writable layer: ghi tạm gắn với container"] --> C
    V["Named volume: dữ liệu bền vững"] --> M["/data mount trong container"]
    H["Bind mount: path trên daemon host"] --> M2["/workspace"]
    T["Tmpfs: dữ liệu tạm trong memory"] --> M3["/tmp"]
    E["Database/object storage bên ngoài"] --> A["Application process"]
    C --> A
    M --> A
    M2 --> A
    M3 --> A
```

| Dữ liệu | Nơi lưu hợp lý | Vòng đời cần nhớ |
| --- | --- | --- |
| Source/binary và thư viện runtime | **Image** | Tạo version mới khi build; không sửa image khi chạy |
| Cấu hình phi nhạy cảm theo môi trường | Compose `environment` hoặc config được quản lý | Thay cấu hình có thể cần recreate container |
| Token, password, private key | Secret manager / secrets mount phù hợp | Có rotation/revocation, không commit vào image |
| Database files cần giữ | Named volume / storage backend chuyên dụng | **Không tự xóa khi container bị recreate** |
| Upload của người dùng | Volume, object storage hoặc hệ thống lưu trữ phù hợp | Cần quota, backup, retention và quyền truy cập |
| Cache có thể dựng lại | Volume riêng hoặc tmpfs/writable layer theo mục tiêu | Có thể xóa được nếu app chấp nhận cold cache |
| File tạm thuần túy | `/tmp` trên tmpfs hoặc writable layer được kiểm soát | Không được coi là dữ liệu bền vững |
| Log ứng dụng | Stdout/stderr hoặc log collector/volume được quản lý | Có rotation/retention; không ghi vô hạn vào layer |
| DB schema/data migration | Công cụ migration + storage bền vững | Có phiên bản, backup, kế hoạch rollback |
| Build cache | BuildKit/CI cache, không phải dữ liệu runtime | Có thể dọn theo policy, có ảnh hưởng build performance |

**Quy tắc quan trọng:** việc file xuất hiện trong container tại `/data/file.db` không chứng minh nó nằm trong volume. Bạn phải kiểm tra mount thật ở path đó bằng `docker inspect .Mounts` hoặc `docker compose config`.

### Tại sao không ghi database vào writable layer?

- Khi container bị xóa hoặc recreate, writable layer của container cũ mất.
- Việc sửa file có sẵn ở image layer có thể tạo **copy-up**, tăng dung lượng.
- Backup/migration khó xác định phạm vi dữ liệu cần bảo vệ.
- Không có hợp đồng rõ về data ownership và retention.

Đừng biến volume thành nơi “lưu mọi thứ”. Volume vẫn cần backup, quota, quyền, kiểm soát đồng thời và quy tắc xóa dữ liệu rõ ràng.

## 5. Định nghĩa “dữ liệu được quản lý rõ ràng”

Một data contract tối thiểu nên mô tả:

| Thuộc tính | Câu hỏi phải trả lời |
| --- | --- |
| **Owner** | Team/service nào được phép ghi hoặc xóa dữ liệu? |
| **Path** | Ứng dụng ghi vào `/data`, `/var/lib/...` hay external endpoint nào? |
| **Type** | Named volume, bind mount, tmpfs, remote DB hay object storage? |
| **Scope** | Dữ liệu thuộc project, environment hoặc tenant nào? |
| **Lifecycle** | Khi restart/recreate/down có còn không? Xóa khi nào? |
| **UID/GID, ACL** | Process chạy user nào, path có quyền ghi phù hợp không? |
| **Schema/version** | Cách phát hiện và migrate dữ liệu từ release cũ? |
| **Consistency** | Một writer hay nhiều writers? Có transaction/lock phù hợp không? |
| **Backup/restore** | Bản sao ở đâu, tạo nhất quán và thử khôi phục ra sao? |
| **Retention/quota** | Dữ liệu/log/cache lớn đến mức nào thì cảnh báo/dọn? |
| **Security** | Mã hóa, quyền truy cập, secrets và audit thế nào? |
| **Observability** | Cách đo dung lượng, error, latency, readiness, failover? |

### Ví dụ hợp đồng cho một API

```text
SERVICE: counter-api
CODE:    chỉ đọc trong image, khởi chạy từ /app
DATA:    SQLite tại /data/app.sqlite3, named volume "app_data"
TEMP:    /tmp, tmpfs, không bền vững
LOG:     stdout/stderr, Docker logging driver có rotation
CONFIG: DATA_DIR=/data, PORT=8000, không lưu secret trong image
TRAFFIC: HTTP 8000 trong container, publish loopback host 18090 cho lab
BACKUP:  copy nhất quán ra vị trí khác volume, kiểm tra restore
RECREATE: image/container có thể thay, data vẫn còn nếu giữ đúng volume
DELETE:  chỉ xóa volume khi có xác nhận đúng project và dữ liệu không cần giữ
```

Một hợp đồng như vậy giúp các thao tác `docker compose up --build`, `up --force-recreate` và `down` có hậu quả dự đoán được.

## 6. Kiểm tra lệnh build: cách nào thực sự “sạch” hơn?

Với một service Compose có `build:`:

```bash
# Chuẩn hóa/kiểm tra model mà chưa tạo containers.
docker compose config

# Dựng lại; BuildKit có thể dùng các cache hợp lệ.
docker compose build app

# Bỏ instruction cache, yêu cầu kiểm tra base image mới.
docker compose build --no-cache --pull app

# Khởi động từ image đã build, chờ running/healthy khi Compose hỗ trợ.
docker compose up -d --no-build --wait app
```

Điểm cần đọc đúng:

- `build` **không tự chạy** ứng dụng; nó tạo image.
- `--no-cache` **không xóa** dữ liệu volume của lần chạy trước.
- `--pull` có thể cần truy cập registry; lỗi mạng/proxy/CA phải được xử lý riêng.
- `up --no-build` dùng image có sẵn và khởi động container; khi được dùng cùng `--wait`, nó chờ theo trạng thái running/healthy **tùy healthcheck**.
- `up -d --build` là cách tiện cho development, nhưng không phải bài kiểm chứng “không cache” chặt nhất.
- Khi cần isolation mạnh hơn, dùng CI runner/builder mới hoặc Buildx builder riêng, nhưng phải quản lý build cache và image store đúng phạm vi.

### Clean build không có nghĩa dọn sạch Docker host

Tránh chạy các lệnh như:

```text
docker system prune --all --volumes
docker volume prune
docker builder prune --all
```

chỉ để “làm sạch” một bài test. Chúng có thể tác động đến image, cache hoặc volume **của project khác**, làm mất dữ liệu hoặc phá khả năng rollback. Với test, ưu tiên **project name riêng**, **image tag riêng** và **volume riêng**; chỉ dọn đúng đối tượng do test tạo.

### Đọc rõ metadata của image

```bash
docker image inspect IMAGE_NAME \
  --format 'id={{.Id}} created={{.Created}} os={{.Os}} arch={{.Architecture}}'

docker history IMAGE_NAME
docker system df -v
```

`docker history` giúp xem các layer/build commands, nhưng không thay việc quét vulnerability, bí mật bị nhúng vào layer hoặc kiểm chứng provenance. Không đăng metadata chứa thông tin nhạy cảm lên hệ thống công khai.

## 7. Một bài test tốt kiểm tra cả đường “không có dữ liệu”

Ứng dụng stateful thường gặp hai tình huống khác nhau:

1. **Fresh install:** volume trống, ứng dụng khởi tạo schema/data tối thiểu hoặc báo rõ yêu cầu migration.
2. **Upgrade/recreate:** volume đã chứa dữ liệu và ứng dụng phải đọc/migrate đúng, **không reset** dữ liệu.

Nếu chỉ test với một volume đã có trên máy dev, bạn dễ bỏ sót lỗi khởi tạo ban đầu. Nếu chỉ test với volume mới, bạn dễ bỏ sót lỗi migration, ownership và backward compatibility.

### Ma trận kiểm thử

| Kịch bản | Build image mới? | Volume | Điều phải chứng minh |
| --- | --- | --- | --- |
| Fresh build + fresh data | Có, từ context sạch | Mới, rỗng | App bootstrap thành công không phụ thuộc dữ liệu local |
| Fresh build + dữ liệu cũ | Có | Giữ đúng volume của release trước | App không tự xóa state; schema tương thích hoặc migrate an toàn |
| Recreate container, giữ data | Không bắt buộc | Giữ volume | Container ID thay, dữ liệu vẫn còn |
| Restart container | Không | Giữ volume | State không bị reset do process restart |
| Read-only rootfs | Không | Volume ghi đúng path | App không vô tình ghi vào `/app`, `/etc` hoặc cache không được khai báo |
| Không có volume bắt buộc | Không | Bị thiếu | App fail rõ ràng thay vì âm thầm lưu dữ liệu vào layer |
| Data path read-only / permission denied | Không | Không ghi được | App báo lỗi, không khởi tạo state sai nơi |
| Data schema không tương thích | Có thể | Dữ liệu từ phiên bản cũ | Migration được điều phối và backup/rollback phù hợp |
| DNS/DB dependency chưa sẵn | Không | Tùy hệ thống | Readiness phản ánh khả năng phục vụ; retry/timeout rõ |
| Cleanup project | Không | Xóa/giữ theo policy | Không đụng nhầm dữ liệu của môi trường khác |

**Đừng hiểu “tạo lại container thành công” là “ứng dụng hoạt động đúng”.** Cần healthcheck, smoke test qua giao thức thật và bằng chứng dữ liệu trước/sau.

## 8. Bài lab: ứng dụng Python HTTP có trạng thái trong SQLite

Bài lab này xây một ứng dụng nhỏ có:

- `GET /ready`: kiểm tra DB có thể đọc dữ liệu cần thiết.
- `GET /count`: trả bộ đếm lưu trong SQLite.
- `POST /increment`: tăng bộ đếm trong giao dịch DB.
- Image chỉ chứa mã nguồn và Python standard library.
- **Root filesystem read-only**; tất cả dữ liệu cần ghi nằm ở `/data` (named volume) hoặc `/tmp` (tmpfs).
- Compose publish cổng HTTP **chỉ lên loopback host** để kiểm tra, không mở dịch vụ demo ra mọi interface.

Mục tiêu là **kiểm chứng hợp đồng build và data**, không tạo ứng dụng production. Demo không có authentication và mặc định chạy bằng user của base image; production phải thêm non-root user, quyền volume, TLS/auth, resource limits và chính sách dữ liệu phù hợp.

### Yêu cầu và phạm vi an toàn

- Docker Engine hoặc Docker Desktop với Linux containers, Docker Compose V2.
- Kết nối tới registry để pull `python:3.12-alpine` nếu image chưa có.
- Quyền tạo container/volume cho project lab.
- Host port `18090` chưa được dùng.
- Một thư mục thực hành **mới và trống**; không dùng thư mục chứa database, secret hoặc dữ liệu nghiệp vụ.
- Không có project khác mang tên `clean-data-validation-lab` trên **daemon đang chọn**. Nếu trùng, thay top-level `name` trong Compose rồi dùng tên mới thống nhất.

Bài lab **không** cần dừng Docker daemon, chạy container `--privileged`, mount Docker socket hay xóa images/volumes ngoài phạm vi test.

## 9. Tạo file `app.py`: trạng thái luôn ở một data path được khai báo

Trong thư mục lab, tạo `app.py`:

```python
import json
import os
import sqlite3
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
DB_PATH = DATA_DIR / "app.sqlite3"
PORT = int(os.getenv("PORT", "8000"))


@contextmanager
def connect():
    db = sqlite3.connect(DB_PATH, timeout=3)
    try:
        with db:
            yield db
    finally:
        db.close()


def bootstrap():
    if not DATA_DIR.is_dir():
        raise RuntimeError(f"Missing data directory: {DATA_DIR}")
    with connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS counter "
            "(id INTEGER PRIMARY KEY, value INTEGER NOT NULL)"
        )
        db.execute(
            "INSERT OR IGNORE INTO counter(id, value) VALUES(1, 0)"
        )


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            if self.path == "/ready":
                with connect() as db:
                    db.execute("SELECT value FROM counter WHERE id=1").fetchone()
                self.reply(200, {"ready": True})
            elif self.path == "/count":
                with connect() as db:
                    value = db.execute(
                        "SELECT value FROM counter WHERE id=1"
                    ).fetchone()[0]
                self.reply(200, {"count": value})
            else:
                self.reply(404, {"error": "not found"})
        except sqlite3.Error:
            self.reply(503, {"ready": False, "error": "storage unavailable"})

    def do_POST(self):
        if self.path != "/increment":
            self.reply(404, {"error": "not found"})
            return
        try:
            with connect() as db:
                db.execute(
                    "UPDATE counter SET value=value+1 WHERE id=1"
                )
                value = db.execute(
                    "SELECT value FROM counter WHERE id=1"
                ).fetchone()[0]
            self.reply(200, {"count": value})
        except sqlite3.Error:
            self.reply(503, {"error": "storage unavailable"})


if __name__ == "__main__":
    bootstrap()
    print(f"DB path: {DB_PATH}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
```

### Ý nghĩa đối với data contract

- `DB_PATH` nằm trong `DATA_DIR`, mặc định `/data/app.sqlite3`.
- `bootstrap()` tạo bảng và row ban đầu **nếu chưa có**, không thực thi `DROP TABLE` hay đặt lại giá trị khi khởi động.
- `/ready` đọc DB; nếu SQLite không thể truy cập thì trả HTTP 503 để healthcheck phát hiện.
- `/increment` ghi dữ liệu vào giao dịch của SQLite và trả bộ đếm sau khi update.
- Tất cả thao tác dùng một file dưới `/data`; ta có thể xác nhận Compose đã mount path này.
- Không có đường ghi ngầm vào repository hoặc filesystem của máy phát triển.

**Giới hạn có chủ ý:** demo SQLite này dành cho **một service instance** trong lab, không phải kiến trúc nhiều writers trên nhiều hosts. `CREATE TABLE IF NOT EXISTS` là bootstrap tối giản, **không phải framework migration** đầy đủ khi schema thay đổi. Với dữ liệu nghiệp vụ, phải xây migration/versioning và backup/restore riêng.

### Vì sao handler không tự trả full exception?

Khi không truy cập được DB, response chỉ trả lỗi tổng quát. Stack trace và thông tin đường dẫn nội bộ không nên được gửi trực tiếp cho client. Khi điều tra cần log có kiểm soát và không in secrets; lab ưu tiên minh họa data lifecycle.

## 10. Tạo Dockerfile và `.dockerignore`

### Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

RUN mkdir -p /data

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV DATA_DIR=/data
ENV PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=5s --timeout=3s --start-period=15s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).read()"]

CMD ["python", "/app/app.py"]
```

Cơ chế:

- `COPY app.py`: chỉ đưa file nguồn cần thiết, không dùng `COPY . .` rộng khi không cần.
- `RUN mkdir -p /data`: tạo mount target rõ ràng trong image.
- `PYTHONDONTWRITEBYTECODE=1`: tránh Python tạo `__pycache__` ở đường dẫn code trong rootfs read-only.
- `PYTHONUNBUFFERED=1`: log của app tới stdout/stderr không bị giữ quá lâu trong buffer.
- `HEALTHCHECK`: dùng Python standard library, không cần cài `curl`.
- `CMD`: process chính chạy server. Khi shutdown/recreate, cần kiểm tra signal handling và dữ liệu đã commit theo ngữ nghĩa SQLite.

**Lưu ý phiên bản/base:** `python:3.12-alpine` là tag thuận tiện cho bài lab; trong release production nên cố định digest phù hợp và kiểm tra SBOM/vulnerability theo policy.

### `.dockerignore`

```dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.sqlite3
*.sqlite3-*
*.db
data/
tmp/
*.log
app-backup.sqlite3
```

Bài lab không yêu cầu các artefact trên. Nếu bạn thêm test outputs hoặc file backup vào thư mục, `.dockerignore` hạn chế việc chúng bị gửi vào build context.

### Vì sao Dockerfile không ghi dữ liệu runtime vào image?

Không có `RUN python app.py` trong Dockerfile. Việc chạy server hoặc bootstrap DB **trong lúc build** sẽ tạo state lúc build, không phải state có lifecycle/owner rõ ràng khi container được triển khai.

Image nên mang **code và công cụ khởi tạo**, còn dữ liệu thực phải được quản lý ở runtime path đã khai báo.

## 11. Tạo Compose: data volume và root filesystem rõ ràng

Tạo `compose.yaml` trong cùng thư mục:

```yaml
name: clean-data-validation-lab

services:
  app:
    image: clean-data-validation-lab:dev
    build:
      context: .
      dockerfile: Dockerfile
    environment:
      DATA_DIR: /data
      PORT: "8000"
    ports:
      - "127.0.0.1:18090:8000"
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - app_data:/data
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "2"

volumes:
  app_data:
```

**Phân tích từng lớp:**

| Cấu hình | Mục đích | Điều cần nhớ |
| --- | --- | --- |
| `name: clean-data-validation-lab` | Tách project lab và volume theo tên project | Phải xác nhận không trùng project có sẵn |
| `build.context: .` | Build từ thư mục chứa ba file | `.dockerignore` quyết định file nào vào context |
| `image: clean-data-validation-lab:dev` | Đặt tag cho image local của lab | Không dùng làm định danh release production bất biến |
| `DATA_DIR=/data` | Hợp đồng đường dẫn ứng dụng | App và mount phải trùng path |
| `127.0.0.1:18090:8000` | Publish trên loopback của daemon host | Remote context có ý nghĩa khác local CLI |
| `read_only: true` | Root filesystem không được ghi qua đường thông thường | **Không** biến volume `/data` thành read-only |
| `tmpfs: /tmp` | Cho file tạm không bền vững | Cần xét memory limit nếu ứng dụng ghi nhiều |
| `app_data:/data` | Named volume chứa SQLite | Tồn tại qua recreate/down thông thường |
| `logging.driver: local` | Driver log cục bộ có rotation | Không kiểm soát dung lượng dữ liệu ở volume |

Compose tạo tên volume theo project ở các trường hợp mặc định; **không hardcode tên thật khi kiểm tra hoặc dọn**. Dùng `docker volume ls`, `docker volume inspect` và metadata Compose để xác nhận.

### Vì sao lab chưa đặt `user:`?

Image Python mẫu không đặt non-root user, giúp lab hoạt động trên nhiều Docker Engines mà không cần thay quyền volume ban đầu. Đây **không phải** khuyến nghị cho production. Khi harden, tạo UID/GID không đặc quyền, bảo đảm quyền ghi trên volume/backing filesystem, sau đó chạy lại phép thử fresh-volume và recreate với user đó. Đổi `user` mà chưa giải quyết ownership thường dẫn đến `Permission denied`.

## 12. Kiểm tra từ model trước khi chạm runtime

Đứng tại thư mục lab:

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
docker compose ps --all
```

Bạn cần thấy service `app` có image, build context, volume, read-only rootfs, tmpfs và cổng đúng như mô tả.

Nếu project `clean-data-validation-lab` đã có container hoặc volume từ công việc khác, **không xóa chúng**; hãy đổi tên project trong file và kiểm tra lại.

### Những điều `docker compose config` chưa chứng minh

`docker compose config` chỉ resolve/validate **mô hình cấu hình**. Nó không chứng minh:

- Base image có thể pull.
- Dockerfile có build được hay không.
- Container runtime có quyền ghi vào `/data`.
- Host port 18090 đang rảnh.
- Endpoint `/ready` có thực sự trả 200.
- Named volume chứa đúng dữ liệu mong muốn.
- Nhu cầu của ứng dụng đối với OS/library khác đã được đáp ứng.

Vì vậy `config` là **cổng kiểm tra đầu tiên**, không phải bằng chứng cuối.

## 13. Build sạch và chạy smoke test

### Bước 1 – Build không dùng instruction cache

```bash
docker compose build --no-cache --pull app
```

Nếu lệnh thất bại vì base image/registry, hãy kiểm tra network, proxy, DNS, CA và Docker context. Không tự bỏ qua bằng cách dùng image “cũ tạm được” rồi tuyên bố clean build pass.

**Đầu ra cần ghi nhận:** image/tag, Dockerfile, context, base version/digest đã dùng, phiên bản Engine/Compose/BuildKit và exit code. Không cần lưu secret hoặc toàn bộ log có dữ liệu nhạy cảm.

### Bước 2 – Chạy container từ image đã build

```bash
docker compose up -d --no-build --wait app
docker compose ps
docker compose logs --tail 30 app
```

`--wait` được Docker Compose V2 hỗ trợ ở các phiên bản phù hợp; nó chờ trạng thái running hoặc healthy theo healthcheck được khai báo, **không** thay thế mọi smoke test nghiệp vụ. Nếu bản Compose cũ không hỗ trợ, có thể dùng `up -d` rồi quan sát `docker inspect .State.Health` và thử endpoint có retry giới hạn.

### Bước 3 – Kiểm tra HTTP từ host

Trên Linux/macOS/WSL với `curl`:

```bash
curl -fsS http://127.0.0.1:18090/ready
curl -fsS http://127.0.0.1:18090/count
curl -fsS -X POST http://127.0.0.1:18090/increment
curl -fsS http://127.0.0.1:18090/count
```

Trên PowerShell Windows, dùng `curl.exe` nếu `curl` được alias thành cmdlet có cú pháp khác:

```powershell
curl.exe -fsS http://127.0.0.1:18090/ready
curl.exe -fsS http://127.0.0.1:18090/count
curl.exe -fsS -X POST http://127.0.0.1:18090/increment
curl.exe -fsS http://127.0.0.1:18090/count
```

Với **volume mới** và chưa có dữ liệu, kết quả điển hình:

```json
{"ready": true}
{"count": 0}
{"count": 1}
{"count": 1}
```

Đây là **bốn phản hồi liên tiếp**, không phải một JSON document duy nhất. Nếu volume đã được dùng từ trước, bộ đếm có thể không bắt đầu từ 0. Hãy xác nhận project/volume, **không xóa dữ liệu** để ép kết quả khớp ví dụ.

### Bước 4 – Kiểm tra HTTP từ trong container

```bash
docker compose exec app python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/count", timeout=2).read().decode())'
```

Điều này phân biệt lỗi **ứng dụng nội bộ** với lỗi host port publishing. Nếu endpoint nội bộ hoạt động mà `127.0.0.1:18090` trên host không vào được, kiểm tra cổng, Docker context và firewall/host networking.

**Không dùng `localhost:18090` bên trong container để gọi container port.** `18090` là port publish phía host; trong container ứng dụng đang lắng nghe `8000`.

## 14. Chứng minh SQLite thực sự nằm trong volume

Kiểm tra metadata:

```bash
docker compose ps -q app

docker inspect "$(docker compose ps -q app)" \
  --format '{{json .Mounts}}'

docker inspect "$(docker compose ps -q app)" \
  --format 'read_only={{.HostConfig.ReadonlyRootfs}}'
```

Hai lệnh có cú pháp command substitution ở Bash/WSL; trên PowerShell, lấy container ID vào biến rồi gọi `docker inspect` theo cú pháp PowerShell.

Trong `.Mounts`, cần tìm entry có:

```text
Type = volume
Destination = /data
RW = true
```

Dữ liệu file thực:

```bash
docker compose exec app python -c \
  'from pathlib import Path; p=Path("/data/app.sqlite3"); print("exists=",p.exists(),"bytes=",p.stat().st_size)'
```

Nếu `.Mounts` không chứa volume tại `/data`, hãy dừng kiểm thử rồi sửa Compose; **không tiến hành recreate khi chưa xác định data path**, vì file có thể nằm trong writable layer.

### Cách quan sát dung lượng

```bash
docker system df -v
docker volume ls
docker compose ps
```

`docker system df -v` không phải công cụ thống kê mọi byte của bind mounts, external storage và Docker logs trên mọi driver. Volume dùng bao nhiêu đĩa phải đối chiếu backend/filesystem thực tế; không suy từ image size.

### Những phép đo không thể thay thế nhau

- `docker ps --size`: phản ánh writable layer theo cách Engine báo cáo; không cộng đầy đủ dữ liệu volume.
- `docker volume inspect`: cho metadata/đường mount, không luôn trả total byte usage.
- `docker logs`: ghi stdout/stderr, không phải tự động lưu nội dung DB.
- `docker compose config`: nêu mount **dự kiến**; `docker inspect` nêu mount **thực tế** của container.

Muốn có bằng chứng, ghi lại cả **cấu hình dự kiến** và **trạng thái runtime**.

## 15. Recreate container nhưng giữ dữ liệu: phép thử quyết định

Sau khi đã tăng bộ đếm ít nhất một lần, ghi nhận giá trị qua `GET /count` rồi lấy container ID hiện tại.

### Trong Bash/WSL

```bash
BEFORE=$(docker compose ps -q app)
printf 'before=%s\n' "$BEFORE"

docker compose up -d --no-build --force-recreate --wait app

AFTER=$(docker compose ps -q app)
printf 'after=%s\n' "$AFTER"

test "$BEFORE" != "$AFTER" && echo "CONTAINER_RECREATED"
curl -fsS http://127.0.0.1:18090/count
```

Kết quả mong đợi:

- `CONTAINER_RECREATED` được in ra vì service container được tạo mới.
- HTTP `/count` trả giá trị **không bị reset** (ít nhất là 1 nếu trước đó tăng một lần).
- Named volume `app_data` vẫn được gắn tại `/data`.

Nếu ID thay nhưng data bị reset, các khả năng là:

1. `/data` không còn gắn đúng named volume.
2. Project name hoặc volume name đã thay đổi.
3. Cấu hình `DATA_DIR` trỏ sang đường dẫn khác.
4. Code bootstrap đang reset dữ liệu hoặc migration thực hiện sai.
5. Một quy trình ngoài đã xóa/đổi nội dung volume.

Đừng khắc phục bằng cách cố giữ container cũ vĩnh viễn; hãy sửa **hợp đồng data path và lifecycle**.

### Vì sao phải dùng `--force-recreate` trong lab?

Nếu không có thay đổi cấu hình/image, `docker compose up -d` có thể giữ nguyên container cũ. Để **chứng minh** data sống qua container replacement, cần thấy container ID thực sự đổi.

Trong vận hành production, **không nên force-recreate không có lý do**: nó có thể gây gián đoạn, làm mất dữ liệu chỉ nằm trong writable layer và ngắt kết nối đang tồn tại.

### Đừng nhầm recreate với restart

`docker compose restart app` chỉ restart **container hiện có** và thường giữ container ID. Kết quả “sau restart DB vẫn còn” là cần thiết nhưng **chưa đủ** để chứng minh data nằm ngoài writable layer. Thử **recreate** mới kiểm tra ranh giới vòng đời mạnh hơn.

## 16. Stop/down rồi chạy lại: kiểm tra vòng đời volume

Sau bài kiểm tra recreate, dừng project:

```bash
docker compose down
```

Lệnh `down` thông thường xóa service container/network theo project nhưng **không xóa named volume** khi không kèm `-v`. Ở thời điểm này, ứng dụng không chạy; SQLite vẫn nằm trong volume do Docker quản lý.

Chạy lại từ image đã có:

```bash
docker compose up -d --no-build --wait app
curl -fsS http://127.0.0.1:18090/count
```

Giá trị phải giữ như trước, giả sử vẫn là cùng project và volume.

### `down -v` khác `down`

```text
docker compose down       -> dừng/xóa container; named volume thông thường vẫn giữ
docker compose down -v    -> CÓ THỂ XÓA named/anonymous volumes thuộc phạm vi Compose
```

Trong production, `down -v` là thao tác **có thể phá dữ liệu**, không phải “reset ứng dụng cho sạch” vô hại.

**Dừng container không phải backup.** Dữ liệu ở named volume có thể sống qua recreate nhưng vẫn mất khi ổ đĩa hoặc host hỏng, volume bị xóa hoặc dữ liệu bị ghi sai.

## 17. Kiểm chứng fresh data mà không xóa volume đang cần giữ

Sau khi đã thử vòng đời của volume cũ, bạn còn cần kiểm tra hệ thống **khởi tạo được từ volume hoàn toàn mới**.

Cách an toàn là chạy cùng file Compose dưới **project name khác** để Compose tạo volume mới, thay vì xóa volume cũ đang chứa dữ liệu.

### Thao tác với một project kiểm thử riêng

Trước hết, **dừng project chính** để giải phóng host port 18090, nhưng **không xóa volume**:

```bash
docker compose down
```

Tạo project tạm riêng:

```bash
docker compose -p clean-data-fresh-test up -d --no-build --wait app

curl -fsS http://127.0.0.1:18090/count
```

Với project name mới chưa từng dùng, volume mới cần cho kết quả:

```json
{"count": 0}
```

**Điều kiện quan trọng:** phải chắc rằng `clean-data-fresh-test` là tên project chỉ dành cho lab và chưa có volume/project khác trên daemon. `-p` có ưu tiên chọn project name so với `name` trong file, nên tạo nhóm containers và volume riêng.

Khi đã xác nhận volume của **project test tạm** không có dữ liệu cần giữ, có thể dọn project tạm cùng volume của nó:

```bash
# XÓA DỮ LIỆU của project test tạm; chỉ chạy khi đã xác minh.
docker compose -p clean-data-fresh-test down -v
```

Đây là ví dụ **cleanup có phạm vi rõ ràng**, không phải khuyến nghị xóa volume production.

Khởi chạy lại project lab chính:

```bash
docker compose up -d --no-build --wait app
curl -fsS http://127.0.0.1:18090/count
```

Kết quả kỳ vọng: project chính vẫn đọc được giá trị đã tăng trước đó, trong khi project fresh test bắt đầu từ 0. Như vậy bạn chứng minh **dữ liệu được cô lập theo project/volume**, không dựa vào container/image.

### Nếu dữ liệu test mới không bắt đầu từ 0?

Đừng xóa vội. Hãy xem `docker compose -p clean-data-fresh-test ps --all`, `docker volume ls` và `docker inspect .Mounts` để xác định project/volume có thực sự mới không. Trường hợp một `volumes: ... name:` được đặt tường minh hoặc dùng `external: true` có thể khiến nhiều projects cùng tham chiếu một volume.

## 18. Backup, restore và schema migration không được đánh đồng với volume

Các phép thử trên chứng minh data **tồn tại qua vòng đời container**, chứ **chưa chứng minh backup có thể phục hồi**.

### Backup SQLite nhất quán trong lab

Đối với SQLite đang chạy, **không nên coi việc copy trực tiếp file DB đang ghi là một bản sao nhất quán**. Hãy dùng SQLite backup API, hoặc dừng writer theo quy trình có kiểm soát, và lưu bản backup ở nơi khác với volume.

Ví dụ tạo snapshot nhất quán vào `/tmp` của container (tmpfs của bài lab):

```bash
docker compose exec -T app python -c '
import sqlite3
source = sqlite3.connect("/data/app.sqlite3")
target = sqlite3.connect("/tmp/app-backup.sqlite3")
source.backup(target)
target.close()
source.close()
print("snapshot created")
'
```

Sau đó trên Bash/WSL, copy snapshot ra **thư mục host đã được bảo vệ**:

```bash
ID=$(docker compose ps -q app)
docker cp "$ID":/tmp/app-backup.sqlite3 ./app-backup.sqlite3
```

Các lệnh này chỉ là demo cho DB rất nhỏ; `/tmp` là tmpfs, vì vậy backup sẽ **mất nếu container bị recreate trước khi copy ra ngoài**. Với DB lớn, tmpfs có thể không đủ dung lượng. Trong production, dùng công cụ backup/streaming/storage đã được duyệt, kiểm chứng consistency và lưu backup ngoài failure domain của dữ liệu gốc.

**Đừng chỉ kiểm tra file backup tồn tại.** Một chiến lược backup thực tế phải có restore test trên môi trường cô lập, kiểm tra schema và dữ liệu đã khôi phục, cùng mục tiêu RPO/RTO.

### Migration cần có version và quyền kiểm soát

Lệnh bootstrap `CREATE TABLE IF NOT EXISTS` của lab không xử lý việc thay đổi cấu trúc schema, đổi kiểu dữ liệu hoặc migrate nhiều bản release.

Một quy trình production hợp lý:

1. Biết phiên bản schema hiện tại và phiên bản ứng dụng sắp phát hành.
2. Backup/snapshot dữ liệu đúng cách trước migration có rủi ro.
3. Chạy migration riêng với transaction/idempotency/locking theo database.
4. Không chạy migration đồng thời trên nhiều replicas nếu chưa có thiết kế cho điều đó.
5. Kiểm tra backward compatibility và kế hoạch rollback.
6. Chỉ đưa traffic tới app mới sau khi đã đạt readiness.

**Không đặt migration phá dữ liệu trong Dockerfile `RUN` hoặc healthcheck lặp lại.** Dockerfile chỉ nên build artifact; healthcheck nên rẻ, không thay đổi dữ liệu.

## 19. Giới hạn của `read_only` và lưu ý quyền truy cập

Compose `read_only: true` ngăn ghi vào phần root filesystem theo cơ chế hỗ trợ, giúp phát hiện đường ghi “ẩn” trong app. Nhưng:

- Volume ở `/data` vẫn **có thể ghi** nếu mount khai báo read-write.
- Tmpfs ở `/tmp` vẫn ghi được, dữ liệu không bền.
- Một số thư viện cần cache/temp tại `/home` hoặc `/var/tmp`; nếu không có mount phù hợp, app sẽ báo `Read-only file system`.
- `read_only` không thay thế giới hạn CPU/memory, network policy hay permissions.
- App chạy root trong container vẫn có đặc quyền mạnh hơn non-root khi tương tác với các mounts được cấp quyền.

### Khi chuyển sang non-root user

Một Dockerfile production có thể thiết lập user chuyên dụng và ownership:

```dockerfile
# Mẫu định hướng; phải chỉnh cho image và volume thực tế.
RUN addgroup -S app && adduser -S -G app app
USER app
```

Nhưng **chỉ thêm `USER app` chưa đủ** nếu named volume hoặc bind mount còn root-owned và ứng dụng cần tạo `/data/app.sqlite3`. Phải chuẩn bị quyền trên volume bằng một bước provisioning/init có kiểm soát, không mặc định cho production container chạy root hoặc dùng `chmod 777`.

**Đặc biệt với bind mount:** UID/GID ở host, Docker Desktop file sharing và rootless Docker có thể có mapping khác nhau. Hãy kiểm tra read/write ở đúng backend thực tế.

### Đặt dữ liệu tạm đúng nơi

Nếu một framework tự ghi file session/cache vào `/app/tmp`, nó có thể chạy được khi rootfs ghi được nhưng thất bại với `read_only: true`. Cần quyết định:

- File này có cần **bền vững** không? Nếu có, mount volume được quản lý.
- Chỉ dùng tạm trong một request? Dùng `/tmp`/tmpfs phù hợp.
- Cache có thể dựng lại? Dùng volume cache riêng hoặc tmpfs có giới hạn.
- Có thể bỏ ghi file? Chuyển sang stdout, stream hoặc object storage nếu thiết kế phù hợp.

Không tự tháo `read_only` chỉ để che lỗi; hãy xác định đường ghi trước.

## 20. Kiểm thử dữ liệu không nên tạo tác động ngoài ý muốn

Một smoke test tốt không được vô tình sửa dữ liệu production:

| Phép thử | Môi trường phù hợp | Rủi ro cần tránh |
| --- | --- | --- |
| `GET /ready` hoặc `GET /count` | Có thể dùng trong nhiều môi trường nếu endpoint an toàn | Không lộ dữ liệu nhạy cảm trong response |
| `POST /increment` của lab | Chỉ trên **project test cô lập** | Không chạy vào API/DB production thật |
| Recreate container | Project lab/staging được phép | Có thể ngắt request và mất writable state |
| Test fresh volume | Project mới, tách state | Không dùng `down -v` lên project cần giữ |
| Migration test | Bản sao dữ liệu đã được cấp quyền, khôi phục được | Không thử trên DB thật không có backup |
| Test permission denied | Container test/dataset riêng | Không `chmod/chown` hàng loạt dữ liệu production |
| Kiểm tra backup/restore | Nơi có quyền đọc và xử lý backup | Backup chứa PII/secrets phải bảo vệ |
| Security scan/build | CI/release pipeline được kiểm soát | Không publish artefact chứa secret |

Bài lab publish port trên loopback, nhưng endpoint `POST /increment` **không có xác thực**; không triển khai ví dụ này lên host public hoặc dùng production dataset.

### Tại sao cần negative test?

Chỉ thấy “app chạy thành công” chưa đủ. Bạn cũng nên kiểm tra:

- Nếu volume thiếu/quyền sai, app **thất bại rõ ràng**, không âm thầm tạo DB mới ở path khác.
- Nếu image có dependency thiếu, clean build/test phải phát hiện thay vì dùng host environment.
- Nếu cấu hình bắt buộc không có, app báo lỗi sớm thay vì dùng mặc định nguy hiểm.
- Nếu migration gặp schema không tương thích, rollout phải chặn nhận traffic hoặc rollback theo quy trình.
- Nếu port bị chiếm, test phải xác định đó là lỗi host port chứ không đổ lỗi cho SQLite.

Negative test có thể chạy trên project/volume **tạm riêng**, không cần cố tình làm hỏng state của lab chính.

## 21. CI pipeline: kiểm chứng từ nguồn sạch đến runtime sạch

Một pipeline kiểm thử có thể được tổ chức như sau:

```mermaid
flowchart TD
    A["Checkout commit / verify source"] --> B["Dockerfile + .dockerignore + lockfiles"]
    B --> C["Build --no-cache --pull trên runner/builder phù hợp"]
    C --> D["Static/security checks, image metadata"]
    D --> E["Compose config + fresh project/data"]
    E --> F["Up --wait + health/readiness"]
    F --> G["Smoke tests + persistence checks"]
    G --> H["Recreate + verify old data remains"]
    H --> I["Record image digest, config, test results"]
    I --> J["Cleanup đúng project test / dữ liệu test"]
```

### Ví dụ lệnh CI ở môi trường **runner cô lập**

```bash
# CI_PROJECT_ID phải là chuỗi hợp lệ, duy nhất trong runner;
# ví dụ này không được copy vào production để chạy trực tiếp.
PROJECT="ci-clean-data-example"

docker compose -p "$PROJECT" config
docker compose -p "$PROJECT" build --no-cache --pull app
docker compose -p "$PROJECT" up -d --no-build --wait app

# Smoke test từ chính container; không cần gọi host port.
docker compose -p "$PROJECT" exec -T app python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/count", timeout=2).read().decode())'

docker compose -p "$PROJECT" ps
docker compose -p "$PROJECT" logs --tail 50 app
```

**Điều kiện:** ví dụ dùng một runner không chia sẻ host port 18090 với project khác. Trong CI có jobs song song, phải cấp host port riêng cho từng job, bỏ port publishing qua file override hoặc dùng cách test khác phù hợp. `-p` tách Compose project/volumes nhưng **không tự tách host port**.

Sau khi ghi nhận evidence, chỉ xóa volume test nếu đã xác minh project thực sự disposable:

```bash
# Chỉ trên runner/project test được xác nhận là không có dữ liệu cần giữ.
docker compose -p "$PROJECT" down -v
```

**Không để bước cleanup lỗi khi một test thất bại rồi khiến runner dùng lại volume cũ vô tình.** CI nên có khối cleanup theo đúng project ID và không chạm dữ liệu của jobs khác.

### Những điều nên lưu trong kết quả CI

- Commit và phiên bản Dockerfile.
- Base image digest thực dùng, image ID/digest, target platform.
- Phiên bản Docker Engine, Compose, Buildx/BuildKit liên quan.
- Kết quả `docker compose config` đã được **lọc secret**.
- Build log, test kết quả/exit code và health/readiness.
- Data lifecycle tests: fresh init và recreate giữ dữ liệu.
- Vulnerability/SBOM/provenance theo yêu cầu phát hành.
- Dung lượng image, storage/logging và cảnh báo resource đáng chú ý.

Chỉ ghi metadata vừa đủ để tái hiện; **không log đầy đủ secret/env var** từ `docker inspect` hoặc `docker compose config` vào nơi có quyền truy cập rộng.

## 22. Multi-stage build và giới hạn “sạch” trong dự án thực

Bài lab Python không có bước compile nên Dockerfile ngắn. Một ứng dụng Java, Go, Node hoặc frontend có thể cần multi-stage build:

```dockerfile
# Ví dụ ý tưởng, không phải Dockerfile hoàn chỉnh.
FROM golang:1.24 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

Trong dự án thật, base image/toolchain cần được khóa theo policy; `alpine` phải có runtime CA/timezone/architecture phù hợp, còn nếu binary cần TLS/HTTPS phải kiểm tra trust store. Ví dụ này chỉ minh họa **stage build** và **runtime stage**.

Lợi ích:

- Không đưa compiler hoặc toàn bộ source tree vào runtime image.
- Chỉ copy artifact cuối cùng cần chạy.
- Giảm dependency và bề mặt tấn công của runtime.
- Hạn chế artefact dev hoặc dữ liệu runtime vô tình đi qua các giai đoạn.

Nhưng multi-stage **không tự bảo đảm reproducibility**: build vẫn có thể tải phụ thuộc không khóa, nạp file từ context rộng hoặc ghi timestamp khác.

### Kiểm tra build context và registry access

Với BuildKit, cache và các mount build được xử lý riêng với volume runtime. Không nhầm `RUN --mount=type=cache` trong Dockerfile là một named volume chứa dữ liệu nghiệp vụ. Build cache có thể bị dọn theo policy; ứng dụng chạy không nên phụ thuộc vào cache build còn tồn tại ở host.

Khi build cần truy cập private registry, dùng credentials/secret mount an toàn, không bake password vào `ARG`/layer hoặc sao chép `.npmrc` chứa token vào runtime image.

## 23. Điểm khác biệt giữa Docker Desktop, Linux Engine và daemon từ xa

| Môi trường | Điều dễ nhầm | Cách kiểm tra |
| --- | --- | --- |
| **Linux Docker Engine native** | Bind mount path/UID/GID trùng với host daemon; file permissions có thể chặn app | `docker context show`, `inspect .Mounts`, quyền filesystem host |
| **Docker Desktop Windows/macOS** | Volumes thường nằm trong Linux VM/backend; host disk image không phản ánh trực tiếp số byte của container | Docker Desktop storage settings, Docker CLI metadata |
| **Docker Engine rootless** | ID mapping và backing storage khác rootful Engine | Kiểm tra daemon mode, quyền volume, storage driver |
| **Remote Docker context** | CLI ở laptop nhưng named volume/bind source thuộc server daemon | `docker context show` và `docker info` |
| **CI ephemeral runner** | Source/volume sạch hơn nhưng base tag/network vẫn biến động | Pin dependencies, record digest, test project isolation |
| **Multi-platform build** | `amd64` image có thể chạy khác `arm64` do native dependency | Build/inspect manifest và test từng target platform |

**Không diễn giải `source: /some/path` trong `docker inspect` là đường dẫn có sẵn trên máy CLI trong mọi môi trường.** Với remote daemon, đường đó thuộc host chạy Engine; với Docker Desktop, có thể là đường trong Linux VM.

### Volume local không đồng nghĩa backup

Trên Docker Desktop, reset dữ liệu VM hoặc uninstall có thể làm mất named volumes nếu không có backup/export đúng cách. Trên Linux Engine, mất host/storage cũng có rủi ro tương tự. Không dùng vòng đời “vẫn còn sau `docker compose down`” làm bằng chứng đủ cho durability trước sự cố đĩa hoặc host.

## 24. Troubleshooting khi clean build hoặc data test không đúng kỳ vọng

```mermaid
flowchart TD
    A["Build hoặc test khác máy dev"] --> B{"Image build được từ context sạch?"}
    B -->|"Không"| C[".dockerignore, lockfile, base image, registry, BuildKit"]
    B -->|"Có"| D{"App start và healthy?"}
    D -->|"Không"| E["Logs, env, file permissions, mount, port, startup"]
    D -->|"Có"| F{"Smoke test nghiệp vụ pass?"}
    F -->|"Không"| G["App route, dependency, auth, TLS, DB schema"]
    F -->|"Có"| H{"Recreate giữ dữ liệu?"}
    H -->|"Không"| I["inspect .Mounts, DATA_DIR, project/volume name, bootstrap"]
    H -->|"Có"| J{"Fresh project khởi tạo mới?"}
    J -->|"Không"| K["External/shared volume, project isolation, image chứa state"]
    J -->|"Có"| L["Ghi evidence và chính sách cleanup/backup"]
```

| Triệu chứng | Nguyên nhân thường gặp | Kiểm chứng/hành động |
| --- | --- | --- |
| Build pass trên laptop nhưng fail CI | Phụ thuộc file host, tool không khai báo hoặc package registry/network khác | Build từ clean checkout, xem `.dockerignore`/lockfile/build logs |
| Image vô tình chứa DB/secret | Context rộng hoặc `COPY . .` không kiểm soát | Kiểm tra context và layer, thu hồi/rotate secret nếu đã lộ |
| `--no-cache` vẫn cho kết quả build khác | Base tag mutable, dependency không khóa, thời gian/platform khác | Pin digest/lockfile/toolchain, record inputs |
| `up -d` chạy nhưng HTTP 503 | App chưa ready, DB bootstrap lỗi hoặc healthcheck không phản ánh readiness | Health logs, application logs, readiness endpoint |
| Rootfs read-only làm app crash | App đang ghi `/app`, `/tmp` chưa mount hoặc pycache/cache sai path | Tìm path ghi, cấp tmpfs/volume đúng mục đích |
| SQLite `unable to open database file` | `/data` không tồn tại, volume không gắn, quyền sai | `docker inspect .Mounts`, `DATA_DIR`, UID/GID và quyền |
| SQLite `database is locked` | Nhiều writer/transaction kéo dài, timeout thấp, concurrency không phù hợp | Kiểm tra writer, transaction, schema và storage |
| Recreate xong mất bộ đếm | Đổi project/volume, DB nằm ở writable layer, bootstrap reset | Compare container IDs, mounts, volume và data path |
| Down/up xong volume “biến mất” | Đã dùng `down -v`, đổi project hoặc mount name | Kiểm tra Docker volume inventory/backup |
| Fresh project vẫn có dữ liệu cũ | Dùng `external: true`, volume name cố định hoặc external DB | Kiểm tra resolved Compose model, mounts |
| Host port 18090 bị chiếm | Một project khác đang publish cổng đó | `docker compose ps`, kiểm tra listener host; đổi port có chủ đích |
| Container healthy nhưng API từ host fail | Docker Desktop/remote context, port bind/firewall khác | Thử nội bộ container, inspect port mapping |
| Backup file không còn | Backup chỉ nằm ở `/tmp`/tmpfs khi container recreate | Copy ra ngoài đúng lúc, bảo vệ backup/restore |
| Volume tăng nhưng `docker ps --size` nhỏ | Volume không nằm trong writable layer | `docker system df -v`, volume backend/host metrics |
| `docker compose config` đúng nhưng app đọc config cũ | Container chưa recreate sau thay `environment` | `up -d` để áp dụng model, kiểm tra runtime |
| Sau update image DB schema lỗi | Migration không đồng bộ/không tương thích | Plan migration, backup, test old-data path |
| CI jobs đè nhau | Trùng project name, host port, external volume | Unique project/ports và scoped cleanup |
| App chạy root và volume bị lộ quyền | Mount/UID/GID và host policy không phù hợp | Non-root user, least privilege, ACL và secret access |

### Bộ lệnh điều tra ít rủi ro

```bash
docker context show
docker compose version
docker compose config
docker compose ps --all
docker compose logs --tail 100 app
docker compose images
docker volume ls
docker system df -v

docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image={{.Image}} read_only={{.HostConfig.ReadonlyRootfs}}'

docker inspect CONTAINER_ID \
  --format '{{json .Mounts}}'

docker inspect CONTAINER_ID \
  --format '{{json .State.Health}}'
```

Thay `CONTAINER_ID` bằng ID lấy từ `docker compose ps -q app` của đúng project. Với container không có healthcheck, trường `.State.Health` có thể không tồn tại. Đừng in nguyên `docker inspect` hoặc Compose config chứa credentials vào log công khai.

### Khi dữ liệu bị mất: dừng sửa chữa theo cảm tính

Nếu phát hiện database không còn hiển thị sau recreate:

1. **Không chạy `down -v`, prune hoặc lệnh reset schema**.
2. Ghi lại project, volume names và mount metadata.
3. Kiểm tra dữ liệu cũ còn ở một named volume khác hay không.
4. Xác định có đang dùng cùng Docker daemon/context không.
5. Sao lưu và bảo toàn evidence trước khi thử restore/migration.
6. Khôi phục theo runbook/backup đã thử, không tự thay đổi file DB đang mở.

Không tự đọc/sửa/xóa trực tiếp thư mục nội bộ Docker Root Dir để “cứu” volume nếu chưa có quy trình của nền tảng.

## 25. Các hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “`--no-cache` xóa toàn bộ volume và dữ liệu runtime.” | **Sai** | Nó ảnh hưởng cách tái sử dụng cache lúc build |
| “`--pull` đảm bảo một tag luôn là cùng một image.” | **Sai** | Tag mutable; cần digest/version policy |
| “App chạy trên máy dev nghĩa image reproducible.” | **Sai** | Có thể phụ thuộc file/cache/secret local |
| “`.dockerignore` là cơ chế quản lý secrets hoàn chỉnh.” | **Sai** | Chỉ kiểm soát phần context; secrets có thể lộ từ nguồn khác |
| “`COPY . .` luôn tiện và an toàn.” | **Sai** | Có thể đóng gói DB/log/secrets và artefact không cần |
| “Container mới là database mới.” | **Sai** | Container mới có thể gắn volume đã có data |
| “Docker Compose `restart` áp dụng image/env mới.” | **Sai** | Restart container cũ; cần recreate khi config/image đổi |
| “`down` luôn xóa named volume.” | **Sai** | `down` thường giữ volume, `down -v` có thể xóa |
| “`--rm` của container one-off xóa mọi dữ liệu mà job đã ghi.” | **Sai** | Named volume/external DB side effects vẫn tồn tại |
| “Có `volumes:` trong YAML là chắc app đang ghi đúng volume.” | **Sai** | Phải so path ứng dụng và `inspect .Mounts` |
| “Rootfs read-only có nghĩa volume không ghi được.” | **Sai** | Volume có quyền ghi riêng theo mount |
| “Tăng `--memory` sẽ tăng quota volume.” | **Sai** | Memory limit khác disk quota |
| “`docker ps --size` tính đủ named volume/log/bind.” | **Sai** | Mỗi loại cần công cụ quan sát phù hợp |
| “Thấy `/ready` 200 là backup/restore đã được xác minh.” | **Sai** | Readiness không kiểm chứng durability/backup |
| “Dùng `CREATE TABLE IF NOT EXISTS` là đủ mọi schema migration.” | **Sai** | Chỉ bootstrap bảng, không thay version migration |
| “Hai containers gắn cùng SQLite volume sẽ có database HA.” | **Sai** | Cần concurrency/replication/HA architecture phù hợp |
| “Một fresh CI project có thể dùng port host trùng với project khác.” | **Sai** | Project tách tên resource, không tách host port |
| “Xóa image sẽ xóa dữ liệu ở named volume.” | **Sai** | Image và volume có vòng đời riêng |
| “Volume sống qua recreate nghĩa chịu được disk failure.” | **Sai** | Cần backup/replication/storage fault tolerance |
| “Build sạch và data sạch là một thao tác.” | **Sai** | Phải kiểm chứng độc lập theo mục tiêu |

## 26. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Đầu vào ẩn.** Một Node app chỉ build được khi máy dev có `node_modules` đã cài sẵn. Sau khi chạy trên CI runner mới, `npm run build` lỗi. Bạn sẽ kiểm tra Dockerfile, build context và lockfile như thế nào?

**Bài 2 – `--no-cache`.** Khi chạy `docker compose build --no-cache app`, có thể khẳng định named volume chứa DB đã bị reset không? Vì sao `--pull` vẫn chưa đảm bảo image reproducible?

**Bài 3 – Dữ liệu nằm ở đâu?** App ghi `/data/app.sqlite3`; Compose có `volumes: [app_data:/database]`. Điều gì sai? App đang ghi vào đâu nếu không có mount khác tại `/data`?

**Bài 4 – Recreate.** `docker compose restart app` không làm mất data. Vì sao kết quả này chưa đủ để chứng minh data nằm ngoài writable layer? Bạn sẽ kiểm tra mạnh hơn bằng lệnh nào?

**Bài 5 – Project tạm.** Hai Compose projects có tên khác nhau, cùng dùng volume mặc định `app_data` nhưng không khai báo `external` hay `name` tường minh. Dữ liệu có mặc định trùng nhau không? Khi nào hai projects có thể cùng tham chiếu một volume?

**Bài 6 – Read-only filesystem.** App fail với `Read-only file system: /app/cache` sau khi thêm `read_only: true`. Bạn nên bỏ chế độ này ngay hay đánh giá loại dữ liệu cache trước? Nêu ba lựa chọn sửa thiết kế.

**Bài 7 – Quyền volume.** App trước đây chạy root; sau khi thêm `USER 10001` thì SQLite báo permission denied. Có nên giải quyết bằng `chmod -R 777 /data`? Phương án kiểm soát quyền tốt hơn là gì?

**Bài 8 – Data backup.** Bạn copy trực tiếp SQLite DB trong lúc có giao dịch ghi, rồi thấy file copy có tồn tại. Tại sao chưa đủ? Cách nào tạo backup có consistency và kiểm tra restore?

**Bài 9 – CI cleanup.** Pipeline dùng `docker compose down -v` sau test. Điều kiện nào khiến thao tác này tương đối an toàn, và khi nào nó có thể xóa data nghiệp vụ?

**Bài 10 – Sự khác biệt giữa image và state.** Hai môi trường chạy cùng image digest nhưng trả số đếm khác nhau. Điều đó có chứng minh build không tái lập không? Cần kiểm tra gì?

**Bài 11 – Base tag.** Build được thực hiện hai lần bằng `python:3.12-alpine` và `--no-cache --pull`, image IDs khác nhau. Nêu ba nguồn khiến kết quả khác và cách giảm biến động.

**Bài 12 – Healthcheck.** `docker compose up --wait` trả success và `/ready` trả 200. Bạn còn cần những phép thử nào để xác minh dữ liệu bền qua recreate và ứng dụng thực sự xử lý request đúng?

**Bài 13 – Quản trị dữ liệu.** Named volume tồn tại qua `docker compose down` nhưng disk host bị hỏng. Điều đó nói gì về backup, RPO/RTO và sự khác biệt giữa persistence với availability?

**Bài 14 – Security.** Build context chứa `.env.production` và Dockerfile dùng `COPY . .`. Đặt file vào `.dockerignore` giải quyết được gì và không giải quyết được những tình huống lộ secret nào?

**Bài 15 – Kiến trúc nhiều instance.** Một nhóm scale ứng dụng SQLite lab thành ba replicas cùng dùng volume. Vì sao không được mặc nhiên coi đây là HA database hoặc một thiết kế multi-writer an toàn?

### Đáp án định hướng

1. Kiểm tra `COPY`, `.dockerignore`, lockfile, câu lệnh cài dependencies trong image và build context chỉ chứa artefact được khai báo. CI runner mới là phép thử phát hiện phụ thuộc máy dev.
2. Không. `--no-cache` tác động build cache, không reset volumes; tag base mutable hoặc dependency/network/platform khác làm output khác.
3. `/database` và `/data` không khớp; app có thể ghi vào writable layer tại `/data` nếu rootfs cho phép, hoặc fail nếu rootfs read-only.
4. Restart giữ container/layer. Phải `up --force-recreate`, so container ID trước/sau và kiểm tra `.Mounts` + giá trị dữ liệu.
5. Thông thường Compose gắn prefix project vào tên volume; chỉ trùng nếu cấu hình tên chung/`external: true`/driver backend như vậy.
6. Phân loại: cache rebuildable dùng tmpfs/cache volume; dữ liệu cần giữ dùng named volume; hoặc chuyển logic để không cần ghi vào code path.
7. Không. Cấp quyền cho UID/GID cụ thể, dùng provisioning/init rõ ràng, giữ owner/ACL phù hợp và kiểm tra rootless mapping.
8. File copy có thể thiếu trạng thái WAL/transaction. Dùng SQLite backup API hoặc quy trình tạm dừng writer nhất quán; thử restore và so dữ liệu.
9. Chỉ khi project/volumes test disposable, unique, đúng daemon và được phép xóa. Nguy hiểm nếu dùng nhầm project, external data hoặc volume của production.
10. Không. Image như nhau nhưng volumes, env, DB, feature flags, network khác nhau. Kiểm tra runtime contract và mount/data source.
11. Base tag có bản patch mới, dependencies không khóa, timestamp/platform/toolchain khác. Pin digest, lock dependencies, ghi builder/platform inputs và kiểm tra reproducibility.
12. Gọi endpoint nghiệp vụ, tăng rồi đọc bộ đếm, recreate container và xác minh giá trị giữ, test fresh project có số đếm từ đầu.
13. Volume local persistence không bảo vệ khỏi host/disk loss; cần backup/replication và kế hoạch phục hồi có RPO/RTO được thử.
14. Giảm nguy cơ file dotenv bị gửi vào build context và COPY vào image. Không bảo vệ secret đã commit, bị ghi vào build args/log, bị copy từ nguồn khác hoặc lộ qua CI.
15. SQLite file/locking không tạo DB replication/leader election/availability đa host; cần thiết kế storage/database thích hợp hoặc dùng external DB có HA.

## Tài liệu tham khảo

- [Docker Docs – Build context](https://docs.docker.com/build/concepts/context/): nguồn đầu vào và phạm vi context khi build.
- [Docker Docs – Dockerfile best practices](https://docs.docker.com/build/building/best-practices/): base image, cache, multi-stage, `.dockerignore`.
- [Docker Docs – Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): tác động và giới hạn của cache build.
- [Docker CLI – docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/): `--no-cache`, `--pull` và các tùy chọn build Compose.
- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--build`, `--force-recreate`, `--no-build` và `--wait`.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): quản lý vòng đời named volumes.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): đường dẫn host, quyền và nguy cơ của bind mount.
- [Docker Docs – Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): health status, startup và lệnh kiểm tra nội bộ.
- [Docker Docs – Docker Compose production](https://docs.docker.com/compose/how-tos/production/): quản lý cấu hình và deploy bằng Compose.
- [SQLite – Online Backup API](https://www.sqlite.org/backup.html): sao lưu SQLite an toàn khi database đang sử dụng.

## Kết luận

Một ứng dụng được container hóa tốt phải vượt qua **hai phép thử độc lập nhưng bổ sung cho nhau**. Thứ nhất, **clean build** tạo image từ source, dependencies và toolchain được khai báo, không dựa vào artefact, database hay secret tình cờ có trên máy phát triển. Thứ hai, **managed data** bảo đảm mọi trạng thái runtime có vị trí, quyền, owner, vòng đời và kế hoạch backup/restore rõ ràng.

Đừng coi `--no-cache` là thao tác xóa dữ liệu, hoặc `docker compose up --build` là bằng chứng ứng dụng hoàn toàn tái lập. Hãy kiểm tra `.dockerignore`, base digest, lockfile, Compose config, image metadata và chạy app trên **project/volume mới**. Sau đó chủ động **recreate container**, kiểm tra container ID thay đổi nhưng dữ liệu trong volume còn nguyên; tách thử nghiệm fresh-data khỏi thử nghiệm upgrade dữ liệu cũ.

Khi kết quả build, healthcheck, cấu hình runtime và đường đi dữ liệu đều có bằng chứng, bạn mới có nền tảng vững để đóng gói, chuyển giao, tối ưu và vận hành Docker an toàn qua nhiều môi trường mà không phụ thuộc vào trạng thái vô hình của một máy cụ thể.
