# Đọc bí mật từ tệp trong container thay cho nhúng trực tiếp vào YAML

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

- Giải thích vì sao mật khẩu, API token và khóa truy cập không nên được ghi trực tiếp trong `compose.yaml`, Dockerfile hoặc các file mẫu được commit.
- Khai báo một **Compose secret** có nguồn là file, cấp quyền truy cập cho đúng service, và chỉ ra đường dẫn mặc định `/run/secrets/<secret_name>` trong Linux container.
- Cấu hình ứng dụng **đọc nội dung bí mật từ tệp** thay vì nhận giá trị bí mật qua `environment`, sử dụng biến `*_FILE` khi image hỗ trợ hoặc tự lập trình chức năng đọc file.
- Phân biệt rõ **runtime secrets**, **Compose configs**, **biến môi trường**, **BuildKit build secrets** và **registry credentials**.
- Tạo một bài thực hành hai service: một service được cấp secret, một service không có quyền mount secret, sau đó kiểm tra kết quả **mà không in giá trị bí mật**.
- Nhận diện những giới hạn về bảo mật, quyền truy cập, cập nhật secret, lưu trữ trên host và tính tương thích giữa Docker Compose local với các nền tảng triển khai khác.
- Áp dụng quy trình quản lý secrets trong phát triển, CI và kiểm thử tích hợp có thể tái tạo, tránh để lộ credential trong Git, log và image.

Bài thuộc chương **Configs và secrets** của module **DEVOPS_DOCKER_COMPOSE**. Module tập trung sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container qua service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; xử lý phụ thuộc, secrets, dữ liệu bền vững và các sự cố lúc chạy. Trong bối cảnh đó, secret là **đầu vào nhạy cảm của ứng dụng**, phải được cung cấp đúng service, đúng thời điểm và với mức lộ thông tin thấp nhất có thể.

## 1. Vấn đề: nhúng mật khẩu trực tiếp vào YAML

Xét ví dụ **không nên dùng**:

```yaml
# KHÔNG DÙNG — chỉ minh họa kiểu cấu hình thiếu an toàn
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: "example-hardcoded-password"
      POSTGRES_DB: appdb
```

Ở ví dụ này, giá trị sau `POSTGRES_PASSWORD` chỉ là chuỗi giả, không phải credential thật. Nhưng việc hardcode password trong Compose YAML có các vấn đề rõ ràng:

1. File YAML dễ được commit vào Git, sao chép sang máy khác hoặc đính kèm ticket.
2. Công cụ kiểm tra cấu hình như `docker compose config` có thể hiển thị các giá trị môi trường đã được nội suy.
3. Biến môi trường của container có thể bị đọc qua những công cụ kiểm tra phù hợp quyền, log ứng dụng hoặc cơ chế debug.
4. Khi nhiều service cùng dùng một file YAML, rất dễ cấp nhầm credential cho service không cần đến.
5. Muốn xoay vòng password phải sửa cấu hình hoặc nguồn biến và triển khai lại, dễ để lộ giá trị trong lịch sử thao tác.

Một cách khác có vẻ tốt hơn là dùng nội suy:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "${DB_PASSWORD:?Cần DB_PASSWORD}"
```

Nó tránh viết mật khẩu **nguyên văn** trong YAML, nhưng giá trị vẫn được biến thành **biến môi trường của container**. Đồng thời, khi xuất cấu hình đã nội suy, giá trị đó vẫn có nguy cơ xuất hiện trong output.

**Mục tiêu của bài:** đưa **đường dẫn file** vào cấu hình khi cần, còn **nội dung bí mật** nằm ngoài YAML và được ứng dụng đọc trong lúc chạy.

## 2. Mô hình Compose secret: khai báo và cấp quyền là hai bước riêng

Docker Compose hỗ trợ top-level `secrets` để khai báo nguồn bí mật và `services.<service>.secrets` để cấp secret đó cho một service cụ thể.

Ví dụ đơn giản:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Lưu ý `example/api:1.0` là image minh họa; muốn chạy thật cần image và ứng dụng có khả năng đọc file secret.

### 2.1. Đọc mô hình theo từng thành phần

| Thành phần | Vai trò |
| --- | --- |
| `secrets.api_token.file` | Chỉ file **nguồn** trên host chứa nội dung bí mật. |
| `services.api.secrets` | Cho phép **service `api`** nhận secret `api_token`. |
| `/run/secrets/api_token` | Đường dẫn file **bên trong Linux container** thường được mount khi dùng tên mặc định. |
| Nội dung `./secrets/api-token.txt` | Giá trị secret được cung cấp cho ứng dụng, **không xuất hiện nguyên văn trong YAML**. |

Đường đi tổng quát:

```text
Môi trường cấp bí mật (vault / CI / người vận hành)
             |
             v
Host file: ./secrets/api-token.txt
             |
             | top-level secrets.api_token.file
             v
Docker Compose + runtime
             |
             | services.api.secrets cho phép sử dụng
             v
Container api: /run/secrets/api_token
             |
             | ứng dụng mở file và đọc nội dung
             v
