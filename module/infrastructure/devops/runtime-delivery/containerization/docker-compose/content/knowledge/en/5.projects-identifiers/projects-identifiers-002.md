# Xác định tên project từ `-p`, `COMPOSE_PROJECT_NAME`, `name` và thư mục

## 1. Project là định danh của một stack Compose

Trong **DEVOPS_DOCKER_COMPOSE**, bạn khai báo và vận hành ứng dụng nhiều container bằng các service, network, volume, biến môi trường và healthcheck. Khi cùng một máy chạy nhiều bản của ứng dụng — chẳng hạn môi trường phát triển, một lượt kiểm thử tích hợp và bản triển khai trên một máy chủ — Docker Compose cần biết **các tài nguyên nào thuộc về cùng một ứng dụng**. Đó là vai trò của **project name** (tên project).

Ví dụ, cùng một file `compose.yaml` mô tả hai service `web` và `db` có thể được chạy thành hai project độc lập: `shop-dev` và `shop-test`. Mỗi project thường có container, network và volume được đặt tên theo phạm vi riêng. Nếu chạy lệnh `up`, `ps`, `logs` hay `down` với **khác tên project**, bạn có thể đang tác động lên một stack khác dù file Compose giống hệt.

Mục tiêu bài này trong chương **Project và định danh**:

1. Nêu đúng **thứ tự ưu tiên** khi xác định project name từ cờ `-p`, biến `COMPOSE_PROJECT_NAME`, trường `name:` và tên thư mục.
2. Dự đoán project name trước khi chạy dựa trên lệnh, môi trường, nội dung file và vị trí file Compose.
3. Dùng `docker compose config` và lệnh quan sát để **kiểm chứng** tên thực tế.
4. Phân biệt **project name**, **service name**, **container name**, tên network và tên volume.
5. Tạo hai stack từ một cấu hình nhưng vẫn cô lập container, DNS nội bộ và dữ liệu; nhận biết các trường hợp gây xung đột như host port cố định hoặc resource `external`.

> **Phạm vi:** Bài thực hành dùng Docker Compose V2 với cú pháp `docker compose`. Các lệnh tạo/xóa chỉ nên chạy trên project lab riêng. Không dùng lệnh dọn project thực tế khi chưa xác định chắc tên và dữ liệu của nó.

## 2. Thứ tự ưu tiên chính xác

Khi không có lỗi cấu hình, Docker Compose xác định tên project theo thứ tự **từ cao xuống thấp**:

| Ưu tiên | Nguồn xác định | Ví dụ | Điều cần nhớ |
| --- | --- | --- | --- |
| **1 — Cao nhất** | Cờ CLI `-p` / `--project-name` | `docker compose -p shop-test up -d` | Thắng các nguồn bên dưới |
| **2** | Biến môi trường `COMPOSE_PROJECT_NAME` | `COMPOSE_PROJECT_NAME=shop-ci` | Áp dụng khi không có `-p` |
| **3** | Thuộc tính `name:` ở **cấp cao nhất** của Compose model | `name: shop-local` | Nếu ghép nhiều file có `name:`, giá trị `name` cuối cùng được áp dụng |
| **4** | Tên thư mục project (project directory) | Thư mục `warehouse/` → `warehouse` | Dùng khi không có ba nguồn trên; có thể điều chỉnh project directory bằng `--project-directory` |
| **5 — Dự phòng** | Tên thư mục hiện tại khi không chỉ định file cấu hình | Đang ở `workspace-demo/` → `workspace-demo` | Chỉ xét khi không có nguồn tên hợp lệ ở mức cao hơn |

**Quy tắc ghi nhớ:** `-p` > `COMPOSE_PROJECT_NAME` > `name:` > tên project directory > thư mục hiện tại (trong trường hợp dự phòng).

Tên project phải tuân thủ quy tắc định danh: chỉ dùng **chữ thường `a-z`, chữ số `0-9`, dấu gạch ngang `-` và gạch dưới `_`**, đồng thời **ký tự đầu phải là chữ thường hoặc chữ số**. Những tên như `shop-test`, `team_a` và `ci123` hợp lệ. Không dựa vào tên thư mục viết hoa, có khoảng trắng hoặc dấu tiếng Việt; hãy cung cấp một tên hợp lệ qua `-p`, `COMPOSE_PROJECT_NAME` hoặc `name:`.

