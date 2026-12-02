# Ngăn cấu hình phát triển như debug hoặc mount mã nguồn đi vào môi trường thật trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Quản lý nhiều môi trường  
> **Bài học:** Ngăn cấu hình phát triển như debug hoặc mount mã nguồn đi vào môi trường thật

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **cấu hình chỉ dành cho phát triển**: debug mode, hot reload, bind mount mã nguồn, published debug port, interactive shell, Docker socket, đặc quyền mở rộng và ghi log nhạy cảm.
2. Thiết kế **một Compose nền an toàn** rồi chỉ bật tiện ích dev qua file override chọn tường minh, thay vì đặt debug ở cấu hình mặc định và cố “tắt” về sau.
3. Phân biệt thứ tự ghép file `-f`, `compose.override.yaml` được nạp tự động theo điều kiện, `COMPOSE_FILE`, `--env-file`, project name và service profiles.
4. Hiểu quy tắc **Compose merge**: mapping có thể được ghi đè từng khóa, nhưng danh sách mount/port có quy tắc hợp nhất; file prod **không mặc nhiên xóa** bind mount hoặc port từ file dev trước đó.
5. Đánh giá model cuối qua `docker compose config` và tự động **chặn triển khai** bằng script kiểm tra JSON, exit code khác 0 khi còn dấu vết phát triển.
6. Xây và vận hành lab Python API → PostgreSQL, qua Nginx gateway, với network, named volume, file secret, healthcheck và smoke tests có assertion.
7. So sánh môi trường `dev` với `prod-preview`: cùng chức năng HTTP nhưng debug endpoint, source bind, build tại runtime và published host ports chỉ xuất hiện ở dev.
8. Phân biệt image phát triển với image release được build/kiểm thử và pin theo digest; không phụ thuộc mã nguồn bind trên máy để chạy image production.
9. Cô lập project name, volume, secret, Docker context và quyền CI để ngăn người dùng môi trường dev vô tình thao tác lên tài nguyên thật.
10. Có runbook kiểm tra trước deploy, rollback, chẩn đoán lỗi merge và quy trình khắc phục khi debug/secret đã lộ.

## 1. Vì sao “dev chạy tốt” chưa phải tiêu chí production?

Trong quá trình phát triển, những lựa chọn sau rất tiện:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "true"
    volumes:
      - ./api:/app
    ports:
      - "8000:8000"
~~~

Tuy nhiên nếu mang nguyên cấu hình này vào một môi trường có dữ liệu thật:

- Debug endpoint, stack trace hoặc interactive debugger có thể để lộ thông tin nhạy cảm.
- Bind mount `./api:/app` khiến container phụ thuộc **mã nguồn nằm trên host**, có thể khác image đã kiểm thử, có quyền ghi và dễ phát sinh drift.
- `8000:8000` có thể publish trên nhiều host interfaces theo mặc định, bỏ qua reverse proxy, TLS hoặc authentication được thiết kế trước đó.
- Một tiến trình `--reload` có thể tự restart khi file thay đổi, làm rớt request đang chạy hoặc làm khó điều tra phiên bản code thực tế.
- Developer có thể vô tình mount `.env`, SSH keys, credentials, Docker socket hoặc thư mục user vào container.
- Môi trường production sẽ không còn tái tạo được chỉ từ **image digest + cấu hình đã review** nếu source code từ host được mount đè lên code trong image.

**Nguyên tắc:** production phải chạy từ artifact đã được kiểm chứng, với **cấu hình tối thiểu, mặc định an toàn**. Tiện ích dev được cấp thêm theo lựa chọn rõ ràng và không được phép âm thầm đi cùng deployment.

### Hai nguồn lỗi cần tách

1. **Lỗi nội dung cấu hình:** file cuối cho phép `APP_DEBUG=true`, mount mã nguồn, host port không mong muốn hoặc privileged.
2. **Lỗi chọn file/đích:** lệnh triển khai đã ghép nhầm `compose.dev.yaml`, chọn sai Docker context, sai project name, sai env file, hay trỏ secret/volume dev sang production.

Chỉ review từng file đơn lẻ **không phát hiện đủ** cả hai loại lỗi. Phải nhìn **model hiệu lực sau merge**, rồi kiểm tra **nền tảng đang nhận lệnh**.

## 2. Thiết kế ba lớp: nền an toàn, dev overlay, prod overlay

Một chiến lược dễ kiểm soát:

~~~text
compose.yaml            # Service graph và mặc định an toàn
compose.dev.yaml        # Chỉ tiện ích DEV: build local, debug, bind, host ports
compose.prod.yaml       # Cấu hình cho production/release
env/dev.env             # Giá trị nội suy dev, KHÔNG chứa secret thật
env/prod-preview.env    # Giá trị nội suy release preview, KHÔNG chứa secret thật
~~~

### Phạm vi từng lớp

| Thành phần | Nền `compose.yaml` | Dev overlay | Prod overlay |
| --- | --- | --- | --- |
| API image | Tham chiếu image qua biến bắt buộc | Build local, tag dev | Dùng artifact release đã build |
| `APP_ENV` | `production` | `development` | `production` |
| `APP_DEBUG` | `false` | `true` | `false` |
| Source bind mount | **Không có** | Chỉ file source cần chỉnh | **Không có** |
| `build` ở runtime deploy | **Không có** | Có, cho API/proxy | **Không có** |
| Host `ports` | **Không có** | Loopback-only cho dev | **Không có** trong preview nội bộ |
| Secret | Chỉ file path, scope theo service | Secret dev | Secret release riêng |
| Database | Named volume và backend network | Project/volume dev | Project/volume production riêng |
| Healthcheck | Có | Kế thừa | Kế thừa |
| Root filesystem API | Read-only | Kế thừa | Kế thừa |
| Smoke test | One-off profile `test` | Kiểm debug có mặt | Kiểm debug không tồn tại |

**Tư duy quan trọng:** file production không có nhiệm vụ “dọn dẹp mọi thứ xấu” từ dev overlay, vì **dev overlay không được phép tham gia quá trình compose model production ngay từ đầu**.

### Sơ đồ đường cấu hình

~~~mermaid
flowchart TD
    B["compose.yaml<br/>safe baseline"] --> D["Chọn -f compose.yaml<br/>-f compose.dev.yaml"]
    B --> P["Chọn -f compose.yaml<br/>-f compose.prod.yaml"]
    D --> DD["docker compose config<br/>DEV model"]
    P --> PP["docker compose config --format json<br/>PROD model"]
    PP --> G{"Production guardrail pass?"}
    G -->|"Không"| STOP["BLOCK deploy<br/>sửa cấu hình"]
    G -->|"Có"| DEPLOY["Chạy release image<br/>đúng context/project"]
~~~

**Không có mũi tên từ dev overlay tới production model**. Nếu pipeline có mũi tên đó, đây là lỗi phải chặn chứ không phải tình huống bình thường để hy vọng prod override sửa.

## 3. Các đường nạp cấu hình Compose dễ gây nhầm

### 3.1. Chạy không có `-f`

Ở các phiên bản Compose thông thường, khi chạy trong thư mục dự án **không chọn file bằng `-f`**, Compose tìm file chuẩn như `compose.yaml` và có thể tự nạp thêm `compose.override.yaml` nếu tồn tại. Điều này tiện cho dev nhưng **nguy hiểm nếu file override mặc định chứa debug/mount** và cùng nguồn được dùng trong quy trình triển khai.

Vì vậy bài lab đặt tên **`compose.dev.yaml`** thay vì `compose.override.yaml` để dev phải chọn tường minh.

### 3.2. Chọn danh sách file chính xác bằng `-f`

Dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Prod:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Khi cung cấp các tham số `-f` tường minh, bạn đang chỉ rõ tập file được ghép và thứ tự của chúng. **Đừng đưa `compose.dev.yaml` vào cùng lệnh production**.

Nếu môi trường có biến `COMPOSE_FILE`, hãy nắm rõ cách CLI nhận giá trị này. Trong CI, **cố định lệnh `-f` tường minh và kiểm tra model cuối**, không trông chờ shell đang sạch.

### 3.3. File phía sau có ưu tiên, nhưng không có nghĩa xóa toàn bộ

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml config
~~~

Nhìn qua có vẻ “prod đứng cuối sẽ thắng”. Nhưng điều đó **chỉ đúng cho những thuộc tính có cách merge cho phép ghi đè tương ứng**.

Ví dụ:

- Mapping `environment.APP_DEBUG` có thể bị file sau ghi lại thành `false`.
- Các `ports` và `volumes` có quy tắc hợp nhất/uniqueness riêng; bind mount hoặc host port từ file dev **có thể vẫn tồn tại** khi file prod không nói gì.
- `build` từ dev có thể vẫn nằm trong model khi prod chỉ ghi `image`.
- Thuộc tính `privileged`/`cap_add`/`security_opt` được đưa vào từ file trước có thể tiếp tục ảnh hưởng nếu file sau không vô hiệu hóa chúng đúng quy tắc.