Xác thực tới database / API ngoài / dịch vụ được bảo vệ
```

**Quy tắc then chốt:** chỉ khai báo ở top-level `secrets` **chưa tự động mount secret vào mọi service**. Service phải được cấp quyền bằng trường `secrets` của chính service đó.

### 2.2. Secret là tệp, không tự biến thành môi trường

Docker Compose cấp secret cho Linux container dưới dạng **file**, không tự đặt một biến như `API_TOKEN` chứa giá trị secret.

Nếu ứng dụng chỉ đọc `process.env.API_TOKEN`, việc thêm `secrets: [api_token]` vào YAML **chưa đủ**: ứng dụng phải được cấu hình hoặc sửa code để đọc `/run/secrets/api_token`.

Đây là điểm quan trọng nhất của bài: **đưa secret vào container** và **lập trình ứng dụng sử dụng secret đó** là hai bước riêng.

### 2.3. Phạm vi service và giới hạn bảo mật

Một secret chỉ được mount cho service được cấp quyền, ví dụ `api` có quyền còn `worker` không có nếu không được khai báo. Tuy nhiên đây **không phải** lớp cách ly tuyệt đối trước người có đặc quyền quản trị Docker Engine/host hoặc tiến trình đã xâm nhập vào chính service được cấp secret.

Docker Compose local thường cung cấp file-backed secrets thông qua **bind mount một file** ở runtime. Nó không tự bảo đảm rằng secret nguồn trên ổ đĩa host được mã hóa, được luân chuyển hoặc được quản lý như hệ thống vault. Muốn có những đảm bảo đó cần thêm cơ chế bảo vệ tại tầng host, hạ tầng và quản lý credential.

Theo tài liệu Docker hiện hành, cơ chế secret dạng này của Compose áp dụng cho **Linux containers**; Windows containers có giới hạn về kiểu bind mount và không nên sao chép nguyên các ví dụ `/run/secrets` sang Windows containers.

Nguồn: [Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/).

## 3. Cú pháp ngắn và cú pháp dài của service secrets

### 3.1. Cú pháp ngắn

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Tên file bên trong Linux container theo mặc định là:

```text
/run/secrets/api_token
```

Tên này là **tên secret trong Compose**, không nhất thiết giống basename của source file `api-token.txt`.

### 3.2. Cú pháp dài: đổi tên file mount

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: service_api_key
    environment:
      API_TOKEN_FILE: /run/secrets/service_api_key

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Khi đó:

- `source: api_token` tham chiếu secret đã định nghĩa tại top-level.
- `target: service_api_key` là **tên file bên trong `/run/secrets/`**.
- `API_TOKEN_FILE` chỉ chứa **đường dẫn**, không chứa token.
- Ứng dụng phải thật sự đọc biến `API_TOKEN_FILE` và mở file tương ứng.

Trong Compose Specification, `target` cũng có thể là một đường dẫn tuyệt đối hợp lệ nếu cần vị trí khác; tuy nhiên thống nhất theo `/run/secrets/` thường giúp ứng dụng dễ kiểm tra và tách biệt dữ liệu bí mật khỏi source code.

### 3.3. `uid`, `gid` và `mode`: cần phân biệt đặc tả với thực thi local

Cú pháp dài có các thuộc tính liên quan tới quyền sở hữu và quyền đọc, ví dụ:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: service_api_key
        uid: "1000"
        gid: "1000"
        mode: 0400

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

**Không mặc định rằng những giá trị này có tác dụng với mọi runtime.** Trong Docker Compose local khi nguồn secret là **file**, tài liệu Docker lưu ý các thuộc tính `uid`, `gid` và `mode` **không được áp dụng** theo cơ chế đó vì Compose sử dụng bind mount file ở phía dưới. Do vậy không nên dùng các trường này như biện pháp duy nhất để bảo đảm container user `1000` có quyền đọc.

Muốn triển khai an toàn:

1. Kiểm tra UID/GID và quyền file nguồn ở host.
2. Kiểm tra đúng người dùng mà tiến trình ứng dụng chạy trong container.
3. Kiểm tra quyền đọc thực tế bằng `test -r` hoặc phương pháp kiểm thử tương đương; không in giá trị secret.
4. Giới hạn quyền với file host, không cấp `chmod 777` chỉ để chạy cho được.
5. Đánh giá cơ chế secret của môi trường đích nếu yêu cầu quyền file nghiêm ngặt.

Nguồn: [Docker Compose Container Specification — service secrets](https://docs.docker.com/reference/compose-file/container-spec/).

## 4. Ứng dụng đọc nội dung bí mật từ file như thế nào?

Có hai trường hợp cần phân biệt:

1. Image đã hỗ trợ **quy ước biến `*_FILE`**.
2. Ứng dụng do bạn tự viết, cần **mã đọc file** và xử lý lỗi thiếu/không đọc được secret.

### 4.1. Image hỗ trợ `*_FILE`: ví dụ PostgreSQL

Một số Docker Official Images như PostgreSQL và MySQL hỗ trợ dạng biến `POSTGRES_PASSWORD_FILE` hoặc `MYSQL_PASSWORD_FILE`, tương ứng với việc **đọc giá trị password từ file**.

Ví dụ dành cho `postgres:16-alpine`:

```yaml
name: pg-secret-example

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/postgres-password.txt
```

Trong cấu hình này:

- `POSTGRES_PASSWORD_FILE` chứa **đường dẫn file**, không phải password.
- Service `db` được cấp quyền đọc secret `db_password`.
- File bên trong container là `/run/secrets/db_password`, nội dung được lấy từ `./secrets/postgres-password.txt` ở host.
- `db_data` là **named volume** để giữ dữ liệu PostgreSQL, một chức năng hoàn toàn khác secret.
- Healthcheck kiểm tra khả năng PostgreSQL nhận kết nối, không chứng minh credential đã được cấp với quyền tối thiểu.

**Đừng đồng thời đặt `POSTGRES_PASSWORD` và `POSTGRES_PASSWORD_FILE`** nếu không có lý do rõ ràng và không hiểu logic của image. Với official PostgreSQL image, các biến khởi tạo thường chỉ có tác dụng khi thư mục dữ liệu **chưa khởi tạo database**. Nếu `db_data` đã chứa database, thay file password **không tự đổi password SQL** của user hiện có.

Cần đối chiếu đúng tag của official image; **không phải image nào cũng hỗ trợ `*_FILE`**. Đặt `CUSTOM_API_TOKEN_FILE` vào `environment` chỉ giúp truyền đường dẫn, không tự khiến ứng dụng biết đọc nó.

### 4.2. Ứng dụng tự viết: ví dụ Python

Giả sử ứng dụng Python của bạn cần token để gọi một external API. Thay vì lấy `API_TOKEN` từ môi trường, ứng dụng nhận **đường dẫn**:

```yaml
services:
  api:
    image: example/python-api:1.0
    environment:
      API_TOKEN_FILE: /run/secrets/api_token
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Mã Python minh họa cách đọc:

```python
import os
from pathlib import Path

def load_api_token() -> str:
    path = Path(os.environ.get(
        "API_TOKEN_FILE", "/run/secrets/api_token"
    ))

    # Lỗi rõ ràng nếu file không tồn tại hoặc không có quyền đọc.
    token = path.read_text(encoding="utf-8")

    # Chỉ dùng cách xử lý newline phù hợp với định dạng token.
    token = token.rstrip("\r\n")
    if not token:
        raise RuntimeError("API token file is empty")

    return token

def main():
    token = load_api_token()
    # Sử dụng token trong HTTP client theo API provider.
    # TUYỆT ĐỐI không print(), log() hoặc trả token ra response.
    print("API token was loaded from the configured file")

if __name__ == "__main__":
    main()
```

Ví dụ chỉ minh họa **cách đọc file**; `example/python-api:1.0` là image giả định và không chạy được nếu chưa build ứng dụng tương ứng.

Các nguyên tắc lập trình cần giữ:

- Trả lỗi rõ ràng khi secret file **không tồn tại, rỗng hoặc không đọc được**.
- Không in đường dẫn tuyệt đối chứa tên nhạy cảm nếu tổ chức yêu cầu giấu metadata; nhất là không in nội dung.
- Chỉ loại bỏ ký tự newline khi định dạng do nhà cung cấp secret quy định. Với khóa nhị phân, chứng chỉ, PEM hoặc token có khoảng trắng có ý nghĩa, **đọc bytes hoặc giữ nguyên nội dung** thay vì gọi `strip()` một cách máy móc.
- Đọc secret vào bộ nhớ ứng dụng là điều có thể cần thiết, nhưng đừng đưa nó lại vào environment, URL query string, error message hoặc báo cáo debug.
- Nếu ứng dụng cần **đọc lại secret sau khi rotate**, phải thiết kế hành vi reload rõ ràng thay vì giả định file luôn cập nhật đồng bộ.

### 4.3. Shell và tiến trình khởi động

Một entrypoint script có thể đọc file secret nếu ứng dụng chỉ chấp nhận secret ở dạng biến, nhưng cần đánh giá rủi ro kỹ. Ví dụ:

```sh
#!/bin/sh
set -eu

SECRET_FILE=/run/secrets/api_token
test -r "$SECRET_FILE" || {
  echo "Required secret file is not readable" >&2
  exit 1
}

# Ưu tiên truyền file path cho ứng dụng nếu ứng dụng hỗ trợ.
exec /usr/local/bin/my-api --token-file "$SECRET_FILE"
```

Đây là **mẫu thiết kế**, chỉ chạy khi executable hỗ trợ `--token-file`. Không đề xuất `export TOKEN="$(cat /run/secrets/...)"` một cách mặc định vì cách đó lại đặt giá trị bí mật vào environment của tiến trình.

Nếu API chỉ nhận password trực tiếp, xem tài liệu chính thức để lựa chọn cơ chế truyền credential ít rủi ro nhất. Không đưa mật khẩu vào command-line arguments vì có thể bị lộ qua process inspection.

## 5. Bí mật nên nằm ở đâu trong repository và trong CI?

Một layout minh bạch:

```text
application/
├── compose.yaml
├── .gitignore
├── .dockerignore
├── secrets/
│   └── ...                  # Tệp thật do máy/dev/CI tạo, không commit
├── secrets.example/
│   └── README.md            # Hướng dẫn tên secret, không chứa giá trị thật
└── app/
    └── ...
```

`.gitignore`:

```gitignore
# Không đưa credential thực vào Git.
secrets/
*.pem
*.key
```

`.dockerignore` ở **gốc build context**:

```dockerignore
# Không đưa secret host vào build context.
secrets/
**/.env
**/.env.*
```

Giải thích:

- `.gitignore` giúp tránh thêm các file local chưa được track vào Git, nhưng **không xóa secret đã từng commit trong lịch sử**.
- `.dockerignore` giúp tránh gửi file secret vào build context hoặc làm chúng lọt vào image qua `COPY . .`; nó **không thay thế `.gitignore`**.
- Secret file vẫn có thể được Compose tham chiếu bằng `secrets.<name>.file` lúc chạy, dù thư mục được loại khỏi Docker build context — đây là hai cơ chế khác nhau.
- Các mẫu `*.pem`/`*.key` chỉ là ví dụ chính sách; không nên chặn mọi file cấu hình public certificate mà không hiểu ý nghĩa. Dùng quy tắc được review phù hợp repo.

### 5.1. Cấp secret trong môi trường phát triển

Trình tự hợp lý:

1. Nhóm cung cấp **tên secret cần thiết, định dạng và nơi được phép lấy**; không đưa password vào tài liệu.
2. Developer lấy giá trị từ secret manager hoặc tạo credential thử nghiệm với quyền thấp.
3. Lưu vào file cục bộ đã được bỏ qua trong Git, giới hạn quyền truy cập filesystem.
4. Kiểm tra `docker compose config --quiet` rồi chạy stack trên daemon thử nghiệm.
5. Không gửi file secret lên chat, issue tracker, artifact hoặc commit; thu hồi giá trị nếu đã lộ.

Ví dụ Linux/macOS/WSL:

```bash
mkdir -p secrets
umask 077

# Lệnh tạo bằng ví dụ GIẢ, không phải credential thật:
printf '%s' 'lab-not-a-real-secret' > secrets/lab-token.txt
```

