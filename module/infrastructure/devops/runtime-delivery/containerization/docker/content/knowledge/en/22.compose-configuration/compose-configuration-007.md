# Đặt tên project để tránh trộn môi trường và tài nguyên

Một nhóm phát triển có thể chạy cùng một ứng dụng Docker Compose cho nhiều mục đích: `dev` để viết code, `staging` để thử bản phát hành, một môi trường review cho từng pull request và nhiều lần chạy test song song trên CI. Nếu tất cả dùng **cùng Compose project name** trên một Docker Engine, chúng có thể bị coi là **cùng một nhóm tài nguyên**, dù người triển khai nghĩ rằng mỗi thư mục hoặc mỗi lần chạy là độc lập.

Hậu quả có thể thấy ngay: lệnh `docker compose up` ở một nơi tác động đến service của nơi khác; danh sách container xuất hiện lẫn nhau; một lệnh `down --remove-orphans` dọn nhầm workload; hoặc data volume bị dùng lại khi không mong muốn. Vì vậy, **đặt tên project rõ ràng và nhất quán là một biện pháp cơ bản để tách môi trường**, chứ không đơn thuần để output của `docker ps` đẹp hơn.

Bài thuộc chương **Cấu hình Compose** của module Docker, liên hệ với Docker Engine, container networking, volumes, Compose CLI, quy trình CI/CD và vận hành an toàn. Trọng tâm là **cách Compose chọn tên project, tài nguyên nào được đặt tên theo project, cách kiểm chứng và những ngoại lệ làm các môi trường vẫn đụng nhau**.

> **Phạm vi thực hành:** Dùng Docker Compose v2 qua lệnh `docker compose` trên Docker Engine/Docker Desktop. Lab chạy hai project mang tên `compose-name-lab-dev` và `compose-name-lab-staging`, chỉ dùng image `busybox:1.36`, không mở host port và không cần database thật. **Chỉ chạy trên Docker host thực hành** sau khi xác nhận các tên lab chưa bị sử dụng bởi dự án khác.

## 1. Project là ranh giới quản lý trong Compose

Một `compose.yaml` mô tả service và các tài nguyên như networks, named volumes. Khi Compose tạo chúng trên Docker Engine, nó gắn các đối tượng đó vào **một project**; project name giúp phân biệt các lần triển khai.

Ví dụ cùng hai service `web` và `db`:

```mermaid
flowchart TB
    SOURCE["Một mô tả Compose<br/>services: web, db<br/>volumes: db-data"]
    SOURCE --> DEV["Project: shop-dev"]
    SOURCE --> STG["Project: shop-staging"]
    DEV --> DC["shop-dev-web-1<br/>shop-dev-db-1"]
    DEV --> DN["shop-dev_default"]
    DEV --> DV["shop-dev_db-data"]
    STG --> SC["shop-staging-web-1<br/>shop-staging-db-1"]
    STG --> SN["shop-staging_default"]
    STG --> SV["shop-staging_db-data"]
```

Đây là **sơ đồ quy ước tên thông dụng**, không phải output được đo trực tiếp. Container trong Compose v2 thường có dấu gạch nối giữa project, service và số replica; một số môi trường tương thích cũ có thể khác. Network/volume do Compose quản lý thường có tên dạng `PROJECT_NETWORK` hoặc `PROJECT_VOLUME`.

| Đối tượng | Tên logic trong YAML | Tên tài nguyên Docker thường gặp |
| --- | --- | --- |
| Project | `shop-dev` | Tham số điều phối, không phải container |
| Service | `web` | Container `shop-dev-web-1` |
| Service | `db` | Container `shop-dev-db-1` |
| Network mặc định | `default` | `shop-dev_default` |
| Named volume | `db-data` | `shop-dev_db-data` |
| Service name DNS | `db` | Được dùng trong network của project, chẳng hạn `db:5432` |

**Project name không phải tên service:** Với hai project `shop-dev` và `shop-staging`, cả hai có thể có service tên `db`. Trong mỗi network mặc định riêng, `db` được phân giải đến container của **project tương ứng**. Không cần nhồi tên môi trường vào mọi service name nếu project đã phân biệt chúng.

### 1.1. Project name không phải ranh giới bảo mật tuyệt đối

Project name giúp Compose đặt tên và quản lý tài nguyên riêng. Nó **không tự bảo vệ** dữ liệu nếu hai service cùng bind một thư mục host, dùng chung một external volume/network, chia sẻ cùng Docker daemon có người quản trị rộng quyền, hoặc publish lên cùng cổng host.

Một project khác tên cũng có thể **chủ động kết nối vào một network/volume có thể truy cập** nếu actor có quyền Docker Engine tương ứng. Vì thế “khác project” là **mức cô lập vận hành theo mặc định**, không phải cơ chế IAM, container sandbox bảo đảm hoặc tenant security boundary.

## 2. Docker Compose quyết định project name theo thứ tự nào?

Compose có nhiều cách chọn tên project. Theo Docker Docs, **thứ tự ưu tiên từ cao đến thấp** là:

| Ưu tiên | Nguồn tên project | Ví dụ |
| --- | --- | --- |
| **1 — cao nhất** | CLI `-p` hoặc `--project-name` | `docker compose -p shop-dev up -d` |
| **2** | Biến môi trường `COMPOSE_PROJECT_NAME` | `COMPOSE_PROJECT_NAME=shop-dev` |
| **3** | Trường top-level `name:` trong Compose file | `name: shop-dev` |
| **4** | Tên thư mục project chứa Compose file, hoặc theo file đầu tiên trong danh sách `-f` | Thư mục `shop-dev/` |
| **5 — thấp nhất** | Tên thư mục làm việc hiện tại nếu không chỉ định Compose file | Thư mục chạy CLI |

