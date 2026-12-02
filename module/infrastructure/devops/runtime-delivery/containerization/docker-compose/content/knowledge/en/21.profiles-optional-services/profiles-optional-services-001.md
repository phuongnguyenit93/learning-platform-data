# Hiểu profile dùng để chọn nhóm service cần kích hoạt

> **Chương:** Profiles và dịch vụ tùy chọn  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; xây dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một dự án thường có **nhóm service cốt lõi** luôn cần khi phát triển hoặc kiểm thử: API, database, message broker và worker chính. Nhưng không phải lúc nào cũng cần khởi động công cụ xem database, dashboard giám sát, bộ thu metrics, trình debug, seed dữ liệu mẫu hoặc test runner. Nếu đưa mọi service vào một lệnh `docker compose up -d`, stack có thể chậm, dùng thêm RAM/CPU, đụng cổng và vô tình kích hoạt công cụ không phù hợp ở môi trường khác.

Docker Compose cung cấp **profiles** để đánh dấu các **service tùy chọn**. Service **không có** `profiles` tham gia mô hình mặc định; service **có** `profiles` thường chỉ được chọn khi profile tương ứng được bật hoặc khi service đó được chỉ định đích danh theo hành vi CLI hỗ trợ. Nhờ vậy một file Compose có thể mô tả cả stack cơ bản lẫn nhóm công cụ theo nhu cầu mà không phải duy trì nhiều file cấu hình giống nhau.

Tuy nhiên, profile không phải permission, không phải môi trường bảo mật, không tự quản lý vòng đời của container đã chạy trước đó và **không tự sửa mọi quan hệ `depends_on`**. Bài này đi từ ngữ nghĩa cơ bản tới bảng tình huống, thao tác CLI và bài lab Alpine có thể chạy được.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài học, bạn có thể:

1. Giải thích trường `services.<name>.profiles` và phân biệt service **mặc định** với service **tùy chọn**.
2. Bật một hoặc nhiều profile qua `--profile` và `COMPOSE_PROFILES`; dự đoán service nào thuộc mô hình đang kích hoạt.
3. Hiểu rằng service có nhiều profile sử dụng điều kiện **OR**: chỉ cần **một** profile khớp để được kích hoạt.
4. Phân biệt **bật profile toàn project** với **gọi đích danh một service** qua `up SERVICE` hoặc `run SERVICE`.
5. Thiết kế dependency graph hợp lệ giữa service lõi và service tùy chọn; nhận diện lỗi khi service cần thiết bị profile tắt loại khỏi mô hình.
6. Dùng `docker compose config --profiles`, `config --services`, `ps` và `logs` để chẩn đoán vì sao một service không được chọn.
7. Thực hành stack gồm service lõi, công cụ debug, metrics, audit và test job, không cần credential hay ứng dụng production.
8. Áp dụng profiles vào phát triển, CI, integration test và bảo mật vận hành mà không nhầm chúng với nhiều project hoặc bộ điều phối quyền truy cập.

**Yêu cầu:** Docker Engine hoặc Docker Desktop đang chạy, Compose V2 có sẵn:

```bash
docker compose version
docker version
```

Lab dùng Linux image `alpine:3.20`; lần đầu có thể cần tải image từ registry. Các ví dụ CLI mặc định dùng Bash, trừ khi ghi rõ PowerShell.

## 2. Vì sao cần profiles?

Giả sử một hệ thống có:

```text
Ứng dụng cần mỗi ngày:
  api --------> db
   |
   +---------> queue
   |
  worker ----> db/queue

Chỉ cần khi phát triển hoặc chẩn đoán:
  admin-ui    (giao diện kiểm tra DB)
  debug-cli   (công cụ truy vấn trong network)

Chỉ cần khi quan sát hệ thống:
  metrics
  dashboard

Chỉ cần trong integration test:
  smoke-test
  seed-demo
```

Nếu các service tùy chọn cùng chạy mặc định, bạn có thể phải duy trì thêm port, volume, tài nguyên và secrets dù không sử dụng đến. Một file Compose có các profile `debug`, `observability`, `test` giúp bạn giữ **stack lõi nhỏ**, rồi chọn thêm phần cần thiết theo phiên làm việc.

**Mô hình tư duy:**

```text
compose.yaml
  |
  +-- service không có profiles --> thuộc cấu hình mặc định
  |
  +-- service profiles: [debug] --> chỉ được chọn khi cần debug
  |
  +-- service profiles: [metrics] --> chỉ được chọn khi cần metrics
  |
  +-- service profiles: [test] --> chỉ được chọn khi chạy kiểm thử
```

Profiles là **bộ lọc lựa chọn service**, không phải công cụ thay đổi nội dung của một service theo môi trường. Muốn đổi image, port, volume hoặc biến môi trường theo dev/staging/prod, có thể cần Compose override files, nội suy biến hoặc cơ chế triển khai khác.

## 3. Khai báo profile đúng chỗ

### 3.1. Service lõi không cần trường `profiles`

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]

  db:
    image: postgres:16-alpine
    # Trong thực tế phải cấu hình password, volume và healthcheck.
```

Hai service trên **không có** trường `profiles`, vì vậy được chọn trong một lệnh `docker compose up -d` bình thường (khi bạn không nhắm riêng một service và mô hình hợp lệ). Khi thêm `--profile debug`, chúng **vẫn** thuộc tập service được phép dùng; bật profile không vô hiệu hóa các service mặc định.

### 3.2. Service tùy chọn khai báo `profiles` là danh sách

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]

  debug:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles:
      - debug

  metrics:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles: ["observability"]
```

Lệnh `docker compose up -d` không tự khởi động `debug` hay `metrics` chỉ vì chúng được khai báo trong cùng `compose.yaml`. Khi bật `debug`, Compose đưa service `debug` vào mô hình được kích hoạt; khi bật `observability`, service `metrics` được đưa vào.