Trong ứng dụng thật, giá trị secret phải đến từ nguồn được phê duyệt, không được gõ token thật vào dòng lệnh có thể lưu lịch sử. Ví dụ này chỉ tạo dữ liệu **vô hại cho bài lab**.

Trên Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force secrets | Out-Null
Set-Content -Path secrets/lab-token.txt -Value 'lab-not-a-real-secret' -NoNewline
```

Đường dẫn file cần được Docker Desktop chia sẻ cho Linux containers nếu dùng backend Desktop. Windows permission/ACL khác POSIX, nên không giả định `umask` hoặc `chmod` có ý nghĩa giống nhau.

### 5.2. Cấp secret trong CI

Với CI, không lấy file `secrets/db_password.txt` từ Git. Pipeline nên:

- Lấy credential từ **CI secret store**, vault hoặc identity có thời hạn ngắn.
- Cấp vào một file tạm chỉ thuộc job, có quyền đọc hạn chế, tại đường dẫn trùng với `secrets.<name>.file`.
- Chạy `docker compose config --quiet` và `docker compose up -d` với đúng bộ `-f`, `-p`, Docker context và working directory.
- Bảo đảm chỉ service cần thiết được cấp secret, không xuất secret vào log, process arguments, test reports hay CI artifacts.
- Dọn file tạm theo cơ chế job và **thu hồi/rotate** credential nếu bị lộ.

Nếu hệ CI hỗ trợ truyền secret qua một cơ chế native an toàn hơn file tạm, có thể sử dụng tùy tính năng và nền tảng. Docker Compose cũng có top-level secret với nguồn `environment`, nhưng nó **không có nghĩa** mọi giá trị environment trở nên an toàn tuyệt đối: bí mật vẫn phải được cấp và quản lý phù hợp. Trong bài này, trọng tâm là **ứng dụng nhận secret qua tệp**, không phải hardcode trong YAML.

## 6. Phân biệt secrets, configs, môi trường và các loại bí mật khác

| Cơ chế | Dành cho gì? | Ví dụ | Có thích hợp để chứa password không? |
| --- | --- | --- | --- |
| **Compose secrets** ở service runtime | Cấp dữ liệu nhạy cảm thành file cho **service được chỉ định**. | `/run/secrets/db_password` | **Có**, với nguồn/provisioning/host permission an toàn. |
| **Compose configs** | Cấp file cấu hình **không nhạy cảm** cho service. | `/etc/nginx/conf.d/default.conf` | **Không nên** dùng làm kho password. |
| **`environment`** / `env_file` | Cấp biến môi trường cho tiến trình container. | `LOG_LEVEL=info` | Có rủi ro lộ; ưu tiên file secret khi ứng dụng hỗ trợ. |
| **`--env-file`** / `.env` | Cấp giá trị để Compose **nội suy YAML**. | `IMAGE_TAG=1.2.3` | Không phải kho secrets an toàn theo mặc định. |
| **BuildKit build secrets** | Cấp credential tạm cho các bước **build image**. | `RUN --mount=type=secret,...` | Có, cho **thời điểm build**, không thay cho runtime secrets. |
| **Docker registry credentials** | Cho Docker CLI/builder quyền pull hoặc push image private. | `docker login --password-stdin` | Không đưa vào Compose runtime secret chỉ để pull image. |
| **Named volume** | Lưu trữ dữ liệu cần giữ qua recreate container. | `db_data:/var/lib/postgresql/data` | Không phải giải pháp cấp và bảo vệ secret chuyên dụng. |

### 6.1. `configs` và `secrets` khác nhau ở mục đích

Ví dụ một service Nginx chỉ cần file cấu hình công khai:

```yaml
services:
  web:
    image: nginx:alpine
    configs:
      - source: web_config
        target: /etc/nginx/conf.d/default.conf

configs:
  web_config:
    file: ./config/default.conf
```

`configs` phù hợp với dữ liệu cấu hình không nhạy cảm như quy tắc route, cờ tính năng hoặc format logging. `secrets` phù hợp với thông tin cần kiểm soát như API key và password.

**Không dựa vào tên file để quyết định**: một file `config.yaml` cũng có thể chứa token. Phân loại theo **nội dung và mức độ nhạy cảm**, không theo phần mở rộng file.

### 6.2. Secrets runtime khác build secrets

Ví dụ Compose:

```yaml
services:
  api:
    build:
      context: ./api
      secrets:
        - npm_token
    secrets:
      - runtime_token

secrets:
  npm_token:
    file: ./secrets/npm-token.txt
  runtime_token:
    file: ./secrets/runtime-token.txt
```

Ở đây:

- `services.api.build.secrets` cấp `npm_token` **trong các bước build** được Dockerfile yêu cầu.
- `services.api.secrets` cấp `runtime_token` **khi container chạy**.
- Chỉ khai báo một secret top-level không khiến nó tự được cấp cả ở build và runtime.

Dockerfile dùng BuildKit secret mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=npm_token,required=true \
    test -s /run/secrets/npm_token
```

Ví dụ Dockerfile chỉ kiểm tra sự tồn tại của secret trong bước build; không phải một ứng dụng npm đầy đủ. Với hệ thống thực, lệnh `RUN` phải dùng credential an toàn để tải dependency mà **không ghi secret vào layer image hoặc log**.

BuildKit secret mount có vòng đời **một bước build được cấp**, không tự xuất hiện trong container chạy từ image cuối. Ngược lại, runtime secret không tự giúp Dockerfile kéo dependency riêng nếu `build.secrets` chưa được khai báo.

### 6.3. Registry authentication không được xử lý bằng `services.secrets`