Khi truyền **nhiều Compose files** bằng `-f` và có các trường `name:`, **giá trị `name:` cuối cùng trong chuỗi file được hợp nhất** có hiệu lực, trừ khi bị `-p` hoặc `COMPOSE_PROJECT_NAME` ghi đè.

Tên project hợp lệ chỉ có **chữ thường a–z, số 0–9, dấu gạch nối `-` hoặc gạch dưới `_`**, và **phải bắt đầu bằng chữ thường hoặc chữ số**. Ví dụ:

| Tên | Kết quả | Lý do |
| --- | --- | --- |
| `shop-dev` | Hợp lệ | Chữ thường và dấu `-` |
| `shop_staging2` | Hợp lệ | Chữ thường, dấu `_` và số |
| `pr42` | Hợp lệ | Bắt đầu bằng chữ thường |
| `2shop` | Hợp lệ | Bắt đầu bằng chữ số |
| `ShopDev` | Không hợp lệ | Có chữ hoa |
| `shop.dev` | Không hợp lệ | Có dấu chấm |
| `-shop` | Không hợp lệ | Bắt đầu bằng dấu `-` |
| `shop dev` | Không hợp lệ | Có khoảng trắng |

Không nên chỉ thay dấu cách bằng khoảng trắng khác hoặc nhồi tên project quá dài. Một quy ước ngắn, ổn định, dễ truy vết sẽ tốt hơn.

### 2.1. Cách 1: chỉ định -p ngay trên CLI

```bash
docker compose -p shop-dev config
docker compose -p shop-dev up -d
docker compose -p shop-dev ps
docker compose -p shop-dev down
```

`-p` áp dụng **cho lần gọi Compose hiện tại**; nó **không tự sửa file Compose** và không bảo đảm terminal/lệnh tiếp theo dùng lại cùng tên. Tất cả bước của quy trình — `up`, `logs`, `exec`, `ps`, `down` — cần chỉ định **cùng project name** hoặc có cấu hình chọn tên nhất quán.

Đây là cách rõ ràng và phù hợp cho CI pipeline, các bài lab và lệnh được viết trong scripts triển khai.

### 2.2. Cách 2: COMPOSE_PROJECT_NAME

Trong Bash, có thể truyền biến môi trường cho một lần gọi:

```bash
COMPOSE_PROJECT_NAME=shop-dev docker compose config
COMPOSE_PROJECT_NAME=shop-dev docker compose up -d
COMPOSE_PROJECT_NAME=shop-dev docker compose ps
```

Hoặc export trong một phiên shell:

```bash
export COMPOSE_PROJECT_NAME=shop-dev
docker compose config
docker compose up -d
docker compose ps
unset COMPOSE_PROJECT_NAME
```

**Đừng quên biến tồn tại trong terminal**: nếu đã `export COMPOSE_PROJECT_NAME`, sau đó vào thư mục dự án khác và chạy `docker compose up`, project name mới **có thể vẫn là `shop-dev`**. Vì vậy nên dùng biến chỉ có hiệu lực cho job/session phù hợp hoặc áp dụng rõ `-p`.

Compose cũng có thể nhận `COMPOSE_PROJECT_NAME` qua các cơ chế tải file môi trường khi cấu hình Compose phù hợp. Hãy kiểm tra **project name đã được phân giải** bằng `docker compose config` thay vì suy từ nội dung một file `.env` mà chưa xét biến môi trường đang có trong shell.

### 2.3. Cách 3: top-level name trong Compose file

```yaml
name: shop-dev

services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

Trường `name:` ở top-level là tên project mặc định của cấu hình này nếu không có `-p` hoặc `COMPOSE_PROJECT_NAME` cao ưu tiên hơn.

Để một file Compose có thể dùng chung qua môi trường, có thể kết hợp interpolation:

```yaml
name: ${STACK_PROJECT:-shop-dev}

services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

Khi `STACK_PROJECT` không có giá trị, Compose dùng `shop-dev`. Khi CI truyền `STACK_PROJECT=shop-pr42`, top-level name trở thành `shop-pr42` — **nhưng vẫn chịu ưu tiên thấp hơn `-p` và `COMPOSE_PROJECT_NAME`**.

**Không cần khai báo top-level `version:` chỉ để dùng `name:`**. Compose Specification hiện coi trường `version` là thuộc tính tương thích cũ, không bắt buộc để chọn schema.

### 2.4. Cách 4: mặc định theo thư mục

Nếu chạy trong thư mục `/projects/checkout/` với `compose.yaml`:

```bash
cd /projects/checkout
docker compose config
docker compose up -d
```

Khi không có cơ chế đặt tên cao hơn, project name thường là `checkout`. Đặt tên theo thư mục rất tiện cho dự án riêng trên máy cá nhân nhưng **dễ gây va chạm trên CI/shared host** nếu nhiều working copies đều có basename giống nhau như `app`, `repo`, `backend`.

Nếu tên thư mục chứa chữ hoa, dấu cách hoặc ký tự không hợp lệ, hãy chọn project name hợp lệ bằng một trong các cách trên thay vì mong Compose luôn tự sửa tên như ý.

## 3. Bảng quyết định khi nhiều nguồn tên cùng xuất hiện

Giả sử `compose.yaml` chứa:

```yaml
name: from-file
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

| Thông tin có sẵn | Tên được chọn | Nguyên nhân |
| --- | --- | --- |
| Chỉ file có `name: from-file` | `from-file` | Top-level name |
| Shell có `COMPOSE_PROJECT_NAME=from-env` | `from-env` | Env cao ưu tiên hơn file |
| Shell có env, nhưng CLI chạy `-p from-cli` | `from-cli` | CLI cao nhất |
| Không có env và không có `name:`, thư mục `shop/` | `shop` | Tên thư mục project |
| Hai file `-f base.yaml -f env.yaml` lần lượt có `name: base` và `name: env` | `env` | File `name` cuối cùng thắng nếu không có CLI/env |

Kiểm tra *trước khi thay đổi container*:

```bash
# Chỉ đọc/chuẩn hóa Compose model; không tạo container hay xóa dữ liệu.
docker compose -p from-cli config

# Liệt kê service, networks và volumes được khai báo trong model.
docker compose -p from-cli config --services
docker compose -p from-cli config --networks
docker compose -p from-cli config --volumes
```

Output `docker compose config` thường có tên project đã phân giải dưới khóa `name:`. Nếu kết quả không đúng mong đợi, **không chạy up/down vội**; điều chỉnh `-p`, env, top-level name hoặc đường dẫn file trước.

## 4. Các tài nguyên được phân tách theo project như thế nào?

Với cấu hình Compose đơn giản:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - app-data:/data

volumes:
  app-data:
```

Lúc chạy cùng file này bằng hai project name, Compose thông thường tạo:

| Loại | Project `compose-name-lab-dev` | Project `compose-name-lab-staging` |
| --- | --- | --- |
| Service logic | `app` | `app` |
| Container (quy ước v2) | `compose-name-lab-dev-app-1` | `compose-name-lab-staging-app-1` |
| Network mặc định | `compose-name-lab-dev_default` | `compose-name-lab-staging_default` |
| Named volume | `compose-name-lab-dev_app-data` | `compose-name-lab-staging_app-data` |
| DNS nội bộ | `app` trên mạng dev | `app` trên mạng staging |

**Dữ liệu ghi vào volume của dev không tự xuất hiện ở volume staging** chỉ vì hai file Compose giống nhau. Đây là sự tách biệt mong muốn cho database hoặc dữ liệu test.

Tuy nhiên, các ví dụ này là **quy ước mặc định**. Nếu dùng `container_name:`, `volumes.<key>.name:`, `networks.<key>.name:`, `external: true`, bind mounts hoặc host ports, một số tài nguyên **không còn được project-scoped theo quy tắc trên**.

### 4.1. Kiểm tra labels thay vì chỉ đoán theo tên

Compose gán metadata labels cho một số tài nguyên được quản lý, chẳng hạn:

- `com.docker.compose.project` cho project sở hữu tài nguyên.
- `com.docker.compose.service` cho service trên container.
- `com.docker.compose.network` cho mạng do Compose quản lý.
- `com.docker.compose.volume` cho named volume do Compose quản lý.

Các lệnh kiểm tra sau hữu ích trên Docker host chạy bài lab:

```bash
docker ps -a --filter label=com.docker.compose.project=compose-name-lab-dev
docker network ls --filter label=com.docker.compose.project=compose-name-lab-dev
docker volume ls --filter label=com.docker.compose.project=compose-name-lab-dev

docker compose -p compose-name-lab-dev ps -a
docker compose ls
```

Việc đọc labels giúp tránh nhầm tài nguyên khi nhiều project dùng tên service giống nhau. Nhưng **không dựa vào một prefix tên duy nhất để quyết định xóa tài nguyên**; cần kiểm tra đối tượng có thực sự thuộc môi trường mình quản lý không.

## 5. Bài lab: chạy dev và staging từ cùng compose.yaml

Đây là phần cốt lõi của bài. Ta cố tình **không khai báo top-level `name:`** trong file, để thấy hiệu quả của `-p` và tránh phụ thuộc tên thư mục.

### 5.1. Chuẩn bị file Compose và kiểm tra xung đột

Trong **một thư mục mới dành cho lab**, tạo `compose.yaml`:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - app-data:/data

volumes:
  app-data: {}
```

Trước khi chạy, kiểm tra tên lab **chưa được sử dụng** trên Docker Engine của bạn:

```bash
docker compose -p compose-name-lab-dev ps -a
docker compose -p compose-name-lab-staging ps -a

docker volume ls --filter name=compose-name-lab
docker network ls --filter name=compose-name-lab
```

Nếu đã có container/volume/network thật mang những tên này và không phải do bạn tạo cho bài lab, **dừng lại, chọn tên bài lab khác** và thay đồng bộ tên project trong các lệnh. Không ghi đè hoặc xóa tài nguyên chưa xác định chủ sở hữu.

### 5.2. Kiểm tra tên project đã phân giải

```bash
docker compose -p compose-name-lab-dev config
docker compose -p compose-name-lab-staging config
```

Chỉ khác `-p` nhưng tên project trong output khác nhau. Khi file Compose có volume `app-data`, tên thực tế ở Engine được tách theo project sau khi tạo resources.

### 5.3. Chạy hai môi trường độc lập

```bash
docker compose -p compose-name-lab-dev up -d
docker compose -p compose-name-lab-staging up -d

docker compose -p compose-name-lab-dev ps
docker compose -p compose-name-lab-staging ps
docker network ls --filter name=compose-name-lab
docker volume ls --filter name=compose-name-lab
```

Trong lab, hai container `app` đều chạy lệnh `sleep 3600`, nhưng mỗi cái nằm trong **project khác nhau** và mount **named volume khác nhau**. Chúng không cần `ports` vì chưa chạy server.

### 5.4. Ghi dữ liệu khác nhau để chứng minh không trộn volume

```bash
docker compose -p compose-name-lab-dev exec -T app \
  sh -c 'printf "environment=dev\n" > /data/environment.txt'

docker compose -p compose-name-lab-staging exec -T app \
  sh -c 'printf "environment=staging\n" > /data/environment.txt'

