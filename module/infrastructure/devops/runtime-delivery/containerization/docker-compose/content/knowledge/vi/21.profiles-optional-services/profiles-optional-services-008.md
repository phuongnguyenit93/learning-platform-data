# Thiết kế bộ profile phát triển, kiểm thử và vận hành dễ sử dụng trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Profiles và dịch vụ tùy chọn  
> **Bài học:** Thiết kế bộ profile phát triển, kiểm thử và vận hành dễ sử dụng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `profiles` điều khiển **service tùy chọn nào được đưa vào lần chạy Compose**, và vì sao service lõi thường không nên bị gắn profile.
2. Thiết kế ba nhóm mục đích rõ ràng: **`dev`** cho công cụ phát triển, **`test`** cho phép kiểm thử tích hợp và **`ops`** cho công cụ chẩn đoán/vận hành có kiểm soát.
3. Kích hoạt profile bằng `--profile` và `COMPOSE_PROFILES`, phân biệt chọn profile với **chỉ định đích service** trên CLI.
4. Dự đoán những service nào được chạy khi không bật profile, khi bật một hoặc nhiều profile, và khi gọi thẳng một service có profile.
5. Thiết kế `depends_on` sao cho service lõi không phụ thuộc vào một service chỉ có trong profile tùy chọn, tránh mô hình profile không nhất quán.
6. Phân biệt **chọn service bằng profile** với **thay cấu hình qua nhiều file `-f`**: profile không tự thay `ports`, `volumes` hay `environment` của service đang chạy.
7. Viết và vận hành stack dev/test/ops có API, PostgreSQL, named volume, network, secret và healthcheck; thêm dev proxy/Adminer, job smoke test và diagnostics theo profile.
8. Chạy job dùng một lần bằng `docker compose run --rm` hoặc luồng `up --exit-code-from`, kiểm tra exit code và dọn tài nguyên đúng project.
9. Review rủi ro bảo mật, xung đột cổng, dữ liệu bền vững, CI song song và sự khác biệt giữa laptop, runner và môi trường vận hành.
10. Viết runbook ngắn để đồng đội dùng đúng profile mà không phải ghi nhớ một tổ hợp lệnh khó đoán.

## 1. Vấn đề: Một stack nhưng không phải lúc nào cũng cần mọi service

Một ứng dụng có thể có các thành phần:

- **Bắt buộc:** API và PostgreSQL. Chúng phục vụ luồng chính, luôn cần khi khởi động stack.
- **Phát triển:** proxy publish API ra loopback host, Adminer để xem database, shell tiện kiểm tra mạng.
- **Kiểm thử:** một container chạy smoke test rồi **thoát** với exit code thành công/thất bại.
- **Vận hành:** công cụ chẩn đoán DNS/HTTP một lần, không cần chạy lâu dài.

Nếu nhét tất cả vào `compose.yaml` mà không phân biệt, lệnh:

~~~bash
docker compose up -d
~~~

có thể khởi động cả Adminer, công cụ chẩn đoán và container chạy test chỉ một lần. Điều đó gây những vấn đề:

- Host ports của công cụ debug bị publish khi không cần.
- Một job test thoát `0` khiến người mới tưởng container đang lỗi.
- CI hoặc developer kéo những image không dùng tới, khiến vòng chạy chậm và phụ thuộc vào nhiều dịch vụ hơn.
- Trạng thái `ps` chứa nhiều thành phần không liên quan đến mục tiêu hiện tại.
- Một môi trường vận hành có thể vô tình mở UI quản trị mà không có quy trình cấp quyền thích hợp.

**Compose profiles** giải quyết phần **chọn service**: chỉ những service cần thiết cho một mục đích mới được đưa vào luồng `up` hoặc một lệnh liên quan.

Tuy nhiên, profile **không phải** tường lửa, vai trò người dùng hoặc cơ chế bảo mật. Nó làm giảm khả năng khởi chạy ngoài ý muốn, nhưng người có quyền dùng Docker/Compose vẫn có thể chủ động chạy service tùy chọn.

### Nguyên tắc thiết kế đầu tiên

> **Core luôn sẵn, optional được bật theo mục đích, one-off job chạy bằng lệnh có điểm kết thúc rõ.**

Phần còn lại của bài giải thích cách biến nguyên tắc đó thành mô hình có thể kiểm chứng.

## 2. `profiles` là gì và hoạt động theo phạm vi nào?

Khai báo profile nằm **bên trong một service**:

~~~yaml
services:
  api:
    image: nginx:1.27-alpine

  debugger:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles:
      - dev
~~~

Ở đây:

- `api` **không có `profiles`** nên thuộc nhóm service lõi/không gắn profile.
- `debugger` chỉ thuộc tập service đang được kích hoạt khi profile `dev` có hiệu lực **hoặc khi chính service đó được chọn trực tiếp** trong các thao tác CLI có hỗ trợ.
- `profiles` là **danh sách tên profile**. Tên thường dùng chữ và dấu gạch nối/ngắn dễ đọc như `dev`, `test`, `ops`.
- Profile **không đổi tên service**. Service vẫn là `debugger`, không có service mới tên `dev_debugger`.

Chạy:

~~~bash
docker compose up -d
~~~

Trong lệnh `up` toàn stack bình thường, `api` được chọn còn `debugger` không thuộc các profile đang bật nên không được khởi động.

Chạy:

~~~bash
docker compose --profile dev up -d
~~~

Cả `api` và `debugger` đều được đưa vào mô hình service đang hoạt động theo profile `dev`.

### 2.1. Một service có nhiều profile nghĩa là “HOẶC”

~~~yaml
services:
  inspector:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles:
      - dev
      - ops
~~~

Service `inspector` đủ điều kiện khi **`dev` hoặc `ops`** được bật. Nó **không đòi cả hai profile cùng bật**.

Đừng đặt cả `dev` và `ops` vì nghĩ đây là “chỉ dành cho developer có quyền ops”. Profile không có ngữ nghĩa phân quyền, không cung cấp điều kiện AND và không xác thực người dùng.

### 2.2. Service không profile không có nghĩa luôn khởi động trong mọi lệnh

Một service lõi không gắn profile là **đối tượng đủ điều kiện** trong lần `docker compose up` toàn stack. Nhưng nếu bạn gọi cụ thể:

~~~bash
docker compose up -d api
~~~

Compose ưu tiên service được chỉ định và các phụ thuộc cần thiết của nó, không bắt buộc khởi động mọi service lõi không liên quan. Hãy phân biệt:

- **Eligibility**: service có bị loại bởi profile hay không?
- **Target selection**: lệnh có yêu cầu toàn bộ tập service hay chỉ một tên service?
- **Dependency graph**: service được chọn cần những service nào để khởi động?

Đây là ba yếu tố khác nhau.

### 2.3. Profile áp dụng cho service, không phải mọi tài nguyên cấp gốc

Những phần như:

~~~yaml
networks:
  backend: {}

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

không có trường `profiles` tương tự service. Profile quyết định **service nào tham gia**, còn Compose tạo/sử dụng network, volume và secret theo tham chiếu/cơ chế vòng đời tương ứng.

