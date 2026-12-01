# Kiểm tra docker compose config mà không làm lộ giá trị nhạy cảm

## 1. Bài toán: kiểm tra cấu hình mà không vô tình công bố bí mật

Một dự án Docker Compose thường chứa nhiều service và các lựa chọn được thay đổi theo môi trường: tên image, network, volume, published port, biến môi trường, địa chỉ database, đường dẫn secret và cấu hình healthcheck. Trước khi chạy `docker compose up`, người vận hành muốn biết **tệp YAML có hợp lệ không**, Compose có hiểu các trường hay không và các service phụ thuộc có được tham chiếu đúng không.

Lệnh `docker compose config` rất hữu ích để giải quyết nhu cầu đó. Tuy nhiên, **gọi lệnh không có tùy chọn rồi đưa nguyên kết quả vào terminal recording, CI log hoặc một bình luận pull request có thể làm lộ giá trị nhạy cảm**. Compose có khả năng nội suy biến môi trường và xử lý `env_file`; bản cấu hình được in ra có thể chứa giá trị cụ thể thay vì chỉ là các biểu thức placeholder ban đầu.

Ví dụ một đội có Compose file chứa:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DATABASE_PASSWORD: ${DATABASE_PASSWORD}
```

Nếu `DATABASE_PASSWORD` đã được cấp trong môi trường của CLI, lệnh in cấu hình có thể thể hiện **giá trị của biến này trong model cuối cùng**. Lúc đó log pipeline, bản paste lên chat, file đính kèm hoặc screenshot đều có thể trở thành nơi lưu trữ thông tin nhạy cảm.

Chủ đề thuộc chương **Cấu hình Compose** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, nơi người học nắm Docker Engine, image, container, network, volume, Dockerfile, BuildKit, Compose và vận hành có kiểm soát bảo mật/tài nguyên.

Sau bài học, bạn có thể:

1. Giải thích `docker compose config` làm gì và khác `docker compose up` ở đâu.
2. Sử dụng **`docker compose config --quiet`** (hoặc `-q`) để kiểm tra cấu hình bằng **exit code** thay vì in toàn bộ model.
3. Nhận diện những đường rò rỉ phổ biến từ `environment`, `env_file`, nội suy `${VARIABLE}`, giá trị ghi trực tiếp và output CI.
4. Phân biệt các lựa chọn `--environment`, `--variables`, `--no-interpolate`, `--no-env-resolution`, `--format json` và lý do chúng **không phải công cụ che bí mật tổng quát**.
5. Thiết kế Compose file dùng **file-backed secrets** hoặc secret manager thay vì nhúng password vào runtime environment khi ứng dụng hỗ trợ.
6. Viết bước CI chỉ công bố **PASS/FAIL**, không lưu bản cấu hình đầy đủ vào log hoặc artifact.
7. Kiểm tra cấu hình nhiều file, profiles và nguồn biến mà không làm sai môi trường triển khai.
8. Khắc phục lỗi cấu hình trong môi trường được phép với **giá trị giả**, sau đó đánh giá ảnh hưởng nếu bí mật thật đã bị ghi log.

## 2. `docker compose config` thực hiện công việc gì?

### 2.1 Compose đọc và xây model ứng dụng

Compose đọc một hoặc nhiều tệp cấu hình như `compose.yaml`, xử lý cú pháp và các quy tắc Compose được hỗ trợ, thực hiện nội suy biến môi trường, hợp nhất tệp khi có `-f`, xử lý các giá trị đường dẫn/`env_file` theo tùy chọn, rồi tạo mô hình cấu hình để công cụ có thể sử dụng.

```mermaid
flowchart TD
    FILE["compose.yaml và override files"] --> PARSE["Compose CLI: đọc YAML và kiểm tra"]
    ENV["Shell env / .env / --env-file theo quy tắc áp dụng"] --> INTERP["Nội suy và giải quyết giá trị"]
    PARSE --> INTERP
    INTERP --> MODEL["Mô hình Compose đã xử lý"]
    MODEL --> Q{"Chế độ output?"}
    Q -->|"config mặc định"| PRINT["In model ra stdout: có thể có giá trị nhạy cảm"]
    Q -->|"config --quiet"| STATUS["Chỉ trả trạng thái kiểm tra, không in model khi thành công"]
    PRINT --> RISK["Terminal / CI logs / artifact có thể lưu dữ liệu"]
```

Việc **in mô hình đã xử lý** là một tính năng hữu ích khi debug. Nhưng tính năng đó có thể trở thành rủi ro bảo mật nếu có secret trong môi trường hoặc file Compose.

### 2.2 Hai mục tiêu phải tách biệt

| Mục tiêu | Lệnh/chiến lược phù hợp | Có nên chạy với secret production trong log công khai? |
| --- | --- | --- |
| Kiểm tra cấu hình có hợp lệ không | `docker compose config --quiet` | Ưu tiên không cấp secret production; chỉ xử lý trạng thái kiểm tra |
| Xem cấu trúc service được khai báo | `docker compose config --services` | Chỉ dùng khi tên service/topology không nhạy cảm |
| Xem cấu hình cuối đầy đủ để debug | `docker compose config` | **Không** dùng trên kênh/log không được bảo vệ nếu có giá trị nhạy cảm |
| Kiểm tra thông tin nội suy Compose đang dùng | `docker compose config --environment` | **Không** in ra CI/public logs khi có thông tin nhạy cảm |
| Xuất JSON/YAML cho hệ thống khác | `docker compose config --format json` hoặc output mặc định | Phải coi output như một tài liệu nhạy cảm |
| Kiểm tra ứng dụng thật có khởi động/ready không | `docker compose up` cùng smoke tests/healthcheck | Không thể được chứng minh chỉ bằng `config` |

**Quy tắc mặc định:** khi mục tiêu là *validate*, dùng `--quiet` và xem **exit code**. Chỉ xem cấu hình đã nội suy trong môi trường có quyền phù hợp, với dữ liệu giả hoặc cơ chế xem an toàn được thiết kế riêng.

### 2.3 `config` không đồng nghĩa `up`

`docker compose config` chủ yếu xử lý/kiểm tra **mô hình khai báo**. Theo đường chạy kiểm tra thông thường, nó không tạo container và không chứng minh image có thể pull, port chưa bị chiếm, secret file có thể mount trên mọi backend hay database đã sẵn sàng.

Ví dụ:

```bash
docker compose config --quiet
docker compose up -d
```

Hai lệnh có mục đích khác nhau. Lệnh đầu có thể trả mã thành công trong khi lệnh sau lỗi vì registry authentication, dung lượng ổ đĩa, host port, Docker Engine không khả dụng hoặc service process thoát.

Không gọi `docker compose config` là “integration test của toàn bộ môi trường”. Nó là **một lớp kiểm tra tĩnh/điều kiện xử lý cấu hình**, cần bổ sung kiểm thử runtime khi triển khai.

## 3. Rủi ro lộ bí mật xảy ra ở đâu?

### 3.1 Các nguồn giá trị có thể được Compose xử lý

Một bản cấu hình có thể nhận dữ liệu từ:

- **Giá trị trực tiếp trong YAML:** ví dụ `API_TOKEN: "..."` trong `environment`; đây đã là một vấn đề quản lý source.
- **Nội suy từ shell environment:** ví dụ `API_TOKEN: ${API_TOKEN}`.
- **Tệp `.env` hoặc tệp được chỉ định bằng `--env-file`:** dùng làm nguồn giá trị nội suy theo quy tắc Compose.
- **`env_file` bên trong service:** các biến được nạp làm environment của container; khi Compose resolve model, chúng có thể xuất hiện với giá trị cụ thể.
- **Các override Compose files:** có thể thay đổi môi trường, thêm port và cấu hình nhạy cảm.
- **Secrets/configs:** tệp được mount hoặc tham chiếu; bản model có thể chứa **đường dẫn hoặc metadata** nhạy cảm dù thường không cần in nội dung file secret.
- **Đường dẫn host, hostname, registry và labels:** có thể bộc lộ thông tin nội bộ về topology, account hoặc tenant dù không phải password.

Cần đánh giá cả **bí mật truy cập** (password, token, private key) và **thông tin nội bộ** (hostname, registry nội bộ, đường dẫn tài khoản, project ID). Một bản cấu hình không chứa password rõ ràng chưa chắc phù hợp để đưa ra nơi công khai.

### 3.2 Bốn con đường rò rỉ thường gặp

```mermaid
flowchart TB
    SEC["Secret trong môi trường/Compose source"] --> OUTPUT["docker compose config in toàn bộ model"]
    OUTPUT --> LOG["CI job logs"]
    OUTPUT --> ART["Artifact config.yaml hoặc config.json"]
    OUTPUT --> COPY["Paste vào issue/chat/PR"]
    OUTPUT --> HIST["Shell recording / terminal capture"]
    SEC --> ENVOUT["--environment hoặc lệnh in env"]
    ENVOUT --> LOG
