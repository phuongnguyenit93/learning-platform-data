# Profiles để chọn nhóm dịch vụ tùy theo mục đích chạy

Một dự án Docker Compose thường có nhiều thành phần: API và database là dịch vụ cốt lõi; shell chẩn đoán chỉ cần khi phát triển; công cụ kiểm thử chỉ chạy trong CI; bảng điều khiển quan sát chỉ cần ở một vài môi trường. Nếu cứ `docker compose up` tất cả, máy phát triển tốn thêm tài nguyên, cổng bị chiếm, và những công cụ không cần thiết cũng trở thành điểm cần bảo vệ. Nếu tạo quá nhiều Compose file riêng lẻ, cấu hình lại dễ trùng lặp và khó duy trì.

**Compose profiles** cho phép gắn nhãn cho những service *tùy chọn* rồi **chọn nhóm service sẽ tham gia application model** tại mỗi lần gọi CLI. Ví dụ, `docker compose up -d` chỉ chạy ứng dụng lõi; `docker compose --profile dev up -d` bổ sung môi trường phát triển; `docker compose --profile debug up -d` thêm công cụ chẩn đoán mà không cần sửa file Compose.

Bài thuộc chương **Cấu hình Compose** trong mô-đun Docker về Engine, image, container, mạng, volume, Dockerfile, BuildKit và vận hành. Bạn sẽ thực hành chọn service bằng `profiles`, `--profile`, `COMPOSE_PROFILES`, quan sát tác động của explicit service targets và `depends_on`, xác minh model bằng `docker compose config`, đồng thời thiết kế workflow dev/test/debug/ops/CI an toàn, không hiểu nhầm profiles là cơ chế phân quyền hay cô lập môi trường.

**Phạm vi:** Docker Compose v2 hiện hành với Linux containers. Tài liệu giải thích hành vi ở cấp Compose CLI và Docker Engine; Docker Desktop có lớp backend VM nhưng quy tắc lựa chọn service về cơ bản do Compose CLI xử lý. Lab dùng các image mẫu Python/Alpine, một project riêng và cổng loopback của host. Trước khi chạy, xác nhận đúng Docker context, project name và quyền với daemon.

## 1. Vấn đề: không phải service nào cũng cần khởi chạy mọi lúc

Giả sử ứng dụng có các vai trò:

| Service | Mục đích | Mức độ bắt buộc |
| --- | --- | --- |
| `web` | API/website chính | Luôn cần |
| `db` | Database của ứng dụng | Luôn cần nếu ứng dụng phụ thuộc |
| `devshell` | Shell chứa công cụ tương tác để lập trình | Chỉ khi phát triển |
| `debugshell` | Probe HTTP/DNS, kiểm tra kết nối | Chỉ khi debug |
| `inspector` | Công cụ xem trạng thái và chạy lệnh vận hành | Khi debug **hoặc** vận hành |
| `smoke` | Kiểm thử HTTP end-to-end | Trong lượt kiểm thử/CI |

Mô hình thông thường là giữ dịch vụ cốt lõi **không có `profiles`** và gắn profile cho dịch vụ phụ. Nếu đặt nhầm `web` vào profile `dev`, lệnh `docker compose up` mặc định có thể **không chạy web**, gây nhầm tưởng ứng dụng bị lỗi.

```mermaid
flowchart TB
    C["Compose project"]
    C --> WEB["web<br/>không có profile: core"]
    C --> DEV["devshell<br/>profiles: dev"]
    C --> DEBUG["debugshell<br/>profiles: debug"]
    C --> INSPECT["inspector<br/>profiles: debug, ops"]
    C --> TEST["smoke<br/>profiles: test"]
    DEF["Không bật profile"] --> WEB
    D["Bật dev"] --> DEV
    G["Bật debug"] --> DEBUG
    G --> INSPECT
    O["Bật ops"] --> INSPECT
    T["Bật test"] --> TEST
```

Sơ đồ thể hiện **tính đủ điều kiện của service để chạy** trong model, không cam kết tất cả service tương ứng đã có container chạy tại mọi thời điểm. Lệnh cụ thể (`up`, `run`, `stop`, `config`) và trạng thái trước đó vẫn quyết định hành động cuối cùng.

## 2. Cú pháp `profiles` và quy tắc chọn service

Trường `profiles` thuộc từng service và có giá trị là **mảng tên profile**:

```yaml
services:
  web:
    image: nginx:1.28-alpine

  devshell:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["dev"]

  inspector:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug", "ops"]
```

Các nguyên tắc:

1. **Không khai báo `profiles`:** service mặc định được đưa vào model khi không có profile nào được bật. Đây là lựa chọn đúng cho core services.
2. **Có một profile:** service được chọn khi profile đó hoạt động, hoặc khi CLI **target trực tiếp** service trong những lệnh có hỗ trợ cơ chế này.
3. **Có nhiều profiles:** quan hệ **OR**, không phải AND. `inspector` được chọn nếu bật **debug hoặc ops**; không cần đồng thời cả hai.
4. **Nhiều profile hoạt động cùng lúc:** Compose chọn hợp các service phù hợp với bất kỳ profile đang bật, cộng các core services không có profile.
5. **Profile không tạo project/network namespace mới.** Các service được chọn vẫn thuộc **cùng Compose project** khi bạn giữ nguyên project name.
6. **Profiles không làm thay đổi thuộc tính của service.** Cùng một service không tự đổi image, environment, port hoặc memory limit chỉ vì profile khác được bật; chúng chỉ tác động chủ yếu tới việc **service có tham gia model hay không**.

Tên profile nên ngắn, ổn định, có nghĩa theo mục đích như `dev`, `test`, `debug`, `ops`, `tools`. Theo Compose specification, tên phải khớp định dạng cho phép gồm chữ, số và một số ký tự `_`, `.`, `-` (với ký tự đầu phù hợp); không viết tên có khoảng trắng hoặc ký tự tùy ý. **Tên profile phân biệt chữ hoa/chữ thường**, nên đội ngũ nên chuẩn hóa chữ thường.

### Bảng xác định service đủ điều kiện

| Profiles đang bật | `web` (không profile) | `devshell` (dev) | `debugshell` (debug) | `inspector` (debug/ops) | `smoke` (test) |
| --- | --- | --- | --- | --- | --- |
| Không có | Có | Không | Không | Không | Không |
| `dev` | Có | Có | Không | Không | Không |
| `debug` | Có | Không | Có | Có | Không |
| `ops` | Có | Không | Không | Có | Không |
| `test` | Có | Không | Không | Không | Có |
| `dev` và `debug` | Có | Có | Có | Có | Không |
| Tất cả | Có | Có | Có | Có | Có |

**Bảng là tập service được chọn khi đánh giá model cho `up` không có service target cụ thể**, không phải bằng chứng container đang chạy. Khi có container tạo từ lượt chạy trước, cần xem lại thực tế Docker Engine và tránh kết luận “không được chọn hôm nay = đã bị dừng tự động”.

## 3. Ba cách kích hoạt profile

### 3.1. Flag `--profile` của Docker Compose CLI

```bash
# Lấy core service + các service thuộc dev:
docker compose --profile dev up -d

# Lấy core service + debug + ops:
docker compose --profile debug --profile ops up -d
```

`--profile` là **global option**, đặt sau `compose` và trước subcommand `up`. Có thể lặp flag nhiều lần khi cần kết hợp các nhóm. Với việc kiểm tra model, thay `up -d` bằng `config --services` để chưa tạo container.

