# Phân biệt `container_name`, `hostname` và tên service

## 1. Vì sao một container có nhiều loại tên?

Khi khai báo ứng dụng nhiều container bằng **Docker Compose**, bạn có thể gặp ba tên trông giống nhau nhưng phục vụ ba mục đích khác nhau:

- **Tên service** là khóa nằm ngay dưới `services:` trong file Compose, ví dụ `web`, `api` hoặc `db`. Compose dùng tên đó để quản lý service, và các container **cùng network** thường gọi nhau bằng DNS theo tên service.
- **`container_name`** là thuộc tính tùy chọn để chỉ định **tên Docker container cụ thể**, ví dụ `warehouse-web-fixed`. Nó thay tên container do Compose tự sinh và ảnh hưởng đến cách thao tác với đối tượng container trên Docker Engine.
- **`hostname`** là tên máy chủ hiển thị **bên trong container**; tiến trình có thể đọc nó qua lệnh `hostname` hoặc lời gọi API hệ điều hành. Nó không phải tên của service Compose.

Ba tên có thể **khác nhau hoàn toàn** trên cùng một container mà ứng dụng vẫn hoạt động bình thường. Ví dụ một service tên `api`, container có tên `demo-api-1`, còn lệnh `hostname` bên trong in ra `backend-node`.

Bài học thuộc chương **Khai báo service** của module **DEVOPS_DOCKER_COMPOSE**. Kiến thức phân biệt tên giúp bạn vận hành đúng stack phát triển, kiểm thử tích hợp và triển khai một máy chủ: cấu hình phụ thuộc, phân giải tên qua network, gắn volume, đọc log, chạy healthcheck, quản lý biến môi trường và khắc phục sự cố kết nối. **Tên không thay thế các cơ chế bảo mật, secrets, lưu dữ liệu hoặc khả năng sẵn sàng của dịch vụ**; mỗi cơ chế có trách nhiệm riêng.

Sau khi học, bạn có thể:

1. Xác định tên service, tên container và hostname từ file `compose.yaml` cùng kết quả lệnh Docker.
2. Giải thích vì sao `http://web:80` hoạt động từ container cùng network, dù container thực tế có tên khác `web`.
3. Nêu đúng giới hạn của `container_name` đối với scale, nhiều project cùng host và công việc CI chạy song song.
4. Biết khi nào nên dùng `hostname`, khi nào cần `network aliases` và vì sao phần lớn ứng dụng nên dựa vào tên service để giao tiếp.
5. Thực hành kiểm chứng bằng `docker compose ps`, `exec`, `logs` và truy vấn DNS/HTTP từ một container khác.

## 2. Bảng phân biệt nhanh

| Tiêu chí | Tên service | `container_name` | `hostname` |
| --- | --- | --- | --- |
| Khai báo ở đâu? | Khóa dưới `services:` | Thuộc tính của service | Thuộc tính của service |
| Ví dụ | `services: web:` | `container_name: web-fixed` | `hostname: web-node` |
| Mục đích chính | Định danh service trong **Compose model**, gọi từ CLI Compose và DNS nội bộ | Tên Docker container trên **Engine** | Tên host mà tiến trình **trong container** nhìn thấy |
| Bắt buộc? | **Có** để định nghĩa service | Không | Không |
| Nếu bỏ qua? | Không có service để khai báo | Compose tự đặt tên container, thường từ project, service, replica | Docker chọn hostname mặc định cho container |
| Dùng với `docker compose exec` | `docker compose exec web ...` | Không cần thay thế tên service ở lệnh Compose | Không dùng để chọn service |
| Dùng để các service cùng network kết nối? | **Nên dùng**, ví dụ `http://web:80` | Có thể được Docker DNS phân giải trong một số cấu hình mạng, nhưng không phải hợp đồng tên service nên phụ thuộc vào tên cố định | Không nên mặc định coi là DNS alias được Compose công bố |
| Ảnh hưởng đến scale? | Một service có thể có nhiều container/replica nếu cấu hình cho phép | **Cản trở scale** service vượt quá một container | Có thể trùng giữa nhiều replica; không phải định danh duy nhất |
| Phạm vi phân biệt | Theo project/model, DNS theo network | Tên container phải không xung đột trong cùng Docker Engine | Không gian hostname bên trong container |

**Câu ghi nhớ:** *Service name để Compose và các service gọi nhau; container name để Docker nhận diện đối tượng container; hostname để chương trình nhận diện host của chính nó.*

### Ví dụ ba tên khác nhau

```yaml
services:
  web:                          # tên service: web
    image: nginx:stable-alpine
    container_name: demo-web-01 # tên Docker container
    hostname: web-internal      # hostname bên trong container
```

