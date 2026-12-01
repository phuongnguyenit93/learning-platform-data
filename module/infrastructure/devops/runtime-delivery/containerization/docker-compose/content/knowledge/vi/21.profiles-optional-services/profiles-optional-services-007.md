# Tránh xem profile là cơ chế phân quyền hoặc cô lập bảo mật trong Docker Compose

## Mục tiêu học tập

Docker Compose cho phép gắn `profiles` vào service để quyết định **những service nào được đưa vào một lần chạy Compose thông thường**. Đây là công cụ tiện lợi: một stack có API và database luôn cần hoạt động, nhưng công cụ chẩn đoán, giao diện quản trị, job seed dữ liệu hoặc smoke test có thể chỉ cần khi phát triển và kiểm thử.

Chính sự tiện lợi đó tạo ra một hiểu lầm nguy hiểm: *“Service đã nằm trong profile `debug` nên khi không bật profile sẽ được bảo vệ khỏi truy cập hoặc không có rủi ro bảo mật.”* Cách hiểu này sai. **Profile là bộ lọc kích hoạt service trong mô hình Compose, không phải cơ chế xác thực, phân quyền người dùng, tường lửa, chính sách network, quản lý secrets hay biện pháp thu hồi quyền ở runtime.**

Trong chương **Profiles và dịch vụ tùy chọn**, bài này tập trung vào ranh giới đó. Sau khi học, bạn có thể:

1. Giải thích tác dụng thực tế của `profiles`, `--profile` và `COMPOSE_PROFILES` đối với các service có và không có profile.
2. Nhận biết trường hợp **nhắm đích service tường minh** vẫn có thể khởi động service thuộc profile chưa được bật; phân biệt kích hoạt profile với chạy một service cụ thể.
3. Giải thích vì sao một container đã chạy không tự biến mất hoặc bị thu hồi quyền chỉ vì câu lệnh Compose sau đó không bật profile.
4. Phân biệt **lựa chọn thành phần để chạy** với **kiểm soát quyền truy cập**, phân đoạn mạng, xuất cổng ra host, cấp secrets và quyền đối với Docker daemon.
5. Dựng stack thực hành có API luôn bật, HTTP inspector thuộc profile `debug` và smoke test thuộc profile `tests`; kiểm tra từng tình huống bằng `config`, `ps`, `curl` và `exec`.
6. Xử lý dependency/healthcheck giữa các service có profile, tránh phụ thuộc bắt buộc vào một thành phần tùy chọn đang bị vô hiệu hóa.
7. Thiết kế quy trình CI, phát triển và vận hành tránh vô tình khởi động công cụ chẩn đoán trên host hoặc môi trường nhạy cảm.
8. Xây dựng checklist bảo mật cho service debug/admin: authentication, network segmentation, bind port hạn chế, secret grants tối thiểu, không mount Docker socket tùy tiện, logging và quản lý vòng đời.

> Ví dụ dùng Docker Compose v2 với Linux containers. Cú pháp và chi tiết CLI cần được kiểm tra qua `docker compose version` và `docker compose --help` trên máy đang chạy. Bài không mặc định profile tạo ranh giới cách ly ở Docker Engine hoặc ngăn người có quyền truy cập Docker daemon thao tác container.

## 1. `profiles` thật sự làm gì?

Không có profile, một service thường là thành phần **luôn được xét để khởi động** trong workflow Compose thông thường. Khi service khai báo `profiles`, nó trở thành một thành phần **tùy chọn đối với những lệnh không yêu cầu profile ấy**, trừ các trường hợp được nhắm đích tường minh hoặc quy tắc lệnh cụ thể.

Ví dụ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]

  inspector:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "9000"]
    profiles:
      - debug

  smoke:
    image: alpine:3.20
    command: ["sh", "-c", "echo smoke"]
    profiles:
      - tests
~~~

Đây chỉ là đoạn YAML giới thiệu **quy tắc kích hoạt**, không phải stack bảo mật hoặc ứng dụng hoàn chỉnh. Trong mô hình này:

- `api` không có `profiles`: được lựa chọn theo mặc định.
- `inspector` có profile `debug`: không tự chạy khi `up` mặc định trên project mới chưa có container.
- `smoke` có profile `tests`: cũng không tự chạy nếu không bật profile hoặc nhắm đích cụ thể.

Khi chạy:

~~~bash
docker compose up -d
~~~

Compose lựa chọn các service không có profile (ở đây là `api`) theo mô hình hiệu lực của lần gọi đó.

Khi chạy:

~~~bash
docker compose --profile debug up -d
~~~

Compose xét `api` và `inspector`. Nó **không cần** chạy `smoke` chỉ vì có profile debug.

Khi chạy:

~~~bash
docker compose --profile debug --profile tests up -d
~~~

Cả hai profile `debug` và `tests` đều được kích hoạt. Với ví dụ giả định trên, điều này có thể khiến **job smoke cũng được khởi động** nếu bạn dùng `up` cho toàn bộ project; các job chạy một lần cần được thiết kế/điều phối phù hợp. Do đó, bật “tất cả profile” không phải thao tác vô hại.

### Sơ đồ ý định khởi động

~~~mermaid
flowchart LR
    C["compose.yaml"]
    A["api<br/>không profile"]
    D["inspector<br/>profile debug"]
    T["smoke<br/>profile tests"]
    C --> A
    C --> D
    C --> T
    P0["up -d<br/>không profile"] --> A
    P1["--profile debug up -d"] --> A
    P1 --> D
    P2["--profile tests ..."] --> A
    P2 --> T
~~~

Sơ đồ thể hiện **service được chọn trong lần gọi Compose**, không phải một ACL runtime. Cùng một file YAML có thể dẫn đến những tập service khởi động khác nhau, nhưng những service được khởi động vẫn chịu các quyền và kết nối đã khai báo trong cấu hình của chính chúng.

## 2. Các con đường kích hoạt service thuộc profile

### 2.1. Bật bằng `--profile`

Ví dụ:

~~~bash
docker compose --profile debug up -d
docker compose --profile tests run --rm -T smoke
~~~

Cờ `--profile` có thể lặp lại để bật nhiều profile:

~~~bash
docker compose --profile debug --profile tests config
~~~

Bật một profile không có nghĩa mọi service khác trong project tự bị cấm truy cập; các service không gắn profile vẫn nằm trong phạm vi các lệnh thích hợp.

### 2.2. Bật bằng biến `COMPOSE_PROFILES`

Trong Bash/Linux/macOS/WSL:

~~~bash
COMPOSE_PROFILES=debug docker compose up -d
~~~

Có thể dùng danh sách profile phân tách bằng dấu phẩy theo cách Compose hỗ trợ:

~~~bash
COMPOSE_PROFILES=debug,tests docker compose config
~~~

Trong PowerShell:

~~~powershell
$env:COMPOSE_PROFILES = "debug"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
~~~

**`COMPOSE_PROFILES` là một biến cấu hình hành vi Compose, không phải mật khẩu hoặc quyền truy cập.** Bất kỳ người vận hành hay tiến trình CI có thể gọi Compose với môi trường/cờ tương ứng khi đã có quyền điều khiển Docker Engine. Không lưu một “secret profile name” rồi hy vọng bảo vệ được admin service.

Khi tìm nguyên nhân debug service bất ngờ xuất hiện, nhớ kiểm tra **môi trường của terminal/runner**, flag `--profile` và tùy chọn Compose của lần gọi đó.

### 2.3. Nhắm đích service tường minh — trường hợp dễ gây bất ngờ