Không thêm `profiles` dưới `volumes.dbdata` rồi kỳ vọng “volume chỉ tồn tại khi bật dev”: đó không phải cách tổ chức profile chuẩn.

## 3. Thiết kế bộ profile dễ nhớ: dev / test / ops

Một quy ước dùng được trong nhóm:

| Nhóm | Profile | Service nên thuộc nhóm | Lệnh thường dùng | Nguyên tắc |
| --- | --- | --- | --- | --- |
| Lõi | *Không khai báo* | `api`, `db` và dependency bắt buộc | `docker compose up -d` | Đủ để stack hoạt động ở chế độ tối thiểu |
| Phát triển | `dev` | Dev proxy, Adminer, debug shell | `docker compose --profile dev up -d` | Tiện tương tác, không mặc định bật ở CI/vận hành |
| Kiểm thử | `test` | Smoke/integration test job | `docker compose --profile test run --rm integration-test` hoặc `up --exit-code-from` | Có exit code rõ; không giả vờ là daemon |
| Vận hành | `ops` | Diagnostics/maintenance có kiểm soát | `docker compose --profile ops run --rm diagnostics` | Chạy theo tác vụ, giới hạn quyền và phạm vi |

### 3.1. Đặt tên mô tả mục đích, không đặt tên theo người dùng

`dev` có nghĩa là **mục đích phát triển**, không phải “service chỉ developer được quyền dùng”. `ops` có nghĩa là **thao tác vận hành**, không có nghĩa “chỉ SRE mới bật được”.

Quyền thực tế đến từ Docker daemon access, hệ thống CI/CD, secret store, image registry, policy ở host/orchestrator và xác thực ứng dụng.

### 3.2. Không dùng profile để thay toàn bộ cấu hình môi trường

Một profile chỉ chọn service. Nó **không tự biến**:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: info
~~~

thành `LOG_LEVEL=debug` khi bật `dev`, trừ khi bạn chủ động thiết kế một service/override khác. Nếu cần cùng service `api` có cấu hình khác ở dev và CI, sử dụng **Compose file override `-f`**, interpolation hoặc cơ chế cấu hình riêng.

Ví dụ có thể kết hợp:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml --profile dev up -d
~~~

Ở đây:

- `-f` quyết định **mô hình cuối sau merge các file**.
- `--profile dev` quyết định **những service theo profile nào được kích hoạt**.

Đừng coi hai tính năng là đồng nghĩa.

### 3.3. Đặt tên service một công việc theo hành động

Các tên `integration-test`, `diagnostics` hoặc `migrate` dễ hiểu hơn `helper1` hay `extra`. Nếu là job một lần, cần có command trả mã thoát rõ, không thêm `sleep infinity` chỉ để `up -d` trông đẹp.

Đối với công cụ quản trị có khả năng sửa dữ liệu, ngoài profile còn cần quy trình phê duyệt, sao lưu, cấp quyền tối thiểu và audit.

## 4. Bật profile bằng CLI và biến môi trường

### 4.1. Cờ `--profile`

~~~bash
docker compose --profile dev up -d
docker compose --profile test config
docker compose --profile ops run --rm diagnostics
~~~

Đặt `--profile` ở cấp lệnh `docker compose` trước subcommand là hình thức dễ đọc và nhất quán.

Bạn có thể bật nhiều profile:

~~~bash
docker compose --profile dev --profile test config
~~~

Điều này kích hoạt **tập hợp các profile** cho thao tác đó. Hãy cẩn trọng khi dùng `up` với nhiều profile vì một one-off service trong `test` có thể được chạy đồng thời cùng các công cụ dev.

### 4.2. Biến `COMPOSE_PROFILES`

Trên Bash/Zsh:

~~~bash
export COMPOSE_PROFILES=dev
docker compose up -d
~~~

Nếu muốn bật nhiều profile, dùng danh sách tách bằng dấu phẩy:

~~~bash
export COMPOSE_PROFILES=dev,test
docker compose config --quiet
~~~

Trên PowerShell:

~~~powershell
$env:COMPOSE_PROFILES = "dev"
docker compose up -d
~~~

Khi đã hoàn tất, **xóa biến** để các lệnh Compose sau không tiếp tục mang profile ngoài ý muốn.

Bash/Zsh:

~~~bash
unset COMPOSE_PROFILES
~~~

PowerShell:

~~~powershell
Remove-Item Env:COMPOSE_PROFILES -ErrorAction SilentlyContinue
~~~

**Khuyến nghị:** dùng `--profile` tường minh trong README, CI job hoặc runbook để người đọc thấy ngay profile nào đang được dùng. `COMPOSE_PROFILES` hữu ích cho phiên terminal làm việc liên tục, nhưng giá trị còn sót trong shell dễ khiến lần `up` sau khởi động thêm service.

### 4.3. Kiểm tra profile được định nghĩa

~~~bash
docker compose config --profiles
~~~

Lệnh này hữu ích để xem **tên profile được khai báo trong mô hình**. Danh sách profile có trong cấu hình **không đồng nghĩa tất cả đang được bật**.

Để xem mô hình chuẩn hóa:

~~~bash
docker compose config
docker compose --profile dev config
~~~

Sau khi chạy một stack, xác minh **container nào đã được tạo và trạng thái thực tế** bằng:

~~~bash
docker compose ps -a
docker compose --profile dev ps -a
~~~

Đừng chỉ suy từ danh sách tên profile hoặc chỉ từ sự tồn tại của image đã pull.

### 4.4. Bật mọi profile không phải cách chạy mặc định an toàn

Các phiên bản Compose hỗ trợ cú pháp kích hoạt tất cả profile bằng `--profile "*"`. Điều đó có thể bao gồm tool debug, one-off test và maintenance service cùng lúc.

Không dùng nó như shortcut để khởi động development stack, nhất là ở môi trường có Adminer hoặc tool chẩn đoán mang quyền cao. Hãy bật **những profile thật sự cần**.

## 5. Chỉ định trực tiếp service có profile: trường hợp dễ hiểu nhầm nhất

Giả sử:

~~~yaml
services:
  api:
    image: nginx:1.27-alpine

  devshell:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: ["dev"]

  admin-ui:
    image: adminer:latest
    profiles: ["dev"]
~~~

Khi chạy:

~~~bash
docker compose up -d devshell
~~~

Compose cho phép **chọn trực tiếp `devshell` dù không truyền `--profile dev`** trong những thao tác service targeting tương ứng. Các phụ thuộc do service này khai báo vẫn được xét theo quy tắc Compose.

Điều **không nên suy ra**: lệnh chỉ định `devshell` sẽ tự khởi động `admin-ui` chỉ vì cả hai cùng profile `dev`.

Đó là khác biệt giữa:

~~~bash
docker compose up -d devshell
~~~

và:

~~~bash
docker compose --profile dev up -d
~~~

Lệnh đầu là **chọn service mục tiêu**. Lệnh thứ hai là **kích hoạt toàn bộ nhóm đủ điều kiện của profile dev** khi `up` toàn stack.

### 5.1. Tương tự với job test

~~~bash
docker compose run --rm integration-test
~~~

Khi `integration-test` khai báo profile `test`, việc gọi đúng service bằng tên có thể cho phép chạy nó mà không cần bật cả profile `test`. Những service khác cùng profile sẽ không mặc nhiên được khởi chạy chỉ vì có tên profile trùng.