Muốn Docker pull image private, Docker CLI/builder cần credential **trước khi container tồn tại**. Vì vậy:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com -u "$REGISTRY_USER" --password-stdin
```

là một mẫu cấp credential registry từ nguồn an toàn đã có, khác hẳn `secrets` của service. Không thêm `REGISTRY_PASSWORD` vào `services.api.environment` rồi mong Compose pull được image private.

## 7. Bài thực hành: một service đọc file secret, một service không được cấp

Bài lab sử dụng image `alpine:3.20`. Secret chỉ chứa một chuỗi thử nghiệm **vô hại**, không phải password thật. Mục tiêu là kiểm tra **đường dẫn, quyền mount và phạm vi cấp cho service**, không in giá trị file.

### 7.1. Chuẩn bị

Điều kiện:

- Docker Engine đang hoạt động, Linux containers và Compose plugin có sẵn.
- Có thể tải `alpine:3.20` từ registry nếu máy chưa có image.
- Thực hiện ở Docker context/dev daemon thử nghiệm, không dùng project production.
- Thư mục lab chỉ có dữ liệu demo, không chứa credential thật.

Tạo thư mục:

```text
compose-secret-file-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
└── secrets/
    └── lab-token.txt
```

Nội dung `secrets/lab-token.txt` chỉ là:

```text
lab-not-a-real-secret
```

Dòng trên là **dữ liệu giả công khai**, đủ để kiểm tra mount. Với secret thật, không đưa nội dung vào tài liệu, YAML hoặc shell history.

**`.gitignore`:**

```gitignore
secrets/
```

**`.dockerignore`:**

```dockerignore
secrets/
```

Không cần tạo Dockerfile trong lab vì dùng image Alpine chính thức. File `.dockerignore` nhằm nhắc người học về quy tắc nếu project về sau có build context chứa thư mục `secrets/`.

### 7.2. Viết `compose.yaml`

```yaml
name: compose-secret-file-lab

services:
  reader:
    image: alpine:3.20
    command:
      - /bin/sh
      - -c
      - >
        if test -r /run/secrets/reader_token;
        then echo secret-file-readable;
        else echo secret-file-missing; exit 1;
        fi
    secrets:
      - source: lab_token
        target: reader_token

  outsider:
    image: alpine:3.20
    command:
      - /bin/sh
      - -c
      - >
        if test -e /run/secrets/reader_token;
        then echo unexpected-secret-access; exit 1;
        else echo no-secret-granted;
        fi

secrets:
  lab_token:
    file: ./secrets/lab-token.txt
```

Phân tích:

- Top-level `lab_token.file` đọc giá trị từ `./secrets/lab-token.txt` ở host.
- `reader.secrets` dùng cú pháp dài và đổi tên file mount thành `reader_token`.
- `reader` kiểm tra file `/run/secrets/reader_token` **có thể đọc được** bằng `test -r`, sau đó chỉ in một thông báo không chứa bí mật.
- `outsider` cố kiểm tra đúng đường dẫn đó nhưng **không được cấp `secrets`**, nên dự kiến file không xuất hiện trong container này.
- Hai service có command ngắn và kết thúc; dùng `docker compose run --rm` phù hợp hơn `up -d` cho bài lab này.
- Không có `environment` chứa giá trị secret hoặc cú pháp `cat` in nội dung file.

### 7.3. Tạo file nguồn test và kiểm tra YAML

Từ thư mục lab, trên Linux/macOS/WSL Bash:

```bash
mkdir -p secrets
umask 077
printf '%s' 'lab-not-a-real-secret' > secrets/lab-token.txt

docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Trên PowerShell, tạo file thử bằng:

```powershell
New-Item -ItemType Directory -Force secrets | Out-Null
Set-Content -Path secrets/lab-token.txt -Value 'lab-not-a-real-secret' -NoNewline
docker compose config --quiet
```

Kỳ vọng `config --quiet` trả exit code `0` và `--services` chứa hai service `reader`, `outsider`. Validation tĩnh không tự chứng minh file secret mount đúng quyền cho ứng dụng; cần chạy các bước tiếp theo.

### 7.4. Kiểm tra service được cấp secret

```bash
docker compose run --rm reader
```

Kỳ vọng:

```text
secret-file-readable
```

Đây là bằng chứng `reader` đọc được file mount tại `/run/secrets/reader_token`. **Nội dung bí mật không xuất hiện** trong output. Nếu kết quả là `secret-file-missing`, xem đường dẫn, quyền và việc cấp secret trong YAML.

Bạn cũng có thể kiểm tra **file type** mà không đọc nội dung:

```bash
docker compose run --rm reader /bin/sh -c 'test -f /run/secrets/reader_token && echo regular-file'
```

Kỳ vọng `regular-file`.

### 7.5. Kiểm tra service không được cấp secret

```bash
docker compose run --rm outsider
```

Kỳ vọng:

```text
no-secret-granted
```

Điều này minh họa **phạm vi cấp quyền theo service**: `outsider` không được mount `lab_token`.

Cần hiểu đúng ý nghĩa kiểm tra: nó chứng minh **cơ chế cấp mount trong lab**, không chứng minh khả năng chống lại người có đặc quyền root trên host, quyền quản lý Docker Engine hoặc một lỗ hổng trong container được phép đọc secret.

### 7.6. Thử lỗi thiếu source secret — chỉ trong lab

Trong một project lab tách biệt hoặc sau khi đã sao lưu file test, tạm đổi đường dẫn:

```yaml
secrets:
  lab_token:
    file: ./secrets/does-not-exist.txt
```

Khi chạy lại `reader`, Compose/Engine có thể báo lỗi chuẩn bị secret hoặc mount vì file không tồn tại. **Cách sửa:** cấp file nguồn đúng đường dẫn và quyền trước khi chạy; không thay bằng `environment: API_TOKEN=...` để “chữa nhanh”.

Khôi phục `file: ./secrets/lab-token.txt` sau phép thử.

### 7.7. Dọn tài nguyên

```bash
docker compose down
```

Vì `run --rm` xóa container chạy một lần sau khi kết thúc, `down` chủ yếu làm sạch network/tài nguyên project còn lại. **Lệnh `down` không xóa file secret nằm trên host** tại `./secrets/lab-token.txt`.