Trong Docker Compose v2, khi một service có profile được **nhắm đích trực tiếp**, chẳng hạn:

~~~bash
docker compose up -d inspector
~~~

Compose cho phép thực thi service `inspector` dù người gọi **không** thêm `--profile debug`. Các dependency được khai báo của target cũng được xét theo quy tắc dependency, nhưng điều đó không tự kích hoạt mọi service “anh em” chỉ vì chúng cùng profile.

Tương tự, một job test thuộc profile có thể được chạy trực tiếp:

~~~bash
docker compose run --rm -T smoke
~~~

Điều này giúp người phát triển dùng công cụ on-demand rất tiện. Nhưng nó cũng chứng minh một điều: **profile không phải rào chắn cấm thực thi service**.

| Câu lệnh | Tác dụng điển hình trên project mới | Kết luận về bảo mật |
|---|---|---|
| `docker compose up -d` | Chọn service không profile; không tự chọn debug/test. | Chỉ là mặc định lựa chọn service. |
| `docker compose --profile debug up -d` | Chọn service mặc định và service profile debug. | Không có kiểm tra danh tính hay quyền riêng cho debug. |
| `docker compose up -d inspector` | Nhắm đích inspector, ngay cả khi không bật profile debug. | Bật service không yêu cầu “mật khẩu profile”. |
| `docker compose run --rm -T smoke` | Chạy service smoke được nhắm đích. | Tên profile không cấm người có quyền Compose tạo container. |
| `COMPOSE_PROFILES=debug docker compose up -d` | Bật debug qua môi trường shell. | Môi trường là input cấu hình, không phải credential. |
| `docker compose --profile debug --profile tests up -d` | Có thể chạy cả công cụ debug và job test. | Phải kiểm soát các thành phần nào thực sự được chạy. |

**Chú ý:** Trạng thái của project **đã từng chạy** khác với project mới. Một inspector đã được tạo/khởi động ở lần trước không nhất thiết tự bị dừng khi bạn bỏ `--profile debug` ở lần gọi `up` tiếp theo. Không coi “bỏ profile khỏi command” là thao tác vô hiệu hóa runtime an toàn. Muốn dừng phải thao tác tường minh và kiểm tra lại container thật.

## 3. Vì sao profile không phải cơ chế phân quyền?

Phân quyền cần trả lời các câu hỏi như:

- Người/ứng dụng nào được phép khởi động service?
- Người dùng nào được phép truy cập HTTP endpoint `/admin`?
- Tiến trình nào được đọc file token hoặc credential database?
- Container nào được mở kết nối tới DB hoặc Docker socket?
- Ai được phép xóa dữ liệu trên volume?
- Làm sao ghi lại/audit một thao tác quản trị?

`profiles` **không giải quyết** các câu hỏi đó. Nó chỉ phân nhóm service để công cụ Compose quyết định đưa service vào hoạt động như thế nào.

### Một ví dụ sai tư duy

~~~yaml
services:
  admin:
    image: example/admin-ui:dev
    profiles:
      - debug
    ports:
      - "9000:9000"
    environment:
      ADMIN_PASSWORD: "replace-with-real-secret"
~~~

Mẫu này có nhiều rủi ro:

1. `profiles: [debug]` không xác thực người truy cập cổng 9000.
2. `ports: ["9000:9000"]` có thể publish ra nhiều interface host theo cấu hình Docker, không phải chỉ loopback.
3. Credential plaintext trong YAML/environment có thể lộ qua source control, cấu hình hiệu lực hoặc thông tin runtime.
4. Người có quyền Docker/Compose có thể chạy `docker compose up admin` trực tiếp.
5. Nếu container đã được khởi động, việc profile không được bật ở một lệnh sau đó **không tự bảo vệ cổng đang mở**.

Image `example/admin-ui:dev` chỉ minh họa, không phải image được bảo đảm tồn tại. Đây là ví dụ **cần sửa**, không phải công thức triển khai.

### Ma trận cơ chế và trách nhiệm

| Cơ chế | Thực sự kiểm soát điều gì? | Có phải `profiles` làm thay được không? |
|---|---|---|
| `profiles` | Lựa chọn service theo invocation Compose. | Đây chính là chức năng của profile. |
| HTTP authentication/authorization | Ai được xem hoặc thực hiện thao tác quản trị. | **Không.** |
| `ports` + host IP | Cổng container được publish lên địa chỉ host nào. | **Không.** |
| `networks`, firewall/policy | Service nào có phạm vi kết nối trực tiếp, route nào được phép. | **Không.** |
| `secrets` grant theo service | Container nào được cấp file secret trong mô hình Compose. | **Không.** |
| Quyền Docker socket/daemon | Ai có thể tạo, exec, inspect, kill container và điều khiển tài nguyên. | **Không.** |
| `user`, capabilities, `security_opt` | Hạn chế một số quyền ở tầng tiến trình/container. | **Không.** |
| Audit/logging | Ghi nhận ai thay đổi gì và sự cố nào đã xảy ra. | **Không.** |
| Separate project/daemon/host | Phân tách tài nguyên và phạm vi vận hành theo kiến trúc. | **Không.** |

Profile chỉ nên là **công cụ tối ưu ergonomics/chi phí/trải nghiệm môi trường**, không phải thành phần chủ lực của mô hình bảo vệ.

## 4. Profile không tạo network isolation

Hai service có thể nằm trong hai profile khác nhau nhưng vẫn sử dụng **cùng một network** khi chúng được khởi động:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks:
      - backend

  inspector:
    image: python:3.12-alpine
    profiles:
      - debug
    networks:
      - backend

networks:
  backend:
~~~

Nếu inspector được chạy, nó có thể có kết nối mạng trực tiếp và phân giải tên service API trên network `backend`. Profile `debug` không tạo network riêng và không chặn DNS.

Cũng phải phân biệt **network access** và **quyền nghiệp vụ**: inspector có thể gọi `http://api:8000` nếu cả hai chia sẻ network và API lắng nghe phù hợp, nhưng API đúng thiết kế vẫn phải kiểm tra authentication/authorization khi request truy cập dữ liệu nhạy cảm.

### Vì sao không nên gắn tool admin vào mọi network?

Một service debug có quyền truy cập cả network `front` và `back` thường có thể chạm nhiều đích hơn mức cần thiết. Ví dụ mô hình:

~~~mermaid
flowchart LR
    Host["Máy host<br/>127.0.0.1:9090"]
    subgraph Front["Network front"]
      Gate["gateway"]
      APIFront["api"]
      Debug["inspector<br/>profile debug"]
    end
    subgraph Back["Network back"]
      APIBack["api<br/>cùng service"]
      DB["database"]
    end
    Host -->|"Port host nếu được publish"| Debug
    Debug -->|"Có thể gọi API"| APIFront
    Gate --> APIFront
    APIFront --- APIBack
    APIBack --> DB
~~~

Trong ví dụ này, inspector chỉ cần ở `front` nếu nó quan sát API. **Không tự gắn inspector vào `back`** và không cấp DB password trừ khi công việc thực sự yêu cầu. Nếu inspector cần query DB để chẩn đoán, hãy áp dụng authentication, quyền SQL tối thiểu, thời hạn truy cập và quy trình phê duyệt phù hợp.

`internal: true` trên một network, firewalls và segmentation có thể giúp giới hạn một số đường kết nối, nhưng chúng cũng không thay thế kiểm soát quyền ở tầng ứng dụng.

## 5. Profile không cấp hoặc thu hồi runtime secrets