Sau khi chạy đúng project, bạn dùng `docker compose exec web hostname` và nhận `web-internal`. Còn `docker compose ps` thường hiển thị container có tên `demo-web-01`. Một service khác cùng network dùng URL `http://web/` để gọi service này; không cần biết tên container hay hostname.

## 3. Tên service: giao diện ổn định của Compose

### 3.1. Tên service là khóa YAML

```yaml
services:
  api:
    image: nginx:stable-alpine

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: dev_only_password
```

Trong đoạn trên, `api` và `db` là hai tên service. `nginx:stable-alpine` và `postgres:16` là tên image, **không phải** tên service. Mật khẩu ví dụ chỉ phục vụ minh họa cú pháp; không dùng giá trị đơn giản này cho hệ thống thật hoặc commit secrets vào repository.

Compose dùng service name trong các lệnh:

```bash
# Cú pháp ví dụ; các service phải đã được khai báo trong compose.yaml
docker compose ps
docker compose logs api
docker compose exec api hostname
docker compose up -d db
```

Nếu khai báo `depends_on`, đối tượng phụ thuộc cũng được nêu bằng **tên service**:

```yaml
services:
  api:
    image: example-api:1.0    # image minh họa, không phải image sẵn có của lab
    depends_on:
      db:
        condition: service_healthy
  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: dev_only_password
```

`depends_on: db` tham chiếu service `db` trong **Compose model**. Khi có `condition: service_healthy` và healthcheck phù hợp, Compose chờ service phụ thuộc sẵn sàng trong lúc dựng stack. Cơ chế này **không** tự phục hồi kết nối bị mất về sau; ứng dụng vẫn cần timeout/retry hợp lý. Ngoài ra, service chỉ liên lạc được qua mạng nếu network thực sự cho phép.

### 3.2. Service name là DNS nội bộ theo network

Trên network do Compose quản lý, container có thể tìm container/service khác thông qua tên service, ví dụ:

```text
project: storefront-dev

       client container                  web container
       service: client                   service: web
       ┌────────────────┐                ┌──────────────────────┐
       │ GET http://web │ ─────────────> │ Nginx lắng nghe :80 │
       └────────────────┘                └──────────────────────┘
                  └──────── network của project ────────┘
```

Tên DNS `web` được phân giải từ **container thuộc network thích hợp**. Máy host của bạn không mặc nhiên phân giải được `web` theo Docker DNS, và `localhost` **bên trong `client`** trỏ tới chính `client`, không trỏ tới `web`.

Khi cần dùng một tên bổ sung như `frontend` hoặc `gateway` trên một network nhất định, khai báo **network alias** thay vì đổi hostname chỉ để hy vọng tạo tên DNS:

```yaml
services:
  web:
    image: nginx:stable-alpine
    networks:
      app_net:
        aliases:
          - frontend

  client:
    image: busybox:1.36
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    networks:
      - app_net

networks:
  app_net:
```

Trong trường hợp này, container `client` cùng `app_net` có thể gọi `web` **hoặc** alias `frontend`. Alias có phạm vi theo network; nếu nhiều container/service cùng dùng một alias, việc alias phân giải đến endpoint nào có thể không xác định. Vì vậy với phụ thuộc thông thường, **tên service** là lựa chọn dễ hiểu nhất.

### 3.3. Đổi tên service là thay đổi mô hình

Nếu sửa:

```diff
 services:
-  web:
+  frontend:
     image: nginx:stable-alpine
```

thì Compose coi `frontend` là **service mới**, không chỉ là đổi biệt danh của container `web`. Lần `up` sau có thể tạo tài nguyên mới cho `frontend`, còn container của `web` cũ được nhận diện là **orphan** nếu vẫn tồn tại trong project. Những service phụ thuộc, URL dùng DNS `web`, healthcheck hoặc script chạy `docker compose exec web` phải được điều chỉnh phù hợp. Dọn orphan chỉ khi đã kiểm tra đúng project và không còn cần tài nguyên cũ.

Đây là khác biệt căn bản so với chỉnh `hostname` hoặc `container_name` trên **cùng** một service.

## 4. `container_name`: đặt tên rõ ràng cho một Docker container

Khi bạn **không khai báo** `container_name`, Compose V2 thường tự tạo tên theo mẫu:

```text
<project>-<service>-<replica-index>
```

Ví dụ với project `shop-dev` và service `web`, container đầu tiên thường có tên `shop-dev-web-1`. Đây là dạng tên minh họa của Compose V2; một số chế độ tương thích hoặc cấu hình đặc biệt có thể hiển thị dấu phân cách khác. Không nên viết logic nghiệp vụ dựa vào công thức dựng tên này.