### 3.2. Biến môi trường `COMPOSE_PROFILES`

Trên Bash/POSIX shell:

```bash
# Chỉ áp cho lệnh này, không giữ profile trong shell sau lệnh.
COMPOSE_PROFILES=dev docker compose config --services

# Bật hai nhóm, phân tách bằng dấu phẩy.
COMPOSE_PROFILES=dev,debug docker compose config --services
```

Trên Windows PowerShell:

```powershell
$env:COMPOSE_PROFILES = "dev,debug"
docker compose config --services

# Gỡ thiết lập chỉ trong phiên PowerShell hiện tại:
Remove-Item Env:COMPOSE_PROFILES
```

Biến này chỉ là cách cung cấp **danh sách profile đang hoạt động cho Compose CLI**. Nó không đồng nghĩa service nhận được environment variable tên `COMPOSE_PROFILES`: chỉ những biến được cấu hình vào service hoặc kế thừa theo quy tắc Compose mới vào container.

### 3.3. Bật tất cả profiles

```bash
# Chỉ kiểm tra model; chưa chạy tất cả service:
docker compose --profile "*" config --services
```

`"*"` là wildcard dùng cho việc kích hoạt tất cả profiles; **đặt trong dấu nháy** để shell không tự mở rộng thành danh sách file. Với ứng dụng lớn, **không chạy `--profile "*" up` bừa trên daemon dùng chung**: các công cụ debug, test hoặc job một lần có thể cùng hoạt động và tiêu tốn tài nguyên/đụng cổng.

### Global option và thứ tự ưu tiên

`--profile` truyền trên CLI thường được ưu tiên so với nguồn cấu hình profile mặc định qua biến môi trường. Để tránh trường hợp terminal còn đặt `COMPOSE_PROFILES` từ công việc trước, **kiểm tra trạng thái env** khi chạy lab hoặc CI. Ví dụ trên Bash:

```bash
printenv COMPOSE_PROFILES

# Nếu muốn quay về hành vi không có profile mặc định:
unset COMPOSE_PROFILES
```

`printenv` có thể trả exit code khác 0 khi biến không tồn tại; đó là điều bình thường. Không tự thêm `COMPOSE_PROFILES=debug` vào profile shell toàn máy nếu nó khiến mọi project Compose vô tình kích hoạt dịch vụ debug.

## 4. Kiểm tra model bằng `docker compose config` trước khi chạy

Compose CLI có thể **parse, merge, interpolate và lọc model** trước khi tạo tài nguyên Docker Engine. Đây là bước đầu của mỗi bài thực hành profile:

```bash
docker compose version
docker compose config --profiles
docker compose config --services
docker compose --profile dev config --services
docker compose --profile debug config --services
docker compose --profile test config --services
docker compose --profile "*" config --services
```

Ý nghĩa:

| Lệnh | Mục đích |
| --- | --- |
| `config --profiles` | Liệt kê **các profile được khai báo** trong model |
| `config --services` | Liệt kê **service đang được chọn** theo profile/target trong model hiện hành |
| `--profile dev config --services` | Xem model khi **dev** được bật |
| `--profile "*" config --services` | Xem toàn bộ nhóm service được chọn |
| `config -q` | Kiểm tra tính hợp lệ mà không in toàn bộ YAML |
| `config --format json` | Xuất model dạng JSON cho công cụ kiểm tra, nếu cần |

**Không nhầm `config --profiles` với danh sách profile đang chạy**: một project có thể khai báo `dev,debug,ops,test` trong YAML nhưng ở thời điểm đó không có container nào của nhóm debug hoạt động. `docker compose config` cũng **không tự start container**, không kiểm tra host port còn trống và không xác minh ứng dụng đã healthy.

### Khi nhiều Compose file được gộp

```bash
docker compose -f compose.yaml -f compose.dev.yaml --profile dev config
```

Compose merge các file theo quy tắc cấu hình trước khi áp profile. Với một service khai báo `profiles` ở file khác, phải đọc **model cuối** thay vì suy từ nội dung một file đơn lẻ. Việc dùng `--profile` không đồng nghĩa load thêm `compose.dev.yaml`; hai khả năng hoàn toàn khác nhau:

- `-f` chọn và **gộp cấu hình file**.
- `--profile` chọn **những service trong model sau khi gộp** đủ điều kiện chạy.

### Metadata và bí mật trong `config`

`docker compose config` có thể hiển thị environment đã được interpolate, đường dẫn host và thông tin nhạy cảm nếu cấu hình sai. Với dự án thật, ưu tiên `config -q` hoặc `config --services` trong log CI và tránh chia sẻ nguyên `config` chứa token/secret.

## 5. Thiết kế lab: core web cùng các nhóm dev/debug/ops/test

Lab dùng **một file `compose.yaml`** để kiểm tra đúng khả năng profiles; không cần viết Dockerfile hay source file khác. Tạo thư mục thử nghiệm `ps006-profiles-lab`, đặt nội dung sau vào `compose.yaml`.

**Điều kiện:** Docker Engine chạy Linux containers, Compose v2, quyền tải `python:3.13-alpine` và `alpine:3.23`, port `127.0.0.1:18086` còn rảnh. Kiểm tra không có project có giá trị đang sử dụng tên `ps006-compose-profiles` trước khi gọi `up`/`down`. Shell ví dụ là Bash; trên PowerShell dùng các lệnh Docker tương tự, nhưng cú pháp env phải thay theo shell.

```yaml
name: ps006-compose-profiles

services:
  web:
    image: python:3.13-alpine
    command:
      - sh
      - -ec
      - |
        mkdir -p /site
        echo hello-from-web > /site/index.html
        exec python -m http.server 8000 --bind 0.0.0.0 --directory /site
    ports:
      - "127.0.0.1:18086:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 5s

  devshell:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["dev"]
    depends_on:
      web:
        condition: service_healthy

  debugshell:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      web:
        condition: service_healthy

  inspector:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug", "ops"]
    depends_on:
      web:
        condition: service_healthy

  smoke:
    image: alpine:3.23
    command:
      - sh
      - -ec
      - |
        wget -qO- http://web:8000/ | grep -q "hello-from-web"
        echo "SMOKE PASS"
    profiles: ["test"]
    depends_on:
      web:
        condition: service_healthy
```

### Tại sao chọn mô hình này?

- `web` là **service cốt lõi**, không gắn profiles và sẽ được chọn theo mặc định.
- `devshell` chỉ ở `dev`; `debugshell` chỉ ở `debug`.
- `inspector` dùng **OR** giữa `debug` và `ops`, minh họa nhiều profiles trên cùng service.
- `smoke` thuộc `test`, chạy một HTTP probe có exit code phù hợp cho kiểm thử.
- Tất cả các service tùy chọn đều chỉ phụ thuộc vào **web không có profile**. Nhờ đó bật một profile đơn lẻ **không làm dependency bị loại khỏi model**.
- Chỉ `web` publish port ra **loopback host**; các tool containers không có port public.
- `depends_on: condition: service_healthy` giúp các công cụ chờ healthcheck của `web`, nhưng **không thay thế retries** nếu web lỗi sau khi đã start.

**Đây là lab minh họa profile, không phải thiết kế production.** Các shell `sleep 3600` chỉ giữ container tool sống đủ lâu để thực hành; chúng không tự thu thập metric, không tự kiểm thử và không cấp quyền bảo mật đặc biệt. `smoke` là một kiểm thử HTTP cơ bản, không chứng minh toàn bộ ứng dụng đáp ứng yêu cầu nghiệp vụ.