Giả sử file Compose có hai secret:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - app_token

  inspector:
    image: example/inspector:dev
    profiles: ["debug"]
    # Không khai báo secrets

secrets:
  app_token:
    file: ./secrets/app_token.txt
~~~

Khi inspector được chạy, việc nó có profile `debug` **không cấp** secret `app_token` cho container. Ngược lại, service API có grant rõ ràng qua `services.api.secrets` nên được mount file secret theo cơ chế Compose.

Những điều cần phân biệt:

- Top-level `secrets` xác định **nguồn**; `services.<service>.secrets` xác định **service được cấp**.
- `profiles` không đọc nội dung secret để xác thực người vận hành.
- Khi cấp secret cho service debug, container đó sẽ nhận secret theo quyền grant **mỗi khi nó được khởi động**; profile không giảm tác động rò rỉ.
- Secret file trong Compose local thường được gắn theo khả năng implementation và có thể có backing file trên host; không mặc định có vault mã hóa hoặc rotation tự động.
- Người có đặc quyền điều khiển Docker daemon/container có phạm vi kiểm soát lớn hơn service user thông thường. **Không dùng profile như cách chống lại người đã có toàn quyền với Docker Engine**.

Tương tự, một service nằm trong profile `debug` vẫn có thể mount named volume hoặc bind mount nhạy cảm nếu Compose khai báo như vậy. Việc service “bị tắt theo mặc định” không phải biện pháp bảo vệ dữ liệu khi bất kỳ ai có quyền thực thi nó.

## 6. Lab tái tạo: API mặc định, inspector tùy chọn và smoke test

Chúng ta dựng một project phát triển nhỏ, cố ý có những dấu hiệu trực quan:

- `api`: luôn được chọn theo mặc định; Python HTTP server trả `/healthz`, `/api` và `/data`; dùng named volume và được cấp một **secret dummy**.
- `inspector`: service chẩn đoán thuộc profile `debug`; chạy HTTP server chỉ phục vụ trang văn bản **không nhạy cảm**, publish host port trên loopback; tham gia cùng network với API nhưng **không** được cấp secret API.
- `smoke`: job thuộc profile `tests`, kiểm tra API qua tên service trong network Compose; không cần publish port ra host.
- `appnet`: network chung cho các service khi chúng được chạy.
- `app_data`: named volume để minh họa dữ liệu bền vững độc lập với profile.

**Mục tiêu bảo mật của lab không phải tạo một admin server an toàn.** Lab cho thấy một công cụ trong profile debug vẫn có thể được khởi động và truy cập mạng khi người dùng Compose yêu cầu; file diagnostic phục vụ qua HTTP được giới hạn ở nội dung vô hại.

### 6.1. Cấu trúc project

~~~text
profile-security-lab/
├── compose.yaml
├── app.py
├── .env
├── .gitignore
├── diag/
│   └── index.html
└── secrets/
    └── api_token.txt
~~~

Tạo thư mục và **secret dummy chỉ dùng cho lab** trên Bash/Linux/macOS/WSL:

~~~bash
mkdir -p diag secrets
printf '%s\n' 'inspector-demo-no-sensitive-data' > diag/index.html
printf '%s\n' 'dummy-token-not-for-production' > secrets/api_token.txt
chmod 600 secrets/api_token.txt
~~~

Trên PowerShell, có thể tạo hai file nội dung tương tự bằng editor và cấu hình ACL phù hợp; lệnh `chmod` ở trên dành cho môi trường POSIX.

File `.gitignore`:

~~~gitignore
secrets/
.env.local
~~~

File `.env` chứa **chỉ cấu hình không nhạy cảm**:

~~~dotenv
API_PORT=8080
DEBUG_PORT=9090
APP_MODE=development
~~~

**Không đưa token thật vào Git, lịch sử shell hoặc file `diag/index.html`.** Quy tắc ignore không tự mã hóa file nguồn trên host.

### 6.2. File `app.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os

TOKEN = Path("/run/secrets/api_token")
DATA = Path("/state/data.txt")

# Chứng minh API được mount một secret dummy, KHÔNG đưa nội dung vào HTTP/log.
if not TOKEN.is_file() or TOKEN.stat().st_size == 0:
    raise RuntimeError("required secret file is missing or empty")

DATA.parent.mkdir(parents=True, exist_ok=True)
if not DATA.exists():
    DATA.write_text("persisted-demo-data\n", encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status: int, message: str) -> None:
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/healthz":
            self.respond(200, "ready\n")
        elif path == "/api":
            self.respond(200, "api-ok\n")
        elif path == "/data":
            self.respond(200, DATA.read_text(encoding="utf-8"))
        else:
            self.respond(404, "not found\n")

    def log_message(self, fmt: str, *args) -> None:
        print("%s - %s" % (self.client_address[0], fmt % args), flush=True)