docker compose -p compose-name-lab-dev exec -T app \
  cat /data/environment.txt

docker compose -p compose-name-lab-staging exec -T app \
  cat /data/environment.txt
```

Kết quả kỳ vọng:

```text
environment=dev
environment=staging
```

Hai lệnh `cat` chạy trong **hai container khác nhau**. Cả hai đều đọc đường dẫn `/data/environment.txt` nhưng nhận nội dung riêng, vì `/data` được gắn tới **hai named volumes theo project**.

### 5.5. Kiểm tra labels và nguồn mount thực tế

```bash
docker inspect --format \
  '{{index .Config.Labels "com.docker.compose.project"}}' \
  "$(docker compose -p compose-name-lab-dev ps -q app)"

docker inspect --format \
  '{{json .Mounts}}' \
  "$(docker compose -p compose-name-lab-staging ps -q app)"

docker volume inspect compose-name-lab-dev_app-data
docker volume inspect compose-name-lab-staging_app-data
```

Ở `.Mounts`, kiểm tra `Name` và `Destination` để biết volume nào gắn tại `/data`. Hai tên volume khác nhau là bằng chứng ở cấp Engine; hai nội dung file khác nhau là bằng chứng ở cấp ứng dụng.

### 5.6. Stop/down và sử dụng lại đúng dữ liệu

```bash
# Dừng và xóa chỉ container/network của dev; không dùng -v.
docker compose -p compose-name-lab-dev down

# Staging vẫn chạy vì được quản lý bởi project khác.
docker compose -p compose-name-lab-staging ps

# Tạo lại dev với đúng cùng project name.
docker compose -p compose-name-lab-dev up -d
docker compose -p compose-name-lab-dev exec -T app \
  cat /data/environment.txt
```

Kết quả kỳ vọng sau khi dev `down` rồi `up`: vẫn là `environment=dev`, bởi `down` mặc định **không xóa named volume** đã khai báo. Nếu bạn chạy lại cùng file với một project name hoàn toàn khác, Compose thường tạo **volume khác và mới**, nên file cũ không tự xuất hiện.

**Lưu ý khi làm lab chậm:** Service `sleep 3600` sẽ tự kết thúc sau khoảng một giờ. Nếu container không còn chạy, kiểm tra `docker compose ... ps -a` và `up -d` lại; không suy rằng volume bị xóa chỉ vì lệnh `exec` thất bại.

### 5.7. Dọn bài lab mà không xóa dữ liệu của người khác

Trước hết dừng đúng hai project:

```bash
docker compose -p compose-name-lab-dev down
docker compose -p compose-name-lab-staging down
```

Nếu đây là Docker host riêng và bạn **đã xác nhận** hai volume chỉ chứa file của lab, có thể dọn chúng bằng tên cụ thể:

```bash
# CHỈ làm sau khi kiểm tra volume này thuộc lab của bạn.
docker volume inspect compose-name-lab-dev_app-data
docker volume inspect compose-name-lab-staging_app-data

docker volume rm compose-name-lab-dev_app-data
docker volume rm compose-name-lab-staging_app-data
```

Không xóa named volumes trong hệ thống thật khi chưa kiểm tra dữ liệu, backup và chủ sở hữu. **Không chạy `docker system prune`, `docker volume prune`, hay `docker compose down -v` trên host dùng chung chỉ để dọn lab**.

## 6. Khi hai môi trường vẫn trộn tài nguyên dù project name khác nhau

Đây là điểm quan trọng nhất sau khi nắm cơ chế mặc định. `-p dev` và `-p staging` **không bảo đảm cô lập** mọi tài nguyên ngoài phạm vi Compose-managed defaults.

| Tài nguyên | Vì sao vẫn có thể trùng? | Thiết kế cần kiểm soát |
| --- | --- | --- |
| Host port | Cả hai project publish cùng `0.0.0.0:8080` | Dùng port host khác nhau hoặc không publish nếu không cần |
| Bind mount | Cùng gắn `./data` từ **cùng thư mục project** hoặc cùng absolute host path | Dùng thư mục riêng theo environment, kiểm soát quyền/backup |
| `container_name` | Tên container Engine là toàn cục trên cùng daemon | Tránh hardcode; để Compose tự đặt theo project |
| `networks.<key>.name` | Tên explicit dùng **nguyên văn**, không tự thêm prefix project | Đặt tên theo môi trường hoặc dùng external network có chủ đích |
| `volumes.<key>.name` | Tên explicit dùng **nguyên văn** | Đặt theo môi trường; không chia sẻ storage vô ý |
| `external: true` | Nhiều project có thể cùng tham chiếu một network/volume có sẵn | Chia sẻ có chủ đích, ACL và quản trị vòng đời riêng |
| Image tag | Cùng tag `myapp:latest` trên local image store/registry | Tag/digest theo build/release và kiểm soát nguồn |
| Secret/config bên ngoài | Cùng nguồn file hoặc resource không project-scoped | Phân tách quyền và nguồn theo môi trường |
| Docker daemon | Cùng admin API/socket, storage và tài nguyên hệ thống | Không coi project name là isolation/security boundary |

### 6.1. Xung đột host port

Ví dụ **không nên chạy song song** nếu không điều chỉnh:

```yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "8080:80"
```

Chạy hai project với cùng file này có thể khiến project thứ hai không bind được cùng địa chỉ/cổng host, dù network/container names đều khác. Host port **không có project namespace**.

Cách tách đơn giản:

```yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${API_HOST_PORT:-18080}:80"
```

Chỉ định `API_HOST_PORT` khác nhau theo environment: ví dụ dev 18080, staging 18081. Cấu hình này **chỉ publish loopback host** ở ví dụ; với production cần thiết kế ingress, TLS, firewall và giới hạn truy cập rõ ràng.

**Không dựa vào tên project để định tuyến host port.** Một nginx container trong hai project có thể đều lắng nghe nội bộ port 80 mà không xung đột; xung đột chỉ xảy ra khi cả hai muốn chiếm cùng host address/port.

### 6.2. Bind mount vẫn trỏ cùng đường dẫn

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - ./app-data:/data
```