Do đó **không dùng “prod cuối cùng” như một biện pháp bảo mật**.

### 3.4. `--env-file` không chọn file Compose

~~~bash
docker compose --env-file env/prod-preview.env \
  -f compose.yaml -f compose.prod.yaml config
~~~

`--env-file` cung cấp nguồn giá trị cho **interpolation** như `${API_IMAGE}` và `${DB_PASSWORD_FILE}`. Nó **không tự loại bỏ** service/port/volume/debug được khai báo ở một Compose file đang tham gia merge.

Phân biệt:

- `.env`/`--env-file`: nguồn nội suy CLI.
- `services.api.env_file`: đưa biến vào môi trường container.
- `services.api.environment`: cấu hình môi trường container.
- `secrets`: cấp file secret cho service cần đọc.

Không dùng `env_file` chứa mật khẩu rồi coi nó là secret store. Và không suy rằng giá trị `APP_ENV=production` ở env file sẽ tự ghi đè `APP_DEBUG: "true"` đã được khai báo literal trong overlay.

### 3.5. `-p` tách namespace, không tách bảo mật

~~~bash
docker compose -p multi_env_dev ...
docker compose -p multi_env_prod_preview ...
~~~

Project name giúp tách tài nguyên Compose như container/network/named volume theo naming mặc định. Nhưng:

- Hai project vẫn chia sẻ **host ports** trên cùng Docker Engine.
- Người có quyền cao với Docker daemon có thể thao tác với cả hai.
- External volumes/networks hoặc tên resource `name:` cố định có thể tạo chia sẻ ngoài ý muốn.
- Khác project không có nghĩa khác host, account cloud, secret store hay failure domain.

Production thật nên được tách bằng **quyền, account/host/context, secret scope và policy** phù hợp, không chỉ đổi `-p`.

## 4. Hiểu Compose merge trước khi viết guardrail

### 4.1. Mapping environment thường merge theo khóa

File dev:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "true"
      APP_ENV: development
~~~

File prod:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "false"
      APP_ENV: production
~~~

Khi ghép dev rồi prod, hai khóa trên có thể nhận giá trị từ file prod. Nhưng **điều này không chứng minh những thuộc tính dev khác đã được loại bỏ**.

### 4.2. Volume và port không đơn giản là “ghi đè cả mảng”

Dev:

~~~yaml
services:
  api:
    volumes:
      - ./api/app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:18000:8000"
~~~

Prod chỉ ghi:

~~~yaml
services:
  api:
    environment:
      APP_DEBUG: "false"
~~~

Sau merge, dev bind và host port có thể **vẫn còn** trong effective model. Việc đặt `volumes: []` trong một overlay khác cũng không phải cách xóa có tính di động vì quy tắc merge sequences đặc biệt.

Compose có những YAML tags như `!reset` hoặc `!override` trong phiên bản hỗ trợ; tuy nhiên semantics/khả năng tương thích phụ thuộc Compose plugin. Nếu một pipeline buộc phải xử lý inheritance phức tạp, **xác minh phiên bản và model cuối**. Phương án ưu tiên vẫn là **không ghép dev overlay vào production**.

### 4.3. Các đường dẫn tương đối cần được hiểu thống nhất

Với nhiều file `-f`, path tương đối của bind mounts/build contexts được xử lý theo quy tắc đường dẫn Compose, thường dựa trên **file Compose đầu tiên/project directory** của tập file. Đừng giả định path `./api` luôn tương đối với vị trí của overlay khi nó ở một folder khác.

Hãy chạy lệnh từ thư mục được quy định và xem `docker compose config` để kiểm tra source paths thật.

### 4.4. Xem model cuối, không chỉ diff hai YAML

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml config
~~~

Ở pipeline thật, **không đăng nguyên model vào log công khai** nếu file Compose có môi trường nhạy cảm, path riêng tư hoặc phần thông tin hạ tầng cần bảo vệ. Bước `config --quiet` kiểm tra syntax; bước `config --format json` cho phép chương trình kiểm tra policy mà không cần in toàn bộ model.

## 5. Danh sách “mùi dev” cần chặn

| Mùi cấu hình | Vì sao rủi ro trong môi trường thật? | Cách quản lý |
| --- | --- | --- |
| `APP_DEBUG=true`, `FLASK_DEBUG=1`, `NODE_ENV=development` | Chi tiết lỗi, debug endpoint, behavior khác release | Gắn cờ fail trong production guard |
| `--reload`, `--inspect`, `debugpy`, `pdb` trong `command`/`entrypoint` | Gỡ lỗi tương tác, restart, debugger port | Không có trong release runtime |
| `volumes: ./src:/app` | Host source đè image đã kiểm thử | Cấm source bind trong production |
| `develop.watch` | Đồng bộ/hot reload file dev | Cấm trong model production |
| `ports: ["0.0.0.0:8000:8000"]` | Bỏ qua gateway/auth hoặc mở rộng bề mặt công khai | Chỉ ingress được kiểm soát có host ports |
| `stdin_open: true`, `tty: true` cho app server | Shell/dev workflow không cần trong release | Không mặc định bật |
| `privileged: true`, `cap_add` không cần thiết | Nới Linux capabilities đáng kể | Deny mặc định; exception review |
| Docker socket bind mount | Có thể cho container điều khiển Docker daemon | Không dùng nếu không có thiết kế cực kỳ cụ thể |
| `network_mode: host` hoặc `pid: host` | Phá/tăng chia sẻ namespace | Chỉ dùng khi được phê duyệt rõ |
| `build: ./api` trong production deploy | Image có thể bị build lại ngoài pipeline đã test | Deploy image artifact đã được ký/pin |
| `image: app:latest` | Mutable tag, không truy xuất chính xác artifact | Dùng release version/digest |
| File `.env`/secret raw dưới mount | Lộ credential từ host và container | Secret store/runtime file scope |
| Logging `debug/trace` không lọc | Có thể lộ request header/token/SQL | Logging production có redaction |
| Volume/project global name dùng chung dev/prod | Chia sẻ hoặc ghi nhầm database | Namespace và ownership rõ |

**Không phải mọi bind mount đều sai ở production**: có tình huống mount config/certificate read-only được quản lý đúng policy. Nhưng mục tiêu của lab là **cấm tất cả bind mounts trong release-preview model** để có một invariant đơn giản và kiểm chứng được; dự án thật có thể mở exception có review theo mount target/source.

## 6. Ngăn debug ở cả cấu hình và ứng dụng

### 6.1. Một flag là chưa đủ

Tắt:

~~~yaml
environment:
  APP_DEBUG: "false"
~~~

là cần nhưng chưa đủ nếu:

- Command vẫn chứa `--inspect=0.0.0.0:9229` hoặc `--reload`.
- Container vẫn publish debug port.
- Mã ứng dụng vẫn mở endpoint diagnostic không auth.
- Package debug/server auto-reload vẫn được đóng gói trong release image.
- Logging vẫn in request headers hoặc biến môi trường.
- Proxy vẫn route tới `/debug` ngoài ý muốn.
- Service có mount Docker socket hoặc host source.

Production cần **kết hợp** runtime flags, image contents, network/ports, identity và kiểm thử endpoint.

### 6.2. Fail-fast trong app

Ví dụ Python:

~~~python
APP_ENV = os.getenv("APP_ENV", "production")
APP_DEBUG = os.getenv("APP_DEBUG", "false").lower() in {
    "1", "true", "yes", "on"
}

if APP_ENV in {"production", "staging"} and APP_DEBUG:
    raise RuntimeError("Debug mode is forbidden in protected environments")
~~~

Giúp tránh một lớp lỗi do cấu hình sai. Nhưng nếu ai đó đặt `APP_ENV=development` trong production, check này không còn bảo vệ. **Không dùng app check như lớp phòng vệ duy nhất**; còn cần policy kiểm Compose model/CI và phân tách quyền triển khai.

### 6.3. Không trả bí mật ở debug endpoint

Một endpoint phát triển có thể chỉ trả thông tin **không nhạy cảm**:

~~~json
{"environment":"development","debug":true}
~~~

Không trả `os.environ` đầy đủ, database URL chứa password, internal token, private key, stack trace nhạy cảm hoặc file system paths. Lab sử dụng endpoint debug đơn giản chỉ để chứng minh sự khác biệt giữa hai môi trường.

## 7. Bind mount mã nguồn: ích lợi dev và rủi ro production

### 7.1. Dev chỉ mount file cần chỉnh

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./api/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
~~~

Bind mount cho phép container đọc phiên bản file đang nằm trên host, tiện khi phát triển. `read_only: true` ngăn process container sửa file đó theo mount semantics thông thường, nhưng **không ngăn host thay đổi file**; image không còn là nguồn duy nhất quyết định code đang chạy.