if __name__ == "__main__":
    print(
        "API starting; mode=" + os.getenv("APP_MODE", "development"),
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Trong lab, file secret chỉ được kiểm tra **tồn tại và không rỗng**; server **không xác thực token trên các endpoint HTTP**. Vì vậy đây **không phải API production an toàn**. Khi xây dựng ứng dụng thật, ứng dụng phải thực sự kiểm tra authentication/authorization trên endpoint nhạy cảm, giới hạn dữ liệu và không dựa vào việc token được mount là bằng chứng người gọi HTTP có quyền.

### 6.3. File `compose.yaml`

~~~yaml
name: profile-security-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app.py:/app/app.py:ro
      - app_data:/state
    secrets:
      - api_token
    environment:
      APP_MODE: "${APP_MODE:-development}"
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
    networks:
      - appnet
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
    working_dir: /srv
    command: ["python", "-u", "-m", "http.server", "9000", "--bind", "0.0.0.0"]
    volumes:
      - ./diag:/srv:ro
    ports:
      - "127.0.0.1:${DEBUG_PORT:-9090}:9000"
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import urllib.request
        body = urllib.request.urlopen(
            "http://api:8000/api", timeout=5
        ).read()
        assert body == b"api-ok\n", body
        print("smoke passed")

networks:
  appnet:

volumes:
  app_data:

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

**Đọc đúng từng quyết định:**

| Service | Profile | Network | Port publish | Secret grant | Vai trò |
|---|---|---|---|---|---|
| `api` | Không có | `appnet` | `127.0.0.1:8080 → 8000` theo default env | `api_token` | API chính, luôn được xét khi `up` thông thường. |
| `inspector` | `debug` | `appnet` | `127.0.0.1:9090 → 9000` theo default env | Không | Diagnostic HTTP chỉ có file demo. |
| `smoke` | `tests` | `appnet` | Không | Không | Job kiểm tra HTTP nội bộ. |

`inspector` và `api` có mạng chung, nên inspector có thể truy cập `http://api:8000` khi chạy. Nhưng inspector không nhận file `/run/secrets/api_token` do không được grant. **Đây là hai quyết định độc lập: network membership và secret grant.**

Port inspector bind trên `127.0.0.1` thay vì wildcard để giảm phạm vi host access của lab. Đây vẫn **không phải lớp authentication**; các process có quyền phù hợp trên host có thể truy cập loopback, và cách Docker thực thi bind/routing còn phụ thuộc platform và phiên bản Engine. Không biến cách bind loopback thành phương án duy nhất bảo vệ admin UI thật.

### 6.4. Kiểm tra cấu hình

Từ thư mục `profile-security-lab`:

~~~bash
docker compose version
docker compose config -q
docker compose config --profiles
docker compose config
~~~

`config --profiles` hỗ trợ liệt kê tên profile được khai báo trong mô hình trên những phiên bản CLI tương ứng. Với lab, hai profile là `debug` và `tests`.

**Không hiểu nhầm output của `config` với service đang chạy.** Lệnh `config` có thể cho thấy định nghĩa của service có profile dù chúng chưa có container. Để xác minh runtime, dùng `docker compose ps -a` và `docker ps` theo đúng project/daemon.

Khi cần kiểm tra mô hình hiệu lực cho một invocation khác:

~~~bash
docker compose --profile debug config -q
docker compose --profile debug --profile tests config -q
~~~

Cả hai lệnh đều kiểm tra mô hình, không tự khởi động hay cấp thêm quyền Docker.

### 6.5. Thực hành 1 — chỉ `up` mặc định

Trên project mới chưa có container:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=50 api
~~~

Kỳ vọng chỉ `api` được khởi động, còn `inspector` và `smoke` chưa được chọn tự động.

Thử từ host:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/api
curl -i http://127.0.0.1:8080/data
~~~

Kết quả mong đợi:

- `/healthz` trả HTTP `200` với body `ready`.
- `/api` trả HTTP `200` với body `api-ok`.
- `/data` trả HTTP `200` với body `persisted-demo-data` từ named volume.

Ở bước này, `http://127.0.0.1:9090/` **không có inspector được Compose khởi động để phục vụ** trong một project mới sạch. Nhưng việc connection tới port 9090 bị từ chối **không chứng minh profile là biện pháp bảo mật**: nếu một process khác chiếm port đó, nó còn có thể phản hồi; nếu operator bật inspector, endpoint sẽ xuất hiện.

### 6.6. Thực hành 2 — bật profile debug

~~~bash
docker compose --profile debug up -d
docker compose --profile debug ps -a
docker compose port inspector 9000
~~~

Lệnh `port inspector 9000` tra host binding của **cổng bên trong container là 9000**. Với `DEBUG_PORT=9090` và cấu hình lab, output kỳ vọng có dạng:

~~~text
127.0.0.1:9090
~~~

Thử:

~~~bash
curl -i http://127.0.0.1:9090/
~~~

Kỳ vọng HTTP `200` cùng nội dung file:

~~~text
inspector-demo-no-sensitive-data
~~~

Đây là **HTTP server không có authentication** đang chạy, chỉ khác là dữ liệu được phục vụ trong lab không nhạy cảm. Nếu thay thư mục `./diag` bằng log, backup hoặc config chứa secrets, cùng một cơ chế có thể làm lộ dữ liệu. *Profile debug không tự bảo vệ nội dung được mount.*

### 6.7. Thực hành 3 — inspector dùng network API nhưng không có secret

Khi inspector đang chạy:

~~~bash
docker compose exec -T inspector python -c \
  "import urllib.request; print(urllib.request.urlopen('http://api:8000/api', timeout=5).read().decode().strip())"
~~~

Kỳ vọng:

~~~text
api-ok
~~~

Điều đó chứng minh inspector truy cập API bằng DNS service `api` trên `appnet`. Profile không chặn kết nối này.

Thử kiểm tra **không lộ nội dung secret**:

~~~bash
docker compose exec -T api sh -c \
  'test -s /run/secrets/api_token && echo "api secret mounted"'

docker compose exec -T inspector sh -c \
  'test ! -e /run/secrets/api_token && echo "inspector has no API secret mount"'
~~~

Đây là kết quả mong đợi theo cấu hình grant: API có file secret, inspector không có file ấy. **Nhưng không được suy ra** inspector có quyền admin chỉ vì gọi được API, hoặc ngược lại API không cần authentication vì inspector không có secret. Ranh giới secret mount chỉ là một phần của mô hình bảo vệ.

Không dùng `cat /run/secrets/api_token` hoặc `printenv` đầy đủ làm thao tác debug thông thường; giá trị có thể bị ghi vào terminal logs hoặc CI artifacts.

### 6.8. Thực hành 4 — chạy service thuộc profile mà không bật `--profile`

Dừng inspector để thấy tác dụng của target tường minh:

~~~bash
docker compose stop inspector
docker compose ps -a
~~~

Bây giờ gọi trực tiếp:

~~~bash
docker compose up -d inspector
docker compose ps -a
~~~

Kỳ vọng inspector được khởi động lại dù bạn không truyền `--profile debug`, vì chính service ấy được **nhắm đích**. Nếu `api` là dependency chưa sẵn sàng, Compose còn xét điều kiện `service_healthy` của nó.

Một người có quyền chạy Compose có thể làm điều này; profile **không hỏi mật khẩu** hoặc thực hiện kiểm tra người dùng riêng. Những service **khác** cùng profile không tự động được chạy chỉ vì bạn nhắm đích inspector.

### 6.9. Thực hành 5 — smoke test profile `tests`

Job `smoke` thuộc profile `tests` và không cần được bật thường trực. Gọi:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Kỳ vọng:

~~~text
smoke passed
~~~

Bạn cũng có thể nhắm trực tiếp job:

~~~bash
docker compose run --rm -T smoke
~~~

Dù không truyền `--profile tests`, Compose có thể chạy service `smoke` được nêu tên trực tiếp. Nó kiểm tra `http://api:8000/api` từ network nội bộ.

`run --rm` xóa container smoke một lần sau khi kết thúc; nó không thay thế việc kiểm soát ai được phép chạy test, không tự dọn mọi container khác và không xóa named volume `app_data`.

### 6.10. Thực hành 6 — cleanup đúng phạm vi

Sau khi kiểm tra, dừng và xóa tài nguyên project trong lab:

~~~bash
docker compose --profile debug --profile tests down
docker compose ps -a
~~~

Không dùng `down -v` nếu muốn giữ dữ liệu `app_data`. Cờ `-v` có thể xóa named volumes do Compose quản lý, không liên quan trực tiếp tới mục tiêu bật/tắt profile.

**Điểm then chốt:** Khi đã khởi động inspector, muốn nó ngừng phục vụ phải **dừng/xóa container thật** và xác minh endpoint/port. Đổi giá trị `COMPOSE_PROFILES` hoặc bỏ `--profile debug` ở invocation tiếp theo không phải thao tác “revoke” đối với container và tài nguyên đã có.

## 7. Ma trận kiểm thử: “không tự chạy” khác “không thể chạy”

Một số kết luận phải được phân biệt rõ:

| Tình huống | Quan sát có cơ sở | Kết luận không được rút ra |
|---|---|---|
| `up -d` không bật debug trên project mới | Inspector không được tự chọn. | “Không ai có thể khởi động inspector”. |
| `--profile debug up -d` | Inspector xuất hiện nếu triển khai thành công. | “Đã xác thực người dùng debug”. |
| `up -d inspector` | Inspector được nhắm trực tiếp, có thể khởi động. | “Muốn mở inspector bắt buộc bật profile”. |
| Inspector chạy cùng `appnet` với API | Có thể tìm/gọi API qua network nếu route và app cho phép. | “Profile phân đoạn hai service”. |
| Inspector không có `services.inspector.secrets` | Không được Compose mount secret từ khai báo không grant. | “Inspector đã được sandbox chống mọi đường đọc dữ liệu”. |
| Bỏ `COMPOSE_PROFILES` ở shell | Các lệnh Compose sau không tự bật profile đó qua biến shell. | “Container debug trước đó chắc chắn đã bị dừng”. |
| Inspector bind cổng trên loopback | Yêu cầu host binding hạn chế IPv4 loopback theo hỗ trợ Engine. | “Endpoint không cần auth và không có rủi ro bảo mật”. |
| `down` đã xóa container | Container của project được dọn theo ngữ nghĩa lệnh. | “Secret trên host, volume data hoặc quyền người dùng đã bị thu hồi”. |

Đây là khác biệt cốt lõi giữa **lifecycle convenience** và **security controls**.

## 8. Profiles và `depends_on`: dễ gặp lỗi khi dependency nằm trong profile khác

Profiles liên quan trực tiếp tới việc hình thành **tập service đang được xét**. Trong khi đó, `depends_on` mô tả dependency bắt buộc hoặc có điều kiện giữa service. Nếu thiết kế không phù hợp, mô hình có thể không hợp lệ hoặc lệnh startup không đạt kỳ vọng.

### 8.1. Dependency bắt buộc vào service tùy chọn

Ví dụ dễ sai:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      - inspector

  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
~~~

`api` là service mặc định nhưng lại bắt buộc chờ `inspector`, trong khi inspector bị loại khỏi tập service khi debug không được kích hoạt. Theo quy tắc profile/dependency của Compose, cấu hình này có thể không tạo được mô hình chạy hợp lệ khi không bật profile cần thiết.

Quan trọng hơn, **nếu API thực sự cần inspector để chạy thì inspector không còn là công cụ debug tùy chọn**. Hãy sửa thiết kế nghiệp vụ: API không nên phụ thuộc vào một diagnostic tool nếu nó có thể chạy độc lập.

### 8.2. Thiết kế đúng: optional phụ thuộc core

Mô hình lab sử dụng chiều quan hệ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    # Không depends_on inspector

  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
    depends_on:
      api:
        condition: service_healthy
~~~

Inspector cần API healthy để chẩn đoán, nhưng API **không** cần inspector. Đây là chiều dependency phù hợp với bản chất tùy chọn.

### 8.3. Nhiều profile và dependency giao chéo

Nếu service profile `tests` bắt buộc phụ thuộc vào một service chỉ thuộc `debug`, bạn phải kiểm tra profile nào được kích hoạt, service nào được nhắm đích và tính hợp lệ của mô hình sau khi lựa chọn.

Ví dụ:

~~~yaml
services:
  smoke:
    image: alpine:3.20
    profiles: ["tests"]
    depends_on:
      - inspector

  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
~~~

Không nên mong việc nhắm `smoke` sẽ tự kích hoạt **mọi profile của tất cả service phụ thuộc** theo ý bạn. Trong những tổ hợp profile không tương thích, Compose có thể báo dependency không xuất hiện trong mô hình hiệu lực. Hãy kiểm tra lệnh cụ thể bằng `docker compose config -q` và làm rõ quan hệ.

Nếu smoke thực sự cần inspector, có thể:

- Bật cả profile tương ứng trong workflow có kiểm soát, sau khi chắc rằng triển khai như vậy là cần thiết.
- Gắn profile tương thích cho các service nếu semantics nghiệp vụ cho phép.
- Tách job test thành service không phụ thuộc debug tool; trực tiếp kiểm thử API để tránh coupling.
- Thiết kế dependency tùy chọn bằng cơ chế được phiên bản Compose hỗ trợ, nhưng ứng dụng phải thực sự chịu được khi dependency vắng mặt.

Tùy chọn `depends_on.<dependency>.required: false` tồn tại trong các bản Compose v2 mới hơn; nó **không phải cơ chế bảo mật**, cũng không làm mọi tổ hợp profile không hợp lệ tự động trở nên hợp lệ. Tránh dùng nó chỉ để che một lỗi thiết kế dependency.

### 8.4. `service_healthy` không bảo đảm quyền truy cập

Trong lab, inspector dùng:

~~~yaml
depends_on:
  api:
    condition: service_healthy
~~~

Điều này có nghĩa inspector được điều phối sau khi API đạt healthcheck phù hợp. Nó không có nghĩa inspector được phép đọc mọi secret của API, cũng không chứng minh endpoint `/admin` của API được phép truy cập. Startup readiness, network reachability và application authorization là **ba trục khác nhau**.

## 9. Kiểm soát service debug/admin đúng cách

Một service debug có thể dùng nhiều quyền nhạy cảm hơn service thông thường:

- Đọc log ứng dụng chứa thông tin người dùng hoặc token.
- Truy cập DB/queue và sửa dữ liệu.
- Có endpoint HTTP cho phép upload file, thực thi lệnh hoặc xem state nội bộ.
- Mount thư mục host hoặc named volume có dữ liệu.
- Được cấp secret runtime hoặc biến môi trường nhạy cảm.
- Mount Docker socket `/var/run/docker.sock` để điều khiển daemon.

Chỉ đặt `profiles: ["debug"]` **không giảm quyền của container khi nó chạy**.

### 9.1. Bảo vệ endpoint thật bằng authentication/authorization

Nếu có trang admin, cần xác thực người dùng và kiểm tra quyền cho từng hành động (read, write, delete, export). Có thể đặt reverse proxy có authentication phía trước, hoặc dùng cơ chế auth của chính ứng dụng, tùy kiến trúc. Không nên chỉ dựa vào URL khó đoán, tên profile “bí mật” hoặc một header được client tùy ý tự đặt.

Nếu có dữ liệu nhạy cảm, thêm TLS theo đường truy cập thực tế, chính sách session, rate limit, audit log và quyền tối thiểu. Với các môi trường production, công cụ admin nên có đường truy cập được phê duyệt, có thể là VPN, identity-aware proxy hoặc môi trường quản trị riêng.

### 9.2. Giới hạn cổng host

Ưu tiên không publish cổng debug nếu chỉ cần truy cập từ container cùng network. Nếu cần từ laptop dev, cân nhắc bind loopback:

~~~yaml
services:
  inspector:
    profiles: ["debug"]
    ports:
      - "127.0.0.1:9090:9000"
~~~

Không đổi thành:

~~~yaml
ports:
  - "9090:9000"
~~~

mà không hiểu host binding và phạm vi public exposure. Bind wildcard có thể làm service reachable từ các interface host ngoài ý muốn tùy Docker Engine, firewall và topology. **Loopback là một biện pháp giảm bề mặt truy cập, không phải authentication**; còn cần bảo vệ bằng cơ chế ứng dụng và chính sách hạ tầng.

Đừng coi `docker compose port inspector 9000` trả `127.0.0.1:9090` là bằng chứng bảo mật tuyệt đối. Nó cho biết mapping hiện tại; việc client khác đi tới được hay không còn phụ thuộc host/network và phiên bản Docker.

### 9.3. Tách network theo nhu cầu

Nếu inspector chỉ cần kiểm tra HTTP của API, đặt nó vào network có API, không tự cho vào network nội bộ database. Service nào được nối cả `front` và `back` có thể trở thành điểm giao tiếp giữa hai vùng; cần review traffic và quyền của chính service đó.

Sử dụng `networks` hoặc chính sách firewall/network bổ sung để giảm đường kết nối trực tiếp. Đừng nhầm **không cùng network** với **không có cách nào truy cập**: service trung gian vẫn có thể cung cấp API/proxy cho đích khác.

### 9.4. Secrets và volumes theo nguyên tắc quyền tối thiểu

Một công cụ debug có thể không cần credential thật. Khi cần truy cập một hệ thống, cân nhắc credential chỉ đọc, phạm vi hẹp, có thời hạn ngắn và dễ thu hồi.

- Top-level `secrets` không tự grant cho mọi service; chỉ grant tại `services.<name>.secrets` nơi thực sự cần.
- Đừng mount nguyên thư mục `./secrets`, private SSH key hoặc thư mục cấu hình cloud vào tool debug chỉ để tiện.
- Đừng mount named volume database trực tiếp vào một tool tùy chọn trừ khi có quy trình kiểm tra an toàn; hai database process cùng sửa dữ liệu có thể gây hỏng.
- Nếu inspector cần đọc dữ liệu demo, dùng bind mount `:ro` và thư mục chỉ chứa dữ liệu không nhạy cảm như lab.
- Dữ liệu trên volume **có thể tồn tại sau `down`**; tắt profile không xóa dữ liệu, secret nguồn hay backup.

### 9.5. Tránh Docker socket và privileged mode

Các ví dụ debug trên internet đôi khi mount:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
~~~

Đây **không phải lựa chọn an toàn mặc định**. Tiến trình có quyền sử dụng Docker socket có thể có khả năng điều khiển container, mount host filesystem hoặc truy cập tài nguyên khác theo quyền của daemon. Đặt container ấy trong profile debug không hạn chế khả năng đó khi nó được chạy.

Tương tự, `privileged: true`, capability không cần thiết hoặc chạy root với filesystem ghi tự do làm tăng tác động nếu một tool bị khai thác. Ưu tiên công cụ không cần quyền đặc biệt, user ít quyền, mount read-only và giới hạn capabilities phù hợp với image.

### 9.6. Phân tách môi trường khi rủi ro cao

Nếu công cụ quản trị thật sự có thể phá hủy dữ liệu production, cân nhắc **môi trường quản trị riêng** với quyền người dùng/daemon/host hoặc network được kiểm soát, thay vì để tool nằm trong cùng project rồi chỉ gắn `profiles: ["admin"]`.

Project name riêng giúp tách một số tài nguyên do Compose quản lý, nhưng **không tạo security isolation tuyệt đối**, đặc biệt khi hai project cùng Docker daemon, dùng network external hoặc mount chung volume/host path. Với môi trường có dữ liệu nhạy cảm, phải đánh giá ranh giới host, daemon, quyền tài khoản và backend storage.

## 10. Chẩn đoán: tại sao service profile không chạy hoặc chạy bất ngờ?

### 10.1. Checklist lệnh quan sát

~~~bash
docker compose version
docker compose config -q
docker compose config --profiles
docker compose config
docker compose ps -a
docker compose logs --tail=80 api inspector
~~~

Với một service đã chạy:

~~~bash
docker compose port inspector 9000
docker compose exec -T inspector sh -c 'echo inspector-running'
~~~

Nếu service chưa chạy, `exec` sẽ không hoạt động — đó là bằng chứng về runtime, không phải cơ chế từ chối quyền theo profile.

Cần dùng **cùng project name (`-p` hoặc top-level `name`), cùng file `-f`, nguồn biến và Docker context** khi so sánh `config`, `up`, `ps`, `port` và `down`.

### 10.2. Bảng lỗi và cách xử lý

| Triệu chứng | Khả năng thường gặp | Kiểm tra và cách khắc phục |
|---|---|---|
| `inspector` không xuất hiện sau `up -d` | Profile `debug` chưa được bật và service không được nhắm đích. | Kiểm tra `profiles`, dùng `--profile debug` nếu có chủ đích. |
| Inspector bất ngờ khởi động trong CI | Runner có `COMPOSE_PROFILES=debug`, cờ `--profile debug` hoặc script nhắm đích inspector. | Xem invocation thực tế và environment không nhạy cảm; giới hạn workflow CI. |
| Inspector vẫn chạy sau khi bỏ `--profile debug` | Container đã khởi động từ lần trước; bỏ profile không đồng nghĩa stop. | `docker compose ps -a` rồi `docker compose stop inspector` hoặc teardown đúng project. |
| `docker compose up -d inspector` vẫn chạy dù không bật profile | Đây là hành vi nhắm đích trực tiếp. | Không xem profile là permission gate; phân quyền qua Docker/ứng dụng. |
| API không chạy khi inspector không bật | API có `depends_on` bắt buộc tới service chỉ có profile debug. | Đổi chiều dependency hoặc thiết kế optional đúng; kiểm tra config với profile thực tế. |
| Smoke không chạy khi `up -d` | Job thuộc profile `tests`. | Gọi `docker compose --profile tests run --rm -T smoke`. |
| Smoke lỗi vì API chưa healthy | `depends_on.condition: service_healthy` chưa thỏa mãn hoặc healthcheck kém. | `ps -a`, `logs api`, kiểm tra endpoint readiness. |
| Inspector truy cập được API dù chỉ thuộc debug | Hai service cùng network `appnet`. | Đây là network reachability; áp auth vào API, tách network nếu không cần. |
| Inspector không thấy `/run/secrets/api_token` | Không có grant ở `services.inspector.secrets`. | Đúng với lab; không thêm grant chỉ để phép thử debug “xanh”. |
| Inspector có thể xem dữ liệu nhạy cảm | Tool được mount dữ liệu/secret hoặc endpoint API thiếu authorization. | Rà soát volumes/secrets/ports/auth, giảm quyền và thu hồi credential nếu cần. |
| `curl :9090` bị refused mặc dù đã bật profile | Inspector lỗi startup, port đổi, bind mount sai hoặc chưa chạy. | `ps -a`, `logs inspector`, `docker compose port inspector 9000`. |
| `curl :9090` OK dù “debug off” | Container cũ còn chạy hoặc process khác đang giữ host port. | Xem `docker compose ps` và `docker ps`, xác định process owner. |
| `config -q` PASS nhưng startup lỗi | Cấu hình hợp lệ chưa bảo đảm port còn trống, file mount tồn tại, secret dùng được. | Kiểm tra lỗi `up`, logs, mount/source và Docker context. |
| Nhiều CI job dùng chung volume | External volume name cố định; profile và project name không tách nguồn dữ liệu đó. | Cấp resource riêng theo job hoặc tách backend rõ ràng. |
| Người vận hành nhầm môi trường | Docker context hoặc project name không đúng. | `docker context show`, `docker compose ls`, kiểm tra nơi thao tác trước khi start/stop. |

### 10.3. Luồng điều tra khi nghi service debug mở trái ý muốn

~~~mermaid
flowchart TD
    A["Phát hiện endpoint debug đang truy cập được"] --> B["Xác nhận host IP:port<br/>và container thực sự phục vụ"]
    B --> C["docker compose ps -a<br/>docker ps và port mapping"]
    C --> D{"Container thuộc project nào?"}
    D --> E["Kiểm tra Compose invocation:<br/>--profile, COMPOSE_PROFILES,<br/>direct target"]
    E --> F["Xác nhận network, secrets,<br/>volumes, mount, quyền Docker"]
    F --> G{"Có dữ liệu/credential nhạy cảm?"}
    G -->|Có| H["Hạn chế endpoint, thu thập bằng chứng,<br/>đánh giá rò rỉ, rotate nếu cần"]
    G -->|Không| I["Stop/remove đúng service;<br/>chặn tái khởi động ngoài ý muốn"]
    H --> I
    I --> J["Kiểm tra port đóng, policy quyền,<br/>workflow CI và alert"]
~~~

Trong sự cố bảo mật thật, thứ tự cô lập, giữ bằng chứng và thu hồi credential phải theo incident response của tổ chức. Không tự xóa logs/volumes khi còn cần điều tra.

## 11. Profile và vòng đời: đừng nhầm “disabled” với “removed”

Ví dụ một developer thực hiện:

~~~bash
docker compose --profile debug up -d
~~~

Sau đó mở terminal mới và chạy:

~~~bash
docker compose up -d
~~~

Lệnh thứ hai không mang cờ debug, nhưng nó **không phải lệnh đảo ngược** tác dụng khởi động inspector trước đó. Trạng thái runtime của project cần được kiểm tra:

~~~bash
docker compose ps -a
docker ps
~~~

Nếu muốn dừng inspector rõ ràng:

~~~bash
docker compose stop inspector
~~~

Hoặc teardown stack lab có kiểm soát:

~~~bash
docker compose --profile debug down
~~~

Trước khi chạy teardown ở project khác, đánh giá tác động đến service core và named volume. `down` dừng và xóa tài nguyên thuộc project theo phạm vi thực thi; nó **không** chỉ “tắt profile debug”.

**Phân biệt ba động từ:**

| Động từ | Mục tiêu | Ví dụ |
|---|---|---|
| Không chọn ở lần khởi động | Giảm thành phần khởi chạy theo mặc định. | Không truyền `--profile debug` cho một project mới sạch. |
| Dừng service đã chạy | Đảm bảo tiến trình debug thực sự không còn phục vụ. | `docker compose stop inspector` và kiểm tra trạng thái. |
| Thu hồi quyền/bí mật | Cắt khả năng truy cập về sau, kể cả token đã lộ. | Thay/thu hồi credential, sửa auth/ACL, quyền Docker, network policy. |

Chỉ hành động cuối cùng mới liên quan trực tiếp tới **quyền truy cập**; hai hành động đầu điều khiển vòng đời container.

## 12. Workflow CI: bật đúng profile, không làm lộ công cụ debug

Pipeline có thể có các nhiệm vụ khác nhau:

- Lint/build image.
- Khởi động API, DB và worker cho integration test.
- Chạy one-shot smoke test.
- Dùng container chẩn đoán khi test fail.
- Thu logs và dọn project.

Đừng mặc định mọi job đều gọi:

~~~bash
docker compose --profile debug --profile tests up -d
~~~

Lệnh này có thể tạo cả inspector HTTP không cần cho integration test và job one-shot cùng những service chạy lâu dài. Nếu inspector có mount nhạy cảm, việc bật debug trong pipeline có thể tăng bề mặt rò rỉ.

### 12.1. Khuyến nghị: khởi động core, chạy job test có mục tiêu

Với lab:

~~~bash
docker compose config -q
docker compose up -d api
docker compose --profile tests run --rm -T smoke
~~~

`smoke` là job được nhắm đích và được Compose điều phối sau khi API healthy theo cấu hình. Không cần bật profile debug.

Nếu cần chẩn đoán HTTP từ một container khác, chỉ chạy công cụ phù hợp khi có yêu cầu, kiểm soát logs và không cấp secret/volume rộng quá nhu cầu. Trong nhiều trường hợp, `docker compose logs`, `ps`, HTTP client và metrics đã đủ để điều tra.

### 12.2. Giữ mã thoát kiểm thử

Một script Bash minh họa:

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose config -q || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose up -d api || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=100 api
fi

docker compose --profile debug --profile tests down || true
exit "$rc"
~~~

Script kiểm tra đúng đường API và giữ mã thoát `smoke`. Lệnh `logs` hoặc cleanup thành công **không làm một bài test fail trở thành pass**. Nếu job chạy song song, dùng project name riêng và cổng host không trùng; tránh external volume chung có quyền ghi nếu không có nhu cầu chia sẻ.

Chú ý: Teardown trong ví dụ chỉ phù hợp với **project lab/CI được phép dọn toàn bộ**. Không copy nguyên lệnh `down` vào môi trường production chỉ để dừng một tool debug, vì nó có thể dừng cả service core.

### 12.3. Quy trình bảo mật CI cho debug profiles

Nên kiểm tra ít nhất:

1. Pipeline mặc định không đặt `COMPOSE_PROFILES=debug` ngoài ý muốn.
2. Debug service không được publish port ra interface công cộng khi không có yêu cầu và biện pháp bảo vệ.
3. Dịch vụ quản trị không mount Docker socket, volume production hay secret thật chỉ để debug nhanh.
4. Job smoke chạy bằng quyền tối thiểu và không dùng credential production nếu chỉ cần kiểm tra demo endpoint.
5. Thao tác cho phép bật debug được kiểm soát ở **hệ thống CI/daemon/quyền người dùng**, không bằng tên profile.
6. Logs và artifacts không chứa kết quả `printenv`, token, dữ liệu người dùng hoặc Docker inspect chưa lọc.
7. Kết thúc job, kiểm tra các container/port không còn mở theo quy trình teardown.
8. Những công cụ cần truy cập production phải có luồng phê duyệt và audit độc lập với profile.

## 13. Tình huống thực tế cần phân tích

### Tình huống A — Admin UI “được giấu” sau profile

Một project định nghĩa:

~~~yaml
services:
  adminer:
    image: adminer:4
    profiles: ["debug"]
    ports:
      - "8081:8080"
    networks:
      - backend
~~~

Đoạn này chỉ minh họa một cấu hình dễ tạo rủi ro; không hướng dẫn triển khai công cụ quản trị DB public. `profiles: [debug]` làm Adminer không tự được chọn trong `up` thông thường ở project mới, nhưng khi container được bật nó có mapping host và network backend. **Profile không áp dụng auth cho Adminer** và không chứng minh DB được bảo vệ.

Thiết kế an toàn hơn cần xem xét có thật sự cần UI quản trị không, cách cấp tài khoản SQL tối thiểu, authentication, hạn chế host IP, network access, TLS/VPN và quy trình dọn container.

### Tình huống B — Debug job nhận quyền Docker socket

Một service debug được cấp:

~~~yaml
services:
  toolbox:
    image: example/toolbox:dev
    profiles: ["debug"]
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

Rủi ro không mất đi khi thêm profile. Nếu toolbox bị compromise hoặc code của tool không đáng tin cậy, việc có thể điều khiển Docker daemon có thể gây tác động tới nhiều container và dữ liệu của host. Cần loại bỏ mount socket nếu không có nhu cầu thật hoặc dùng một cơ chế kiểm soát quản trị riêng.

### Tình huống C — Hai project dùng cùng external volume

Project A chạy API, project B chạy reporter thuộc profile `reports`. Cả hai dùng:

~~~yaml
volumes:
  shared_data:
    external: true
    name: organization_shared_data
~~~

Dù reporter chỉ khởi động khi bật profile, một khi chạy nó vẫn có thể truy cập volume theo quyền mount. Việc tắt profile không tự xóa/mã hóa/thu hồi dữ liệu. Project name khác nhau cũng không làm external volume tên cố định trở thành hai kho tách biệt.

### Tình huống D — Healthcheck và profile khiến job bị chặn

Một job `smoke` thuộc `tests` phụ thuộc `api` với `condition: service_healthy`. Khi API unhealthy, smoke có thể không khởi động theo điều kiện. Đây là một thất bại **readiness/dependency**, không phải thiếu quyền vì profile tests “khóa” job.

Cần kiểm tra `docker compose ps -a`, `logs api`, endpoint health và cấu hình dependency, rồi mới quyết định xử lý. Không xóa healthcheck hoặc grant thêm secret cho smoke chỉ để làm câu lệnh chạy.

## 14. Bài tập thực hành

### Bài A — Dự đoán tập service theo profile

Cho:

~~~yaml
services:
  api:
    image: python:3.12-alpine
  db:
    image: mariadb:11.4
  inspector:
    image: python:3.12-alpine
    profiles: ["debug"]
  smoke:
    image: alpine:3.20
    profiles: ["tests"]
~~~

Trong điều kiện các service được định nghĩa runnable phù hợp và project mới sạch, hãy xác định service nào được chọn bởi:

~~~bash
docker compose up -d
docker compose --profile debug up -d
docker compose --profile tests up -d
docker compose up -d inspector
~~~

**Tiêu chí đạt:** Phân biệt service không profile với service theo profile và giải thích được ý nghĩa của **nhắm đích inspector** dù không có cờ `--profile debug`.

### Bài B — Bác bỏ luận điểm “profile là password”

Một đồng nghiệp nói: “Không ai có thể vào admin UI vì mình đặt `profiles: [debug]` và không bật debug khi chạy mặc định.” Hãy phản biện bằng ít nhất bốn luận điểm: direct target, biến/cờ kích hoạt, container đã chạy từ trước, và HTTP auth/network/host port.

**Tiêu chí đạt:** Không chỉ nói “profile không an toàn” mà phân biệt rõ **lựa chọn khởi động** với **authentication/authorization**.

### Bài C — Xác minh network không bị chia theo profile

Dùng lab ở phần 6:

~~~bash
docker compose up -d
docker compose --profile debug up -d
docker compose exec -T inspector python -c \
  "import urllib.request; print(urllib.request.urlopen('http://api:8000/api').status)"
~~~

**Tiêu chí đạt:** Inspector có thể gọi API qua network chung dù thuộc debug profile. Nêu vì sao nếu API có endpoint nhạy cảm, nó vẫn phải xác thực và phân quyền.

### Bài D — Xác minh secret grant theo service

Trong lab:

~~~bash
docker compose exec -T api sh -c \
  'test -s /run/secrets/api_token && echo mounted'

docker compose exec -T inspector sh -c \
  'test ! -e /run/secrets/api_token && echo not-mounted'
~~~

**Tiêu chí đạt:** Hiểu rằng API nhận secret do `services.api.secrets`, inspector không nhận do thiếu grant; khác biệt này **không phát sinh từ tên profile**. Không in nội dung secret.

### Bài E — Sửa dependency sai

Một service core có `depends_on: [metrics]` trong khi metrics chỉ chạy ở profile `observability`. Hãy đề xuất cách sửa nếu metrics thật sự tùy chọn, nêu lý do không buộc API phải chờ metrics trong mọi môi trường. Với bản Compose có hỗ trợ `required: false`, hãy phân tích giới hạn và kiểm tra config theo từng profile.

**Tiêu chí đạt:** Giữ core không phụ thuộc bắt buộc vào công cụ quan sát không thiết yếu.

### Bài F — Đánh giá cấu hình admin debug

Cho:

~~~yaml
services:
  debug_admin:
    image: example/admin:dev
    profiles: ["debug"]
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ./secrets:/secrets
    ports:
      - "9090:9090"
~~~

Hãy tìm ít nhất năm rủi ro bảo mật và thiết kế giải pháp giảm rủi ro: bỏ quyền không cần, loại Docker socket, chỉ cấp secret cần thiết, bảo vệ endpoint, giới hạn network/host IP, auth và audit.

**Tiêu chí đạt:** Không đề xuất “đổi tên profile thành admin-secure” làm giải pháp.

### Bài G — Vòng đời khi tắt profile

Bạn đã dùng `docker compose --profile debug up -d` để chạy inspector. Sau đó chạy `docker compose up -d` không có profile. Hãy nêu những giả định không được đưa ra, câu lệnh kiểm tra trạng thái và thao tác dừng inspector có chủ đích.

**Tiêu chí đạt:** Không coi bỏ flag là thu hồi quyền hay lệnh stop.

### Bài H — CI test không bật debug

Viết quy trình chạy API, job smoke thuộc `tests`, giữ exit code và cleanup sau khi test. Nêu vì sao không cần bật profile `debug` và vì sao dùng project name riêng không tự phân tách external volume có tên cố định.

**Tiêu chí đạt:** CI không mở công cụ admin không cần thiết, test lỗi phải trả nonzero và cleanup không che lỗi.

### Bài I — Kiểm soát môi trường và Docker daemon

Giả sử có ba môi trường dev, staging và prod cùng dùng file Compose có tool debug. Hãy thiết kế cách hạn chế ai được phép bật tool, lựa chọn network/port/secret, và cách thu hồi credential nếu tool bị lộ. Nêu rõ ranh giới giữa profile, hệ thống CI/IAM, host/daemon permissions và application authorization.

**Tiêu chí đạt:** Profile chỉ dùng để chọn service; các quyết định bảo mật nằm ở cơ chế phù hợp.

## 15. Câu hỏi ôn tập

1. Mục đích chính của `services.<name>.profiles` là gì?
2. Service không có `profiles` khác service có `profiles: [debug]` như thế nào khi `docker compose up -d` được gọi trên project mới?
3. Vì sao `docker compose up -d inspector` có thể chạy inspector dù không có `--profile debug`?
4. `COMPOSE_PROFILES` có phải bí mật hay credential để cấp quyền không?
5. Nếu một container debug đã chạy, bỏ profile ở lần Compose tiếp theo có tự đóng cổng và thu hồi quyền không?
6. Hai service có profile khác nhau nhưng cùng network có thể trao đổi HTTP với nhau khi đều đang chạy không?
7. Vì sao chỉ có top-level `secrets` hoặc chỉ có profile `debug` chưa quyết định file secret có được mount vào inspector?
8. Nếu inspector có `ports: ["9090:9000"]`, profile debug có ngăn host truy cập cổng đó khi inspector chạy không?
9. Tại sao bind debug vào `127.0.0.1` là biện pháp giảm tiếp xúc nhưng chưa phải authentication?
10. Vì sao mount Docker socket vào một service thuộc profile debug vẫn là rủi ro lớn?
11. Quan hệ `api depends_on inspector` có vấn đề gì nếu inspector bị tắt theo profile và API thật ra không cần nó?
12. `depends_on.condition: service_healthy` giải quyết vấn đề startup nào và không giải quyết quyền truy cập nào?
13. Dùng `--profile debug --profile tests up -d` có thể vô tình khởi động thêm những thành phần nào?
14. Vì sao project name riêng chưa đủ bảo đảm cô lập dữ liệu nếu cùng external volume hoặc Docker daemon?
15. Những kiểm tra tối thiểu nào cần thực hiện khi phát hiện công cụ admin/debug đang mở bất ngờ?
16. Khi nào nên đặt một công cụ quản trị trong môi trường/daemon riêng thay vì chỉ gắn profile?
17. Phân biệt rõ **“không được chọn để khởi động”**, **“đã dừng”** và **“không được phép truy cập”**.

**Ghi nhớ:** **Profile không phải cơ chế bảo mật.** `profiles`, `--profile` và `COMPOSE_PROFILES` chỉ điều khiển **lựa chọn service trong các invocation Compose**. Một service có profile vẫn có thể được nhắm đích để chạy; container đã chạy không tự được dừng chỉ vì profile không xuất hiện trong lệnh sau; khi chạy, nó vẫn có các network, ports, secrets, volumes và quyền Docker đã cấu hình. Hãy dùng profile để quản lý **dịch vụ tùy chọn**, còn authentication, authorization, network policy, secret grants, giới hạn host port, quyền daemon và quy trình audit mới là những lớp cần thiết để bảo vệ hệ thống.