Nếu cùng file Compose được chạy hai lần từ **cùng project directory** với `-p dev` và `-p staging`, bind mount `./app-data` có thể trỏ tới **cùng thư mục host**. Đổi project name không biến bind mount thành named volume.

Để tách, có thể dùng nguồn riêng theo environment:

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./runtime-data/${DATA_DIR_NAME:-dev}
        target: /data
        bind:
          create_host_path: false
```

Trong cấu hình này, **cần tạo thư mục host đã chọn trước**; `create_host_path: false` giúp phát hiện nguồn thiếu thay vì vô tình tạo thư mục rỗng. Ví dụ nên chỉ áp dụng khi source path và môi trường shell/Compose file được kiểm soát. Đối với database, named volume project-scoped thường thuận tiện hơn bind path nếu không cần quản trị file trực tiếp trên host.

### 6.3. Explicit volume/network name không tự nhận prefix project

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - app-data:/data
    networks:
      - backend

volumes:
  app-data:
    name: shared-app-data

networks:
  backend:
    name: shared-backend-net
```

Trong ví dụ này, `shared-app-data` và `shared-backend-net` là **tên resource cụ thể**, **không tự đổi thành `dev_shared-app-data` hoặc `staging_shared-app-data`** khi đổi `-p`. Nếu chạy nhiều project cùng mô tả một tài nguyên explicit, có thể xảy ra xung đột ownership labels, cảnh báo, lỗi hoặc chia sẻ ngoài ý muốn tùy loại resource và tình huống.

Không dùng cách này để “thử chia sẻ database” giữa staging và dev. Nếu muốn dùng chung thật, hãy xem xét **external resource được quản trị riêng**, truy cập được phê duyệt và đặc tính đồng thời của ứng dụng.

### 6.4. container_name phá vỡ cách đặt tên mặc định

```yaml
services:
  app:
    image: busybox:1.36
    container_name: app
    command: ["sleep", "3600"]
```

Tên container `app` là **duy nhất trong phạm vi Docker Engine**. Nếu hai project khác nhau cùng chạy Compose file này, project thứ hai có thể nhận lỗi **tên container đã được sử dụng**, dù project name khác nhau. Ngoài ra Compose không scale service có `container_name` lên nhiều replicas theo cách thông thường.

**Khuyến nghị:** Thường **không cần `container_name`**; sử dụng tên service để kết nối DNS và `docker compose -p PROJECT exec SERVICE` để thao tác.

## 7. Tên project và quy trình CI/CD nhiều môi trường

Trên một shared CI runner, nhiều jobs có thể checkout vào thư mục cùng tên như `repo`. Nếu để Compose tự lấy basename thư mục, nhiều jobs chạy đồng thời có thể bị gom vào cùng project. Một quy ước tốt cần gắn rõ môi trường và mã job/build:

```text
shop-dev
shop-staging
shop-prod
shop-pr42
shop-ci-1042
shop-ci-1043
```

Ví dụ Bash với CI cung cấp `CI_JOB_ID`:

```bash
# Chỉ sử dụng nếu CI_JOB_ID thật sự tồn tại và được kiểm soát.
PROJECT_NAME="shop-ci-${CI_JOB_ID}"
docker compose -p "$PROJECT_NAME" config
docker compose -p "$PROJECT_NAME" up -d

# Chạy kiểm thử của pipeline ở bước riêng.
# Luôn dọn đúng project đó khi hoàn tất.
docker compose -p "$PROJECT_NAME" down
```

Giá trị `CI_JOB_ID` phải được chuẩn hóa để chỉ gồm ký tự được Compose cho phép; tránh truyền trực tiếp tên nhánh có dấu `/`, dấu chấm, chữ hoa hoặc ký tự lạ. Trong workflow thật, nên dùng một biến project đã được hệ thống CI chuẩn hóa, có độ dài hợp lý và duy nhất trong phạm vi Docker host.

### 7.1. Mỗi stage trong pipeline phải dùng cùng tên

Một ví dụ dễ gây lỗi:

```bash
docker compose -p shop-ci-1042 up -d

# SAI: thiếu -p, có thể kiểm tra/xóa nhầm project khác.
docker compose ps
docker compose down
```

Thay bằng:

```bash
PROJECT_NAME="shop-ci-1042"
docker compose -p "$PROJECT_NAME" up -d
docker compose -p "$PROJECT_NAME" ps
docker compose -p "$PROJECT_NAME" logs --tail=50
docker compose -p "$PROJECT_NAME" down
```

**Không copy hai khối lệnh này lên production để thử.** Chúng minh họa sự khác nhau giữa thao tác có/không có project name. Trong một pipeline tốt, dùng cùng một biến project name cho **toàn bộ** lệnh Compose và lưu vào log metadata để truy vết.

### 7.2. Compose profiles không tạo project name mới

`profiles` bật hoặc tắt các service tùy môi trường/tác vụ, ví dụ `debug` hoặc `test`. Nhưng `--profile debug` **không tự tạo project `shop-debug`** và không tách named volumes/network của project đó.

Nếu cần dev/staging chạy **đồng thời với dữ liệu riêng**, phải có project name khác nhau (và phân tách các tài nguyên external/host-level có liên quan), không chỉ khác profile.

## 8. Orphans: nguy cơ khi nhiều deployment dùng trùng project name

