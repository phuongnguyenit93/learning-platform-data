# Hiểu hành vi khi gọi trực tiếp một service có profile

Một stack Docker Compose có thể có những service chỉ cần trong một số tình huống: giao diện quản trị, công cụ gỡ lỗi, tác vụ migrate dữ liệu, kiểm tra tích hợp hoặc trình quan sát log. Nếu mọi service đều khởi động mỗi lần chạy `docker compose up`, môi trường phát triển sẽ tốn tài nguyên và dễ mở những cổng hoặc công cụ không cần thiết. Compose giải quyết nhu cầu này bằng **`profiles`**: gắn một hoặc nhiều nhãn profile cho service tùy chọn, rồi chỉ kích hoạt chúng khi cần.

Có một hành vi đặc biệt rất dễ hiểu nhầm: **khi gọi đích danh một service có profile bằng một lệnh Compose phù hợp, bạn không nhất thiết phải bật profile đó trước**. Compose cho phép thao tác với service được nhắm trực tiếp, nhưng điều đó **không đồng nghĩa mọi service cùng profile sẽ được khởi động**. Với các lệnh tạo/chạy container như `up <service>` hoặc `run <service>`, Compose xét service đích và những phụ thuộc cần thiết, chứ không tự coi toàn bộ profile là một nhóm bắt buộc phải chạy.

Bài thuộc chương **Profiles và dịch vụ tùy chọn** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là hiểu chính xác hành vi **gọi trực tiếp một service có profile**, đối chiếu với việc bật profile bằng `--profile` hoặc `COMPOSE_PROFILES`, kiểm tra dependency và tránh áp dụng sai trong stack có service, network, volume, secrets, healthcheck và dữ liệu bền vững ở môi trường phát triển hoặc kiểm thử tích hợp.

## 1. Một service có profile khác gì service mặc định?

Xét cấu hình ngắn:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]

  debugger:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]
    profiles:
      - debug
```

`api` **không có `profiles`**, vì vậy thuộc nhóm service mặc định của project. `debugger` có `profiles: [debug]`, nên là service tùy chọn trong điều kiện chạy thông thường.

Nếu không bật profile và không chỉ định service đích:

```bash
docker compose up -d
```

Compose sẽ khởi động nhóm service mặc định; trong ví dụ trên, `api` được chọn còn `debugger` không tự khởi động. Điều đó **không có nghĩa định nghĩa `debugger` bị xóa khỏi file**, và cũng không có nghĩa nó bị cấm chạy. Nó vẫn là một service hợp lệ có thể được chọn khi cần.

Nếu bật profile:

```bash
docker compose --profile debug up -d
```

Compose chọn cả service mặc định lẫn những service thuộc profile `debug`. Trường `profiles` có nhiệm vụ **chọn tập service tham gia mô hình chạy**, không phải thay đổi image, network hoặc đường dẫn mount.

### Profile là nhãn chọn service, không phải project riêng

Một service có thể thuộc nhiều profile:

```yaml
services:
  reporter:
    image: alpine:3.20
    command: ["sh", "-c", "echo REPORT"]
    profiles:
      - tools
      - integration
```

Service này đủ điều kiện khi **bất kỳ một** trong các profile `tools` hoặc `integration` được kích hoạt. Những nhãn đó không tạo hai container độc lập hoặc hai Docker network khác nhau. Project name, service name và resource lifecycle vẫn do cấu hình Compose và lệnh thực tế quyết định.

Không nên xem profile như một hàng rào bảo mật. Khi đã chạy, container tùy chọn vẫn có những network, mount, biến môi trường, secrets và host port mà service được khai báo. Profile chỉ điều khiển việc service có được chọn để chạy hay không, **không thu hồi quyền** của một container đang chạy.

## 2. Hành vi quan trọng: gọi trực tiếp service có profile

Giả sử ba service dùng cùng một profile:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]

  debugger:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]
    profiles: ["debug"]
    depends_on:
      - api

  inspector:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]
    profiles: ["debug"]
```

Không bật profile `debug`, nhưng gọi:

```bash
docker compose up -d debugger
```

Đây là **lệnh nhắm trực tiếp service `debugger`**. Compose cho phép khởi động service được nhắm dù service ấy có profile chưa kích hoạt, đồng thời xử lý dependency `api`. `inspector`, mặc dù cũng thuộc profile `debug`, **không được tự động khởi động chỉ vì có chung nhãn**.

Ngược lại:

```bash
docker compose --profile debug up -d
```

Vì profile `debug` được bật cho toàn lệnh `up` không giới hạn service đích, cả `debugger` và `inspector` đều có thể được khởi động cùng `api`.

**Hai ý phải tách riêng:**

1. **Explicit targeting:** tên service xuất hiện như đối số của lệnh, ví dụ `up -d debugger`. Service đó có thể được chọn dù profile của nó chưa được bật.
2. **Profile activation:** `--profile debug` hoặc `COMPOSE_PROFILES=debug` cho phép **toàn bộ những service phù hợp** tham gia tập service của lệnh không giới hạn đích.