```

Một số hệ thống CI có cơ chế **masking** những secret đã đăng ký, nhưng không nên coi masking là ranh giới bảo mật đầy đủ. Giá trị có thể bị biến đổi qua quoting/encoding, tách dòng, serialize, cắt ngắn hoặc ghi vào artifact khác mà cơ chế che không nhận diện.

### 3.3 Ví dụ không nên làm

Các lệnh sau có thể có ích trong một phiên debug **được cấp quyền** nhưng **không an toàn như mặc định của pipeline chứa credentials thật**:

```bash
# Không khuyến nghị trên log CI hoặc kênh chia sẻ công khai:
docker compose config
docker compose config --format json
docker compose config --environment
docker compose config > resolved-compose.yaml
docker compose config | tee compose-debug.log
```

Đặc biệt, `> resolved-compose.yaml` tạo một **bản sao cấu hình đã được xử lý**. Nếu môi trường có credentials, file này có thể lưu credentials trên disk, bị commit nhầm hoặc được upload như CI artifact.

Không đưa output thô vào ticket hay câu trả lời hỗ trợ khi chưa rà soát và loại dữ liệu nhạy cảm bằng quy trình đáng tin cậy.

### 3.4 Thông tin môi trường khác cũng có thể nhạy cảm

Không chỉ `DATABASE_PASSWORD`. Những giá trị như:

```text
AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY
GITHUB_TOKEN
REGISTRY_PASSWORD
JWT_SIGNING_KEY
PRIVATE_KEY
CLIENT_SECRET
DATABASE_URL
OTEL_EXPORTER_OTLP_HEADERS
```

là **ví dụ tên biến** có khả năng mang secret. Kết nối database dạng URL có thể chứa username/password ở bên trong chuỗi. Không chỉ che các key kết thúc bằng `_PASSWORD`; thông tin nhạy cảm có thể nằm trong bất kỳ trường string nào.

## 4. Cách kiểm tra ưu tiên: `docker compose config --quiet`

### 4.1 Cú pháp

Trong thư mục có Compose file hợp lệ:

```bash
docker compose config --quiet
```

Hoặc:

```bash
docker compose config -q
```

Ý nghĩa cơ bản của `--quiet`/`-q`: **chỉ xác minh cấu hình, không in model cấu hình ra stdout** khi kiểm tra thành công. Kết quả quan trọng là **exit code**:

- **0:** lệnh kiểm tra hoàn tất thành công theo ngữ nghĩa Compose CLI đang chạy.
- **Khác 0:** cấu hình có vấn đề hoặc công cụ không thể xử lý mô hình do một nguyên nhân liên quan đầu vào/môi trường.

Lệnh thành công **không chứng minh giá trị bí mật đúng**, image đáng tin hoặc service ready.

### 4.2 Không tuyệt đối hóa “quiet nghĩa là không thể lộ”

`--quiet` là cách giảm rủi ro **in cấu hình thành công**, nhưng **lỗi, cảnh báo hoặc chẩn đoán trên stderr** vẫn có thể chứa thông tin từ input, đường dẫn hoặc message do người viết cấu hình cung cấp. Có thể có phiên bản CLI/plugin ghi thông báo bổ sung.

Vì vậy, khi xử lý secret thật:

1. Ưu tiên **không đưa secret production vào quá trình lint/validate không cần thiết**.
2. Không bật `set -x` (shell tracing) hoặc `docker --debug` một cách tùy tiện.
3. Kiểm soát nơi stdout/stderr được lưu và ai có quyền xem.
4. Nếu cần thông tin lỗi chi tiết, tái hiện với **fixture giả**, không gửi raw logs của production cho người không có quyền.
5. Chỉ đưa **trạng thái PASS/FAIL** vào các kênh CI/PR không tin cậy.

### 4.3 Kiểm tra bằng shell và exit code

Trong POSIX shell:

```bash
if docker compose -f compose.yaml config --quiet >/dev/null 2>&1; then
  printf 'Compose configuration: PASS\n'
else
  printf 'Compose configuration: FAIL\n' >&2
  exit 1