**Ghi nhớ:** `profiles` là **thuộc tính của từng service**. Bạn không cần khai báo danh sách profile ở top-level của file Compose như với `volumes` hoặc `networks`. Tên profile nên gọn, ổn định, không chứa khoảng trắng và tuân thủ định dạng tên profile được Compose Specification hỗ trợ.

### 3.3. Một service có nhiều profile: điều kiện OR

```yaml
services:
  audit:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles: ["debug", "observability"]
```

Service `audit` được đưa vào mô hình khi **`debug` HOẶC `observability`** được kích hoạt. Không cần bật cả hai cùng lúc.

| Profile được bật | `audit` có đủ điều kiện tham gia? |
|---|---|
| Không bật profile nào | **Không** |
| `debug` | **Có** |
| `observability` | **Có** |
| Cả `debug` và `observability` | **Có** |
| Chỉ `test` | **Không** |

Nếu một tác vụ thực sự cần **đồng thời hai điều kiện** (AND), không thể hiện yêu cầu đó chỉ bằng `profiles: ["debug", "observability"]`. Hãy mô hình hóa điều kiện bằng service/ứng dụng/CI và các kiểm tra thích hợp thay vì dùng sai ngữ nghĩa profiles.

## 4. Ba cách kích hoạt service tùy chọn

### 4.1. Bật bằng `--profile`

```bash
# Chỉ các service mặc định:
docker compose up -d

# Thêm các service thuộc profile debug:
docker compose --profile debug up -d

# Thêm hai nhóm:
docker compose --profile debug --profile observability up -d
```

Đặt `--profile` **trước** subcommand `up` vì đây là tùy chọn của `docker compose`. Mỗi lần gọi lệnh có thể kích hoạt một hoặc nhiều profile, và service được chọn khi **ít nhất một profile** của nó khớp. Bật `debug` không tự bật `observability` trừ khi có service được gắn cả hai profile như `audit`.

### 4.2. Bật qua biến `COMPOSE_PROFILES`

Trên Bash:

```bash
COMPOSE_PROFILES=debug docker compose up -d
COMPOSE_PROFILES=debug,observability docker compose up -d
```

Trên PowerShell:

```powershell
$env:COMPOSE_PROFILES = "debug,observability"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
```

`COMPOSE_PROFILES` cho phép khai báo danh sách profile ngăn bằng dấu phẩy. Đây là biến cấu hình của **Compose CLI**, không có nghĩa Compose sẽ tự cấp biến `COMPOSE_PROFILES` cho mọi container.

Nếu một terminal hoặc CI runner đang đặt `COMPOSE_PROFILES`, lệnh `docker compose up -d` có thể khởi động thêm service dù bạn **không gõ `--profile`**. Trong môi trường sử dụng `.env` hoặc nhiều file env, cần biết biến này được cấp từ đâu. Không đặt profile debug/observability chứa công cụ nhạy cảm vào default env của production mà không chủ đích.

### 4.3. Gọi đích danh một service đã gắn profile

```bash
docker compose up -d debug
docker compose run --rm smoke
```

Khi **nhắm đích danh** một service có profile trong các lệnh hỗ trợ như `up SERVICE` hoặc `run SERVICE`, Compose có thể chạy service đó **mà không cần bật profile bằng `--profile`**.

Điểm rất dễ nhầm: hành vi này **không có nghĩa** Compose đồng thời khởi động **mọi service khác cùng profile**. Lệnh nhắm service chỉ khởi động service được chỉ định cùng những dependency mà Compose cần xử lý. Bật profile và nhắm đích danh service là **hai kiểu chọn khác nhau**.

Ví dụ, `debug` và `audit` cùng thuộc profile `debug`:

- `docker compose --profile debug up -d`: chọn tất cả các service thuộc profile `debug` (cộng service mặc định).
- `docker compose up -d debug`: chỉ nhắm `debug` và các dependency cần thiết, **không tự khởi động `audit`** chỉ vì cùng profile.

Khi service được nhắm đích danh có `depends_on`, các dependency vẫn phải được giải quyết và sẵn sàng theo các điều kiện được cấu hình. Đừng dựa vào một profile bị tắt để “bỏ qua” dependency bắt buộc.

### 4.4. Bật tất cả profiles khi thật sự cần

Trên các phiên bản Docker Compose V2 hỗ trợ wildcard, có thể dùng:

```bash
docker compose --profile "*" up -d
```

Lệnh bật tất cả các nhóm tùy chọn. **Không** dùng nó làm lệnh mặc định trong CI/production khi project có test runner, debug tools, service publish port hoặc job gây tác động dữ liệu. Việc chọn tất cả profile còn có thể khởi chạy những service one-shot không mong muốn.

## 5. Bảng dự đoán service được chọn

Xét mô hình:

| Service | `profiles` | Vai trò |
|---|---|---|
| `core` | Không có | Service lõi |
| `debug` | `["debug"]` | Công cụ debug |
| `metrics` | `["observability"]` | Công cụ metrics |
| `audit` | `["debug", "observability"]` | Công cụ dùng được ở hai ngữ cảnh |
| `smoke` | `["test"]` | Job kiểm thử hữu hạn |

Giả sử không có lệnh nhắm riêng service, tập service **được chọn vào mô hình** là:

| Lệnh | Service được chọn |
|---|---|
| `docker compose up -d` | `core` |
| `docker compose --profile debug up -d` | `core`, `debug`, `audit` |
| `docker compose --profile observability up -d` | `core`, `metrics`, `audit` |
| `docker compose --profile test up -d` | `core`, `smoke` |
| `docker compose --profile debug --profile test up -d` | `core`, `debug`, `audit`, `smoke` |
| `docker compose up -d debug` | `debug` và dependency bắt buộc của `debug`, ở đây có `core` |
| `docker compose run --rm smoke` | One-off `smoke` và dependency cần thiết, không tự start `debug`/`metrics` |