## 6. Lab 1 — Chọn model bằng profile mà chưa tạo container

Từ thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose version
docker compose config -q
docker compose config --profiles
docker compose config --services
```

Nếu không có `COMPOSE_PROFILES` bên ngoài hoặc option `--profile`, `config --services` dự kiến chỉ liệt kê `web`. `config --profiles` dự kiến liệt kê `debug`, `dev`, `ops`, `test` (thứ tự in có thể khác nhau).

Kiểm tra các biến thể:

```bash
docker compose --profile dev config --services
docker compose --profile debug config --services
docker compose --profile ops config --services
docker compose --profile test config --services
docker compose --profile dev --profile debug config --services
docker compose --profile "*" config --services
```

**Kết quả cần giải thích, không phải học thuộc thứ tự:**

| Lệnh | Tập service mong đợi |
| --- | --- |
| Không bật profile | `web` |
| `--profile dev` | `web`, `devshell` |
| `--profile debug` | `web`, `debugshell`, `inspector` |
| `--profile ops` | `web`, `inspector` |
| `--profile test` | `web`, `smoke` |
| `--profile dev --profile debug` | `web`, `devshell`, `debugshell`, `inspector` |
| `--profile "*"` | Cả năm service |

Trong lúc xem `config`, chưa có container nào phải chạy. Nếu Docker daemon chưa kết nối được nhưng `config` vẫn phân tích YAML được, đó là khác biệt giữa **kiểm tra mô hình CLI** và **thực thi trên Engine**; để thử nghiệm `up` vẫn cần daemon.

## 7. Lab 2 — `up` mặc định chỉ chạy service cốt lõi

Trước khi thực thi, xem danh sách container hiện có để tránh nhầm:

```bash
docker compose ps -a
docker ps -a --filter 'label=com.docker.compose.project=ps006-compose-profiles'
```

Khởi chạy:

```bash
docker compose up -d
docker compose ps
curl -i http://127.0.0.1:18086/
```

Mong đợi:

- Container `web` được tạo, chạy HTTP server và có healthcheck.
- URL trả `hello-from-web` khi web sẵn sàng.
- Không có container `devshell`, `debugshell`, `inspector` hoặc `smoke` được **tạo mới** bởi lệnh `up` mặc định.
- Network project được Engine tạo để các service có thể phân giải tên nhau về sau.

Lưu ý `docker compose ps` hiển thị **trạng thái thực tế của các container thuộc project**, không phải danh sách đầy đủ các service có thể được khai báo trong YAML. Để kiểm chứng từng container, so sánh `docker compose config --services` với `docker ps -a --filter label=...`.

Kết thúc bước này và giữ môi trường sạch cho lab tiếp theo:

```bash
docker compose down
```

**Chỉ chạy `down` trong đúng thư mục và project lab.** Đây là thao tác xóa containers/network của project, không nên chạy trên project có dữ liệu đang sử dụng.

## 8. Lab 3 — Bật `dev`, gọi API từ shell phát triển

Khởi động nhóm phát triển:

```bash
docker compose --profile dev up -d
docker compose --profile dev ps
```

Khi `web` healthy, `devshell` bắt đầu chạy. Thử giao tiếp trong Docker network:

```bash
docker compose --profile dev exec devshell \
  wget -qO- http://web:8000/
```

Bạn sẽ thấy `hello-from-web`. Không cần publish port của `devshell`, vì request từ `devshell` tới `web` sử dụng **DNS service name** và container port `8000` trong mạng Compose.

### Kiểm tra `inspector` không tự chạy trong nhóm dev

```bash
docker ps --filter 'label=com.docker.compose.project=ps006-compose-profiles'
docker compose --profile dev config --services
```

Tập service dev chỉ gồm `web` và `devshell`. Không bật `debug` hay `ops` thì `inspector` chưa được chọn.

### Vì sao service có `profiles` vẫn dùng chung network?

Profile không phải một network driver. Khi `devshell` được tạo, Engine gắn nó vào **default network của cùng Compose project** (theo model lab). Nếu muốn cô lập các nhóm dịch vụ theo độ tin cậy, phải khai báo **networks**, policy, firewall, user/secret permissions riêng; không coi profile là firewall.

Thu dọn đúng nhóm:

```bash
docker compose --profile dev down
```

Với Compose v2, profile đang bật ảnh hưởng những service được chọn cho thao tác vòng đời. Vì vậy hãy dùng **nhất quán cùng project và tập profile** khi dọn lab; không giả định `docker compose down` không có profile luôn nhận ra và dừng mọi service thuộc profile từng chạy trước đó.

## 9. Lab 4 — Bật debug, ops và profile OR trên một service

### 9.1. Nhóm debug

```bash
docker compose --profile debug up -d
docker compose --profile debug ps

docker compose --profile debug exec debugshell \
  wget -qO- http://web:8000/

docker compose --profile debug exec inspector \
  wget -qO- http://web:8000/
```

Với `debug` hoạt động, dự kiến `web`, `debugshell` và `inspector` được chọn. `devshell` không có mặt do `dev` không bật; `smoke` không có mặt vì `test` không bật.

Lý do `inspector` chạy: trường `profiles: ["debug", "ops"]` có ý nghĩa **debug OR ops**. Không cần bật đồng thời cả hai profile.

### 9.2. Kiểm tra từ Docker Engine

```bash
docker ps --filter 'label=com.docker.compose.project=ps006-compose-profiles'
docker network ls
```

Compose đã chọn service nào và Engine có container nào **đang chạy** là hai câu hỏi liên quan nhưng khác nhau. Nếu service báo `Exited`, cần xem `docker compose logs` và lý do process dừng. `config --services` không chứng minh container đã healthy.

Đọc nhãn container cụ thể:

```bash
DEBUG_ID="$(docker compose --profile debug ps -q debugshell)"
docker inspect --format \
  'project={{index .Config.Labels "com.docker.compose.project"}} service={{index .Config.Labels "com.docker.compose.service"}}' \
  "$DEBUG_ID"
```

Với một instance, kết quả phải là project `ps006-compose-profiles`, service `debugshell`. **`profiles` là thuộc tính của model Compose, không phải một container runtime security boundary**; label service/project giúp xác định object mà Engine quản lý.

### 9.3. Dọn debug và chỉ chạy ops

```bash
docker compose --profile debug down

docker compose --profile ops up -d
docker compose --profile ops ps
docker compose --profile ops exec inspector \
  wget -qO- http://web:8000/
```

Với `ops` nhưng không có `debug`, chỉ `web` và `inspector` được chọn. `debugshell` không phải điều kiện tiên quyết của `inspector`; hai service hoàn toàn độc lập trong cấu hình lab.

Sau khi xác minh:

```bash
docker compose --profile ops down
```

**Bài học:** gắn hai tên trong `profiles` của **một service** không đòi cả hai cùng hoạt động. Nếu thực sự cần một nhóm chức năng chỉ xuất hiện khi hai điều kiện cùng đúng, Compose profiles đơn thuần không phải biểu thức logic AND; hãy thiết kế lại file/override hoặc lệnh điều phối có điều kiện rõ ràng.

## 10. Chọn đích trực tiếp: không cần bật cả profile

Đây là điểm quan trọng nhất khi làm việc với công cụ debug/test một lần. Trong Compose v2, **service được chỉ định trực tiếp trong lệnh** có thể được chọn ngay cả khi profile của service đó chưa được bật. Compose sẽ chạy service được target và giải quyết `depends_on` phù hợp, nhưng **không tự khởi động mọi service khác chỉ vì chúng cùng profile**.

### Lab 5 — Gọi trực tiếp `debugshell` bằng `run`

Đảm bảo đã kết thúc lab trước hoặc xác nhận project chỉ còn tài nguyên bạn muốn dùng. Chạy:

```bash
# Không hề truyền --profile debug.
docker compose run --rm debugshell \
  wget -qO- http://web:8000/
