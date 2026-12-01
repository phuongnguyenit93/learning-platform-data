# Giữ phiên bản image cũ cùng cấu hình tương thích để quay lui

Trong chương **Triển khai trên một host**, Docker Compose có thể đưa một ứng dụng nhiều container từ cấu hình cũ sang cấu hình mới bằng `docker compose up -d`. Khi phiên bản mới có lỗi, ta thường muốn **quay lui (rollback)** để phục hồi dịch vụ nhanh chóng. Tuy nhiên, Docker Compose không có một “nút undo” tự động khôi phục mọi thứ như một transaction: nếu chỉ sửa `image: app:latest` về `app:old` hoặc restart container, kết quả có thể vẫn lỗi vì **biến môi trường, file cấu hình, secret, network, data schema hoặc hành vi ghi dữ liệu đã thay đổi**.

Bài học này giải quyết yêu cầu thực tiễn: **giữ được phiên bản image trước đó cùng bộ cấu hình phù hợp để có thể quay lui chủ động trên một Docker host**. Đó là trách nhiệm của quy trình phát hành, không phải tính năng được Compose tự bảo đảm.

Trong phạm vi **DEVOPS_DOCKER_COMPOSE**, ta xem ứng dụng là một stack gồm API, PostgreSQL, network, volume, environment, secret và healthcheck. Một bản phát hành muốn quay lui được cần có đồng thời:

- **Image đúng phiên bản, còn kéo/tải được:** tốt nhất có tham chiếu bất biến theo digest, hoặc ít nhất tag đã được quản lý không ghi đè và lưu image ID/digest.
- **Manifest cấu hình đúng cặp:** các giá trị như feature flag, protocol, endpoint, command, mount, port, healthcheck và danh tính secret phải phù hợp với image đó.
- **Dữ liệu và schema còn tương thích:** rollback image **không đưa named volume/database quay về trạng thái cũ**. Migration cần chiến lược hỗ trợ phiên bản cũ hoặc một phương án phục hồi dữ liệu riêng được kiểm soát.
- **Quy trình xác minh và quyết định rõ ràng:** trước khi upgrade, biết phiên bản đang chạy; sau khi upgrade, theo dõi tín hiệu; nếu thất bại, chọn bản release cũ đã được kiểm chứng và kiểm tra lại.
- **Khả năng triển khai trên cùng host:** đủ disk để giữ artifacts, đủ dung lượng cho image, backup và các container khác; không vô ý prune image cũ.

Phần thực hành dùng **hai image Python API** (`1.0` và `2.0`) có hành vi phản hồi khác nhau, ghép với **hai file cấu hình phát hành**; PostgreSQL giữ dữ liệu trong named volume và password qua Compose secret. Người học sẽ triển khai v1, nâng cấp v2 rồi quay lại v1 **mà không xóa volume database**, đồng thời quan sát vì sao sức khỏe container chưa đủ chứng minh tương thích nghiệp vụ.

> **Nguyên tắc trung tâm:** rollback đáng tin cậy là **khôi phục một release tuple đã được kiểm chứng**, không chỉ đổi một chuỗi tag image.

## 1. Định nghĩa “bản phát hành có thể quay lui”

Một release trong Docker Compose nên được hiểu là tập những phần cùng tạo nên hành vi ứng dụng:

~~~text
Release R =
  image reference / digest
+ Docker Compose config (đúng tập -f, profile, project)
+ environment và file config tương ứng
+ secret references / quyền truy cập / version
+ database schema và dữ liệu tương thích
+ dependencies / runtime constraints
+ healthcheck, smoke test và cách kiểm tra thành công
~~~

Không phải tất cả các thành phần đều nằm trong một file. Ví dụ:

- `image: registry.example.com/team/api@sha256:...` chỉ định một artifact container cụ thể (theo registry/platform tương ứng).
- `compose.yaml` và các override có thể quyết định command, env, ports, networks, mounts và healthcheck.
- `--env-file releases/v1.env` cung cấp biến **nội suy Compose** cho release v1.
- File secret hoặc secret manager cung cấp credential; bản ghi release thường chỉ giữ **tham chiếu**, không giữ plaintext secret trong Git.
- Database schema/data sống trong PostgreSQL volume, có vòng đời **khác với image API**.

### Điều có thể và không thể đảo ngược bằng Compose

| Hạng mục | Quay lui bằng cách chọn release cũ? | Ghi chú |
| --- | --- | --- |
| Image của API | **Có, nếu image cũ còn truy cập được** | Dùng tag bất biến/digest hoặc image ID có chứng cứ. |
| Environment được khai báo trong Compose | **Có, nếu giữ snapshot cấu hình cũ** | Cần `up`/recreate để cấp lại cho container. |
| Command, entrypoint, mounts, network membership | **Có điều kiện** | Phải giữ đúng file và bảo đảm tài nguyên đích còn tồn tại. |
| Secret reference/credential | **Có điều kiện** | Secret cũ có thể đã bị thu hồi; không lưu plaintext để phục hồi tùy tiện. |
| Database schema | **Không tự động** | Cần migration backward-compatible hoặc rollback schema đã được thiết kế riêng. |
| Dữ liệu đã ghi bởi bản mới | **Không tự động** | Vẫn tồn tại trong volume/DB; có thể không đọc được bởi code cũ. |
| Các request đã xử lý và side effects | **Không** | Email, thanh toán, message, cache, webhooks không tự “undo”. |
| Container logs cũ | **Không bảo đảm** | Log local có thể mất khi container bị xóa; thu trước recreate. |
| Phục hồi không gián đoạn | **Không bảo đảm** | Compose trên single host có thể recreate và có khoảng ngắt dịch vụ. |

**Không đánh đồng rollback ứng dụng với khôi phục dữ liệu từ backup.** Restore database là một hoạt động riêng, có thể mất dữ liệu phát sinh sau thời điểm backup. Nó cần quyết định về RPO/RTO, consistency, quyền và phối hợp với các service ghi dữ liệu.

## 2. Vì sao tag image cũ có thể không thực sự cũ?

Docker image có nhiều cách định danh, với mức ổn định khác nhau.

### 2.1. Tag là tên có thể bị gán lại

~~~yaml
services:
  api:
    image: registry.example.com/team/api:stable
~~~

Tag `stable`, `latest` hoặc kể cả `1.0` **không tự bất biến**: người có quyền push có thể gán tag ấy sang image khác. Nếu hôm qua `:stable` trỏ image A và hôm nay trỏ image B, việc gọi lại `:stable` không bảo đảm quay lại byte code hôm qua.

Một tag theo release như `:2026.11.30-1` dễ đọc hơn `:latest`, nhưng vẫn nên có chính sách registry **cấm ghi đè tag** và kiểm tra digest. Không dựa vào tên tag để chứng minh nội dung image.

### 2.2. Digest định danh nội dung artifact trong registry

Ví dụ minh họa (digest không phải giá trị thực để chạy):

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

Trong triển khai thật, phải thay bằng digest có thật từ image đã push/kiểm chứng. Với image đa kiến trúc, cần hiểu manifest/index digest, architecture và image tương ứng của host. Digest giúp chọn một tham chiếu ổn định hơn tag, nhưng **vẫn cần registry giữ artifact và host có quyền pull**. Nếu registry đã xóa manifest/layer, một digest được ghi trong file cũng không làm artifact xuất hiện lại.

### 2.3. Image ID trên host và registry digest không phải một thứ

Trên host, có thể kiểm tra:

~~~bash
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker image inspect rollback-demo-api:2.0 --format '{{.Id}}'
docker image ls --digests
~~~

`.Id` thường là ID image nội bộ Docker Engine. `RepoDigests` (nếu có) liên quan tham chiếu registry; image build hoàn toàn cục bộ có thể **không có registry digest**. Vì vậy không yêu cầu lab local bắt buộc in `RepoDigests`.

| Giá trị | Công dụng | Hạn chế |
| --- | --- | --- |
| Tag `api:1.0` | Dễ nhận diện và chọn phiên bản | Có thể bị ghi đè. |
| Registry digest `@sha256:...` | Pin nội dung artifact từ registry | Artifact phải còn được lưu, quyền pull và platform phù hợp. |
| Local image ID | Xác định image đã có trên Engine | Không thay một chính sách lưu trữ/phân phối nhiều host. |
| Source Git commit | Truy vết source/build instructions | Cùng source không bảo đảm build ra cùng image khi dependencies/base image thay đổi. |
| Release manifest/config snapshot | Biết image được kết hợp với cấu hình nào | Không tự khôi phục DB và external side effects. |

### 2.4. Phải giữ image cũ trước khi triển khai mới

Một quy trình trước khi thay v1 bằng v2:

~~~text
Xác nhận v1 đang chạy → lưu image reference + digest/ID
→ xác nhận registry/local có v1 → lưu release config v1
→ giữ quyền pull / retention v1 → mới triển khai v2
~~~

Chỉ nhớ `docker compose images` hoặc một screenshot sau upgrade là không đủ; cần release record có thể dùng lại, tốt nhất nằm trong Git hoặc hệ thống release artifact có audit trail.