### 2.1. `-p` thắng mọi nguồn còn lại

Giả sử file có:

```yaml
name: from-file
services:
  web:
    image: nginx:stable-alpine
```

Và môi trường shell có `COMPOSE_PROJECT_NAME=from-env`. Lệnh:

```bash
docker compose -p from-cli -f compose.yaml config
```

sẽ cho project name hiệu lực **`from-cli`**. Cờ `-p` ràng buộc tên project cho **lần gọi lệnh đó**; nó không sửa trường `name` trong file và không tự đổi biến môi trường shell.

Hệ quả thực tế: muốn xem log hoặc dọn **đúng** stack vừa dựng bằng `-p from-cli`, hãy tiếp tục dùng `-p from-cli`:

```bash
docker compose -p from-cli -f compose.yaml ps
docker compose -p from-cli -f compose.yaml logs web
docker compose -p from-cli -f compose.yaml down
```

Nếu bỏ `-p` ở những lệnh sau, Compose có thể chọn `from-env` hoặc `from-file`, khiến bạn tưởng đã dừng stack nhưng container `from-cli` vẫn chạy.

### 2.2. `COMPOSE_PROJECT_NAME` đứng trước `name:`

Có thể cung cấp biến này từ môi trường shell hoặc nguồn biến môi trường mà Compose nạp. Ví dụ trên **bash/zsh**:

```bash
COMPOSE_PROJECT_NAME=from-env docker compose -f compose.yaml config
```

Trong **Windows PowerShell**:

```powershell
$env:COMPOSE_PROJECT_NAME = 'from-env'
docker compose -f compose.yaml config
Remove-Item Env:COMPOSE_PROJECT_NAME
```

Chỉ dùng đoạn PowerShell trên khi biết việc thay đổi biến trong session hiện tại không ảnh hưởng tác vụ khác. Nếu biến đã có giá trị quan trọng, lưu và khôi phục giá trị trước đó thay vì xóa.

Một cách khác là tạo file riêng chứa cấu hình đầu vào của Compose, ví dụ `.env.lab`:

```dotenv
COMPOSE_PROJECT_NAME=from-env
```

Sau đó:

```bash
docker compose --env-file .env.lab -f compose.yaml config
```

Nếu shell đã đặt `COMPOSE_PROJECT_NAME` thì giá trị shell có thể **ưu tiên hơn** biến cùng tên được nạp từ `--env-file`. Vì thế khi kết quả không như dự đoán, cần kiểm tra **cả môi trường shell** và file được nạp, rồi xem cấu hình đã xử lý bằng `config`.

**Phân biệt quan trọng:** `COMPOSE_PROJECT_NAME` là biến dùng để Compose xác định tên project và có thể dùng để **nội suy** trong cấu hình. Nó không mặc nhiên trở thành một biến trong môi trường của **mọi container**; chỉ những biến bạn khai báo trong `environment` hoặc `env_file` ở service mới được truyền theo các quy tắc tương ứng.

### 2.3. `name:` là trường cấp cao nhất của file

```yaml
name: from-file

services:
  web:
    image: nginx:stable-alpine
```

`name:` đứng ngang hàng với `services:`, `networks:` và `volumes:`. Nó **không** nằm trong phần cấu hình của một service:

```yaml
# SAI mục đích: đây không phải cách đặt project name
services:
  web:
    name: from-file
    image: nginx:stable-alpine
```

Đoạn thứ hai không phải một model hợp lệ để đặt project name; Compose có thể báo thuộc tính `name` không được hỗ trợ ở service. Khi file đã có `name:`, hai người chạy Compose ở hai thư mục khác nhau **vẫn có thể dùng cùng project name** nếu họ cùng thao tác trên một Docker Engine/context và không chỉ định tên khác. Đây là lý do `-p` thường được dùng cho CI hoặc nhiều bản clone trên một host.

### 2.4. Không có các nguồn trên: dùng tên thư mục

Giả sử cấu trúc:

```text
workspace/
└── payments/
    └── compose.yaml
```

