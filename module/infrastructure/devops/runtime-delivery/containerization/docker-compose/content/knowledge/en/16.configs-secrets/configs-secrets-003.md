# Khai báo secrets từ nguồn được hỗ trợ và cấp quyền theo service trong Docker Compose

## Mục tiêu học tập

Một stack Docker Compose có thể chạy nhiều service: API nhận HTTP, worker xử lý tác vụ, database lưu dữ liệu trên named volume, gateway đóng vai trò reverse proxy. Không phải service nào cũng cần cùng một mật khẩu hay token. Ví dụ API cần credential truy cập database, nhưng gateway chỉ chuyển tiếp HTTP và **không nên** được cấp credential ấy.

Trong chương **Configs và secrets**, chúng ta học cách khai báo **nguồn secret** tại cấp cao nhất của file Compose, rồi **cấp quyền riêng cho từng service** bằng thuộc tính `services.<service>.secrets`. Đây là một mô hình *explicit grant*: khai báo một secret có tồn tại trong mô hình không đồng nghĩa mọi container đều nhận được nó.

Sau bài này, bạn có thể:

1. Phân biệt ba cách tham chiếu nguồn secret thường gặp trong Compose: `file`, `environment` và `external`, đồng thời nhận biết điều kiện hỗ trợ của từng môi trường.
2. Viết cú pháp ngắn và dài để cấp secret theo service, đổi tên file mount bằng `target`, hiểu các trường `uid`, `gid` và `mode` cùng giới hạn triển khai.
3. Đọc secret ở đường dẫn `/run/secrets/<tên>` thay vì đưa mật khẩu trực tiếp vào `environment`, `command` hay `build.args`.
4. Dựng một lab có API, probe và auditor để chứng minh hai container cùng network nhưng **không tự chia sẻ quyền đọc secret**.
5. Kiểm tra mô hình với `docker compose config`, thử quyền truy cập bằng `exec`/`run` mà không in giá trị bí mật ra log.
6. Áp dụng cơ chế secret trong stack MariaDB có network, healthcheck và volume bền vững; phân biệt runtime secrets với build secrets.
7. Chẩn đoán lỗi thiếu secret, sai nguồn, sai tên, sai quyền file, hỗ trợ nền tảng và credential hết hạn.

> **Phạm vi kỹ thuật:** ví dụ sử dụng Docker Compose v2 chạy ứng dụng trên Docker Engine theo cách thông thường, không mặc định có Docker Swarm. Mức hỗ trợ `secrets.environment`, external secrets, long syntax và cơ chế gắn file phụ thuộc phiên bản Compose/Engine, nền tảng và backend. Kiểm tra `docker compose version` và `docker compose config` trong môi trường thực tế. Docker Compose local **không tự cung cấp một vault quản lý vòng đời secret hay mã hóa file nguồn trên host**.

## 1. Vì sao cần secret thay vì viết mật khẩu trong Compose?

Xem ví dụ không nên sử dụng:

~~~yaml
services:
  api:
    image: example/api:dev
    environment:
      DB_PASSWORD: "a-real-password-would-be-dangerous-here"
~~~

Giá trị mật khẩu được ghi ngay trong YAML. Nếu file này được đưa lên Git, đính kèm ticket hoặc chia sẻ trong ảnh chụp, mật khẩu có thể lộ. Ngay cả khi thay bằng `${DB_PASSWORD}` từ môi trường của máy, giá trị có thể được nội suy vào cấu hình hiệu lực, xuất hiện trong `docker compose config` hoặc thông tin runtime mà người có quyền quan sát Docker truy cập được.

Cách thiết kế ưu tiên là cấp một **file bí mật** cho đúng service cần đọc:

~~~yaml
services:
  api:
    image: example/api:dev
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Trong ví dụ này:

- `secrets.db_password.file` mô tả nguồn dữ liệu bí mật trên host.
- `services.api.secrets: [db_password]` cấp secret đó cho service `api`.
- `DB_PASSWORD_FILE` chỉ chứa **đường dẫn file**, không chứa mật khẩu.
- Ứng dụng phải hỗ trợ đọc file ở đường dẫn đó. Không phải mọi image đều hỗ trợ hậu tố `_FILE`. Một biến tùy ý `DB_PASSWORD_FILE` **không tự khiến chương trình đọc file**.

Đây là khác biệt quan trọng: Compose có thể gắn file secret, nhưng ứng dụng/entrypoint mới là nơi quyết định sử dụng nội dung của file ấy như thế nào.

### Ba ranh giới khác nhau

~~~mermaid
flowchart LR
    Src["Nguồn secret<br/>file / environment / external"]
    Def["Top-level secrets<br/>khai báo tên logic"]
    Grant["services.api.secrets<br/>cấp quyền rõ ràng"]
    Mount["Container api<br/>/run/secrets/db_password"]
    App["Ứng dụng đọc file<br/>khi cần credential"]
    Other["Container gateway<br/>không được cấp secret"]

    Src --> Def --> Grant --> Mount --> App
    Def -.->|"Không tự động cấp"| Other
~~~

**Top-level source** không phải **service grant**. Có hai bước độc lập: (1) xác định secret là gì, lấy từ đâu; (2) xác định service nào được phép đọc nó.

## 2. Những nguồn secret mà Compose có thể sử dụng

Docker Compose hỗ trợ những dạng nguồn secret theo Compose Specification và khả năng thực thi của nền tảng. Với Docker Compose local hiện đại, hai nguồn phổ biến để thực hành là **file** và **environment**. Dạng **external** dùng để tham chiếu secret đã được cung cấp ngoài mô hình hiện tại, nhưng chỉ vận hành khi platform/backend thực tế có cơ chế và hỗ trợ phù hợp.

| Nguồn | Khai báo cấp cao | Ý nghĩa | Điều phải bảo đảm |
|---|---|---|---|
| File trên máy chạy Compose | `file: ./secrets/api_token.txt` | Lấy nội dung từ một file nguồn. | File tồn tại, đúng quyền đọc, không nằm trong Git và được bảo vệ trên host. |
| Biến môi trường của môi trường Compose | `environment: JOB_PASSPHRASE` | Lấy nội dung từ biến môi trường được cung cấp cho Compose. | Biến có giá trị, phiên bản hỗ trợ, nguồn secret CI/shell được quản lý cẩn thận. |
| Secret external | `external: true` kèm `name` nếu cần | Dùng một secret đã tồn tại trong nền tảng. | Nền tảng đó thực sự hỗ trợ tham chiếu external secret và tài nguyên đã được cấp phát. |