```

Điều dự kiến:

1. Compose **nhận ra `debugshell` dù service thuộc profile debug** vì lệnh đã target trực tiếp.
2. Do `depends_on`, Compose đảm bảo service `web` được start và healthy theo điều kiện đã khai báo.
3. Một **one-off container** của `debugshell` chạy `wget`, nhận nội dung từ web rồi thoát.
4. `--rm` loại bỏ one-off container khi kết thúc.
5. Service `inspector` cũng gắn profile debug, nhưng **không được tự khởi chạy chỉ vì bạn target `debugshell`**.

Kiểm chứng:

```bash
docker ps -a --filter 'label=com.docker.compose.project=ps006-compose-profiles'
docker compose logs --tail 25 web
```

Trên project được dọn sạch trước đó, không có container `inspector` mới. **Nếu đã chạy `--profile debug up` trước mà chưa dọn, `inspector` có thể vẫn chạy từ lần trước**; sự hiện diện của nó không chứng minh lệnh `run debugshell` tự start nó.

### Target với `up`

Tương tự:

```bash
# Chỉ định service một cách trực tiếp, không bật debug toàn bộ:
docker compose up -d debugshell
```

Kỳ vọng Compose khởi chạy `debugshell` và dependency `web`, không tự tạo `inspector` nếu chưa được chọn bằng profile hoặc target khác. Lệnh này **có tác dụng khởi chạy container service bình thường**, khác `run` là one-off container.

### `exec` có tự tạo container khi chưa chạy không?

Không. `docker compose exec debugshell ...` thực thi command trong **container service hiện có đang chạy**; nó không được dùng để tạo một service chưa từng start. Nếu service chưa chạy, chọn `up` hoặc `run` tùy mục đích.

Hãy dọn đúng nhóm sau lab:

```bash
docker compose --profile debug down
```

Nếu muốn kiểm tra chính xác thay vì đoán, hãy đọc `docker ps -a --filter label=...` sau thao tác. Không dùng `down -v` cho dự án có dữ liệu cần giữ.

## 11. Lab 6 — Profile `test` và one-off smoke test trong CI

Service `smoke` được thiết kế để **chạy xong rồi thoát**. Nếu người học chạy `docker compose --profile test up -d`, container smoke có thể ở trạng thái `Exited (0)` sau khi test thành công; đó là **hành vi đúng của một job một lần**, không phải web server bị crash.

### Chạy smoke test

```bash
# Target trực tiếp smoke dù chưa bật --profile test.
docker compose run --rm smoke
```

Vì service `smoke` target trực tiếp và phụ thuộc `web`, Compose tạo/start dependency nếu cần. Khi web healthy, container smoke chạy `wget`, kiểm tra response body có `hello-from-web`, in:

```text
SMOKE PASS
```

Nếu HTTP không thành công hoặc nội dung không khớp, lệnh `sh -ec` phải thoát khác 0 theo logic pipeline trong lab. Điều kiện `grep -q` kiểm tra **chuỗi nội dung**, không phải trạng thái đủ điều kiện của toàn bộ hệ thống; với CI thật cần assertions về status, tính năng, bảo mật và phụ thuộc phù hợp.

### Vì sao `run --rm` phù hợp hơn `up -d` ở đây?

| Đặc điểm | `docker compose run --rm smoke` | `docker compose --profile test up -d` |
| --- | --- | --- |
| Tạo loại container | One-off container cho command | Container service thường |
| Kết thúc khi test xong | Có, rồi xóa nhờ `--rm` | Container thoát nhưng resource còn để inspect/log nếu chưa dọn |
| Thu exit code vào CI | Dễ lấy trực tiếp từ lệnh `run` | Cần lệnh/wait hoặc orchestration khác để xác nhận exit |
| Các service cùng profile khác | Không mặc nhiên chạy nếu không target/bật | Được chọn nếu profile `test` bật |
| Nhu cầu sử dụng | Migration/test/utility một lần | Khởi chạy service liên tục hoặc nhóm test được thiết kế riêng |

### Tự bật `test` khi muốn xem model

```bash
docker compose --profile test config --services
docker compose --profile test config -q
```

Tập service dự kiến là `web` và `smoke`. Đừng suy từ một service đã `Exited (0)` rằng profile test bị lỗi; hãy xác minh **exit code, logs và thời gian hoàn tất**.

### Dọn sau test

```bash
docker compose --profile test down
docker ps -a --filter 'label=com.docker.compose.project=ps006-compose-profiles'
```

Mục tiêu là project lab không còn container chạy. Không được xóa các resource có tên tương tự nhưng thuộc project khác. Nếu gặp container cũ còn tồn tại, xem label/project/profile và lý do trước khi xóa.

## 12. `depends_on` và profiles: phụ thuộc phải có mặt trong model

**Profiles chọn service; chúng không tự sửa dependency graph.** Đây là nguồn gây lỗi cấu hình khi một service trong profile này tham chiếu một service chỉ có trong profile khác.

### Ví dụ sai: service debug phụ thuộc dịch vụ chỉ ở test

Ví dụ **độc lập** (không thay file lab đang chạy):

```yaml
services:
  web:
    image: nginx:1.28-alpine

  test-data:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["test"]

  debug-tool:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      - test-data
```

Nếu chỉ bật `debug`, service `debug-tool` được đưa vào model, nhưng `test-data` **không** vì nó chỉ thuộc `test`. Compose **có thể báo model không hợp lệ do `depends_on` không tìm thấy service được chọn**. Không nên dựa vào việc Compose tự kích hoạt profile test chỉ vì tên dependency xuất hiện.

Kiểm tra bằng một file thử riêng tên `compose.bad.yaml` nếu bạn tạo nó theo ví dụ:

```bash
# Được kỳ vọng báo lỗi dependency đối với model debug đơn lẻ.
docker compose -f compose.bad.yaml --profile debug config -q
```

Lệnh trên chỉ được chạy khi bạn **đã tạo file ví dụ riêng**; nó không phải file có sẵn trong lab chính. Không cần tạo file lỗi trong repository sản xuất để kiểm chứng bài học.

### Sửa cách 1 — Dependency là core service

Nếu `test-data` thật ra luôn bắt buộc khi `debug-tool` chạy, và phù hợp với mọi môi trường, **bỏ `profiles` khỏi dependency** để nó luôn nằm trong model:

```yaml
services:
  test-data:
    image: alpine:3.23
    command: ["sleep", "3600"]

  debug-tool:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      - test-data
```

Tuy nhiên, nếu `test-data` chỉ phục vụ kiểm thử và không nên chạy trên production, **đừng bỏ profile chỉ để xóa lỗi**; hãy thiết kế lại phụ thuộc hoặc file môi trường.

### Sửa cách 2 — Phụ thuộc chia sẻ cùng profile

```yaml
services:
  test-data:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug", "test"]

  debug-tool:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      - test-data