**Tránh chạy `docker image prune -a` hoặc dọn registry theo tuổi tag mà không xét rollback window.** Container v1 đã bị xóa sau upgrade có thể khiến image cũ trở thành unreferenced và bị xóa bởi cleanup policy. Nếu chỉ giữ tag nhưng không có image/layers, rollback sẽ bị chặn khi không pull được.

## 3. Giữ cặp image và cấu hình tương thích

Một cách đơn giản là lưu những file nhỏ, mỗi file mô tả một release:

~~~text
releases/
  v1.env
  v2.env
compose.yaml
~~~

Ví dụ:

~~~dotenv
# releases/v1.env
APP_IMAGE=registry.example.com/team/api@sha256:<digest-v1>
EXPECTED_RELEASE=1.0
RESPONSE_FORMAT=classic
HOST_PORT=18080
~~~

~~~dotenv
# releases/v2.env
APP_IMAGE=registry.example.com/team/api@sha256:<digest-v2>
EXPECTED_RELEASE=2.0
RESPONSE_FORMAT=structured
HOST_PORT=18080
~~~

**Hai digest trong ví dụ trên là placeholders**, chưa phải file chạy được. Ở lab phía sau, thay bằng image tag local `rollback-demo-api:1.0` và `rollback-demo-api:2.0` đã build thật. Ở production, các file phát hành nên giữ **image digest thật**, tránh trông cậy vào mutable tags.

Compose nhận biến thông qua `--env-file`:

~~~bash
docker compose --env-file releases/v1.env config
docker compose --env-file releases/v2.env config
~~~

Nếu `compose.yaml` dùng `APP_IMAGE` và `RESPONSE_FORMAT`, hai lệnh xuất ra **hai mô hình khác nhau**. Đó là điều cần có: image v1 phải đi với config v1, image v2 đi với config v2.

### Phân biệt `--env-file` với `services.env_file`

- `docker compose --env-file releases/v1.env` là **nguồn nội suy Compose CLI** cho những biểu thức như `${APP_IMAGE}`.
- `services.api.environment` quyết định key nào được đưa vào container API.
- `services.api.env_file` (nếu khai báo) là một nguồn **runtime environment riêng của service**.
- Biến chỉ có trong file `--env-file` mà không được tham chiếu hoặc cấp qua service environment **không tự động có mặt trong container**.

Do đó, file release có thể chứa `APP_IMAGE` chỉ cho Compose nhưng API không cần biết tên image tham chiếu; những key như `EXPECTED_RELEASE`/`RESPONSE_FORMAT` được Compose đưa vào container qua `environment`.

### Shell environment có thể ghi đè release file

Ví dụ shell POSIX:

~~~bash
EXPECTED_RELEASE=2.0 docker compose --env-file releases/v1.env config
~~~

Lúc này, `EXPECTED_RELEASE` từ shell có thể thắng giá trị trong release file, tạo mô hình **image v1 + cấu hình mong đợi của v2**. Vì vậy, automation cần kiểm soát nguồn biến, không chạy release command trong shell mang những override không mong muốn.

**Quy tắc review:** không chỉ kiểm tra một file `releases/v1.env` bằng mắt; hãy render **mô hình hiệu lực trong đúng môi trường lệnh triển khai** rồi đối chiếu image, env, ports, mounts, networks và dependencies.

## 4. Chọn phạm vi quay lui trên một host

Docker Compose local quản lý **một project** với nhiều container và những tài nguyên dùng chung. Khi đổi image API, thường không có lý do rollback cùng lúc PostgreSQL data hoặc recreate toàn bộ DB chỉ vì API mới lỗi.

### Phân nhóm tài nguyên theo vòng đời

| Nhóm | Ví dụ | Chính sách khi quay lui API |
| --- | --- | --- |
| Stateless service | API, frontend, worker | Có thể recreate từ image+config cũ đã xác minh. |
| Stateful service | PostgreSQL, Redis có persistence | Giữ trạng thái; chỉ thay nếu có kế hoạch riêng. |
| Named volumes | `db_data` | **Không xóa**, không tự khôi phục về thời điểm cũ. |
| Docker networks | `backend` | Giữ nếu contract kết nối không đổi. |
| Secret file / secret manager | `db_password`, API token | Giữ/rotate theo tương thích và chính sách bảo mật. |
| External resources | Broker, object storage, SMTP, payment API | Có thể vẫn chứa dữ liệu/sự kiện do v2 tạo ra. |
| Release artifacts | Registry image + release config | Giữ đủ lâu để thực sự triển khai lại v1. |

Với một project đơn giản, lệnh `docker compose --env-file releases/v1.env up -d api` sẽ yêu cầu Compose điều chỉnh service API theo mô hình v1, nhưng tác động tới dependencies phụ thuộc cấu hình/service selection và thay đổi đã có. **Không cam kết mọi lệnh `up` chỉ đụng một container**; luôn xem config, kế hoạch thay đổi và trạng thái runtime trước/sau.

### Rollback ứng dụng không đồng nghĩa rollback database

~~~mermaid
sequenceDiagram
    participant O as Người triển khai
    participant C as Docker Compose
    participant API as API container
    participant DB as PostgreSQL volume
    O->>C: Deploy v1 (image + config v1)
    C->>API: Run v1
    API->>DB: Đọc / ghi dữ liệu
    O->>C: Deploy v2 (image + config v2)
    C->>API: Recreate v2
    API->>DB: Dữ liệu tiếp tục được ghi
    O->>C: Rollback v1 (image + config v1)
    C->>API: Recreate v1
    API->>DB: Đọc trạng thái DB hiện tại
    Note over DB: DB không trở về snapshot cũ
~~~

Để v1 chạy an toàn sau v2, code cũ **phải hiểu được dữ liệu và schema hiện tại**, hoặc đội vận hành cần một cơ chế chuyển đổi/khôi phục dữ liệu đã được thiết kế và kiểm thử riêng. `docker compose down --volumes` không phải rollback.

## 5. Điều kiện dữ liệu: tương thích tiến/lùi của migration

Nút thắt lớn nhất của rollback thường không phải câu lệnh Docker mà là **schema/data compatibility**.

### 5.1. Ba tình huống cơ bản

| Thay đổi khi lên v2 | V1 quay lại có an toàn? | Lý do |
| --- | --- | --- |
| Thêm cột nullable, v1 không phụ thuộc và vẫn hoạt động | **Có thể** | Schema mở rộng không phá query cũ, nhưng còn phải kiểm tra dữ liệu mới. |
| Đổi tên/xóa cột mà v1 vẫn truy cập | **Không** nếu chưa có compatibility layer | V1 gặp SQL error vì cột cũ không còn. |
| V2 ghi định dạng giá trị mới mà v1 không biết xử lý | **Không chắc**, ngay cả khi schema không đổi | Dữ liệu ghi bởi v2 có thể không đọc được bởi v1. |
| V2 chỉ thêm index | **Thường ít rủi ro hơn** | Nhưng vẫn cần kiểm tra hành vi, lock/load và compatibility cụ thể. |
| Đổi encoding/encryption/compression của dữ liệu | **Rủi ro cao** | V1 có thể không giải mã được. |
| Đổi PostgreSQL major version/data directory format | **Không thể chỉ đổi image DB xuống cũ** | Nâng/hạ major DB cần quy trình chuyên biệt, không được coi là rollback app. |

### 5.2. Chiến lược expand → migrate → contract

Một quy trình an toàn hơn với những thay đổi DB tương thích:

1. **Expand:** thêm thành phần mới theo cách code cũ vẫn chạy (ví dụ cột nullable, bảng mới, API bổ sung nhưng chưa xóa đường cũ).
2. **Chạy phiên bản cũ và mới tương thích trong giai đoạn chuyển tiếp** nếu kiến trúc cần.
3. **Triển khai v2:** dùng và ghi dữ liệu theo hợp đồng còn được v1 hiểu, hoặc viết song song/đảm bảo reader compatibility khi phù hợp.
4. **Quan sát và giữ cửa sổ rollback:** chưa xóa trường/cột cũ khi vẫn có khả năng quay lại v1.
5. **Contract:** xóa legacy schema/behavior **sau khi cửa sổ rollback đóng** và đã kiểm tra không còn consumer cũ.

**Thêm cột nullable chưa chắc đủ.** Nếu v2 bắt đầu ghi một enum state mới như `PAYMENT_PENDING_REVIEW` mà v1 có `switch` chỉ xử lý ba state cũ, rollback vẫn có thể lỗi dù schema hoàn toàn không đổi.

### 5.3. Backup không đồng nghĩa rollback không mất dữ liệu

Trước migration có rủi ro, cần backup có kiểm chứng và kế hoạch phục hồi. Tuy nhiên, restore snapshot trước khi upgrade sẽ **xóa hoặc thay đổi trạng thái phát sinh sau thời điểm đó** trừ khi có cơ chế replay/merge chuyên biệt. Đây là quyết định nghiệp vụ và vận hành riêng, không được tự động làm chỉ vì v2 lỗi.

Với hệ thống có thanh toán, đặt hàng, queue hoặc external side effects, cần tính toán reconciliation, idempotency, event replay và sự khác biệt giữa **RTO** (thời gian phục hồi) và **RPO** (mức mất dữ liệu cho phép). Một hệ thống không có khả năng đọc lại dữ liệu v2 bằng v1 có thể cần **roll-forward/hotfix v2**, thay vì rollback.