Khi thêm `container_name`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    container_name: shop-web-fixed
```

Docker Engine sẽ nhận diện container bằng tên được chọn là `shop-web-fixed`, thay vì tên Compose tự sinh. Bạn có thể dùng các công cụ Docker thấp hơn như `docker logs shop-web-fixed` để truy cập nó; còn từ Compose, **vẫn dùng tên service**:

```bash
docker compose logs web
docker compose exec web hostname
docker compose ps
```

### 4.1. Vì sao không nên thêm `container_name` theo thói quen?

**Giới hạn scale.** Compose **không thể scale service lên nhiều hơn một container** khi service đó có `container_name` cố định. Ví dụ:

```bash
# Nếu service web có container_name, lệnh này sẽ không scale được lên 3
docker compose up -d --scale web=3
```

Một tên container Docker duy nhất không thể đại diện cho ba container khác nhau trong Engine. Nếu cần nhiều replica để kiểm thử tải hoặc triển khai, hãy để Compose tự đặt tên, hoặc thiết kế discovery và cân bằng tải thích hợp.

**Xung đột giữa các project.** Tên container Docker phải duy nhất trong phạm vi một Docker Engine. Giả sử hai thư mục hoặc hai project đều khai báo:

```yaml
container_name: shop-web-fixed
```

Khi project thứ nhất đã tạo container `shop-web-fixed`, project thứ hai muốn tạo container cùng tên có thể nhận lỗi **name already in use / conflict**. Cờ `-p other-project` không tự đổi giá trị `container_name` mà bạn đã viết cố định trong YAML.

**Kém linh hoạt khi refactor.** Script phụ thuộc vào tên `shop-web-fixed` sẽ dễ bị ảnh hưởng khi đổi project hoặc môi trường. Dùng `docker compose -p shop-dev exec web ...` hoặc `docker compose -p shop-dev logs web` vừa rõ project vừa giữ được tên service là giao diện chính.

### 4.2. Khi nào `container_name` vẫn có ích?

Một container đơn lẻ trên máy phát triển đôi khi cần tích hợp với công cụ bên ngoài chỉ nhận **tên container Docker**. Trong tình huống có ràng buộc đó, bạn có thể đặt tên cố định, đồng thời ghi rõ:

- Service sẽ không scale được bằng Compose khi có `container_name`.
- Hai project cùng sử dụng Engine không được đặt trùng tên.
- Quy trình tạo, cập nhật và dọn container cần quản lý xung đột tên.

Với đa số ứng dụng đa container, nhất là stack phát triển/test có thể tái tạo, **bỏ `container_name`** là lựa chọn đơn giản và dễ vận hành hơn.

## 5. `hostname`: tên máy mà tiến trình trong container thấy

Docker tạo môi trường hostname riêng cho container. Thuộc tính:

```yaml
services:
  web:
    image: nginx:stable-alpine
    hostname: web-node