### 2.1. Secret nguồn `file`

~~~yaml
secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Đường dẫn `./secrets/api_token.txt` trỏ đến file nguồn của project. Compose đọc hoặc tham chiếu file theo ngữ nghĩa của implementation, rồi làm file đó sẵn có tại mount secret của service được cấp quyền.

**Không đặt nội dung token trực tiếp vào YAML**. Ví dụ này khai báo **đường dẫn**, không chứa credential.

Một số điểm cần nhớ:

- File phải có trước khi container cần sử dụng secret. Nếu thiếu, thao tác Compose có thể thất bại khi dựng service hoặc mount.
- File nguồn cần được bảo vệ bằng quyền filesystem, chính sách CI, quy tắc sao lưu và loại trừ khỏi Git.
- Với Compose local, file secret có thể được thực hiện bằng một dạng bind mount chỉ đọc; không suy ra rằng file nguồn đã được mã hóa trên đĩa host.
- Đường dẫn tương đối phụ thuộc cách Compose xác định file/project và tùy chọn `-f`/`--project-directory`. Khi chạy từ môi trường khác, kiểm tra `docker compose config` và file nguồn thực tế.
- Nếu dùng user không phải root trong container, cần kiểm tra quyền đọc thật. Đừng tùy tiện `chmod 777` file bí mật để xử lý `permission denied`.

### 2.2. Secret nguồn `environment`

~~~yaml
secrets:
  job_passphrase:
    environment: JOB_PASSPHRASE
~~~

Đây **không** phải mục `services.<service>.environment`. Nó là một **nguồn secret cấp cao**, cho biết Compose lấy nội dung từ biến tên `JOB_PASSPHRASE` trong môi trường có sẵn.

Ví dụ chỉ dùng **giá trị giả của lab** với Bash:

~~~bash
export JOB_PASSPHRASE='demo-only-passphrase'
~~~

Với PowerShell:

~~~powershell
$env:JOB_PASSPHRASE = "demo-only-passphrase"
~~~

Trong pipeline thật, credential nên được cấp qua tính năng secret của CI hoặc hệ thống quản lý bí mật; tránh gõ token thật trực tiếp trong lệnh lưu lịch sử shell. Một số phiên bản Docker Compose hỗ trợ `environment` làm nguồn secret, nhưng không phải mọi phương thức triển khai (chẳng hạn những quy trình Swarm cũ) đều hỗ trợ tương tự. Hãy kiểm tra ngay bằng `docker compose config -q` và một lab không nhạy cảm.

**Không đồng nhất với:**

~~~yaml
services:
  worker:
    environment:
      JOB_PASSPHRASE: "${JOB_PASSPHRASE}"
~~~

Dòng trên truyền **nội dung** vào biến môi trường runtime của worker. Nó không tạo file secret có cơ chế grant riêng và có thể làm credential lộ trong thông tin cấu hình. Nếu ứng dụng đọc được file, hãy ưu tiên cấp qua `secrets`.

### 2.3. Secret `external` và giới hạn môi trường local

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - organization_api_token

secrets:
  organization_api_token:
    external: true
    name: organization_api_token_v1
~~~

Cấu hình trên yêu cầu một secret mang tên `organization_api_token_v1` **đã tồn tại** ở nơi mà nền tảng Compose đang sử dụng có thể tham chiếu. Compose không tự tạo secret external ấy từ một file nguồn mới.

**Không coi ví dụ này là một lab chắc chắn chạy được với `docker compose up` trên Docker Engine local thông thường.** Docker Engine cung cấp cơ chế secret được quản lý trong Docker Swarm, nhưng Swarm secrets và cách `docker compose up` triển khai secret local **không mặc nhiên là cùng một backend**. Việc chạy `docker secret create` trong Swarm cũng không bảo đảm một Compose local thông thường sẽ tiêu thụ được secret đó qua `external: true`. Chỉ dùng sau khi xác nhận tài liệu/khả năng hỗ trợ của nền tảng được triển khai.

Ngoài ra, với `external: true`, mục đích chỉ là **tham chiếu**: không khai báo đồng thời các trường tạo nguồn như `file` hoặc `environment` rồi kỳ vọng Compose tự kết hợp chúng.

### 2.4. `name` là tên nguồn, không phải quyền cho service

~~~yaml
secrets:
  app_credential:
    file: ./secrets/credential.txt
    name: shared-app-credential
~~~

`app_credential` là khóa logic trong mô hình; `name` điều chỉnh tên thực mà nền tảng dùng khi hỗ trợ. Điều này **không có nghĩa** mọi service có quyền đọc. Tên nguồn và quyền truy cập của service là hai khái niệm khác nhau; chỉ những service liệt kê secret trong `services.<service>.secrets` mới được Compose cấp mount theo khai báo.

## 3. Cấp quyền theo service: dạng ngắn và dạng dài

### 3.1. Dạng ngắn

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - db_password

  gateway:
    image: nginx:1.27-alpine
    # Không có mục secrets

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Chỉ `api` được cấp `db_password`. Container `gateway` không tự có file `/run/secrets/db_password` do cùng project, cùng network hay do top-level secret tồn tại.

Với tên nguồn `db_password`, vị trí mặc định bên trong container Linux thường là:

~~~text
/run/secrets/db_password
~~~

Đường dẫn có thể khác theo nền tảng container; bài này dùng ví dụ Linux container. Mount là file, không phải biến môi trường. Nếu service cần nhiều secret, liệt kê từng tên:

~~~yaml
services:
  api:
    secrets:
      - db_password
      - api_token
~~~

### 3.2. Dạng dài

Dạng dài cho phép chỉ định rõ nguồn và tên file xuất hiện ở phía container:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - source: db_password
        target: database_password
      - source: api_token
        target: api_token

secrets:
  db_password:
    file: ./secrets/db_password.txt
  api_token:
    file: ./secrets/api_token.txt
~~~

Trong container `api`, ứng dụng có thể đọc:

~~~text
/run/secrets/database_password
/run/secrets/api_token
~~~

Tên `source` phải khớp **khóa secret cấp cao**. Tên `target` là tên file/path mà service nhìn thấy, không phải lệnh tạo bản sao secret mới trên host. Nếu không chỉ định `target`, tên đích thường trùng với `source`.

**Một trường hợp thực tế:** Thư viện cũ yêu cầu file credential dưới tên `database_password`, còn nền tảng quản lý nguồn theo tên `db_password`. Dạng dài giúp bạn ánh xạ tên mà không phải đổi cấu trúc kho secret nguồn.