Đối với smoke test, đó là lựa chọn tiện: bạn chỉ cần gọi job cần chạy, tránh bật các job kiểm thử khác nếu sau này thêm chúng.

### 5.2. Không nhầm “nhắm trực tiếp” với “mọi service trong profile”

| Lệnh | Ý định | Điều cần lưu ý |
| --- | --- | --- |
| `docker compose up -d` | Stack lõi | Bỏ service chỉ ở profile chưa bật |
| `docker compose --profile dev up -d` | Cả nhóm dev + lõi | Có thể bật nhiều service debug cùng lúc |
| `docker compose up -d devshell` | Chỉ định devshell và phụ thuộc | Không tự bật admin-ui cùng profile |
| `docker compose run --rm integration-test` | Chạy job một lần | Không có nghĩa mọi test service được chạy |
| `docker compose --profile test up` | Chạy tập service của profile test | Có thể khiến one-off job thoát trong khi core còn chạy |

## 6. `depends_on` với profiles: thiết kế sao cho mô hình hợp lệ

Profile có thể làm một service không được chọn, nhưng dependency vẫn là **quan hệ có thật** trong cấu hình. Đây là nơi nhiều thiết kế ban đầu bị lỗi.

### 6.1. Mẫu tốt: optional phụ thuộc core

~~~yaml
services:
  db:
    image: postgres:17-alpine

  api:
    image: nginx:1.27-alpine
    depends_on:
      - db

  adminer:
    image: adminer:latest
    profiles: ["dev"]
    depends_on:
      - db
~~~

Trong ví dụ:

- `db` và `api` thuộc nhóm lõi, không gắn profile.
- `adminer` thuộc dev và phụ thuộc `db`.
- Khi bật dev, DB vẫn được chọn như service lõi, nên phụ thuộc này có hướng rõ ràng.

Lưu ý: đây là minh họa **đồ thị dependency**, không phải cấu hình DB hoàn chỉnh có password/volume/healthcheck.

### 6.2. Anti-pattern: core phụ thuộc một service chỉ có trong dev

~~~yaml
services:
  api:
    image: nginx:1.27-alpine
    depends_on:
      - mock-gateway

  mock-gateway:
    image: nginx:1.27-alpine
    profiles: ["dev"]
~~~

Không bật profile dev thì `mock-gateway` không thuộc tập service được chọn theo profile, trong khi `api` vẫn yêu cầu phụ thuộc đó. Mô hình có thể bị coi là **không nhất quán/không hợp lệ** khi dùng theo cách mặc định.

Không kỳ vọng `depends_on` sẽ tự bật mọi profile bị thiếu để sửa cấu hình này. Hướng cải thiện:

- Nếu `mock-gateway` luôn bắt buộc, **bỏ profile** để đưa nó vào nhóm lõi.
- Nếu API cần một backend thật ngoài dev, cấu hình theo môi trường thông qua override để thay dependency/config một cách rõ ràng.
- Nếu chỉ dev mới cần một dịch vụ mock, đặt mô hình sao cho **service tùy chọn phụ thuộc core**, hoặc thiết kế các service/profile có tập phụ thuộc nhất quán.
- Xem lại logic application-level: một API có thể chịu được backend tạm vắng mặt thay vì biến toàn bộ startup thành phụ thuộc cứng.

### 6.3. Hai service optional phụ thuộc nhau

Giả sử `integration-test` thuộc `test` và cần `mock`:

~~~yaml
services:
  mock:
    image: nginx:1.27-alpine
    profiles: ["test"]

  integration-test:
    image: python:3.12-alpine
    profiles: ["test"]
    depends_on:
      - mock
~~~

Cả hai thuộc cùng profile `test`. Khi bật profile test, chúng cùng nằm trong mô hình hợp lệ theo điều kiện này.

Nếu `mock` chỉ thuộc `ops`, còn `integration-test` chỉ thuộc `test`, bật riêng test có thể không thỏa dependency. Nên xác định **bộ profile nào phải hoạt động đồng thời** thay vì dựa vào “Compose chắc sẽ tự thêm”.

### 6.4. Tránh chuỗi phụ thuộc lồng profile khó đoán

Một mô hình quá nhiều nhóm như `dev` → `test` → `ops` có thể khiến lệnh chạy đơn giản trở thành khó đọc, đặc biệt khi các service một lần và service chạy nền nằm lẫn.

Quy tắc dễ bảo trì:

1. Core không phụ thuộc optional.
2. Optional có thể phụ thuộc core.
3. Optional phụ thuộc optional khác thì chúng phải có **cấu hình profile tương thích** hoặc workflow kích hoạt được ghi rõ và kiểm thử.
4. Dependency readiness dùng `healthcheck` và `depends_on.condition` khi thích hợp, không dùng profile để mô phỏng healthcheck.
5. Nếu phép kiểm thử cần một dependency chỉ xuất hiện trong test, hãy đặt cả hai vào test profile hoặc xây test fixture rõ ràng.

## 7. Phân biệt profile với `--scale`, `-f` và project name

| Tính năng | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| `profiles` | **Service nào** được chọn theo mục đích? | `dev`, `test`, `ops` |
| `-f` file merging | **Cấu hình cuối** của service/resource là gì? | `-f compose.yaml -f compose.ci.yaml` |
| `--scale` | Có bao nhiêu container replicas của một service? | `--scale worker=2` |
| `-p` / `COMPOSE_PROJECT_NAME` | Tài nguyên thuộc **project nào**? | `-p shop_ci_42` |
| `depends_on` | Service cần đợi/phụ thuộc service nào khi khởi tạo? | `condition: service_healthy` |
| `healthcheck` | Service có đáp ứng probe sức khỏe không? | HTTP `/ready` hoặc `pg_isready` |
| `ports` | Cổng container có publish ra host không? | `127.0.0.1:8088:80` |

Ví dụ một pipeline có thể dùng:

~~~bash
docker compose -p shop_ci_42 -f compose.yaml -f compose.ci.yaml --profile test up --abort-on-container-exit --exit-code-from integration-test
~~~

Trong lệnh đó:

- `-p` đặt namespace project riêng.
- Hai file `-f` tạo cấu hình theo nhu cầu CI.
- `--profile test` đưa integration-test vào tập service.
- `--exit-code-from integration-test` yêu cầu Compose trả exit code của job được chỉ định khi dùng chế độ `up` có điều kiện kết thúc tương ứng.

Profile không thay thế bất kỳ phần còn lại.

## 8. Lab đầy đủ: API + PostgreSQL với dev, test và ops tùy chọn

Bài lab chủ ý có **lõi tối thiểu** và ba nhóm tùy chọn:

<text color="secondary" size="sm">Môi trường giả định: Linux containers trên Docker Engine hoặc Docker Desktop có Docker Compose plugin. Lệnh và đường dẫn của Windows containers cần được thiết kế riêng.</text>