`create_host_path: false` giúp tránh âm thầm tạo một đường dẫn host rỗng khi source path bị gõ sai, trong các phiên bản hỗ trợ.

### 7.2. Bind mount không đồng nghĩa tự reload

Nếu Python server đã import code và không có watcher, thay `app.py` trên host không bắt buộc khiến tiến trình đang chạy dùng code mới. Dev có thể cần restart service, hoặc dùng một dev server hỗ trợ reload. **Không đem `--reload`/watcher sang production chỉ vì nó tiện ở laptop.**

### 7.3. Rủi ro supply chain và drift

Production source bind có thể khiến:

- Cùng image tag nhưng hai host chạy code khác nhau.
- Code đang chạy không trùng nội dung đã build, scan, ký hoặc test.
- Host compromise/sửa file làm thay runtime ngoài deploy pipeline.
- Các import/package xuất hiện trên host nhưng không có trong image.
- Backup/mount permissions khác nhau giữa Linux, Docker Desktop và CI runner.

Mục tiêu release là **image chứa code cần chạy**, không lệ thuộc `./api` trên máy người triển khai.

### 7.4. Không mount Docker socket để debug

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
~~~

Đây không phải “mount source bình thường”. Một container có Docker socket có thể tương tác với daemon với quyền rất cao trong nhiều cấu hình. Đừng đưa vào cả dev lẫn production nếu không có nhu cầu và threat model đặc biệt.

## 8. Release image phải là artifact riêng

### 8.1. Build trong dev và deploy release là hai giai đoạn khác nhau

Dev overlay có thể dùng:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Production deployment nên chọn một image đã được build/kiểm thử trong CI, lưu ở registry đáng tin và tham chiếu bằng **digest được xác minh** khi cần tính bất biến:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<digest-that-da-kiem-chung>
~~~

Dòng trên chỉ minh họa cú pháp. Placeholder `<digest-that-da-kiem-chung>` **không chạy được**; không tự bịa digest thật. Trong lab prod-preview ta dùng tag local `release-preview` để không cần registry. **Tag đó không tương đương chính sách pin digest production thật.**

### 8.2. Chú ý `build` còn sót sau merge

Nếu bạn chạy:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml up --build
~~~

model có thể vẫn chứa `build` do dev overlay thêm vào. Dù `image` sau cùng là tag release, `up --build` vẫn có thể build lại artifact bằng mã nguồn local, phá đường đi image promotion.

Production guard phải **từ chối key `build` trong service model**, không chỉ đọc tag image.

### 8.3. Giữ bí mật ngoài image

Không viết:

~~~dockerfile
ARG DB_PASSWORD
ENV DB_PASSWORD=$DB_PASSWORD
RUN echo "$DB_PASSWORD" > /app/password.txt
~~~

Token/password có thể bị lưu trong layer, image config, build cache, logs và artifact tùy quy trình. Dùng runtime file secrets cho service và BuildKit build secrets cho nhu cầu build thực sự, theo policy của môi trường.

## 9. Lab nhiều môi trường: cấu trúc đầy đủ

Lab tạo **hai project Compose khác nhau** trên cùng Engine để thực hành, không phải mô hình bảo mật cho production thực tế.

~~~text
workspace/
├── multi-env-guard-lab/
│   ├── compose.yaml
│   ├── compose.dev.yaml
│   ├── compose.prod.yaml
│   ├── .gitignore
│   ├── env/
│   │   ├── dev.env
│   │   └── prod-preview.env
│   ├── api/
│   │   ├── Dockerfile
│   │   ├── .dockerignore
│   │   └── app.py
│   ├── proxy/
│   │   ├── Dockerfile
│   │   └── default.conf
│   ├── scripts/
│   │   └── check_prod_compose.py
│   └── secrets/
│       └── dev_db_password.txt
└── multi-env-private/
    └── preview_db_password.txt
~~~

Các biến và file secret chia riêng:

- Dev có `secrets/dev_db_password.txt` chỉ để học, trong folder bị `.gitignore` bỏ qua.
- Prod-preview có secret source **ở ngoài repository**: `../multi-env-private/preview_db_password.txt`.
- Các file trong `env/` **chỉ chứa tham chiếu image, secret path và cổng không nhạy cảm**, không chứa mật khẩu.
- Cả hai project dùng cùng logical volume key `pg_data` nhưng có **tên volume Docker khác** nhờ `-p` riêng.

### 9.1. Tạo cấu trúc trên Bash/Zsh

Từ thư mục `workspace`:

~~~bash
mkdir -p multi-env-guard-lab/api multi-env-guard-lab/proxy
mkdir -p multi-env-guard-lab/env multi-env-guard-lab/scripts
mkdir -p multi-env-guard-lab/secrets multi-env-private

printf '%s' 'dev-only-do-not-reuse' \
  > multi-env-guard-lab/secrets/dev_db_password.txt

printf '%s' 'preview-only-do-not-reuse' \
  > multi-env-private/preview_db_password.txt

chmod 0700 multi-env-private
chmod 0600 multi-env-private/preview_db_password.txt

cd multi-env-guard-lab
~~~

Trên Linux native, quyền `0600` có thể tương tác với file-backed secret mount theo UID/container runtime; PostgreSQL official image khởi động bằng entrypoint có cơ chế đọc mật khẩu khi init. **Nếu permission fail, kiểm tra process UID/owner/mount thay vì chmod 777.** Với Windows/macOS Docker Desktop, ACL/file sharing semantics khác Linux; cần xác minh thực tế.

### 9.2. Tạo file trên PowerShell

~~~powershell
New-Item -ItemType Directory -Force multi-env-guard-lab\api | Out-Null
New-Item -ItemType Directory -Force multi-env-guard-lab\proxy | Out-Null
New-Item -ItemType Directory -Force multi-env-guard-lab\env | Out-Null
New-Item -ItemType Directory -Force multi-env-guard-lab\scripts | Out-Null
New-Item -ItemType Directory -Force multi-env-guard-lab\secrets | Out-Null
New-Item -ItemType Directory -Force multi-env-private | Out-Null

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "multi-env-guard-lab\secrets\dev_db_password.txt"),
  "dev-only-do-not-reuse",
  (New-Object System.Text.UTF8Encoding($false))
)
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "multi-env-private\preview_db_password.txt"),
  "preview-only-do-not-reuse",
  (New-Object System.Text.UTF8Encoding($false))
)

# Trước khi dùng giá trị thật, kiểm tra và hạn chế ACL theo chính sách.
icacls multi-env-private
Set-Location multi-env-guard-lab
~~~

Đây chỉ là cách tạo file demo **không BOM**. PowerShell không tự áp dụng mode Linux 0600; với credentials thực phải cấu hình NTFS ACL/runner identity phù hợp. Không đặt credential thật vào mã nguồn hoặc history.

### 9.3. `.gitignore`

~~~gitignore
secrets/
.env
.env.*
__pycache__/
*.pyc
*.key
*.pem
~~~

Nếu `env/dev.env` hoặc `env/prod-preview.env` không chứa bí mật, có thể commit chúng sau review, nhưng **không** commit file secret. `.gitignore` không loại secret đã được track trước đó khỏi Git history; nếu credential từng bị commit, phải revoke/rotate.

## 10. Python API: endpoint debug có kiểm soát

### 10.1. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

Dockerfile này được dùng cho lab dev và release-preview; không cài interactive debugger. Runtime chạy non-root và không cần ghi code. Trong production thực tế nên dùng image đã được scan/test và pin digest thay cho tag local.

`api/.dockerignore`:

~~~dockerignore
.git
.env
.env.*
secrets/
__pycache__/
*.pyc
*.key
*.pem
~~~

### 10.2. `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_ENV = os.getenv("APP_ENV", "production").strip().lower()
APP_DEBUG = os.getenv("APP_DEBUG", "false").strip().lower() in {
    "1", "true", "yes", "on"
}
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))

# Defense in depth: không cho bật debug khi APP_ENV được khai báo protected.
if APP_ENV in {"production", "staging"} and APP_DEBUG:
    raise RuntimeError("Refusing to run debug in a protected environment")


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/live":
            self.send_json(200, {"service": "api", "live": True})
        elif self.path == "/ready":
            db_ok = database_tcp_ready()
            self.send_json(
                200 if db_ok else 503,
                {"service": "api", "ready": db_ok},
            )
        elif self.path == "/":
            self.send_json(200, {"service": "api", "message": "hello"})
        elif self.path == "/debug/config" and APP_DEBUG:
            # Không hiển thị credentials, environment dump hoặc stack trace.
            self.send_json(
                200,
                {"environment": APP_ENV, "debug": True},
            )
        else:
            self.send_json(404, {"error": "not found"})