Nói ngắn gọn: **“cho phép chạy một service có profile” không có nghĩa “bật mọi service cùng profile”.**

### Bảng so sánh các lệnh thường gặp

Giả sử `api` là service mặc định, `debugger` và `inspector` đều thuộc `debug`, còn `report` thuộc `tools`:

| Lệnh | Ý nghĩa lựa chọn service |
| --- | --- |
| `docker compose up -d` | Khởi động các service mặc định và dependency của chúng; không tự chọn `debugger`, `inspector`, `report`. |
| `docker compose up -d debugger` | Nhắm `debugger` và dependency cần thiết; không tự chạy `inspector` chỉ vì chung `debug`. |
| `docker compose --profile debug up -d` | Khởi động service mặc định cùng **mọi service trong profile `debug`** đủ điều kiện. |
| `docker compose --profile debug up -d debugger` | Vẫn là lệnh **chỉ định `debugger`**; đừng suy rằng `inspector` cũng được start bởi lệnh có mục tiêu hẹp. |
| `docker compose run --rm report` | Tạo **container one-off** cho `report` dù profile `tools` chưa bật; không chạy mọi tool cùng profile. |
| `docker compose --profile tools up -d` | Chọn nhóm mặc định và các service thuộc `tools`; khác với chạy một job one-off. |
| `docker compose ps -a` | **Chỉ quan sát** container, không tự tạo/khởi động chúng; có thể thấy container được tạo từ thao tác trước. |
| `docker compose exec debugger sh` | Thực thi lệnh **trong container debugger đang chạy**; không tạo service mới nếu container chưa chạy. |

Phạm vi phụ thuộc và lựa chọn service còn chịu ảnh hưởng của `depends_on`, profiles đang bật, `--no-deps` và phiên bản Compose. Khi không chắc các service nào thực sự được tạo, hãy đối chiếu `docker compose ps -a` trong một project mới, thay vì dựa vào tên profile.

## 3. Phân biệt ba lớp: định nghĩa, tập service được chọn và container đang tồn tại

Một lỗi diễn giải rất hay gặp là thấy một service trong `docker compose config` rồi kết luận nó đang chạy, hoặc không thấy service được khởi động bằng `up` rồi kết luận nó không tồn tại trong cấu hình.

```text
compose.yaml
   │
   ├─ Service mặc định: api, datastore
   │
   ├─ Profile debug: debugger, inspector
   │
   └─ Profile tools: report
             │
             ▼
  Profile/đối số của lệnh Compose
             │
             ▼
     Tập service được chọn
             │
             ▼
    Container thực trong Docker
    (có thể có từ lệnh trước đó)
```

| Khái niệm | Cần dùng gì để kiểm tra? | Không được suy ra |
| --- | --- | --- |
| Định nghĩa service trong file | Đọc Compose YAML, `docker compose config` | Không chứng minh container được tạo. |
| Tên các profile có trong mô hình | `docker compose config --profiles` nếu CLI hỗ trợ | Không chứng minh profile đang bật hoặc service đang chạy. |
| Cấu hình hiệu lực của một tập file/profile | `docker compose ... config` với đúng `-f`, `--profile`, env | Không chứng minh readiness/runtime. |
| Container đã tạo và trạng thái | `docker compose ps -a`, logs, inspect | Container có thể là tài nguyên sót lại từ lượt chạy trước. |
| Service nhận đúng environment/mount và hoạt động | `exec`, healthcheck, smoke test từ đúng container | Không đồng nghĩa các service cùng profile đều đã được khởi động. |

Đặc biệt, **tắt profile trong một lệnh mới không phải thao tác “xóa tất cả container cũ thuộc profile đó”**. Nếu bạn đã chạy `debugger` trong project ở lần trước, việc gọi `docker compose up -d` không bật profile trong lần sau không tự bảo đảm `debugger` bị dừng hoặc gỡ bỏ. Muốn dọn phải dùng lệnh dừng/xóa rõ ràng trên đúng tài nguyên/project.

Đây là lý do các phép thử hành vi profile nên làm trên **project name riêng và bắt đầu từ trạng thái sạch**, đặc biệt trong CI.

## 4. Phòng lab: một service debug được gọi trực tiếp, service debug khác không chạy

Lab này dùng **một file `compose.yaml`**, chỉ có image `alpine:3.20`, không cần Dockerfile, không publish cổng ra host và không chứa secrets. Nó có năm service:

- `datastore` và `app`: service **mặc định**, không có profile.
- `debugger` và `inspector`: cả hai cùng thuộc profile **`debug`**.
- `report`: service chạy một lần thuộc profile **`tools`**.