## 6. Lab có thể tái tạo: build hai image và giữ hai release config

Lab này có hai image API được build từ cùng source demo nhưng với **metadata phiên bản nằm trong image**. Ứng dụng kiểm tra image release có phù hợp với cấu hình runtime hay không, đồng thời trả hai dạng HTTP payload khác nhau để mô phỏng nguy cơ thay đổi contract.

Cần phân biệt: vì code Python demo chung cho cả hai build, sự khác nhau chủ yếu nằm ở `IMAGE_RELEASE` được bake vào image và cấu hình tương ứng; đây là **mô phỏng cơ chế rollback**, không phải hai codebase sản phẩm độc lập. Trong production, image v1 và v2 sẽ chứa build artifacts thực sự khác nhau và cần được kiểm thử độc lập.

### 6.1. Cấu trúc thư mục trên host

~~~text
compose-rollback-lab/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   └── server.py
├── releases/
│   ├── v1.env
│   └── v2.env
└── secrets/
    └── db_password.txt
~~~

Cần Docker Engine (hoặc Docker Desktop chạy Linux containers), Docker Compose CLI v2, khả năng dùng image `python:3.12-alpine` và `postgres:16-alpine`. Lưu ý các tên image local trong lab **không tự đẩy lên registry**. Nếu dọn máy hoặc chuyển host, cần lưu/push artifact có kiểm soát.

Tạo `secrets/db_password.txt` chứa **mật khẩu riêng của lab, không rỗng, một dòng**. Không dùng password sản xuất và không commit file này vào Git. Đảm bảo file tồn tại trước khi Compose tạo PostgreSQL.

### 6.2. `app/Dockerfile`: bake release ID vào image

~~~dockerfile
FROM python:3.12-alpine

ARG RELEASE_VERSION
RUN test -n "$RELEASE_VERSION"

ENV IMAGE_RELEASE=$RELEASE_VERSION
WORKDIR /app
COPY server.py /app/server.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
~~~

- `ARG RELEASE_VERSION` là đầu vào **khi build**; `ENV IMAGE_RELEASE` cố định giá trị đó vào image.
- `RUN test -n` chặn build thiếu version; ví dụ đây là kiểm tra đơn giản, không kiểm chứng artifact provenance.
- `USER 10001:10001` làm process chạy non-root trong container; source Python không cần ghi file.
- `EXPOSE 8000` là metadata image; **không publish cổng host**. Publish được thực hiện trong Compose.
- Trong lab, image khác nhau vì `IMAGE_RELEASE` khác nhau. Không dùng `latest` hoặc tự ghi đè tag `1.0` bằng build v2.

Build hai image có tag riêng từ thư mục gốc lab:

~~~bash
docker build -f app/Dockerfile \
  --build-arg RELEASE_VERSION=1.0 \
  -t rollback-demo-api:1.0 app

docker build -f app/Dockerfile \
  --build-arg RELEASE_VERSION=2.0 \
  -t rollback-demo-api:2.0 app
~~~

Kiểm tra:

~~~bash
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker image inspect rollback-demo-api:2.0 --format '{{.Id}}'
docker image ls rollback-demo-api
~~~

Dự kiến hai image ID khác nhau. **Nếu tag v1 bị build lại với nội dung khác, không còn là bản v1 đã kiểm chứng**. Trong môi trường thật, pin bằng registry digest và đặt chính sách retention cho đúng artifact, không coi local tag là bằng chứng bất biến.

### 6.3. `app/server.py`: kiểm tra release/config pair và API contract

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


IMAGE_RELEASE = os.environ.get("IMAGE_RELEASE", "unknown")
EXPECTED_RELEASE = os.environ.get("EXPECTED_RELEASE", "")
RESPONSE_FORMAT = os.environ.get("RESPONSE_FORMAT", "")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))

# Tập tương thích cố ý đơn giản để minh họa.
COMPATIBLE_FORMATS = {
    "1.0": "classic",
    "2.0": "structured",
}


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


def config_compatible():
    return (
        IMAGE_RELEASE == EXPECTED_RELEASE
        and COMPATIBLE_FORMATS.get(IMAGE_RELEASE) == RESPONSE_FORMAT
    )


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        # Không in query, headers, token trong lab.
        pass

    def do_GET(self):
        path = urlsplit(self.path).path
        db_ok = db_tcp_ready()
        ready = config_compatible() and db_ok

        if path == "/health":
            self.send_json(
                200 if ready else 503,
                {
                    "status": "ok" if ready else "not_ready",
                    "release_compatible": config_compatible(),
                    "db_tcp_reachable": db_ok,
                },
            )
            return

        if path == "/info":
            self.send_json(200, {
                "image_release": IMAGE_RELEASE,
                "expected_release": EXPECTED_RELEASE,
                "response_format": RESPONSE_FORMAT,
                "release_compatible": config_compatible(),
                "db_tcp_reachable": db_ok,
            })
            return

        if path == "/payload":
            if not ready:
                self.send_json(503, {"error": "not_ready"})
            elif RESPONSE_FORMAT == "classic":
                self.send_json(200, {"value": "ready"})
            else:
                self.send_json(200, {"data": {"value": "ready"}})
            return

        self.send_json(404, {"error": "not_found"})


if __name__ == "__main__":
    print(
        "Starting image release=" + IMAGE_RELEASE
        + " expected=" + EXPECTED_RELEASE
        + " format=" + RESPONSE_FORMAT,
        flush=True,
    )
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    server.serve_forever()
~~~

API chạy ở port `8000` trong container. Endpoint:

- `/health` chỉ healthy nếu **image release trùng giá trị dự kiến**, response format khớp và PostgreSQL nhận kết nối TCP.
- `/info` hiển thị **allowlist thông tin demo không nhạy cảm** để quan sát.
- `/payload` trả `{"value":"ready"}` ở v1 và `{"data":{"value":"ready"}}` ở v2. Đây là thay đổi cố ý để thấy **HTTP health thành công không chứng minh client v1 tương thích v2**.
- `db_tcp_ready` kiểm tra TCP, **không** xác minh PostgreSQL username/password, schema hoặc query thật.
- Ứng dụng không dùng Docker socket, không dump environment/secret và không cần chạy root.

**Giới hạn của lab:** Python server demo chưa cài đặt graceful drain/cancellation hoặc reverse proxy HA. Khi Compose recreate single replica, có thể có khoảng downtime. Production cần thiết kế riêng shutdown, readiness, proxy/load balancer và test các đường đi nghiệp vụ.

### 6.4. Hai file release khớp với hai image

`releases/v1.env`:

~~~dotenv
APP_IMAGE=rollback-demo-api:1.0
EXPECTED_RELEASE=1.0
RESPONSE_FORMAT=classic
HOST_PORT=18080
~~~

`releases/v2.env`:

~~~dotenv
APP_IMAGE=rollback-demo-api:2.0
EXPECTED_RELEASE=2.0
RESPONSE_FORMAT=structured
HOST_PORT=18080
~~~

Hai file này mô tả **cặp phát hành**. `HOST_PORT` giữ nguyên để client tiếp tục gọi cùng địa chỉ sau upgrade/rollback. Không đưa database password vào đây; Compose secret xử lý riêng.

**Chú ý về độ bất biến:** file v1 cũng phải được lưu theo release commit/tag/artifact không bị ghi đè ngoài quy trình. Nếu ai đó sửa `v1.env` sau sự cố, có thể không còn mô hình tương ứng với v1 đã chạy trước đó. Production nên có release manifest ghi digest, commit và checksum cấu hình.

### 6.5. `compose.yaml` dùng image và config từ release file

~~~yaml
name: rollback-single-host-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "labuser"
      POSTGRES_DB: "labdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: "${APP_IMAGE:?set APP_IMAGE in the release env file}"
    init: true
    environment:
      EXPECTED_RELEASE: "${EXPECTED_RELEASE:?set EXPECTED_RELEASE}"
      RESPONSE_FORMAT: "${RESPONSE_FORMAT:?set RESPONSE_FORMAT}"
      DB_HOST: "db"
      DB_PORT: "5432"
    ports:
      - "127.0.0.1:${HOST_PORT:-18080}:8000"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 3s
      retries: 10
      start_period: 5s
    stop_grace_period: 15s

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Vì sao không có `build:` trong service `api`?** Ta muốn `up` chọn **artifact image đã build và giữ lại**, không vô tình build image mới từ source hiện tại khi rollback. Việc build là bước trước release, được tách khỏi rollout. Một quy trình production nên pull artifact đã được xác minh bằng digest trước khi thay container.

**Vì sao DB không được rollback cùng API?** Trong lab PostgreSQL dùng một image base ổn định, named volume giữ PGDATA qua các lần chuyển API v1/v2. Bài học tập trung vào rollback API+config; DB major version/dữ liệu cần chính sách nâng cấp/khôi phục riêng. Ở production cũng nên pin digest/version của PostgreSQL và kiểm soát việc nâng cấp DB, không dùng tag nổi lâu dài.