```

yêu cầu hostname của container là `web-node`. Bạn kiểm tra trực tiếp:

```bash
docker compose exec web hostname
```

Kết quả dự kiến:

```text
web-node
```

Ứng dụng có thể ghi hostname vào log, dùng nó như nhãn quan sát, hoặc có thành phần phần mềm yêu cầu hostname đã cấu hình. Tuy nhiên cần hiểu rõ các giới hạn:

1. **`hostname` không đổi tên service**: service vẫn là `web`. `docker compose logs web` và `docker compose exec web ...` vẫn dùng tên `web`.
2. **`hostname` không đổi tên đối tượng container** trên Docker Engine: nếu không có `container_name`, tên Docker container vẫn do Compose tự sinh.
3. **`hostname` không phải cam kết tên DNS dịch vụ** dành cho mọi container khác. Để truy cập ổn định trên network Compose, dùng service name hoặc `networks.<network>.aliases`.
4. **Hostname có thể trùng** giữa nhiều container hoặc nhiều project vì đó là danh tính bên trong từng container. Đừng dùng hostname làm khóa duy nhất cho logging, tracing, lưu trạng thái hoặc phân phối công việc nếu có thể có nhiều replica.

Một ví dụ thực tế: nếu nhiều replica của service `worker` cùng khai báo `hostname: worker-node`, các replica có thể cùng báo tên `worker-node` trong log. Để phân biệt instance, dùng thêm container ID hoặc nhãn/metadata thích hợp do nền tảng cung cấp; đừng mặc định `hostname` tự thêm chỉ số replica.

### Tên Docker DNS, `/etc/hosts` và hostname có gì khác?

Khi chạy `hostname`, bạn đang xem **hostname của chính container**. Khi chạy `nslookup web` trong container khác cùng network, bạn đang hỏi **hệ thống phân giải DNS** xem tên `web` dẫn tới đâu. Đây là hai cơ chế riêng.

Docker có thể cung cấp các bản ghi trong `/etc/hosts` hoặc cơ chế DNS cho tên container/alias tùy loại mạng và cấu hình. Vì vậy có trường hợp tên `container_name` hoặc hostname có vẻ cũng tra cứu được, nhưng một chương trình cần gọi **service Compose** nên dựa vào tên service hoặc alias được khai báo rõ. Không nên suy luận rằng chỉ cần điền `hostname: db` là service khác ở mọi network sẽ gọi được `db`.

## 6. Thực hành: quan sát ba tên trên cùng một stack

Lab sau sử dụng Nginx làm `web` và BusyBox làm `client`. Bạn sẽ:

- Quan sát **service name** được dùng làm địa chỉ HTTP trong network.
- Quan sát **hostname** được trả về khi thực thi lệnh bên trong container.
- Thêm **`container_name`** bằng file override và thấy tên container thay đổi nhưng cách gọi service vẫn giữ nguyên.
- Dựng thêm một project thứ hai để nhận ra tên service và hostname có thể được tái sử dụng ở những network project khác nhau, trong khi tên container cố định có nguy cơ xung đột.

### 6.1. Tạo `compose.yaml` của lab

Yêu cầu Docker Engine, Docker Compose V2 hoạt động và có quyền tải `nginx:stable-alpine`, `busybox:1.36`. Tạo một thư mục lab riêng, ví dụ `service-names-lab/`, rồi lưu nội dung:

```yaml
# compose.yaml
services:
  web:
    image: nginx:stable-alpine
    hostname: web-node
    networks:
      - app_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  client:
    image: busybox:1.36
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    depends_on:
      web:
        condition: service_healthy
    networks:
      - app_net

networks:
  app_net:
```

Giải thích:

- `web` và `client` là hai tên service. Cả hai cùng `app_net` nên `client` có thể phân giải `web`.
- `web` có `hostname: web-node`. Lúc đầu không có `container_name`, để Compose tự sinh tên Docker container.
- Healthcheck của `web` yêu cầu Nginx trả HTTP thành công trên cổng 80 **bên trong container**. Image Nginx Alpine được dùng ở đây có tiện ích `wget` cho kiểm tra đơn giản.
- `depends_on: condition: service_healthy` chờ `web` sẵn sàng khi khởi tạo `client`. Lệnh `while ... sleep` giữ BusyBox chạy để bạn dùng `exec` quan sát. Đây chỉ là client thử nghiệm, không phải mô hình tối ưu cho ứng dụng production.
- Không có `ports:` vì `client` kiểm thử `web` từ **network nội bộ**; Docker host không cần publish cổng. Không cần bind mount, volume hay secret để chứng minh sự khác nhau của ba loại tên. Khi bổ sung database thật, volume và secrets cần được khai báo, bảo vệ và vận hành riêng.

### 6.2. Chạy project và xem tên do Compose sinh

Đứng trong thư mục có `compose.yaml`:

```bash
docker compose -p names-lab -f compose.yaml config --quiet
docker compose -p names-lab -f compose.yaml up -d --wait
docker compose -p names-lab -f compose.yaml ps
docker compose -p names-lab -f compose.yaml ps -q web
```

`-p names-lab` cố định project name cho mọi bước, tránh phụ thuộc tên thư mục hoặc biến `COMPOSE_PROJECT_NAME` có sẵn trong shell. Nếu phiên bản Compose cũ không hỗ trợ `--wait`, dùng `up -d` rồi quan sát `ps` và `logs` cho đến khi `web` healthy.

Bạn thường thấy container có tên tương tự:

```text
names-lab-web-1
names-lab-client-1
```

Đây là **tên Docker container**, không phải giá trị `hostname` mà bạn sắp đọc. ID từ `ps -q web` là một định danh khác, hữu ích khi cần kiểm tra container có được tạo lại sau cập nhật hay không.

### 6.3. Kiểm tra hostname và DNS service

```bash
# Bên trong web: kiểm tra hostname do container nhìn thấy
docker compose -p names-lab -f compose.yaml exec -T web hostname

# Bên trong client: hỏi DNS trên network Compose
docker compose -p names-lab -f compose.yaml exec -T client nslookup web