File `compose.yaml` không có `name:`, shell không có `COMPOSE_PROJECT_NAME` và lệnh không có `-p`. Khi dùng Compose file trong thư mục `payments`, tên project mặc định là **`payments`**.

Chuyển một bản sao file giống hệt sang `workspace/orders/compose.yaml` có thể dẫn tới project mặc định **`orders`**. Nội dung YAML không cần đổi; vị trí file và project directory đã khác.

Vì tên thư mục dễ vô tình thay đổi khi clone repo, mở folder mới hoặc chạy trên runner, không nên coi tên project mặc định là định danh ổn định cho môi trường cần vận hành lâu dài.

## 3. `-f` và `--project-directory` ảnh hưởng trường hợp dùng tên thư mục

Tên thư mục **đang đứng ở terminal** không nhất thiết là thư mục quyết định project name. Khi chỉ định Compose file qua `-f` và không có `-p`, `COMPOSE_PROJECT_NAME` hay `name:`, mặc định project directory được xác định từ thư mục chứa file cấu hình Compose **đầu tiên**; bạn có thể ghi đè thư mục project bằng `--project-directory`.

Ví dụ:

```text
workspace/
├── scripts/
└── app-stack/
    ├── compose.yaml
    └── compose.dev.yaml
```

Đứng tại `workspace/scripts/` và chạy:

```bash
docker compose -f ../app-stack/compose.yaml config
```

Nếu file không có `name:`, tên mặc định theo project directory là **`app-stack`**, không phải `scripts`. Với `-f` nhiều lần, vị trí file đầu tiên cũng là căn cứ mặc định cho đường dẫn tương đối khi ghép file theo cách thông thường.

Khi dùng `--project-directory` để đặt project directory rõ ràng, giá trị mặc định dựa trên thư mục mới nếu các nguồn tên ưu tiên cao hơn đều vắng mặt. Tùy chọn này còn ảnh hưởng cách Compose xử lý một số đường dẫn tương đối và file môi trường. Do đó, phải kiểm chứng **cả tên project lẫn đường dẫn hiệu lực** bằng `docker compose config` trước khi `up`.

```bash
docker compose \
  --project-directory ../app-stack \
  -f ../app-stack/compose.yaml config
```

Trong ví dụ trên, project directory được khai báo vẫn là `app-stack`. Nếu muốn đổi tên project **mà không đổi cơ sở xác định đường dẫn**, `-p custom-name` thường diễn đạt ý định rõ ràng hơn.

> **Nguyên tắc kiểm tra:** `-f` chọn file cấu hình; `--project-directory` đặt thư mục project; `-p` đặt tên project. Chúng là những khái niệm liên quan nhưng **không đồng nghĩa**.

## 4. Ghép nhiều file: `name:` nào được chọn?

Docker Compose cho phép ghép một file nền với file bổ sung. Xem hai file ví dụ:

```yaml
# compose.yaml
name: from-base
services:
  web:
    image: nginx:stable-alpine
```

```yaml
# compose.ci.yaml
name: from-ci
services:
  web:
    environment:
      CI_MODE: "true"
```

Chạy:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config
```

Nếu không có `-p` hay `COMPOSE_PROJECT_NAME`, tên project sau khi ghép là **`from-ci`** vì `name:` ở file bổ sung sau ghi đè `name:` của file trước. Đổi thứ tự file có thể làm **đổi project name** và cách merge cấu hình.

Trong CI, để tránh việc file override bất ngờ đổi tên tài nguyên, hãy sử dụng một lệnh nhất quán có project name rõ ràng:

```bash
docker compose -p ci-4821 \
  -f compose.yaml -f compose.ci.yaml up -d

docker compose -p ci-4821 \
  -f compose.yaml -f compose.ci.yaml ps

docker compose -p ci-4821 \
  -f compose.yaml -f compose.ci.yaml down