Mối quan hệ `datastore → app → debugger` sẽ cho thấy khi gọi trực tiếp `debugger`, Compose có thể xử lý dependency thật, nhưng **không tự kéo `inspector`** chỉ do chung profile.

### Bước 1 — Tạo file `compose.yaml`

Tạo một thư mục thực hành riêng, chẳng hạn `direct-profile-lab`, rồi lưu cấu hình:

```yaml
services:
  datastore:
    image: alpine:3.20
    command: ["sh", "-c", "touch /tmp/ready; exec sleep 3600"]
    healthcheck:
      test: ["CMD-SHELL", "test -f /tmp/ready"]
      interval: 3s
      timeout: 2s
      retries: 5

  app:
    image: alpine:3.20
    command: ["sh", "-c", "echo APP_STARTED; exec sleep 3600"]
    depends_on:
      datastore:
        condition: service_healthy

  debugger:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "echo DEBUGGER_STARTED; exec sleep 3600"]
    environment:
      ROLE: debugger
    depends_on:
      - app

  inspector:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "echo INSPECTOR_STARTED; exec sleep 3600"]
    environment:
      ROLE: inspector

  report:
    image: alpine:3.20
    profiles: ["tools"]
    command: ["sh", "-c", "echo REPORT_ONE_SHOT; cat /etc/alpine-release"]
```

Đây là một **lab về lựa chọn service**, không phải ứng dụng database/API hoàn chỉnh. `datastore` chỉ mô phỏng một dependency đã sẵn sàng bằng tệp marker `/tmp/ready` trong container; nó **không lưu dữ liệu bền vững**. `app` chỉ chạy tiến trình `sleep` để dễ nhìn trạng thái. Nhờ không mở `ports` và không dùng named volume, người học có thể quan sát kết quả profile mà không bị nhiễu bởi dữ liệu cũ hoặc cổng host xung đột.

**Đọc đồ thị và profile:**

```text
Mặc định (không profile)       Tùy chọn: debug          Tùy chọn: tools

  datastore ──► app ─────────► debugger                   report
                                  │                         (one-shot)
                            cùng profile
                            nhưng KHÔNG
                            là dependency
                                  │
                              inspector
```

Trong hình, đường từ `app` sang `debugger` biểu thị phụ thuộc khởi động. Vị trí `inspector` phía dưới chỉ biểu thị **cùng profile**, **không phải cạnh `depends_on`**.

### Bước 2 — Xác nhận nguồn cấu hình và profile hiện có

Từ thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p direct-profile-lab -f compose.yaml config --quiet
docker compose -p direct-profile-lab -f compose.yaml config --profiles
docker compose -p direct-profile-lab -f compose.yaml config
```

Lệnh `config --profiles` của Docker Compose V2 liệt kê những profile được khai báo trong cấu hình, dự kiến gồm `debug` và `tools`. Đừng nhầm danh sách profile **được định nghĩa** với danh sách profile **đã bật**. Output `config` cũng không chứng minh một container đã thực sự được start.

Trước các bước tiếp theo, đảm bảo không có biến `COMPOSE_PROFILES` đang bật từ phiên shell hoặc CI. Nếu đã đặt profile ở môi trường, baseline `up -d` sẽ không còn là phép thử “không bật profile”. Trong Bash/Zsh có thể dùng `unset COMPOSE_PROFILES`; trong PowerShell dùng `Remove-Item Env:COMPOSE_PROFILES` nếu biến tồn tại.

### Bước 3 — Chạy mặc định, chưa bật profile nào

```bash
docker compose -p direct-profile-lab -f compose.yaml up -d
docker compose -p direct-profile-lab -f compose.yaml ps -a
```

Kỳ vọng có container `datastore` và `app` đang chạy. Không có container mới của `debugger`, `inspector` hoặc `report` trong một project sạch. `app` chờ healthcheck `datastore` đạt `healthy` trước khi được khởi động; điều kiện này không liên quan đến profile mà là cơ chế `depends_on`.

Nếu quá trình dựng bị lỗi, đọc:

```bash
docker compose -p direct-profile-lab -f compose.yaml ps -a
docker compose -p direct-profile-lab -f compose.yaml logs --tail=40 datastore app
```

Lưu ý: `docker compose ps -a` là lệnh **quan sát**, không phải một cách chọn/bật profile.

### Bước 4 — Không bật profile, nhắm trực tiếp `debugger`

```bash
docker compose -p direct-profile-lab -f compose.yaml up -d debugger
docker compose -p direct-profile-lab -f compose.yaml ps -a
docker compose -p direct-profile-lab -f compose.yaml exec -T debugger printenv ROLE
```

Kỳ vọng:

```text
debugger
```

`debugger` đang chạy dù **không truyền `--profile debug`**. Hai dependency `app` và `datastore` vẫn sẵn sàng. Nhưng `inspector` **chưa tự chạy**, mặc dù `inspector.profiles` cũng bằng `["debug"]`; `report` cũng chưa chạy vì thuộc profile khác.

Đây là phép thử quan trọng nhất: **explicit target chọn đúng service có profile, chứ không phải tự chạy cả nhóm profile**. Nếu thử trên project đã dùng từ trước và thấy `inspector` vẫn đang chạy, hãy kiểm tra liệu container đó có được tạo bởi một lệnh cũ hay không; không quy việc tồn tại đó cho lệnh `up -d debugger` vừa thực hiện.

### Bước 5 — Bật profile `debug` thật sự

```bash
docker compose -p direct-profile-lab -f compose.yaml --profile debug up -d
docker compose -p direct-profile-lab -f compose.yaml ps -a
docker compose -p direct-profile-lab -f compose.yaml exec -T inspector printenv ROLE
```

Kỳ vọng:

```text
inspector
```

Vì `--profile debug` được bật cho lệnh `up` không giới hạn service đích, `inspector` bây giờ cũng được chọn để chạy. `debugger` vốn đã chạy ở bước 4 có thể được giữ lại nếu cấu hình không thay đổi; không nên dựa vào việc có tạo lại container hay không để kết luận về lựa chọn profile.

`report` vẫn không phải thành viên profile `debug` nên chưa được chọn bởi lệnh này.

### Bước 6 — Chạy trực tiếp một service `tools` bằng `run`

```bash
docker compose -p direct-profile-lab -f compose.yaml run --rm report
```

Kỳ vọng output có:

```text
REPORT_ONE_SHOT
```

Sau dòng này là thông tin phiên bản Alpine từ `/etc/alpine-release`. `report` có profile `tools` chưa được bật, nhưng **được nhắm trực tiếp trong lệnh `run`**, nên có thể chạy một lần. `--rm` dọn container one-off khi lệnh kết thúc.

**Không nhầm `run` và `up`:** `run` tạo container phục vụ một lệnh one-off (thường dùng cho migration, seed, báo cáo, shell debug). Theo mặc định, `run` không publish service ports theo cách `up` thường làm, và có thể khởi chạy dependencies nếu không dùng `--no-deps`. Nó không nhất thiết tạo/duy trì container service nền `report` giống `up -d report`.

### Bước 7 — Dọn đúng các profile của project thực hành

```bash
docker compose -p direct-profile-lab -f compose.yaml \
  --profile debug --profile tools down