Compose đánh dấu những container thuộc cùng project bằng labels. Nếu bạn dùng cùng project name với **hai Compose files không cùng tập service**, Compose có thể xem một số container của file này là **orphan** đối với file kia.

Ví dụ:

```text
File A với project=shop-dev:
  services: api, db

File B với project=shop-dev:
  services: web, cache

Khi dùng File B:
  api, db có thể bị báo là orphan của project shop-dev.
```

Các hệ quả:

- Một lệnh `docker compose up` với tập service khác có thể cập nhật những container trùng tên service của cùng project.
- Compose có thể cảnh báo về orphan containers nếu chúng vẫn mang project label nhưng không được khai báo trong model hiện tại.
- `docker compose up --remove-orphans` hoặc `docker compose down --remove-orphans` có thể xóa các orphan thuộc project, **không phải chỉ những container mà người chạy lệnh nghĩ là “của thư mục mình”**.
- Dùng `down -v` còn có thể xóa các named volumes được khai báo trong file Compose hiện tại. Nếu project dùng chung do sai tên, rủi ro mất dữ liệu là nghiêm trọng.

**Cách tránh:** mỗi môi trường độc lập có project name riêng; không dùng cùng project name cho hai stacks không được thiết kế để quản lý chung. Trước khi dùng `--remove-orphans`, xem danh sách container và project labels, hiểu rõ tác động và có kế hoạch backup/rollback.

### 8.1. Kiểm tra trước khi dọn hoặc redeploy

```bash
docker compose -p shop-dev config
docker compose -p shop-dev ps -a
docker ps -a --filter label=com.docker.compose.project=shop-dev
docker network ls --filter label=com.docker.compose.project=shop-dev
docker volume ls --filter label=com.docker.compose.project=shop-dev
```

**Không chạy `docker compose -p shop-dev down --remove-orphans -v` để “xem thử”**: đây là thao tác phá hủy, không phải dry run. Hãy kiểm tra bằng các lệnh đọc-only và xác nhận chính xác project/volume trước khi dọn.

## 9. Tình huống thực tế: một mã nguồn, ba môi trường

Giả sử ứng dụng `payments` gồm API, Redis và một worker nền. Mã nguồn có thể giống nhau nhưng phải phân biệt:

| Thuộc tính | Dev | Staging | Production |
| --- | --- | --- | --- |
| Project name | `payments-dev` | `payments-staging` | `payments-prod` |
| Image | Dev tag hoặc build từ source | Tag/digest ứng viên | Digest đã duyệt |
| Database/volume | Data test | Data staging | Data production |
| Network | Mạng dev | Mạng staging | Mạng prod |
| Host port/ingress | Loopback hoặc cổng dev | Port staging riêng | Ingress/TLS production |
| Secret/config | Secret dev, quyền hẹp | Secret staging | Secret prod theo chính sách |
| Logs/monitoring | Phục vụ debug | Kiểm thử trước phát hành | Truy vết vận hành, cảnh báo |
| Cleanup | Có thể chủ động xóa dữ liệu test | Theo retention staging | Không tự động xóa dữ liệu |

**Đặt tên project chỉ xử lý một phần của bảng.** Để thực sự tránh trộn môi trường, cần tách thông tin kết nối database, secrets, network ownership, host bind paths, ingress và artifact image; đồng thời bảo đảm người/operator có quyền đúng.

### 9.1. Một Compose file dùng cùng cấu trúc, khác môi trường

Ví dụ mô hình cấu hình:

```yaml
services:
  api:
    image: ${APP_IMAGE:?set APP_IMAGE}
    environment:
      APP_ENV: ${APP_ENV:-dev}
      DB_HOST: db
    ports:
      - "127.0.0.1:${HOST_PORT:?set HOST_PORT}:8080"
    depends_on:
      - db

  db:
    image: postgres:17
    environment:
      POSTGRES_PASSWORD: ${DB_PASSWORD:?set DB_PASSWORD}
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data: {}
```

Đây là **mẫu minh họa**, không phải lab cần chạy: một API thật còn cần cấu hình ứng dụng, Postgres data layout/tag phù hợp với version được chọn, migration/backup và secret handling. `DB_PASSWORD` trong ví dụ cho thấy interpolation, **không khuyến khích đưa password thật qua file/env dễ lộ**; production nên dùng Compose secrets hoặc nền tảng quản lý secret có kiểm soát.

Khi dev và staging dùng `-p` khác nhau, volume logic `db-data` được project-scoped theo mặc định. Nhưng **nếu cả hai dùng cùng `HOST_PORT` trên Docker host**, chúng vẫn xung đột host port. Nếu dùng cùng credentials đến một external DB, project name cũng **không tách dữ liệu trên database đó**.