**Lưu ý về bảng:**

- “Được chọn vào mô hình” và “đang running” là **hai khái niệm khác nhau**. Service one-shot như `smoke` có thể được chọn rồi chạy xong ở trạng thái `exited (0)`.
- Lệnh `up -d SERVICE`/`run SERVICE` có phạm vi service cụ thể, nên không nhất thiết khởi chạy toàn bộ các service khác dù profile của chúng đang được kích hoạt.
- Trạng thái service đã chạy từ **lệnh trước** có thể vẫn tồn tại. Bảng nói về **service mà lần lệnh hiện tại chọn**, không phải cam kết Compose sẽ tự stop mọi container từng được tạo ở các lượt trước.
- Kết quả cuối cùng còn phụ thuộc `depends_on`, lựa chọn `--no-deps`, trạng thái container và cấu hình đặc thù. Luôn xác minh thay vì coi profile là bộ dọn tài nguyên.

## 6. Profiles và `depends_on`: phần dễ cấu hình sai nhất

### 6.1. Hướng phụ thuộc nên đi từ optional tới core

Một service debug thường cần ứng dụng/database đã chạy:

```yaml
services:
  db:
    image: postgres:16-alpine
    # DB env, volume, healthcheck...

  inspector:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      - db
```

Đây là mô hình hợp lý: `db` là thành phần mặc định, còn `inspector` chỉ được bật khi cần. Bật hoặc nhắm `inspector` không biến `db` thành service tùy chọn.

### 6.2. Tránh để service mặc định phụ thuộc bắt buộc vào service bị tắt

Ví dụ **có rủi ro invalid model**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    depends_on:
      - debug_helper

  debug_helper:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles: ["debug"]
```

Nếu chạy `docker compose up -d` mà **không bật `debug`**, `debug_helper` bị lọc khỏi tập service được kích hoạt nhưng `api` vẫn đòi nó như dependency bắt buộc. Compose có thể báo mô hình **không hợp lệ** vì dependency được tham chiếu không có trong mô hình đang áp dụng.

Đừng giải quyết bằng cách thêm `required: false` bừa bãi nếu API thực sự không thể hoạt động thiếu dependency. Hãy thiết kế lại:

- Nếu helper **thật sự bắt buộc**, bỏ profile khỏi helper, hoặc đặt cả nhóm chỉ chạy trong một chế độ được chọn phù hợp.
- Nếu helper **chỉ để debug**, thay hướng phụ thuộc: helper tùy chọn phụ thuộc vào API, không bắt API phụ thuộc helper.
- Nếu một cấu hình chỉ dành cho môi trường test thực sự cần dependency khác, cân nhắc file override/mô hình môi trường riêng và kiểm tra với `docker compose config`.

### 6.3. Hai service có profile không giao nhau

```yaml
services:
  migration:
    image: alpine:3.20
    command: ["sh", "-c", "echo MIGRATION_ONLY_DEMO"]
    profiles: ["bootstrap"]

  smoke:
    image: alpine:3.20
    command: ["sh", "-c", "echo TEST_ONLY_DEMO"]
    profiles: ["test"]
    depends_on:
      migration:
        condition: service_completed_successfully
```

Khi chỉ bật `test`, service `smoke` được chọn nhưng `migration` có thể bị loại vì nó chỉ thuộc `bootstrap`. Compose không có nghĩa vụ tự kích hoạt mọi profile khác khi thấy tham chiếu như thế; mô hình có thể **invalid**.

Giải pháp phải dựa vào yêu cầu thật:

- Nếu migration **luôn bắt buộc** trước kiểm thử, có thể để migration không gắn profile (và kiểm soát tác động của nó theo vòng đời).
- Nếu cả hai chỉ thuộc một test flow, gắn chúng vào profile chung phù hợp.
- Nếu cần đồng thời `test` và `bootstrap`, chạy lệnh bật rõ cả hai và xác minh mô hình.
- Trong CI, có thể tách migration command và test command thành các bước có kiểm tra exit code, thay vì dùng profile như cơ chế điều phối.

### 6.4. `depends_on` là đồ thị phụ thuộc, không phải cơ chế kích hoạt profile tùy tiện

Trong một service optional được chọn, dependency phải tồn tại trong mô hình và đáp ứng `condition` tương ứng:

```yaml
services:
  core:
    image: alpine:3.20
    command: ["sleep", "3600"]
    healthcheck:
      test: ["CMD-SHELL", "true"]

  smoke:
    image: alpine:3.20
    command: ["sh", "-c", "echo SMOKE_OK"]
    profiles: ["test"]
    depends_on:
      core:
        condition: service_healthy
```

`smoke` chỉ chạy sau khi `core` được coi là healthy trong luồng Compose xử lý dependency. Nhưng `profiles` **không thay** `service_healthy` bằng readiness và `service_healthy` cũng **không tự bật** một profile đang bị loại. Hai cơ chế giải quyết **hai bài toán khác nhau**.

## 7. Chọn nhóm service mà không nhân bản Compose file

Một cấu trúc phổ biến:

```text
compose.yaml
  core services (không profile):
    api
    database
    queue
    worker

  profile debug:
    db-admin
    diagnostic-shell

  profile observability:
    metrics-exporter
    dashboard

  profile test:
    smoke-test
    test-fixtures