```

Hai tùy chọn `--profile` đảm bảo mô hình quản lý khi dọn bao gồm service thuộc cả hai profile đã dùng trong lab. Dùng đúng project name `direct-profile-lab`; không chạy `down` ở một project đang chứa dữ liệu thật. Lab không có named volume, nên không cần `--volumes` và không dùng prune diện rộng.

Nếu đã cố tình dùng các profile/override khác ngoài lab, cần kiểm kê lại tài nguyên project trước khi dọn. Không suy rằng bỏ profile khỏi một lệnh `up` đã dừng các container được tạo từ một profile trước đó.

## 5. Explicit target và dependency: service nào được kéo theo?

Trong lab, `debugger` cần `app`, còn `app` cần `datastore`. Khi chạy:

```bash
docker compose -p direct-profile-lab -f compose.yaml up -d debugger
```

Compose xét cả các dependency cần thiết, không chỉ container `debugger`. Nếu project sạch và các dependency thuộc tập service hợp lệ, chúng được tạo/khởi động theo điều kiện `depends_on`. Việc chỉ định `debugger` giúp nhắm service tùy chọn **cùng các dependency thực sự**, chứ không kéo mọi service cùng profile.

Tuy nhiên, đừng suy ra “Compose sẽ tự bật mọi profile của mọi dependency” trong mọi tình huống. Một dependency có profile khác và không đủ điều kiện tham gia mô hình có thể khiến Compose báo **mô hình không hợp lệ**. Đặc biệt, **service mặc định không nên phụ thuộc bắt buộc vào một service chỉ được bật theo profile**.

### Phản ví dụ: service mặc định phụ thuộc service tùy chọn

```yaml
# PHẢN VÍ DỤ: mô hình mặc định có thể không hợp lệ
services:
  api:
    image: alpine:3.20
    depends_on:
      - diagnostics

  diagnostics:
    image: alpine:3.20
    profiles: ["debug"]
```

Không bật `debug`, `api` thuộc tập mặc định nhưng `diagnostics` không có mặt trong tập đó. Vì `api` yêu cầu `diagnostics` như dependency bắt buộc, Compose có thể báo lỗi thay vì “âm thầm thêm diagnostics”. Đây là lỗi **thiết kế phụ thuộc theo profile**, không phải vấn đề thứ tự YAML.

Cách sửa thông thường: nếu `diagnostics` chỉ phục vụ quan sát/debug, hãy để nó **phụ thuộc vào `api`** nếu cần, chứ không để API sản xuất phụ thuộc vào công cụ debug. Nếu API thật sự không thể chạy thiếu một service nào đó, service ấy nên thuộc tập service bắt buộc hoặc được kích hoạt rõ ràng theo môi trường.

### Trường hợp dependency nằm ở profile khác

```yaml
# PHẢN VÍ DỤ cần xem xét điều kiện profile
services:
  audit:
    image: alpine:3.20
    profiles: ["audit"]
    depends_on:
      - storage

  storage:
    image: alpine:3.20
    profiles: ["storage"]