Khi muốn xóa file lab, chỉ xóa **đúng file giả đã tự tạo** sau khi xác nhận thư mục đang đứng. Đừng dùng lệnh dọn hàng loạt vào thư mục chứa secrets thật hoặc các volume database của project khác.

## 8. Kiểm chứng trên service thực tế mà không lộ secret

Trong ứng dụng có secret, việc kiểm tra phải tách ba tầng.

### 8.1. Kiểm tra mô hình cấu hình

```bash
docker compose config --quiet
docker compose config --services
```

Xem các thành phần cần thiết:

- Top-level secret có được khai báo bằng đúng tên không?
- Service cần dùng secret có `secrets:` hay không?
- `target` của secret là filename/đường dẫn mà ứng dụng dự định đọc?
- `environment.<NAME>_FILE` có chứa **đường dẫn** đúng không?

Trên project thật, tránh in toàn bộ `docker compose config` hoặc `config --environment` lên CI log vì các trường `environment` **khác** có thể chứa thông tin nhạy cảm đã nội suy, dù secret dạng file không hiện nội dung.

### 8.2. Kiểm tra file mount trong container

Với service đang chạy và có shell thích hợp:

```bash
docker compose exec api sh -c 'test -r /run/secrets/api_token && echo readable'
```

Đây là mẫu: phải thay `api` và đường dẫn bằng service/target thật. Lệnh chỉ in thông báo; không chạy `cat`, `xxd` hay `env` để dump credential.

Có thể dùng `docker inspect <container-id>` xem metadata mount; tuy nhiên không nên dựa riêng vào output metadata để khẳng định ứng dụng **đã đọc** secret hoặc credential **được provider chấp nhận**.

### 8.3. Kiểm tra ứng dụng

Sau khi ứng dụng đã đọc secret:

1. Kiểm tra log khởi động **không chứa** giá trị bí mật.
2. Dùng một phép thử chức năng: ứng dụng thực hiện thao tác được cấp quyền, hoặc kết nối database/API thành công.
3. Kiểm tra lỗi có ý nghĩa nếu thiếu/không đọc được secret.
4. Đảm bảo healthcheck không in nội dung token hoặc đưa password vào command-line arguments.
5. Với database, kiểm tra quyền truy cập ở tầng SQL/schema và dữ liệu bền vững, không chỉ file mount tồn tại.

**Không dùng `printenv` hoặc `docker inspect` để in toàn bộ cấu hình rồi upload log** trong môi trường có secret thực.

## 9. Khi đổi secret: reload, recreate và rotation

Secret thường cần thay đổi do hết hạn, xoay vòng định kỳ hoặc sự cố lộ thông tin. **Thay file secret trên host không đồng nghĩa ứng dụng đã sử dụng giá trị mới**.

Có nhiều lớp trạng thái:

1. Secret source file trên host vừa được thay bằng nội dung mới.
2. File được mount vào container có thực sự phản ánh nội dung mới hay không — phụ thuộc cơ chế mount, cách ghi file và runtime.
3. Ứng dụng có đọc lại file hay chỉ đọc một lần khi khởi động?
4. Service bên ngoài (DB, API provider) có chấp nhận credential mới không?

### 9.1. Vì sao chỉ sửa file có thể chưa đủ?

Với Docker Compose local, file-backed secret thường là file bind mount. Nếu secret manager hoặc editor cập nhật file bằng **atomic replacement** (ghi file mới rồi rename), mount hiện tại có thể vẫn tham chiếu đối tượng file cũ ở một số môi trường. Ngay cả khi container nhìn thấy bytes mới, ứng dụng có thể đã cache credential trong bộ nhớ.

Vì vậy không nên coi thay file là thao tác rotation hoàn chỉnh. Quy trình có kiểm soát có thể cần **recreate container** để thiết lập mount và khởi động ứng dụng đọc lại file:

```bash
docker compose up -d --force-recreate api
```

Lệnh này chỉ là ví dụ cho service `api` có thể thay mà không gây mất dữ liệu. Đối với database hoặc hệ thống có yêu cầu uptime cao, cần kế hoạch cập nhật, healthcheck và rollback riêng.

### 9.2. Password PostgreSQL sau khi khởi tạo

Image PostgreSQL dùng `POSTGRES_PASSWORD_FILE` trong quá trình **khởi tạo database**. Nếu đã có named volume với dữ liệu, đổi file secret rồi recreate container **không tự chạy lệnh SQL đổi password** cho user hiện tại.

Quy trình rotation phải phối hợp:

- Tạo/giao credential mới qua secret manager.
- Thay password trong database bằng phương pháp SQL/quản trị được phê duyệt.
- Cập nhật ứng dụng client dùng password mới.
- Thử xác thực, healthcheck, rollback nếu cần.
- Thu hồi credential cũ theo chính sách.

Không giải quyết bằng `docker compose down -v` vì cờ này có thể xóa volume dữ liệu database.

### 9.3. Một hệ thống nhiều service cần quyền tối thiểu

Ví dụ API và worker có hai token khác nhau:

```yaml
services:
  api:
    image: example/api
    secrets:
      - api_token

  worker:
    image: example/worker
    secrets:
      - worker_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
  worker_token:
    file: ./secrets/worker-token.txt
```

Không gán cả hai token cho cả hai service chỉ để “cho chắc”. Nếu service không cần credential, **không cấp secret**. Khi một token bị lộ, phạm vi quyền đã được giới hạn giúp giảm tác động sự cố.

## 10. Ranh giới bảo mật cần nhớ

### 10.1. Compose secrets không đồng nghĩa dữ liệu được mã hóa ở host

File `./secrets/db-password.txt` vẫn là một file thật ở máy host hoặc runner; người có quyền host thích hợp có thể đọc nó. Với local Docker Compose, secret file được bind mount; **không nên khẳng định** nó được Docker mã hóa at-rest như một dịch vụ vault chuyên dụng.