**Vì sao `depends_on.condition: service_healthy`?** Compose chờ DB healthy khi khởi động API theo khả năng CLI. Điều này giảm startup race, nhưng không thay thử nghiệm database authentication, không tự rollback khi API có lỗi nghiệp vụ và không đảm bảo DB sẽ tiếp tục khỏe suốt thời gian chạy.

**Vì sao `127.0.0.1:18080`?** Lab chỉ cho công cụ trên cùng host truy cập API; không vô ý publish endpoint ra mọi interface. Khi triển khai thực, cần TLS/reverse proxy/firewall/identity riêng. Nếu host port đã có process khác chiếm, chọn một host port khác **nhất quán trong cả hai release**.

## 7. Preflight: chứng minh cả release và artifacts đều sẵn sàng

Từ thư mục gốc `compose-rollback-lab`:

~~~bash
test -f ./app/Dockerfile
test -f ./app/server.py
test -f ./compose.yaml
test -f ./releases/v1.env
test -f ./releases/v2.env
test -s ./secrets/db_password.txt

docker compose version
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker image inspect rollback-demo-api:2.0 --format '{{.Id}}'

docker compose --env-file releases/v1.env config -q
docker compose --env-file releases/v2.env config -q
~~~

Trong shell tương tác, các lệnh `test` chỉ trả exit code, không tự dừng terminal. Trong script CI cần dùng `set -e` hoặc kiểm tra từng bước để không tiếp tục khi thiếu image/secret.

### So sánh hai mô hình đã render

~~~bash
docker compose --env-file releases/v1.env config
docker compose --env-file releases/v2.env config
~~~

Tìm trong phần `services.api`:

| Trường | V1 | V2 |
| --- | --- | --- |
| `image` | `rollback-demo-api:1.0` | `rollback-demo-api:2.0` |
| `EXPECTED_RELEASE` | `1.0` | `2.0` |
| `RESPONSE_FORMAT` | `classic` | `structured` |
| `ports` | Host loopback `18080` → 8000 | Giữ nguyên |
| `DB_HOST` | `db` | `db` |
| `db`, network, secret, volume | Giữ nguyên | Giữ nguyên |

**Đây là hợp đồng compatibility của lab**. Nếu mô hình v1 tình cờ có image v2 nhưng `EXPECTED_RELEASE=1.0`, hãy dừng trước khi deploy; `docker compose config -q` chỉ xác minh cấu trúc, không hiểu rằng hai giá trị về nghiệp vụ phải đi cùng nhau.

### Check image local không chứng minh tag không bị ghi đè

`docker image inspect rollback-demo-api:1.0` xác nhận image tồn tại trên Engine hiện tại. Nó **không** chứng minh image đó chính là image đã chạy trước khi upgrade nếu tag vừa bị gán lại. Với hệ thống thật, cần so digest/ID trong release record đã lưu tại thời điểm phê duyệt với giá trị đang chuẩn bị triển khai.

### Không xuất secret ra log khi kiểm tra

File `secrets/db_password.txt` chỉ cần được xác nhận tồn tại/không rỗng; **không chạy `cat` để đưa nội dung vào CI log**. `docker compose config` có thể in đường dẫn secret và những environment khác, nên output trong production cần được xử lý như dữ liệu có thể nhạy cảm.

## 8. Triển khai v1 và ghi nhận baseline

### 8.1. Dựng stack bằng bộ release v1

~~~bash
docker compose --env-file releases/v1.env up -d --wait db api
docker compose --env-file releases/v1.env ps -a
docker compose --env-file releases/v1.env logs --tail=50 api
docker compose --env-file releases/v1.env logs --tail=50 db
~~~

Ở Compose CLI hỗ trợ `--wait`, lệnh đợi service ở trạng thái running/healthy; nếu CLI cũ không hỗ trợ, dùng `up -d db api` và kiểm tra `ps`/`logs`/`curl` thủ công. PostgreSQL có thể khởi tạo lần đầu, cần một khoảng thời gian trước healthcheck PASS.

Không xem `--wait` là một canary test toàn diện: nó dựa trên running/healthy, còn các request nghiệp vụ chưa được kiểm thử.

### 8.2. Smoke test từ host

~~~bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
~~~

Kỳ vọng `/info` trả ý nghĩa tương đương:

~~~json
{
  "image_release": "1.0",
  "expected_release": "1.0",
  "response_format": "classic",
  "release_compatible": true,
  "db_tcp_reachable": true
}
~~~

Và `/payload`:

~~~json
{"value": "ready"}
~~~

Đây là **contract v1** của lab. Một client cũ kiểm tra key `value` trực tiếp sẽ đọc được.

### 8.3. Ghi lại hiện trạng trước khi nâng cấp

~~~bash
docker compose --env-file releases/v1.env ps -q api
docker compose --env-file releases/v1.env images
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker compose --env-file releases/v1.env ps -a
~~~

Ghi lại trong release record có kiểm soát: image ID/digest, phiên bản file cấu hình/commit, project name, Docker context/host, thời điểm, kết quả smoke test, các secret reference cần thiết và trạng thái schema tương thích. Không dán nguyên `docker inspect` vào ticket nếu nó có thể chứa environment nhạy cảm.

**Thực hành release tốt:** đánh dấu v1 là **last known good** chỉ sau khi các bài smoke/integration tests cần thiết đã PASS. “Image trước đó” chưa chắc là “bản cuối tốt”; nếu v1 đã lỗi, rollback về v1 có thể không giúp phục hồi.

## 9. Nâng cấp v2 trên cùng một Compose project

### 9.1. Kiểm tra trước thay đổi

Trước khi dùng v2, xác nhận:

- Image v1 **vẫn còn** local hoặc truy cập được từ registry; không prune nó.
- File `releases/v1.env` được giữ nguyên và có thể render lại.
- Image v2 và `releases/v2.env` là một cặp được kiểm thử.
- Migration/schema/database contract vẫn cho phép v1 hoạt động nếu cần quay lại.
- Secret vẫn hợp lệ với cả hai image, hoặc có cách chuyển tiếp credential an toàn.
- Có kế hoạch về ngắt dịch vụ khi API single replica bị recreate.
- Có người/quy tắc quyết định rollback và các chỉ số phải quan sát.

### 9.2. Triển khai v2

~~~bash
docker compose --env-file releases/v2.env config -q
docker compose --env-file releases/v2.env up -d --wait api
docker compose --env-file releases/v2.env ps -a
docker compose --env-file releases/v2.env logs --tail=50 api
~~~

Vì `image` và `environment` của API thay đổi, Compose sẽ yêu cầu điều chỉnh service container cho mô hình v2; thông thường API bị **recreate**. DB/config của `db` trong lab không thay đổi, volume database vẫn được giữ.

Lưu ý: lệnh `up -d --wait api` vẫn có thể xử lý dependency theo `depends_on`/chọn service và chính sách Compose. **Không hứa mọi triển khai luôn chỉ thao tác API** nếu mô hình chung hoặc dependency cũng đã thay đổi. Đọc trạng thái/ID trước và sau để biết điều gì thực sự xảy ra.

### 9.3. Kiểm tra v2

~~~bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
~~~

`/info` kỳ vọng:

~~~json
{
  "image_release": "2.0",
  "expected_release": "2.0",
  "response_format": "structured",
  "release_compatible": true,
  "db_tcp_reachable": true
}
~~~

`/payload`:

~~~json
{"data": {"value": "ready"}}
~~~

**Điểm phải nhận ra:** cả hai release có thể **healthy**, nhưng shape JSON khác nhau. Nếu client ngoài Docker vẫn dùng `response["value"]` và chưa hỗ trợ `response["data"]["value"]`, deploy v2 có thể làm client lỗi **trong khi `docker compose up --wait` vẫn thành công**. Đây là lý do rollout cần smoke test/contract test từ phía consumer, không chỉ HTTP 200 trên health endpoint.

### 9.4. Khi nào chọn rollback?

Các tín hiệu có thể đặt làm rollback trigger:

| Tín hiệu | Nguồn kiểm tra | Quyết định |
| --- | --- | --- |
| API healthcheck unhealthy | `ps`, inspect health, logs | Xem setup/dependency; rollback nếu v2 không phục hồi theo ngưỡng. |
| Lỗi HTTP/5xx tăng sau release | Proxy/monitoring | So baseline, xác định phạm vi, cân nhắc rollback. |
| Client cũ không đọc được JSON mới | Consumer contract/integration test | V2 có regression về giao thức; rollback khi dữ liệu vẫn tương thích. |
| Latency p95/p99 tăng mạnh | Metrics/traces | Kiểm tra CPU/memory/DB/load trước khi quyết định. |
| PostgreSQL data/schema đã có thay đổi phá v1 | Migration report/compatibility tests | **Không rollback mù quáng**; cân nhắc roll-forward/hotfix hoặc recovery được duyệt. |
| Security defect ở v1 | Security review | Không quay lại image lỗi bảo mật nghiêm trọng nếu có giải pháp an toàn hơn. |

## 10. Quay lui: chọn lại **cả image v1 lẫn config v1**

Giả sử v2 không tương thích client cũ trong lab. Vì lab không có migration SQL phá v1, có thể quay lại cặp v1.

### 10.1. Xác nhận artifact và render trước rollback