| Service | Profile | Vai trò | Vòng đời |
| --- | --- | --- | --- |
| `db` | Không | PostgreSQL, secret, named volume, healthcheck | Chạy nền |
| `api` | Không | Python HTTP API, healthcheck, hai network nội bộ | Chạy nền |
| `dev-proxy` | `dev` | Nginx publish API lên host loopback | Chạy nền khi phát triển |
| `adminer` | `dev` | Giao diện DB qua host loopback | Chạy nền có kiểm soát |
| `devshell` | `dev` | Shell/trình kiểm tra mạng | Chạy nền khi cần |
| `integration-test` | `test` | Smoke test HTTP và TCP DB | Chạy một lần, thoát |
| `diagnostics` | `ops` | Kiểm tra DNS và HTTP qua mạng Compose | Chạy một lần, thoát |

### 8.1. Cấu trúc thư mục

~~~text
profiles-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── dev/
│   └── nginx.conf
├── tests/
│   └── smoke.py
└── secrets/
    └── db_password.txt
~~~

Tạo các thư mục trên Bash/Zsh:

~~~bash
mkdir -p profiles-lab/{api,dev,tests,secrets}
cd profiles-lab
printf '%s' 'local-lab-secret-change-me' > secrets/db_password.txt
~~~

Trên PowerShell:

~~~powershell
New-Item -ItemType Directory -Force profiles-lab\api | Out-Null
New-Item -ItemType Directory -Force profiles-lab\dev | Out-Null
New-Item -ItemType Directory -Force profiles-lab\tests | Out-Null
New-Item -ItemType Directory -Force profiles-lab\secrets | Out-Null
Set-Location profiles-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-lab-secret-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Tệp `.gitignore`:

~~~gitignore
secrets/
.env
~~~

Mật khẩu là **demo local**, không dùng cho production. Không đưa secret thật vào Git hay CI log; việc có `profiles` không giới hạn ai đọc được file source nếu họ đã có quyền host.

### 8.2. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`EXPOSE 8000` là metadata về cổng trong container; **không tự publish** cổng đó ra host. Ở đây `api` không khai báo `ports`, và dev profile sẽ cung cấp đường host thông qua một service proxy riêng.