```

**Ưu điểm:**

- File Compose thể hiện một đồ thị dịch vụ cùng network/volume/secret, bớt lặp cấu hình giữa các bản dev/debug/test.
- Người học và CI dễ chọn nhóm công cụ theo mục đích.
- Không ép mỗi developer chạy thêm dịch vụ quan sát hoặc debug trong phiên làm việc bình thường.

**Giới hạn:**

- Profile chỉ **bật/tắt việc chọn service**; không thay đổi `image`, `ports`, `environment` của service lõi theo môi trường.
- Service tùy chọn khi được bật vẫn có thể tham gia network project, mount volume, nhận secret theo khai báo và publish port; profile **không là sandbox**.
- Lệnh bật profile trong một project không tạo cluster/project độc lập. Service lõi, volume và mạng có thể được dùng chung giữa các lượt chạy.
- Với nhiều CI job cùng host, phải quản lý **project name** và dữ liệu/cổng riêng; hai profile khác nhau không ngăn các job truy cập cùng database nếu cùng dùng project/storage.

### 7.1. Khi nào nên tách thành file Compose khác?

Nếu môi trường production phải **không chứa** cấu hình debug/port/credential trong mô hình được ship, nếu cần hạ tầng hoàn toàn khác, hoặc nếu cần áp policy độc lập, việc dùng các file override `-f`, dự án tách biệt hoặc hệ thống triển khai riêng thường rõ ràng hơn.

Profiles rất hợp cho **service tùy chọn cùng một ứng dụng**, nhưng không phải thay thế toàn bộ quy trình quản trị nhiều môi trường và quyền truy cập.

## 8. Bài thực hành: bật/tắt nhóm debug, observability và test

Lab chỉ dùng `alpine:3.20`. Không chạy database thật, không publish port host, không cấp secrets và không yêu cầu sửa application code. Mục tiêu là quan sát **service selection**, `depends_on` và vòng đời lệnh.

### 8.1. Chuẩn bị

Tạo thư mục riêng:

```text
compose-profiles-lab/
  compose.yaml
```

Trên Bash:

```bash
mkdir -p compose-profiles-lab
cd compose-profiles-lab
```

Trên PowerShell, có thể dùng `New-Item -ItemType Directory -Force compose-profiles-lab` rồi `Set-Location compose-profiles-lab`.

### 8.2. Cấu hình `compose.yaml` hoàn chỉnh

```yaml
name: compose-profiles-lab

services:
  core:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        echo CORE_STARTED
        touch /tmp/core-ready
        exec sleep 3600
    healthcheck:
      test: ["CMD-SHELL", "test -f /tmp/core-ready"]
      interval: 2s
      timeout: 2s
      retries: 5
      start_period: 2s

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    depends_on:
      core:
        condition: service_healthy
    command: ["sh", "-c", "echo DEBUG_STARTED; exec sleep 3600"]

  metrics:
    image: alpine:3.20
    profiles: ["observability"]
    depends_on:
      core:
        condition: service_healthy
    command: ["sh", "-c", "echo METRICS_STARTED; exec sleep 3600"]

  audit:
    image: alpine:3.20
    profiles: ["debug", "observability"]
    depends_on:
      core:
        condition: service_healthy
    command: ["sh", "-c", "echo AUDIT_STARTED; exec sleep 3600"]

  smoke:
    image: alpine:3.20
    profiles: ["test"]
    depends_on:
      core:
        condition: service_healthy
    command: ["sh", "-ec", "nslookup core >/dev/null; echo SMOKE_OK"]
    restart: "no"