if __name__ == "__main__":
    print(
        f"API starting env={APP_ENV} debug_enabled={APP_DEBUG}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Hai lớp bảo vệ trong code:**

1. Debug endpoint chỉ được xử lý nếu `APP_DEBUG` bật.
2. Một số nhãn môi trường được bảo vệ sẽ khiến app fail-fast nếu debug bật.

Tuy vậy, app check vẫn có thể bị vượt qua bởi cấu hình `APP_ENV=development` đưa nhầm vào prod. Bước **kiểm tra model cuối** ở mục 17 phải độc lập phát hiện điều này.

### 10.3. Giới hạn của readiness trong lab

`/ready` chỉ kiểm tra TCP tới `db:5432`. Nó không xác thực PostgreSQL hay kiểm schema. Để khẳng định hệ thống thật ready, cần SQL/transaction test có credential tương ứng. Lab có thêm service `db-smoke` kiểm chứng SQL auth ở mục 13.

## 11. Nginx proxy: một image chứa config, không bind file prod

### 11.1. `proxy/Dockerfile`

~~~dockerfile
FROM nginx:1.28-alpine

COPY default.conf /etc/nginx/conf.d/default.conf
~~~

Image `proxy` đã chứa cấu hình Nginx cần chạy. Vì file Compose nền **không bind mount** `default.conf`, production-preview không phụ thuộc một cấu hình Nginx bị thay từ host.

### 11.2. `proxy/default.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    resolver 127.0.0.11 valid=5s ipv6=off;

    location = /healthz {
        default_type text/plain;
        return 200 "proxy-ok\n";
    }

    location / {
        set $api_backend "api:8000";
        proxy_pass http://$api_backend;
        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Ở đây Nginx dùng Docker service name `api` qua network `frontend`. Nó có thể phân giải lại `api` theo resolver/cache của cấu hình lab; đây **không phải** bảo đảm đầy đủ active health checking hay zero-downtime rollout.

`/healthz` là health của **proxy**, không tự chứng minh API/DB ready. Smoke test sẽ gọi thêm `/ready` qua proxy.

## 12. File nền `compose.yaml`: không có dấu vết dev

~~~yaml
name: multi_env_guard_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: "${API_IMAGE:?API_IMAGE must be set}"
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    environment:
      APP_ENV: production
      APP_DEBUG: "false"
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s

  proxy:
    image: "${PROXY_IMAGE:?PROXY_IMAGE must be set}"
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    environment:
      EXPECT_DEBUG: "false"
    command:
      - python
      - -c
      - |
        import json
        import os
        import urllib.error
        import urllib.request

        BASE = "http://proxy"

        def get_json(path):
            try:
                with urllib.request.urlopen(BASE + path, timeout=5) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(exc.read().decode("utf-8"))

        status, ready = get_json("/ready")
        assert status == 200 and ready.get("ready") is True
        status, result = get_json("/")
        assert status == 200 and result.get("message") == "hello"

        status, result = get_json("/debug/config")
        expect_debug = os.environ.get("EXPECT_DEBUG", "false") == "true"
        if expect_debug:
            assert status == 200 and result.get("debug") is True
        else:
            assert status == 404, "Debug endpoint leaked into release"

        print("PASS HTTP readiness, payload, debug policy")
    networks:
      - frontend
    depends_on:
      proxy:
        condition: service_healthy

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -h db -U app -d appdb \
          -c "SELECT current_database();")"
        test "$$result" = "appdb" || {
          echo "FAIL SQL assertion" >&2
          exit 1
        }
        echo "PASS authenticated SQL assertion"
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE must be set}"
~~~

### 12.1. Những điều cố ý **không có** trong file nền

- Không có `build` cho API/proxy.
- Không có bind mount `./api`, `./proxy` hoặc Docker socket.
- Không có `ports` publish API, DB hoặc proxy.
- Không có `develop.watch`, `stdin_open`, `tty`, `privileged`, `cap_add`.
- Không có raw password trong `environment`; chỉ đường dẫn `POSTGRES_PASSWORD_FILE`.
- Không có debug=true hoặc command chạy dev server.
- Không có project-specific host path gắn thẳng dữ liệu PostgreSQL; volume được quản lý bởi Compose.

### 12.2. Network và volume

~~~mermaid
flowchart LR
  C["smoke<br/>test profile"] -->|"proxy:80"| P["proxy"]
  P -->|"api:8000 trên frontend"| A["api"]
  A -->|"db:5432 trên backend"| D["db"]
  D --> V[("pg_data<br/>named volume")]
  S["db_password file secret"] --> D
  S --> T["db-smoke<br/>test profile"]
~~~

`backend.internal: true` hỗ trợ phân tách topology nhưng không thay DB authentication hay firewall. API ở cả frontend/backend là cầu nối **ở tầng ứng dụng**. PostgreSQL vẫn cần secret, volume đúng target và backup riêng.

### 12.3. Healthcheck không thay smoke test

- `db` dùng `pg_isready`, phản ánh listener nhưng không xác nhận toàn bộ authentication/schema.
- `api` dùng `/ready`, thử TCP DB nhưng không chạy SQL thật.
- `proxy` dùng `/healthz`, chỉ phản ánh Nginx process.
- `smoke` xác minh HTTP và **trạng thái debug endpoint**.
- `db-smoke` đăng nhập DB qua network với password file và xác minh kết quả SQL.

## 13. Dev overlay: `compose.dev.yaml`

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      APP_ENV: development
      APP_DEBUG: "true"
    volumes:
      - type: bind
        source: ./api/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${DEV_API_PORT:-18000}:8000"

  proxy:
    build:
      context: ./proxy
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:${DEV_HTTP_PORT:-18088}:80"

  smoke:
    environment:
      EXPECT_DEBUG: "true"
~~~

### 13.1. Dev mới có build/source bind/host ports

Đây là **tính năng phát triển được chọn có chủ đích**:

- Build API/proxy từ source local để thấy thay đổi.
- Mount `api/app.py` read-only; nếu sửa code sau khi Python đã chạy, có thể cần restart, không có watcher mặc định.
- Publish riêng API port 18000 **trên host loopback** để thử trực tiếp.
- Publish proxy port 18088 **trên host loopback** để thử đường Nginx.
- Bật endpoint `/debug/config` chỉ trả dữ liệu mô phỏng không nhạy cảm.
- Smoke test ở dev **kỳ vọng** debug endpoint có tồn tại.

### 13.2. Không dùng file này trong production

Chỉ cần một dấu nhầm:

~~~bash
-f compose.dev.yaml
~~~

ở pipeline release, bạn có thể đem theo source bind, build, host ports và debug flags. File prod đứng sau **không chắc xóa** các giá trị này.

## 14. Prod overlay: `compose.prod.yaml`

~~~yaml
services:
  db:
    restart: unless-stopped
    stop_grace_period: 30s

  api:
    environment:
      APP_ENV: production
      APP_DEBUG: "false"
    restart: unless-stopped
    stop_grace_period: 20s

  proxy:
    restart: unless-stopped

  smoke:
    environment:
      EXPECT_DEBUG: "false"
~~~

Đây là file thêm các policy/runtime knobs cần thiết. Nó **không chứa logic xóa dev bind/ports**, vì quy trình production chỉ được ghép từ `compose.yaml` và `compose.prod.yaml`.

### 14.1. Phân biệt prod-preview với production thật

Lab `prod-preview` được dựng trên cùng Docker Engine local và **không publish host port nào**. Nó chủ yếu chứng minh cấu hình release **không còn debug, source mounts hoặc build**; smoke client trong Docker network gọi `http://proxy`.

Một production Internet-facing thật sẽ cần ingress/LB, TLS, firewall, monitoring và chính sách publish phù hợp; những thành phần đó phải được thiết kế và kiểm chứng riêng. Việc lab không publish host ports **không phải bản mẫu triển khai Internet trực tiếp**.

### 14.2. File môi trường chỉ mang giá trị nội suy

`env/dev.env`:

~~~dotenv
API_IMAGE=multi-env-api:dev
PROXY_IMAGE=multi-env-proxy:dev
DB_PASSWORD_FILE=./secrets/dev_db_password.txt
DEV_API_PORT=18000
DEV_HTTP_PORT=18088
~~~

`env/prod-preview.env`:

~~~dotenv
API_IMAGE=multi-env-api:release-preview
PROXY_IMAGE=multi-env-proxy:release-preview
DB_PASSWORD_FILE=../multi-env-private/preview_db_password.txt
~~~

Các giá trị `API_IMAGE`/`PROXY_IMAGE` là **tag local cho bài lab**. Với production thật, dùng image registry/digest đã phê duyệt, không dùng `:release-preview` làm quy tắc bất biến.

`DB_PASSWORD_FILE` là **path**, không phải secret value; file phải tồn tại và được Engine/Compose truy cập đúng runtime. Đường dẫn tương đối ở đây được resolve theo ngữ nghĩa Compose của file nền trong project, không phải từ thư mục chứa `env/prod-preview.env`.