~~~bash
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker compose --env-file releases/v1.env config -q
docker compose --env-file releases/v1.env config
~~~

Đối chiếu những trường release-critical: image đúng `1.0`, `EXPECTED_RELEASE=1.0`, `RESPONSE_FORMAT=classic`, host port vẫn 18080, network/secret/volume không bị thay đổi ngoài ý muốn.

**Không chỉ đổi một lệnh shell thành `APP_IMAGE=rollback-demo-api:1.0` trong khi vẫn dùng release v2.** Khi đó, `EXPECTED_RELEASE` và `RESPONSE_FORMAT` có thể còn theo v2: v1 image sẽ bị ghép với config sai.

### 10.2. Recreate API với bản v1

~~~bash
docker compose --env-file releases/v1.env up -d --wait api
docker compose --env-file releases/v1.env ps -a
docker compose --env-file releases/v1.env logs --tail=50 api
~~~

Compose đối chiếu mô hình hiện tại với release v1 và khởi động lại service API theo image/config v1 khi thay đổi đòi recreate.

**Không dùng `docker compose restart api` như một cách rollback image:** restart giữ container đã tạo, không tự đọc image khác/áp environment mới từ release file. Cần `up`/recreate theo cấu hình release cũ.

### 10.3. Xác minh sau rollback

~~~bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
docker compose --env-file releases/v1.env ps -a
~~~

Kỳ vọng `/info` trở lại `image_release=1.0`, `response_format=classic`, `release_compatible=true`, DB TCP còn reachable. `/payload` trở lại:

~~~json
{"value": "ready"}
~~~

Chỉ kết luận rollback hoàn tất sau khi **image/config đúng, health PASS, API contract v1 PASS và luồng nghiệp vụ quan trọng được xác minh**. Một câu lệnh `up` exit 0 chưa đủ để nói tất cả client đã hồi phục.

### 10.4. Không xóa PostgreSQL volume

~~~bash
docker compose --env-file releases/v1.env ps -a
docker volume ls --filter "label=com.docker.compose.project=rollback-single-host-lab"
~~~

Dữ liệu PostgreSQL lưu trong `db_data` vẫn thuộc cùng Compose project. Quay lui API không restore DB snapshot, không xóa volume và không đảo các side effects do v2 tạo. Nếu v2 đã ghi dữ liệu không tương thích v1, **lệnh rollback ở trên có thể thất bại dù mọi container đều chạy được**.

**Không chạy `docker compose down --volumes` để “reset cho v1 sạch”.** Trên hệ thống có dữ liệu thật, thao tác đó có thể làm mất dữ liệu không thể tự phục hồi.

## 11. Thử nghiệm không phá hủy: image v1 ghép nhầm config v2

Mục tiêu là nhận ra **mô hình Compose hợp lệ về cú pháp vẫn có thể sai hợp đồng phiên bản**. Trong shell POSIX, chỉ render cấu hình sau, **không triển khai**:

~~~bash
EXPECTED_RELEASE=2.0 \
  docker compose --env-file releases/v1.env config
~~~

Biến `EXPECTED_RELEASE` trong shell có thể được Compose ưu tiên hơn giá trị trong file `--env-file`. Mô hình hiệu lực trở thành:

~~~text
Image:            rollback-demo-api:1.0
IMAGE_RELEASE:    1.0 (được bake vào image)
EXPECTED_RELEASE: 2.0 (được cấp từ shell)
RESPONSE_FORMAT:  classic (từ v1.env)
~~~

Nếu tạo container với cặp này, hàm `config_compatible()` trong API sẽ trả `False`, `/health` trả 503 mặc dù PostgreSQL có thể healthy. Cấu hình hợp lệ nhưng **release pair không tương thích**.

Cần nhớ:

- `docker compose config -q` xác minh cấu trúc, không chứng minh image và các cờ nghiệp vụ phải khớp nhau.
- Có thể xảy ra override shell ngoài ý muốn do terminal hoặc biến của runner CI.
- Không cần thực sự triển khai một cặp lỗi để thấy vấn đề; so model là bước chặn rủi ro sớm.
- Với PowerShell, nếu muốn tái hiện, phải lưu/khôi phục environment của phiên shell theo quy trình và không để override tồn tại khi triển khai production.
- Ở hệ thống thật, phải có **compatibility tests** giữa image, config, secret references, DB schema và consumer contract, không chỉ một check về số version.

### Bài học từ `/payload`

Ở lab v2, `/health` có thể trả 200 nhưng `/payload` chuyển từ `{"value":"ready"}` sang `{"data":{"value":"ready"}}`. Một client cũ chỉ hiểu key `value` vẫn có thể lỗi. Đó là **regression về hợp đồng HTTP**, không nhất thiết do network, DB hoặc Docker.

Không nên thiết kế production để cố ý phá backward compatibility như lab. Giải pháp thực tế là version API, duy trì adapter, additive changes hoặc phối hợp consumer rollout; **rollback chỉ là đường phục hồi** khi thay đổi chưa tương thích được phát hiện.

## 12. Cấu hình release thực tế lớn hơn một file env

Hai file `releases/v1.env` và `releases/v2.env` đủ cho lab vì `compose.yaml` không đổi. Trong ứng dụng thật, giữa hai release còn có thể thay:

- `command`, `entrypoint` hoặc startup arguments.
- Host port, Nginx/reverse-proxy upstream, public routing.
- File được mount vào container, target path, quyền đọc/ghi.
- Network membership, aliases, DNS/service names.
- Healthcheck, stop grace period và restart policy.
- Redis/broker endpoint, TLS trust bundle, certificate references.
- Resource limits, user/UID/GID, capabilities.
- Tên/version secret hoặc cách ứng dụng tiêu thụ secret.
- Các dependent service có image riêng.

Vì vậy, **không được chỉ giữ image tag và vài biến environment** khi những thành phần trên cũng đã thay đổi.

### Ghi release record có thể tái hiện

| Thành phần | Dữ liệu nên lưu | Lý do |
| --- | --- | --- |
| Release ID | ID bất biến, thời điểm, người phê duyệt | Phân biệt bản vừa deploy với last-known-good. |
| Artifact | Digest thực cho từng image thay đổi | Tránh mutable tag và rebuild ngẫu nhiên. |
| Compose source | Git commit + danh sách và thứ tự `-f` | Phục dựng chính xác mô hình đã deploy. |
| Configuration | Version/hash của file cấu hình không nhạy cảm | Đưa app về đúng hành vi cũ. |
| Secrets | Reference/version/permission, **không plaintext** | Có lại quyền truy cập cần thiết khi rollback. |
| Database | Migration/schema compatibility window | Kiểm tra code cũ còn đọc được DB sau v2. |
| Runtime | Host/context/platform, Compose/Engine capability | Tránh thiếu driver, image platform hoặc option. |
| Verification | Health, contract, integration tests đã PASS | Xác định bản last-known-good có bằng chứng. |
| Retention | Registry/image cache và ngày hết hạn | Không để cleanup xóa bản cần quay lui. |
| Rollback plan | Lệnh, phạm vi, trigger, approver | Tránh thao tác phá dữ liệu trong incident. |

Ví dụ một bản ghi release **minh họa**, không phải file Compose chạy trực tiếp:

~~~yaml
release_id: prod-2026-11-30.1
api:
  image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
compose:
  git_commit: REPLACE_WITH_REAL_COMMIT
  files:
    - compose.yaml
    - compose.prod.yaml
config:
  version: config-2026-11-30.1
secrets:
  refs:
    - db-credential-version-approved
database:
  schema_compatibility: v1-and-v2
verification:
  health: pass
  consumer_contract: pass
~~~

Digest/commit trong ví dụ là placeholders. Production phải dùng giá trị thật từ quá trình build/registry đã được kiểm chứng, đồng thời quản trị version của file Compose và release record bằng quyền phù hợp.

### Với nhiều file Compose, thứ tự và revision đều quan trọng

Ví dụ:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  --env-file releases/v1.env \
  config
~~~

Nếu v1 từng dùng một revision của `compose.prod.yaml` khác v2, việc chỉ thay `APP_IMAGE` không khôi phục các mounts, networks hoặc commands cũ. Phải lấy **đúng snapshot Compose config từng release**.

Compose merge theo luật của từng loại trường, không “file sau thay nguyên service trước”. Một mapping `environment` có thể giữ key cũ; một danh sách `ports` có thể tích lũy thêm binding khác. Do đó khi quay lui, đọc **`docker compose config` của toàn bộ bộ file cuối**, không kiểm tra riêng một override.

**Bảo mật:** `config` có thể hiển thị environment values nhạy cảm. Dùng nó trong phạm vi quyền phù hợp; khi lưu artifact/báo cáo, phải redact. Không commit secrets vào Git chỉ vì muốn giữ release record đầy đủ.

## 13. Rollback trên một host không tự là zero-downtime

Với một API replica, `docker compose up -d api` có thể dừng và recreate container để đổi image/config. Trong thời gian đó:

- Có thể chưa có process nào nhận kết nối ở cổng đích.
- HTTP request hoặc job đang chạy có thể bị gián đoạn.
- Một reverse proxy có thể còn giữ upstream IP của container đã bị recreate nếu không có cơ chế refresh phù hợp.
- Nếu image cũ không healthy, Compose không tự động “hoàn nguyên bản vừa chạy” như database transaction.
- Named volume vẫn tồn tại nhưng dữ liệu trong memory, transaction chưa commit hoặc job đang xử lý cần cơ chế retry/recovery riêng.

