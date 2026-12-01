# Thiết kế cách thay thế bí mật và thu hồi giá trị cũ trong Docker Compose

Trong một stack Docker Compose, API có thể dùng token để gọi dịch vụ ngoài, worker cần mật khẩu database, còn reverse proxy sử dụng khóa riêng để thiết lập kết nối TLS. Những bí mật này **không nên tồn tại mãi mãi**. Chúng có thể hết hạn, bị nghi lộ, cần thay theo lịch hoặc phải thu hồi khi nhân sự, quyền truy cập và hệ thống tích hợp thay đổi.

Một lỗi phổ biến khi vận hành là **chỉ thay giá trị trong file `.env` hoặc file Compose secret rồi nghĩ credential cũ đã bị thu hồi**. Việc cập nhật file trên host, việc tiến trình container đọc được giá trị mới và việc hệ thống xác thực **không còn chấp nhận giá trị cũ** là **ba trạng thái khác nhau**. Thiếu một bước, hệ thống có thể mất kết nối hoặc vẫn để một khóa cũ còn hiệu lực.

Bài học thuộc chương **Configs và secrets** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là thiết kế **rotation (thay thế)** và **revocation (thu hồi)** một cách có thể kiểm chứng trong stack nhiều service có network, volume, biến môi trường, healthcheck và phụ thuộc khởi động. Phần thực hành dùng **token giả**, file-based Compose secrets và một API thử nghiệm để quan sát các giai đoạn chấp nhận khóa cũ/mới mà không in giá trị bí mật ra log.

## 1. Mục tiêu và ranh giới trách nhiệm

Sau bài này, bạn có thể:

1. Phân biệt **cấp credential mới**, **phân phối**, **kích hoạt**, **chuyển consumer**, **thu hồi credential cũ** và **dọn bản sao**.
2. Hiểu rõ bí mật nằm ở **nguồn cấp/quyền xác thực** (*authority*), ở **file/secret manager** và trong **bộ nhớ của tiến trình**, với những vòng đời riêng.
3. Thiết kế quá trình thay khóa theo **giai đoạn chồng lấn** để giảm gián đoạn khi hệ thống hỗ trợ hai khóa.
4. Xử lý trường hợp **không hỗ trợ nhiều credential** hoặc phải thu hồi ngay vì đã bị lộ.
5. Dùng Compose `secrets:` để cấp file cho đúng service, thay vì đưa mật khẩu vào `environment:` hay lệnh CLI.
6. Biết khi nào phải `docker compose up -d --force-recreate SERVICE`, khi nào cần ứng dụng tự reload và vì sao `restart` không phải cơ chế rotation hoàn chỉnh.
7. Kiểm tra **cả kết quả xác thực bằng khóa mới và việc khóa cũ bị từ chối**, thay vì chỉ nhìn service có trạng thái `healthy`.
8. Thiết kế checklist CI/CD, cảnh báo, audit log, rollback và ứng cứu khi nghi credential bị lộ.

**Phạm vi:** Docker Compose điều phối cấu hình, container, mạng và cơ chế cấp file secret. Compose **không phải** một hệ thống quản lý danh tính hay nhà cung cấp credential. Muốn **thu hồi thực sự** mật khẩu/token, phải thao tác với hệ thống phát hành/xác thực tương ứng (database, cloud IAM, API provider, PKI, secret manager hoặc application auth server).

## 2. Rotation khác revocation như thế nào?

| Khái niệm | Ý nghĩa | Ví dụ | Ai quyết định? |
| --- | --- | --- | --- |
| **Provision** | Tạo credential mới | Tạo API key B với quyền tối thiểu | API provider/secret authority |
| **Distribute** | Đưa credential mới tới nơi consumer có thể đọc | Cấp file secret mới cho worker | Secret manager, CI/CD và host provisioning |
| **Activate** | Dịch vụ bắt đầu dùng credential mới | Worker chuyển từ key A sang B | Ứng dụng + quy trình rollout |
| **Overlap** | Tạm thời chấp nhận A và B | Server cho phép hai key trong lúc chuyển đổi | Bên xác thực, nếu hỗ trợ |
| **Revoke** | Chấm dứt hiệu lực A tại nguồn xác thực | Vô hiệu hóa key A ở API provider | **Authority** chứ không phải `docker compose down` |
| **Retire/cleanup** | Xóa bản sao cũ không cần thiết | Xóa secret file A, artifact CI và bản sao có thể xử lý | Đội vận hành theo chính sách retention |

**Điểm mấu chốt:** *xóa file cũ* chỉ dọn một **bản sao**. Nếu token A vẫn được API provider chấp nhận, người đã có bản sao A vẫn có thể sử dụng nó. Ngược lại, nếu provider đã revoke A nhưng worker vẫn đọc A, worker có thể bị lỗi xác thực cho tới khi chuyển sang B.

### 2.1. Ba lớp trạng thái phải cùng đúng

```mermaid
flowchart LR
    A["Nguồn phát hành / nơi xác thực"] -->|"Tạo và cho phép B; thu hồi A"| B["Secret store hoặc file trên host"]
    B -->|"Compose cấp /run/secrets/..."| C["Container consumer"]
    C -->|"Đọc hoặc reload B"| D["Tiến trình dùng B"]
    D -->|"Gọi API/DB"| A
```

Một vòng thay khóa hoàn tất khi:

- **Authority:** B có hiệu lực, A đã bị thu hồi theo chính sách.
- **Phân phối:** các consumer còn hoạt động được cấp đúng B; không còn đường triển khai vô tình đưa A trở lại.
- **Tiến trình:** application/connection pool đã thật sự dùng B, không chỉ có file B trong filesystem.
- **Xác minh:** thao tác nghiệp vụ với B thành công; thử nghiệm kiểm soát bằng A bị từ chối hoặc có bằng chứng tương đương từ authority.
- **Lưu vết:** ghi lại phiên bản credential, thời điểm cắt chuyển và kết quả, **không ghi giá trị**.

## 3. Kiểm kê trước khi đổi bí mật

Không nên bắt đầu rotation bằng cách sửa đại một file. Trước tiên hãy xác định:

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Credential do hệ thống nào tạo và kiểm tra? | Xác định chỗ **thu hồi thật sự** |
| Có bao nhiêu consumer và replica? | Tránh sót container, job nền, CI runner hoặc môi trường cũ |
| Credential được đọc lúc startup hay mỗi request? | Quyết định cần reload, restart hoặc recreate |
| Authority có cho phép hai khóa cùng hoạt động không? | Quyết định có thể dùng giai đoạn overlap hay phải cutover chặt |
| Credential có scope, TTL, audience hoặc ngày hết hạn không? | Giảm rủi ro và hoạch định thời gian chuyển đổi |
| Có cache credential hoặc connection pool không? | Tránh trạng thái file đã mới nhưng kết nối vẫn dùng A |
| Có token đã ký, session hoặc JWT sống lâu không? | Revoke signing key không đồng nghĩa mọi token đã phát hành lập tức hết hiệu lực |
| Bí mật từng xuất hiện ở đâu? | Xác định log, Git, artifact, backup, image, clipboard cần xử lý |
| Đường rollback có tương thích với trạng thái đã thu hồi không? | Không “rollback” bằng cách kích hoạt lại khóa bị nghi lộ |