fi
```

Điểm quan trọng:

- `>/dev/null 2>&1` không ghi kết quả/diagnostics vào log thông thường.
- `if ...; then` sử dụng exit code thay vì parse text output.
- Chỉ có thông báo PASS/FAIL do script tự tạo.
- Trong đường chạy này, **không bật shell xtrace** vì xtrace có thể in các câu lệnh khác chứa giá trị nhạy cảm.
- Nếu kiểm tra thất bại, một môi trường **debug được cấp quyền** cần thu và xem lỗi riêng với dữ liệu giả hoặc kiểm soát access.

Việc chặn mọi diagnostic làm CI ít thông tin hơn; đây là **đánh đổi có chủ đích** khi log không được phép chứa secret. Không dùng cách này như giải pháp thay thế cho việc thiết kế quản trị bí mật.

### 4.4 PowerShell có cú pháp khác POSIX shell

Trên PowerShell (ví dụ Windows PowerShell 5.1), không dùng nguyên `2>&1` và dấu `; then` của Bash. Một ví dụ tối thiểu:

```powershell
docker compose -f compose.yaml config --quiet *> $null
if ($LASTEXITCODE -eq 0) {
    Write-Output "Compose configuration: PASS"
} else {
    Write-Error "Compose configuration: FAIL"
    exit 1
}
```

`*> $null` chuyển các luồng output theo cơ chế PowerShell trong môi trường hỗ trợ. Các dòng trên không in cấu hình đã xử lý, nhưng pipeline vẫn cần kiểm tra cách CLI/plugin trả diagnostics và cơ chế ghi log của runner thực tế. Đừng cho rằng kết quả với PowerShell 5.1 giống mọi phiên bản PowerShell hiện đại.

## 5. Các tùy chọn `config` và mức độ nhạy cảm

### 5.1 Bảng tra nhanh

| Lệnh hoặc lựa chọn | Công dụng | Mức cẩn trọng khi có secrets |
| --- | --- | --- |
| `docker compose config --quiet` | Kiểm tra mà không in cấu hình thành công | **Ưu tiên cho CI**; vẫn quản lý stderr/log và dữ liệu cấp vào |
| `docker compose config --services` | In tên services | Thường không in environment values; nhưng tên service có thể tiết lộ topology |
| `docker compose config --volumes` | In tên volumes | Tên có thể chứa thông tin nội bộ; không coi là tài liệu public |
| `docker compose config --profiles` | In profiles được mô tả | Có thể lộ tên môi trường/tính năng nội bộ |
| `docker compose config --images` | In danh sách image references | Có thể lộ registry nội bộ, repository hoặc release |
| `docker compose config --variables` | In thông tin biến dùng trong model và giá trị mặc định theo CLI hỗ trợ | Không coi là safe-by-default nếu defaults chứa dữ liệu nhạy cảm |
| `docker compose config --environment` | In môi trường dùng cho nội suy | **Rủi ro cao:** có thể chứa giá trị nhạy cảm |
| `docker compose config --format json` | Xuất model ở JSON | **Rủi ro tương tự YAML**, không phải redaction |
| `docker compose config --no-interpolate` | Không nội suy biến Compose trong phần được hỗ trợ | **Không bảo đảm** che literal values hoặc mọi nguồn environment |
| `docker compose config --no-env-resolution` | Không giải quyết nội dung service `env_file` theo khả năng CLI | **Không bảo đảm** ngăn secret từ `environment`/nội suy |
| `docker compose config --hash` | In hash model service theo cách Compose hỗ trợ | Không dùng hash như bằng chứng không tiết lộ và không có secret |
| `docker compose config` | In model chuẩn hóa đầy đủ | **Không dùng trên log công khai khi có dữ liệu nhạy cảm** |

Các tùy chọn ít phổ biến có thể phụ thuộc phiên bản Compose CLI; kiểm tra:

```bash
docker compose version
docker compose config --help
```

**Không có một flag “--redact-all-secrets” được bảo đảm trong các ví dụ này.** Cách an toàn nhất để kiểm tra hợp lệ vẫn là **không in model**, sử dụng đầu vào giả và giảm tối đa quyền truy cập.

### 5.2 Vì sao `--no-interpolate` chưa đủ?

Giả sử Compose file có:

```yaml
services:
  worker:
    image: example/worker:dev
    environment:
      # Giá trị viết thẳng trong YAML — dù không nội suy vẫn hiện khi in model.
      UNSAFE_EXAMPLE_TOKEN: "example-only-do-not-use-in-production"
```

`--no-interpolate` có thể giữ biểu thức tham chiếu biến ở dạng chưa nội suy, nhưng **giá trị ghi thẳng vẫn có mặt trong cấu hình**. Ngoài ra, các nguồn `env_file` và metadata khác còn tùy cơ chế giải quyết ở phiên bản CLI.

Do đó, đừng dùng:

```bash
# Không nên xem đây là thao tác tạo output đã được ẩn toàn bộ bí mật.
docker compose config --no-interpolate
```

như một cách xuất file chia sẻ an toàn.

### 5.3 Vì sao `--no-env-resolution` chưa đủ?

`--no-env-resolution` liên quan việc Compose giải quyết nội dung `env_file` của service trong model. Nhưng vẫn có các nguồn khác:

- Giá trị literal trong `environment`.
- Biến môi trường được dùng trong **interpolation**.
- Host path, URL/label/command chứa thông tin nhạy cảm.
- Các giá trị đã có sẵn trong tệp override.

Một flag tắt một giai đoạn xử lý không phải phép che bí mật tổng quát.

### 5.4 Khi nào có thể xem `--services`?

Nếu chỉ cần kiểm tra rằng model có `api`, `cache` và `db`, việc in danh sách service thường giảm diện tích lộ dữ liệu so với in full config:

```bash
docker compose config --services
```

Nhưng tên service hoặc image vẫn có thể bộc lộ kiến trúc nội bộ. Khi cần mức bảo vệ cao nhất trong CI, ưu tiên **`config --quiet`**, và chỉ xuất những trạng thái kiểm thử do script kiểm soát.

## 6. Nội suy biến Compose và vì sao dễ nhầm với container environment

### 6.1 `.env` không đồng nghĩa mọi container đều nhận mọi biến

Cần phân biệt:

- **Interpolation input:** giá trị trong shell environment, tệp `.env`, `--env-file` và các nguồn Compose hỗ trợ được dùng để thay biểu thức như `${APP_MODE:-dev}` trong model.
- **Container environment:** các biến được khai báo qua `environment` hoặc `env_file` trên service và thực sự được truyền cho tiến trình trong container.
- **Secrets:** file/secret data được mount hoặc cấp qua cơ chế phù hợp, tránh đưa password vào environment khi ứng dụng có cách đọc file secret.

Một biến ở `.env` có thể chỉ dùng để xây giá trị publish port, build arg hoặc path. Nó **không tự động được đưa vào tất cả container** nếu không được service tham chiếu qua cơ chế hỗ trợ.

### 6.2 Dùng default không nhạy cảm

Ví dụ phù hợp:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${HTTP_PORT:-18080}:80"
```

Ở đây `HTTP_PORT` chỉ là cổng phục vụ lab; giá trị mặc định `18080` không phải secret. Có thể kiểm tra hợp lệ bằng:

```bash
docker compose config --quiet
```

Khi validation không cần production secrets, nên **chỉ cấp dữ liệu giả và không nhạy cảm**.

### 6.3 Mẫu nguy hiểm: nội suy password thành container environment

```yaml
services:
  api:
    image: example/api:dev
    environment:
      DATABASE_URL: ${DATABASE_URL}
      API_KEY: ${API_KEY}
```

Nếu môi trường chứa các giá trị thật, `docker compose config` không có `--quiet` có thể in chúng trong cấu hình đã xử lý. Ngoài ra, bản thân environment của container còn có những bề mặt quan sát riêng, chẳng hạn lệnh inspect và công cụ debug được cấp quyền.

**Không kết luận rằng chỉ cần chạy config -q thì cách cấu hình secret qua environment đã trở nên an toàn.** `-q` giải quyết **bề mặt output của lệnh kiểm tra**, không thay thiết kế secret runtime.

### 6.4 Service `env_file` cũng cần bảo vệ

Ví dụ:

```yaml
services:
  worker:
    image: example/worker:dev
    env_file:
      - ./config/worker.env
```

`./config/worker.env` được dùng để cấp biến cho container. Trong các chế độ/phiên bản Compose mặc định, kết quả `docker compose config` có thể thể hiện những giá trị đã resolve. Nếu file này chứa credential thì việc đưa output ra log vẫn là rủi ro.

Đừng nhầm `env_file` ở **service** với tùy chọn CLI `--env-file` dùng làm nguồn nội suy. Hai cơ chế có mục đích khác nhau dù tên rất giống nhau.

### 6.5 Thứ tự ưu tiên và nhiều file

Nguồn biến, thư mục làm việc, project directory và thứ tự file có thể làm giá trị cuối khác dự kiến. Một trường hợp thường gặp: shell environment đang đặt một biến từ CI, nên nội suy khác với tệp `.env` của developer.