Tệp `api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__
*.pyc
secrets/
~~~

### 8.3. `api/app.py`: hai endpoint sức khỏe

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            code = 200
            payload = {"live": True}
        elif self.path == "/ready":
            ready = database_tcp_ready()
            code = 200 if ready else 503
            payload = {"ready": ready, "dbTcpReachable": ready}
        else:
            code = 404
            payload = {"error": "not found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"API listening on :8000; db={DB_HOST}:{DB_PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Giải thích:

- `/live` chứng minh HTTP server còn trả lời request.
- `/ready` kiểm tra khả năng mở **TCP** tới `db:5432`, không tự xác thực mật khẩu hoặc chứng minh SQL chạy thành công.
- API lắng nghe `0.0.0.0:8000` trong container để các container cùng network truy cập.
- Không cần copy DB password vào image API chỉ để minh họa một phép thử TCP.
- Trong ứng dụng thật, readiness phải phản ánh yêu cầu nghiệp vụ với timeout hợp lý.

### 8.4. `dev/nginx.conf` cho dev proxy

~~~nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Nginx đứng **trước API** trên network `frontend`. File nginx.conf được mount read-only từ host. Phần `$host` và `$proxy_add_x_forwarded_for` là biến **của Nginx**, không phải biến Compose: nội dung file này không phải một giá trị YAML cần Compose interpolation.

### 8.5. `tests/smoke.py`

~~~python
import socket
import sys
import urllib.request

try:
    for path in ("/live", "/ready"):
        with urllib.request.urlopen(
            f"http://api:8000{path}",
            timeout=5.0,
        ) as response:
            if response.status != 200:
                raise RuntimeError(
                    f"{path} returned HTTP {response.status}"
                )
            print(f"PASS HTTP {path}: {response.status}")

    with socket.create_connection(("db", 5432), timeout=3.0):
        print("PASS TCP db:5432")

except Exception as exc:
    print(f"FAIL integration smoke: {exc}", file=sys.stderr)
    sys.exit(1)

print("PASS integration smoke")
~~~

Smoke test kiểm tra:

- API phân giải được bằng service name `api` qua Docker DNS.
- `/live` và `/ready` trả HTTP 200.
- PostgreSQL có TCP listener trên cổng container `5432`.

**Giới hạn:** TCP tới Postgres không phải xác thực hoặc SQL integration test đầy đủ. Muốn kiểm tra truy vấn thực, bổ sung client/driver, tài khoản test giới hạn quyền và dữ liệu test được cô lập.

### 8.6. `compose.yaml`: core + ba bộ profile

~~~yaml
name: profiles_lab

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
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: profiles-lab-api:dev
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - frontend
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

  dev-proxy:
    profiles: ["dev"]
    image: nginx:1.27-alpine
    volumes:
      - type: bind
        source: ./dev/nginx.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend

  adminer:
    profiles: ["dev"]
    image: adminer:latest
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:8089:8080"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

  devshell:
    profiles: ["dev"]
    image: alpine:3.21
    command: ["sleep", "86400"]
    networks:
      - frontend
      - backend

  integration-test:
    profiles: ["test"]
    image: python:3.12-alpine
    command: ["python", "/tests/smoke.py"]
    restart: "no"
    volumes:
      - type: bind
        source: ./tests/smoke.py
        target: /tests/smoke.py
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      api:
        condition: service_healthy
      db:
        condition: service_healthy
    networks:
      - frontend
      - backend

  diagnostics:
    profiles: ["ops"]
    image: alpine:3.21
    command:
      - sh
      - -ec
      - "nslookup api; wget -qO- http://api:8000/live; wget -qO- http://api:8000/ready"
    restart: "no"
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 8.7. Vì sao khai báo theo cách này?

**Nhóm lõi:**

- `db` và `api` không có `profiles` → được chọn trong `up` mặc định.
- PostgreSQL có volume `pgdata` để giữ dữ liệu qua recreate; secret file được cấp theo cấu hình.
- API dùng `depends_on.condition: service_healthy` để chờ DB đạt healthcheck khi khởi tạo.
- API có hai network; DB chỉ ở backend. Chỉ các service được gắn backend mới có đường kết nối trực tiếp nội bộ tới DB theo topology này.
- `backend.internal: true` tăng mức cô lập mạng ngoài theo driver/Engine, nhưng không chặn các container **cùng backend** truy cập DB.

**Nhóm `dev`:**

- `dev-proxy` là service riêng publish API trên `127.0.0.1:8088` của host, không cần sửa `ports` trong `api`.
- `adminer` publish giao diện DB trên `127.0.0.1:8089`. Đây là công cụ debug nhạy cảm, nên không bật tùy tiện ở môi trường vận hành.
- `devshell` giúp chạy `wget`/`nslookup` hoặc thăm dò TCP giữa các service trong lab.

**Nhóm `test`:**

- `integration-test` là job một lần, **thoát với exit code 0 hoặc 1**.
- Các dependency của test là `api` và `db` không profile, nên tương thích khi chỉ bật `test`.
- Test có hai network để kiểm tra cả HTTP API và TCP DB, nhưng không cần host published port.

**Nhóm `ops`:**

- `diagnostics` là lệnh một lần; chạy kiểm tra DNS/HTTP trên frontend, **không mount docker.sock, DB secret hay host filesystem**.
- Không được thiết kế thành daemon chạy mãi hoặc có quyền sửa database.
- Nếu cần backup/restore thật, xây runbook riêng có backup target, RBAC, hạn mức và phép kiểm chứng restore; không chỉ thêm profile và coi là đã được phân quyền.

## 9. Thực hành 1 — Khởi động chỉ phần lõi

Đảm bảo bạn đang ở thư mục `profiles-lab` và chưa đặt `COMPOSE_PROFILES`:

Bash/Zsh:

~~~bash
unset COMPOSE_PROFILES
docker compose config --quiet
docker compose config --profiles
docker compose build api
docker compose up -d
docker compose ps -a
~~~

PowerShell:

~~~powershell
Remove-Item Env:COMPOSE_PROFILES -ErrorAction SilentlyContinue
docker compose config --quiet
docker compose config --profiles
docker compose build api
docker compose up -d
docker compose ps -a
~~~

**Quan sát kỳ vọng:**

- `db` và `api` được tạo/chạy trong project `profiles_lab`.
- `dev-proxy`, `adminer`, `devshell`, `integration-test` và `diagnostics` **không được khởi động chỉ bởi lệnh `up -d` mặc định**.
- `docker compose config --profiles` vẫn có thể in `dev`, `test`, `ops` vì đó là **profile được định nghĩa**, không phải bằng chứng chúng đang bật.
- API chưa có published host port; điều đó không ngăn API và DB giao tiếp qua Docker network.

Kiểm tra logs:

~~~bash
docker compose logs --tail=30 db
docker compose logs --tail=30 api
~~~

Đợi các service healthy. Nếu Compose plugin hỗ trợ `--wait`:

~~~bash
docker compose up -d --wait
~~~

Không coi `up -d` thành công là bằng chứng database đã sẵn sàng xử lý SQL; healthcheck và phép thử nghiệp vụ mới cung cấp tín hiệu đó.

## 10. Thực hành 2 — Bật nhóm phát triển

### 10.1. Kích hoạt dev profile

~~~bash
docker compose --profile dev config --quiet
docker compose --profile dev up -d
docker compose --profile dev ps -a
~~~

Các service `dev-proxy`, `adminer` và `devshell` được đưa vào cùng `db` và `api`. Khởi động core lần đầu có thể cần pull/build và chờ DB healthy; lần chạy sau thường tận dụng tài nguyên hiện có.

### 10.2. Kiểm tra API từ host qua proxy

Bash/Zsh với curl:

~~~bash
curl -fsS http://127.0.0.1:8088/live
curl -fsS http://127.0.0.1:8088/ready
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/live
Invoke-RestMethod http://127.0.0.1:8088/ready
~~~

Đây là đường:

~~~text
Host 127.0.0.1:8088
        │ host published port
        ▼
dev-proxy (nginx:80)
        │ Docker DNS / frontend
        ▼
api:8000
        │ backend network
        ▼
db:5432
~~~

Khi tắt `dev` và chỉ chạy lõi, API vẫn có thể trả lời từ các container thuộc frontend, nhưng host không còn cổng 8088 do dev-proxy không chạy.

### 10.3. Kiểm tra từ devshell

~~~bash
docker compose --profile dev exec devshell nslookup api
docker compose --profile dev exec devshell wget -qO- http://api:8000/live
docker compose --profile dev exec devshell wget -qO- http://api:8000/ready
~~~

Ở đây dùng **cổng container 8000**, không dùng host port 8088. Không cần publish API ra host để hai container cùng network gọi nhau.

### 10.4. Kiểm tra giao diện Adminer

Trên **máy host**, mở:

~~~text
http://127.0.0.1:8089
~~~

Nếu dùng Adminer với PostgreSQL demo:

| Trường | Giá trị |
| --- | --- |
| Hệ quản trị | PostgreSQL |
| Server | `db` |
| Username | `app` |
| Database | `appdb` |
| Password | Nội dung secret file demo trên host |

Adminer kết nối DB qua mạng `backend`; host không cần publish `5432`. Trong môi trường thật, quyền truy cập Adminer phải được kiểm soát và có audit; loopback binding **không phải cơ chế xác thực**.

### 10.5. Chỉ chọn một service dev thay vì cả profile

Để thấy khác biệt, trên một project lab đã dọn các service dev trước đó, bạn có thể chạy:

~~~bash
docker compose up -d dev-proxy
~~~

Compose có thể chọn `dev-proxy` trực tiếp và những phụ thuộc cần thiết dù không có `--profile dev`, **nhưng điều đó không có nghĩa Adminer/devshell cùng profile được tự bật**.

Nếu trước đó bạn đã chạy toàn bộ `dev`, các service dev khác có thể vẫn đang tồn tại, nên phải bắt đầu từ trạng thái sạch hoặc dùng `ps`/`logs` và lịch sử lệnh để giải thích kết quả. Tránh kết luận “targeting đã bật cả profile” chỉ từ những container cũ vẫn đang chạy.

## 11. Thực hành 3 — Chạy smoke test đúng kiểu one-off

### 11.1. Chạy core trước, rồi gọi test bằng `run --rm`

Bảo đảm DB và API khỏe:

~~~bash
docker compose up -d --wait
~~~

Nếu CLI chưa hỗ trợ `--wait`, thay bằng `docker compose ps` và polling có timeout.

Sau đó:

~~~bash
docker compose run --rm --no-deps integration-test
~~~

Điều cần quan sát:

- `integration-test` được **chọn trực tiếp** dù không truyền `--profile test`.
- `--no-deps` trong lệnh này có ý nghĩa: **không khởi động dependency**, vì chúng đã được chuẩn bị ở bước trước. Bỏ `--no-deps` nếu bạn muốn Compose tự xét khởi động dependency theo ngữ nghĩa của `run`.
- `--rm` xóa container job tạm sau khi chạy; không phải lệnh xóa `pgdata`.
- `smoke.py` kiểm tra `/live`, `/ready` và TCP tới PostgreSQL, rồi trả exit code.
- Trạng thái chạy lại API/DB không bị quyết định bởi việc test script kết thúc.

Output kỳ vọng:

~~~text
PASS HTTP /live: 200
PASS HTTP /ready: 200
PASS TCP db:5432
PASS integration smoke
~~~

Nếu mất kết nối, test sẽ in `FAIL` và thoát non-zero; công cụ CI nên dùng exit code đó để đánh dấu job thất bại.

### 11.2. Bật test profile để chạy kiểu `up` có exit code

Trong một môi trường **CI cô lập**, thay vì chạy core trước rồi `run`, có thể dùng:

~~~bash
docker compose --profile test up --build --abort-on-container-exit --exit-code-from integration-test
~~~

Cách này:

1. Khởi động `db` và `api` theo phụ thuộc/healthcheck.
2. Chạy `integration-test` thuộc profile `test`.
3. Khi container kết thúc, chế độ `--abort-on-container-exit` làm Compose dừng các service liên quan trong phiên `up`.
4. `--exit-code-from integration-test` khiến kết quả lệnh phản ánh mã thoát của job test.

Chọn cách này cho **runner/test environment**, không dùng nó để chạy stack dev chung mà bạn muốn duy trì suốt ngày. Nếu có một job khác cũng được bật bởi cùng profile và kết thúc sớm, luồng abort có thể ảnh hưởng thời điểm dừng; thiết kế profile test phải có một mục tiêu thoát rõ.

### 11.3. Vì sao không `up -d` cho mọi job test?

~~~bash
docker compose --profile test up -d
~~~

Lệnh này có thể khởi động integration-test rồi job thoát `0`. Một người xem `ps -a` sẽ thấy container `Exited (0)` và có thể tưởng môi trường lỗi. Quan trọng hơn, exit code của job **không tự trở thành exit code của lệnh `up -d`** để CI biết phép kiểm thử đạt hay thất bại.

Vì vậy:

- One-off test đơn lẻ: ưu tiên `run --rm` và kiểm tra exit code.
- Pipeline kiểm thử toàn stack: dùng `up --abort-on-container-exit --exit-code-from ...` trong môi trường cô lập.
- Daemon thật: dùng `up -d`, healthcheck và restart policy phù hợp.

## 12. Thực hành 4 — Chạy diagnostics theo profile ops

### 12.1. Gọi job được chỉ định

~~~bash
docker compose --profile ops run --rm diagnostics
~~~

Lệnh yêu cầu `diagnostics` thực hiện:

~~~text
nslookup api
wget -qO- http://api:8000/live
wget -qO- http://api:8000/ready
~~~

Đây là phép kiểm tra từ **bên trong network Compose**, không cần publish API ra host. Container diagnostics không được cấp file secret database hoặc quyền Docker daemon trong cấu hình lab.

Có thể gọi trực tiếp:

~~~bash
docker compose run --rm diagnostics
~~~

Trong các thao tác target service được Compose hỗ trợ, việc chỉ định đúng tên có thể kích hoạt service mang profile mà không cần bật cả `ops`. Tuy nhiên, dùng `--profile ops` tường minh trong runbook giúp người đọc dễ hiểu mục đích của lệnh.

### 12.2. Vì sao không cho diagnostics chạy mặc định?

Một công cụ chẩn đoán có thể:

- Tạo traffic hoặc log không cần thiết.
- Dùng thêm image, network hoặc tài nguyên.
- Chứa lệnh maintenance nếu bạn mở rộng nó về sau.
- Có quyền/secret vượt mức của một service ứng dụng thông thường.

Giữ nó trong `ops` giúp **không tự khởi chạy** khi người dùng chỉ cần core, nhưng **không biến nó thành công cụ được bảo vệ bằng quyền**. Trong production, vận hành cần thêm phân quyền, auditing và approval.

### 12.3. Lưu ý: `up -d --profile ops` không biến job một lần thành daemon

Nếu bạn chạy:

~~~bash
docker compose --profile ops up -d
~~~

`diagnostics` sẽ chạy lệnh một lần rồi kết thúc. Đó là hành vi đúng theo command của job. Không “sửa” bằng `restart: always` để ép công cụ chẩn đoán chạy lặp vô tận.

Nếu cần một **agent giám sát chạy lâu dài**, đó là một service khác có command, resource limits và healthcheck được thiết kế cho daemon, không phải thay ngữ nghĩa của job diagnostics.

## 13. Một profile không phải một môi trường độc lập

### 13.1. Profile không tạo Docker Compose project riêng

Cả:

~~~bash
docker compose up -d
docker compose --profile dev up -d
~~~

thường sử dụng cùng project name trong `compose.yaml` nếu bạn không thay `-p` hoặc `COMPOSE_PROJECT_NAME`.

Hệ quả:

- `db` và `api` có thể được dùng lại giữa hai lần gọi.
- Named volume `pgdata` cũng thuộc cùng project.
- Bật dev profile bổ sung service, **không tự nhân bản toàn bộ stack**.
- Test và ops có thể nhìn thấy môi trường dữ liệu hiện tại nếu được kết nối vào mạng tương ứng.

Nếu muốn một database test **tách biệt** với database dev, cần project name/network/volume/secret phù hợp, ví dụ qua `-p` và seed/test data theo CI. Chỉ thêm profile `test` không tự tách dữ liệu.

### 13.2. Profile không override cấu hình của service lõi

Giả sử bạn muốn API:

- `LOG_LEVEL=debug` khi phát triển.
- `LOG_LEVEL=warn` khi vận hành.
- Dùng mock endpoint khi kiểm thử.

Bật `--profile dev` **không tự thay các biến đó**. Cần file override, biến môi trường hoặc service được thiết kế riêng. Ví dụ:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml --profile dev config
~~~

File dev có thể override `api.environment.LOG_LEVEL`; profile dev đưa thêm proxy/Adminer. Hai cơ chế bổ sung nhau, không thay thế nhau.

### 13.3. Profile không làm service “không thể truy cập”

Ngay cả khi Adminer không được chạy, database `db` vẫn có thể được truy cập từ các container đã nối cùng backend network nếu ứng dụng và chính sách mạng cho phép.

Khi Adminer được bật, việc host port chỉ bind `127.0.0.1` giúp giảm phạm vi publish so với mọi interface, nhưng **không thay thế authentication, firewall hoặc segmentation**. Dùng profile như hàng rào bảo mật duy nhất là sai.

### 13.4. Profile không giải quyết availability hay restart

Healthcheck/restart và profile thuộc các lớp khác nhau:

- Profile quyết định một service có được **chọn để tạo/chạy** hay không.
- Healthcheck quyết định một container đang chạy có đáp ứng probe hay không.
- Restart policy quyết định hành vi Engine khi tiến trình thoát theo điều kiện chính sách.
- `depends_on` điều phối thứ tự/điều kiện khởi động trong application model, không phải service discovery hay tự hồi phục toàn diện.

Đừng thêm `profiles: [ops]` vào một service chỉ để chữa restart loop hoặc `unhealthy`.

## 14. CI và vận hành: thiết kế workflow tái tạo được

### 14.1. CI nên gọi đúng profile và nhận exit code

Một pipeline kiểm thử tích hợp thường cần:

1. Tạo project name riêng cho job, ví dụ `-p shop_ci_42`.
2. Cấp secret file và những biến cần nội suy trong môi trường runner.
3. Chạy `docker compose config --quiet` với **cùng tập file/profile** chuẩn bị dùng.
4. Build image có tag/digest/platform đã được kiểm soát.
5. Bật chỉ `test`, chạy `up --exit-code-from integration-test` hoặc dùng `run --rm`.
6. Thu logs/health/inspect khi test fail, không log secret.
7. Dọn đúng project và xử lý named volume theo chính sách test data.

Ví dụ trên một runner có Docker và script dừng khi gặp exit code non-zero:

~~~bash
docker compose -p shop_ci_42 --profile test config --quiet
docker compose -p shop_ci_42 --profile test up --build --abort-on-container-exit --exit-code-from integration-test
docker compose -p shop_ci_42 --profile test down
~~~

**Quan trọng:** lệnh dọn sau cùng có thể không chạy nếu shell CI dừng ngay ở lệnh test thất bại. Trong pipeline thật, đặt cleanup ở bước `finally`/`always` hoặc trap được thiết kế đúng, và giữ lại logs/artifacts trước khi cleanup.

Không dùng `down -v` trên dữ liệu cần giữ; nếu database chỉ dùng một lần và runner cô lập, có thể xóa volume theo chính sách riêng sau khi xác định ownership.

### 14.2. Project name không tự tách host ports

Hai job có tên project khác nhau nhưng cùng bật `dev` sẽ cùng cố publish:

~~~text
127.0.0.1:8088:80
127.0.0.1:8089:8080
~~~

trên **cùng Docker Engine**, gây conflict. Đó là một lý do CI chỉ nên bật profile `test` khi không cần UI phát triển.

Nếu cần host port trong CI, chọn cổng duy nhất theo job hoặc chạy test client bên trong network mà không publish port.

### 14.3. Ops profile không được mặc nhiên bật trong production

Một runbook vận hành tốt:

- Ghi rõ lệnh một lần, ví dụ `docker compose --profile ops run --rm diagnostics`.
- Giới hạn kết nối network, file mount, secret và quyền runtime của diagnostics.
- Thu log/sự kiện có lọc và có hạn sử dụng.
- Không mount `/var/run/docker.sock` vào tool diagnostics trừ khi có lý do, quyền và biện pháp bảo vệ rõ.
- Nếu tool có quyền ghi/migration/backup, thêm kế hoạch rollback và approval ngoài Compose.
- Không dùng `COMPOSE_PROFILES=ops` toàn cục trong shell rồi quên xóa.

### 14.4. Kết hợp `-f` khi cần thật sự đổi cấu hình

Một thiết kế nâng cao có thể dùng:

~~~text
compose.yaml        ─ core và optional profiles
compose.dev.yaml    ─ override API ở dev (bind source, log level)
compose.ci.yaml     ─ override test timeout, image digest hoặc test data
~~~

Với dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml --profile dev up -d
~~~

Với CI:

~~~bash
docker compose -f compose.yaml -f compose.ci.yaml --profile test up --abort-on-container-exit --exit-code-from integration-test
~~~

Khi ghép file, thứ tự `-f` có ý nghĩa; `docker compose config` là điểm kiểm tra mô hình cuối. Nếu profile được định nghĩa trong file override, phải đảm bảo tên service và đồ thị dependencies nhất quán sau merge.

## 15. Troubleshooting: khi profile “không hoạt động” như mong đợi

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| `up -d` không tạo Adminer | Adminer nằm trong profile `dev` chưa được bật | `docker compose config --profiles`; chạy `--profile dev` |
| `up -d devshell` không tạo Adminer | Đã target service cụ thể, không kích hoạt mọi peer cùng profile | Dùng `--profile dev up -d` khi muốn cả nhóm |
| Vừa `up` đã có integration-test `Exited (0)` | Profile test đang được bật hoặc job đã được chạy trước | Kiểm tra `COMPOSE_PROFILES`, flags, lịch sử lệnh |
| `depends_on` báo service không tồn tại/không hợp lệ | Core phụ thuộc optional bị profile loại hoặc profiles không tương thích | Review dependency graph và profile của cả hai service |
| `config --profiles` liệt kê ops nhưng diagnostics không chạy | Lệnh liệt kê profile được **định nghĩa**, không phải profile đang bật | Xem command đã chạy và target/profile thực |
| Bật dev nhưng host `8088` bị chiếm | Có tiến trình/project khác publish cùng cổng | `docker compose ps`, điều chỉnh mapping/giải phóng cổng đúng quyền |
| Đã bật dev mà `dev-proxy` trả 502 | API chưa ready, sai DNS/cổng hoặc Nginx config | `docker compose logs dev-proxy api`, test `api:8000` từ devshell |
| Adminer mở được nhưng không login DB | Sai mật khẩu, DB chưa ready, network/auth sai | Check DB health, secret và DB logs; không tăng retry mù |
| Test thành công mà CI vẫn không phát hiện khi test fail | Dùng `up -d` thay vì `run`/`--exit-code-from` | Xem exit code của lệnh CI |
| Bật test làm dừng cả core | Dùng `up --abort-on-container-exit` trong project dev chung | Chạy test trong CI project riêng hoặc dùng `run --rm` |
| Bật ops nhưng diagnostics thoát ngay | Job được thiết kế chạy một lần | Xem exit code/log, không ép `restart: always` |
| Data test trùng data dev | Profiles dùng chung project/volume | Đặt `-p` riêng, seed/cleanup test data |
| Cùng file chạy khác giữa shell và CI | `COMPOSE_PROFILES`, `-f`, project name hoặc biến môi trường khác | Ghi lại lệnh, `docker compose config` và version |
| Service optional cũ còn sau đổi profile | Container đã tạo trong lần trước chưa được dọn | Inspect project containers; dọn đúng profile/project |
| `docker compose --profile "*" up` khởi chạy quá nhiều | Đã bật tất cả profile, kể cả one-off/tool nhạy cảm | Bật profile cụ thể, không dùng wildcard mặc định |
| Secret hoặc volume không như kỳ vọng | Cùng project khác context/path, model merge hoặc mount sai | `docker context show`, `docker compose config`, inspect mount/secret |
| CI hai job xung đột | Trùng project name, host port hoặc volume có tên cố định | Tách namespace project và hạn chế publish |

### Luồng chẩn đoán nhanh

~~~text
Xác nhận lệnh thực tế + COMPOSE_PROFILES + Docker context
                           │
                           ▼
docker compose config --profiles
                           │
                           ▼
Đọc profiles và depends_on của các service liên quan
                           │
                           ▼
docker compose --profile X config --quiet / config
                           │
                           ▼
Nếu dùng -f, kiểm tra model đã merge và các biến nội suy
                           │
                           ▼
docker compose --profile X up/run theo loại service
                           │
                           ▼
docker compose ps -a + logs + healthcheck
                           │
                           ▼
Kiểm tra network, ports, secret, volume và exit code
~~~

Không đổi `profiles`, `restart`, `depends_on` và `ports` cùng lúc khi chưa biết lỗi thuộc tầng nào. Mỗi thay đổi cần một phép thử riêng.

## 16. Checklist thiết kế profile cho một dự án thật

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Không bật profile, stack tối thiểu có dùng được không? | Core API/DB và dependency bắt buộc khởi động được |
| Core có phụ thuộc optional không? | **Không**, hoặc có thiết kế override/dependency rõ |
| Mỗi profile có mục đích ngắn gọn? | `dev`, `test`, `ops` với mô tả trong README |
| Optional có phụ thuộc vào core đúng cách? | `depends_on` hợp lệ và có healthcheck khi cần |
| One-off có exit code rõ? | Test/diagnostics trả non-zero khi fail |
| Có đang dùng `up -d` cho job một lần? | Chuyển sang `run --rm` hoặc `--exit-code-from` |
| Debug UI có tự bật khi up mặc định? | Không |
| Debug UI có publish rộng không cần thiết? | Chỉ loopback khi phù hợp, vẫn cần auth |
| Ops tool có quá nhiều quyền? | Không mount docker.sock/secret không cần |
| Profile có bị dùng như security policy? | Không; quyền thuộc hạ tầng/ứng dụng |
| Dev và test có cần DB tách biệt? | Dùng project name/volume/seed riêng |
| Có host port trùng giữa jobs? | Không; test nội bộ network nếu có thể |
| CI có cố định lệnh và file order? | Có, `config --quiet` trước chạy |
| `COMPOSE_PROFILES` có được dọn khỏi shell không? | Có hoặc dùng cờ tường minh |
| Cleanup có bảo vệ named volume không? | Không dùng `down -v` tùy tiện |
| Có test startup/readiness không? | DB/API health và integration test |
| Có hướng dẫn chọn từng service khi debug? | Lệnh targeting cụ thể, hiểu dependency behavior |
| Có cần nhiều profile trên cùng service? | Nếu có, hiểu đó là OR, không phải AND |
| Có runbook dừng/khôi phục? | Có, không nhầm `restart` với chọn profile |

Với module `DEVOPS_DOCKER_COMPOSE`, checklist giúp đảm bảo các service, network, volume, biến môi trường, secrets và healthcheck được sử dụng **phù hợp mục đích**, nhưng chỉ có một tập cấu hình lõi dễ tái tạo.

## 17. Câu hỏi và bài tập thực hành

**Bài 1 — Nhận diện core/optional.** Một ứng dụng có API, PostgreSQL, Adminer và một container backup one-off. Service nào nên không có `profiles`? Service nào nên thuộc `dev` hoặc `ops`? Giải thích.

**Bài 2 — Dự đoán hành vi.** Trong cấu hình có `api` không profile, `devshell` và `adminer` cùng `profiles: [dev]`. So sánh `docker compose up -d`, `docker compose --profile dev up -d` và `docker compose up -d devshell`.

**Bài 3 — Một service nhiều profile.** `inspector.profiles: [dev, ops]` có yêu cầu cùng bật dev và ops mới chạy không? Nếu mục tiêu là hạn chế người có quyền dùng inspector, profile có giải quyết được không?

**Bài 4 — COMPOSE_PROFILES.** Viết cách bật profile dev bằng Bash và PowerShell, rồi cách xóa biến sau khi sử dụng. Vì sao biến tồn tại trong shell có thể làm những lần `up` sau bất ngờ bật thêm dịch vụ?

**Bài 5 — Depends_on hợp lệ.** Vì sao một service core `api` có `depends_on: [mock]` trong khi `mock` chỉ thuộc dev profile là rủi ro? Đề xuất cách sửa mà không buộc production cần một mock service.

**Bài 6 — One-off test.** Viết lệnh chạy `integration-test` một lần sau khi API/DB đã khỏe, nhận exit code và xóa container test. Vì sao `up -d` không phải cách tốt nhất để kiểm soát pass/fail trong CI?

**Bài 7 — Full-stack test.** Viết lệnh bật profile test, dùng `--exit-code-from integration-test` để CI nhận exit code và dừng các service liên quan khi job hoàn tất. Giải thích khi nào không nên chạy kiểu này trên stack dev đang được dùng chung.

**Bài 8 — Thực hành lab.** Tạo tất cả tệp ở mục 8. Chạy `docker compose up -d` khi không có `COMPOSE_PROFILES`, ghi lại service đang chạy; bật `dev`, kiểm tra API qua Nginx proxy và so sánh kết quả.

**Bài 9 — Network và ports.** Vì sao devshell dùng `http://api:8000/live` thay vì `http://api:8088/live`? Khi không bật dev, API còn truy cập được từ container trong network phù hợp không?