Ví dụ với một worker sử dụng PostgreSQL:

- **Authority** là database có role/mật khẩu đã được thiết lập.
- **Nguồn phân phối** có thể là secret manager hoặc file trên Docker host.
- **Consumer** là worker đọc file secret rồi kết nối qua hostname service `db`.
- **Volume** database lưu data directory, độc lập với file secret của worker.
- **Healthcheck** cho database có thể báo healthy ngay cả khi mật khẩu của worker đã sai.

Nếu bỏ bước kiểm kê, một thay đổi credential có thể làm `api` chạy được nhưng `scheduler`, `migration` hoặc một CI job dùng credential A tiếp tục thất bại.

## 4. Chiến lược ưu tiên: hai credential hoạt động trong cửa sổ ngắn

Khi authority cho phép tạo hai key hoặc hai danh tính có quyền tương đương, chọn chiến lược **phát hành B → chuyển consumer → thu hồi A**.

```mermaid
sequenceDiagram
    participant O as Operator / CI
    participant Auth as Nguồn xác thực
    participant C as Consumer Compose
    O->>Auth: Cấp key B (giới hạn quyền/TTL)
    Auth-->>O: Key B hoạt động, A vẫn hoạt động
    O->>C: Cấp B vào secret store/file
    O->>C: Reload hoặc recreate consumer
    C->>Auth: Thử thao tác bằng B
    Auth-->>C: Thành công
    O->>Auth: Thu hồi key A
    O->>Auth: Xác minh A không còn hợp lệ
    Auth-->>O: A bị từ chối
    O->>O: Dọn bản sao A và lưu audit không chứa secret
```

### 4.1. Các giai đoạn và điều kiện chuyển tiếp

| Giai đoạn | Authority chấp nhận | Consumer chủ động dùng | Điều kiện hoàn thành |
| --- | --- | --- | --- |
| S0 — Trước rotation | **A** | A | Có baseline thành công |
| S1 — Cấp mới | **A + B** | A | B được tạo, scope/TTL đúng, quyền được kiểm chứng |
| S2 — Chuyển dần | **A + B** | Một số A, một số B | Toàn bộ replica/job được theo dõi; có cửa sổ an toàn |
| S3 — Hoàn tất chuyển | **A + B** | **B** | Smoke/integration test B pass; không còn consumer A |
| S4 — Thu hồi | **B** | B | A bị authority từ chối, B tiếp tục pass |
| S5 — Dọn dẹp | **B** | B | Xóa bản sao A không cần thiết, cảnh báo/audit hoàn tất |

**Đặt thời hạn cho overlap.** Khoảng chồng lấn càng dài, credential A càng tiếp tục là rủi ro. Nhưng thu hồi A quá sớm có thể làm các replica/job còn dùng A gián đoạn. Thời lượng cần dựa vào quy mô rollout, độ trễ quan sát, TTL của client cache, thời gian xử lý job và mức độ nhạy cảm.

**Chỉ dùng overlap khi A chưa bị nghi xâm phạm và chính sách cho phép.** Nếu A có dấu hiệu bị lộ, mục tiêu đầu tiên là giảm thời gian kẻ tấn công sử dụng được A; xem phần ứng cứu khẩn cấp bên dưới.

### 4.2. Đừng tái sử dụng một tên key mà thiếu lịch sử phiên bản

Trong registry/secret store, giữ thông tin không nhạy cảm như:

- `credential_id` hoặc version: `payment-api-2026-11`.
- Chủ sở hữu, môi trường, service sử dụng, scope, thời điểm tạo và hết hạn.
- Trạng thái `issued`, `active`, `deprecated`, `revoked`.
- Kế hoạch rollback, liên hệ trực vận hành và audit ID.

**Không ghi chính giá trị token/mật khẩu** vào issue, Git commit, dashboard, label container hoặc log. Một nhãn version thường đủ để chẩn đoán service đang dùng bản nào mà không lộ secret.

## 5. Nếu không có khả năng chấp nhận A và B cùng lúc?

Không phải dịch vụ nào cũng hỗ trợ nhiều API key hoặc nhiều tài khoản tương đương.

### 5.1. Cơ chế single-password

Nếu authority chỉ cho phép một mật khẩu cho một tài khoản:

1. Tạo một kế hoạch cutover có kiểm soát và thời gian bảo trì nếu cần.
2. Chuẩn bị credential mới theo cơ chế dịch vụ hỗ trợ; tránh in nó trong command/log.
3. Đưa cấu hình mới tới consumer theo cách có thể áp dụng ngay.
4. Đổi credential thực tế tại authority và cập nhật/recreate consumer trong cửa sổ ngắn.
5. Kiểm tra cả quyền kết nối và tác vụ nghiệp vụ; theo dõi lỗi xác thực.
6. Nếu thất bại, dùng **quy trình thay mật khẩu an toàn** tại authority, không chỉ chỉnh file để “rollback”.

Nếu có thể, thay một tài khoản dùng chung bằng **hai tài khoản/role** được cấp quyền tương đương nhưng tách biệt: tạo role B, chuyển client, sau đó vô hiệu hóa role A. Việc này phụ thuộc chính sách của database và quyền được phép tạo role; không phải lúc nào cũng khả thi.

### 5.2. Mật khẩu PostgreSQL không đổi chỉ vì Compose file đổi

Ví dụ một database đã có dữ liệu trong named volume:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "example-only"
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Giá trị `POSTGRES_PASSWORD` trong image PostgreSQL chính thức thường được dùng **khi khởi tạo cluster mới với data directory trống**. Đổi biến Compose rồi `up -d` không tự đổi mật khẩu của role đã tồn tại trong database trên `pgdata`. Rotation thực sự phải thay credential **trong database** bằng quy trình quản trị được phê duyệt, đồng thời chuyển các client.

**Tuyệt đối không xóa `pgdata` chỉ để đổi mật khẩu.** Dữ liệu bền vững và trạng thái xác thực là hai mảng cần được quản trị có kế hoạch.

### 5.3. JWT, signing key và token đã phát hành

Nếu thay khóa ký JWT:

- Cần phân biệt **khóa dùng để ký token mới** với **khóa dùng để xác minh token cũ**.
- Chuyển khóa ký có thể yêu cầu giai đoạn bộ xác minh chấp nhận cả key ID cũ và mới.
- Xóa khóa cũ có thể khiến token cũ bị từ chối, nhưng kết quả còn phụ thuộc kiến trúc xác minh, cache và danh sách khóa tin cậy.
- Nếu hệ thống cho phép token cũ tiếp tục đến khi hết hạn, **đó không đồng nghĩa thu hồi tức thời**.