```

Gọi trực tiếp `audit` không phải một cam kết rằng profile `storage` được bật cho mọi service khác. Với mô hình như vậy, **hãy bật cả profile cần thiết hoặc điều chỉnh thiết kế để dependency hợp lệ**, rồi dùng `docker compose config --quiet` và `up` kiểm tra trên Compose CLI thực tế. Nếu service `storage` là điều kiện cơ bản của ứng dụng, thường hợp lý hơn khi đặt nó trong nhóm mặc định thay vì một profile tình cờ bị tắt.

Nếu service `audit` và `storage` thật sự chỉ là một gói tùy chọn, có thể đặt chúng cùng profile `audit` để quan hệ rõ ràng. Khi chọn một service đích có profile, dependency vẫn phải được định nghĩa và thỏa điều kiện đúng, đặc biệt nếu có `service_healthy` hoặc `service_completed_successfully`.

### `--no-deps` là lựa chọn có chủ ý, không phải cách chữa lỗi profile

```bash
docker compose -p direct-profile-lab -f compose.yaml up -d --no-deps debugger
```

`--no-deps` yêu cầu không tự khởi động dependency của target. Chỉ dùng khi biết chắc `app`/`datastore` đã sẵn sàng hoặc việc bỏ qua dependency có mục đích kiểm thử. Nó không sửa vòng phụ thuộc hay một mô hình profile không hợp lệ, và có thể khiến debugger/ứng dụng lỗi runtime khi dependency chưa có.

## 6. So sánh `--profile` và `COMPOSE_PROFILES`

Hai cách kích hoạt profile phổ biến:

**Truyền trên CLI cho một lần chạy:**

```bash
docker compose --profile debug up -d
docker compose --profile debug --profile tools up -d
```

**Truyền qua biến môi trường của tiến trình Compose (Bash/Zsh):**

```bash
COMPOSE_PROFILES=debug docker compose up -d
COMPOSE_PROFILES=debug,tools docker compose up -d
```

**Trong PowerShell:**

```powershell
$env:COMPOSE_PROFILES = "debug,tools"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
```

Các ví dụ trên minh họa cú pháp chung; với lab, hãy thêm `-p direct-profile-lab -f compose.yaml` như ở các bước trước để không nhầm project. `COMPOSE_PROFILES` có thể được nạp từ môi trường shell hoặc nguồn `.env` được Compose sử dụng; cần chú ý môi trường CI và file nội suy hiện tại có thể khác laptop.

**Profile và tham số service đích là hai chiều lựa chọn riêng:**

- `--profile debug up -d`: cho phép nhóm `debug` tham gia lệnh `up` thông thường.
- `up -d debugger`: nhắm đúng `debugger`, không cần bật toàn bộ nhóm `debug`.
- `--profile debug up -d debugger`: service đích vẫn là `debugger` và dependency cần thiết; không mặc định có thêm `inspector`.
- `--profile debug --profile tools up -d`: nhiều profile có thể cùng được bật cho lệnh không giới hạn target.

Không nên hard-code `COMPOSE_PROFILES=debug` trong cấu hình CI của mọi job. Một job chỉ kiểm thử API không cần debugger, inspector hay những công cụ có thể ngốn bộ nhớ hoặc truy cập dữ liệu nhạy cảm. Nên ghi rõ mỗi workflow bật profile nào, vì sao, và bao giờ phải dọn tài nguyên của nó.

## 7. Cẩn thận với lệnh `run`: one-off không đồng nghĩa chạy toàn profile

Tình huống thường gặp trong dự án: một service `migrate` chỉ chạy khi có thay đổi schema, được gắn profile `tools`:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 12

  migrate:
    image: postgres:16-alpine
    profiles: ["tools"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGPASSWORD: "local-demo-only"
    command:
      - sh
      - -ec
      - |
        psql -h db -U postgres -d postgres -v ON_ERROR_STOP=1 \
          -c 'CREATE TABLE IF NOT EXISTS sample_marker (id integer primary key);'
```

Đây là **ví dụ độc lập**, không phải phần bổ sung mặc định của lab `direct-profile-lab`. Mật khẩu minh họa là công khai, chỉ cho thử nghiệm; trong ứng dụng thật cần secrets/secret store và quản lý phiên bản migration có backup.

Khi muốn thực hiện job:

```bash
docker compose run --rm migrate
```