**Bài 10 — Adminer và security.** Nêu ba rủi ro nếu Adminer bị bật nhầm trong môi trường vận hành. Vì sao `profiles: [dev]` và `127.0.0.1` chưa đủ thay cho authentication và quyền truy cập Docker?

**Bài 11 — Ops workflow.** Chạy `diagnostics` một lần, kiểm tra DNS và HTTP rồi nhận mã thoát. Vì sao không nên ép job diagnostics chạy mãi bằng `restart: always`?

**Bài 12 — Profile không tách dữ liệu.** Khi chạy `--profile test` trên cùng project với dev, liệu `pgdata` có tự đổi thành một volume mới không? Nếu test cần dữ liệu riêng, bạn sẽ dùng `-p` và cơ chế seed/cleanup thế nào?

**Bài 13 — Profile hay override file.** Muốn Adminer chỉ có trong dev và muốn API đổi `LOG_LEVEL` ở CI, bạn sẽ dùng `profiles` hay file `-f` cho từng yêu cầu? Viết một cặp lệnh minh họa.

**Bài 14 — Lỗi dependency.** Một test service thuộc `test` phụ thuộc mock thuộc `ops`, nhưng bạn chỉ bật test. Hãy giải thích mô hình có thể không nhất quán thế nào và cách thiết kế lại.