Không sử dụng ví dụ file secret trong bài như một cơ chế quản lý khóa ký/JWT hoàn chỉnh. Cần một thiết kế riêng cho JWKS, key ID, TTL, revocation list và đồng bộ giữa các service.

## 6. Compose secrets, configs và môi trường: chọn đúng kênh

Compose có thể cấp **secret qua file** cho service:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

Cú pháp trên minh họa cấu trúc; image `example/api:1.0` là placeholder. Trên container Linux, secret thường xuất hiện ở `/run/secrets/api_token`. Ứng dụng cần **chủ động đọc file** (hoặc dùng cơ chế `*_FILE` nếu image chính thức hỗ trợ), thay vì chờ Compose tự biến file thành environment variable.

### 6.1. Điểm cần hiểu về Compose cục bộ

- File-based Compose secret giúp **không cần đưa giá trị secret vào `environment:` hoặc YAML đã nội suy**.
- Compose cấp secret cho **những service được khai báo** trong `services.<name>.secrets`, không tự cấp cho mọi service cùng project.
- Trên cách chạy Compose cục bộ với Docker Engine, secret từ file thường dựa trên cơ chế **file mount từ host**. Đây **không tự động là một vault mã hóa** hay một dịch vụ quản lý secret tập trung.
- Người có quyền cao trên Docker host/daemon hoặc trên file nguồn vẫn có thể truy cập nội dung. Không đưa secret thật vào Git hoặc thư mục build context.
- File secret được mount vào container không đảm bảo ứng dụng **tự reload** khi giá trị thay đổi. Nhiều ứng dụng đọc một lần lúc startup.
- Cách cập nhật file nguồn (ghi tại chỗ hay thay bằng file mới), hệ điều hành host và cơ chế mount có thể ảnh hưởng việc container thấy thay đổi. **Recreate container có kiểm soát** thường rõ ràng hơn khi cần chắc chắn nạp bản mới.

**Đừng đánh đồng Docker Compose cục bộ với Docker Swarm secrets.** Swarm có cơ chế quản lý và phân phối secret riêng; việc tạo một secret Swarm mới, gắn version mới và gỡ secret cũ là một quy trình khác. Một lệnh hay bảo đảm của Swarm không mặc nhiên áp dụng cho Compose chạy trên một Engine thường.

### 6.2. Config không phải secret

Compose `configs:` phù hợp với **cấu hình không nhạy cảm**, ví dụ feature flags hoặc file cấu hình route:

```yaml
services:
  app:
    image: example/app:1.0
    configs:
      - app_settings

configs:
  app_settings:
    file: ./config/settings.yaml
```

Config có thể được cấp cho service dưới dạng file; nhưng **không dùng `configs` như kho bí mật chỉ vì nó là file mount**. Những nơi có thể in cấu hình, quyền đọc và quy trình xuất bản vẫn cần xét riêng. File định tuyến hoặc HTTP timeout là config; API token, private key, mật khẩu là secret.

### 6.3. Những cách dễ làm lộ credential

```yaml
# KHÔNG DÙNG với credential thật.
services:
  api:
    image: busybox:1.36
    environment:
      API_TOKEN: "${API_TOKEN:?missing API_TOKEN}"
```

Giá trị nội suy có thể hiển thị qua `docker compose config` và nằm trong môi trường container mà người có quyền Docker phù hợp có thể đọc bằng `docker inspect`. `.env`, `env_file` và `--env-file` không phải công cụ mã hóa.

Tương tự, **không** ghi token vào:

- `build.args` hoặc Dockerfile `ARG`; với build cần xác thực, ưu tiên BuildKit secret/SSH mount.
- URL có query string hoặc tham số dòng lệnh hiển thị trong process list và shell history.
- Image tag, label, tên volume, tên file hoặc tên service.
- stdout/stderr, log HTTP, stack trace, log CI hoặc artifact hỗ trợ sự cố.

Có thể dùng `docker compose config --quiet` để kiểm tra cú pháp mà không in toàn bộ cấu hình. Nhưng `--quiet` **không phải cơ chế che giấu secret tuyệt đối**, và lỗi/trace vẫn có thể chứa dữ liệu nhạy cảm.

## 7. Lab: thay token A bằng B rồi chứng minh A bị từ chối

Lab này mô phỏng một **authority đơn giản** là HTTP API do ta tự viết, chấp nhận token có trong file `accepted_keys.txt`. Client đọc token hiện hành từ file secret khác. Ta thực hiện chính xác trạng thái:

```text
S0: API chấp nhận A         | Client dùng A       → HTTP 200
S1: API chấp nhận A + B     | Client vẫn dùng A   → HTTP 200
S2: API chấp nhận A + B     | Client chuyển sang B → HTTP 200
S3: API chỉ chấp nhận B     | Client dùng B       → HTTP 200
S4: API chỉ chấp nhận B     | Legacy client dùng A → HTTP 401
```

**Các token chỉ là chuỗi giả không có quyền truy cập thật.** HTTP trong lab chỉ chạy trên Docker network nội bộ và **không publish cổng ra host**. Đây là minh họa quản lý vòng đời credential, **không phải cơ chế xác thực production**: một hệ thống thật cần TLS, bảo vệ chống replay, quản lý tài khoản/khóa, rate limiting, audit và chính sách xác thực được thiết kế chuyên nghiệp.

### 7.1. Cấu trúc thư mục

Tạo một thư mục `compose-secret-rotation-lab`:

```text
compose-secret-rotation-lab/
├── compose.yaml
├── server.py
├── client.py
├── .gitignore
└── secrets/
    ├── accepted_keys.txt
    ├── client_key.txt
    └── legacy_key.txt
```

**File `.gitignore`:**

```gitignore
secrets/
.env
.env.*
!.env.example
__pycache__/
```

Dùng `.gitignore` để tránh commit nhầm các file được tạo **mới**; nó không xóa credential đã commit khỏi lịch sử Git. Với dự án dùng Docker build context, cần thêm `.dockerignore` tương ứng để tránh `COPY` nhầm secret vào image; lab chỉ dùng image Python có sẵn nên không có bước build.

Tạo nội dung **đúng một dòng** cho các file thử nghiệm:

**`secrets/accepted_keys.txt`:**

```text
training-token-A-not-real
```

**`secrets/client_key.txt`:**

```text
training-token-A-not-real
```

**`secrets/legacy_key.txt`:**

```text
training-token-A-not-real
```

File `legacy_key.txt` **chỉ phục vụ kiểm tra khóa cũ bị từ chối trong lab**, không nên giữ lại bản sao credential đã thu hồi trong triển khai thực tế. Với secret thật, tạo file từ secret manager hoặc provisioning có kiểm soát, đặt quyền đọc phù hợp và tránh in nội dung vào terminal.