```

Giờ bật `debug` thì cả `debug-tool` và `test-data` đều nằm trong model. Đặt nhiều profiles trên dependency có nghĩa **OR**, nên `test-data` cũng chạy khi bật riêng `test`. Hãy chấp nhận hệ quả đó có chủ đích.

### Sửa cách 3 — Bật đủ profile thực sự cần

Với ví dụ lỗi ban đầu, nếu bạn **có lý do vận hành hợp lệ** muốn dùng cả hai nhóm:

```bash
docker compose -f compose.bad.yaml \
  --profile debug --profile test config -q
```

Sau khi cả hai profiles được bật, dependency trong model có thể hợp lệ. Nhưng giải pháp này chỉ phù hợp nếu **nhóm test** thật sự nên xuất hiện cùng **nhóm debug**; đừng tự động bật mọi profile để che lỗi thiết kế.

### Những loại tham chiếu khác cũng phải được kiểm tra

Ngoài `depends_on`, `links`, `extends` và những tham chiếu shared namespace/resource dạng `service:xxx` không tự kích hoạt service bị profile loại ra. Compose Specification yêu cầu tham chiếu hợp lệ trong model tương ứng.

**Kinh nghiệm:** để project không lỗi khi bật từng profile độc lập, mỗi service có profile nên phụ thuộc vào **core service không có profile** hoặc vào service **được bật bởi ít nhất một profile chung** trong các tổ hợp dự định hỗ trợ.

## 13. Không có “profile AND”; nhiều profile là hợp các service

Người mới đôi khi viết:

```yaml
services:
  metrics:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug", "ops"]
```

rồi kỳ vọng metrics chỉ chạy nếu **debug VÀ ops** cùng bật. Đây là hiểu nhầm: chỉ cần **debug HOẶC ops**.

### Hai cách diễn giải cần tách bạch

| Yêu cầu | Compose profiles trực tiếp có đáp ứng không? | Cách làm |
| --- | --- | --- |
| “Dùng tools khi phát triển” | Có | `profiles: [dev]` |
| “Dùng tools khi debug hoặc vận hành” | Có | `profiles: [debug, ops]` |
| “Chỉ dùng tool khi debug đồng thời trên staging” | Không có toán tử AND nội tại | Tách file override hoặc CI script chọn model riêng |
| “Khi profile test bật thì web phải dùng database mock thay database thật” | Không tự đổi một service | Dùng override/khai báo service phù hợp, kiểm tra dependency và network |

### Lựa chọn khi cần nhiều điều kiện

Ví dụ dùng **Compose files khác nhau**:

```text
compose.yaml          # core services và mặc định an toàn
compose.dev.yaml      # thay cấu hình source mount, watch, debug settings
compose.test.yaml     # môi trường test, mock services và test commands
```

Kết hợp:

```bash
docker compose -f compose.yaml -f compose.test.yaml \
  --profile test config
```

Việc dùng `-f` là **merge/override cấu hình**, khác chức năng lọc service của `--profile`. Ví dụ chỉ minh họa cách tổ chức; cần tạo các file có service dependencies hợp lệ trước khi chạy.

## 14. Các profile không phải namespace, quyền hay lớp bảo mật

Profile làm **một nhóm service không được chọn theo mặc định**, nhưng không cấp ranh giới tin cậy:

- Một người có quyền gọi Docker Engine/Compose vẫn có thể **target trực tiếp** service có profile và khởi chạy nó.
- Services cùng project có thể ở chung network mặc định nếu không khai báo tách mạng, bất kể gắn profile nào.
- Các top-level `networks`, `volumes`, `configs` và `secrets` trong Compose **không trở thành tài nguyên được bảo vệ nhờ profiles**; những định nghĩa này có quy tắc quản lý riêng.
- Bật `debug` có thể chạy container có công cụ truy cập mạng hoặc đọc logs; hãy giữ quyền tối thiểu, tránh privileged mode, tránh Docker socket mount không cần thiết.
- Không đặt API token, mật khẩu hoặc khóa riêng trực tiếp vào Compose file chỉ vì service chứa chúng gắn profile `dev`.
- Profile **không thay thế** authentication/authorization, firewall, network segmentation hay secret management.

### Quản lý cổng và tài nguyên của tools

Trong lab, chỉ `web` có `ports: ["127.0.0.1:18086:8000"]`. Các tool containers không publish port, giảm nguy cơ đụng port hoặc lộ giao diện debug ra ngoài. Nếu thêm một `debug UI` có port, nên publish loopback cho lab local, kiểm tra daemon/OS/firewall và có authentication khi thật sự cần truy cập từ xa.

Profile `ops` cũng không có quyền “read-only” mặc định. Nếu inspector chạy với user root hoặc mount host path nhạy cảm, **nó vẫn có thể gây rủi ro khi được khởi động**. Dùng Compose security options và chính sách máy chủ phù hợp thay vì dựa vào tên profile.

## 15. `COMPOSE_PROFILES` trong `.env`, shell và CI

Một dự án có thể lưu mặc định profile qua `COMPOSE_PROFILES` trong môi trường dùng để chạy Compose, nhưng cần nhớ **lựa chọn profile là một input của CLI**, không phải trạng thái được ghi vĩnh viễn vào Docker Engine.

### Ví dụ ở máy phát triển

File `.env`:

```dotenv
# Chỉ dùng cho máy phát triển khi thực sự muốn bật dev mặc định.
COMPOSE_PROFILES=dev
```

Khi gọi:

```bash
docker compose config --services
docker compose up -d
```

Compose có thể dùng `COMPOSE_PROFILES=dev` để kích hoạt `dev`, ngay cả khi người vận hành không viết `--profile dev` trong lệnh. **Đó là lý do hai máy có cùng `compose.yaml` vẫn có thể khởi chạy tập service khác nhau** nếu biến môi trường khác nhau.

### Shell environment có thể làm thay đổi kết quả

Trong nhiều trường hợp, biến được export từ shell có thể ghi đè giá trị mặc định ở file `.env` theo quy tắc environment của Compose. Hãy kiểm tra:

```bash
printenv COMPOSE_PROFILES
docker compose config --profiles
docker compose config --services
```

`config --profiles` liệt kê các profile **được định nghĩa** chứ không nhất thiết là profile đang được kích hoạt. `config --services` giúp xem tập service được chọn sau khi xem xét nguồn profile hiện tại.

### Dùng profile rõ ràng trong CI

Trong pipeline, tốt hơn nên ghi rõ:

```bash
docker compose -p ci-demo --profile test config -q
docker compose -p ci-demo --profile test config --services
```

Ở môi trường CI thực, thay `ci-demo` bằng tên project **riêng cho từng job** nếu có thể chạy song song. Trong ví dụ lab có top-level name cố định, `-p` vẫn có thể override để phân biệt tài nguyên, nhưng người dùng phải áp đúng `-p` cho cả `up`, `run` và `down`.

**Không coi tên profile là chính sách bảo đảm production không thể chạy debug**. Một người có quyền gọi CLI vẫn có thể truyền `--profile debug` hoặc target trực tiếp debug service.

## 16. Vòng đời khi chuyển từ profile này sang profile khác

Profiles ảnh hưởng **lựa chọn service cho mỗi lệnh Compose**. Chúng **không phải daemon tự động theo dõi và dừng tất cả container không còn thuộc profile mới**.

### Tình huống dễ nhầm

Giả sử đã chạy:

```bash
docker compose --profile debug up -d
```

Sau đó thực hiện:

```bash
docker compose up -d
```

Lệnh sau dùng model core mặc định, nhưng **không thể suy ra `debugshell` và `inspector` chắc chắn đã bị xóa hoặc dừng**. Một số container có thể vẫn đang chạy từ lượt trước tùy hành động đã thực hiện, lựa chọn profile và cách Compose quản lý resource/orphans.

Kiểm tra **Engine state** thay vì dựa vào sự khác biệt giữa hai lệnh `config --services`:

```bash
docker ps -a \
  --filter 'label=com.docker.compose.project=ps006-compose-profiles'