Với nhiều file, Compose thường thực hiện nội suy theo quy tắc áp dụng cho từng file trước khi hợp nhất; vì vậy đừng dựa vào việc một override về sau sẽ “che” mọi literal hay nguồn secret trước đó trong quá trình xử lý.

Để xác minh đúng cấu hình dự kiến, hãy dùng **cùng danh sách file và nguồn biến không nhạy cảm** như bước triển khai, nhưng không phải chèn secret production vào job validate không tin cậy.

## 7. Secrets theo file: giảm lý do nhúng password trong Compose YAML

### 7.1 File-backed secret và mô hình `*_FILE`

Nhiều image chính thức hỗ trợ biến môi trường có hậu tố `_FILE` để đọc credential từ file được mount. Ví dụ PostgreSQL có thể đọc password khởi tạo từ `POSTGRES_PASSWORD_FILE`.

```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Trong mô hình này:

- `POSTGRES_PASSWORD_FILE` chứa **đường dẫn** tới file secret, không phải bản thân password.
- Docker Compose local có thể mount nội dung file vào container ở `/run/secrets/db_password` theo cơ chế được hỗ trợ.
- Output `config` có thể thể hiện **đường dẫn file** và tên secret; không vì vậy mà được phép in toàn bộ model ở nơi công khai.
- File `./secrets/db_password.txt` vẫn cần bảo vệ ở **filesystem host**, backup, quyền CI và source control.
- Trên các nền tảng khác nhau, cách bảo đảm mode/UID/GID của file-backed secret có giới hạn riêng. Không coi Compose local là kho secret mã hóa hoặc KMS.

### 7.2 Không phải image nào cũng có `*_FILE`

Hậu tố `_FILE` **không phải tính năng chung tự động áp dụng cho mọi ứng dụng**. Nó chỉ hoạt động nếu entrypoint/ứng dụng hỗ trợ đọc file theo tên biến đó.

Nếu image không hỗ trợ, cần:

- Dùng chức năng đọc file secret trong code ứng dụng.
- Tích hợp secret manager và runtime identity phù hợp.
- Dùng một cơ chế đưa secret vào process đã được review, tránh ghi ra logs.
- Không tự viết wrapper `cat secret` rồi `echo`/print ra stdout.

Đưa password vào một file mount có thể giúp tránh một số bề mặt lộ qua environment, nhưng **không xóa mọi rủi ro**. Ai có quyền đọc file trong container/host hoặc điều khiển Docker Engine vẫn cần được kiểm soát.

### 7.3 Tổ chức quyền truy cập secret

Tối thiểu:

- Không commit secret files vào Git.
- Thêm rule ignore thích hợp cho `secrets/`, `.env` chứa secret và file output debug.
- Dùng quyền filesystem phù hợp; trên POSIX có thể dùng `chmod 600` cho file riêng, nhưng còn phụ thuộc user thực thi.
- CI dùng credential ngắn hạn theo scope tối thiểu khi có thể.
- Không tạo bản sao secret trong build context, image layer hoặc Compose config artifact.
- Có quy trình rotation, revocation và incident response.
- Phân tách production secrets khỏi job validate PR không đáng tin.

## 8. Thực hành A — Xây Compose file có secret giả và kiểm tra bằng `--quiet`

**Mục tiêu:** tạo một Compose file **có đường dẫn secret**, chạy validation không in model, kiểm tra exit code và nhận diện sự khác nhau giữa cấu hình nhạy cảm với dữ liệu giả phục vụ lab.

Bài lab chỉ yêu cầu **Docker Compose CLI** và shell để validate; **không cần chạy PostgreSQL container**. Không dùng mật khẩu/registry/token thật.

### 8.1 Cấu trúc thư mục

```text
config-safe-lab-010/
├── compose.yaml
├── .env.example
├── .gitignore
└── secrets/
    └── db_password.txt
```

Các tệp dưới `secrets/` chỉ dành cho lab và phải được loại khỏi source control. Nếu thực hành trên Windows/PowerShell, các bước tạo file/quyền cần chuyển sang cú pháp native tương ứng.

### 8.2 Tạo Compose file

Tạo `compose.yaml`:

```yaml
name: config-safe-lab-010

services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend

  inspector:
    image: busybox:1.36
    command: ["sh", "-c", "echo config-validation-demo; sleep 300"]
    environment:
      APP_MODE: ${APP_MODE:-development}
    depends_on:
      db:
        condition: service_started
    networks:
      - backend

networks:
  backend:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Vì mục tiêu là **kiểm tra cấu hình**, không chạy `docker compose up` trong bài lab. Nếu tự quyết định chạy stack, PostgreSQL sẽ khởi tạo database và tạo named volume; khi cleanup cần tránh `down --volumes` nếu còn dữ liệu cần giữ. Image/version và cấu hình này là ví dụ học tập, không phải hardening production hoàn chỉnh.

### 8.3 Tạo một secret giả để thử nghiệm

Trong thư mục lab với POSIX shell:

```bash
mkdir -p secrets
printf '%s\n' 'fixture-only-not-a-real-password' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Chuỗi `fixture-only-not-a-real-password` chỉ là **dữ liệu giả, không dùng cho production**. Tuyệt đối không paste một token/password thật để “thử cho giống”.

Tạo `.env.example` chỉ chứa giá trị không nhạy cảm:

```dotenv
APP_MODE=development
```

Tạo `.gitignore`:

```gitignore
secrets/
.env
.env.*
!.env.example
resolved-compose.yaml
resolved-compose.json
compose-debug.log
```

`.gitignore` ngăn Git thêm những file chưa được track theo mẫu, **không xóa bí mật đã commit** và không ngăn mọi công cụ CI/artifact thu thập file. Không coi việc ignore là một hệ thống bảo mật hoàn chỉnh.

### 8.4 Kiểm tra không in model

```bash
docker compose version
docker compose -f compose.yaml config --quiet
```

Nếu cấu hình hợp lệ theo bản Compose hiện tại, `config --quiet` thành công và **không in bản YAML hợp nhất**. Một số warnings/errors trên stderr vẫn có thể xuất hiện theo tình huống, cần đối xử thận trọng với log.

Có thể dùng script in trạng thái:

```bash
if docker compose -f compose.yaml config -q >/dev/null 2>&1; then
  printf 'PASS: Compose model accepted\n'
else
  printf 'FAIL: Compose model rejected\n' >&2
  exit 1
fi
```

Đây là output có thể công bố trong môi trường học tập vì nó **không chứa giá trị đã nội suy**. Nếu muốn biết nguyên nhân fail, xem phần troubleshooting và dùng dữ liệu giả trong một môi trường debug được kiểm soát.

### 8.5 Kiểm tra tên service ở phạm vi ít nhạy cảm

Trên lab không có thông tin nội bộ cần bảo vệ:

```bash
docker compose -f compose.yaml config --services
```

Dự kiến hiển thị hai service `db` và `inspector`. Đây là thao tác có **phạm vi output nhỏ hơn** full config, nhưng tên vẫn có thể là thông tin nội bộ trên một project thật.

### 8.6 Chứng minh `config` không phải `up`

Sau `config --quiet`, chỉ cần đọc `docker compose ps -a` trong đúng project nếu muốn quan sát; không cần giả định có container vì bài lab chưa gọi `up`.

```bash
docker compose -f compose.yaml ps -a
```

Với project lab mới và chưa được chạy, kết quả thường không có containers thuộc project. Đừng vì vậy mà gọi `config` thất bại; nó vốn không chịu trách nhiệm khởi chạy dịch vụ.

## 9. Thực hành B — Quan sát rủi ro bằng giá trị giả

**Mục tiêu:** hiểu vì sao command in đầy đủ có thể làm lộ thông tin, nhưng chỉ dùng một chuỗi đánh dấu **không phải bí mật** trong môi trường cách ly. Không chạy trên máy CI chứa credential thật và không lưu output dưới dạng artifact.

### 9.1 Ví dụ YAML cố tình đưa giá trị giả vào environment

Trong **một thư mục demo riêng**, tạo `compose.yaml` tối giản:

```yaml
name: interpolation-demo-010