**`docker compose up -d --wait` không cam kết zero downtime.** `--wait` chờ running/healthy theo healthcheck; nó không tự triển khai canary, chuyển traffic atomic hoặc drain request.

### Giảm downtime bằng blue/green có thiết kế riêng

~~~mermaid
flowchart LR
    Client["Client"]
    Proxy["Reverse proxy :443<br/>stable ingress"]
    Blue["Blue API v1"]
    Green["Green API v2"]
    DB[("Shared PostgreSQL")]
    Client --> Proxy
    Proxy -->|"Active"| Blue
    Proxy -.->|"Candidate"| Green
    Blue --> DB
    Green --> DB
~~~

Một quy trình blue/green có thể:

1. Giữ API v1 phục vụ request qua reverse proxy.
2. Dựng API v2 trên một project/service/port nội bộ khác, tránh tranh cùng host port.
3. Kiểm tra health, contract, DB authentication/schema và workflow nghiệp vụ của v2.
4. Chuyển upstream của reverse proxy sau khi v2 đạt tiêu chí, đồng thời xử lý in-flight requests.
5. Nếu phát hiện lỗi, chuyển traffic về v1 khi dữ liệu vẫn tương thích.
6. Giữ v1 tới hết rollback window, rồi mới dọn theo chính sách.

**Điều kiện bắt buộc:** v1 và v2 có thể cần truy cập **cùng DB**, do đó schema/data phải tương thích với cả hai trong giai đoạn chạy song song. Cũng phải có đủ CPU/RAM/disk cho hai releases, cấu hình external/shared network đúng và tránh hai container cùng publish một host port cố định.

Không thể biến lab một-replica thành blue/green bằng cách chỉ thêm `--scale api=2`: các replicas của cùng service thường dùng **cùng image/config**, trong khi blue và green là hai revisions khác nhau.

### Single host vẫn là một điểm lỗi chung

Nếu host mất disk, Docker daemon hỏng hoặc máy bị mất nguồn, cả hai bản cùng host đều có thể ngừng hoạt động. Rollback version không khắc phục host failure. Khả năng phục hồi host/data phải được thiết kế riêng với backup, recovery testing và nếu cần nhiều host/zone.

## 14. Vì sao giữ image cũ vẫn có thể không quay lui được?

| Tình huống | Rủi ro với v1 | Cách chủ động giảm rủi ro |
| --- | --- | --- |
| DB v2 xóa/đổi cột v1 sử dụng | V1 SQL lỗi | Expand–migrate–contract; không contract trước khi hết rollback window. |
| V2 ghi enum/payload mới | V1 không hiểu dữ liệu dù schema không đổi | Versioned data/event formats, dual reader/writer hoặc compatible writes. |
| Registry xóa digest v1 | Host khác hoặc host đã prune không pull được | Artifact retention theo release window, kiểm tra quyền pull. |
| Tag v1 bị ghi đè | Image được gọi “v1” đã khác nội dung | Pin digest, immutability policy, so release record. |
| Secret/token cũ đã bị thu hồi | V1 không xác thực được dependency | Rotation có overlap, versioned secret refs và test. |
| V2 đổi UID/GID hoặc mount path | V1 không đọc/ghi volume | Giữ metadata/mounts tương thích; migration quyền có kiểm soát. |
| V2 đổi DNS/service network | V1 không resolve `db` | Snapshot topology hoặc compatibility alias phù hợp. |
| V2 publish schema message mới | Worker v1 không xử lý được event | Compatibility matrix producer/consumer, replay/reconciliation. |
| V2 tạo external side effects | V1 không thể “undo” email/payment | Idempotency, transaction/outbox, reconciliation. |
| V1 có CVE nghiêm trọng | Quay lại có rủi ro bảo mật | Đánh giá hotfix/roll-forward thay vì tự động rollback. |
| Host disk gần đầy | Không đủ chỗ tải/chạy image cũ | Dự trù disk, đo và dọn đúng phạm vi, không xóa DB volume. |
| Project name thay | Compose gắn vào volume/network khác | Giữ `name`/`-p` chính xác khi triển khai và quay lui. |

### Secret và password database không đơn giản là một file env

Nếu PostgreSQL đã khởi tạo trong `db_data`, thay `POSTGRES_PASSWORD_FILE` không tự đổi password role SQL đã tồn tại. Khi cần rotation, dùng quy trình database/secret manager phù hợp. Không xóa volume để “đổi lại mật khẩu” vì đây là dữ liệu bền vững và có thể chứa giao dịch thật.

Không lưu plaintext password, access token hoặc private key vào release env files được commit. Release record chỉ nên lưu **tham chiếu/phiên bản secret** và chính sách quyền cần thiết, còn giá trị được cấp từ kênh an toàn.

### Khác biệt image cũ và bản thực sự tốt

Image cũ nhất còn trên host chưa chắc là phiên bản tốt. Nên ghi **last-known-good** dựa trên smoke/contract tests và dữ liệu hoạt động, không tự động chọn tag có số nhỏ nhất. Khi v1 có bug bảo mật hoặc schema đã bị phá, rollback về nó có thể làm sự cố nghiêm trọng hơn.

## 15. Runbook: quyết định quay lui hay sửa tiến

Một incident runbook nên có **cửa chặn** về tương thích, không tự chạy rollback khi thiếu bằng chứng.

~~~mermaid
flowchart TD
    A["Phát hiện regression sau v2"]
    B["Thu metrics, logs, config<br/>redact secrets"]
    C{"V1 image và config<br/>còn truy cập được?"}
    D["Khôi phục artifact<br/>hoặc chuẩn bị roll-forward"]
    E{"DB/data/secret/client<br/>còn tương thích V1?"}
    F["Không rollback mù:<br/>hotfix / roll-forward / recovery được duyệt"]
    G["Render và kiểm tra release V1<br/>đúng -f / --env-file / project"]
    H["up -d --wait với V1<br/>theo kế hoạch downtime"]
    I["Health + contract + DB + metrics<br/>và logs"]
    J{"Phục hồi?"}
    K["Ghi release record<br/>và postmortem"]
    L["Escalate, chẩn đoán khác biệt"]
    A --> B --> C
    C -->|"Không"| D --> L
    C -->|"Có"| E
    E -->|"Không / không chắc"| F --> L
    E -->|"Có"| G --> H --> I --> J
    J -->|"Có"| K
    J -->|"Không"| L
~~~

### Trước khi triển khai v2

- Ghi rõ v1 đang chạy image digest/ID nào, cấu hình nào và container thuộc project/context nào.
- Xác minh registry/local còn v1 và có quyền pull; không để cleanup xóa v1 trước khi hết rollback window.
- Lưu snapshot của Compose file, release env, cấu hình ứng dụng và secret references **không chứa plaintext**.
- Xác nhận DB migrations v2 vẫn cho phép v1 đọc/ghi dữ liệu nếu cần.
- Chụp backup có kiểm chứng theo policy khi migration có rủi ro; xác định rõ restore có thể gây mất dữ liệu mới.
- Chạy test v2 có cả health, contract/consumer, database compatibility và đường đi nghiệp vụ.
- Đặt metric/error threshold và người có quyền quyết định rollback.
- Lập kế hoạch graceful shutdown, traffic switchover hoặc downtime cho một host.

### Khi v2 lỗi

1. Ghi thời điểm, triệu chứng, tỷ lệ lỗi, ảnh hưởng khách hàng và kết quả health/contract tests.
2. Thu log/metrics/container status của v2 trước khi recreate; không in secrets.
3. Phân biệt lỗi do v2 với host/DB/network/secret dùng chung.
4. Xác định image/config **last-known-good thực sự**, không chọn ngẫu nhiên một tag cũ.
5. Kiểm tra khả năng v1 chạy trên **DB hiện tại**, không phải DB trước upgrade.
6. Nếu tương thích, render v1 và thực hiện rollback có kế hoạch.
7. Nếu không tương thích, dừng việc rollback mù quáng; chọn roll-forward/hotfix hoặc recovery đã được duyệt.
8. Sau thay đổi, kiểm tra health, SQL/auth, contract, metrics, logs và business workflows.
9. Ghi release record, tác động, kết quả và bước ngăn tái diễn.

### Một lời cảnh báo về tự động hóa

Không xây một vòng lặp tự động kiểu v2 unhealthy → rollback v1 → v1 unhealthy → redeploy v2 vô hạn. Nếu nguyên nhân là schema DB hoặc credentials chung, vòng lặp chỉ làm thêm downtime. Automation cần điều kiện compatibility, giới hạn retry, backoff và điểm escalation.

## 16. Kiểm tra release bằng CI/CD trước khi cho phép rollback

CI/CD nên biến điều kiện “quay lui được” thành **các phép kiểm tra có bằng chứng**, thay vì một lời hứa trong hướng dẫn deploy.

### Các gate trước khi promote release

~~~text
Build image từ source và dependencies đã kiểm soát
  ↓