docker compose ps -a
```

`docker ps -a` với project label giúp thấy những container Engine của project, kể cả khi cách lọc của một lệnh Compose hiện hành không đưa chúng vào tập service được chọn.

### Dùng đúng profile khi dọn

Theo hướng dẫn Compose, `docker compose --profile debug down` áp dụng cho dịch vụ debug được kích hoạt và các dịch vụ không có profile trong project. Ngược lại, một lượt `docker compose down` không bật profile **không nên được xem là phép dọn tất cả profile tùy chọn đã từng chạy**.

```bash
# Đối với project LAB, khi cần dọn các nhóm đã dùng:
docker compose --profile dev --profile debug \
  --profile ops --profile test down

# Xác nhận kết quả bằng Engine metadata:
docker ps -a \
  --filter 'label=com.docker.compose.project=ps006-compose-profiles'
```

Chỉ thực hiện khi toàn bộ project thực sự là lab của bạn. Một số object thuộc project có thể tồn tại ngoài service containers (image, volume hoặc network được quản lý ngoài project). **Không dùng `docker system prune` hoặc `docker volume prune`** chỉ vì còn resource sau `down`.

Nếu cần dừng **một service tùy chọn** mà không ảnh hưởng các service khác:

```bash
docker compose --profile debug stop debugshell
```

Lệnh này chỉ yêu cầu stop container của service được target, không phải tắt toàn bộ debug profile trên một hệ thống đang chạy. Để xóa container đã dừng, dùng `docker compose rm` có scope/flag thích hợp sau khi xác minh tên.

### Tính nhất quán khi thay đổi cấu hình

Nếu bạn sửa `profiles` của một service trong YAML, hoặc đổi tên project, container cũ không tự biến mất chỉ vì file thay đổi. Một vòng phát hành có kiểm soát cần:

1. Xem model trước/sau bằng `config --services` và `config --profiles`.
2. Kiểm kê container/service hiện tại theo nhãn project.
3. Quyết định service nào cần create, restart, stop hoặc remove.
4. Dùng lệnh Compose thích hợp với cùng project name/contexts.
5. Xác minh lại Engine state, logs và endpoint nghiệp vụ.

**Không dùng `--remove-orphans` một cách vô thức** khi vừa chuyển profile: container không thuộc model đang chọn có thể bị coi là orphan hoặc bị tác động ngoài dự kiến. Đọc kỹ ý nghĩa và danh sách tài nguyên trước khi dọn; với project dữ liệu thật, việc giữ hay xóa phải có chủ đích.

## 17. CI/CD: chọn nhóm test một cách tái lập

Mục tiêu của CI là chạy **đúng** service cần thử nghiệm, lấy được exit code, dọn đúng project mà không chạm vào dữ liệu của job khác.

### Ví dụ pipeline trên Bash

```bash
#!/usr/bin/env bash
set -eu

# Chỉ dùng cho job CI riêng, không dùng tên project chung ở runner chia sẻ.
PROJECT="ci-profiles-example"

# Kiểm tra model trước khi tạo container:
docker compose -p "$PROJECT" --profile test config -q
docker compose -p "$PROJECT" --profile test config --services

# Chạy smoke trực tiếp. Compose sẽ tự nhận service mục tiêu và dependency.
# Exit code của smoke được trả về cho lệnh run khi có lỗi.
docker compose -p "$PROJECT" run --rm smoke

# Dọn các service được sử dụng ở job:
docker compose -p "$PROJECT" --profile test down
```

Đây là **minh họa luồng chính**, chưa phải script CI chống lỗi hoàn chỉnh. Với `set -e`, nếu `run smoke` thất bại, lệnh `down` ở cuối **sẽ không được chạy**. Pipeline thực nên dùng cleanup/trap hoặc bước `always`/`finally` riêng:

```bash
#!/usr/bin/env bash
set -eu

PROJECT="ci-profiles-example"

cleanup() {
  docker compose -p "$PROJECT" --profile test down
}
trap cleanup EXIT

docker compose -p "$PROJECT" --profile test config -q
docker compose -p "$PROJECT" run --rm smoke
```

Trong một hệ thống CI thật, hãy tạo **project name duy nhất cho job** (ví dụ dựa vào ID job đã được chuẩn hóa ký tự), tránh cổng host cố định trùng lặp, đặt timeout cho job và thu thập logs trước khi cleanup khi test lỗi. Nếu runner không cần host port, cân nhắc file override dành cho CI để **loại bỏ cổng publish của web**; profiles đơn thuần **không sửa thuộc tính `ports` của web**.

### Vấn đề project name cố định trong lab

File lab dùng `name: ps006-compose-profiles` để dễ minh họa. Khi nhiều CI jobs chạy đồng thời trên một daemon, **không dùng cùng project name và host port `18086`**. `-p` thay tên project, nhưng **không thay host port 18086**; muốn song song thật sự, hãy chuyển port thành biến cấu hình hoặc không publish host port trong CI, rồi xác minh model sau merge.

### Tại sao profile test không thay thế test runner?

Profile chỉ quyết định service nào **được chọn**. Nó không tự:

- Biết khi nào cần chạy test.
- Thu exit code của mọi job nếu chỉ gọi `up -d`.
- Chặn merge khi assertion không đạt.
- Thu artifact, logs hoặc báo cáo coverage.
- Xóa image, volume hoặc secret theo retention policy.

CI platform hoặc script job vẫn phải điều phối các trách nhiệm đó.

## 18. Khi nào nên dùng profiles, khi nào dùng nhiều Compose files?

| Bài toán | Profiles phù hợp? | Gợi ý |
| --- | --- | --- |
| Bật thêm shell debug hoặc công cụ phân tích | **Rất phù hợp** | Gắn `profiles: [debug]` cho service phụ |
| Chạy HTTP smoke test một lần | **Phù hợp** | `profiles: [test]` và `docker compose run --rm smoke` |
| Bật dashboard quan sát trong một số lượt | **Phù hợp**, nếu bảo mật/cổng được thiết kế | `profiles: [ops]` |
| Đổi giá trị `DATABASE_URL` cho cùng `web` giữa dev/prod | **Không đủ** | Dùng env/override/secrets của môi trường |
| Thay bind mount source ở dev bằng image bất biến ở prod | **Không đủ** | Dùng `compose.dev.yaml`/`compose.prod.yaml` |
| Chỉ định CPU/RAM khác nhau theo môi trường | **Không tự làm được** | Dùng override files hoặc hệ thống cấu hình phù hợp |
| Bảo đảm không ai được chạy debug container trên prod | **Không** | Phân quyền Docker daemon, CI policy, kiểm soát deployment |
| Triển khai cùng app trên nhiều host/cluster | **Không phải chức năng profiles** | Dùng nền tảng điều phối thích hợp |

### Kết hợp profiles với override files

Ví dụ tổ chức:

```text
project/
├── compose.yaml         # core services, network, named volume
├── compose.dev.yaml     # bind source, watch, port và debug settings
└── compose.ci.yaml      # giảm host ports, thêm test-specific options
```

Lệnh:

```bash
docker compose -f compose.yaml -f compose.dev.yaml \
  --profile dev config