# Bên trong client: gọi service web theo DNS service name
docker compose -p names-lab -f compose.yaml exec -T client wget -qO- http://web/
```

Kết quả cần quan sát:

1. `hostname` trong `web` trả về **`web-node`**.
2. `nslookup web` từ `client` trả về địa chỉ IP nội bộ của endpoint `web`. **Không nên chép cố định IP**, vì container có thể nhận IP mới khi được tạo lại.
3. `wget` từ `client` tải trang chào mừng mặc định của Nginx. Tên trong URL là **`web`**, dù tên Docker container là `names-lab-web-1` và hostname trong container là `web-node`.

Sơ đồ đối chiếu:

```mermaid
flowchart LR
    C["service: client<br/>container: names-lab-client-1"]
    subgraph N["network: names-lab_app_net"]
      C
      W["service: web<br/>container: names-lab-web-1<br/>hostname: web-node"]
    end
    C -->|"DNS web → HTTP :80"| W
```

Với các lệnh trên, `exec -T` không yêu cầu terminal tương tác, thuận tiện khi chạy từ CI hoặc công cụ tự động. Nếu `web` không healthy, xem `docker compose -p names-lab -f compose.yaml logs web` trước khi kết luận DNS lỗi.

### 6.4. Thêm `container_name` nhưng giữ nguyên service/hostname

Tạo file thứ hai tên `compose.named.yaml` trong cùng thư mục:

```yaml
# compose.named.yaml
services:
  web:
    container_name: demo-web-fixed
```

Đây là **file override** được ghép với `compose.yaml`, chỉ thay một thuộc tính của service `web`. Chạy:

```bash
docker compose -p names-lab \
  -f compose.yaml -f compose.named.yaml config

docker compose -p names-lab \
  -f compose.yaml -f compose.named.yaml up -d --wait

docker compose -p names-lab \
  -f compose.yaml -f compose.named.yaml ps
```

Kết quả mong đợi:

- Container thuộc service `web` giờ có tên **`demo-web-fixed`**, vì override khai báo `container_name`. Compose thường tạo lại container `web` để áp dụng cấu hình mới.
- Tên **service vẫn là `web`**; dùng `docker compose ... exec web`, `... logs web` và `... ps` như trước.
- Hostname trong `web` vẫn là **`web-node`** vì cấu hình `hostname` không đổi.
- `client` tiếp tục có thể gọi **`http://web/`** từ network chung. Việc tạo lại `web` có thể đổi IP container; kết nối mới dùng DNS service name nên không cần cấu hình cứng IP.

Kiểm chứng:

```bash
docker compose -p names-lab \
  -f compose.yaml -f compose.named.yaml exec -T web hostname

docker compose -p names-lab \
  -f compose.yaml -f compose.named.yaml exec -T client wget -qO- http://web/

docker compose -p names-lab \
  -f compose.yaml -f compose.named.yaml logs --tail=20 web
```

| Thời điểm | Service name | Docker container name của `web` | Hostname trong `web` | URL từ `client` |
| --- | --- | --- | --- | --- |
| Chỉ dùng `compose.yaml` | `web` | Thường `names-lab-web-1` | `web-node` | `http://web/` |
| Dùng thêm `compose.named.yaml` | `web` | `demo-web-fixed` | `web-node` | `http://web/` |

Lưu ý các ví dụ trên dùng **một** replica của `web`. Với override `container_name` còn hiệu lực, không thể tăng `web` lên nhiều replica bằng `--scale web=2`. Đó là khác biệt quan trọng khi chạy kiểm thử tải hoặc nhiều bản ứng dụng.

### 6.5. Kiểm tra rủi ro xung đột nhiều project

Trước tiên dọn project vừa thực hành với **đúng bộ file** đã dùng:

```bash
docker compose -p names-lab \
  -f compose.yaml -f compose.named.yaml down
```

Sau đó dùng **chỉ file `compose.yaml`**, nghĩa là không còn `container_name` cố định:

```bash
docker compose -p names-a -f compose.yaml up -d --wait
docker compose -p names-b -f compose.yaml up -d --wait

docker compose -p names-a -f compose.yaml ps
docker compose -p names-b -f compose.yaml ps

docker compose -p names-a -f compose.yaml exec -T web hostname
docker compose -p names-b -f compose.yaml exec -T web hostname
```

Bạn thấy hai project có các container **riêng** (tên thường bắt đầu bằng `names-a-` và `names-b-`), network **riêng**, nhưng lệnh `hostname` ở cả hai container `web` đều có thể trả **`web-node`**. Điều này hợp lệ: hostname không cần duy nhất trên toàn Engine.

Từ `client` của từng project, tên DNS `web` trỏ vào `web` **trong network project tương ứng**:

```bash
docker compose -p names-a -f compose.yaml exec -T client wget -qO- http://web/
docker compose -p names-b -f compose.yaml exec -T client wget -qO- http://web/
```