Unit tests, integration tests, security/provenance scan
  ↓
Push image, ghi digest thật và khóa retention
  ↓
Tạo release manifest image + config version + secret refs
  ↓
Kiểm tra DB/schema và consumer backward compatibility
  ↓
Triển khai canary/staging hoặc kiểm thử có kiểm soát
  ↓
Promote release trên host, verify và quan sát
  ↓
Ghi last-known-good và giữ bản cũ trong rollback window
~~~

**Giữ bản cũ** là một hành động có quyền sở hữu rõ ràng. Nếu pipeline tự dọn image cũ sau khi deploy, một file release v1 còn trong Git vẫn có thể không giúp bạn chạy v1.

### Kiểm tra mẫu trong lab

~~~bash
docker compose --env-file releases/v1.env config -q
docker compose --env-file releases/v2.env config -q
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker image inspect rollback-demo-api:2.0 --format '{{.Id}}'
~~~

Tất cả chỉ mới là kiểm tra **cấu hình và sự tồn tại image**. Với production, phải so digest thực với release record, kiểm tra registry retention, bảo đảm credential pull có hiệu lực và chạy integration/contract tests.

Nếu dùng registry:

- Có thể pull image theo digest đã phê duyệt trước khi thay container, giúp phát hiện lỗi quyền/registry sớm.
- Không dùng một mutable tag làm nguồn “version cũ chắc chắn” khi cleanup/push có thể gán lại.
- Đừng chạy `docker compose up --build` để tái tạo image cũ từ source trong incident mà chưa kiểm chứng build reproducibility.
- Giữ SBOM/provenance/chữ ký image theo chính sách; image cũ không tự đồng nghĩa image an toàn.
- Nếu host có khả năng offline, lưu một phương án artifact cache/archive được kiểm chứng và bảo vệ phù hợp; bản sao file cấu hình không thay image bytes.

### Ví dụ pipeline shell tối giản, không tự rollback dữ liệu

~~~sh
#!/bin/sh
set -eu

RELEASE_ENV="releases/v2.env"

# Nên chạy trong release job riêng cho một Compose project đã được khóa.
docker compose --env-file "$RELEASE_ENV" config -q

# Thao tác này có thể recreate API; cần kế hoạch downtime.
docker compose --env-file "$RELEASE_ENV" up -d --wait api

# Kiểm tra health chỉ là một gate, không thay integration contract tests.
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
~~~

**Đây là skeleton để giải thích thứ tự**, không phải script deploy production hoàn chỉnh: thiếu cơ chế lock, timeout, rollback decision, semantic assertion cho payload, thu log và xử lý lỗi khi script bị hủy. Khi `set -e` gặp thất bại, script dừng, **không tự khôi phục v1**. Đó là lựa chọn cố ý: khi chưa kiểm tra data compatibility, tự động rollback có thể làm sự cố nặng hơn.

Ở môi trường thật, phải bổ sung test xác minh shape/content của `/payload` theo client contract, chứ không chỉ kiểm tra HTTP status với `curl -f`.

### Không để hai pipeline cùng thay một Compose project

Nếu hai CI jobs đồng thời deploy v1 và v2 vào cùng `name`/`-p`, chúng có thể recreate cùng service lẫn nhau. Cần serializing lock, deployment environment protection hoặc cơ chế orchestration của hệ thống CI. Cũng không dùng chung project name cho integration tests tạm và production; một lệnh `down` từ test có thể tác động nhầm production nếu trỏ vào cùng Engine/project.

## 17. Điều tra theo triệu chứng sau deploy hoặc rollback

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm chứng và xử lý |
| --- | --- | --- |
| Rollback `up` báo image không tồn tại | Registry xóa, host prune, sai tên hoặc auth | So release digest, quyền pull/cache, retention policy. |
| Image tag là v1 nhưng code hành xử như v2 | Tag đã bị ghi đè hoặc source build không đúng | So image ID/digest với record last-known-good. |
| `docker compose restart api` vẫn dùng v2 | Restart container cũ; không thay image/config | Chạy `up -d` với đúng release pair và inspect. |
| `config -q` PASS nhưng `/health` 503 | Cặp image/config sai hoặc DB không tới được | `config`, `/info`, `ps`, logs, DB health. |
| `/health` 200 nhưng client cũ lỗi | V2 phá API contract, case giống `/payload` | Chạy consumer contract tests và so response shape. |
| V1 đọc DB lỗi sau rollback | Migration v2 phá schema hoặc dữ liệu | Dừng rollback nếu không an toàn; hotfix/roll-forward/recovery. |
| DB từ chối password sau đổi release | Secret/role không đồng bộ | Kiểm tra secret references và DB credential rotation. |
| API không thấy `db` | Network, DNS/service alias hoặc config sai | So runtime networks, `DB_HOST`, inspect, `config`. |
| Volume dường như mất sau rollback | Đổi project name hoặc volume mapping | Kiểm tra `name`, `-p`, mounted volume thật; đừng tạo DB mới vội. |
| Port 18080 báo already allocated | Host process/project khác dùng port | `ps`/port mapping, giữ ingress endpoint nhất quán. |
| V1 container chạy nhưng lỗi quyền ghi | UID/GID/mount target thay giữa releases | Inspect mounts, ownership, data compatibility. |
| V1 không xử lý message v2 | Broker/event schema không backward-compatible | Kiểm tra producers/consumers, schema version, queue backlog. |
| API bị ngắt trong recreate | Single replica không có rolling transition | Dùng proxy/drain/blue-green nếu yêu cầu availability. |
| Cấu hình release đúng nhưng container cũ vẫn chạy | `up` chọn project/Engine khác hoặc chưa recreate | `docker context show`, `ps -q`, image ID, labels. |
| Container cũ biến mất cùng logs | Recreate/cleanup đã xóa container | Thu logs trước rollout; log shipping theo policy. |
| Rollback không cải thiện lỗi | Lỗi chung ở DB, host disk, secret, network | Phân biệt ứng dụng với dependency; giữ bằng chứng. |
| DB khỏe nhưng record của v2 không đọc được | Dữ liệu/encoding/enum mới vượt khả năng v1 | Data compatibility tests, roll-forward hoặc reconciliation. |
| Rollback tag v1 làm tăng security risk | Bản cũ chứa CVE nghiêm trọng | Đánh giá nguy cơ, hotfix hoặc mitigation thay vì mặc định rollback. |

### Chuỗi đọc trạng thái trước khi thay container

~~~bash
docker context show
docker compose --env-file releases/v2.env config -q
docker compose --env-file releases/v2.env config
docker compose --env-file releases/v2.env ps -a
docker compose --env-file releases/v2.env images
docker compose --env-file releases/v2.env logs --tail=100 api
docker compose --env-file releases/v2.env logs --tail=100 db
docker compose --env-file releases/v2.env ps -q api
~~~

Chỉ khi đã có đủ thông tin mới quyết định chuyển về v1:

~~~bash
docker image inspect rollback-demo-api:1.0 --format '{{.Id}}'
docker compose --env-file releases/v1.env config -q
docker compose --env-file releases/v1.env up -d --wait api
docker compose --env-file releases/v1.env ps -a
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/info
curl -fsS http://127.0.0.1:18080/payload
~~~

Các lệnh này dùng **đúng lab**. Nếu production sử dụng nhiều file `-f`, `-p`, profiles hoặc Docker context khác, phải nhất quán trong tất cả các lệnh. Không đăng raw `docker compose config`/`docker inspect` lên kênh công khai khi có thể chứa cấu hình hoặc credential nhạy cảm.

## 18. Dọn lab sau khi đã giữ đủ bằng chứng

Kết thúc bài, nếu muốn gỡ container và network thuộc đúng project:

~~~bash
docker compose --env-file releases/v1.env down
docker volume ls --filter "label=com.docker.compose.project=rollback-single-host-lab"
docker image ls rollback-demo-api
~~~

Theo mặc định, `down` không tự xóa named volume `db_data`; image local cũng có thể còn để tái triển khai. Nếu chạy:

~~~bash
docker compose --env-file releases/v1.env down --volumes
~~~

named volume có thể bị xóa cùng dữ liệu PostgreSQL. **Không thực hiện điều đó với dữ liệu quan trọng** và không dùng nó để “giải quyết lỗi rollback”. Nếu thật sự muốn reset một lab hoàn toàn tạm, phải xác nhận đúng tên project/volume, có quyền xóa và chấp nhận mất dữ liệu.

### Project identity là một phần của tính tương thích

V1 và v2 trong lab cố ý giữ:

~~~yaml
name: rollback-single-host-lab
~~~

Nếu vô tình dùng `docker compose -p rollback-v1 up ...` trong khi v2 thuộc project `rollback-single-host-lab`, Compose có thể tạo một **project khác** với container/network/volume khác. Một database xuất hiện trống có thể là do bạn đang nhìn vào **named volume mới** chứ không phải dữ liệu cũ bị xóa. Trước khi restore hay sửa DB, luôn xác minh project và mount thật.

### Release đã hoàn tất không có nghĩa được xóa artifact cũ ngay