```

`ci-4821` chỉ là ví dụ; trong pipeline thực tế hãy dùng định danh job hợp lệ và duy nhất. Nếu hai job chạy song song trên cùng Docker Engine, **cùng project name** có thể khiến chúng quản lý chung tài nguyên, gây ra việc thay đổi hoặc xóa lẫn nhau.

## 5. Từ project name đến container, network và volume

Compose dùng project name để nhóm các tài nguyên do một project quản lý. Với Docker Compose V2, tên thực tế thường có dạng:

| Tài nguyên | Khai báo gốc | Dạng tên thường thấy khi project là `inventory-dev` |
| --- | --- | --- |
| Container replica số 1 | Service `web` | `inventory-dev-web-1` |
| Container replica số 1 | Service `db` | `inventory-dev-db-1` |
| Network mặc định | Không khai báo network riêng | `inventory-dev_default` |
| Network được khai báo | `networks: backend:` | `inventory-dev_backend` |
| Named volume | `volumes: db_data:` | `inventory-dev_db_data` |

Tên thực tế có thể khác nếu cấu hình dùng tên tài nguyên tùy chỉnh, `external: true` hoặc các cơ chế tương ứng. Đừng viết script dựa cứng vào mẫu tên container; ưu tiên cú pháp Compose như `docker compose -p inventory-dev ps -q web` hay `docker compose -p inventory-dev exec web ...`.

**Bốn tên cần phân biệt:**

1. **Project name:** định danh toàn bộ stack, ví dụ `inventory-dev`.
2. **Service name:** key dưới `services:`, ví dụ `web`; container trên cùng network thường truy cập service này bằng DNS `web`.
3. **Container name:** tên một container cụ thể, thường do Compose sinh từ project + service + replica. Có thể có nhiều replica của một service.
4. **Hostname:** tên host bên trong container; thiết lập `hostname:` không làm đổi tên project hay service.

Đừng lạm dụng `container_name:` để cố định tên container. Khi khai báo `container_name`, Compose không thể scale service đó lên nhiều replica. Hai project khác nhau nhưng cấu hình cùng một `container_name` còn có thể xung đột tên container trên một Docker Engine.

### 5.1. Tên có phạm vi project và tên được chia sẻ

Ví dụ:

```yaml
name: inventory-dev
services:
  db:
    image: postgres:16
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Volume khai báo ở đây thường nhận tên có tiền tố project, nên `inventory-dev` và `inventory-test` có thể có **hai volume riêng**. Nhưng nếu bạn dùng cấu hình như:

```yaml
volumes:
  db_data:
    external: true
    name: shared-db-data
```

thì hai project có thể cùng trỏ tới **một volume external** `shared-db-data`. Việc đổi project name không tự tách resource external, cũng không tự giải quyết xung đột dữ liệu hoặc quyền truy cập.

Tương tự, network có `name:` cố định hoặc `external` có thể không được namespace theo project. Cần xem cấu hình cụ thể trước khi kết luận các stack hoàn toàn cô lập.

### 5.2. Project name không làm host port trở nên riêng biệt

Hai project có thể cùng chạy container Nginx với cổng nội bộ `80` mà không đụng nhau. Nhưng nếu **cả hai cùng publish `"8080:80"` trên cùng host IP**, project thứ hai sẽ có nguy cơ lỗi `port is already allocated`. Project name quản lý định danh và phạm vi tài nguyên Compose; nó **không phân vùng cổng của hệ điều hành host**.

Trong môi trường kiểm thử tích hợp song song, ưu tiên cho các service giao tiếp bằng tên DNS nội bộ trên network project; chỉ publish cổng ra host khi cần và dùng host port không xung đột.

## 6. Bảng dự đoán project name theo đầu vào

Giả định tất cả tên đều hợp lệ; khi không có thông tin khác, Compose file nằm trong thư mục `myapp/`:

| `-p` | `COMPOSE_PROJECT_NAME` | Top-level `name:` | Project directory | Kết quả |
| --- | --- | --- | --- | --- |
| `release-9` | `ci-4` | `shop` | `myapp` | **`release-9`** |
| — | `ci-4` | `shop` | `myapp` | **`ci-4`** |
| — | — | `shop` | `myapp` | **`shop`** |
| — | — | — | `myapp` | **`myapp`** |
| — | — | `base` rồi `overlay` ở file `-f` sau | `myapp` | **`overlay`** |
| `fix-demo` | — | `overlay` | `myapp` | **`fix-demo`** |
| — | — | — | Được chọn bởi `--project-directory` là `sandbox/` | **`sandbox`** |