## 15. Chạy và kiểm chứng môi trường DEV

### 15.1. Đặt tên project rõ ràng

Từ thư mục `multi-env-guard-lab`:

~~~bash
docker context show
docker compose version

docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet
~~~

Trên PowerShell, viết một dòng hoặc dùng backtick nối lệnh theo cú pháp PowerShell; không dùng `\` để nối dòng như Bash.

### 15.2. Xem một số giá trị hiệu lực

~~~bash
docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  config
~~~

Model DEV phải chứa:

~~~text
api.environment.APP_ENV = development
api.environment.APP_DEBUG = true
api.build = ./api
api.volumes có bind /app/app.py
api.ports có host 127.0.0.1:18000
proxy.ports có host 127.0.0.1:18088
~~~

Các dòng trên là **diễn giải ngắn**, không phải output YAML chính xác của Compose. Nếu một giá trị khác mong đợi, không start stack; kiểm tra biến nội suy từ shell/`--env-file` và tập `-f`.

### 15.3. Start/wait

~~~bash
docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build --wait --wait-timeout 90 db api proxy

docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  ps -a
~~~

Các cờ `--wait`/`--wait-timeout` yêu cầu Compose plugin hỗ trợ. Nếu không, dùng `up -d` rồi polling có deadline để kiểm tra DB/API readiness.

### 15.4. Kiểm tra proxy và API debug từ host

~~~bash
curl -fsS http://127.0.0.1:18088/ready
curl -fsS http://127.0.0.1:18000/debug/config
~~~

Kỳ vọng endpoint dev:

~~~json
{"environment":"development","debug":true}
~~~

Do API chỉ publish trên host loopback, những process trên host vẫn có thể gọi debug port. Đây **không phải bảo mật tuyệt đối**; giá trị chỉ là demo. Không trả credential hoặc environment dump qua endpoint đó.

### 15.5. Chạy smoke tests của DEV

~~~bash
docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  --profile test run --rm --no-deps smoke

docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

Kỳ vọng:

~~~text
PASS HTTP readiness, payload, debug policy
PASS authenticated SQL assertion
~~~

Hai lệnh trả exit code nonzero khi assertion thất bại. `--no-deps` chỉ hợp lý vì core đã được `up --wait` trước; nó không tự chạy DB/API từ trạng thái trống.

### 15.6. Tắt đúng project DEV

~~~bash
docker compose --env-file env/dev.env \
  -p multi_env_dev \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

`down` mặc định giữ named volume; **đừng dùng `down -v`** khi vẫn muốn giữ DB dev để thử lại.

## 16. Build release-preview và chạy model không dev

### 16.1. Build hai image artifact cho lab

Chạy từ thư mục project:

~~~bash
docker build -t multi-env-api:release-preview ./api
docker build -t multi-env-proxy:release-preview ./proxy
~~~

Đây là build **thủ công cho lab**. Trong pipeline production thực tế, build nên nằm trong CI với test/scanning/provenance/push registry; deployment **không tự build lại**.

### 16.2. Validate cấu hình được chọn

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  config --quiet
~~~

Chỉ hai file này được tham gia model. Chúng **không thêm** bind mount source hoặc published port. Để thấy cụ thể, dùng `config --format json` và guard script ở mục 17.

### 16.3. Start release-preview

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  up -d --wait --wait-timeout 90 db api proxy
~~~

**Không dùng `--build` ở đây.** Cả API và proxy đều phải dùng image local release-preview đã build ở bước 16.1 hoặc image release khác đã được cung cấp.

### 16.4. Kiểm tra published ports và bind mounts

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  ps -a

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  config
~~~

Kỳ vọng:

- Không có host published port cho `api`, `proxy` hoặc `db`.
- `api` không có source bind mount.
- `proxy` không có bind mount Nginx config; config nằm trong image.
- `db` có **named volume** `pg_data`, khác source bind dev code.
- `api.environment.APP_ENV` là `production`, `APP_DEBUG` là `false`.
- Không có `build` hoặc `develop`.
- `api` vẫn có healthcheck và read-only root filesystem.

### 16.5. Chạy HTTP/SQL smoke trong Docker network

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  --profile test run --rm --no-deps smoke

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

Smoke test release kỳ vọng:

- `/ready` trả 200 và API ready.
- `/` trả payload đúng.
- `/debug/config` trả **404**, chứ không chỉ 200 với `debug:false`.
- SQL client đọc secret đúng scope và kết nối DB thành công.

Không có host port vẫn kiểm thử được vì `smoke`/`db-smoke` là client nằm trên Docker network thích hợp.

### 16.6. Hai project có dữ liệu riêng

Với `-p multi_env_dev` và `-p multi_env_prod_preview`, named volume thường có tên riêng theo project, ví dụ:

~~~text
multi_env_dev_pg_data
multi_env_prod_preview_pg_data
~~~

Hãy kiểm tra tên thật bằng:

~~~bash
docker volume ls
~~~

Đừng suy từ ví dụ rồi xóa volume. `-p` hỗ trợ tên tài nguyên riêng, **không bảo vệ khỏi người có quyền cao với cùng Docker Engine**; production thật phải tách quyền/host/secret theo mô hình phù hợp.

## 17. Production guardrail: kiểm tra **effective model** bằng JSON

Đây là cơ chế chặn quan trọng nhất của bài. Nó không đọc một file dev/prod đơn lẻ mà kiểm tra **model cuối sau interpolation và merge**.

### 17.1. Đặt tiêu chí fail rõ ràng

Đối với release-preview lab, cấm:

- Bất kỳ service nào còn `build` hoặc `develop`.
- Bất kỳ **bind mount** (trong policy lab này), đặc biệt source code và Docker socket.
- Bất kỳ published host `ports`, vì preview kiểm thử hoàn toàn trong Docker network.
- Bất kỳ `privileged`, `cap_add`, `network_mode: host`, `pid: host`.
- `stdin_open`/`tty` mang từ workflow dev.
- Command/entrypoint có `--reload`, `--inspect`, `debugpy`, `pdb`.
- Biến môi trường chỉ thị debug/auto-reload đang bật.
- API không dùng `APP_ENV=production`, `APP_DEBUG=false` hoặc `read_only:true`.
- Image bị thiếu sau interpolation.

Policy thật có thể cho phép một **ingress host port** hay một bind mount config được review; lúc đó hãy xây allowlist **cụ thể theo service/target** và test những ngoại lệ, không đơn giản bỏ hết kiểm tra.

### 17.2. File `scripts/check_prod_compose.py`

~~~python
#!/usr/bin/env python3
"""Read resolved Compose JSON from stdin; fail closed on dev-only settings."""
import json
import sys

try:
    model = json.load(sys.stdin)
except (ValueError, OSError) as exc:
    print(f"FAIL: invalid Compose JSON: {exc}", file=sys.stderr)
    sys.exit(2)

services = model.get("services", {})
errors = []
required_services = {"api", "proxy", "db"}

if not isinstance(services, dict):
    errors.append("services must be a mapping")
    services = {}

for missing in sorted(required_services - set(services)):
    errors.append(f"missing required service: {missing}")

truthy = {"1", "true", "yes", "on"}

def is_true(value):
    return str(value).strip().lower() in truthy

def text_of(value):
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(map(str, value))
    return str(value)

for name, svc in services.items():
    if not isinstance(svc, dict):
        errors.append(f"{name}: service model must be a mapping")
        continue

    if "build" in svc:
        errors.append(f"{name}: build found in release model")
    if "develop" in svc:
        errors.append(f"{name}: develop/watch found")
    if not svc.get("image"):
        errors.append(f"{name}: image reference missing")
    if svc.get("ports"):
        errors.append(f"{name}: published host ports forbidden in preview")

    for forbidden in ("privileged", "stdin_open", "tty"):
        if is_true(svc.get(forbidden, False)):
            errors.append(f"{name}: forbidden {forbidden}=true")

    if svc.get("cap_add"):
        errors.append(f"{name}: cap_add requires security review")
    if svc.get("network_mode") == "host":
        errors.append(f"{name}: host network forbidden")
    if svc.get("pid") == "host":
        errors.append(f"{name}: host PID namespace forbidden")

    for field in ("command", "entrypoint"):
        value = text_of(svc.get(field)).lower()
        for token in ("--reload", "--inspect", "debugpy", "pdb"):
            if token in value:
                errors.append(f"{name}: {field} contains {token}")

    env = svc.get("environment") or {}
    if not isinstance(env, dict):
        errors.append(f"{name}: normalized environment expected as map")
        env = {}
    for key, value in env.items():
        if any(word in key.upper() for word in ("DEBUG", "RELOAD", "DEVTOOLS")):
            if is_true(value):
                errors.append(f"{name}: {key} enabled")

    if svc.get("env_file"):
        errors.append(f"{name}: env_file not approved for preview")

    for volume in svc.get("volumes") or []:
        if isinstance(volume, dict):
            source = text_of(volume.get("source"))
            target = text_of(volume.get("target"))
            if volume.get("type") == "bind":
                errors.append(f"{name}: bind mount forbidden: {target}")
        else:
            source = target = text_of(volume)
            # Defensive fallback when normalization differs.
            if source.startswith((".", "/", "~")):
                errors.append(f"{name}: unnormalized suspicious mount")

        if "/var/run/docker.sock" in (source + " " + target):
            errors.append(f"{name}: Docker socket mount forbidden")

api = services.get("api", {})
if isinstance(api, dict):
    env = api.get("environment") or {}
    if not isinstance(env, dict):
        env = {}
    if str(env.get("APP_ENV", "")).lower() != "production":
        errors.append("api: APP_ENV must be production")
    if str(env.get("APP_DEBUG", "")).lower() not in ("false", "0"):
        errors.append("api: APP_DEBUG must be false")
    if api.get("read_only") is not True:
        errors.append("api: read_only must be true")

if errors:
    for item in errors:
        print("BLOCK: " + item, file=sys.stderr)
    sys.exit(1)

print("PASS: production-preview Compose model guardrails")
~~~

### 17.3. Chạy guard với đúng file production

Bash/Zsh:

~~~bash
set -o pipefail

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  config --format json \
  | python3 scripts/check_prod_compose.py
~~~

Kỳ vọng:

~~~text
PASS: production-preview Compose model guardrails
~~~

**Vì sao có `set -o pipefail`?** Nếu `docker compose config` lỗi, không được bỏ qua chỉ vì script cuối của pipeline bất ngờ trả exit code khác. Ở Bash, bật `pipefail` để pipeline phản ánh lỗi từ những lệnh phía trước.

Nếu không có Python host, cần dùng một policy engine hoặc parser JSON đáng tin khác. Không dùng `grep APP_DEBUG=false` để kiểm duyệt YAML/JSON: chuỗi có thể xuất hiện trong comment, một service khác hoặc vẫn còn bind/ports nguy hiểm.

### 17.4. PowerShell: chạy guard không phụ thuộc cú pháp Bash

~~~powershell
docker compose --env-file env/prod-preview.env -p multi_env_prod_preview -f compose.yaml -f compose.prod.yaml config --format json |
    py -3 scripts/check_prod_compose.py
if ($LASTEXITCODE -ne 0) {
    throw "Production Compose guardrail failed"
}
~~~

Với PowerShell 5.1, việc truyền pipeline native process cần kiểm tra lỗi của cả producer và consumer trong CI thật; một phương án chặt chẽ là lấy output từ `config`, kiểm tra `$LASTEXITCODE`, rồi đưa JSON cho parser qua pipeline theo một hàm có xử lý status. Không in JSON ra logs nếu có dữ liệu cấu hình nhạy cảm.

### 17.5. Vì sao policy nên fail closed?

Nếu `services` không có `api`, một script chỉ lặp qua services rồi trả PASS có thể chấp nhận cấu hình sai hoàn toàn. Mẫu trên kiểm tra **required services** và lỗi parse JSON. Với ứng dụng thật, cần thêm schema cho tên service, host ports được phép, digest được phê duyệt, labels, resource limits và audit exceptions.

## 18. Negative test: cố tình ghép nhầm dev vào prod

Đây là phần chứng minh guard thực sự có tác dụng.

### 18.1. Kiểm thử file list sai, **chỉ chạy config — không deploy**

~~~bash
set -o pipefail

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.dev.yaml -f compose.prod.yaml \
  config --format json \
  | python3 scripts/check_prod_compose.py
~~~

Kỳ vọng script trả **non-zero**, vì model cuối vẫn có ít nhất:

- `api.build` hoặc `proxy.build` từ dev.
- `api.volumes` bind mount `/app/app.py`.
- `api.ports` và `proxy.ports` từ dev.

Mặc dù `compose.prod.yaml` đặt lại `APP_DEBUG=false` và `APP_ENV=production`, đó **không phải bằng chứng** cấu hình production đã sạch.

### 18.2. Nếu negative test trả PASS?

Coi như **guardrail có lỗi**. Đừng triển khai. Kiểm tra:

1. File list có thực sự gồm `compose.dev.yaml`?
2. Parser đang đọc JSON của **đúng Compose project/command**?
3. Policy kiểm tra `build`, `volumes` và `ports` trên mọi service chưa?
4. Có pipeline nuốt exit code bằng `|| true` hoặc bỏ qua lỗi PowerShell không?
5. Có YAML tag `!reset`/`!override` thay đổi kết quả theo plugin version không?
6. Có model JSON khác với những gì bạn tưởng không? Chỉ xem output trong môi trường được bảo vệ.

### 18.3. Lỗi thường gặp: chỉ nhìn `APP_DEBUG=false`

Một pipeline kiểu:

~~~bash
docker compose ... config | grep APP_DEBUG
~~~

không đủ. Debug có thể đã tắt, nhưng source bind và published port vẫn còn. Hãy kiểm toàn bộ **invariants** rồi mới chấp nhận model.

### 18.4. Cấm đường nạp file không mong muốn

Trong pipeline chuẩn:

~~~text
Allowed:
  -f compose.yaml -f compose.prod.yaml

Forbidden:
  -f compose.dev.yaml
  compose.override.yaml được nạp không chủ đích
  COMPOSE_FILE không được kiểm soát
  tool tự thêm override tạm mà không được kiểm duyệt
~~~

Dù có allowlist file, **vẫn cần final-model guard**: nội dung một file allowlisted cũng có thể bị sửa để thêm mount/debug, hoặc shell interpolation làm thay host port/source path.

## 19. Khi môi trường thật cần ingress, mount config hoặc debug khẩn cấp

### 19.1. Production không phải lúc nào cũng cấm mọi host port

Lab prod-preview không publish port vì smoke client nằm trong network. Production ngoài Internet cần một ingress rõ ràng, ví dụ proxy/managed load balancer có TLS, firewall và chính sách truy cập.

Một policy thực tế có thể:

- Chỉ cho service `proxy` publish một số port/host IP đã phê duyệt.
- Cấm API/DB publish host port.
- Cấm mọi bind mount vào `/app` và Docker socket.
- Cho phép một số bind config/certificate read-only nếu có ownership/ACL/rotation.
- Yêu cầu image digest và resource limits cho core services.

**Exception phải cụ thể**, không mở `ports`/`volumes` cho mọi service chỉ vì một trường hợp thật sự cần.

### 19.2. Debug khẩn cấp không nên bật trong deployment chính

Khi cần điều tra production:

- Ưu tiên logs, metrics, traces có redaction và permission.
- Dùng công cụ debug tạm có thời hạn, identity/approval/audit.
- Nếu phải tăng log level, có kế hoạch thời điểm tắt và giới hạn dữ liệu.
- Tránh published debugger port trên mọi interface, `privileged` hoặc bind Docker socket.
- Không đưa một `compose.prod-debug.yaml` không kiểm soát vào pipeline lâu dài.

Điểm quan trọng là **điều tra được mà không phá invariant bảo mật của service chính**.

### 19.3. Profiles không phải quyền truy cập

~~~yaml
services:
  debug-shell:
    profiles: ["dev"]
~~~

Profile chỉ giúp chọn service theo workflow. Một người có quyền Docker/Compose vẫn có thể chỉ định trực tiếp service hoặc bật profile, nếu quyền daemon cho phép. **Không dùng profile như cơ chế ngăn người khác bật debugger trong production**.

### 19.4. Docker context là một ranh giới vận hành

Trước deploy, kiểm tra:

~~~bash
docker context show
docker compose ls
~~~

Nếu context trỏ vào production Engine, **không chạy thử dev stack để xem có hoạt động không**. Tách CI runner/credentials và dùng quy trình phê duyệt. Gắn project name khác vào cùng production host không thay quyền truy cập daemon.

## 20. CI pipeline: kiểm model trước khi tạo container

Một thứ tự đáng tin cậy:

~~~mermaid
flowchart TD
  PR["Commit / Pull request"] --> B["Build image trong CI"]
  B --> T["Unit tests + scan + provenance"]
  T --> C["Tạo manifest release / digest"]
  C --> M["Compose config đúng file/env"]
  M --> G{"Guardrail JSON pass?"}
  G -->|"Không"| X["Fail pipeline và báo invariant"]
  G -->|"Có"| D["Deploy image đã phê duyệt"]
  D --> W["Wait health với deadline"]
  W --> I["HTTP/SQL smoke tests"]
  I --> R{"Pass?"}
  R -->|"Không"| RB["Thu logs + rollback theo runbook"]
  R -->|"Có"| OK["Ghi nhận deploy thành công"]
~~~

### 20.1. Những biến phải cố định trong pipeline

- Danh sách file `-f` và thứ tự.
- Docker context/daemon và Compose version.
- Tên project `-p`.
- `--env-file` đúng môi trường, không nhận env của developer ngoài ý muốn.
- Image digest/registry credentials.
- Secret source paths và cách runner cấp quyền.
- Host ports/network names/volumes được cho phép.
- Profiles được dùng khi run test.
- Readiness deadline và exit code test.
- Quy trình rollback, logs/artifact đã khử secret và cleanup.

### 20.2. Ví dụ Bash fail-fast cho prod-preview

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

COMPOSE=(
  docker compose
  --env-file env/prod-preview.env
  -p multi_env_prod_preview
  -f compose.yaml -f compose.prod.yaml
)

"${COMPOSE[@]}" config --quiet
"${COMPOSE[@]}" config --format json \
  | python3 scripts/check_prod_compose.py

# Lab: images đã được build/present từ trước.
# Không thêm --build.
"${COMPOSE[@]}" up -d --wait --wait-timeout 90 db api proxy

"${COMPOSE[@]}" --profile test run --rm --no-deps smoke
"${COMPOSE[@]}" --profile test run --rm --no-deps db-smoke

echo "PASS release-preview checks"
~~~

Đây là **mẫu**, không phải pipeline production hoàn chỉnh. Trước khi dùng thật, bổ sung steps build/scan/promote registry, image digest, phê duyệt, audit, xử lý failure/rollback và quản lý credential của CI.

Với production thật, có thể yêu cầu **chỉ chạy lệnh `up` sau khi guard pass**, và không cho người dùng bypass guard bằng quyền Docker trực tiếp.

### 20.3. Khi test thất bại, giữ bằng chứng mà không làm lộ secret

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  ps -a

docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  logs --timestamps --tail=100 db api proxy
~~~

Không in raw database password, HTTP Authorization headers, toàn bộ env/process dumps hay full `docker inspect` không được rà soát.

### 20.4. Cleanup theo ownership

~~~bash
docker compose --env-file env/prod-preview.env \
  -p multi_env_prod_preview \
  -f compose.yaml -f compose.prod.yaml \
  down
~~~

`down` thường giữ named volume. `down -v` có thể xóa volume dữ liệu theo project; **chỉ dùng để reset một project test ephemeral sau khi xác minh đúng context/ownership và không còn dữ liệu cần giữ**.

## 21. Kiểm tra tài nguyên và secret giữa dev/prod

### 21.1. Named volume phải không dùng chung

Named volume `pg_data` có thể được Compose đặt tên thực theo project, chẳng hạn `multi_env_dev_pg_data` và `multi_env_prod_preview_pg_data`. Đừng thêm:

~~~yaml
volumes:
  pg_data:
    name: global_postgres_data
~~~

nếu mục tiêu là cô lập hai môi trường. Một tên global cố định có thể làm chúng cùng dùng một data source, **rất nguy hiểm** nếu có hai PostgreSQL processes cùng truy cập cluster files.

### 21.2. Secret path phải độc lập

Dev đọc:

~~~text
./secrets/dev_db_password.txt
~~~

Prod-preview đọc:

~~~text
../multi-env-private/preview_db_password.txt
~~~

File sau nằm ngoài repository và có quyền truy cập host riêng. Trong production thật nên dùng secret manager/CI provision, không dựa vào một file có đường dẫn cố định tồn tại trên mọi laptop.

**Quan trọng với PostgreSQL:** `POSTGRES_PASSWORD_FILE` dùng mật khẩu **khi cluster được init lần đầu**. Thay file secret trên volume có cluster cũ **không tự đổi role password**; cần rotation procedure database-specific.

### 21.3. Không dùng cùng resource vì “đỡ tốn máy”

Hai môi trường phải tách dữ liệu, quyền truy cập và traffic dù chạy trên cùng máy thử nghiệm. Nếu cần giảm chi phí, dùng project test ephemeral và dọn đúng ownership, không chia sẻ production volume hoặc secrets cho dev.

### 21.4. Resource limits và policy

Một production review có thể yêu cầu CPU/memory limits, process/file descriptor limits, stop grace và logging rotation. Nhưng setting `mem_limit` quá thấp có thể gây OOM hoặc throttling. Đo workload và kiểm tra semantics của Docker Engine/Compose version trước khi áp dụng.

Không đánh đồng `deploy.resources` trong Compose YAML với toàn bộ khả năng orchestration/autoscaling; đó là một chủ đề vận hành riêng.

## 22. Troubleshooting: config dev lọt vào release

| Triệu chứng | Nguyên nhân có thể | Cách xác minh/sửa |
| --- | --- | --- |
| `/debug/config` trả 200 trên release-preview | API_DEBUG bật hoặc chạy image/container sai | Kiểm `APP_ENV`/`APP_DEBUG` trong model, project, smoke |
| API có bind mount `/app/app.py` | Ghép nhầm dev overlay hoặc tool tự thêm override | `config --format json`, guard, inspect `.Mounts` |
| `build` xuất hiện dù prod đã set image | Merge từ dev overlay không xóa `build` | Guard chặn `build`, sửa file list |
| Host API port 18000 mở trong release | `ports` dev còn sau merge | `docker compose config`, `ps`, guard |
| Proxy vẫn publish 18088 trong release | Dev overlay tham gia merge | Sửa danh sách file và xác minh trước deploy |
| Prod app trả message dev dù tag release | Source bind đè code trong image, image tag mutable | Inspect mounts, xác minh image digest |
| `APP_DEBUG=false` nhưng debugger vẫn lắng nghe | Command/entrypoint `--inspect`, extra debug service | Scan command/ports/profile và runtime |
| File `compose.override.yaml` vô tình được nạp | Chạy CLI không chỉ định `-f` | Dùng explicit `-f` và review model cuối |
| `--env-file` prod nhưng APP_ENV vẫn dev | Literal `environment` từ overlay hoặc env precedence | Xem effective config, không suy từ tên env file |
| Container debug chạy theo profile bất ngờ | `COMPOSE_PROFILES`/CLI kích hoạt | Kiểm profile, service selection, project |
| Dev và prod-preview cùng DB dữ liệu | Global volume name hoặc external volume dùng chung | `docker volume ls/inspect`, `.Mounts` |
| API không đọc được secret prod | Runner path/ACL khác, nguồn file chưa provision | Kiểm source/metadata không in giá trị |
| Prod `up` cố rebuild image | Dev `build` còn trong model, `--build` bị thêm | Policy build=false, deploy digest |
| Prod API không truy cập từ host | Model preview không có published ports | Test qua smoke trong network; design ingress thật |
| CI báo pass dù guard trả 1 | Pipeline nuốt exit code, thiếu pipefail | Test negative case, shell strict mode |
| Project dev ghi vào Docker Engine thật | Sai `docker context`/credentials | Tách context/runner/approval, audit |
| `docker compose ps` thấy API healthy nhưng SQL fail | Healthcheck chỉ TCP tới DB | SQL auth test, migration/schema |
| Debug endpoint 404 nhưng raw secrets vẫn lộ | App logging/build env/headers chưa an toàn | Secret scan, log redaction, rotation |

### 22.1. Quy trình chẩn đoán có thứ tự

~~~text
1. docker context show
         │
         ▼
2. Xác định chính xác --env-file, -p và danh sách -f
         │
         ▼
3. docker compose config --quiet
         │
         ▼
4. config --format json → production guard script
         │
         ▼
5. Image reference/digest và không có build
         │
         ▼
6. Ports, volumes, debug flags, command/entrypoint
         │
         ▼
7. Runtime ps/logs/mounts, network membership
         │
         ▼
8. HTTP smoke (/debug phải 404) và SQL auth
         │
         ▼
9. Mới quyết định deploy/rollback/điều tra sâu
~~~

### 22.2. Khi phát hiện dev config đã ở production

1. Dừng hoặc cô lập bề mặt debug nguy hiểm theo quy trình incident đã phê duyệt.
2. Kiểm tra có published debugger port/source bind/secret mount hay không.
3. Thu logs/audit/artifact **đã khử thông tin nhạy cảm** và xác định thời gian phơi lộ.
4. Revoke/rotate secrets có khả năng bị truy cập; không chờ chứng cứ exfiltration hoàn hảo.
5. Deploy image/cấu hình đã phê duyệt sau guard pass.
6. Kiểm tra endpoint dev không còn, host ports và mounts đúng model.
7. Bổ sung negative tests để sự cố không lặp lại.

Không xóa toàn bộ Docker volumes hoặc host logs khi chưa bảo toàn bằng chứng và dữ liệu cần phục hồi.

## 23. Checklist review trước khi cho phép deployment

| Câu hỏi | Yêu cầu đạt |
| --- | --- |
| Đã chọn đúng Docker context? | Có, được CI/policy kiểm tra |
| Project name đúng môi trường? | Có, không nhầm namespace |
| Danh sách Compose files cố định? | Chỉ nền + prod |
| Không nạp `compose.dev.yaml` hoặc override mặc định? | Có |
| `COMPOSE_FILE`/`COMPOSE_PROFILES` được quản lý? | Có |
| `--env-file` đúng environment? | Có, không chứa raw secret |
| Model cuối đã được parse/validate? | `config --format json` + guard PASS |
| Guard có negative test? | Có, model trộn dev+prod phải FAIL |
| `APP_ENV=production` và `APP_DEBUG=false`? | Có |
| Debug endpoint trả 404? | Có, qua HTTP smoke |
| Không có `--reload`/`--inspect`/debugpy? | Có |
| Không có bind mount mã nguồn hoặc Docker socket? | Có |
| Không có build/develop watch ở release? | Có |
| Image đã build/test/scanned/promote? | Có, không build tại deploy |
| Image digest được kiểm soát? | Có trong production thật |
| Không có host port ngoài ingress được phê duyệt? | Có |
| API/DB không publish trực tiếp? | Có |
| Service nào có privileged/cap_add/host namespace? | Không, trừ exception phê duyệt |
| API chạy non-root/read-only hợp lý? | Có, không tự cấp root để chữa lỗi |
| Secrets chỉ cấp cho service cần? | Có, source ngoài repo |
| DB dùng named volume riêng theo environment? | Có, không global volume ngoài ý muốn |
| Network/backend cô lập phù hợp? | Có |
| Healthcheck và smoke có assertion thật? | Có, SQL auth + HTTP |
| CI fail khi check nonzero? | Có, không `|| true` hoặc nuốt pipeline status |
| Có logs/rollback/cleanup đúng project? | Có |
| Có kế hoạch khi debug/secrets từng lộ? | Có, audit và rotate |

## 24. Câu hỏi tự kiểm tra và bài tập thực hành

**Bài 1 — Tại sao dev config nguy hiểm?** Phân tích ba hậu quả riêng của `APP_DEBUG=true`, bind mount `./api:/app` và `ports: ["8000:8000"]` nếu cấu hình đó đi vào production.

**Bài 2 — Default-safe.** Vì sao nên để `APP_DEBUG=false` và không có host ports/source binds trong `compose.yaml`, rồi chỉ thêm các phần này bằng `compose.dev.yaml`?

**Bài 3 — Auto override.** `compose.override.yaml` có thể bị nạp trong tình huống nào? Vì sao dùng `-f compose.yaml -f compose.prod.yaml` và kiểm model cuối an toàn hơn?

**Bài 4 — Merge.** Nếu ghép `compose.yaml`, `compose.dev.yaml`, `compose.prod.yaml`, tại sao `APP_DEBUG=false` không chứng minh API sạch source bind và host port?

**Bài 5 — `!reset`/`!override`.** Các tag đặc biệt có thể giúp thay đổi merge semantics theo phiên bản hỗ trợ. Vì sao không nên dùng chúng như giải pháp duy nhất để cô lập prod khỏi dev?

**Bài 6 — `--env-file`.** Sự khác nhau giữa nội suy `API_IMAGE` bằng `--env-file`, `services.api.env_file` và `services.api.environment` là gì? Vì sao tên file `prod.env` không phải một chính sách bảo mật?

**Bài 7 — `-p`.** Hai Compose projects có project name khác nhau có mặc nhiên tách host port, Docker daemon, external volume và quyền người dùng không?

**Bài 8 — Build artifact.** Vì sao `build` không nên tồn tại trong production deployment model? Pin image bằng registry digest hỗ trợ tái tạo/rollback như thế nào?

**Bài 9 — Dockerfile.** Viết một Dockerfile Python không ghi secret vào image, chạy non-root và không phụ thuộc source bind. Vì sao `COPY . .` cần được review cùng build context/`.dockerignore`?

**Bài 10 — APP debug.** Trong API lab, điều gì xảy ra nếu `APP_ENV=production` và `APP_DEBUG=true`? Vì sao check trong ứng dụng vẫn chưa đủ thay guard CI?

**Bài 11 — Chuẩn bị lab.** Tạo đúng thư mục `multi-env-guard-lab`, private secret sibling và hai env files. Kiểm tra Git không theo dõi secret.

**Bài 12 — DEV model.** Chạy `config` với `-f compose.yaml -f compose.dev.yaml`. Tìm `build`, bind `/app/app.py`, ports 18000/18088, debug true. Ghi lại lý do chúng chỉ phù hợp dev.

**Bài 13 — DEV smoke.** Khởi động dev project với `--build --wait`, gọi `/debug/config` và chạy `smoke`/`db-smoke`. Kết quả mong đợi của endpoint debug là gì?

**Bài 14 — Release image.** Build hai image `release-preview` rồi chạy prod-preview **không có `--build`**. Vì sao bài lab vẫn chưa tương đương một release artifact được ký/pin digest?

**Bài 15 — Release model.** Kiểm tra prod-preview không có `build`, `ports`, source bind, `APP_DEBUG=true` và Docker socket. Vì sao không publish host port vẫn chạy smoke HTTP qua Docker network được?

**Bài 16 — Guard JSON.** Tại sao nên parse `config --format json` thay vì `grep` các file YAML? Script guard phải trả mã thoát nào khi phát hiện mount mã nguồn?

**Bài 17 — Negative test.** Ghép sai `compose.dev.yaml` vào giữa base và prod, chỉ chạy `config|guard`. Hãy dự đoán những invariant nào fail dù APP_DEBUG đã bị đặt lại false.

**Bài 18 — CI exit code.** Vì sao Bash cần `set -o pipefail` khi pipe Compose JSON sang guard? PowerShell cần kiểm tra gì sau native commands?

**Bài 19 — Volume isolation.** Vì sao hai project dùng cùng khóa `pg_data` nhưng khác `-p` thường có nguồn riêng? Điều gì sai nếu đặt `name: global_postgres_data` cho cả dev/prod?

**Bài 20 — Secret scope.** Vì sao `POSTGRES_PASSWORD_FILE` khác với raw `POSTGRES_PASSWORD` trong Compose? Tại sao thay secret file trên cluster PostgreSQL đã init không tự đổi role password?

**Bài 21 — Profiles.** Một service debugger nằm trong profile `dev` có phải được bảo vệ khỏi người có quyền Docker daemon không? Cần quyền/policy nào ở hạ tầng?

**Bài 22 — Debug khẩn cấp.** Team muốn mở debugger port 9229 trong production để xem một lỗi hiếm. Hãy đề xuất quy trình điều tra thay thế có TTL, approval, audit và giới hạn dữ liệu.

**Bài 23 — Incident response.** Phát hiện release đã chạy với source bind và debug endpoint trong hai giờ. Nêu các bước giảm phơi lộ, điều tra, rotate credentials, redeploy và thêm CI guard.

**Bài 24 — Ngoại lệ policy.** Một service proxy production cần một host port và read-only TLS certificate bind. Bạn sẽ viết allowlist cụ thể ra sao thay vì tắt toàn bộ kiểm tra `ports`/`volumes`?

**Bài 25 — Deployment checklist.** Viết pipeline gồm build/test/scan, image digest, Compose model guard, readiness, HTTP+SQL smoke, logs đã lọc, rollback và cleanup theo ownership.

**Tiêu chí hoàn thành:** Bạn chứng minh được **file dev chỉ tham gia khi lựa chọn tường minh**, production model được kiểm tra sau merge và sẽ **FAIL** nếu có bind mount mã nguồn, debug, build hoặc host ports ngoài policy. Bạn chạy được dev/prod-preview với project/secret/volume riêng, xác minh debug endpoint **200 ở dev nhưng 404 ở release-preview**, và hiểu rằng image/CI/host permissions vẫn phải được bảo vệ ngoài các flag YAML.

## Kết luận

Để **ngăn debug và mount mã nguồn lọt vào môi trường thật**, đừng chỉ thêm `APP_DEBUG=false` vào file production rồi hy vọng mọi cấu hình dev biến mất. Hãy xây một **Compose nền an toàn**, đặt build local, source bind, host ports và debug endpoint vào **dev overlay riêng**, chọn file bằng `-f` tường minh, kiểm tra đúng `--env-file`/project/context và **parse effective Compose model bằng guardrail trả exit code** trước khi deploy. Production phải chạy image release đã kiểm chứng, không build lại hoặc phụ thuộc host source. Smoke tests cần xác minh **debug endpoint không tồn tại**, HTTP/SQL vẫn hoạt động và network/secret/volume được cô lập. Những cơ chế này phối hợp với quyền Docker, image provenance, log redaction, secret rotation và rollback để môi trường phát triển linh hoạt nhưng không âm thầm làm yếu hệ thống thực.