Với Compose V2 hỗ trợ targeting service có profile, lệnh có thể tạo **one-off container `migrate`** dù profile `tools` chưa được bật, và xử lý dependency `db` theo cấu hình khi cần. Nó **không có nghĩa mọi service khác gắn profile `tools` cũng được chạy**. Môi trường production nên giới hạn quyền của migration, giữ `db` sẵn sàng, xử lý failure/exit code và không coi lệnh `run` là một hệ thống điều phối migration cho nhiều replica.

### `up migrate` khác `run migrate` thế nào?

- `docker compose up migrate` tạo/khởi động **service container** của `migrate` và dependency phù hợp; nếu command kết thúc, container có thể còn ở trạng thái `Exited` để inspect/log.
- `docker compose run --rm migrate` tạo **container one-off**, thuận tiện cho một tác vụ rồi xóa container sau khi hoàn tất; nó không tự thay thế trạng thái một service daemon đang chạy.
- `docker compose exec migrate sh` yêu cầu đã có container service đang chạy; nó **không tạo job mới**.
- `docker compose start migrate` chỉ start container đã được tạo trước đó, không phải cơ chế dựng một service lần đầu. Với service profiled, việc service có sẵn hay không vẫn cần được kiểm chứng bằng `ps -a`.

Để đảm bảo trạng thái database không bị xóa, không ghép `down --volumes` vào cuối kịch bản migration một cách máy móc. Named volume có thể chứa dữ liệu quan trọng cần giữ khi thay đổi image hoặc cấu hình.

## 8. Profiles trong dự án nhiều file và môi trường CI

Thực tế một project có thể có `compose.yaml` nền cùng `compose.dev.yaml`, `compose.test.yaml` hoặc override do CI tạo. Các profile cuối cùng chỉ có ý nghĩa sau khi Compose **ghép và nội suy cấu hình theo tập file thực sự được dùng**.

Ví dụ file nền:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]
```

File override:

```yaml
services:
  debugger:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "exec sleep 3600"]
```

Nếu chạy:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d debugger
```

`debugger` được nhắm rõ, có thể được chọn dù profile chưa được bật. Nhưng nếu chỉ chạy `docker compose -f compose.yaml up -d`, mô hình hoàn toàn không có định nghĩa `debugger` do file override không được nạp. **Profile không thể làm xuất hiện service từ một file chưa được đưa vào lệnh.**

Tương tự, nếu chỉ service `api` có trong file nền và bạn bật `--profile debug` nhưng không nạp file có `debugger`, Compose không thể tạo một service chưa được định nghĩa.