**Lưu ý:** Ký hiệu «—» trong bảng nghĩa là nguồn đó không được cung cấp. Nếu `COMPOSE_PROJECT_NAME` có trong **shell** dù bạn không nhìn thấy nó trong `compose.yaml`, hãy tính nó ở mức ưu tiên thứ hai. Tương tự, một file `.env` hay `--env-file` có thể mang biến này vào quá trình thực thi Compose.

## 7. Lab: chạy hai project từ cùng một file

Bài thực hành sau không cần ứng dụng tự viết hay Dockerfile riêng. Bạn sẽ chạy hai stack `sandbox-a` và `sandbox-b` từ cùng một file, quan sát container, network, volume và dữ liệu Redis.

### 7.1. Chuẩn bị

Yêu cầu Docker Engine đang chạy, Docker Compose V2 hoạt động và máy có thể tải image Nginx/Redis. Tạo một thư mục lab mới, chẳng hạn `project-name-lab/`, chứa file `compose.yaml`:

```yaml
name: identifier-lab

services:
  web:
    image: nginx:stable-alpine
    environment:
      LAB_MODE: ${LAB_MODE:-development}
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

networks:
  backend:

volumes:
  cache_data:
```

Không khai báo `ports:`: chúng ta chỉ cần container gọi nhau trong network nội bộ của từng project, nhờ đó chạy nhiều project trên cùng host mà không tranh một cổng publish cố định.

`web` và `cache` là hai service độc lập trong lab. `web` không thực sự gọi Redis, nên không thêm `depends_on` giả. Redis ghi AOF trong `/data` gắn named volume để quan sát vòng đời dữ liệu. `LAB_MODE` minh họa biến nội suy của Compose, không phải yếu tố quyết định project name.

### 7.2. Dự đoán rồi kiểm tra tên mặc định

Từ thư mục lab, chạy:

```bash
docker compose config
```

Tìm trường `name: identifier-lab` trong kết quả đã được Compose xử lý. Đây là dự đoán hợp lý nếu không có `-p` hoặc `COMPOSE_PROJECT_NAME` ở môi trường hiện tại. Nếu kết quả không phải `identifier-lab`, trước tiên kiểm tra biến môi trường đang có hoặc cấu hình nguồn nạp vào.

Thử `-p` để chứng minh ưu tiên cao nhất mà **chưa tạo container**:

```bash
docker compose -p sandbox-a config
docker compose -p sandbox-b config
```

Kết quả lần lượt phải chứa trường project name hiệu lực `name: sandbox-a` và `name: sandbox-b`. Đừng dùng `config --quiet` nếu bạn đang muốn **xem tên**: cờ này phù hợp để kiểm tra hợp lệ nhưng thường không in model cấu hình.

### 7.3. Tạo hai stack

```bash
docker compose -p sandbox-a up -d --wait
docker compose -p sandbox-b up -d --wait

docker compose -p sandbox-a ps
docker compose -p sandbox-b ps
```

Mỗi project có service `web` và `cache` của chính nó. Nếu Compose phiên bản đang dùng chưa hỗ trợ `--wait`, thay bằng `up -d` rồi kiểm tra `ps` và `logs` cho đến khi service sẵn sàng. Việc cùng sử dụng image Nginx/Redis không khiến hai project dùng chung container.

Đọc ID container của service `cache` trong hai project:

```bash
docker compose -p sandbox-a ps -q cache
docker compose -p sandbox-b ps -q cache
```

Hai ID phải khác nhau. Bạn cũng có thể xem resource theo nhãn Compose:

```bash
docker network ls --filter label=com.docker.compose.project=sandbox-a
docker network ls --filter label=com.docker.compose.project=sandbox-b
docker volume ls --filter label=com.docker.compose.project=sandbox-a
docker volume ls --filter label=com.docker.compose.project=sandbox-b
```

Tài nguyên do Compose tạo thường mang các label liên quan tới project và service/volume. Tên hiển thị cũng thường có tiền tố `sandbox-a_` hoặc `sandbox-b_` cho network/volume.

### 7.4. Chứng minh dữ liệu được cô lập