```

**Vì sao ví dụ này dễ kiểm chứng?**

- `core` không có `profiles`, được chọn mặc định. Nó tạo file marker để healthcheck đạt healthy, sau đó giữ process sống.
- `debug` và `metrics` dùng profile riêng, mỗi service phụ thuộc `core` đã healthy.
- `audit` gắn **hai profile**, giúp chứng minh điều kiện OR.
- `smoke` là job **hữu hạn**; dùng công cụ `nslookup` có trong BusyBox của Alpine để kiểm tra khả năng phân giải tên service `core` trên network Compose rồi thoát 0.
- `smoke` có `restart: "no"` để một lần kiểm thử thành công không tự chạy lặp vô hạn.
- Các service `sleep 3600` phục vụ quan sát ngắn; sau khoảng một giờ, process có thể thoát, nên bài lab không được coi là daemon production lâu dài.
- Cấu hình không có `ports`, `secrets` hoặc volume dữ liệu nghiệp vụ; có thể dùng trên môi trường thử nghiệm tách biệt.

### 8.3. Kiểm tra danh sách profile và mô hình mặc định

```bash
docker compose config --quiet
docker compose config --profiles
docker compose config --services
```

Kỳ vọng `config --profiles` cho biết các profile được **khai báo**: `debug`, `observability` và `test`. Lệnh này không có nghĩa tất cả chúng đều đã được kích hoạt.

Trong ngữ cảnh không bật profile, `config --services` thể hiện các service của mô hình đang áp dụng; với Compose V2 hiện hành trong điều kiện không có biến profile từ môi trường, bạn nên thấy `core`. So sánh với:

```bash
docker compose --profile debug config --services
docker compose --profile observability config --services
docker compose --profile test config --services
```

Bạn có thể quan sát dịch chuyển từ `core` sang `core + debug + audit` hoặc `core + metrics + audit`; đừng nhầm output cấu hình với trạng thái container đã được tạo.

Nếu kết quả không đúng kỳ vọng, kiểm tra `COMPOSE_PROFILES` được đặt trong shell hoặc cấu hình env của Compose hay không, đồng thời xác nhận bạn đang dùng đúng `compose.yaml` và project.

### 8.4. Khởi động mặc định: chỉ service lõi

```bash
docker compose up -d
docker compose ps -a
docker compose logs --no-color core
```

Kỳ vọng `core` được tạo và chạy; `debug`, `metrics`, `audit`, `smoke` không được tự khởi động. Có thể `core` ban đầu ở trạng thái `starting` trước khi healthcheck đạt `healthy`.

Lệnh trên **không phải thao tác xóa các service không thuộc profile** nếu bạn đã chạy chúng từ phiên trước. Hãy bắt đầu với lab mới để quan sát chính xác hoặc xác minh trạng thái cũ bằng `ps -a`.

### 8.5. Bật profile debug: service có hai profile cũng được chọn

```bash
docker compose --profile debug up -d
docker compose --profile debug ps -a
docker compose --profile debug logs --no-color debug audit
```

Kỳ vọng:

- `core` vẫn là thành phần chung.
- `debug` được chọn vì có profile `debug`.
- `audit` **cũng** được chọn vì danh sách `["debug", "observability"]` chỉ cần khớp một phần tử.
- `metrics` không được chọn vì chỉ thuộc `observability`.
- `smoke` không được chọn vì chỉ thuộc `test`.

Đây là minh họa trực tiếp rằng **một service có nhiều profile là OR, không phải AND**.

### 8.6. Quan sát targeting: gọi riêng debug không bật audit

Dừng những service tùy chọn đã chạy để tạo tình huống rõ ràng:

```bash
docker compose --profile debug stop debug audit
docker compose --profile debug ps -a
```

Sau đó gọi đích danh `debug` nhưng không truyền `--profile`:

```bash
docker compose up -d debug
docker compose --profile debug ps -a
```

Kỳ vọng `debug` được start lại; `core` là dependency cần thiết, còn `audit` vẫn dừng vì **không phải target** và không phải dependency của `debug`. Việc `audit` có cùng profile không khiến lệnh nhắm `debug` khởi động nó.

Trạng thái “đã stop” của `audit` vẫn có thể được hiển thị nếu bạn gọi `ps -a` với profile tương ứng. Điều quan trọng là so sánh `Status`, không chỉ đếm tên service.

### 8.7. Bật nhóm observability

```bash
docker compose --profile observability up -d
docker compose --profile observability ps -a
docker compose --profile observability logs --no-color metrics audit
```

Kỳ vọng `metrics` và `audit` được chọn. `debug` không thuộc profile `observability` nhưng **container debug từ lượt trước không nhất thiết tự bị stop/xóa**. Nếu không muốn dùng nó nữa:

```bash
docker compose --profile debug stop debug
```

Hãy **chủ động** dừng service không cần thiết. Không giả định việc đổi từ profile `debug` sang `observability` tạo một thao tác “swap toàn bộ stack”.

### 8.8. Chạy test one-shot bằng tên service

`smoke` thuộc profile `test` nhưng có thể được gọi trực tiếp:

```bash
docker compose run --rm smoke
```

Kỳ vọng in:

```text
SMOKE_OK
```

Lệnh tạo **one-off container** cho `smoke`, thực hiện command rồi xóa nó khi hoàn tất. Compose cũng có thể khởi động dependency cần thiết như `core`. Các service `debug`, `metrics`, `audit` không tự chạy chỉ vì `smoke` được nhắm đích danh.

Đây là cách hữu ích để chạy công cụ chẩn đoán, kiểm thử smoke hoặc một job thủ công **mà không bật cả nhóm test**. Tuy nhiên, `run --rm` không bảo đảm lệnh chỉ chạy một lần trong lịch sử; người dùng/CI có thể gọi lại, nên tác vụ có side effect vẫn cần idempotency.

### 8.9. Nếu muốn bật test profile cho cả nhóm

```bash
docker compose --profile test up -d
docker compose --profile test ps -a
docker compose --profile test logs --no-color smoke
```

Lúc này `smoke` được chọn trong lượt `up`. Vì command hữu hạn, container của `smoke` có thể **exited (0)** dù `core` vẫn running. `up -d` không phải cách tốt nhất để CI lấy exit code của job và quyết định pass/fail.

Nếu CI cần trả exit code của một service test và dừng các service còn lại khi job kết thúc, có thể cân nhắc:

```bash
docker compose --profile test up --abort-on-container-exit --exit-code-from smoke
```

Chỉ dùng lệnh trên ở project test **riêng**: nó điều phối dừng các container trong stack khi một container kết thúc và trả exit code của `smoke` theo tùy chọn; không sử dụng trong project đang phục vụ người dùng khác. Nếu `smoke` đã exited từ lượt trước, hãy kiểm tra trạng thái/recreate khi muốn chạy lại test thay vì mặc nhiên tin `up` luôn rerun một container đã hoàn tất.

### 8.10. Dọn bài lab an toàn

```bash
docker compose --profile debug --profile observability --profile test down
```

Đây là một **project lab không có volume dữ liệu quan trọng**; lệnh `down` dừng/xóa container và network thuộc Compose project theo phạm vi hỗ trợ của Compose. Không thêm `-v` theo thói quen ở dự án có database/named volume.

Quan trọng: `docker compose --profile debug down` **không phải** cách an toàn để “chỉ tắt nhóm debug” khi cùng project có service lõi đang được dùng; `down` là thao tác cấp **project**. Để dừng riêng optional services, dùng `stop debug audit` hoặc quy trình vận hành được thiết kế cho service đó.

## 9. Profile và vòng đời tài nguyên: chọn khác với dọn

Profiles được đánh giá khi Compose giải quyết mô hình/lệnh, không phải một policy liên tục bảo đảm service sẽ tự stop khi profile “không còn được bật”.

Hãy hình dung chuỗi thao tác:

```bash
docker compose --profile debug up -d
docker compose up -d
```

Lệnh thứ hai không có `--profile debug`, nhưng **điều đó không tạo cam kết** container `debug` đã chạy trước sẽ tự dừng. Với Compose, việc project chứa container từ những lần chạy khác nhau là trạng thái cần theo dõi; hãy dùng `ps -a` và thao tác stop/remove có chủ đích.

### 9.1. Những gì profiles không làm

| Kỳ vọng sai | Thực tế |
|---|---|
| “Tắt profile trong lệnh mới sẽ kill mọi service trước đó thuộc profile” | Không có cam kết như vậy; kiểm tra và stop cụ thể |
| “Profile debug tạo network và volume riêng” | Không tự tạo cách ly project; các service có thể dùng chung network/volume đã cấu hình |
| “Bật profile metrics tự tắt debug” | Không phải cơ chế thay thế service đã chạy |
| “Gắn profile test thì job chỉ chạy đúng một lần” | Profile chỉ chọn service; lần chạy lại phụ thuộc lifecycle và command |
| “Dùng `down` với profile debug chỉ xóa debug” | `down` là thao tác project, có thể ảnh hưởng service lõi |
| “Profile không bật tức là không còn credential hay artifact ở host” | File env/secret nguồn, volume, image và log có thể vẫn tồn tại |

### 9.2. Project name mới tạo ranh giới tài nguyên quan trọng hơn profile

Khi cần hai môi trường test độc lập trên một Docker Engine:

```bash
docker compose -p integration-a --profile test up -d
docker compose -p integration-b --profile test up -d
```

Hai project name khác nhau giúp Compose phân tách phần lớn tên resource project-scoped. Nhưng nếu cả hai cấu hình cùng publish một host port cố định, dùng cùng bind mount host path, cùng external volume hoặc cùng external network, chúng **vẫn có thể xung đột/chia sẻ**.

**Lưu ý lab:** File `compose.yaml` ở phần trước có `name: compose-profiles-lab`. Tùy chọn `-p` trên CLI có ưu tiên đặt tên project cho lần gọi lệnh. Trong CI phải dùng đúng project name ở mọi bước create/log/cleanup và không vô tình dọn project khác.

## 10. Bảo mật: profile không phải permission boundary

Một service gắn `profiles: ["debug"]` có thể chứa shell chẩn đoán, web admin UI hoặc khả năng đọc volume/database. Nếu người có quyền chạy `docker compose --profile debug up` hoặc `docker compose up debug`, họ vẫn có thể kích hoạt nó.

### 10.1. Không dùng profile để kiểm soát bí mật

Ví dụ **rủi ro**:

```yaml
services:
  debug:
    image: alpine:3.20
    profiles: ["debug"]
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    # Mount Docker socket cấp quyền rất mạnh đối với daemon,
    # không được xem là an toàn chỉ vì service thuộc profile debug.