Nếu cả hai project này cùng dùng thêm override `compose.named.yaml` thì chúng sẽ cạnh tranh tên Docker container `demo-web-fixed`. Chỉ project đầu tiên tạo được container với tên đó; project khác sẽ gặp xung đột tên. Vì vậy file Compose dùng cho CI song song thường **không** đặt `container_name` cứng.

Dọn đúng hai project lab sau khi kiểm tra:

```bash
docker compose -p names-a -f compose.yaml down
docker compose -p names-b -f compose.yaml down
```

Lab này không khai báo named volume nên `down` là đủ. Nếu bạn bổ sung dữ liệu bền vững vào một stack thật, cần quyết định rõ giữ hay xóa volume, backup ra sao; tránh dùng `down --volumes` chỉ để xử lý tên container.

## 7. Phân biệt khi đọc file cấu hình và log

Xem ví dụ một service ứng dụng:

```yaml
name: checkout-dev
services:
  api:
    image: example/checkout-api:1.2.0  # đường dẫn image minh họa
    hostname: checkout-worker
    environment:
      REDIS_HOST: cache
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - backend

  cache:
    image: redis:7-alpine
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

networks:
  backend:
```

Đây là đoạn **minh họa cách đặt tên**; image API `example/checkout-api:1.2.0` không được cung cấp cho lab. Chú ý:

- `checkout-dev` là **project name**, không phải tên container hoặc service.
- `api` là **service name**; ứng dụng dùng `REDIS_HOST=cache` để truy cập Redis qua tên **service `cache`**.
- `checkout-worker` là **hostname bên trong** container `api`, hữu ích nếu ứng dụng muốn hiển thị tên đó trong log.
- `checkout-dev-api-1` là một **tên container thường thấy** khi Compose tự đặt tên.
- `depends_on: cache` tham chiếu **service** và điều kiện healthy, không tham chiếu hostname.

Khi phân tích log:

```bash
docker compose -p checkout-dev logs api
docker compose -p checkout-dev exec api hostname
```

Lệnh `logs api` lọc theo **service name** `api`. Dòng log có thể chứa hostname `checkout-worker` do ứng dụng in ra, nhưng hostname đó không phải bằng chứng rằng container có tên Docker giống hệt. Với nhiều replica, nên kết hợp timestamp, service, container ID và trace ID để phân biệt luồng xử lý; chỉ hostname có thể chưa đủ.

## 8. Các trường hợp dễ gây hiểu sai

### 8.1. Dùng `localhost` thay cho tên service

Một container `api` có cấu hình `DB_HOST=localhost` trong khi database là service `db` khác. Lúc đó `localhost` trỏ tới **container `api`**. Trong network chung, địa chỉ thường đúng phải là **`db`** kèm cổng **nội bộ** của database. Đổi `hostname: db` ở container `db` không sửa được việc `api` đang gọi nhầm `localhost`.

### 8.2. Đặt `container_name` giống tên service

```yaml
services:
  db:
    image: postgres:16
    container_name: db
```

Ở đây cùng một chuỗi `db` vừa là tên service vừa là tên container, nên rất dễ tưởng hai khái niệm là một. Nhưng nếu đổi `container_name: db-fixed`, tên service vẫn là `db` và service khác vẫn nên gọi `db:5432` khi ở cùng network. Việc dùng tên trùng nhau chỉ là **lựa chọn cấu hình**, không phải quy tắc bắt buộc của Compose.

### 8.3. Dùng `hostname` để «đổi DNS» cho service

Muốn các container khác truy cập `web` bằng tên `frontend`, một người sửa `hostname: frontend` rồi giả định `http://frontend` luôn hoạt động. Cách đáng tin cậy là khai báo **network alias** hoặc điều chỉnh tên service có chủ đích. `hostname` chủ yếu điều khiển tên host của chính container.

### 8.4. Không chung network

Hai service thuộc cùng Compose project **chưa chắc** nhìn thấy nhau nếu chúng được đặt trên các network riêng, không có network chung. Tên service là tên DNS theo **phạm vi network**, không phải dịch vụ định vị toàn cục trên mọi Docker network. Hãy kiểm tra `networks:` của từng service, firewall liên quan và cổng lắng nghe bên trong container.

### 8.5. Container name cố định phá vỡ tính song song của CI

Hai job test dùng `-p ci-101` và `-p ci-102` nhưng cùng một `container_name: api-test`. Dù project name khác nhau, job thứ hai có thể gặp lỗi trùng tên trên Engine. Bỏ `container_name`, giữ project name duy nhất cho mỗi job, và tránh publish trùng host port. Các service trong job test thường nên giao tiếp qua tên service và network riêng.

### 8.6. Đổi tên service khi đang lưu dữ liệu