## 10. Troubleshooting: đặt tên sai gây ra lỗi gì?

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và khắc phục |
| --- | --- | --- |
| `docker compose ps` không thấy container vừa chạy | Đang dùng project name khác hoặc thư mục/file Compose khác | Kiểm tra `docker compose ls`, `config`, `-p` |
| `up` làm service của môi trường khác bị recreate | Hai môi trường dùng trùng project name/service name | Dùng `-p` khác nhau, xác minh labels trước khi sửa |
| Báo orphan containers ngoài mong đợi | Hai cấu hình khác nhau thuộc cùng project | Đọc Compose project labels, đừng vội `--remove-orphans` |
| Container name is already in use | `container_name` hardcoded trùng giữa projects | Bỏ `container_name` hoặc đặt tên độc nhất theo nhu cầu thực |
| `Bind for 0.0.0.0:8080 failed` | Hai projects publish cùng host port | Chọn host port khác hoặc dùng reverse proxy/ingress |
| Chạy `-p staging` nhưng đọc thấy dữ liệu của dev | Bind mount cùng host path, explicit volume name hoặc dùng external storage chung | Inspect `.Mounts`, volume name, nguồn DB, config/env |
| Chạy với tên project mới thì “mất dữ liệu” | Named volume được tạo mới theo project name | Kiểm tra volume cũ, không xóa nó; dùng lại đúng project hoặc migration |
| `down -v` làm mất dữ liệu test | `-v` chủ động xóa named volumes được khai báo | Xác nhận backup, không dùng tùy chọn này làm cleanup mặc định |
| `-p` không giống `name:` | CLI `-p` cao ưu tiên hơn YAML | Dùng `docker compose config` để xem tên cuối |
| Shell ở thư mục A và CI ở thư mục B tạo projects khác nhau | Tên mặc định lấy từ directory basename | Chỉ định project name rõ trong cả hai môi trường |
| `name` lấy từ file override bất ngờ | File `-f` cuối có `name:` ghi đè trước | Xem thứ tự `-f`, output `config` |
| `COMPOSE_PROJECT_NAME` bị “dính” qua lệnh | Biến đã export trong session hoặc job | Xem biến môi trường và `config`; unset/override có kiểm soát |
| Không tạo được project name `My App` | Có chữ hoa/khoảng trắng không hợp lệ | Chọn tên lowercase có `-`/`_`, bắt đầu đúng ký tự |
| `external network not found` | Compose được cấu hình tham chiếu external network chưa tồn tại | Quản lý tạo network riêng, xác minh tên chính xác |
| `network/volume name` không có project prefix | Explicit `name:` tắt cơ chế scope của tên | Dùng tên theo môi trường hoặc tránh đặt tên thật khi không cần |
| `docker compose down` không xóa volume | Mặc định giữ named volumes; đây là hành vi bảo vệ dữ liệu | Xem volume inspect, chỉ xóa theo quy trình cleanup/retention |

### 10.1. Quy trình chẩn đoán không gây mất dữ liệu

```mermaid
flowchart TD
    A["Compose đang tác động sai môi trường?"] --> B["Chạy docker compose config<br/>xem name và services"]
    B --> C["Kiểm tra -p, COMPOSE_PROJECT_NAME,<br/>name: và project directory"]
    C --> D["docker compose ls / ps<br/>và Docker labels"]
    D --> E{"Các tài nguyên có trộn?"}
    E -->|"Không"| F["Kiểm tra app config,<br/>network DNS, host ports"]
    E -->|"Có"| G["Xác định explicit name,<br/>external, bind paths, ports"]
    G --> H["Lập kế hoạch tách project,<br/>backup/migrate nếu cần"]
    H --> I["Triển khai lại có kiểm soát,<br/>không xóa dữ liệu cũ vội"]
```

Nếu đang nghi ngờ trộn dữ liệu, **ưu tiên điều tra read-only**: `docker compose config`, `docker ps`, `docker network inspect`, `docker volume inspect`, `docker inspect`. **Không** lập tức chạy `down -v`, `rm` hoặc `prune`; có thể chính những lệnh đó biến một lỗi cấu hình có thể sửa thành mất dữ liệu.

## 11. Cách chọn tên project cho nhóm phát triển và CI

Một quy ước có thể là:

```text
<application>-<environment>[-<instance>]

Ví dụ:
  catalog-dev
  catalog-staging
  catalog-prod
  catalog-pr42
  catalog-ci-1845
```

**Nguyên tắc chọn tên:**

1. Chỉ dùng các ký tự Compose cho phép; chuẩn hóa tên nhánh và ID job.
2. Tránh chung một tên cho hai môi trường có dữ liệu hay lifecycle độc lập.
3. Có một nguồn chính xác cho tên project: `-p` trong script CI, hoặc env/top-level name được quản lý có chủ đích.
4. Giữ tên ổn định trong **cùng deployment**: đổi project name sẽ khiến Compose coi đó là project khác, không phải rename an toàn ngay tại chỗ.
5. Gắn ID review/CI vào tên khi cần chạy song song, nhưng dọn đúng resources khi job kết thúc.
6. Kiểm tra host ports, bind mounts, external resources và image tags **ngoài** phạm vi project.
7. Trong production, ghi project name, image digest và đường dẫn deploy vào tài liệu vận hành để tránh thao tác nhầm.

### 11.1. Nếu muốn đổi tên project đang có dữ liệu

Không nên chỉ thay `-p old` thành `-p new` rồi mong dữ liệu/volume chuyển nguyên. Compose có thể tạo **container, network và named volume mới** theo tên mới. Volume cũ vẫn tồn tại khi chưa bị xóa, nhưng không tự mount vào project mới.

Quy trình phù hợp là:

1. Kiểm kê resource và dữ liệu của project cũ; lưu backup/restore đã kiểm tra nếu có dữ liệu quan trọng.
2. Xác nhận project mới không trùng host port, bind path, external volume/network, secret và cấu hình.
3. Lập kế hoạch migration/cutover dữ liệu hoặc chuyển sang external storage được quản lý đúng; bảo đảm ứng dụng không ghi đồng thời trái phép.
4. Khởi chạy project mới và kiểm thử trạng thái dữ liệu, network, authentication, health và cổng.
5. Chuyển traffic theo kế hoạch có rollback.
6. Chỉ sau đó mới xóa project/tài nguyên cũ theo retention và phê duyệt; **không dùng down -v như một bước rename project**.

## 12. Bài tập thực hành và câu hỏi tự kiểm tra

### 12.1. Bài tập có thể tự làm