Sau khi v2 chạy ổn, chỉ xóa image/config v1 khi **rollback window đã đóng theo chính sách** và đã kiểm tra không có consumer/migration chưa tương thích. Một số hệ thống cần giữ nhiều release gần đây để xử lý regression phát hiện muộn; thời gian retention phải dựa trên rủi ro, disk budget và yêu cầu audit.

## 19. Checklist thực hành trước mỗi deployment

~~~text
[ ] Release trước đã được xác nhận là last-known-good, không chỉ là tag cũ.
[ ] Có digest/image ID của phiên bản cũ và đủ quyền pull hoặc cache.
[ ] Registry/host retention chưa xóa artifact trong rollback window.
[ ] Đã giữ đúng Compose revision, thứ tự -f, profile, project và Docker context.
[ ] Đã lưu snapshot cấu hình, release env và config file mounts không nhạy cảm.
[ ] Secret references/versions còn hợp lệ; không lưu plaintext trong manifest.
[ ] DB schema và dữ liệu có thể đọc bởi bản cũ trong cửa sổ rollback.
[ ] Migration phá schema được hoãn đến khi đóng cửa sổ rollback.
[ ] Đã xem rủi ro message format, object storage và external side effects.
[ ] Dữ liệu có backup/recovery plan, không đánh đồng backup với rollback app.
[ ] Đã render docker compose config cho cả release trước và release mới.
[ ] Đã kiểm tra image digest, security và platform compatibility.
[ ] Có smoke/consumer contract tests, không chỉ healthcheck.
[ ] Có ngưỡng metrics và người chịu trách nhiệm quyết định rollback.
[ ] Single-host downtime hoặc blue/green được nêu rõ và thử nghiệm.
[ ] Có đủ CPU/RAM/disk để giữ các release cần thiết.
[ ] Biết cách thu logs trước khi recreate và redact secrets.
[ ] Không dùng docker compose restart để đổi image.
[ ] Không dùng down --volumes để phục hồi release hay sửa lỗi config.
[ ] Có runbook roll-forward/hotfix nếu DB/data không thể rollback.
[ ] Deploy jobs được serialize; không có CI job khác dùng cùng project.
[ ] Sau rollback phải kiểm tra runtime image/config, DB, contract, metrics.
~~~

Checklist này dùng làm khung review. Với hệ thống nhiều người dùng thật, cần có thêm security/compliance, privacy, backup restore drills và quy trình approval cụ thể của tổ chức.

## 20. Bài tập thực hành

**Bài 1 — Release tuple.** Nêu ít nhất sáu thành phần cần giữ để quay lui một Compose stack API + DB. Vì sao chỉ nhớ `app:1.0` chưa đủ?

**Bài 2 — Tag và digest.** Vì sao `app:latest` và cả `app:1.0` không tự bất biến? Phân biệt registry digest, local image ID và Git commit.

**Bài 3 — Dựng lab.** Tạo `app/Dockerfile`, `app/server.py`, `compose.yaml`, `releases/v1.env`, `releases/v2.env` và file secret. Build hai image theo `RELEASE_VERSION` và ghi image IDs.

**Bài 4 — Render hai release.** Dùng `docker compose --env-file ... config` cho v1/v2. So image, `EXPECTED_RELEASE`, `RESPONSE_FORMAT`, ports, network và DB volume.

**Bài 5 — Triển khai v1.** Chạy v1 bằng `up -d --wait db api`. Gọi `/health`, `/info`, `/payload` và ghi nhận last-known-good.

**Bài 6 — Triển khai v2.** Dùng v2 release file và `up -d --wait api`. Vì sao `/health` PASS nhưng JSON contract thay đổi có thể làm client v1 thất bại?

**Bài 7 — Quay lui v1.** Dùng v1 release file và `up -d --wait api`. Xác minh `image_release=1.0`, `expected_release=1.0`, `response_format=classic` cùng payload cũ.

**Bài 8 — Ghép nhầm cấu hình.** Render v1 image với shell `EXPECTED_RELEASE=2.0`. Vì sao `config -q` vẫn có thể PASS? API demo sẽ trả mã gì ở `/health` nếu triển khai cấu hình này?

**Bài 9 — Restart.** Một đồng đội thay `APP_IMAGE` từ v2 về v1 rồi chạy `docker compose restart api`. Giải thích tại sao image/container chưa đổi và cách áp dụng đúng.

**Bài 10 — Registry retention.** Registry xóa artifact không còn active sau 24 giờ nhưng rollback window yêu cầu 7 ngày. Đề xuất policy artifact retention và phương án bảo vệ image digest.

**Bài 11 — Migration mở rộng.** V2 thêm cột nullable không bắt buộc cho v1. Cần kiểm tra gì để v1 vẫn chạy? Nếu v2 ghi một enum state mới mà v1 không biết thì sao?

**Bài 12 — Migration phá schema.** V2 drop một cột v1 truy vấn. Vì sao rollback code thất bại? Hãy viết các giai đoạn expand–migrate–contract với cửa sổ rollback cụ thể.

**Bài 13 — Database backup.** DB v2 đã ghi 100 giao dịch mới sau backup. Restore snapshot cũ có thể làm mất gì? Vì sao rollback app và restore DB là hai quyết định khác?

**Bài 14 — Secret rotation.** Token cũ của v1 đã bị thu hồi khi deploy v2. Hãy thiết kế thời gian overlap, reference và kiểm tra permission để có thể rollback mà không commit plaintext secrets.

**Bài 15 — Named volume.** `up` v1 có đưa `db_data` về snapshot v1 không? So `down` với `down --volumes` và giải thích hậu quả.

**Bài 16 — Project name.** Nếu v2 chạy với project `rollback-single-host-lab` nhưng v1 được gọi bằng `-p rollback-v1`, tại sao DB có thể trông như trống? Cách tìm đúng volume là gì?

**Bài 17 — Cấu hình nhiều file.** V2 đổi `command` và network, còn file env v1 chỉ đổi image. Vì sao v1 vẫn có thể lỗi? Hãy thiết kế một release record giữ cả thứ tự `-f` và Git commit.

**Bài 18 — Rebuild không bảo đảm.** Khi không còn v1 image, một người muốn chạy `docker build` lại từ commit cũ. Kể các lý do base image/dependency/toolchain có thể khiến image mới khác artifact v1.

**Bài 19 — Single host downtime.** Hãy mô tả khoảng ngắt khi Compose recreate một API replica và các bước reverse proxy/graceful shutdown có thể giảm tác động.

**Bài 20 — Blue/green.** Thiết kế hai phiên bản API song song trên một host với reverse proxy ổn định. Tại sao hai phiên bản phải cùng tương thích DB schema và tránh publish trùng host port?

**Bài 21 — Message compatibility.** V2 đã ghi event format mới vào broker; v1 consumer không hiểu. Rollback image sẽ xảy ra gì? Đề xuất event versioning hoặc dual-reader strategy.

**Bài 22 — Bảo mật.** V1 chứa CVE nghiêm trọng, v2 có bug nghiệp vụ. Bạn quyết định giữa rollback và roll-forward/hotfix dựa trên những dữ kiện nào?

**Bài 23 — Incident evidence.** Trước khi recreate v2, bạn sẽ thu log, health, metrics, digest, config và DB status ra sao để vẫn bảo vệ credentials?

**Bài 24 — CI gate.** Viết checklist kiểm tra image digest, config version, schema compatibility, registry retention, last-known-good và smoke/consumer tests. Vì sao `config -q` chưa đủ?

**Bài 25 — Runbook.** Viết kế hoạch thực thi rollback có: xác nhận old image/config, dữ liệu và secret tương thích, thao tác `up`, kiểm tra sau rollout, quyết định nếu rollback không an toàn, và nguyên tắc không xóa DB volume.

**Tiêu chí đạt:** bạn giữ được **image cũ có chứng cứ về nội dung** cùng **cấu hình tương thích**, hiểu Docker Compose không tự rollback DB hay external side effects; dùng đúng `--env-file`, `config` và `up` thay vì `restart` để lựa chọn release; phân biệt health với consumer contract; ngăn mutable tag/prune/sai project/xóa volume, và biết khi nào nên roll-forward thay vì rollback.

## Ghi nhớ

**Rollback trên một Docker host không chỉ là đổi tag về phiên bản trước.** Phải giữ một **release đã xác minh**: image digest/ID, Compose revision, bộ cấu hình phù hợp, tham chiếu secrets và bằng chứng dữ liệu/database còn tương thích. Khi nâng cấp, kiểm tra health lẫn hợp đồng nghiệp vụ; khi v2 lỗi, chỉ dùng `docker compose --env-file releases/v1.env up -d --wait api` để phục hồi v1 **sau khi** kiểm tra image/config cũ vẫn sẵn có và schema/data hiện tại còn an toàn cho v1. `restart` không cấp image/config mới; named volume PostgreSQL không quay ngược khi rollback app; các message/payment/external writes cũng không tự undo. Trên một host, recreate có thể gián đoạn dịch vụ và blue/green cần thiết kế riêng. **Không xóa DB volume, không prune mất image cũ, không tin mutable tag hoặc rebuild không kiểm chứng.** Khi rollback không còn an toàn vì data/schema/security, chọn roll-forward/hotfix hoặc recovery có phê duyệt, thay vì ép chạy code cũ trên trạng thái không tương thích.