```

đầu tiên **merge** hai file thành một application model, sau đó áp dụng profile. Cần đảm bảo service dependencies và cấu hình sau merge hợp lệ; mặc định của `docker compose up` không tự chọn `compose.ci.yaml` chỉ vì profile `test` bật.

### Profiles không thay `build.target`

Nếu muốn build multi-stage Dockerfile khác nhau theo dev/prod, hãy dùng `build.target`, `build.args` và các file override hoặc CI variables có kiểm soát. `profiles` chỉ chọn service; nó không làm Docker tự chọn một stage khác trong service `web` đã khai báo.

## 19. Bảng xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `docker compose up` chỉ chạy web, thiếu devshell | `devshell` có profile nhưng `dev` chưa bật | `config --profiles`, `--profile dev up` |
| `--profile ops` vẫn thấy inspector mà không thấy debugshell | Inspector có `["debug","ops"]` theo logic OR | Kiểm tra danh sách `profiles` trên từng service |
| `--profile dev` không đổi biến APP_MODE của web | Profile không sửa thuộc tính của service | Dùng interpolation/override, kiểm tra `config` |
| Bật debug báo dependency không tồn tại | `depends_on` trỏ service chỉ ở profile khác | Đưa dependency vào model hợp lệ hoặc bật các profile cần thiết |
| Target debugshell nhưng inspector không chạy | Target trực tiếp không mặc nhiên start mọi service cùng profile | Dùng `--profile debug up` nếu muốn cả nhóm |
| `docker compose exec debug...` báo service không chạy | `exec` không tạo/start container | Dùng `up` hoặc `run` có chủ đích |
| `docker compose run smoke` chạy rồi thoát | One-off job thành công hoặc thất bại | Kiểm tra exit code/output, dùng `--rm` theo nhu cầu |
| `up -d` chạy smoke rồi thấy `Exited (0)` | Smoke là command một lần | Dùng `run`/test job để lấy exit status thay vì nghĩ phải Up mãi |
| Không bật debug nhưng vẫn thấy container debug cũ | Container từ lần chạy trước chưa được dọn | `docker ps -a` theo project label, dọn đúng service/profile |
| `docker compose down` không gỡ hết tool containers như mong đợi | Tập profile và lệnh dọn không tương ứng | Kích hoạt đủ profiles khi down, kiểm tra label |
| Chạy `up` trên project khác gây đụng tên/port | Sai `-p`, `name`, Docker context hoặc port cố định | `docker context show`, `config`, `ps`, đổi host port được phép |
| CI job thứ hai bị `port already allocated` | Nhiều jobs dùng chung host `18086` | Dùng override loại host port hoặc port động/riêng |
| YAML có profile nhưng `config --profiles` không thấy | Sai file Compose, merge/override hoặc typo | `-f` đúng file, `config`, kiểm tra `profiles` là array |
| Biến `COMPOSE_PROFILES` gây chạy debug ngoài ý muốn | Env shell/`.env` còn bật | `printenv COMPOSE_PROFILES`, xem model, bỏ thiết lập |
| `config --services` đúng nhưng container không Up | Build/pull/start/healthcheck/runtime bị lỗi | `docker compose ps -a`, logs, inspect State |
| Profile test chạy nhưng không có báo cáo CI | Profiles chỉ chọn service, không thu reports | Thiết kế CI script/collector/exit code |
| Đổi profile làm database “mất dữ liệu” | Thực tế đổi project name hoặc volume name/mount | Kiểm kê volumes và labels, **không prune** |
| Debug container đọc được secret của service khác | Dùng chung mount/network/credential và quyền quá rộng | Tách secrets, mounts, networks, quyền; profile không bảo vệ |

## 20. Ba tình huống thiết kế và cách lựa chọn

### Tình huống A — Lập trình viên muốn bật thêm công cụ khi sửa lỗi

Core `web` và `db` luôn chạy. Công cụ DNS probe, shell và inspector chỉ cần khi debug.

**Giải pháp:** giữ web/db không profile, gắn các công cụ tùy chọn vào `debug`. Lập trình viên dùng `docker compose --profile debug up -d` khi cần cả bộ hoặc `docker compose run --rm debugshell COMMAND` nếu chỉ cần một tác vụ.

**Đánh đổi:** tool container có thể tốn RAM, mạng và quyền truy cập; không publish cổng debug công khai, không gắn docker.sock/host root một cách tùy tiện.

### Tình huống B — Pipeline cần chạy migration rồi smoke test

Migration và smoke test không cần chạy như daemon vĩnh viễn.

**Giải pháp:** nếu dùng services one-off, gắn `profiles: [tools]`/`profiles: [test]` tương ứng, gọi `docker compose run --rm migration` và `docker compose run --rm smoke` với dependencies rõ ràng. Với những phiên bản Compose hỗ trợ **jobs** chuyên dụng, có thể đánh giá mô hình jobs, nhưng đó là feature có yêu cầu phiên bản và không cần thiết cho lab cơ bản.

**Đánh đổi:** phải có cơ chế khóa/migration idempotent, exit code, logs và CI cleanup. Profile không quyết định thứ tự migration theo nghiệp vụ nếu bạn không khai báo/phối hợp lệnh.

### Tình huống C — Muốn một project dùng cho dev và production

Production chạy image release và không cần bind mount source, còn dev cần hot reload và debug.

**Giải pháp:** tách khác biệt cấu hình thành `compose.dev.yaml`/`compose.prod.yaml`, dùng `profiles` cho **công cụ phụ** (shell, debug UI, test). Xác minh `docker compose ... config` cho từng tổ hợp và bảo vệ secrets theo môi trường.

**Đánh đổi:** nhiều file override có thêm chi phí quản lý, nhưng rõ ràng hơn việc ép `profiles` làm việc mà chúng không được thiết kế để làm (đổi environment hoặc image của cùng service).

## 21. Checklist trước khi áp dụng profiles trong dự án

- **Dịch vụ lõi có bị gắn profile nhầm không?** Core nên chạy được khi không bật profile.
- **Tên profile đã được chuẩn hóa?** Ưu tiên `dev`, `test`, `debug`, `ops` hoặc quy ước đội ngũ.
- **Các service nhiều profile được hiểu theo OR chưa?** Không nhầm thành điều kiện AND.
- **Các service có `depends_on` hợp lệ với mọi profile tổ hợp được hỗ trợ?** Đặc biệt dependency chéo profile.
- **Có cần chạy cả nhóm hay chỉ một service?** Chọn `--profile up` hoặc target service trực tiếp phù hợp.
- **CI có thu được exit code của smoke/migration không?** Không dùng `up -d` rồi coi trạng thái Up là test pass.
- **Đã kiểm tra model bằng `config --profiles` và `config --services`?** Không thử trên production trước khi biết tập service được chọn.
- **Có biến `COMPOSE_PROFILES` từ shell hoặc `.env` không?** Tránh bật nhóm ngoài ý muốn.
- **Đúng project name, Compose files và Docker context không?** Một tên project khác có thể tạo tài nguyên hoàn toàn mới.
- **Có service/cổng không nên chạy đồng thời?** Kiểm tra host port và tài nguyên máy.
- **Profile có được dùng nhầm làm firewall hoặc chính sách quyền không?** Bổ sung network, secrets, identity và runtime hardening.
- **Có cần thay cấu hình môi trường không?** Dùng `-f`/env/config override; profiles không sửa trường service.
- **Có container cũ từ profile khác không?** Xem Docker Engine state, không chỉ model hiện tại.
- **Lệnh dọn có cùng scope không?** Dùng đủ profiles, xác minh trước/sau, tránh `down -v`/prune.
- **Có lịch sử kiểm thử đủ tin cậy không?** Lưu CI status, logs và trường hợp chạy thất bại.

## 22. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Nếu service `web` không có `profiles`, `devshell` có `profiles: [dev]`, chạy `docker compose up` không có profile sẽ chọn những service nào?

**Câu 2.** Viết lệnh CLI bật đồng thời `debug` và `ops`, nhưng chỉ xem model mà chưa tạo container.

**Câu 3.** `profiles: ["debug", "ops"]` của `inspector` nghĩa là OR hay AND? Nếu chỉ bật `ops`, inspector có đủ điều kiện chạy không?

**Câu 4.** Phân biệt `docker compose config --profiles` và `docker compose config --services`.

**Câu 5.** `COMPOSE_PROFILES=dev,debug` có chức năng gì? Nó có tự đưa biến đó vào container `web` không?

**Câu 6.** Nếu truyền `--profile test` và không target service, những service nào trong lab được chọn?

**Câu 7.** Tại sao `docker compose run --rm debugshell wget ...` có thể chạy khi chưa bật `debug`?

**Câu 8.** Khi target trực tiếp `debugshell`, có thể khẳng định `inspector` cùng profile sẽ tự khởi động không?

**Câu 9.** `docker compose exec debugshell ...` có tự tạo container nếu debugshell chưa được start không?

**Câu 10.** Nếu bật `debug` nhưng `debug-tool` phụ thuộc `test-data` chỉ có profile `test`, lỗi có thể xảy ra là gì? Nêu hai cách xử lý.

**Câu 11.** Khi nhiều profile được bật cùng lúc, Compose chọn giao hay hợp các service?

**Câu 12.** `docker compose up -d` không bật debug sau một lượt `--profile debug up -d`. Có chắc debug containers cũ đã bị xóa chưa?

**Câu 13.** `docker compose down` khi không bật profile có phải luôn dọn tất cả service thuộc mọi profile từng chạy không?

**Câu 14.** Vì sao `--profile debug` không tạo một Docker network cách ly tự động?

**Câu 15.** Có nên coi `profiles: [prod]` là biện pháp ngăn người dùng chạy debug container trên production không?

**Câu 16.** Profile `dev` có tự đổi `ports` hoặc bật bind mount mã nguồn trên service web không?

**Câu 17.** Nếu CI cần chạy smoke test một lần và lấy exit code, chọn `run --rm smoke` hay `up -d` hợp lý hơn? Vì sao?

**Câu 18.** Tại sao một file Compose cố định với host port `18086` có thể xung đột khi hai CI jobs bật profile test song song?

**Câu 19.** Phân biệt việc sử dụng `-f compose.dev.yaml` với `--profile dev`.

**Câu 20.** Trước khi xóa service debug cũ, cần thu thập những bằng chứng nào để không dọn nhầm project?

### Gợi ý đáp án

1. Chỉ `web`; service thuộc `dev` không được chọn mặc định.
2. `docker compose --profile debug --profile ops config --services`.
3. **OR**; bật riêng `ops` là đủ để chọn inspector.
4. `--profiles` liệt kê tên profile khai báo; `--services` liệt kê service trong model được chọn hiện tại.
5. Bật hai nhóm trong Compose CLI; biến không tự vào container nếu không có cấu hình cấp biến phù hợp.
6. `web` và `smoke`.
7. Lệnh **target trực tiếp** service; Compose cho phép chọn service có profile dù profile chưa được bật.
8. Không. Từ target trực tiếp chỉ suy ra service đó và dependencies cần thiết; những service khác cùng profile không tự chạy.
9. Không. `exec` cần service container đã chạy; `run` tạo one-off, `up` tạo/start service container.
10. `depends_on` tham chiếu service bị profile lọc ra nên model invalid; sửa dependency không profile, profile chung hoặc bật đủ profiles thực sự cần.
11. **Hợp** các service được chọn bởi profile đang hoạt động, cộng core services.
12. Không. Chọn model mới không nhất thiết tự dừng/xóa toàn bộ container tạo ở các lượt trước.
13. Không nên giả định. Dùng đủ profile khi dọn và xác minh bằng `docker ps -a` cùng project label.
14. Profile là bộ lọc service; network là tài nguyên Compose riêng, cần khai báo segmentation có chủ đích.
15. Không. Người có quyền Docker có thể bật profile/target service; cần cơ chế phân quyền, policy và bảo vệ Engine.
16. Không. `profiles` không tự thay đổi thuộc tính của web; dùng env/override files hoặc service config phù hợp.
17. `run --rm smoke` vì one-off job trả exit code trực tiếp và dọn container khi xong.
18. Project name khác nhau không thay host port cố định; hai jobs tranh cùng `127.0.0.1:18086` trên một host.
19. `-f` merge/thay đổi **cấu hình model**, `--profile` chọn **service** trong model đó.
20. Xem Docker context, Compose project name, project/service labels, container IDs, trạng thái/lệnh đang chạy và phụ thuộc trước khi stop/remove.

## Tài liệu tham khảo chính thức

- [Docker Docs — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/): quy tắc chọn service, bật nhiều profile, target trực tiếp và dọn tài nguyên theo profile.
- [Docker Docs — Compose Specification: Profiles](https://docs.docker.com/reference/compose-file/profiles/): mô hình active service, dependency và trường hợp invalid khi profile bị loại.
- [Docker Docs — Compose services: profiles](https://docs.docker.com/reference/compose-file/services/#profiles): khai báo `profiles` trong từng service.
- [Docker Docs — Docker Compose CLI options](https://docs.docker.com/reference/cli/docker/compose/): `--profile`, `-p`, `-f` và nguyên tắc điều phối.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): `--profiles`, `--services`, `--format`, `-q`.
- [Docker Docs — Pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): `COMPOSE_PROFILES` và những biến môi trường dành cho CLI.
- [Docker Docs — Docker Compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off container, `--rm`, service targets và dependencies.
- [Docker Docs — Compose startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy` và giới hạn thứ tự khởi tạo.
- [Docker Docs — Compose merge](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): nhiều file Compose và thứ tự merge.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): gỡ resources, tác động đến volumes.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): network mặc định và DNS service name.
- [Docker Docs — Docker Engine contexts](https://docs.docker.com/engine/manage-resources/contexts/): chọn đúng daemon khi thao tác Compose.

**Điểm cần nhớ:** `profiles` giúp **chọn nhóm dịch vụ** theo mục đích chạy, không thay thế file override, không tự điều chỉnh cấu hình của một service và không cấp ranh giới bảo mật. Không có profile thì core services vẫn được chọn; bật một hay nhiều profile làm xuất hiện các service phù hợp theo quan hệ **OR**. Chọn service trực tiếp có thể khởi chạy nó và dependencies **mà không bật toàn bộ nhóm**, nhưng dependency chỉ hợp lệ khi nó hiện diện trong model. Luôn kiểm tra `docker compose config --profiles` và `docker compose config --services` trước khi chạy, xác minh container bằng Docker Engine và dọn đúng project/profile sau khi dùng.