services:
  demo:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 300"]
    environment:
      DEMO_VALUE: ${DEMO_VALUE:-fixture-only-no-secret}
```

Dòng `DEMO_VALUE` tuyệt đối **không** chứa password thật.

### 9.2 So sánh hai loại output

Với file chỉ chứa giá trị giả, có thể quan sát:

```bash
docker compose config --quiet
docker compose config
```

Lệnh thứ nhất kiểm tra nhưng không in bản YAML hoàn chỉnh. Lệnh thứ hai hiển thị model đã xử lý, trong đó có thể thấy:

```yaml
environment:
  DEMO_VALUE: fixture-only-no-secret
```

Đây là **một trích đoạn output minh họa**, không phải lời cam kết output thật có thụt lề/thứ tự keys giống hệt ở mọi phiên bản Compose.

Hãy tưởng tượng `DEMO_VALUE` là token thật: giá trị có thể xuất hiện trong terminal scrollback, screen recording, job logs hoặc file được redirect.

### 9.3 Tránh “thử rò rỉ” bằng bí mật thật

Không cần dùng production token để chứng minh nguy cơ. Một fixture giả đủ cho thấy đường đi của dữ liệu. Nếu bí mật thật từng bị in, đừng tiếp tục paste nó để mô tả lỗi; hãy chuyển sang quy trình incident response và rotation.

## 10. Kiểm tra nhiều Compose files và môi trường mà không in cấu hình

### 10.1 Gọi đúng tập file định triển khai

Nếu project có `compose.yaml` và `compose.prod.yaml`, lệnh validate phải kiểm tra **cùng thứ tự file** dự kiến dùng lúc deploy:

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --quiet
```

Một lệnh chỉ kiểm tra `compose.yaml` có thể PASS trong khi override production làm model không hợp lệ. Ngược lại, chỉ kiểm tra override đơn lẻ cũng chưa chứng minh tập hợp cuối đúng.

### 10.2 Chọn nguồn interpolation có chủ đích

Khi có file giá trị giả cho CI, sử dụng CLI `--env-file` theo cấu hình/phiên bản hỗ trợ:

```bash
docker compose \
  --env-file .env.validation \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --quiet
```

`.env.validation` ở đây chỉ chứa **giá trị giả hoặc không nhạy cảm**. Nếu shell đang có biến cùng tên, thứ tự ưu tiên có thể làm kết quả khác mong đợi; cần kiểm tra **quy tắc precedence** của phiên bản Compose và runner.

Không tự kết luận “đã truyền `--env-file` nên mọi giá trị production bị vô hiệu hóa”. Muốn isolation thật, chạy job với môi trường được cấp quyền tối thiểu và chỉ những biến cần thiết.

### 10.3 Profiles và tập service được kích hoạt

Nếu file có services tùy chọn:

```yaml
services:
  api:
    image: example/api:dev

  debugger:
    image: busybox:1.36
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 300"]
```

Có thể kiểm tra theo profile:

```bash
docker compose --profile debug config --quiet
```

Việc model đầy đủ hay một tập service theo profile được validate như mong muốn cần xác minh theo Compose CLI, bởi quan hệ `depends_on` qua các profiles có thể tạo tổ hợp không hợp lệ. Không coi validate mặc định là bằng chứng mọi profile/override đều hợp lệ.

### 10.4 Các biến điều khiển Compose cũng có thể đổi bài kiểm tra

Biến/thiết lập như project name, Compose files, profiles, environment files và Docker context có thể ảnh hưởng tới việc chọn model hoặc nơi triển khai. Trên CI:

- Chỉ định rõ `-f` khi có nhiều file để tránh lấy nhầm.
- Chỉ định profile khi cần.
- Sử dụng giá trị giả cho interpolation có khả năng nhạy cảm.
- Giới hạn quyền file secret.
- Không vô tình mang môi trường của một bước deploy production sang bước validate PR.

Sự ổn định của lệnh kiểm tra phụ thuộc **đầu vào đã được xác định**, không chỉ một flag `--quiet`.

## 11. Mẫu CI chỉ đưa PASS/FAIL vào log

### 11.1 Một script POSIX nhỏ

Dùng trong job có Docker Compose CLI đã được cài, trong workspace chỉ chứa **test fixtures**:

```bash
#!/usr/bin/env sh

# Không bật set -x. Không in biến môi trường hay cấu hình đã nội suy.
set -u

if docker compose -f compose.yaml config --quiet >/dev/null 2>&1; then
  printf '%s\n' 'compose-validation=PASS'
else
  printf '%s\n' 'compose-validation=FAIL' >&2
  exit 1
fi
```

Script không cài đặt ứng dụng, không pull image trong đường kiểm tra cấu hình thông thường và không đưa model ra log. Môi trường có thể vẫn có những yêu cầu khác khi giải quyết paths/options; do đó hãy kiểm tra Compose CLI thật đang dùng.

**Điều kiện an toàn quan trọng nhất là nguồn dữ liệu**: job PR không đáng tin nên dùng fixture và không được cấp production credentials. Nếu secret thật không được nạp, khả năng leak từ output validation cũng giảm đáng kể.

### 11.2 Tách hai pipeline có mức tin cậy khác nhau

```mermaid
flowchart LR
    PR["Pull request / code chưa tin cậy"] --> FIX["Synthetic env + fake secret files"]
    FIX --> VALID["compose config --quiet"]
    VALID --> RESULT["Chỉ PASS/FAIL cho PR"]
    MAIN["Trusted protected branch"] --> APPROVE["Policy / environment approval"]
    APPROVE --> DEPLOY["Deploy runtime với secret manager"]
    DEPLOY --> SMOKE["Readiness / integration tests trong môi trường hạn chế"]
```

Với CI/CD:

- **Job validate PR:** không có production secrets, không có Docker daemon socket quyền cao nếu không cần, không tạo artifact chứa resolved config.
- **Job deploy:** chỉ chạy theo sự kiện/nhánh được bảo vệ, có review, credentials scope tối thiểu và bước xác minh runtime.
- **Job incident debug:** dữ liệu và logs được quản lý hạn chế, dùng sample hoặc redaction có kiểm chứng, không đưa vào PR công khai.

Không nên dùng một bước "diagnostic" tự động in toàn bộ environment để hỗ trợ một job thất bại; nhiều sự cố lộ secret bắt nguồn từ thói quen này.

### 11.3 Không dựa hoàn toàn vào CI masking

CI masking có thể không che được:

- Secret đã bị encode/transform.
- Giá trị xuất hiện thành một phần của URL.
- Giá trị bị chia nhỏ, thêm escaping hoặc thay dấu xuống dòng.
- Bí mật nằm trong artifact tải về chứ không phải log.
- Screenshot, bản sao debug hoặc file có quyền public do pipeline tạo.