### 7.2. server.py: chỉ chấp nhận những key đã cấp

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import hmac

# Đọc một lần lúc khởi động; đổi file cần recreate/reload service.
path = Path("/run/secrets/accepted_keys")
accepted = tuple(
    item.strip()
    for item in path.read_text(encoding="utf-8").splitlines()
    if item.strip()
)

if not accepted:
    raise RuntimeError("No active credentials configured")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status: int, message: str) -> None:
        body = (message + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.respond(200, "healthy")
            return

        if self.path != "/private":
            self.respond(404, "not found")
            return

        header = self.headers.get("Authorization", "")
        candidate = header[7:] if header.startswith("Bearer ") else ""
        allowed = bool(candidate) and any(
            hmac.compare_digest(candidate, key) for key in accepted
        )
        self.respond(200 if allowed else 401, "allowed" if allowed else "denied")

    def log_message(self, fmt: str, *args: object) -> None:
        # Không ghi request headers, URL chứa token hoặc nội dung key.
        print("HTTP request processed", flush=True)


print("API ready; credentials loaded", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Giải thích:

- Server đọc `/run/secrets/accepted_keys` khi **khởi động**, sau đó giữ danh sách chấp nhận trong bộ nhớ.
- `/health` trả trạng thái liveness đơn giản **không cần token**; endpoint này không xác nhận một credential cụ thể còn hiệu lực.
- `/private` đọc header Authorization và trả **200** nếu token khớp danh sách, hoặc **401** nếu bị từ chối.
- Dùng `hmac.compare_digest` để tránh so sánh chuỗi thông thường trong demo; đó **không** biến ứng dụng minh họa thành giải pháp xác thực production.
- Log chỉ ghi một thông điệp không nhạy cảm; **không ghi giá trị token**.

Vì server đọc secret **một lần**, trong lab ta cố ý **recreate API** sau mỗi thay đổi `accepted_keys.txt`. Điều này làm cho hành vi nạp credential mới rõ ràng và không phụ thuộc vào chi tiết đồng bộ bind mount giữa các nền tảng.

### 7.3. client.py: gửi credential nhưng chỉ in mã HTTP

```python
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

token = Path("/run/secrets/client_key").read_text(encoding="utf-8").strip()
if not token:
    raise RuntimeError("Client credential is empty")

request = Request(
    "http://api:8080/private",
    headers={"Authorization": "Bearer " + token},
)

try:
    with urlopen(request, timeout=5) as response:
        print("HTTP status:", response.status)
except HTTPError as error:
    print("HTTP status:", error.code)
```

Client đọc file secret riêng, gọi service bằng **hostname `api`** trên network Compose và chỉ hiển thị **mã HTTP**. Trong demo, không mở cổng `8080` ra host vì chỉ cần kết nối nội bộ.

**Lưu ý bảo mật:** Gửi bearer token bằng HTTP không mã hóa chỉ chấp nhận được trong bài thực hành biệt lập có token giả. Với hệ thống thật, dùng HTTPS/TLS và cơ chế xác thực phù hợp; đừng đưa token thật qua kết nối plaintext hoặc in request headers.

### 7.4. compose.yaml: cấp secret theo đúng service

```yaml
name: compose-secret-rotation-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /app
    volumes:
      - type: bind
        source: ./server.py
        target: /app/server.py
        read_only: true
        bind:
          create_host_path: false
    secrets:
      - source: api_accepted
        target: accepted_keys
    command: ["python", "-u", "/app/server.py"]
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10

  client:
    image: python:3.12-alpine
    profiles: ["tools"]
    volumes:
      - type: bind
        source: ./client.py
        target: /app/client.py
        read_only: true
        bind:
          create_host_path: false
    secrets:
      - source: client_current
        target: client_key
    depends_on:
      api:
        condition: service_healthy
    command: ["python", "-u", "/app/client.py"]

  legacy-check:
    image: python:3.12-alpine
    profiles: ["tools"]
    volumes:
      - type: bind
        source: ./client.py
        target: /app/client.py
        read_only: true
        bind:
          create_host_path: false
    secrets:
      - source: client_legacy
        target: client_key
    depends_on:
      api:
        condition: service_healthy
    command: ["python", "-u", "/app/client.py"]

secrets:
  api_accepted:
    file: ./secrets/accepted_keys.txt
  client_current:
    file: ./secrets/client_key.txt
  client_legacy:
    file: ./secrets/legacy_key.txt
```

**Phân biệt các vai trò:**

| Thành phần | Secret được thấy | Vai trò |
| --- | --- | --- |
| `api` | `/run/secrets/accepted_keys` | Danh sách token mà API chấp nhận ở giai đoạn hiện hành |
| `client` | `/run/secrets/client_key` | Token **đang được consumer sử dụng** |
| `legacy-check` | `/run/secrets/client_key`, nhưng nguồn từ file legacy | Công cụ chứng minh token A bị từ chối sau revocation |
| Host | Cả ba file giả trong thư mục `secrets/` | Nguồn file của lab; cần bảo vệ nếu là secret thật |

Hai client dùng **cùng chương trình**, nhưng được cấp **nguồn secret khác nhau**. Đây là ví dụ về cách Compose giới hạn secret theo service và đặt tên target file phù hợp với giao diện ứng dụng.

`profiles: ["tools"]` giúp hai client không tự chạy khi `docker compose up -d` mặc định. Gọi đích danh bằng `docker compose run --rm client` hoặc `legacy-check` sẽ chạy mỗi client một lần; Compose xử lý dependency `api` theo khai báo. Không có named volume và không publish port ra host trong lab này.

### 7.5. Giai đoạn S0: token A còn hiệu lực

Trong thư mục dự án:

```bash
docker compose version
docker compose config --quiet
docker compose up -d api
docker compose ps
docker compose run --rm client
```

Kết quả mong đợi từ client:

```text
HTTP status: 200
```

Đây là baseline: API đang chấp nhận A, client đang dùng A. Để quan sát sức khỏe:

```bash
docker compose logs --tail=20 api
```

API chỉ log `API ready; credentials loaded` và thông báo request đã xử lý. **Không cần in token** để chứng minh một request đã được chấp nhận.

### 7.6. Giai đoạn S1: cấp thêm B nhưng chưa bỏ A

Mở **trên host** tệp `secrets/accepted_keys.txt` và đổi thành:

```text
training-token-A-not-real
training-token-B-not-real
```

Giữ nguyên `secrets/client_key.txt` đang chứa A. Recreate API để tiến trình đọc lại danh sách:

```bash
docker compose up -d --force-recreate api
docker compose run --rm client
```

Kết quả:

```text
HTTP status: 200
```

**Ý nghĩa:** API đã ở giai đoạn chấp nhận **A và B**; một consumer cũ còn dùng A vẫn hoạt động. Đây là cửa sổ chuyển tiếp để cập nhật consumer, chứ chưa phải revocation.

Không nên kéo dài cửa sổ này vô hạn. Với token thật, authority phải cấp B với quyền/TTL đúng và giới hạn thời gian A còn hoạt động.

### 7.7. Giai đoạn S2: chuyển consumer sang B

Sửa **trên host** tệp `secrets/client_key.txt` thành:

```text
training-token-B-not-real
```

Gọi một container client **mới**:

```bash
docker compose run --rm client
```

Kết quả mong đợi:

```text
HTTP status: 200
```

Vì `docker compose run --rm client` tạo một container one-off mới, client đọc file secret ở thời điểm chạy. Trong hệ thống thật, consumer có thể là một service chạy nền hoặc nhiều replica; phải **reload/recreate** đúng tất cả phiên bản đang chạy, sau đó xác minh chúng thực sự dùng B.

**Mốc quyết định trước thu hồi:** không còn consumer A nào ngoài các bản test có kiểm soát. Một HTTP 200 của **một client** chưa đủ chứng minh mọi replica/job đã chuyển.

### 7.8. Giai đoạn S3: thu hồi A tại authority mô phỏng

Sửa **trên host** file `secrets/accepted_keys.txt` thành **chỉ còn B**:

```text
training-token-B-not-real
```

Recreate API:

```bash
docker compose up -d --force-recreate api
```

Xác nhận B vẫn được chấp nhận:

```bash
docker compose run --rm client
```

Kết quả:

```text
HTTP status: 200
```

Sau đó dùng riêng client legacy, nơi file secret **vẫn giữ A giả chỉ phục vụ bài tập**:

```bash
docker compose run --rm legacy-check
```

Kết quả mong đợi:

```text
HTTP status: 401
```

**Đây là phép thử quan trọng nhất của bài:** A **không còn được authority mô phỏng chấp nhận**, trong khi B tiếp tục dùng được. Nếu chỉ thay file client sang B mà **không** xóa A khỏi danh sách accepted, token A vẫn hợp lệ và công việc revocation **chưa hoàn tất**.

Trong production, thu hồi A phải là thao tác **tại nhà cung cấp quyền xác thực** (ví dụ disable/revoke API key hoặc thay/khóa credential database). Việc sửa file accepted chỉ là cách mô phỏng hành vi authority trong lab.

### 7.9. Giai đoạn S4: dọn bản sao và kết thúc

Trong một hệ thống thật, sau khi xác minh A đã bị revoke:

- Xóa hoặc vô hiệu hóa bản sao A khỏi secret manager/CI variable/host file theo quyền và chính sách.
- Kiểm tra image layers, build logs, artifact, issue và các bản sao không cần thiết khác nếu từng bị ghi nhầm.
- Chắc chắn không có job tự động cũ hoặc bản Compose khác còn cấu hình để sử dụng A.
- Ghi lại credential ID/version và kết quả xác minh, **không lưu giá trị A/B** trong báo cáo.

Trong **lab**, file `legacy_key.txt` chỉ là token giả, có thể để lại đến khi kết thúc bài nhằm kiểm chứng kết quả. Sau khi hoàn thành:

```bash
docker compose down
```

Các file trong `secrets/` là **file trên host**, nên `docker compose down` **không xóa chúng**. Muốn dọn file lab, hãy xóa riêng trong thư mục thực hành bằng thao tác quản lý file thông thường; không chạy lệnh xóa đệ quy ngoài thư mục lab.

### 7.10. Những gì lab chứng minh và chưa chứng minh

**Lab chứng minh** mối quan hệ:

- File được Compose cấp cho container theo từng service.
- API đọc danh sách credential ở startup và cần recreate để nạp thay đổi.
- Client hiện hành có thể chuyển A → B trước khi A bị thu hồi.
- Sau khi authority mô phỏng chỉ chấp nhận B, yêu cầu bằng A trả 401.

**Lab không chứng minh** độ an toàn của một hệ thống quản lý token production, TLS, HA/rolling deployment không gián đoạn, khóa riêng, chống phát lại request, bảo vệ host hoặc chính sách thu hồi credential của dịch vụ ngoài. Các ví dụ giá trị A/B chỉ là **dữ liệu học tập**, không phải bí mật cần bảo vệ thực sự.

## 8. Quyết định reload, restart hay recreate khi secret thay đổi

Không có một lệnh duy nhất làm đúng cho mọi image và mọi hệ thống xác thực.

| Tình huống | Hành động thường cần | Điều phải kiểm chứng |
| --- | --- | --- |
| Ứng dụng đọc file secret **mỗi request** | Có thể không cần restart nếu nội dung mount mới đã hiển thị đúng | Chứng minh ứng dụng thấy bản mới trên đúng nền tảng/mount |
| Ứng dụng đọc secret **một lần lúc startup** | Restart/recreate hoặc cơ chế reload do ứng dụng hỗ trợ | Tiến trình mới thật sự dùng B |
| File secret trên host được **thay thế bằng file mới** | Thường nên recreate service để đảm bảo mount mới được gắn | Không dựa vào đồng bộ file mount không được kiểm chứng |
| Thay nguồn/đường dẫn secret trong `compose.yaml` | `docker compose up -d SERVICE` để cập nhật cấu hình, có thể cần recreate | Container nhận đúng file target và mount |
| Secret manager hỗ trợ **versioned dynamic secrets** | Đồng bộ phiên bản, restart/reload theo integration | Consumer nhận đúng version/TTL |
| API provider revoke key A | Cập nhật **authority**, độc lập với container | A thật sự bị từ chối ở điểm xác thực |
| Đổi `POSTGRES_PASSWORD` với named volume DB đã tồn tại | Quy trình đổi credential **trong database** + client | Không nghĩ Compose env tự sửa role password |
| Token JWT cũ còn hạn | Quy trình thu hồi token/signing key tương ứng | Xác định rõ khi nào token cũ không còn được chấp nhận |

`docker compose restart SERVICE` **không áp dụng các thay đổi cấu hình Compose cần tạo lại container**, và không được coi là biện pháp cập nhật file mount theo mọi cơ chế. Nếu thao tác file/secret đang mơ hồ, dùng rollout/recreate có kiểm soát, quan sát image/config và kiểm tra auth ở tầng ứng dụng.

`docker compose up -d --force-recreate SERVICE` là cách rõ ràng trong lab này để nạp file secret khi server chỉ đọc một lần. Tuy nhiên, nó có thể gây gián đoạn service trong một project Compose đơn lẻ. Khi cần HA/zero-downtime, phải dùng chiến lược phân phối nhiều replica, load balancing và readiness phù hợp thay vì giả định Compose tự đảm bảo rolling update an toàn.

### 8.1. Healthcheck không thay thế phép thử quyền truy cập

Healthcheck `/health` trong lab trả 200 miễn API đang chạy, **kể cả khi client đang dùng token sai**. Vì vậy:

- `healthy` không chứng minh consumer đã nhận credential B.
- HTTP 200 của **request được xác thực bằng B** là phép kiểm tra khác.
- HTTP 401 của **request dùng A sau revoke** là phép kiểm tra khác nữa.
- Trong DB, `pg_isready` chủ yếu đo database có nhận kết nối hay không; nó không thay thế phép đăng nhập/quyền thực hiện truy vấn nghiệp vụ bằng mật khẩu mới.

Giữ các phép kiểm tra riêng để khi lỗi xảy ra có thể biết vấn đề nằm ở **availability**, **network/DNS**, **credential** hay **phân quyền**.

## 9. Quy trình vận hành cho stack nhiều service

Giả sử một project có `api`, `worker`, `db` và `redis`:

```mermaid
flowchart TD
    A["Secret authority / manager"] -->|"Credential version B"| C["Provision trên Docker host/CI"]
    C -->|"Mount đúng service"| API["api"]
    C -->|"Mount đúng service"| W["worker"]
    API -->|"DNS db:5432"| DB[("PostgreSQL / named volume")]
    W -->|"DNS db:5432"| DB
    API --> R["Redis"]
```

Quy trình được đề xuất:

1. **Inventory:** xác định cả API, worker, migration job, scheduler, CI job và replica đang dùng credential A.
2. **Cấp B:** tạo credential mới ở authority, giới hạn scope/TTL; không ghi B vào Git hay tài liệu.
3. **Distribute:** cập nhật version mới ở secret store/file được cấp cho đúng service; kiểm soát quyền đọc trên host.
4. **Rollout:** cập nhật từng consumer, không kéo cả database xuống nếu không cần; sử dụng `up -d --no-deps SERVICE` khi dependency đã được quản lý và sẵn sàng.
5. **Verify:** chạy smoke/integration test xác thực bằng B, kiểm tra log lỗi `401`/`403`/database auth và métrics theo **credential ID/version**.
6. **Revoke A:** thu hồi ở authority sau khi xác nhận không còn client hợp lệ cần A (hoặc ngay lập tức nếu là sự cố).
7. **Verify deny:** yêu cầu kiểm soát bằng A phải bị từ chối; kiểm tra thời gian lan truyền trạng thái revoke và token cache/TTL nếu có.
8. **Cleanup + audit:** gỡ mọi bản sao A còn có thể xử lý và cập nhật hồ sơ rotation.

Các yếu tố Compose cần phối hợp:

- **Network:** API/worker truy cập dịch vụ bằng tên service `db`, không hard-code IP container.
- **Volumes:** data directory của DB tiếp tục tồn tại qua recreate consumer; tuyệt đối không dùng `down -v` để thay credential.
- **Healthcheck/depends_on:** phục vụ điều phối khởi động, không kiểm chứng quyền.
- **Secrets:** cấp theo service, không in vào `environment`/logs.
- **Configs:** dùng cho tham số không nhạy cảm như tên endpoint, timeout, version label.
- **Image:** khi cần restart/recreate consumer, xác định rõ image đã triển khai; không tự đổi sang tag mới không được phê duyệt chỉ vì đang rotation secret.

### 9.1. Rollback cần phân biệt thời điểm

| Lúc xảy ra lỗi | Có thể quay lại A không? | Hướng xử lý |
| --- | --- | --- |
| Trước khi revoke A, không nghi lộ | **Có thể**, nếu chính sách cho phép và authority vẫn chấp nhận A | Dừng rollout B, xác định lỗi, khôi phục consumer có kiểm soát |
| Sau khi revoke A | **Không nên dựa vào A** như phương án rollback | Sửa cấu hình B hoặc **cấp credential C mới** nếu B lỗi |
| A bị nghi lộ/đã lộ | **Không** nên khôi phục A | Thu hồi A khẩn cấp; thay bằng credential sạch mới |
| Cả A và B đều lỗi sau thay đổi authority | Không được xóa DB/volume để “reset” | Dùng quyền quản trị khẩn cấp theo chính sách, khôi phục truy cập an toàn rồi kiểm tra dữ liệu |

Quy trình rollback code/image không tự rollback trạng thái database hay secret authority. Khi A đã bị thu hồi, cố “quay về image cũ” có thể khiến container đó vẫn tìm A và thất bại. Các phiên bản phần mềm cần tương thích với **cách lấy credential hiện hành**, không được bake A vào image.

## 10. Ứng cứu khẩn cấp khi nghi credential bị lộ

Chiến lược overlap thích hợp cho **rotation có kế hoạch**, không phải lúc nào cũng phù hợp cho **incident response**.

Khi A có dấu hiệu bị lộ:

1. **Đánh giá và khoanh vùng:** xác định credential bị ảnh hưởng, scope, nơi từng được cấp và mức độ truy cập bất thường.
2. **Thu hồi/disable A tại authority càng sớm càng khả thi**, theo quy trình ứng cứu và cân nhắc tác động dịch vụ. Không giữ A còn hiệu lực chỉ để tránh lỗi của một consumer cũ.
3. **Cấp B hoặc C sạch với quyền tối thiểu**, khác giá trị A; nếu cần, giảm quyền hoặc chặn đường truy cập bị lạm dụng.
4. **Đưa credential mới tới mọi consumer** và reload/recreate theo kế hoạch khẩn cấp.
5. **Xác minh:** credential mới chạy được, A bị từ chối, không còn job tự cấp lại A, và không còn hoạt động bất thường.
6. **Xử lý bề mặt rò rỉ:** CI logs, chat, issue, artifact, Git history, environment, image build args và các bản backup có quyền truy cập không phù hợp.
7. **Audit và phòng ngừa:** lưu timestamp, credential ID, thay đổi quyền, log đã làm sạch và hành động cải tiến.

Nếu credential xuất hiện trong file đã commit vào Git, chỉ thêm `.gitignore` hoặc xóa commit mới **không thu hồi** credential đã lộ. Tương tự, chỉ xóa một artifact CI **không** chắc đã xóa bản sao từ log aggregator hoặc người đã tải về. Thu hồi tại authority và phân tích tác động vẫn là phần quan trọng nhất.

### 10.1. Không log secret khi đang điều tra

Tránh các thao tác sau với credential thật:

```bash
# KHÔNG CHẠY khi môi trường có secrets thật:
docker compose config --environment
docker compose config
docker inspect <CONTAINER_ID>
```

Output các lệnh này có thể chứa biến môi trường, URL, đường dẫn và metadata nhạy cảm tùy stack. Với Compose secrets dạng file, giá trị không cần xuất hiện trong model, nhưng **ứng dụng, shell trace hoặc công cụ debug vẫn có thể in ra**.

Nếu cần biết version đang dùng, log một **version ID không nhạy cảm** (được quản lý riêng) và kết quả xác thực, không in token, header Authorization hay connection string có mật khẩu. Secret manager/CI masking là lớp hỗ trợ, không phải bảo đảm rằng mọi biến thể mã hóa/cắt ghép của token đều được che.

## 11. Kiểm thử và quan sát để biết rotation thực sự thành công

Một phương án xác minh tốt cần hai chiều:

| Kiểm tra | Kỳ vọng sau rotation | Vì sao cần |
| --- | --- | --- |
| Consumer mới dùng B | **Thành công** | Chứng minh B được cấp và ứng dụng đang sử dụng |
| Consumer legacy dùng A | **Bị từ chối** | Chứng minh revocation có hiệu lực |
| Healthcheck service | **Healthy** | Loại trừ service chết/hết khả dụng |
| Log authentication error | Không còn lỗi do consumer hợp lệ dùng A | Phát hiện job/replica bị bỏ sót |
| Audit của authority | A ở trạng thái revoked/disabled | Bằng chứng tại điểm ra quyết định |
| Token TTL/cache | Trạng thái thu hồi lan truyền như chính sách | Tránh “revoke trên dashboard” nhưng hệ thống vẫn chấp nhận token cũ |
| Log/artifact | Không chứa giá trị credential | Không tạo rò rỉ mới trong lúc khắc phục |
| Data/volume | Không bị sửa/xóa ngoài ý muốn | Rotation không được làm mất dữ liệu bền vững |

**Không đánh giá thành công chỉ vì** `docker compose ps` báo `running`. Một tiến trình vẫn có thể chạy và liên tục nhận HTTP 401 từ dịch vụ ngoài. Phép thử xác thực bằng B và sự từ chối A phải là **tín hiệu tường minh**.

### 11.1. Phát hiện consumer bị bỏ sót

Ví dụ một worker chỉ chạy vào ban đêm có thể chưa sử dụng credential mới trong thời gian bạn kiểm tra ban ngày. Trước revocation, cần xem xét:

- Job scheduler, CI task, migration job, cron job hoặc một replica không nhận rollout.
- Cache kết nối và credential được giữ trong bộ nhớ của ứng dụng.
- Các môi trường staging/test có thể đang dùng nhầm credential production.
- Job thất bại và retry queue có tham chiếu file/secret cũ.
- Các kết nối kéo dài cần mở lại sau khi credential thay đổi.

Nếu toàn bộ consumer không thể được quan sát, đặt **deadline, alerting và kế hoạch cắt chuyển** rõ ràng. Không kéo dài key A vô hạn vì sợ một job hiếm khi chạy.

## 12. Rủi ro và cách xử lý thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Thay file secret nhưng app vẫn dùng A | App đọc file lúc startup hoặc mount chưa nhận nội dung mới | Reload/recreate service và xác minh auth bằng B |
| Cập nhật `.env` nhưng provider vẫn nhận A | Chỉ đổi bản sao ở client, chưa revoke tại authority | Thu hồi A ở provider/DB, xác minh A bị từ chối |
| Server cho B dùng được nhưng A vẫn dùng được | Chưa kết thúc overlap hoặc cache xác thực còn A | Kiểm tra authority, cache/TTL, thời điểm revoke và thử A kiểm soát |
| Sau khi revoke A, job đêm bắt đầu lỗi 401 | Một consumer cũ chưa chuyển sang B | Inventory/rollout đủ job, cảnh báo theo credential ID |
| `docker compose restart` nhưng config mới không được áp dụng | Restart giữ config container cũ; mount/file có cơ chế đọc riêng | Dùng `up -d` hoặc recreate theo thay đổi và ứng dụng |
| Thay `POSTGRES_PASSWORD` mà DB vẫn dùng mật khẩu cũ | Data directory volume không trống, lệnh init không chạy lại | Đổi credential **trong database** theo quy trình DB, chuyển client |
| Healthcheck healthy nhưng request thất bại 401 | Readiness không kiểm tra token hiện hành | Smoke test xác thực bằng B và xác minh A bị từ chối |
| Token bị lộ trong log CI khi xoay khóa | Dump config/env/trace shell hoặc request headers | Dừng log rò rỉ, revoke secret, làm sạch và sửa pipeline |
| Xóa file A làm container lỗi ngay | App chưa chuyển sang B hoặc cần A để giải mã dữ liệu cũ | Kiểm tra use case, thiết kế giai đoạn overlap/chuyển dữ liệu trước khi revoke |
| Bị lỗi do permission khi đọc secret | File host/mount target hoặc user của container không có quyền đọc phù hợp | Kiểm tra quyền tối thiểu, path và hỗ trợ của image; không `chmod 777` bừa bãi |
| CI runner mới không có secret | Secret chỉ tồn tại trên host dev hoặc sai đường dẫn/biến môi trường | Dùng secret store/provisioning per environment, kiểm tra preflight không in value |
| Cấp lại cùng giá trị A bằng tên file mới | “Rotation” chỉ đổi tên/tham chiếu, không đổi credential | Cấp **giá trị mới thật sự** ở authority rồi revoke A |
| Rollback image làm app ngừng xác thực | Image cũ vẫn mong A đã revoked | Dùng ứng dụng/config tương thích B hoặc tạo C; không bật lại A bị lộ |
| Hai dự án dùng chung một file secret mà không biết | Thay file ảnh hưởng cùng lúc nhiều consumer | Kiểm kê owner, scope, project và rollout theo phiên bản |
| Xóa volume PostgreSQL để “reset secret” | Nhầm data persistence với credential state | Dừng thao tác phá hủy; phục hồi dữ liệu nếu đã xóa và sửa credential tại authority |

## 13. Mẫu runbook rotation cho nhóm vận hành

Có thể dùng mẫu sau như checklist trước, trong và sau thay đổi. Không điền **giá trị bí mật** vào runbook; chỉ dùng ID/version và link tới secret manager hoặc change ticket có quyền truy cập thích hợp.

### Trước khi thay

- [ ] Xác nhận owner, authority, quyền cần cấp, TTL và lý do rotation.
- [ ] Kiểm kê mọi service, replica, job, CI và môi trường dùng A.
- [ ] Xác định có hỗ trợ hai credential đồng thời không.
- [ ] Ghi nhận baseline: healthcheck, authentication test, tỷ lệ lỗi, trạng thái DB/network.
- [ ] Chuẩn bị rollback trước revoke và phương án cấp C sau revoke.
- [ ] Kiểm tra quyền secret store, host file, đường dẫn mount và quyền người vận hành.
- [ ] Quy định deadline cho overlap và thời điểm revoke A.

### Trong khi thay

- [ ] Cấp B mới tại authority với scope/TTL tối thiểu.
- [ ] Cập nhật nguồn phân phối secret mà không in giá trị.
- [ ] Reload/recreate consumer theo chiến lược rollout đã chọn.
- [ ] Kiểm tra từng nhóm consumer dùng B thành công.
- [ ] Xác nhận không còn consumer hợp lệ dùng A.
- [ ] Revoke A tại authority trong thời hạn đã đặt.
- [ ] Kiểm tra request bằng A bị từ chối; B vẫn thành công.
- [ ] Theo dõi auth errors, queue backlog, healthcheck và log đã làm sạch.

### Sau khi thay

- [ ] Dọn file, CI variable, artifact và bản sao A còn có thể xử lý.
- [ ] Cập nhật tài liệu **version/ID và trạng thái**, không ghi giá trị B.
- [ ] Kiểm tra lịch rotation tiếp theo và cảnh báo trước khi B hết hạn.
- [ ] Rà soát audit log, sự cố và các consumer bị bỏ sót.
- [ ] Xác nhận không có thay đổi ngoài ý muốn với volume và dữ liệu bền vững.

**Với môi trường production:** cần thêm quy trình phê duyệt, phân quyền tách nhiệm vụ và chiến lược HA phù hợp. Compose là công cụ dựng/vận hành stack, không thay thế quy trình bảo mật và quản trị credential cấp tổ chức.

## 14. Bài tập tự kiểm tra

**Câu 1.** Bạn thay `./secrets/api_token.txt` từ A sang B rồi recreate API. Có thể nói A đã bị thu hồi chưa?

**Đáp án:** Chưa. Bạn mới thay bản sao mà API/consumer đọc. Nếu hệ thống xác thực bên ngoài vẫn chấp nhận A thì A chưa được revoke. Phải thao tác tại authority và xác minh A bị từ chối.

**Câu 2.** Trong rotation có kế hoạch, vì sao nên cho phép A và B cùng hoạt động trong một khoảng ngắn nếu hệ thống hỗ trợ?

**Đáp án:** Để có thời gian chuyển tất cả consumer/replica từ A sang B mà không làm service ngừng xác thực. Khoảng overlap phải có deadline, giám sát và kết thúc bằng revoke A.

**Câu 3.** Nếu A bị nghi đã lộ công khai, có nên kéo dài overlap một tuần để các job cũ vẫn chạy không?

**Đáp án:** Không nên. Ưu tiên thu hồi A khẩn cấp theo quy trình ứng cứu, cấp credential sạch và cập nhật các consumer. Việc kéo dài hiệu lực A tăng cửa sổ rủi ro.

**Câu 4.** `docker compose ps` báo API healthy sau khi thay file secret. Đây có đủ bằng chứng rotation hoàn tất không?

**Đáp án:** Không. Phải kiểm tra request xác thực bằng B thành công và request bằng A bị từ chối; healthy chỉ phản ánh phép kiểm tra sức khỏe đã khai báo.

**Câu 5.** Vì sao dùng `docker compose restart api` có thể không đủ sau khi thay secret?

**Đáp án:** Ứng dụng có thể cần được tạo lại để nhận mount/file nguồn mới hoặc thay đổi cấu hình Compose; restart không áp dụng mọi thay đổi của mô hình container. Cần hiểu cơ chế đọc secret và dùng reload/recreate phù hợp.

**Câu 6.** Đổi `POSTGRES_PASSWORD` trong Compose với named volume DB đã có data có tự cập nhật mật khẩu database không?

**Đáp án:** Không. Biến khởi tạo của image PostgreSQL thường chỉ có hiệu lực khi cluster mới được tạo từ data directory trống. Phải đổi credential trong database và chuyển các client.

**Câu 7.** Sau khi đã revoke A, rollback một image cũ chỉ đọc A có an toàn không?

**Đáp án:** Không. Image cũ có thể bị lỗi xác thực; khôi phục A, đặc biệt nếu A bị nghi lộ, là sai hướng. Cần phiên bản ứng dụng tương thích B hoặc cấp credential sạch C khi cần.

**Câu 8.** Lab cho thấy `legacy-check` nhận HTTP 401 trong khi `client` nhận HTTP 200. Nó chứng minh điều gì?

**Đáp án:** Với authority mô phỏng, B còn hợp lệ và A đã bị từ chối; đó là bằng chứng ở **tầng xác thực**, mạnh hơn việc chỉ kiểm tra file đã thay.

**Câu 9.** Vì sao không nên dùng `environment: API_TOKEN: ${API_TOKEN}` nếu có cơ chế cấp secrets qua file phù hợp?

**Đáp án:** Giá trị có thể xuất hiện trong output đã nội suy, cấu hình container hoặc log debug. File-based secrets giúp tách nội dung khỏi environment, dù vẫn cần quyền file/host và kiểm soát ứng dụng không in secret.

**Câu 10.** Sau khi revoke A tại provider, chỉ xóa một file A trên host có hoàn tất cleanup không?

**Đáp án:** Chưa chắc. A có thể còn trong CI variables, Git history, artifact, log, backup, image, terminal hoặc một host khác. Cần kiểm kê bản sao, thu hồi quyền, quản lý retention và xác minh không có cấu hình tự cấp lại A.

## 15. Tổng kết

- **Rotation khác revocation:** thay file secret và recreate container không đồng nghĩa giá trị cũ đã hết hiệu lực tại nguồn xác thực.
- **Quản lý ba lớp trạng thái:** authority, nguồn phân phối secret và tiến trình consumer. Rotation chỉ hoàn tất khi ba lớp phù hợp và đã kiểm chứng.
- **Ưu tiên hai credential trong cửa sổ ngắn** khi A không bị nghi lộ và authority hỗ trợ: cấp B → chuyển consumer → verify B → revoke A → verify A bị từ chối.
- **Không kéo dài hiệu lực credential bị nghi lộ** vì thuận tiện triển khai. Trường hợp khẩn cấp cần containment, revoke và điều phối ứng cứu.
- **Compose secrets là cơ chế cấp file theo service**, không tự thành secret vault, không tự làm ứng dụng reload và không tự revoke credential của provider.
- **Healthcheck không chứng minh credential hợp lệ**. Cần xác minh cả B thành công và A thất bại ở tầng xác thực.
- **Không dùng `down -v` hoặc xóa dữ liệu DB để thay mật khẩu**. Volume, network, image và credential có vòng đời khác nhau.
- **Đừng rollback về A đã thu hồi**; thiết kế phần mềm và quy trình theo credential version, có phương án cấp credential mới khi cần.
- **Bảo mật cả quá trình rotation:** không in secrets vào log, CI artifact, Dockerfile, Compose config hoặc Docker inspect.

### Tài liệu chính thức tham khảo

- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose secrets top-level element](https://docs.docker.com/reference/compose-file/secrets/)
- [Docker Docs — Compose services: secrets](https://docs.docker.com/reference/compose-file/services/#secrets)
- [Docker Docs — Compose configs top-level element](https://docs.docker.com/reference/compose-file/configs/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Manage sensitive data with Docker Swarm](https://docs.docker.com/engine/swarm/secrets/)

Một kế hoạch tốt không kết thúc ở câu “container đã thấy token mới”, mà ở kết quả **đúng service dùng được credential mới, credential cũ không còn hiệu lực, dữ liệu bền vững được giữ nguyên và không tạo thêm nơi lộ bí mật trong quá trình thay đổi**.