Chỉ ghi một key vào Redis của `sandbox-a`:

```bash
docker compose -p sandbox-a exec -T cache redis-cli SET project:key only-a
docker compose -p sandbox-a exec -T cache redis-cli GET project:key
docker compose -p sandbox-b exec -T cache redis-cli GET project:key
```

Kết quả:

- `sandbox-a`: lần `SET` trả `OK`, lần `GET` trả `only-a`.
- `sandbox-b`: không tồn tại `project:key` vì Redis này dùng container và volume riêng.

Giờ ghi giá trị khác ở `sandbox-b`:

```bash
docker compose -p sandbox-b exec -T cache redis-cli SET project:key only-b
docker compose -p sandbox-a exec -T cache redis-cli GET project:key
docker compose -p sandbox-b exec -T cache redis-cli GET project:key
```

Hai project tiếp tục đọc ra lần lượt `only-a` và `only-b`. Đây là bằng chứng trực tiếp cho khả năng cô lập dữ liệu **khi resource được Compose tạo theo project và không dùng external/shared resource**.

### 7.5. Dừng một project mà không tác động project kia

```bash
docker compose -p sandbox-a down
docker compose -p sandbox-b ps
docker compose -p sandbox-b exec -T cache redis-cli GET project:key
```

Project `sandbox-a` đã gỡ container/network của nó. Project `sandbox-b` vẫn phục vụ và Redis vẫn có `only-b`. Named volume của `sandbox-a` còn lại do `down` thông thường không xóa nó.

Nếu chạy lại `sandbox-a`, Redis sẽ tìm lại AOF cũ trên named volume:

```bash
docker compose -p sandbox-a up -d --wait
docker compose -p sandbox-a exec -T cache redis-cli GET project:key
```

Kết quả dự kiến là `only-a`. Khi kết thúc lab và xác nhận dữ liệu thử nghiệm được phép xóa, dọn **riêng từng project**:

```bash
docker compose -p sandbox-a down --volumes
docker compose -p sandbox-b down --volumes
```

**Cẩn trọng:** `down --volumes` xóa named volumes được khai báo trong project và các anonymous volume liên quan. Chỉ dùng ở đây vì dữ liệu Redis của lab có thể bỏ. Trong môi trường triển khai có dữ liệu thật, cần quy trình backup/restore, bảo vệ volume và đánh giá rủi ro trước khi dọn.

## 8. Tình huống thường gặp khi định danh project

### 8.1. Hai developer clone cùng repo trên một Docker Engine

Nếu file có `name: webapp`, mỗi người chạy `docker compose up -d` có thể đang cùng thao tác trên **project `webapp`** của Engine đó. Chỉ khác đường dẫn clone không giúp phân tách nếu nguồn `name:` có mức ưu tiên cao hơn. Giải pháp là cấp tên riêng:

```bash
docker compose -p webapp-alice up -d
docker compose -p webapp-bob up -d
```

Trong ví dụ này, project độc lập nếu network, volume và container name không bị cấu hình dùng chung; host ports cố định vẫn cần xử lý riêng.

### 8.2. Nhiều job CI chạy kiểm thử tích hợp song song

Một pipeline chạy job `ci-101` và `ci-102` trên cùng runner cần hai project name khác nhau:

```bash
docker compose -p ci-101 -f compose.yaml -f compose.test.yaml up -d
docker compose -p ci-102 -f compose.yaml -f compose.test.yaml up -d
```

Tất nhiên đây là ví dụ giả định bạn **có** file `compose.test.yaml` phù hợp. Bản lab chỉ tạo một file `compose.yaml`. Với CI thực tế, giữ cùng project name và cùng bộ `-f` qua các bước `up`, chạy test, thu log và `down`; không dọn nhầm project của job khác. Kết quả test nên được lấy từ exit code của test runner, không chỉ từ trạng thái container `running`.

### 8.3. Thay đổi tên project có «đổi tên» stack đang chạy không?

Không. Ví dụ đã chạy project `old-app`, rồi thay `name: old-app` thành `name: new-app` và chạy `up` không có `-p` hay biến ưu tiên cao hơn. Compose sẽ xem `new-app` là **project khác**; tài nguyên `old-app` có thể vẫn chạy. Docker Compose không tự «di chuyển» container, volume và network của project cũ sang project mới.