Vì vậy, **không tạo output bí mật ngay từ đầu** có giá trị hơn việc dựa vào bộ lọc log của hệ thống CI.

### 11.4 Không ghi file resolved Compose trong job

Nếu một công cụ downstream cần đọc cấu hình, đừng vội:

```bash
# Mẫu không an toàn khi output có thể chứa credentials:
docker compose config > /tmp/resolved-compose.yaml
```

Hãy đánh giá xem công cụ đó có thể đọc **bản khai báo gốc + biến giả** hay chỉ cần **một tập metadata allowlist**. Nếu thật sự cần full resolved model, xử lý nó như tài liệu nhạy cảm: giữ trong môi trường được cấp quyền, không upload như artifact, giới hạn retention và xóa theo quy trình khi xong.

**Không dùng một biểu thức regex đơn giản để xóa các dòng có chữ PASSWORD rồi coi output đã được redacted.** Secret có thể ở URL, command, labels hoặc những field khác không được regex bắt.

## 12. Kiểm tra cấu hình an toàn không đồng nghĩa runtime an toàn

### 12.1 Bốn lớp kiểm tra

| Lớp | Câu hỏi | Ví dụ công cụ/quan sát |
| --- | --- | --- |
| **Compose model** | YAML/cấu trúc/biến/phụ thuộc được Compose chấp nhận không? | `docker compose config --quiet` |
| **Policy và security** | Có publish port sai, mount Docker socket, chạy root, lộ credentials không? | Review/OPA/linters được phê duyệt, quét secret source |
| **Container runtime** | Image có pull/build/run được, volume/path/port có hợp lệ không? | Deploy trong lab, `docker compose ps`, Engine logs |
| **Application behavior** | API/database có ready và xử lý đúng không? | Smoke tests, DB query, health/readiness, integration tests |

Một cấu hình có `ports: ["0.0.0.0:5432:5432"]` có thể **hợp lệ về cú pháp** nhưng không đáp ứng chính sách bảo mật của tổ chức. Một service có image từ registry chưa được tin cậy cũng có thể PASS `config -q`.

### 12.2 `--quiet` không che secret ở runtime

Nếu YAML vẫn khai báo:

```yaml
environment:
  API_TOKEN: ${API_TOKEN}
```

thì dù lệnh `config --quiet` không in token, giá trị đó vẫn có thể được cấp làm environment khi container được tạo. Các công cụ giám sát, inspect hoặc những tiến trình có quyền phù hợp có thể quan sát environment theo mô hình bảo mật hệ thống.

Vì vậy cần giải quyết **hai vấn đề độc lập**:

- **Giảm bề mặt lộ trong bước kiểm tra:** dùng `config --quiet`.
- **Thiết kế quản trị secret runtime:** file-backed secrets, secret manager, runtime identity, phân quyền và audit.

### 12.3 Bản thân `compose.yaml` là một phần của supply chain

Nội dung Compose có thể sửa network, volumes, image source, secret mounts và command; một pull request chưa tin cậy có thể thay đổi nơi dữ liệu được gửi đi khi stack được chạy.

Validate cấu hình **không đủ để cho phép chạy** untrusted Compose file cùng credentials hoặc Docker socket quyền cao. CI phải kiểm soát ai được phép thay đổi deployment manifests, image digest, secrets và môi trường chạy.

## 13. Cách debug lỗi khi đã tắt output đầy đủ

### 13.1 Một quy trình theo lớp

Khi `config --quiet` thất bại:

1. Xác minh file được chọn có đúng không: `compose.yaml` hay một file override khác.
2. Kiểm tra phiên bản CLI: `docker compose version`.
3. Xem phần YAML liên quan **trong bản source không chứa secret** và xác nhận indentation/schema.
4. Kiểm tra đường dẫn file tĩnh, tệp `env_file` và secret file giả có tồn tại không.
5. Xác nhận biến bắt buộc đã được cung cấp **bằng fixture giả**, không phải password production.
6. Tái hiện trên môi trường debug được cấp quyền, nơi có thể xem diagnostics không lọt vào CI/public log.
7. Sửa lỗi, chạy lại `config --quiet` với cùng các flag/overrides dự kiến.
8. Chỉ khi cấu hình hợp lệ mới sang lớp policy, build/pull và runtime test.

### 13.2 Tái hiện lỗi bằng giá trị giả

Giả sử YAML yêu cầu:

```yaml
services:
  api:
    image: example/api:dev
    environment:
      DATABASE_HOST: ${DATABASE_HOST:?Required DATABASE_HOST}
```

Nếu biến chưa được cung cấp, Compose có thể báo lỗi interpolation. Có thể cung cấp **một hostname giả phù hợp cú pháp** để kiểm tra tiếp:

```bash
# Chỉ dùng placeholder không nhạy cảm cho môi trường kiểm tra.
DATABASE_HOST=db.example.invalid docker compose config --quiet
```

Đây là cú pháp POSIX shell; PowerShell cần dùng `$env:DATABASE_HOST` hoặc cách cấu hình environment phù hợp. Domain `example.invalid` chỉ là placeholder không dùng kết nối thật.

Thông báo custom error trong biểu thức interpolation cũng có thể xuất hiện ở stderr; **đừng nhúng password, token hoặc dữ liệu cá nhân vào nội dung lỗi**.

### 13.3 Khi nào được chạy full `config`?

Chỉ khi:

- Đã xác minh dữ liệu dùng là **dữ liệu giả/không nhạy cảm**; hoặc
- Đang ở môi trường debug được ủy quyền, nơi stdout/stderr, terminal recording, history và artifacts được kiểm soát phù hợp.

Dù đã ở môi trường được phép, cần giới hạn việc chụp màn hình và chia sẻ output. Nếu phải chuyển thông tin cho một người không có quyền xem secret, hãy **tự tạo một bản báo cáo allowlist** gồm service names, kết quả PASS/FAIL và lỗi cấu hình đã được viết lại, không đưa raw resolved config.