### 3.3. `uid`, `gid` và `mode`: có trong spec, nhưng cần kiểm chứng triển khai

Compose Specification có các thuộc tính bổ sung trong dạng dài:

~~~yaml
services:
  api:
    secrets:
      - source: api_token
        target: api_token
        uid: "1000"
        gid: "1000"
        mode: 0440
~~~

Ý định là quy định ownership và quyền đọc của file secret trong container. `mode` dùng biểu diễn quyền kiểu Unix; bit ghi không được dùng để làm secret mount thành writable. Tuy nhiên:

- **Docker Compose local với secret nguồn `file` có thể dùng bind mount**, nên các trường `uid`, `gid`, `mode` không được hỗ trợ/applied đầy đủ như cách một secret store nền tảng quản lý file ảo.
- Không suy ra file sẽ có chính xác UID/GID/mode như YAML ở mọi hệ điều hành hoặc phiên bản.
- Khi ứng dụng chạy `USER 1000`, phải kiểm tra đọc file thật bằng chính user đó; có thể cần điều chỉnh quyền của file nguồn và cơ chế cấp phát secret.
- Mức permission `0440` không thay thế nguyên tắc cấp quyền theo **service**. Một process khác trong cùng container có đủ quyền filesystem vẫn có thể đọc file.

Đối với lab ở phần sau, chúng ta **không phụ thuộc** vào `uid`, `gid`, `mode` để bảo đảm tính chạy được. Đây là phần mở rộng cần thử riêng theo platform.

### 3.4. Grant không phải chính sách phân quyền giữa mọi tiến trình

Nếu service `api` được cấp secret, những tiến trình trong **container api** có khả năng đọc đường dẫn mount, tùy quyền filesystem và user đang chạy. Compose không cung cấp cơ chế “chỉ process A trong một container được đọc, process B cùng container không được đọc” chỉ vì có `services.api.secrets`.

Do đó, với phần mềm không đáng tin cậy, chỉ cấp secret cho container có mã nguồn, dependency và entrypoint được kiểm soát. Không mount Docker socket hay chạy container đặc quyền không cần thiết; người có quyền quản trị Docker Engine có khả năng quan sát/điều khiển container và không bị ngăn bởi việc không có secret trong một service khác.

## 4. Bài lab có thể tái tạo: API, probe và auditor

Mục tiêu lab là chứng minh ba kết quả riêng:

1. API được cấp **file-based secret** và đọc được file mà không in nội dung.
2. Auditor được cấp **environment-based secret** nhưng không nhận secret của API.
3. Probe **không được cấp secret nào**, nhưng vẫn có thể kiểm tra HTTP của API trên cùng network.

Đây là một bài thực hành Compose độc lập, sử dụng image công khai và dummy secrets. Không cần database hay registry riêng tư để chạy.

### 4.1. Cấu trúc project

~~~text
secret-grant-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
└── secrets/
    └── api_token.txt
~~~

Tạo file nguồn secret và thư mục trên Linux/macOS/WSL:

~~~bash
mkdir -p secrets
printf 'dummy-api-token-not-for-production\n' > secrets/api_token.txt
~~~

Trên Windows có thể dùng editor để tạo file UTF-8 chỉ chứa một dòng giá trị demo. Đảm bảo quyền đọc file phù hợp với Docker Engine và user của container; sau này nếu sử dụng credential thật, dùng cơ chế cấp file an toàn/secret store, hạn chế quyền và tránh chép vào nguồn Git.

Tạo `.gitignore`:

~~~gitignore
secrets/
.env
.env.*
~~~

Nếu sau này project có bước build image, `.dockerignore` giúp loại đường dẫn nhạy cảm khỏi build context:

~~~dockerignore
secrets/
.git/
.env
.env.*
~~~

`.gitignore` ngăn việc vô tình commit, còn `.dockerignore` ngăn gửi file vào build context. **Không cái nào mã hóa file trên máy của bạn**. Giữ secret ở vùng lưu trữ an toàn và đừng dựa vào ignore như cơ chế bảo mật duy nhất.

Chuẩn bị biến nguồn secret thứ hai bằng giá trị dummy:

~~~bash
export JOB_PASSPHRASE='demo-only-passphrase'
~~~

Nếu dùng PowerShell:

~~~powershell
$env:JOB_PASSPHRASE = "demo-only-passphrase"
~~~

Giữ biến trong môi trường của terminal sẽ chạy các lệnh Compose. Khi dùng secret thật ở CI, lấy từ công cụ quản lý bí mật của runner thay vì dán trực tiếp vào lệnh.

### 4.2. File `compose.yaml`

~~~yaml
name: secret-grant-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /srv
    command:
      - /bin/sh
      - -ec
      - |
        test -s "$$APP_TOKEN_FILE"
        echo "api: required secret file is readable"
        exec python -m http.server 8000 --bind 0.0.0.0
    environment:
      APP_TOKEN_FILE: /run/secrets/api_token
      APP_MODE: development
    secrets:
      - source: api_token
        target: api_token
    networks:
      - appnet
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    volumes:
      - api_data:/srv
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  probe:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        test ! -e /run/secrets/api_token
        test ! -e /run/secrets/job_passphrase
        wget -q -O /dev/null http://api:8000/
        echo "probe: HTTP works; no secret was granted"

  auditor:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - appnet
    secrets:
      - source: job_passphrase
        target: job_passphrase
    command:
      - /bin/sh
      - -ec
      - |
        test -s /run/secrets/job_passphrase
        test ! -e /run/secrets/api_token
        echo "auditor: only the assigned secret is readable"

networks:
  appnet:

volumes:
  api_data:

secrets:
  api_token:
    file: ./secrets/api_token.txt
  job_passphrase:
    environment: JOB_PASSPHRASE
~~~

**Cách đọc cấu hình:**

| Service | Secret được cấp | Secret không được cấp | Vì sao |
|---|---|---|---|
| `api` | `api_token`, mount tên `api_token` | `job_passphrase` | API chỉ cần token để kiểm tra lúc khởi động. |
| `probe` | Không có | Cả hai | Probe chỉ kiểm tra HTTP; cùng network không mang lại quyền đọc secret. |
| `auditor` | `job_passphrase` từ nguồn environment | `api_token` | Chỉ job kiểm tra được cấp nguồn bí mật của nó. |

Trong service `api`, `$$APP_TOKEN_FILE` **cố ý có hai dấu dollar**. Compose sẽ giữ một dấu dollar cho shell trong container, để `/bin/sh` lấy giá trị `APP_TOKEN_FILE` runtime. Nếu viết `$APP_TOKEN_FILE`, Compose có thể cố nội suy từ môi trường host trước khi container chạy.