Nếu đổi tên service `db` thành `database`, Compose có thể tạo container mới cho service mới. Named volume khai báo ở **cấp project** có thể được gắn lại nếu đường dẫn và cấu hình volume được giữ đúng, nhưng điều này cần được kiểm tra chứ không nên suy đoán. Đừng dùng `down --volumes` để «dọn tên cũ» khi chứa dữ liệu thật; hãy sao lưu, xác định volume thực tế và lên kế hoạch migration trước.

### 8.7. Đặt tên chưa giải quyết được secrets hay healthcheck

Nếu service không kết nối Redis vì sai mật khẩu, sửa `hostname` hoặc `container_name` thường không giải quyết đúng nguyên nhân. Kiểm tra biến môi trường, cách mount secrets, quyền đọc file và chính sách xác thực. Nếu container «running» nhưng service chưa sẵn sàng, dùng healthcheck thích hợp và cơ chế retry trong ứng dụng; tên DNS đúng chỉ giải quyết **khâu tìm endpoint**.

## 9. Bảng chẩn đoán nhanh

| Triệu chứng | Khả năng liên quan đến tên | Cách kiểm tra |
| --- | --- | --- |
| `docker compose exec web ...` báo không có service | Nhập sai **tên service**, dùng nhầm project hoặc bộ file `-f` | Xem `docker compose config --services`, `ps`; dùng đúng project |
| `docker logs demo-web-fixed` báo không tồn tại | Container không có `container_name` đó, hoặc đã bị tạo lại/xóa | Dùng `docker compose ps` và `docker compose logs web` |
| Lệnh `hostname` in `web-node` nhưng `ps` in `names-lab-web-1` | Hoàn toàn bình thường: hai loại tên khác nhau | Đối chiếu `hostname:`, `container_name:` và `ps` |
| `client` không phân giải được `web` | Không chung network, sai tên service, service chưa có endpoint | Xem `docker compose config`, network của hai service, `exec client nslookup web` |
| Hai project xung đột tên container | Dùng cùng `container_name` cố định | Bỏ thuộc tính đó hoặc đặt tên riêng thật sự; ưu tiên tên tự sinh |
| `--scale web=3` không chạy được | Service có `container_name` | Bỏ `container_name`; đánh giá cổng publish/kiến trúc scaling |
| `http://localhost:80` trong `client` không gọi được Nginx | `localhost` chỉ tới chính `client` | Thử `http://web:80` trong network chung |
| `http://web:80` không truy cập từ host | Docker DNS service chủ yếu dành cho container cùng network | Dùng `ports` để publish khi thật sự cần host truy cập; kiểm soát IP bind |
| Đổi service `db` thành `database` rồi vẫn thấy container cũ | Service cũ có thể thành orphan | Xác định tài nguyên cũ, cập nhật phụ thuộc và dọn có kiểm soát |
| Log nhiều replica cùng ghi hostname giống nhau | `hostname` cố định trên service | Kết hợp container ID, service, timestamp/trace để phân biệt |

Một chuỗi kiểm tra thực tế trong lab:

```bash
# Model hiệu lực và danh sách service
docker compose -p names-lab -f compose.yaml config
docker compose -p names-lab -f compose.yaml config --services

# Container thực tế, trạng thái và ID của service
docker compose -p names-lab -f compose.yaml ps
docker compose -p names-lab -f compose.yaml ps -q web

# Hostname trong container và DNS từ client
docker compose -p names-lab -f compose.yaml exec -T web hostname
docker compose -p names-lab -f compose.yaml exec -T client nslookup web

# Log theo tên service
docker compose -p names-lab -f compose.yaml logs --tail=50 web
```

Nếu bạn đang thực hành **override `compose.named.yaml`**, phải thêm `-f compose.named.yaml` vào **mọi lệnh kiểm tra liên quan** để xem cùng cấu hình đã dùng lúc `up`. Trong môi trường thực tế, còn cần giữ đúng Docker context và tên project đã tạo tài nguyên.

## 10. Bài tập áp dụng

### Bài 1. Đọc ba tên

Cho cấu hình:

```yaml
name: billing-test
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    container_name: billing-fixed
    hostname: processor-a
```

Hãy trả lời: project name, service name, container name, hostname lần lượt là gì? Dùng lệnh Compose nào để thực thi `hostname` trong container?

**Đáp án gợi ý:** Project `billing-test`; service `worker`; container `billing-fixed`; hostname `processor-a`. Lệnh `docker compose exec worker hostname`, không dùng tên container thay cho tên service ở vị trí đó.

### Bài 2. Dự đoán đường kết nối