```

Một profile bị tắt trong lượt `up` mặc định **không biến quyền truy cập Docker socket thành an toàn**. Khi service được kích hoạt, nó có thể có quyền rất rộng. Chỉ mount socket hoặc host paths nhạy cảm nếu có cơ chế ủy quyền, cô lập và kiểm toán được phê duyệt; trong nhiều trường hợp tốt hơn là không mount chúng.

### 10.2. Cổng và network vẫn cần review

Nếu optional admin UI publish `0.0.0.0:8080:80`, việc bật profile có thể mở cổng đó trên host. Cần xét firewall và chính sách bind address. Với công cụ dev chỉ phục vụ local, cân nhắc giới hạn bind host như `127.0.0.1:8080:80` khi phù hợp:

```yaml
services:
  admin_ui:
    image: example/admin:demo
    profiles: ["debug"]
    ports:
      - "127.0.0.1:8080:80"
```

Đây là ví dụ giải thích an toàn cổng, **không phải image runnable**. Bind localhost không thay thế xác thực ứng dụng hoặc chính sách truy cập mạng khác, và có thể có khác biệt trên Docker Desktop/remote daemon.

### 10.3. File Compose vẫn chứa cấu hình service chưa kích hoạt

Cho dù không chạy service, người có quyền đọc `compose.yaml` vẫn có thể thấy các path, biến môi trường viết trực tiếp, tên secret và image được mô tả. Vì vậy:

- Không hard-code password/token vào YAML hoặc `.env` chỉ vì service đặt trong profile ít dùng.
- Chỉ cấp secrets cho service thật sự cần, có nguyên tắc least privilege.
- Bảo vệ CI runner và Docker daemon; người có quyền điều khiển daemon có thể bật service tùy chọn.
- Không in `docker compose config` nguyên trạng khi file có dữ liệu nhạy cảm đã được nội suy.
- Với production, cân nhắc loại hẳn service debug hoặc dùng cấu hình riêng, thay vì chỉ mặc định không bật profile.

## 11. Profiles trong CI, integration test và job one-shot

Một pipeline có thể cần stack lõi để chạy unit/integration tests, nhưng không cần dashboard observability hoặc admin UI.

### 11.1. Mẫu lựa chọn có kiểm soát

```text
Local development:
  docker compose up -d
  -> Chạy service cốt lõi

Đang chẩn đoán:
  docker compose --profile debug up -d
  -> Thêm công cụ debug cần thiết

Kiểm thử tích hợp:
  docker compose --profile test ...
  -> Kích hoạt test job hoặc gọi đích danh test service

Quan sát:
  docker compose --profile observability up -d
  -> Thêm hệ thống quan sát (nếu resources/ports phù hợp)