**Bài 15 — CI song song.** Hai job dùng `-p` khác nhau nhưng đều bật dev và publish port 8088 trên cùng Engine. Vì sao còn xung đột? Đề xuất cách không publish host port cho test.

**Bài 16 — Lifecycle.** Khi đã bật dev và sau đó chạy lệnh không profile, những container dev được tạo trước đó có chắc tự bị xóa không? Hãy nêu cách quan sát state và dọn đúng project mà không xóa `pgdata`.

**Bài 17 — Review profile.** Viết checklist tối thiểu để một teammate lần đầu dùng module biết: chạy core, bật dev, chạy test one-off, chạy ops diagnostics, xem logs/ps và dọn an toàn.

**Bài 18 — Kịch bản sự cố.** CI báo pass nhưng người dùng phát hiện integration-test thực tế chưa được chạy. Hãy điều tra `COMPOSE_PROFILES`, `--profile test`, lệnh `up -d`/`run`, exit code và log. Nêu thay đổi cần có để pipeline fail đúng khi smoke test fail.

**Tiêu chí hoàn thành:** Bạn biết giữ core **không profile**, thiết kế dev/test/ops theo mục đích, phân biệt profile activation với service targeting, đảm bảo dependency graph hợp lệ, chạy one-off job bằng lệnh có exit code và chứng minh stack core vẫn hoạt động khi tắt các công cụ tùy chọn.

## Kết luận

Docker Compose profiles là cách gọn gàng để **chọn nhóm service theo mục đích** mà không cần sao chép toàn bộ stack cho phát triển, kiểm thử và vận hành. Thiết kế dễ dùng thường có **API/DB lõi không gắn profile**, `dev` cho proxy/UI/debug shell, `test` cho job kiểm thử có exit code và `ops` cho diagnostics một lần. `--profile` và `COMPOSE_PROFILES` kích hoạt nhóm; việc **chọn trực tiếp một service** chỉ nhắm service đó và các phụ thuộc cần thiết, không mặc nhiên bật mọi service cùng profile. Đặc biệt, `depends_on` phải phù hợp với tập service đang được chọn. Profile **không tự đổi cấu hình hoặc tách dữ liệu**, không phải cơ chế phân quyền và không thay healthcheck/secret/network segmentation. Khi kết hợp profile đúng với project name, file override, healthcheck, named volume và CI cleanup, nhóm có một stack Docker Compose có thể tái tạo, dễ thao tác và ít rủi ro bật nhầm công cụ tùy chọn.