1. Tạo file `compose.yaml` với `app` và `app-data` ở mục 5.
2. Chạy `docker compose -p compose-name-lab-dev config` và `-p compose-name-lab-staging config`; chỉ ra phần tên project khác nhau.
3. Khởi chạy hai project. Xem container, network và volume; kiểm tra labels `com.docker.compose.project`.
4. Ghi hai chuỗi `environment=dev` và `environment=staging` vào `/data/environment.txt` ở từng service. Giải thích vì sao đọc lại cho kết quả khác nhau.
5. Dùng `down` rồi `up` cho dev; xác nhận dữ liệu vẫn còn dù container mới được tạo.
6. Thêm top-level `name: shop-from-file` vào một **bản thử của Compose model** (không cần sửa môi trường khác), dùng `-p shop-from-cli config` để thấy ưu tiên CLI. Chỉ thử `config`, không cần `up`.
7. Trong một shell lab, so sánh `COMPOSE_PROJECT_NAME=shop-from-env docker compose config` với `docker compose -p shop-from-cli config`.
8. Phân tích lý do hai projects có thể vẫn xung đột nếu cả hai dùng `ports: ["8080:80"]`, `container_name: fixed-api` hoặc `volumes.app-data.name: shared-data`.
9. Tạo bảng kiểm kê tài nguyên trên shared Docker host bằng `docker ps/network ls/volume ls --filter label=...` theo từng project.
10. Viết một kế hoạch CI tạo project riêng cho mỗi build, luôn truyền cùng `-p` tới `up`, `ps`, kiểm thử và `down`.

### 12.2. Câu hỏi suy luận

1. Compose project name có vai trò gì khác với service name `api`?
2. Nếu `-p`, `COMPOSE_PROJECT_NAME` và `name:` đều được đặt, giá trị nào được ưu tiên?
3. Nếu chạy hai project có cùng tên service `db` nhưng khác project name, tên network/volume mặc định thường thay đổi ra sao?
4. Vì sao đặt tên project khác nhau **không ngăn** cả hai project muốn bind cùng `0.0.0.0:8080`?
5. Tại sao `container_name` có thể gây va chạm giữa hai project và cản trở scale?
6. Hai project khác tên nhưng cùng mount `./data:/data` từ một thư mục host: dữ liệu có độc lập không?
7. `volumes.data.name: shared-data` và `volumes.data: {}` khác nhau thế nào về tên resource ở Docker Engine?
8. Lệnh `docker compose down` thông thường có xóa named volume không? Tùy chọn nào có thể xóa nó?
9. Vì sao một thay đổi project name có thể khiến ứng dụng tưởng “mất dữ liệu”, dù volume cũ chưa bị xóa?
10. Tại sao CI chạy song song không nên dùng tên mặc định `repo` cho tất cả jobs trên cùng Docker Engine?
11. `--profile test` có tự tạo project tách biệt khỏi `--profile dev` không?
12. Khi có orphan container warning, vì sao không nên vội dùng `--remove-orphans`?
13. Hai môi trường khác project name nhưng cùng dùng external database có mặc nhiên tách biệt dữ liệu không?
14. Cần kiểm tra những trường nào trước khi thao tác cleanup hoặc đổi tên project đang có dữ liệu?

## 13. Checklist cuối bài

| Câu hỏi | Cách xác nhận |
| --- | --- |
| Project name cuối cùng là gì? | `docker compose config` |
| Tên được chọn từ đâu? | Kiểm tra `-p`, env, top-level `name:` và project directory |
| Đúng project khi chạy lệnh chưa? | Luôn truyền cùng `-p PROJECT` hoặc dùng một cơ chế cấu hình nhất quán |
| Containers mang project label nào? | `docker ps --filter label=com.docker.compose.project=...` |
| Network và volumes có tách nhau không? | `docker network ls/inspect`, `docker volume ls/inspect` |
| Có resource thoát khỏi project prefix? | Tìm `container_name`, top-level resource `name:`, `external` |
| Có xung đột ở host không? | So sánh host published ports, bind paths, image tags, external resources |
| Có rủi ro xóa dữ liệu? | Kiểm tra `down -v`, `--remove-orphans`, volume ownership và backup |
| Project có ổn định sau redeploy? | Test `up` / `down` có kiểm soát, giữ volume và DNS theo dự kiến |
| CI jobs chạy song song có độc lập? | Tên project riêng cho từng job, cleanup dùng đúng ID |

**Kết luận:** Dùng **project name xác định và nhất quán** để Compose quản lý container, network và named volume theo từng môi trường. Nhưng để thực sự tránh trộn môi trường, luôn kiểm tra thêm **cổng trên host, bind mounts, explicit resource names, external services/storage và quyền thao tác Docker Engine**. Đừng coi `-p` là công tắc bảo mật hoặc migration dữ liệu tự động.

## Tài liệu tham khảo

- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): thứ tự ưu tiên `-p`, `COMPOSE_PROJECT_NAME`, `name:` và project directory; cú pháp tên hợp lệ.
- [Docker CLI — docker compose](https://docs.docker.com/reference/cli/docker/compose/): cú pháp `-p`, tổ chức các lệnh theo project.
- [Docker Compose — Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/): trường `name:`, interpolation và tình trạng `version:`.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): network mặc định, service DNS và tên network theo project.
- [Docker Compose — Volumes reference](https://docs.docker.com/reference/compose-file/volumes/): named volumes, labels, `name` không được project-scoped và `external`.
- [Docker Compose — Networks reference](https://docs.docker.com/reference/compose-file/networks/): network labels, `name` và external network.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): tài nguyên được dọn, `--volumes` và `--remove-orphans`.
- [Docker Docs — Use environment variables in Compose](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): `COMPOSE_PROJECT_NAME` và hành vi của các biến cấu hình Compose.
- [Docker CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): hiển thị model cuối và kiểm tra trước khi deploy.