```

Trong CI, nên đặt `COMPOSE_PROFILES` và `-p` có chủ đích trong cùng job, kiểm tra `config --quiet` trước `up`, thu logs đã redact rồi cleanup sau khi job hoàn thành.

### 11.2. Đừng để service mặc định phụ thuộc test job tùy chọn

Nếu app luôn phụ thuộc `seed-demo` nhưng `seed-demo` bị loại khi profile test tắt, `docker compose up -d` có thể tạo mô hình không hợp lệ. Chỉ để seed optional nếu app thật sự hoạt động không cần nó. Nếu migration bắt buộc trước API, một one-shot init job **không có profile tùy chọn** với điều kiện `service_completed_successfully` thường rõ ràng hơn.

### 11.3. Test runner cần exit code và tính idempotent

`profiles: ["test"]` chỉ kiểm soát service có được chọn hay không. Nó không bảo đảm:

- Test runner tự được xóa sau khi thành công.
- CI nhận exit code của job khi chạy `up -d`.
- Database test tự được reset giữa hai lần chạy.
- Seed script không gây dữ liệu trùng khi gọi lại.
- Hai CI jobs không dùng chung external DB/volume.

Sử dụng `docker compose run --rm test_service` hoặc `up --exit-code-from test_service` theo mục tiêu, kiểm tra kết quả và có cleanup tách biệt. Một lệnh one-shot có side effect vẫn phải xử lý retry/idempotency như mọi job khác.

## 12. Chẩn đoán vì sao service bị bỏ qua hoặc chạy ngoài ý muốn

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
|---|---|---|
| `docker compose up -d` không tạo `debug` | `debug` có `profiles: ["debug"]` nhưng profile chưa bật | Dùng `--profile debug` hoặc nhắm `up -d debug` |
| Service có hai profile chạy khi mới bật một | Ngữ nghĩa **OR** | Xem danh sách `profiles` của service |
| Gọi `up -d debug` không start `audit` cùng profile | Chỉ target service và dependency, không phải cả nhóm | Dùng `--profile debug up -d` nếu muốn cả nhóm |
| Bật `test` nhưng báo dependency không tồn tại/không được chọn | Dependency nằm trong profile khác đang tắt | Sửa graph hoặc bật đúng các profile |
| Service mặc định không chạy vì phụ thuộc helper tùy chọn | Service mặc định tham chiếu service bị loại | Chuyển helper thành dependency tùy chọn của service debug hoặc sửa kiến trúc |
| Lệnh không có `--profile` vẫn khởi chạy optional service | `COMPOSE_PROFILES` có thể được đặt trong shell/`.env` | Kiểm tra biến cấu hình và mô hình sau resolve |
| Một optional service đã chạy dù profile nay tắt | Container được tạo từ lượt trước, không tự bị stop | `ps -a`, rồi `stop SERVICE` nếu cần |
| `docker compose --profile debug down` làm cả app dừng | `down` ở phạm vi project, không phải stop-only-profile | Tránh dùng `down` chỉ để tắt công cụ debug |
| `docker compose --profile test up -d` xong test exited | Test là job hữu hạn | Xem logs/exit code, dùng `run --rm` hoặc `--exit-code-from` |
| Bật debug gặp port conflict | Optional service publish cổng host đã dùng | Kiểm tra `ports` và port đang chiếm dụng |
| Bật metrics nhưng thiếu RAM | Optional services vẫn tiêu thụ tài nguyên thật | Giới hạn resources, chọn nhóm cần thiết |
| CI job A ảnh hưởng job B dù khác profile | Cùng project name, external volume/network, port hoặc backend | Tách project name/storage và tránh resource cố định chia sẻ |
| Đọc `config --profiles` mà tưởng profile đã active | Lệnh liệt kê profile **được khai báo** | So sánh `config --services` với `--profile` và container state |
| Lệnh gọi cụ thể vẫn không chạy được service | Sai tên service, dependency invalid, source/image/port lỗi | Kiểm tra `config --quiet`, logs, Compose version và graph |

### 12.1. Chuỗi lệnh điều tra an toàn

```bash
docker compose version
docker compose config --profiles
docker compose config --services
docker compose --profile debug config --services
docker compose ps -a
docker compose --profile debug ps -a
```

Khi cần kiểm tra service có được cấp mount, volume hoặc environment đúng hay không, dùng `docker compose config` với nhận thức rằng output có thể chứa **giá trị biến nội suy nhạy cảm**. Không tự upload output này vào CI artifact công khai.

### 12.2. Quy trình quyết định khi gặp “service not found”

```text
docker compose không tìm thấy/chạy được service?
  |
  +-- Tên service có trong compose.yaml đúng project không?
  |      |
  |      +-- Không -> kiểm tra file -f, cwd, tên service
  |      |
  |      +-- Có -> service có profiles không?
  |                  |
  |                  +-- Có -> profile đã bật hoặc service được target?
  |                  |
  |                  +-- Không / đã bật -> kiểm tra depends_on graph
  |                                           |
  |                                           +-- Dependency bị profile tắt?
  |                                           +-- Thiếu healthcheck/readiness?
  |                                           +-- Port/volume/image lỗi?
  |
  +-- Cuối cùng xác minh container thực chạy bằng ps/logs