Điều này khác với đặc điểm của **Docker Swarm secrets**, nơi có các cơ chế phân phối/lưu trữ riêng. Không chuyển nguyên các tuyên bố bảo mật của Swarm sang Docker Compose local.

### 10.2. Quyền root/daemon và giới hạn của phân tách service

- Docker daemon và tài khoản có đặc quyền quản trị host là một phần của **trust boundary**.
- Service được cấp secret có thể đọc nó; nếu chính ứng dụng bị khai thác, secret nằm trong phạm vi có nguy cơ lộ.
- Chỉ mount secret cần thiết; không chạy `privileged: true` nếu không có lý do hạ tầng được kiểm soát.
- Không để script debug tùy tiện in file secret, đưa nó vào core dump hoặc gửi qua HTTP request/log không cần thiết.
- Nếu cần quyền chặt chẽ cho non-root container, phải kiểm thử cụ thể thay vì chỉ tin vào `uid`/`gid` khi nguồn là file trong local Compose.

### 10.3. Secret chưa dùng không nên hiện diện trong build context

Ngay cả khi chỉ dùng runtime secret, Docker build có thể vô tình lấy file host qua `COPY . .` nếu không có `.dockerignore` thích hợp. Kiểm tra **build context** và Dockerfile, không chỉ phần `secrets`.

Nếu token đã từng bị commit hoặc đưa vào image/layer, việc xóa file và thêm `.gitignore` **không xử lý được bản sao trong lịch sử**. Cần thu hồi/rotate token và xử lý artifact/cache/history theo quy trình của tổ chức.

### 10.4. Không nhầm secret với dữ liệu bền vững

Secret file thường là đầu vào điều khiển truy cập; **named volume** là nơi database lưu các file dữ liệu. Đổi secret không tự thực hiện migration dữ liệu, và giữ volume không tự bảo đảm token còn hợp lệ. Với stack PostgreSQL/Redis, cả hai phải được quản lý độc lập.

## 11. Bảng chẩn đoán sự cố

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `/run/secrets/api_token` không tồn tại | Service không được cấp `secrets`, tên secret/target sai. | Kiểm tra top-level `secrets` và `services.<name>.secrets` cùng `target`. |
| Có top-level `secrets` nhưng app không đọc được | Khai báo nguồn chưa đồng nghĩa service có quyền; hoặc UID/permission không phù hợp. | Cấp secret cho service đúng, dùng `test -r` và kiểm tra quyền trên host/runtime. |
| `config --quiet` thành công nhưng `up` lỗi secret | Source file không tồn tại hoặc daemon không mount được; validation chưa thử đầy đủ filesystem. | Kiểm tra file thật, đường dẫn, Docker context và quyền đọc. |
| File tồn tại nhưng service báo không đọc được | Non-root user, permission nguồn, Docker Desktop file sharing hoặc security policy. | Kiểm tra UID/GID, ACL/SELinux và giới hạn của `uid`/`gid`/`mode` với file-backed secrets. |
| Ứng dụng vẫn báo thiếu `API_TOKEN` | Ứng dụng chỉ đọc biến môi trường, chưa đọc file secret. | Dùng biến `API_TOKEN_FILE` nếu app hỗ trợ hoặc sửa code để đọc file. |
| `POSTGRES_PASSWORD_FILE` đúng nhưng database không chấp nhận password mới | Database đã khởi tạo trong named volume; biến chỉ ảnh hưởng giai đoạn init. | Thực hiện quy trình đổi password SQL, không reset volume thật. |
| Đã sửa secret host nhưng container vẫn đọc bản cũ | Single-file bind/atomic replace, ứng dụng cache hoặc container chưa được recreate. | Kiểm tra file mount **không in nội dung**, thiết kế rotation/recreate có kiểm soát. |
| `docker compose config` làm lộ password | Password vẫn nằm trong `environment` hoặc biến nội suy thông thường. | Chuyển sang file-backed secret khi phù hợp, tránh log full config; rotate password nếu đã lộ. |
| Service không được cấp secret vẫn đọc được file | Có bind mount khác, quyền truy cập host rộng, container đặc quyền hoặc config khác dự tính. | Kiểm tra mounts đầy đủ, quyền daemon và bộ file `-f`/project. |
| CI không tìm thấy `./secrets/db-password.txt` | Job không provision file, sai working directory, Docker context/runner filesystem khác. | Cấp file tạm từ CI secret store và xác minh đường dẫn trước `up`. |
| Image Windows container không nhận file secret như lab Linux | Compose file-backed secrets có giới hạn trên Windows containers. | Xem cơ chế secret hỗ trợ của nền tảng Windows đích, không sao chép `/run/secrets`. |
| Token registry đã nằm trong `services.secrets` nhưng pull vẫn unauthorized | Runtime secret không dùng cho xác thực pull trước khi tạo container. | Dùng Docker CLI credential/helper phù hợp. |
| App in nguyên nội dung secret vào logs | Code/logging không an toàn, không phải do YAML tự che giá trị. | Gỡ log, bảo vệ artifact và thu hồi credential bị lộ. |
| Dockerfile cần token npm nhưng chỉ có `services.api.secrets` | Runtime secret không tự cấp vào bước Docker build. | Thêm `build.secrets` và BuildKit secret mount nếu build cần token. |

Trong mọi tình huống, **không dùng `cat /run/secrets/...` để gửi output lên chat/ticket**. Có thể kiểm tra sự tồn tại và khả năng đọc file, hoặc dùng phép thử xác thực end-to-end mà không tiết lộ giá trị.

## 12. Bài tập tự đánh giá

### Câu 1 — File secret có tự được đọc không?

Compose:

```yaml
services:
  api:
    image: example/api
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Ứng dụng `api` chỉ tìm giá trị trong biến môi trường `API_TOKEN`.

**Hỏi:** Secret có tự xuất hiện trong `API_TOKEN` không?

**Đáp án:** Không. Compose mount file `/run/secrets/api_token` cho service được cấp quyền. Ứng dụng phải đọc file hoặc được cấu hình bằng một biến **đường dẫn** như `API_TOKEN_FILE` nếu hỗ trợ.

### Câu 2 — Top-level secret và phạm vi service

Có hai service `api` và `worker`. Chỉ `api` khai báo `secrets: [db_password]`; top-level `secrets.db_password.file` đã tồn tại.

**Hỏi:** `worker` có tự nhận `/run/secrets/db_password` không?

**Đáp án:** Không. Compose secrets cấp theo từng service, không có nghĩa mọi service được mount chỉ vì secret xuất hiện ở top-level. Kiểm tra các mount khác nếu môi trường đang chạy có cấu hình thêm.

### Câu 3 — Chọn cách cấp PostgreSQL password

Chọn phương án thích hợp hơn cho PostgreSQL official image hỗ trợ `POSTGRES_PASSWORD_FILE`:

A. Ghi `POSTGRES_PASSWORD: "actual-password"` trong Compose và commit.

B. Đặt `POSTGRES_PASSWORD_FILE: /run/secrets/db_password`, cấp `secrets.db_password` từ file nguồn ngoài Git và mount vào đúng service.

**Đáp án:** B, vì Compose YAML chỉ chứa đường dẫn, không chứa giá trị bí mật. Tuy nhiên file nguồn và máy host vẫn cần bảo vệ, và đổi file sau khi DB đã init không tự đổi password trong database.

### Câu 4 — Build secret hay runtime secret?

Pipeline cần token để tải package private **khi build**, còn API cần khóa truy cập dịch vụ ngoài **khi chạy**.

**Đáp án:** Token dependency dùng `build.secrets` và Dockerfile BuildKit `RUN --mount=type=secret`; token runtime dùng `services.api.secrets`. Không dùng `ARG`/`ENV` để truyền secret thật vào image.

### Câu 5 — Quyền và UID

Service Linux chạy với UID 1000 không đọc được file secret nguồn được bảo vệ trên host. Nhóm thêm `uid: "1000"` và `mode: 0400` vào `services.api.secrets` nhưng lỗi vẫn còn.

**Đáp án:** Với Docker Compose local sử dụng **file-backed secret**, các trường này không nhất thiết được áp dụng; tài liệu Docker hiện hành nêu chúng bị bỏ qua trong cơ chế file source đó. Cần kiểm tra quyền nguồn/daemon, khả năng đọc thực tế và chọn cơ chế cấp secret phù hợp với runtime, không mở quyền toàn hệ thống một cách tùy tiện.

### Câu 6 — Quản lý rotation

Một PostgreSQL service đã chạy lâu với named volume. Bạn thay nội dung `./secrets/db-password.txt` và `docker compose up -d --force-recreate db`; client vẫn không login được bằng password mới.

**Đáp án:** Việc mount secret mới không tự đổi password SQL đã lưu trong database khi volume đã khởi tạo. Cần quy trình rotation ở cả database và các client, có kiểm thử và rollback phù hợp.

### Câu 7 — Thiết kế lab kiểm tra bí mật không bị lộ

Bạn cần chứng minh service `reader` có secret, `outsider` không có. Có nên in toàn bộ file và chụp output?

**Đáp án:** Không. Dùng `test -r` hoặc `test -f` trong `reader`, `test -e` kỳ vọng false trong `outsider`, in **thông báo trạng thái** mà không in giá trị. Với ứng dụng thật, bổ sung kiểm tra chức năng có kiểm soát và không ghi credential ra logs.

### Checklist hoàn thành

- Tôi biết khai báo **top-level `secrets`** và cấp **`services.<service>.secrets`** riêng cho service cần quyền.
- Tôi hiểu file bên trong Linux container thường ở `/run/secrets/<name>`, còn nội dung được lấy từ nguồn file an toàn ngoài YAML.
- Tôi không nhầm `*_FILE` với một biến môi trường chứa password; ứng dụng phải hỗ trợ hoặc tự đọc file.
- Tôi biết sự khác nhau giữa **secrets**, **configs**, `environment`, **build secrets**, **registry credentials** và **named volumes**.
- Tôi biết local Compose file-backed secrets không tự bảo đảm mã hóa at-rest hoặc quyền file đúng trên mọi runtime.
- Tôi có thể kiểm tra secret mount, phạm vi cấp quyền và chức năng mà **không in giá trị bí mật**.
- Tôi biết secret rotation có thể yêu cầu recreate, reload ứng dụng và thay credential ở dịch vụ đích; không xóa volume dữ liệu để đổi password.
- Tôi không commit secret nguồn, không đưa file vào build context, không để token trong logs và biết cách thu hồi nếu bị lộ.

## Tài liệu tham khảo

- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — cách cấp runtime secret theo service, mount file và quy ước `*_FILE`.
- [Docker Docs — Compose Secrets](https://docs.docker.com/reference/compose-file/secrets/) — top-level `secrets`, `file`, `environment` và `external`.
- [Docker Docs — Container specification / secrets](https://docs.docker.com/reference/compose-file/container-spec/) — service secret grant, `target`, `uid`, `gid`, `mode` và giới hạn file source trong Docker Compose local.
- [Docker Docs — Compose Configs](https://docs.docker.com/reference/compose-file/configs/) — file cấu hình không nhạy cảm và cơ chế cấp cho service.
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/#secrets) — `build.secrets`.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mount cho bước build, không lưu credential trong image.
- [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/) — credential để Docker pull/push image private, khác với runtime secret.
- [Docker Docs — PostgreSQL official image](https://hub.docker.com/_/postgres) — biến khởi tạo, `POSTGRES_PASSWORD_FILE` và lưu ý thư mục dữ liệu theo image/tag.