Để biết chính xác mô hình cuối cùng, dùng:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --profiles
docker compose -f compose.yaml -f compose.dev.yaml config
```

Chỉ thực hiện nguyên đoạn trên khi có đủ hai tệp ví dụ. Trong lab chính chỉ dùng một `compose.yaml`.

### Bật profile không tự thay environment hay dữ liệu

Việc bật `debug` không tự thay `DATABASE_URL`, image tag, network hoặc named volume. Nếu service debug được cấp `volumes`, `secrets` hoặc `ports`, chúng có hiệu lực theo định nghĩa service ngay khi service được tạo. Khi chạy nhiều profile trên cùng daemon, cần:

1. Kiểm tra project name và nguồn biến môi trường; không trộn dữ liệu test với database thật.
2. Tránh `container_name` cố định, host port trùng hoặc cùng bind mount host ngoài ý muốn.
3. Kiểm tra service tùy chọn có quyền quá rộng như Docker socket, đặc quyền container hoặc admin secret hay không.
4. Xác minh healthcheck và dependency; profile không giải quyết tình trạng backend chưa ready.
5. Dọn cả service tùy chọn đã từng chạy, không giả định chúng tự biến mất khi lệnh sau không bật profile.

## 9. Khi nào nên dùng profile, khi nào nên tách project?

| Nhu cầu | Profile phù hợp? | Lý do |
| --- | --- | --- |
| Debugger chỉ bật khi cần trong cùng ứng dụng | **Có** | Có thể dùng `up debugger` hoặc `--profile debug up` trên cùng project. |
| Trình xem log hoặc dashboard test | **Có**, sau khi xét bảo mật | Tránh chạy mặc định; dễ kiểm tra và dọn theo project. |
| Tác vụ migration/seed một lần | **Có** | `run --rm migrate` giúp gọi đích danh khi cần, không bật cả nhóm tools. |
| Mô phỏng integration test với service giả lập bên ngoài | **Có thể** | Chọn profile riêng, nhưng phải kiểm soát dependency và không xung đột với service thực. |
| Môi trường production và dev có dữ liệu hoàn toàn tách biệt | **Không đủ một mình** | Cần project name, secrets, network, volume và hạ tầng cô lập phù hợp. |
| Hai phiên bản ứng dụng cần chạy song song, mỗi bản có DB riêng | **Không đủ một mình** | Profile không tạo namespace mới; dùng project/stack tách biệt và tài nguyên riêng. |
| Service bắt buộc của API ở mọi môi trường | **Thường không** | Đặt trong nhóm mặc định để tránh dependency thiếu khi profile tắt. |
| Công cụ admin có quyền nguy hiểm | **Profile không đủ bảo vệ** | Cần kiểm soát quyền, network, secret store và truy cập daemon. |

Một cách thiết kế dễ bảo trì là để **core services** không có profile và dùng `profiles` cho những thành phần **thật sự tùy chọn**. Điều đó không có nghĩa mọi dependency đều phải core; có những nhóm test riêng có thể hợp lệ nếu cùng profile và chỉ được dùng trong kịch bản tương ứng.

## 10. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra/sửa |
| --- | --- | --- |
| `docker compose up -d` không tạo debugger | Debugger có `profiles: [debug]`, profile chưa bật | Khi cần cả nhóm: `--profile debug up -d`; khi chỉ cần debugger: `up -d debugger`. |
| `up -d debugger` chạy debugger nhưng không chạy inspector | Inspector chỉ **cùng profile**, không phải dependency | Đây là đúng hành vi; dùng `--profile debug up -d` để chạy cả nhóm. |
| `config --profiles` hiển thị `debug` nhưng debugger không chạy | Lệnh chỉ liệt kê profile **được khai báo** | Dùng `ps -a` để xem container thực. |
| Service có profile vẫn đang chạy dù lần sau không bật profile | Container đã được tạo từ lệnh trước và chưa bị dừng/xóa | Kiểm tra `ps -a`; stop/down có chủ đích trên đúng project. |
| `docker compose exec debugger sh` báo service chưa chạy | `exec` không tạo container | Chạy `up -d debugger` trước, rồi `exec`. |
| `run --rm migrate` chạy xong nhưng không thấy service daemon | `run` tạo one-off container và `--rm` xóa sau khi hoàn thành | Đây là đúng ý định của job một lần; xem output/mã thoát. |
| `api` mặc định phụ thuộc vào `debugger` đã bị profile ẩn | Dependency bắt buộc không có mặt trong mô hình mặc định | Đảo chiều dependency hoặc biến dependency thành core nếu thực sự bắt buộc. |
| Target một service profile kéo theo lỗi dependency ở profile khác | Profile của dependency không đủ điều kiện hoặc cấu hình vòng phụ thuộc | Kiểm tra DAG và bật các profile phù hợp; không mặc định mọi profile tự bật. |
| Bật `COMPOSE_PROFILES` rồi `up` chạy thêm service ngoài ý định | Biến shell/`.env` vẫn còn giá trị cũ | Kiểm tra giá trị env hiện hành, xóa/đặt lại trước lệnh baseline. |
| Chỉ bật `--profile debug` nhưng service không tồn tại | Chưa nạp file `-f` chứa service hoặc sai tên service/profile | Xem tập file và `docker compose config` hiệu lực. |
| Hai profile cùng chạy gây trùng host port | Nhiều service publish cùng IP/protocol/port | Cấp host port riêng hoặc dùng reverse proxy; không mở cổng tùy tiện. |
| CI profile debug truy cập secrets không mong muốn | Service debug được cấp mount/secret/quyền như service production | Rà soát cấp quyền từng service và cô lập project/secret store. |
| `ps` báo running nhưng công cụ debug không kết nối được | Backend chưa ready, sai network hoặc service hostname | Kiểm tra DNS, container port, healthcheck và logs; profile chỉ chọn service. |

Trình tự điều tra: **đúng Docker context/project → tập `-f` và nguồn `COMPOSE_PROFILES` → service đích của lệnh → dependency/profile eligibility → `docker compose config` → `ps -a`/logs/runtime**. Cách này giúp phân biệt một service **không được chọn chạy** với một service **được chọn nhưng khởi động thất bại**.

## 11. Quy trình review và kiểm thử trên môi trường sạch

Với dự án dùng profiles để dựng stack phát triển hoặc test tích hợp, có thể dùng quy trình:

1. **Phân loại core và optional:** service mặc định chỉ chứa các thành phần cốt lõi; debugger/report/migrate thuộc profile rõ nghĩa.
2. **Kiểm tra explicit targets:** chạy `up -d <optional-service>` hoặc `run --rm <one-shot-service>` trong project sạch và xác nhận **không có service cùng profile không cần thiết** bị tạo.
3. **Kiểm tra bật cả profile:** chạy `--profile <profile> up -d`, so sánh danh sách container thật và bảo đảm tất cả service mong muốn đủ điều kiện.
4. **Kiểm tra dependency:** phát hiện service core phụ thuộc optional, dependencies khác profile, vòng phụ thuộc và healthcheck không hợp lý.
5. **Kiểm tra biến môi trường:** không để `COMPOSE_PROFILES` từ shell/CI làm sai phép thử baseline; lưu tên profile và lệnh Compose trong log an toàn.
6. **Kiểm tra quyền và tài nguyên:** host ports, network, configs, secrets, volumes, healthcheck và quyền daemon của từng service được bật thêm.
7. **Kiểm tra data lifecycle:** không dùng `down --volumes` để “tắt profile” nếu còn database/upload; sao lưu hoặc cô lập volume theo project/job.
8. **Dọn đầy đủ:** dùng đúng project và profile đã dùng; xác nhận `ps -a` không còn container liên quan trước khi hoàn tất job CI.

Ví dụ lệnh kiểm tra ngắn gọn cho **lab chính**:

```bash
docker compose -p direct-profile-lab -f compose.yaml config --quiet
docker compose -p direct-profile-lab -f compose.yaml up -d
docker compose -p direct-profile-lab -f compose.yaml up -d debugger
docker compose -p direct-profile-lab -f compose.yaml ps -a
docker compose -p direct-profile-lab -f compose.yaml --profile debug up -d
docker compose -p direct-profile-lab -f compose.yaml run --rm report
docker compose -p direct-profile-lab -f compose.yaml --profile debug --profile tools down
```

Để kiểm tra **đúng hành vi**, cần đối chiếu `ps -a` sau **từng pha**, không chỉ chạy cả chuỗi rồi xem một trạng thái cuối. Trong CI, nên bổ sung assertion bằng script do project quản lý để fail nếu inspector bị tạo trước lúc bật profile, hoặc nếu report one-off trả exit code khác `0`.

## 12. Câu hỏi tự kiểm tra

**Câu hỏi 1:** `debugger` và `inspector` cùng có `profiles: ["debug"]`. Bạn chạy `docker compose up -d debugger` mà không bật profile. Compose có nhất thiết khởi động `inspector` không? **Không.** Chỉ định đích danh `debugger` cho phép nó chạy và kéo dependency cần thiết; cùng profile không tạo quan hệ tự động khởi động.

**Câu hỏi 2:** Khi nào cả `debugger` và `inspector` sẽ được chọn cùng các service mặc định? **Khi bật profile `debug` cho lệnh `up` không giới hạn service đích**, ví dụ `docker compose --profile debug up -d`, giả sử dependencies hợp lệ.

**Câu hỏi 3:** Trong lab, `debugger` phụ thuộc `app`, còn `app` phụ thuộc `datastore`. Khi target `debugger` từ project sạch, chỉ service debug có được tạo không? **Không.** Compose còn xử lý dependency cần thiết `app` và `datastore` theo `depends_on`, trừ khi bạn cố tình dùng lệnh/tùy chọn thay đổi hành vi phụ thuộc.

**Câu hỏi 4:** Một công cụ `report` có profile `tools`. Lệnh `docker compose run --rm report` có yêu cầu bật `--profile tools` không? **Thông thường không** với Compose V2 hỗ trợ explicit targeting; nó tạo một container one-off cho service đích, không phải toàn nhóm tools.

**Câu hỏi 5:** Sau khi bật profile `debug` rồi chạy debugger, bạn gọi `docker compose up -d` không bật profile. Có thể kết luận debugger đã tự dừng không? **Không.** Profile lựa chọn service cho lệnh hiện tại; container đã tồn tại từ lệnh trước có thể còn chạy đến khi được dừng/xóa rõ ràng.

**Câu hỏi 6:** `api` luôn chạy mặc định nhưng khai báo `depends_on: [diagnostics]`, trong khi `diagnostics` chỉ thuộc profile `debug`. Vấn đề gì xảy ra? **Mô hình mặc định có thể không hợp lệ do thiếu dependency bắt buộc.** Hãy bỏ phụ thuộc không cần thiết, đảo chiều nếu phù hợp hoặc bảo đảm dependency thật sự bắt buộc nằm trong mô hình được chọn.

**Câu hỏi 7:** Profile có thay thế cơ chế cô lập production với dev hoặc bảo vệ secret không? **Không.** Cần project/resource isolation, network, secret store, quyền truy cập và chính sách dữ liệu; profile chỉ giúp chọn service sẽ được chạy.

**Kết luận:** Docker Compose cho phép **gọi trực tiếp service có profile** mà không cần kích hoạt cả profile, nhưng đó là việc **chọn service đích và các dependency phù hợp**, không phải bật tất cả các service cùng nhãn. Hãy phân biệt `up <service>`, `run <service>` và `--profile ... up`; kiểm tra mô hình/containers thực tế trên project sạch; tránh service core phụ thuộc bắt buộc vào công cụ tùy chọn. Nhờ vậy, profiles trở thành công cụ điều phối thành phần phát triển và kiểm thử tích hợp có thể tái tạo, không làm lộ thêm dịch vụ hoặc làm sai lệch trạng thái vận hành.