Script chỉ chạy `test -s` và in thông báo cố định; **không `cat` hoặc `echo` giá trị secret**. HTTP server có thể đọc volume `api_data` ở `/srv`; việc dùng named volume chỉ minh họa dữ liệu bền vững, không dùng volume để thay cơ chế secrets.

### 4.3. Kiểm tra Compose trước khi tạo container

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

Lệnh `config -q` giúp kiểm tra YAML và khả năng xử lý nguồn secret ở phiên bản đang dùng. `config` cho biết service `api` có `api_token`, service `auditor` có `job_passphrase` và `probe` không có secret grant.

Không dùng `docker compose config` để công bố tài liệu chứa credential thực: một số trường environment/args trong project khác có thể được nội suy và in ra. Trong lab này, `JOB_PASSPHRASE` chỉ dùng như một nguồn secret; vẫn nên tránh đăng toàn bộ output/biến môi trường của host lên log công khai.

Nếu `config` hoặc `up` báo thiếu khả năng hỗ trợ nguồn `environment`, hãy kiểm tra phiên bản Compose đang dùng. Có thể thay nguồn của `job_passphrase` bằng một file dummy được tạo an toàn (dùng `file: ./secrets/job_passphrase.txt`) để tiếp tục minh họa **grant theo service**, rồi ghi nhận sự khác nhau về điều kiện hỗ trợ. Đừng thay bằng plaintext hardcode trong `environment` của service.

### 4.4. Khởi động API và xác minh HTTP

~~~bash
docker compose up -d api
docker compose ps -a
docker compose logs --tail=50 api
curl -i http://127.0.0.1:8080/
~~~

Kết quả mong đợi nếu `WEB_PORT` không bị ghi đè:

- API kiểm tra file `/run/secrets/api_token` không rỗng, rồi khởi chạy Python HTTP server.
- Log chỉ có `api: required secret file is readable` và các thông tin server/request, **không có token**.
- Service dần đạt `healthy` khi healthcheck truy cập được HTTP trên cổng 8000.
- Request từ host tới `127.0.0.1:8080` trả HTTP `200` và trang liệt kê thư mục `/srv`; ban đầu volume `api_data` có thể trống.

Nếu cổng host bị thay qua `WEB_PORT`, tra cứu bằng:

~~~bash
docker compose port api 8000
~~~

Đối số `8000` là cổng **bên trong container**, kết quả trả host IP/port đã publish. Không thay `http://api:8000` của các container cùng network bằng published host port; đó là hai đường kết nối khác nhau.

### 4.5. Kiểm tra quyền trên API mà không lộ token

~~~bash
docker compose exec -T api sh -ec \
  'test -s /run/secrets/api_token && echo "api token is readable"'

docker compose exec -T api sh -ec \
  'test ! -e /run/secrets/job_passphrase && echo "auditor secret not mounted in api"'
~~~

Cả hai lệnh được kỳ vọng trả `0`. Dòng thứ nhất **chỉ kiểm tra** rằng file tồn tại và không rỗng; dòng thứ hai kiểm tra API không được mount secret của auditor.

Với các môi trường production, không dùng `docker compose exec api cat /run/secrets/...` để debug rồi ghi output vào ticket, terminal recording hay log CI. Nếu cần xác minh secret đúng, kiểm tra hành vi xác thực của ứng dụng hoặc phép thử không tiết lộ giá trị.

### 4.6. Chạy probe không có secret nhưng vẫn có network

~~~bash
docker compose run --rm -T probe
~~~

Output kỳ vọng:

~~~text
probe: HTTP works; no secret was granted
~~~

Probe ở cùng mạng `appnet` với API, nên nó có thể gọi `http://api:8000/`. Nhưng probe không có `secrets:`, vì vậy nó không nhận mount `api_token` hay `job_passphrase` theo mô hình Compose.

Đây là phép chứng minh quan trọng:

**Kết nối mạng giữa service và quyền đọc file secret là hai quyết định độc lập.**

Một service có thể giao tiếp HTTP với API mà không phải được đọc token nội bộ của API. Ngược lại, việc được cấp secret không tự tạo quyền truy cập network hoặc quyền truy vấn database; ứng dụng đích vẫn cần xác thực và phân quyền.

### 4.7. Chạy auditor với secret nguồn environment

~~~bash
docker compose run --rm -T auditor
~~~

Output kỳ vọng:

~~~text
auditor: only the assigned secret is readable
~~~

`auditor` được phép đọc `/run/secrets/job_passphrase` và không được cấp `/run/secrets/api_token`. Giá trị `JOB_PASSPHRASE` được lấy từ môi trường mà Compose nhận được, nhưng nội dung không cần xuất hiện trong log hoặc command line của container.

Nếu lệnh thất bại, hãy kiểm tra biến nguồn đã được cung cấp cho **đúng phiên terminal chạy Compose** và phiên bản Compose hỗ trợ nguồn `environment`. Không in giá trị bằng `echo "$JOB_PASSPHRASE"` để điều tra.

### 4.8. Dừng và dọn project

~~~bash
docker compose down
~~~

Lệnh dọn container và network theo phạm vi project; named volume `api_data` thường được giữ. Nếu muốn xóa **dữ liệu lab** trong volume do Compose quản lý, `down -v` có thể xóa volume đó, nên chỉ sử dụng khi đã chấp nhận mất dữ liệu thử nghiệm.

Lưu ý: `down` và `down -v` **không phải công cụ hủy bỏ mật khẩu/token**. File nguồn `./secrets/api_token.txt` vẫn nằm trên máy host; biến `JOB_PASSPHRASE` vẫn có thể tồn tại trong phiên terminal; credential có thể còn hiệu lực ở phía hệ thống cấp phép. Với token thật, việc thu hồi/luân chuyển là quy trình riêng.

## 5. So sánh nguồn secret và phạm vi quyền

### 5.1. Secret có thể được cấp cho nhiều service, nhưng phải chỉ định từng service

Ví dụ database và API đều cần cùng credential truy cập DB, trong khi gateway không cần:

~~~yaml
services:
  db:
    image: mariadb:11.4
    secrets:
      - db_password

  api:
    image: example/api:dev
    secrets:
      - db_password

  gateway:
    image: nginx:1.27-alpine
    # Không cấp db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Cùng một nguồn secret được liệt kê ở hai service khác nhau. Hành vi này có chủ đích, không phải “secret có sẵn toàn project nên ai cũng đọc được”.