```

## 13. Những lầm tưởng phổ biến

### 13.1. “Nếu không có profile thì Compose không chạy gì”

Sai. Service **không có** `profiles` được chọn trong mô hình mặc định. Profiles chủ yếu dùng cho **nhóm service tùy chọn**, không phải bắt buộc mọi service phải có nhãn profile.

### 13.2. “Một service cần khớp mọi profile đã khai báo”

Sai. Với `profiles: ["debug", "observability"]`, bật **một trong hai** đã đủ. Đó là **OR**.

### 13.3. “Gọi một service có profile nghĩa là bật cả profile”

Sai về tập service được khởi động. Targeting làm service đích có thể chạy mà không cần truyền profile, nhưng không tự start mọi service khác cùng nhóm. Hãy kiểm tra dependency thật của target.

### 13.4. “Profile tắt thì service đang chạy sẽ tự dừng”

Không có cam kết đó. Container có thể tồn tại từ một lệnh trước; dùng `stop` hoặc quy trình dọn có chủ đích.

### 13.5. “Profiles giải quyết luôn security và multi-environment”

Sai. Service optional vẫn có thể publish port, mount secrets và truy cập network khi chạy; không có permission boundary mới. Khi cần khác biệt lớn về môi trường hoặc yêu cầu bảo mật, dùng Compose override/deploy policy/project isolation phù hợp.

### 13.6. “Chỉ cần profile test là migration chỉ chạy một lần”

Sai. Profile chọn khi nào một service được phép chạy; không cung cấp sổ cái version hoặc đảm bảo exactly-once. Với job khởi tạo, dùng exit code đúng, migration framework và idempotency phù hợp.

## 14. Checklist thiết kế profiles

- [ ] Tôi phân biệt rõ service **lõi** với service **tùy chọn**; service lõi không bị gắn profile chỉ để “đẹp YAML”.
- [ ] Tên profile ngắn, rõ mục đích như `debug`, `observability`, `test`; không dùng tên mơ hồ khó hiểu.
- [ ] Tôi biết `profiles` là danh sách trên **service**, không phải top-level tài nguyên.
- [ ] Tôi hiểu service có nhiều profiles là **OR**, không phải AND.
- [ ] Tôi biết cách bật một hoặc nhiều profile qua `--profile` hoặc `COMPOSE_PROFILES`.
- [ ] Tôi biết biến profile có thể được cấp từ môi trường shell/`.env`, nên kiểm tra trước khi chạy production.
- [ ] Tôi phân biệt `docker compose --profile debug up` với `docker compose up debug`.
- [ ] Tôi đã kiểm tra `depends_on`: service mặc định không bắt buộc phụ thuộc vào service bị profile tắt.
- [ ] Optional service có dependency thật thì dùng `service_healthy` hoặc `service_completed_successfully` khi cần, không chỉ trông vào profile.
- [ ] Tôi không đặt migration bắt buộc vào profile tắt mặc định khiến API không khởi động hợp lệ.
- [ ] Tôi không coi profile là giới hạn quyền: vẫn review `ports`, `secrets`, bind mount và Docker socket.
- [ ] Tôi không coi việc tắt profile trong lệnh mới là thao tác stop những container đã chạy.
- [ ] Tôi không dùng `down` như lệnh chỉ xóa một nhóm optional; hiểu nó có phạm vi project.
- [ ] Tôi tách project name, volumes, host ports và nguồn dữ liệu khi CI jobs cần cô lập.
- [ ] Tôi đã kiểm tra `docker compose config --quiet`, `config --profiles`, `config --services` và trạng thái thực `ps -a`.
- [ ] Với test runner one-shot, tôi thu exit code đúng cách và xử lý retry/idempotency, không chỉ `up -d`.
- [ ] Tôi có quy trình cleanup an toàn, không chạy `down -v` hoặc prune trên Docker Engine dùng chung khi chưa kiểm tra.

**Câu hỏi tự kiểm tra**

1. Một service không khai báo `profiles` có được chọn khi chạy `docker compose up -d` không? Nếu bật thêm `--profile debug` thì sao?
2. Khác nhau giữa `profiles: ["debug"]` và `profiles: ["debug", "observability"]` là gì?
3. Nếu `debug` và `audit` cùng thuộc profile `debug`, tại sao `docker compose up -d debug` có thể chỉ khởi chạy `debug` và dependency của nó?
4. Làm cách nào bật đồng thời `debug` và `observability` từ CLI? Làm thế nào qua `COMPOSE_PROFILES`?
5. Vì sao service lõi `api` phụ thuộc bắt buộc vào một service `helper` chỉ thuộc profile `debug` có thể làm mô hình mặc định không hợp lệ?
6. Một `smoke-test` thuộc profile `test` và phụ thuộc `core` healthy: khi gọi `docker compose run --rm smoke-test`, điều gì xảy ra với service đích và dependency?
7. Nếu một service thuộc hai profile, Compose yêu cầu bật cả hai hay chỉ một? Đây là AND hay OR?
8. Tại sao việc chạy `docker compose up -d` sau khi từng bật `debug` không đủ để khẳng định debug container đã được tắt?
9. Khác nhau giữa `docker compose --profile debug stop debug` và `docker compose --profile debug down` là gì?
10. Vì sao profiles không bảo vệ một admin UI đã được publish port hoặc service được cấp Docker socket?
11. Khi dùng profile `test` trong CI, vì sao vẫn cần `-p` project riêng và tránh external resource dùng chung?
12. Tại sao `docker compose config --profiles` không phải bằng chứng một profile đang được kích hoạt hoặc service đang running?

## Tài liệu tham khảo chính thức

- [Docker Compose — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/)
- [Compose Specification — Services: profiles](https://docs.docker.com/reference/compose-file/services/#profiles)
- [Docker Compose — Enable profiles through CLI/environment variables](https://docs.docker.com/compose/how-tos/profiles/#start-specific-profiles)
- [Docker Compose — Environment variables: COMPOSE_PROFILES](https://docs.docker.com/compose/how-tos/environment-variables/envvars/#compose_profiles)
- [Docker Compose CLI — docker compose](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Compose Specification — Services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose — Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)

**Ghi nhớ:** **Profiles chọn nhóm service tùy chọn cho một lần chạy Compose.** Service không có `profiles` được dùng mặc định; nhiều profile trên cùng service có nghĩa **OR**. `--profile`/`COMPOSE_PROFILES` bật nhóm, còn gọi đích danh `up SERVICE` hoặc `run SERVICE` chọn **target và dependencies**, không tự khởi động mọi service cùng profile. Profiles không sửa dependency graph sai, không tự dừng container đã chạy trước, không tạo security boundary và không thay thế cách ly project hoặc quản trị vòng đời dữ liệu.