## 14. Những tình huống thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý an toàn |
| --- | --- | --- |
| Lệnh `config` in password vào CI | Dùng output mặc định với environment chứa secret | Chuyển sang `--quiet`, tách secret khỏi job validate và xử lý lộ credential |
| `config --quiet` vẫn in cảnh báo | stderr/diagnostic của Compose không bị xem như config model | Hạn chế log, dùng output redirection khi phù hợp; review ở môi trường riêng |
| `config -q` PASS nhưng `up` lỗi | Runtime/network/image/port/volume không được kiểm thử bởi config | Xem runtime logs/Engine trong môi trường được phép |
| Dùng `--no-interpolate` nhưng vẫn có token trong output | Token literal hoặc nguồn khác ngoài interpolation | Đừng dùng full output; xóa secret khỏi source và chọn quản trị secrets |
| Dùng `--no-env-resolution` nhưng password vẫn lộ | Mật khẩu ở `environment` hoặc nguồn nội suy khác | Không coi flag là redaction; dùng `config --quiet` |
| `--environment` làm lộ secret | In giá trị interpolation environment | Không gọi trên CI/public log khi có credentials |
| Dùng JSON tưởng ít nhạy cảm hơn YAML | JSON chỉ đổi định dạng output | Không export full resolved model |
| `.env` không được gửi vào container như kỳ vọng | Nhầm interpolation input và container environment | Kiểm tra `environment`/`env_file` bằng fixture, không log secret |
| Giá trị Compose khác trên laptop và CI | Shell env precedence, `--env-file`, working dir, override files | Cố định đầu vào, dùng validation fixtures và kiểm tra version |
| Một file riêng PASS nhưng tổ hợp FAIL | Override phá schema/quan hệ service | Validate đúng chuỗi `-f` theo thứ tự triển khai |
| Profile debug không bật thì thiếu dependency | Profile/dependency graph thay đổi | Validate từng profile/tổ hợp thực tế |
| Biến cần thiết chưa đặt | Interpolation yêu cầu `:?` hoặc `?` | Cấp fake value trong CI, secret thật chỉ ở deploy job |
| `config --services` lộ tên service nội bộ | Topology cũng là thông tin nhạy cảm | Chỉ công bố nếu policy cho phép; dùng PASS/FAIL nếu cần |
| Secret file path không tồn tại | Chưa tạo fixture hoặc chạy từ directory sai | Tạo file giả trong CI và xác nhận đường dẫn |
| File secret đã commit dù có .gitignore | Ignore không loại file đã được track | Gỡ khỏi lịch sử theo quy trình, rotate và audit secret |
| Secret lộ trong log đã xóa nhưng vẫn còn bản sao | CI artifacts, backups, caches hoặc notification | Incident response, revoke/rotate, kiểm soát các bản sao |
| CI báo PASS nhưng service dùng password trống | Config model hợp lệ không xác minh mật khẩu đúng | Policy kiểm tra presence bằng fixture; runtime test bằng secret được cấp an toàn |
| Đã che dòng `PASSWORD` nhưng URL vẫn lộ | Regex quá hẹp | Đừng redaction thô; chỉ xuất allowlisted fields |
| `docker inspect` in environment sau deploy | Secret được đưa vào environment runtime | Dùng file/secret manager, giới hạn quyền Docker Engine |
| Docker context là host remote | Lệnh config không giống bước chạy runtime, path/mount khác | Xác minh Docker context và host backend trước deploy |

### 14.1 Một checklist điều tra tối thiểu

Khi có cảnh báo “secret xuất hiện trong CI log”, đừng bắt đầu bằng việc xóa log rồi cho rằng đã xử lý xong. Cần xác định:

- Bí mật nào bị lộ, giá trị còn hiệu lực không và quyền truy cập của nó.
- Log/artifact/screenshot/bản sao nào chứa secret.
- Những ai hoặc hệ thống nào có thể đã xem/tải nội dung.
- Khả năng rotate/revoke và phạm vi ảnh hưởng lên registry, database, cloud resources.
- Nguyên nhân gây lộ: full `config`, `--environment`, debug mode, shell tracing hay một công cụ khác.
- Sửa pipeline để **không tạo output đó nữa**, kết hợp kiểm soát access và retention.

## 15. Nếu đã lộ bí mật: phản ứng đúng cách

### 15.1 Xem bí mật như đã bị tiết lộ

Một password hay token từng xuất hiện trong log công khai hoặc accessible artifact nên được xem là **có nguy cơ đã bị truy cập**, kể cả khi log đã bị xóa sau đó.

Quy trình cơ bản:

1. **Ngăn phát tán tiếp:** dừng bước pipeline còn in secret, hạn chế quyền xem log/artifact.
2. **Thu thập phạm vi:** xác định token/account/service, thời điểm và đường dẫn lưu trữ bị ảnh hưởng mà không paste lại giá trị thật.
3. **Revoke hoặc rotate** credential theo runbook và mức ưu tiên phù hợp.
4. **Kiểm tra audit logs** để phát hiện truy cập bất thường; bảo toàn bằng chứng theo chính sách.
5. **Xử lý bản sao** trong CI artifacts, backups, comments, chats và dashboards theo khả năng quản trị và retention.
6. **Sửa nguyên nhân gốc:** dùng `config --quiet`, fake fixtures, file-backed secrets hoặc secret manager, quyền tối thiểu và pipeline tách biệt.
7. **Xác minh hệ thống vẫn hoạt động** sau khi đổi credential và cập nhật cấu hình.
8. **Ghi incident report** về nguyên nhân, tác động, biện pháp giảm thiểu và bài học.

Chỉ xóa thông báo trong log **không đủ** khi credential còn hiệu lực hoặc đã được sao chép.

### 15.2 Không in lại secret để chứng minh đã che

Khi kiểm tra bản sửa, dùng một **giá trị giả có thể nhận diện** ở môi trường tách biệt. Không chèn lại secret thật vào test, comment, console hoặc issue để so sánh output.

Nếu cần kiểm tra redaction của một hệ thống logging khác, dùng fixture giả có cùng đặc tính định dạng (ví dụ token có dấu gạch, dấu bằng hoặc nhiều dòng) nhưng không có quyền truy cập tài nguyên thật.

## 16. Bảo mật liên quan: không chỉ tránh output config

### 16.1 Quyền Docker Engine rất nhạy cảm

Người dùng có quyền điều khiển Docker Engine thường có khả năng thao tác mạnh đối với container, mounts và environment. Việc giữ `config` không in secret **không ngăn** một tài khoản có quyền quản trị Engine truy cập dữ liệu runtime hoặc tạo container mới với mounts nhạy cảm.

Do đó:

- Không cấp Docker socket/daemon API cho job kiểm tra PR khi không cần.
- Không chạy container `--privileged` để sửa một lỗi Compose interpolation.
- Tách quyền quản lý Compose/config khỏi quyền deploy production khi có thể.
- Áp dụng secret manager, credential scope và audit đối với nơi chạy runtime.

### 16.2 Thông tin bảo mật có thể nằm ngoài environment

Một Compose model có thể chứa:

- Private registry references và internal domain.
- Host mounts tới file nhạy cảm.
- HTTP credentials nằm trong URL.
- Labels có account/project IDs.
- Command/entrypoint truyền argument nhạy cảm.
- Custom DNS, network names hoặc internal IP.
- Build args đã bị cấu hình sai để mang secret.

Vì vậy **chọn output an toàn theo allowlist**, không chỉ dựa vào regex tìm chữ PASSWORD.

### 16.3 Xử lý thông tin trong quá trình build

Dockerfile/BuildKit và Compose `build:` có thể sử dụng build args, context và secret mounts. `docker compose config --quiet` **không phát hiện tất cả các rò rỉ bên trong Dockerfile hoặc image layers**. Nếu cần secret khi build, ưu tiên cơ chế build secrets được hỗ trợ, không đưa vào `ARG`/`ENV` làm dữ liệu bền vững trong image.

Một pipeline an toàn cần tách **kiểm tra model Compose**, **kiểm tra Dockerfile/build**, **quét image** và **kiểm thử runtime**.

### 16.4 Chính sách repository và review

Các thay đổi như mở published port database, thêm privileged mount, đổi registry image hoặc thêm `env_file` chứa credentials cần được review. Trong PR:

- Validate với fake environment.
- Scan các file để phát hiện secret vô tình commit.
- Kiểm tra Dockerfile/build context không chứa credential.
- Đánh giá quyền của CI job và event triggering.
- Yêu cầu approval trước khi deploy ở môi trường có secret.

## 17. Checklist áp dụng trong nhóm

### Trước khi viết cấu hình