Ngược lại, nếu chỉ khai báo:

~~~yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

mà **không service nào có `services.<name>.secrets`**, Compose không tự mount file đó vào mọi container.

### 5.2. Cấp theo nguyên tắc quyền tối thiểu

Một ví dụ phân công hợp lý:

| Service | Quyền cần có | Không nên cấp |
|---|---|---|
| `gateway` | Cấu hình public endpoint, chứng chỉ TLS nếu gateway thực sự xử lý TLS | Password của MariaDB/Redis, token private package registry. |
| `api` | Secret kết nối database hoặc API bên thứ ba mà nó sử dụng | Root password của database, secret của job không liên quan. |
| `worker` | Credential queue và dịch vụ mà worker phải gọi | Secret của gateway nếu không có nhu cầu. |
| `db` | Mật khẩu khởi tạo/user, root password nếu image yêu cầu | Token external API hoặc token build. |
| `smoke-test` | Thường không cần secret để kiểm tra endpoint công khai/nội bộ | Credential production chỉ để “làm test tiện hơn”. |

Nếu một service chỉ cần dữ liệu công khai hoặc cấu hình không nhạy cảm, dùng `environment` hoặc `configs` thích hợp; đừng cấp secret chỉ vì nguồn đã được tạo.

### 5.3. Quyền đọc secret khác quyền mạng và quyền ứng dụng

Một container được cấp secret có thể đọc **file** theo quyền filesystem; điều đó không bảo đảm nó có kết nối tới database nếu không cùng network hoặc firewall ngăn. Ngược lại, một service nằm trên network với DB có thể mở TCP tới `db:3306` nhưng vẫn phải cung cấp credential hợp lệ và có quyền SQL phù hợp.

~~~mermaid
flowchart TD
    A["Service cần gọi database"] --> B{"Có chung network?"}
    B -->|Không| C["Cấu hình service.networks<br/>và DNS phù hợp"]
    B -->|Có| D{"Service được grant secret?"}
    D -->|Không| E["Chỉ cấp secret cần thiết<br/>tại services.<name>.secrets"]
    D -->|Có| F{"Ứng dụng đọc đúng file?"}
    F -->|Không| G["Kiểm tra _FILE / path / quyền đọc"]
    F -->|Có| H["Kiểm tra xác thực, quyền DB,<br/>healthcheck và kết quả truy vấn"]
~~~

Một luồng hoạt động đúng phải qua cả các lớp: network → file secret → credential hợp lệ → quyền nghiệp vụ.

## 6. Ứng dụng với MariaDB, secrets và volume bền vững

Với image MariaDB có hỗ trợ các biến `*_FILE`, bạn có thể cấp mật khẩu runtime qua secret file thay vì đưa plaintext vào `environment`. Xét mẫu:

~~~yaml
name: database-secret-lab

services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  api:
    image: example/api:dev
    environment:
      DB_HOST: db
      DB_PORT: "3306"
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

Đây là **mẫu kiến trúc để phân tích**, chưa phải project chạy nguyên văn: `example/api:dev` là image minh họa, và API phải thật sự có code đọc `DB_PASSWORD_FILE`; trước khi chạy, quản trị viên phải tạo hai file secret hợp lệ.

Giải thích:

- `db` được cấp **hai** secret: password cho user ứng dụng và password root theo cơ chế mà image MariaDB hỗ trợ.
- `api` chỉ được cấp **db_password**. API không có lý do nhận root password; ngay cả khi cùng network với DB nó cũng không được mount `db_root_password`.
- `MARIADB_PASSWORD_FILE`, `MARIADB_ROOT_PASSWORD_FILE` và `DB_PASSWORD_FILE` chứa **đường dẫn**, không phải chính mật khẩu.
- `db_data` là named volume giữ dữ liệu database qua lần tạo lại container. Nó không phải secret store; không đặt file nguồn secret vào volume DB chỉ vì cả hai đều là dữ liệu cần giữ.
- `depends_on: condition: service_healthy` giúp API chờ DB ready lúc khởi tạo. Việc DB healthy không chứng minh mọi truy vấn SQL của API đều thành công; cần test có xác thực và retry phù hợp.
- Cả API và DB chia sẻ mạng `backend`, nhưng **chỉ service đã được grant mới có file secret tương ứng**.

### Secret và dữ liệu của database có vòng đời khác nhau

Khi khởi tạo volume MariaDB rỗng, image sử dụng biến môi trường và file password để tạo account/data cần thiết. Nếu bạn đổi nội dung file secret trên host về sau, **database đã có dữ liệu không tự đổi mật khẩu đã lưu trong tài khoản SQL** chỉ vì container recreate. Cần quy trình rotation gồm cập nhật credential phía DB, cập nhật secret file/secret store, triển khai lại consumer và kiểm thử kết nối.

Để bảo vệ dữ liệu, dùng backup/restore độc lập và kiểm soát `docker compose down -v`: cờ `-v` có thể xóa named volume `db_data` thuộc project, làm mất dữ liệu test. Secret còn nguyên không khôi phục được dữ liệu đã xóa.

## 7. Phân biệt secrets, configs, environment và build secrets

Tên chương có cả **configs** lẫn **secrets** vì chúng đều giúp ứng dụng nhận file cấu hình, nhưng chức năng và yêu cầu bảo vệ khác nhau.

| Cơ chế | Ví dụ | Nên dùng khi nào? | Điều cần tránh |
|---|---|---|---|
| `environment` | `APP_MODE=development` | Cấu hình runtime không nhạy cảm, tính năng, hostname nội bộ. | Đưa plaintext password/token trực tiếp vào cấu hình. |
| `env_file` | `env_file: ./app.env` | Cấp tập biến môi trường runtime cho service. | Nhầm với `.env` nội suy; chia sẻ file chứa secret tùy tiện. |
| `configs` | File Nginx config, tính năng, thông số ứng dụng không bí mật | Cấp file cấu hình đến đúng service. | Giả định configs là nơi lưu thông tin nhạy cảm với cùng bảo vệ như secrets. |
| `services.<name>.secrets` | `/run/secrets/db_password` | Cấp file runtime bí mật có phạm vi theo service. | Cấp thừa cho gateway/probe, in file ra log, coi local file là vault. |
| `build.secrets` | `RUN --mount=type=secret,id=npmrc` | Dockerfile cần token cài dependency lúc **build**. | Mong secret build tự xuất hiện khi container chạy. |
| `build.ssh` | `RUN --mount=type=ssh` | Cần SSH agent truy cập private Git ở bước build. | Copy private key vào image layer. |
| `volumes` | `db_data:/var/lib/mysql` | Giữ dữ liệu dài hạn hoặc chia sẻ file theo nhu cầu ứng dụng. | Dùng volume chứa password như “secret manager” mặc định. |