Do đó, khi đổi định danh của một stack có dữ liệu:

1. Xác nhận project cũ và tên tài nguyên thực tế.
2. Lập kế hoạch chuyển dữ liệu, network, downtime và quy tắc đặt tên mới.
3. Kiểm chứng dữ liệu/ứng dụng ở project mới trước khi ngừng project cũ.
4. Chỉ dọn tài nguyên cũ khi đã có phương án rollback/backup phù hợp.

Tuyệt đối không dùng `down --volumes` trên project cũ như một cách «hoàn tất đổi tên» khi volume đang chứa dữ liệu cần giữ.

### 8.4. Một project nhưng gọi lệnh từ hai thư mục khác nhau

Giả sử `compose.yaml` không có `name:` và hai người chạy cùng host nhưng chỉ định file khác nhau qua `-f`. Khi cơ sở project directory khác nhau, project name mặc định cũng có thể khác. Hãy dùng `-p` rõ ràng trong lệnh quản trị dài hạn hoặc sử dụng `name:` cố định một cách có chủ đích, thay vì dựa vào nơi terminal đang đứng.

## 9. Những lỗi dễ nhầm và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xác minh và giải quyết |
| --- | --- | --- |
| `up` tạo thêm stack thay vì cập nhật stack cũ | Quên `-p` hoặc nguồn project name đã thay đổi | Chạy `config` với đúng cờ, xem `docker compose ls` và `ps` theo từng project |
| `down` xong mà container vẫn chạy | `down` dùng project name khác lúc `up` | Dùng lại đúng `-p`, file `-f` và Docker context |
| `name:` bị bỏ qua | Shell có `COMPOSE_PROJECT_NAME`, hoặc CLI có `-p` | Xem thứ tự ưu tiên và nguồn env; kiểm tra `config` |
| Đổi thứ tự `-f` làm tên project đổi | Các file có nhiều trường `name:` khác nhau | Xem kết quả merge `config`, cố định `-p` nếu cần |
| Tên project không hợp lệ | Có chữ hoa, dấu cách, ký tự đầu không phù hợp | Dùng chữ thường, số, `-`/`_` theo quy tắc |
| Hai project vẫn tranh nhau cổng `8080` | Publish cùng host IP:port | Dùng host port riêng hoặc không publish khi chỉ cần network nội bộ |
| Hai project cùng thay đổi dữ liệu | Dùng chung volume/network external hoặc tên cố định | Kiểm tra `volumes`, `networks`, `external`, `name`, tránh dùng chung không chủ đích |
| Không thể scale service | Có `container_name:` cố định hoặc publish cổng host cố định | Bỏ `container_name` khi cần scale; thiết kế publish/load balancing phù hợp |
| App không tìm thấy database | Nhầm service DNS hoặc đang ở network project khác | Kiểm tra network và gọi service bằng đúng tên trong network chung |
| Dùng `.env` nhưng tên vẫn lạ | Giá trị shell ưu tiên hơn biến cùng tên trong env-file | Kiểm tra shell, `--env-file` và kết quả `config` |

### Bộ lệnh chẩn đoán nhanh

```bash
# Tên project và cấu hình hiệu lực
docker compose -p expected-name config

# Những project Compose đang được Docker ghi nhận
docker compose ls -a

# Service thuộc đúng project
docker compose -p expected-name ps -a

# Container theo nhãn project
docker ps -a --filter label=com.docker.compose.project=expected-name

# Network/volume theo nhãn project
docker network ls --filter label=com.docker.compose.project=expected-name
docker volume ls --filter label=com.docker.compose.project=expected-name
```

`docker compose ls -a` giúp nhìn các project được ghi nhận, gồm cả stack đã dừng mà container còn tồn tại; project đã `down` toàn bộ container có thể không còn xuất hiện dù named volume chưa bị xóa. Các lệnh trên nên chạy trên **đúng Docker context/Engine** mà bạn đã dùng để `up`. Cùng một tên project trên hai Docker Engine khác nhau không có nghĩa là chúng quản lý cùng container.

## 10. Tự luyện tập dự đoán tên project