- [ ] Không hardcode password/token/private key trong `compose.yaml` hoặc override file.
- [ ] Đã phân biệt `.env` dùng nội suy và `env_file` dùng cho container environment.
- [ ] Khi có thể, ứng dụng đọc secret từ **file/secret manager**, không từ biến môi trường.
- [ ] File chứa bí mật nằm ngoài source control, có quyền tối thiểu và quy trình rotation.
- [ ] Không gắn Docker socket, host filesystem hoặc secret file rộng hơn yêu cầu.
- [ ] Đã xác định những trường topology/URL/path có thể coi là thông tin nội bộ.

### Khi validate

- [ ] Dùng `docker compose config --quiet`/`-q` làm bước mặc định.
- [ ] Dùng mã thoát để đưa ra trạng thái PASS/FAIL; không parse full output.
- [ ] Không bật shell tracing hay debug output không cần thiết.
- [ ] Không gọi `--environment` hoặc xuất JSON/YAML đầy đủ trên log CI.
- [ ] Không tạo file resolved Compose trong thư mục có thể bị commit/upload.
- [ ] Dùng fixture giả trong PR job; không cấp credentials production.
- [ ] Validate đúng thứ tự `-f`, profiles và nguồn biến dự định triển khai.
- [ ] Chỉ mở diagnostics khi ở môi trường được cấp quyền hoặc trên dữ liệu giả.
- [ ] Kiểm tra phiên bản Compose CLI và các tùy chọn được hỗ trợ.

### Trước/sau khi triển khai thật

- [ ] Đã có bước policy/security kiểm tra port, mounts, image, user và resource limits.
- [ ] Cấu hình PASS `config` đã được bổ sung smoke tests/health/readiness.
- [ ] Image digest, secrets, volumes và backup phù hợp với môi trường đích.
- [ ] Không đăng resolved config, `docker inspect` environment hoặc credential lên ticket/chat.
- [ ] Logs/artifacts có access control và retention thích hợp.
- [ ] Có runbook thu hồi/rotate secret nếu lỡ bị lộ.

## 18. Câu hỏi tự kiểm tra

1. **`docker compose config` mặc định có thể làm lộ gì?** Nó có thể in model đã được nội suy và resolve, gồm environment values hoặc metadata nhạy cảm.
2. **Lệnh nào nên dùng khi chỉ muốn biết cấu hình có hợp lệ?** `docker compose config --quiet` hoặc `-q`.
3. **`--quiet` bảo vệ khỏi mọi dạng lộ secret chưa?** Chưa. Diagnostics trên stderr, source file, runtime environment và CI hệ thống khác vẫn có rủi ro.
4. **Exit code 0 của `config -q` chứng minh điều gì?** Compose CLI chấp nhận mô hình theo điều kiện kiểm tra; không chứng minh service chạy được/ready.
5. **Vì sao `--format json` không phải giải pháp redaction?** Nó chỉ đổi định dạng full output, không loại giá trị nhạy cảm.
6. **Tại sao `--environment` cần tránh trên CI chứa secret?** Nó có thể in môi trường dùng để nội suy, trong đó có credential.
7. **`--no-interpolate` có chắc che literal password trong YAML?** Không. Giá trị viết thẳng vẫn tồn tại.
8. **`--no-env-resolution` có chắc chặn secret từ `environment`?** Không. Đây là cơ chế khác với việc giải quyết service env files.
9. **`.env` có tự cấp mọi biến cho mọi container không?** Không; container environment phải được khai báo qua cơ chế service tương ứng.
10. **`env_file` của service khác CLI `--env-file` ra sao?** Một bên cấp environment container, bên kia cung cấp nguồn giá trị interpolation cho Compose CLI.
11. **Có nên truyền password thật vào job validate pull request chưa tin cậy?** Không. Dùng fixture giả và quyền tối thiểu.
12. **Vì sao không dùng `config | tee config.log`?** Nó lưu model đã xử lý vào log có thể bị chia sẻ hoặc upload.
13. **`config --services` có hoàn toàn không nhạy cảm?** Không. Tên service có thể tiết lộ topology, dù không in environment values.
14. **File-backed secret có tự được mã hóa trong Compose local không?** Không mặc định; file gốc và quyền host vẫn phải được bảo vệ.
15. **`POSTGRES_PASSWORD_FILE` có hoạt động cho mọi ứng dụng?** Không. Image/entrypoint phải hỗ trợ cú pháp đọc secret từ file đó.
16. **Vì sao `.gitignore` chưa đủ nếu secret đã commit?** Ignore không xóa giá trị khỏi lịch sử hoặc các bản sao đã được tạo.
17. **`docker compose config -q` có tự pull image để test registry auth không?** Nó không phải phép kiểm tra pull/runtime theo đường validate thông thường.
18. **Một tệp Compose chính PASS nhưng production override FAIL có thể xảy ra không?** Có. Phải kiểm tra đúng tập/tầng file dùng khi deploy.
19. **Vì sao cần định rõ profiles khi validate?** Các tập service và dependency graph có thể khác theo profile.
20. **Nếu stderr chứa tên biến nhạy cảm, nên làm gì?** Giới hạn log, tái hiện bằng dữ liệu giả và xem trong môi trường được cấp quyền.
21. **Tại sao không coi CI masking là biện pháp duy nhất?** Secret có thể bị biến đổi, tách dòng hoặc lưu ở artifact nơi mask không áp dụng.
22. **Làm sao chứng minh vấn đề lộ output mà không dùng secret thật?** Dùng một giá trị giả nhận diện trong môi trường thử nghiệm.
23. **Nếu password đã được in trong CI log, xóa log là đủ chưa?** Chưa. Cần đánh giá phạm vi, revoke/rotate và xử lý các bản sao/audit.
24. **Tại sao output có registry URL và host paths cũng cần được bảo vệ?** Chúng có thể tiết lộ hạ tầng, namespace hoặc thông tin nội bộ.
25. **`docker compose config --quiet` có kiểm tra logic nghiệp vụ/database migration không?** Không; cần integration tests, healthcheck và policy riêng.
26. **Có nên dùng regex tìm `PASSWORD` để redaction full model?** Không như cơ chế duy nhất, vì secrets có thể nằm ở URL, labels, commands và fields khác.
27. **Khi nào được dùng full `docker compose config` để debug?** Khi dữ liệu chắc chắn là giả hoặc trong môi trường được phép với logs/output được bảo vệ.
28. **Tại sao thay thế source bằng fixture giả có ích?** Giữ đúng cấu trúc để phát hiện lỗi cú pháp mà không lộ credentials thật.
29. **Nếu config PASS nhưng runtime DB không kết nối được, nên xem đâu?** Image, host/network, service credentials qua kênh an toàn, logs, readiness và dependency.
30. **Nguyên tắc quan trọng nhất của bài?** **Không tạo ra output chứa secret nếu nhiệm vụ chỉ yêu cầu trạng thái xác minh cấu hình**.

**Ghi nhớ:** `docker compose config` rất hữu ích nhưng **bản model đã xử lý có thể chứa giá trị nhạy cảm**. Khi chỉ muốn kiểm tra cấu hình, ưu tiên **`docker compose config --quiet` và exit code**, dùng **giá trị giả** cho lint/PR, không in `--environment` hay xuất YAML/JSON đầy đủ lên CI logs, và không coi `--no-interpolate`/`--no-env-resolution` là giải pháp che bí mật tổng quát. Hãy kết hợp **file-backed secrets/secret manager, quyền truy cập tối thiểu, review manifests, runtime tests và quy trình rotation** để bảo vệ cả bước kiểm tra lẫn hệ thống đang chạy.