Ví dụ cùng tên secret nhưng khác hai giai đoạn:

~~~yaml
services:
  api:
    build:
      context: .
      secrets:
        - npmrc
    secrets:
      - db_password

secrets:
  npmrc:
    file: ./secrets/npmrc
  db_password:
    file: ./secrets/db_password.txt
~~~

- `build.secrets: [npmrc]` cấp nguồn `npmrc` cho **Dockerfile build**. Dockerfile phải dùng `RUN --mount=type=secret,id=npmrc` ở bước cần nó.
- `services.api.secrets: [db_password]` cấp file `db_password` cho **container chạy**.
- Cả hai phải có nguồn top-level tương ứng; việc top-level cùng tên không xóa ranh giới build/runtime.
- Dockerfile không tự thấy `db_password` trong lúc build vì nó chỉ được cấp cho runtime; ngược lại, API runtime không tự thấy `npmrc`.

### Khi nào dùng `configs`?

Cấu hình server như Nginx `default.conf`, feature flags không nhạy cảm hoặc file mô tả cấu hình có thể được cấp qua `configs` nếu nền tảng hỗ trợ phù hợp. `configs` và `secrets` cùng có khái niệm cấp cho service, nhưng tiêu chí bảo vệ dữ liệu, backing store và tính bảo mật của từng môi trường không nên đánh đồng.

Nếu file cấu hình có cả URL công khai và token truy cập, tốt nhất tách token ra secret riêng, để file config chỉ chứa **đường dẫn/tham chiếu** hoặc để ứng dụng đọc token qua file secret, thay vì coi cả file là cấu hình không nhạy cảm.

## 8. Quản lý quyền file: vì sao `permission denied` vẫn xảy ra?

Ngay cả khi đã khai báo đúng `services.api.secrets`, ứng dụng có thể không đọc được secret trong những trường hợp sau:

1. **File nguồn trên host không cho Docker/daemon đọc.** Với source dạng file, chính sách filesystem host, rootless Docker, Docker Desktop hoặc remote engine có thể ảnh hưởng mount.
2. **Ứng dụng chạy bằng user không có quyền đọc file mount.** Dạng long syntax có ý định kiểm soát `uid`, `gid`, `mode`, nhưng Compose local file-backed secrets có giới hạn áp dụng.
3. **Service đọc sai đường dẫn.** Chẳng hạn `target: database_password` nhưng code cố mở `/run/secrets/db_password`.
4. **File được mount nhưng rỗng.** `test -e` kiểm tra tồn tại, còn `test -s` kiểm tra không rỗng. Credential rỗng có thể làm database từ chối xác thực.
5. **App không hỗ trợ `_FILE`.** Khai báo `MY_PASSWORD_FILE` trong `environment` không tạo hành vi mới nếu entrypoint/application không được lập trình để đọc nó.
6. **Quy định nền tảng khác nhau.** Windows containers, remote builders, Swarm và một số secret drivers có đường dẫn, ownership và cơ chế triển khai khác.

### Cách kiểm tra không lộ nội dung

Dùng một lệnh chỉ trả success/failure:

~~~bash
docker compose exec -T api sh -ec \
  'test -r /run/secrets/api_token && test -s /run/secrets/api_token && echo "readable"'
~~~

Nếu lỗi, đọc thêm metadata quyền theo mức cho phép, thay vì in nội dung file. Với image có công cụ tương ứng, bạn có thể kiểm tra user hiện hành bằng `id` và trạng thái file bằng `ls -l` hoặc `stat` (chú ý tên file cũng có thể nhạy cảm trong một số môi trường). Không sửa permission kiểu `chmod 777` để “cho chạy được”.

Cũng đừng cố `chmod` file mount trong container như một cách sửa mặc định: secret file thường được mount read-only và thay đổi permission có thể không được hỗ trợ. Hãy sửa nguồn/driver/cấu hình grant và kiểm chứng đúng service/user thực thi.

## 9. Xử lý lỗi phổ biến

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Compose báo secret `api_token` chưa được định nghĩa | Service khai báo `secrets: [api_token]` nhưng thiếu nguồn top-level hoặc sai chính tả. | Đối chiếu `services.api.secrets` và `secrets.api_token`. |
| Top-level có secret nhưng container không thấy file | Chưa cấp secret vào `services.<service>.secrets`. | Kiểm tra mô hình hiệu lực và thử `test -e` trong service cần quyền. |
| `file: ./secrets/api_token.txt` gây lỗi khi `up` | File thiếu, đường dẫn tính theo project khác hoặc quyền mount không hợp lệ. | Kiểm tra đúng thư mục, đường dẫn, quyền file và Docker context. |
| `environment: JOB_PASSPHRASE` không hoạt động | Biến chưa được cấp cho tiến trình Compose hoặc phiên bản/bộ triển khai không hỗ trợ source environment. | Kiểm tra nguồn env trong runner/terminal mà không in giá trị, Compose version và config. |
| `external: true` không tìm được secret | Nền tảng không có secret đúng tên hoặc Compose local không hỗ trợ backend external đó. | Kiểm tra tài liệu/khả năng platform; không tự coi Swarm secret đã dùng được trong local `up`. |
| API đọc `/run/secrets/db_password` nhưng target khác | Dạng long syntax thay tên đích. | Kiểm tra `target`, dùng đúng đường dẫn trong config ứng dụng. |
| `permission denied` dù file tồn tại | User/UID/GID, permission nguồn hoặc giới hạn bind mount local. | Thử đọc bằng user thực thi; kiểm tra host permission và platform. |
| Secret có trong `api` nhưng không có trong `gateway` | Đây có thể là **thiết kế đúng** nếu gateway không được cấp. | Đối chiếu nhu cầu và grant; không tự thêm grant vào mọi service. |
| Image không biết biến `PASSWORD_FILE` | App/entrypoint không hỗ trợ quy ước này. | Xem tài liệu image hoặc sửa code đọc file; đừng cho rằng Compose tự dịch `_FILE` thành nội dung password. |
| Secret vừa cập nhật nhưng app vẫn xác thực lỗi | App đang cache credential hoặc hệ thống đích chưa rotate, service chưa reload/recreate đúng cách. | Kiểm tra quy trình rotation cả phía server và consumer, log/healthcheck an toàn. |
| `docker compose config -q` PASS nhưng API không start | Parse YAML đúng chưa chứng minh file nguồn, quyền và code đọc file hợp lệ. | `docker compose ps -a`, `logs api` và phép thử đọc file không tiết lộ nội dung. |
| CI log lộ token | Script debug in biến, `cat` file, echo command hoặc environment được nội suy. | Ngăn in dữ liệu, hạn chế log/artifact, thu hồi credential nếu đã lộ và kiểm toán nơi lưu. |