Một service `api` phải gọi service `cache` qua Redis cổng 6379, cả hai cùng network `backend`. Container Redis có `container_name: redis-dev-fixed` và `hostname: cache-node`. Đặt `CACHE_HOST` trong `api` là gì để phụ thuộc vào giao diện service Compose?

**Đáp án gợi ý:** `CACHE_HOST=cache` và cổng `6379`; Docker DNS trong network chung dùng tên service. Không cần phụ thuộc vào `redis-dev-fixed` hoặc `cache-node`.

### Bài 3. Vì sao scale thất bại?

Service `web` có `container_name: frontend-one`. Người học thử `docker compose up -d --scale web=4`. Hãy giải thích nguyên nhân, thay đổi cần thiết và vấn đề khác vẫn có thể gặp nếu bốn replica cùng publish một host port cố định.

**Đáp án gợi ý:** `container_name` cố định ngăn scale nhiều replica; bỏ thuộc tính này để Compose tự đặt tên mỗi container. Nếu cấu hình publish một host IP:port giống nhau cho tất cả replica, vẫn có xung đột cổng; cần cách expose/balancing thích hợp.

### Bài 4. Hai project cùng hostname

Project `a` và project `b` có cùng nội dung Compose với service `web` đặt `hostname: web-node`, không có `container_name`, mỗi project có network riêng. Điều gì có thể giống và khác nhau giữa hai container `web`?

**Đáp án gợi ý:** Chúng có thể cùng hostname `web-node` và cùng tên service `web` trong hai phạm vi project/network khác nhau, nhưng ID/container name/network riêng. Từ client thuộc project nào, DNS `web` dẫn tới service trong network tương ứng.

### Bài 5. Sửa lỗi thực tế

Trong `api`, `DB_HOST=localhost`; service PostgreSQL có tên `db` và đặt `hostname: pg-internal`. Kết nối thất bại. Hãy nêu ba kiểm tra cần làm trước khi đổi tên tùy tiện.

**Đáp án gợi ý:** (1) Kiểm tra `api` và `db` cùng network; (2) dùng `DB_HOST=db` và cổng nội bộ PostgreSQL, xác minh phân giải DNS; (3) kiểm tra PostgreSQL đã ready và credentials/secret chính xác, dùng healthcheck cùng retry khi cần. `hostname: pg-internal` không khiến `localhost` bên trong `api` chuyển sang database.

### Bài 6. Nhận biết thay đổi sau `up`

Bạn chỉ sửa `hostname: old-node` thành `hostname: new-node`, giữ nguyên service name `web`. Sau `docker compose up -d`, dự đoán điều gì thường xảy ra với container ID, kết quả `hostname` và DNS `web`?

**Đáp án gợi ý:** Compose thường tạo lại container `web` vì cấu hình thay đổi, nên container ID đổi; `hostname` bên trong trả `new-node`; tên service vẫn là `web` và các service cùng network tiếp tục truy cập qua DNS `web`, dù địa chỉ IP container có thể đổi.

## 11. Checklist khi đặt tên trong Compose

- [ ] Tôi biết chính xác **service name** của mỗi thành phần và dùng nó trong `depends_on`, `logs`, `exec`.
- [ ] Tôi dùng service name (hoặc network alias có chủ đích) cho kết nối giữa các container có **network chung**.
- [ ] Tôi không nhầm `localhost` bên trong container với máy host hoặc container khác.
- [ ] Tôi để Compose tự sinh tên container trừ khi có lý do rõ ràng phải dùng `container_name`.
- [ ] Tôi biết `container_name` cố định cản trở scale và có thể xung đột giữa các project trên một Engine.
- [ ] Tôi chỉ dùng `hostname` để đáp ứng nhu cầu tên host **bên trong container**, không mặc định dùng nó làm DNS service.
- [ ] Tôi xác định đúng project và bộ file `-f` trước khi `up`, `exec`, `logs` hoặc `down`.
- [ ] Tôi kiểm tra network, cổng nội bộ, healthcheck, secrets và retry trước khi kết luận sự cố là do tên.
- [ ] Tôi bảo vệ named volume và dữ liệu bền vững khi thay đổi tên service hoặc tạo lại container.

**Ghi nhớ:** Trong Docker Compose, **tên service** là định danh ổn định ở cấp mô hình ứng dụng và là lựa chọn chuẩn cho giao tiếp DNS trên network phù hợp; **`container_name`** đặt tên một đối tượng container trên Docker Engine nhưng hạn chế scale và tính độc lập giữa các project; còn **`hostname`** chỉ tên host mà tiến trình bên trong container nhận thấy. Phân biệt đúng ba tên giúp stack phát triển và kiểm thử dễ tái tạo, giảm lỗi kết nối và giảm nguy cơ vận hành nhầm trên một máy chủ.