**Câu 1.** File `compose.yaml` trong `/work/cart/` chứa `name: cart-local`. Shell đang có `COMPOSE_PROJECT_NAME=cart-ci`. Người vận hành chạy `docker compose -p cart-pr-8 up -d`. Project name là gì?

**Đáp án:** `cart-pr-8`, vì `-p` có ưu tiên cao nhất.

**Câu 2.** Không có `-p` hoặc `COMPOSE_PROJECT_NAME`. File thứ nhất khai báo `name: core`, file override thứ hai khai báo `name: staging`. Lệnh dùng `-f compose.yaml -f compose.staging.yaml`. Tên project là gì?

**Đáp án:** `staging` vì `name:` từ file được ghép sau cùng có giá trị đó.

**Câu 3.** File Compose không có `name:`, shell không có `COMPOSE_PROJECT_NAME`. Bạn đứng ở thư mục `/work/tools/` nhưng dùng `-f ../service-a/compose.yaml`. Theo mặc định, tên project là gì?

**Đáp án:** `service-a`, vì project directory mặc định dựa trên thư mục chứa file Compose được chọn, không chỉ dựa vào nơi đứng của terminal.

**Câu 4.** Hai project `test-a` và `test-b` cùng khai báo `ports: ["8080:80"]`. Tên project khác nhau đã bảo đảm chạy song song chưa?

**Đáp án:** Chưa. Hai service đang cố bind cùng host IP:port; cần tách host port hoặc chỉ giao tiếp nội bộ qua Compose network.

**Câu 5.** Hai project có tên khác nhau nhưng đều dùng `external: true` với `name: shared-db-data`. Redis/PostgreSQL của hai project có dữ liệu riêng tuyệt đối không?

**Đáp án:** Không. Cả hai có thể trỏ tới cùng volume external; project name không phân tách tài nguyên đã cố tình dùng chung. Với database, việc nhiều tiến trình cùng dùng một data directory còn có nguy cơ làm hỏng dữ liệu.

**Câu 6.** Bạn chạy stack lần đầu bằng `docker compose -p billing-dev up -d`, sau đó chạy `docker compose down` trong cùng thư mục nơi YAML có `name: billing`. Vì sao `billing-dev` có thể vẫn chạy?

**Đáp án:** Lệnh `down` sau chọn project `billing` thay vì `billing-dev`. Cần dùng `-p billing-dev` và cùng cấu hình thích hợp để dừng đúng stack.

## 11. Checklist trước khi chạy hoặc dọn một Compose project

- [ ] Tôi biết nguồn tên có ưu tiên cao nhất đang có: `-p`, `COMPOSE_PROJECT_NAME`, `name:` hay project directory.
- [ ] Tôi kiểm tra các file `-f` theo đúng thứ tự và biết có trường `name:` nào bị ghi đè.
- [ ] Tôi đã dùng `docker compose config` để xác nhận project name và cấu hình hiệu lực.
- [ ] Tôi không dùng tên thư mục có ký tự không hợp lệ làm project name mặc định.
- [ ] Tôi phân biệt project name với service, container, hostname, network và volume.
- [ ] Các job CI hoặc stack dùng chung Engine có tên project riêng, host port không xung đột.
- [ ] Tôi biết network/volume nào được namespace theo project và cái nào là `external` hoặc có tên cố định.
- [ ] Lệnh `ps`, `logs`, `exec` và `down` dùng lại **đúng tên project** đã dùng khi `up`.
- [ ] Tôi xác định dữ liệu trong volume có thể xóa hay không trước khi dùng `down --volumes`.

**Ghi nhớ:** Thứ tự ưu tiên xác định tên project là **`-p` → `COMPOSE_PROJECT_NAME` → top-level `name:` → tên project directory → thư mục hiện tại ở trường hợp dự phòng**. Hãy kiểm tra kết quả bằng `docker compose config`. Khi vận hành nhiều stack Compose trên cùng host, tên project rõ ràng và nhất quán giúp cô lập container, network, volume và giảm rủi ro thao tác nhầm; tuy nhiên vẫn phải kiểm soát host ports, tài nguyên dùng chung, secrets và dữ liệu bền vững.