### Luồng điều tra nhanh

~~~mermaid
flowchart TD
    A["Service không dùng được secret"] --> B["docker compose config:<br/>top-level và service grant"]
    B --> C{"Nguồn secret hợp lệ?"}
    C -->|Không| D["Kiểm tra file / environment /<br/>external platform support"]
    C -->|Có| E{"File mount có tồn tại<br/>trong đúng service?"}
    E -->|Không| F["Kiểm tra secrets list,<br/>source, target và cách triển khai"]
    E -->|Có| G{"Process đọc được file?"}
    G -->|Không| H["Kiểm tra user, quyền,<br/>path và giới hạn uid/gid/mode"]
    G -->|Có| I["Kiểm tra app hỗ trợ _FILE,<br/>credential còn hiệu lực,<br/>xác thực của dịch vụ đích"]
~~~

Đặt câu hỏi theo lớp sẽ hiệu quả hơn việc thay credential mù quáng: mô hình → nguồn → grant → mount → permission → ứng dụng → hệ thống đích.

## 10. Thay đổi, luân chuyển và thu hồi secret

Khai báo `secrets` chỉ là **cách cấp bí mật vào container**, không phải hệ thống quản lý đầy đủ vòng đời credential.

### 10.1. Khi thay đổi nội dung secret

Một số source file của Compose local có thể phản ánh thay đổi nội dung file ngay ở mount, trong khi những triển khai khác dùng snapshot hoặc object secret bất biến; ứng dụng cũng có thể chỉ đọc credential một lần khi khởi động.

Vì vậy, **không mặc định** việc sửa file nguồn sẽ làm ứng dụng dùng mật khẩu mới ngay. Trong môi trường thật:

1. Xác định secret source nào được sử dụng và bản ghi version.
2. Cấp credential mới qua hệ thống nguồn/secret store.
3. Cập nhật dịch vụ **đích** (database, API bên thứ ba, queue) để chấp nhận credential mới theo quy trình ít gián đoạn.
4. Tải lại hoặc recreate container consumer khi ứng dụng cần đọc lại file.
5. Kiểm thử xác thực và hành vi ứng dụng, kiểm tra log/healthcheck không lộ dữ liệu.
6. Thu hồi credential cũ sau khi không còn consumer cần dùng.

Nếu mật khẩu production đã từng xuất hiện trong log hoặc Git, chỉ xóa dòng khỏi YAML **không đủ**; cần thu hồi/rotate và xử lý nơi lưu cũ theo chính sách bảo mật.

### 10.2. `docker compose down` không phải thu hồi secret

Khi chạy:

~~~bash
docker compose down
~~~

Compose dọn container/network thuộc project. Nó **không tự xóa file source trên host**, thu hồi token khỏi nhà cung cấp, xóa biến môi trường trong terminal hay xóa bản backup chứa credential. Với external secret, quy trình lưu giữ và xóa thuộc nền tảng cấp phát, không phụ thuộc `down`.

### 10.3. Không lộ token trong test, log và artifact

Ví dụ không nên viết vào CI:

~~~bash
docker compose exec -T api cat /run/secrets/api_token
~~~

Tương tự, đừng ghi secret qua `echo`, đính kèm `printenv` đầy đủ hoặc dùng `set -x` trên shell đang xử lý credential.

Ưu tiên một phép thử **không lộ giá trị**:

~~~bash
docker compose exec -T api sh -ec \
  'test -s /run/secrets/api_token && echo "secret present"'
~~~

Kết quả này chỉ chứng minh mount file có nội dung, **không chứng minh giá trị đúng** hoặc ứng dụng xác thực thành công. Để kiểm tra nghiệp vụ, thực hiện một request/transaction phù hợp rồi chỉ ghi status code hoặc kết luận không nhạy cảm.

## 11. Checklist kiểm tra một stack nhiều service

Trước khi bàn giao một dự án Docker Compose có API, database, worker, gateway và secret:

| Việc cần kiểm tra | Công cụ/cách làm | Tiêu chí đạt |
|---|---|---|
| Từng secret có nguồn rõ ràng | Xem top-level `secrets` | Không có password plaintext, không trùng tên nguồn gây nhầm. |
| Nguồn có được hỗ trợ | `docker compose version`, `config -q`, test trên platform đích | Không dựa trên cú pháp chỉ hoạt động ở môi trường khác. |
| Service grant tối thiểu | `docker compose config` | API/DB/worker chỉ nhận đúng các secret cần thiết. |
| File nguồn host an toàn | Kiểm tra file tồn tại, quyền và chính sách Git/CI | Không commit secret; permission không quá rộng. |
| Ứng dụng biết đọc file | Tài liệu image/code app, kiểm thử `_FILE` | Path và cách đọc thống nhất với `target`. |
| Container đọc được file | `exec -T ... test -r`, `test -s` | Đúng service/user, không in nội dung secret. |
| Service không được grant không có mount | `run --rm -T probe` hoặc kiểm tra tương tự | Một network chung không tự cấp secret. |
| Kết nối nghiệp vụ hoạt động | Healthcheck, HTTP request, query DB, job integration test | Credential thực sự hợp lệ, phụ thuộc sẵn sàng. |
| Dữ liệu bền vững | Named/external volume, phép thử read/write/restore | Không nhầm secret với lưu trữ dữ liệu lâu dài. |
| Rotation và revoke | Quy trình DBA/platform/security | Biết cách thay credential mà không làm lộ hoặc mất khả năng khôi phục. |
| Dọn dẹp đúng phạm vi | `docker compose down` và quy trình quản trị riêng | Không xóa nhầm volume dữ liệu hay file secret production. |

Lưu ý rằng `docker compose config -q` chỉ kiểm tra mô hình, không bảo đảm container có quyền đọc file trên runtime hay credential xác thực được. Khi triển khai mới, phải kết hợp **cấu hình + runtime + giao dịch thật**.

## 12. Bài tập thực hành

### Bài A — Cấp secret cho API nhưng không cấp cho gateway

Từ cấu hình này:

~~~yaml
services:
  gateway:
    image: nginx:1.27-alpine

  api:
    image: example/api:dev

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Hãy bổ sung một grant dạng ngắn **chỉ dưới `api`**, và mô tả đường dẫn file secret mặc định trong container Linux.

**Đáp án tham khảo:**

~~~yaml
services:
  gateway:
    image: nginx:1.27-alpine

  api:
    image: example/api:dev
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Tiêu chí đạt: Gateway không tự có file `/run/secrets/api_token` vì không nằm trong danh sách cấp quyền. Tên image `example/api:dev` là minh họa; để chạy cần thay bằng image thật có ứng dụng đọc secret.

### Bài B — Chuyển short syntax thành long syntax

Cho service:

~~~yaml
services:
  worker:
    image: alpine:3.20
    secrets:
      - job_passphrase

secrets:
  job_passphrase:
    environment: JOB_PASSPHRASE
~~~

Hãy đổi grant sang dạng dài với `source: job_passphrase`, `target: worker_passphrase`. Xác định đường dẫn file mà worker sẽ đọc.

**Đáp án tham khảo:**

~~~yaml
services:
  worker:
    image: alpine:3.20
    secrets:
      - source: job_passphrase
        target: worker_passphrase

secrets:
  job_passphrase:
    environment: JOB_PASSPHRASE
~~~

Đường dẫn mong đợi trên Linux container là `/run/secrets/worker_passphrase`. Chỉ thay `target` không tạo ra biến môi trường `WORKER_PASSPHRASE` hay tự cập nhật script của ứng dụng.

### Bài C — Quan sát giới hạn quyền trong lab

Tạo project ở phần 4, chạy:

~~~bash
docker compose up -d api
docker compose run --rm -T probe
docker compose run --rm -T auditor
docker compose exec -T api sh -c 'test ! -e /run/secrets/job_passphrase'
~~~

**Tiêu chí đạt:** `probe` gọi được API qua DNS `api` nhưng không có secret mount; `auditor` có `job_passphrase` nhưng không có `api_token`; API nhận đúng secret của chính nó. Giải thích vì sao **network membership** không tự mang lại **secret grant**.

### Bài D — Nhận diện rủi ro lộ mật khẩu

Một đồng nghiệp viết:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_ROOT_PASSWORD: "super-secret-value"
~~~

Hãy chuyển thiết kế sang dùng `MARIADB_ROOT_PASSWORD_FILE` và secret nguồn `file`, nêu thêm các bước bảo vệ file nguồn và kiểm chứng ứng dụng. Đừng đưa giá trị thật vào Git hoặc log. Nếu database đã có data volume, giải thích vì sao cập nhật file secret không tự đổi root password trong cơ sở dữ liệu.

### Bài E — Hiểu giới hạn của `external: true`

Giả sử project có:

~~~yaml
secrets:
  external_api_key:
    external: true
    name: organization_external_api_key
~~~

Hãy liệt kê điều kiện cần trước khi chạy: nền tảng có backend secret phù hợp, secret đã tồn tại, Compose implementation hỗ trợ tham chiếu external, service đã được grant, ứng dụng biết đọc file. Nêu rõ vì sao chỉ có Docker Engine local thông thường hoặc chỉ chạy `docker secret create` trong Swarm không đủ để **tự động bảo đảm** `docker compose up` tiêu thụ secret đó.

### Bài F — Lỗi `permission denied` với non-root process

Giả sử image chạy `USER 1000` và code đọc `/run/secrets/api_token` nhưng nhận lỗi quyền. Hãy đề xuất trình tự chẩn đoán: kiểm tra đường dẫn `target`, quyền file source, user/UID thực tế trong container, hỗ trợ `uid`/`gid`/`mode` của Compose local, rồi điều chỉnh theo chính sách hạ tầng.

**Tiêu chí đạt:** Không chọn giải pháp mặc định là `chmod 777` hoặc in file secret để debug.

### Bài G — Lập kế hoạch rotation cho API và database

Thiết kế một quy trình thay `db_password` trong stack MariaDB + API, có các bước: cấp credential mới, cập nhật thông tin đăng nhập phía DB, cập nhật secret source, rollout/recreate đúng consumer, kiểm chứng truy vấn, thu hồi credential cũ và rollback nếu lỗi. Nêu rõ đâu là phần Compose hỗ trợ mount file, đâu là trách nhiệm của DBA/platform/security.

## Câu hỏi ôn tập

1. Vì sao chỉ khai báo `secrets: {api_token: ...}` ở cấp cao chưa làm container `api` đọc được secret?
2. Secret nguồn `file` và secret nguồn `environment` khác nhau thế nào về nơi lấy dữ liệu? Có phải `environment` nguồn secret đồng nghĩa với `services.api.environment`?
3. Nếu service `gateway` cùng network với `api`, gateway có thể tự mở `/run/secrets/api_token` không? Vì sao?
4. Khác biệt giữa short syntax và long syntax của `services.api.secrets` là gì?
5. Tùy chọn `target` thay đổi điều gì? Có tự tạo credential mới hay biến môi trường mới không?
6. Vì sao `uid`, `gid` và `mode` cần được kiểm chứng thực tế với file source ở Docker Compose local?
7. Khi nào `external: true` phù hợp, và cần xác nhận điều gì trước khi dùng trong môi trường không phải Swarm?
8. Vì sao đặt `DB_PASSWORD_FILE` trong `environment` chưa đủ nếu image không hỗ trợ đọc file ấy?
9. `build.secrets` khác `services.api.secrets` ở giai đoạn nào của vòng đời image/container?
10. `docker compose config -q` trả `0` đã bảo đảm ứng dụng đọc được secret và xác thực thành công chưa?
11. Nếu thay file password khi MariaDB đang dùng named volume có dữ liệu cũ, cần làm gì để cập nhật credential thực sự?
12. Sau `docker compose down`, file secret trên host và credential ở phía dịch vụ đích có tự bị hủy không?

**Ghi nhớ:** Trong Docker Compose, **top-level `secrets` định nghĩa nguồn**, còn **`services.<service>.secrets` cấp quyền**. Dùng `file` hoặc `environment` khi nền tảng hỗ trợ; chỉ dùng `external` khi đã xác minh backend tương ứng. Mỗi service chỉ nên nhận đúng secret cần dùng, ứng dụng phải chủ động đọc file mount, và quyền đọc thực tế cần được kiểm tra trong container. Secrets hỗ trợ phân tách credential, nhưng không tự thay thế quản lý bảo mật file nguồn, rotation, xác thực nghiệp vụ, network isolation, backup và quy trình vận hành.

