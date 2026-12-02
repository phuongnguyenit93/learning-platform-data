# Chạy nhiều bản sao cùng ứng dụng mà không trùng project

## Mục tiêu và bối cảnh

Trong chương **Project và định danh** của module **DEVOPS_DOCKER_COMPOSE**, chúng ta cần giải quyết tình huống quen thuộc: hai lập trình viên hoặc hai bộ kiểm thử tích hợp dùng **cùng một tệp Compose** nhưng muốn chạy hai bản sao ứng dụng trên **cùng một Docker Engine**. Mỗi bản sao cần container, network và dữ liệu riêng; thao tác dừng hoặc gỡ bản sao này không được ảnh hưởng nhầm đến bản sao kia.

Sau bài học, bạn có thể:

- Hiểu **Compose project** là gì và vì sao project name quyết định phạm vi tài nguyên.
- Dùng `-p`, `COMPOSE_PROJECT_NAME` hoặc `name:` để đặt định danh riêng cho mỗi bản sao.
- Kiểm soát những tài nguyên được đặt tên theo project và những tài nguyên **vẫn có thể trùng nhau**, nhất là cổng host và tên chỉ định tường minh.
- Dựng đồng thời hai stack Nginx–Redis từ cùng một `compose.yaml`, có biến môi trường, healthcheck và named volume riêng.
- Xác nhận dữ liệu không lẫn giữa hai project; dừng, cập nhật và xóa từng bản sao đúng phạm vi.

**Nguyên tắc quan trọng:** Docker Compose nhóm các service thành một **project**. Hai lần chạy `docker compose up -d` với **cùng project name** thường đang thao tác trên **cùng một ứng dụng Compose**, chứ không phải tạo hai bản sao độc lập.

## 1. Compose project là ranh giới quản lý tài nguyên

Một project là tập hợp các service, container, network, volume và tài nguyên liên quan được Compose quản lý cùng nhau. Compose dùng **project name** để đặt tên và gắn nhãn nhiều tài nguyên.

Với tệp `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine

  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Nếu dùng project name `app_alpha`, tên tài nguyên thường có dạng:

| Loại tài nguyên | Ví dụ trong project `app_alpha` |
| --- | --- |
| Container service `web` | `app_alpha-web-1` |
| Container service `cache` | `app_alpha-cache-1` |
| Network mặc định | `app_alpha_default` |
| Named volume `cache_data` | `app_alpha_cache_data` |
| Nhãn Compose trên tài nguyên | `com.docker.compose.project=app_alpha` |

Compose V2 trở lên thường dùng dấu `-` giữa project, service và số thứ tự trong **tên container tự sinh**; tên network và volume thường có dấu `_` giữa project và tên logical. Đây là ví dụ quy ước mặc định, không nên coi một tên tự sinh là API ổn định để hard-code trong script.

Khi tạo thêm project `app_beta`, Compose sẽ tạo container, default network và named volume **khác** cho `app_beta`. Dù hai bản sao đều có service logical tên `web` và `cache`, chúng được quản lý riêng.

~~~mermaid
flowchart TB
    F["Một compose.yaml"] --> A["Project app_alpha"]
    F --> B["Project app_beta"]
    A --> AW["web, cache"]
    A --> AN["Network app_alpha_default"]
    A --> AV["Volume app_alpha_cache_data"]
    B --> BW["web, cache"]
    B --> BN["Network app_beta_default"]
    B --> BV["Volume app_beta_cache_data"]
~~~

**Chú ý:** project giúp tách phạm vi quản lý mặc định, **không tự tạo một Docker Engine hay máy ảo riêng**. Các project cùng host vẫn dùng chung tài nguyên CPU/RAM, kho image và không gian cổng TCP/UDP trên host.

## 2. Chọn project name: `-p`, biến môi trường và `name:`

Compose có nhiều cách xác định project name. Thứ tự ưu tiên từ cao xuống thấp:

1. **Tùy chọn CLI `-p TEN_PROJECT`**, ví dụ `docker compose -p app_alpha up -d`.
2. **Biến môi trường `COMPOSE_PROJECT_NAME`**.
3. **Trường `name:` ở cấp cao nhất** của tệp Compose; nếu dùng nhiều file `-f`, giá trị `name:` được lấy theo cấu hình hợp nhất, với giá trị cuối cùng có hiệu lực.
4. **Tên thư mục project** (thường là thư mục chứa tệp Compose đầu tiên được chọn, hoặc thư mục xác định bởi `--project-directory`).
5. **Tên thư mục hiện tại** nếu không chỉ định tệp Compose và không có cách đặt tên nào ở trên.

### Cách 1: Dùng `-p` cho từng lần chạy

~~~bash
docker compose -p app_alpha up -d
docker compose -p app_beta up -d
~~~

`-p` rất tiện cho CI/CD, môi trường preview, kiểm thử tích hợp và chạy nhiều bản sao từ cùng một thư mục. Tên project hợp lệ chỉ gồm chữ thường `a-z`, chữ số `0-9`, dấu `-` hoặc `_`; ký tự đầu phải là chữ thường hoặc chữ số.

Ví dụ hợp lệ: `demo1`, `test_pr_42`, `feature-login`. Tránh dùng chữ hoa, dấu cách, dấu tiếng Việt hoặc ký tự đặc biệt trong project name.

### Cách 2: Dùng `COMPOSE_PROJECT_NAME`

Trong Bash:

~~~bash
COMPOSE_PROJECT_NAME=app_alpha docker compose up -d
COMPOSE_PROJECT_NAME=app_beta docker compose up -d
~~~

Trong PowerShell:

~~~powershell
$env:COMPOSE_PROJECT_NAME = "app_alpha"
docker compose up -d

$env:COMPOSE_PROJECT_NAME = "app_beta"
docker compose up -d
~~~

Các cách gán môi trường khác nhau theo shell, nhưng chức năng của Compose giống nhau. Khi dùng `-p` và `COMPOSE_PROJECT_NAME` đồng thời, **`-p` được ưu tiên**.

### Cách 3: Khai báo `name:` trong Compose file

~~~yaml
name: local-app

services:
  web:
    image: nginx:alpine
~~~

Chạy `docker compose up -d` trong ngữ cảnh đó sẽ dùng project name `local-app`, trừ khi có `-p` hoặc `COMPOSE_PROJECT_NAME` ghi đè. Trường `name:` hữu ích để định danh mặc định dễ hiểu, nhưng **một giá trị `name:` cố định không tự tạo ra nhiều bản sao**.

Muốn chạy song song từ file trên, dùng:

~~~bash
docker compose -p app_alpha up -d
docker compose -p app_beta up -d
~~~

Mọi lệnh vận hành về sau (`ps`, `logs`, `exec`, `up`, `down`) cũng cần xác định **đúng project name**. Nếu quên `-p`, Compose có thể chuyển sang project mặc định, khiến bạn nhìn nhầm thành container đã biến mất hoặc tạo một bản sao ngoài ý muốn.

## 3. Project name tách được gì và chưa tách được gì?

| Tài nguyên hoặc định danh | Khi đổi project name | Cần lưu ý |
| --- | --- | --- |
| Container có tên **tự sinh** | Thường tách riêng theo project | Không đặt cùng một `container_name` tĩnh |
| Default network | Tách riêng theo project | Service cùng tên ở hai network vẫn tách biệt theo mặc định |
| Named volume không có `name:` riêng | Tách riêng theo project | Dữ liệu có thể lưu bền vững cho từng bản sao |
| Secret/config nội bộ do Compose quản lý | Có phạm vi theo project theo quy tắc tên | File nguồn trên host có thể vẫn dùng chung |
| Image như `nginx:alpine` | **Không tách** | Cùng Docker Engine có thể dùng chung image |
| Host port như `8080:80` | **Không tách** | Hai container không thể cùng bind một địa chỉ host/cổng TCP đang bị chiếm |
| Bind mount như `./data:/data` | **Không tự tách** | Nếu cùng thư mục Compose, cả hai có thể ghi vào cùng thư mục host |
| `container_name: fixed-web` | **Không tách** | Tên container do người dùng đặt là duy nhất trên Docker Engine |
| `volumes.data.name: shared-data` | **Không tự tách** | Tên volume tường minh được dùng nguyên, không thêm tiền tố project |
| `networks.net.name: shared-net` | **Không tự tách** | Tên network tường minh có thể được dùng chung hoặc gây xung đột |

Hai lỗi phổ biến khi chạy song song là **trùng cổng host** và **dùng chung tên tài nguyên tĩnh**. Vì vậy chỉ đổi `-p` vẫn chưa đủ nếu file Compose đã hard-code những giá trị host-wide.

### Ví dụ trùng cổng host

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

Nếu cả `app_alpha` và `app_beta` đều xuất bản cổng `8080` trên cùng địa chỉ host, bản sao thứ hai thường thất bại với lỗi bind/port already allocated. Hai project có thể đều dùng cổng **80 bên trong container**; cổng cần khác nhau là **vế trái trên host**.

Cách giải quyết:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "${WEB_PORT:?Set WEB_PORT}:80"
~~~

Với mỗi bản sao, cung cấp `WEB_PORT` khác nhau trước khi `up`.

### Ví dụ xung đột tên container tĩnh

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: fixed-web
~~~

Hai project cùng khai báo `container_name: fixed-web` có thể xung đột vì tên này phải duy nhất trên Docker Engine. Tránh khai báo `container_name` khi muốn chạy nhiều bản sao hoặc scale cùng service. Compose có thể tự đặt tên container theo project và service.

### Ví dụ volume tường minh bị dùng chung

~~~yaml
volumes:
  cache_data:
    name: shared-cache-data
~~~

Khác với `cache_data:` không có `name`, ví dụ này yêu cầu Docker dùng tên volume **chính xác** `shared-cache-data`. Hai project có thể cùng trỏ tới tên này, nên có nguy cơ chia sẻ dữ liệu hoặc gặp lỗi quyền sở hữu/metadata. Nếu muốn tách dữ liệu, để Compose tự thêm tiền tố project hoặc chỉ định tên khác nhau theo từng bản sao. Nếu **cố ý** dùng chung volume, hãy thiết kế quyền truy cập và an toàn dữ liệu; project name không ngăn được việc chia sẻ có chủ đích.

## 4. Thực hành: chạy hai bản sao Nginx–Redis độc lập

Bài thực hành tạo hai bản sao từ **cùng một** `compose.yaml`, sử dụng `-p` và hai file biến môi trường khác nhau:

| Bản sao | Project name | Host port | Redis data volume |
| --- | --- | --- | --- |
| A | `app_alpha` | `8081` | `app_alpha_cache_data` |
| B | `app_beta` | `8082` | `app_beta_cache_data` |

**Yêu cầu:** Docker Engine hoặc Docker Desktop đang chạy; `docker compose version` hoạt động; có thể tải image từ registry. Cổng host 8081 và 8082 phải chưa bị chiếm. Thực hiện trong một thư mục lab riêng.

### Bước 1: Tạo `compose.yaml`

~~~yaml
name: multi-copy-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "${WEB_PORT:?WEB_PORT must be set}:80"
    environment:
      INSTANCE_ID: "${INSTANCE_ID:?INSTANCE_ID must be set}"
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Ý nghĩa các phần quan trọng:

- `name: multi-copy-lab` là **tên mặc định**, bị `-p app_alpha` hoặc `-p app_beta` ghi đè.
- `WEB_PORT` là cổng trên **host**, phải khác giữa hai bản sao.
- `INSTANCE_ID` được chuyển vào môi trường container `web` để kiểm tra bản sao.
- `cache` bật Redis AOF và gắn named volume `cache_data` vào `/data` để dữ liệu tồn tại khi container được tạo lại.
- Healthcheck xác định Redis trả lời `PING`. `depends_on.condition: service_healthy` khiến Compose chờ Redis của **chính project đó** healthy trước khi tạo/khởi động `web` theo luồng `up`.

Đây là lab học tập: Nginx trong ví dụ chưa được cấu hình kết nối Redis; `depends_on` được dùng để minh họa ràng buộc khởi động trong một project, không chứng minh Nginx đang truy cập cache.

### Bước 2: Tạo hai file môi trường

Tạo `.env.alpha`:

~~~dotenv
WEB_PORT=8081
INSTANCE_ID=alpha
~~~

Tạo `.env.beta`:

~~~dotenv
WEB_PORT=8082
INSTANCE_ID=beta
~~~

Những giá trị trên chỉ dành cho lab, **không phải secrets**. Với mật khẩu hoặc token thật, không commit chúng vào kho mã; cân nhắc cơ chế `secrets` của Compose và hệ thống quản lý bí mật phù hợp.

`--env-file` cung cấp biến để **nội suy** các biểu thức `${WEB_PORT}`, `${INSTANCE_ID}` trong Compose file. Bản thân sự có mặt của một biến trong file `.env` **không tự truyền biến vào container**: biến `INSTANCE_ID` có mặt trong container là nhờ trường `environment:` của service.

### Bước 3: Kiểm tra cấu hình của từng bản sao

~~~bash
docker compose --env-file .env.alpha -p app_alpha config --quiet
docker compose --env-file .env.beta -p app_beta config --quiet

docker compose --env-file .env.alpha -p app_alpha config
docker compose --env-file .env.beta -p app_beta config
~~~

Ở phần `ports`, project A phải có host port `8081`, project B phải có `8082`. Cấu hình cũng phải thể hiện `INSTANCE_ID: alpha` hoặc `beta` tương ứng.

Lệnh `config` giúp kiểm tra nội suy và cấu trúc, nhưng chưa phát hiện mọi lỗi lúc chạy, ví dụ host port đã được chương trình khác dùng.

### Bước 4: Khởi động đồng thời cả hai project

Các lệnh sau dùng được trong Bash và PowerShell:

~~~bash
docker compose --env-file .env.alpha -p app_alpha up -d
docker compose --env-file .env.beta -p app_beta up -d
~~~

Sau đó kiểm tra:

~~~bash
docker compose --env-file .env.alpha -p app_alpha ps
docker compose --env-file .env.beta -p app_beta ps

docker compose --env-file .env.alpha -p app_alpha exec web printenv INSTANCE_ID
docker compose --env-file .env.beta -p app_beta exec web printenv INSTANCE_ID
~~~

Kết quả kỳ vọng:

- Cả hai project đều có `web`, `cache` chạy; Redis đi qua healthcheck.
- `printenv INSTANCE_ID` in `alpha` trong project A và `beta` trong project B.
- `http://localhost:8081` và `http://localhost:8082` đều hiển thị trang mặc định của Nginx.

Hai trang Nginx trông giống nhau vì dùng cùng image. Chúng là **hai container khác nhau**, được nhận diện bằng tên project, nhãn và `INSTANCE_ID`.

### Bước 5: Xác minh network, container và volume được tách

Dùng nhãn Compose để tìm tài nguyên đúng project:

~~~bash
docker ps --filter label=com.docker.compose.project=app_alpha
docker ps --filter label=com.docker.compose.project=app_beta

docker network ls --filter label=com.docker.compose.project=app_alpha
docker network ls --filter label=com.docker.compose.project=app_beta

docker volume ls --filter label=com.docker.compose.project=app_alpha
docker volume ls --filter label=com.docker.compose.project=app_beta
~~~

Theo cấu hình mặc định của lab, bạn sẽ thấy các network `app_alpha_default`, `app_beta_default` và volume `app_alpha_cache_data`, `app_beta_cache_data`. Nhãn `com.docker.compose.project` là cách đáng tin cậy hơn việc tự ghép tên container trong automation.

Mỗi project có DNS service `cache` trên **network của riêng mình**. Từ container `web` thuộc project A, hostname `cache` trỏ tới cache thuộc project A; tương tự với B. Nếu không kết nối thêm network, hai network mặc định được tách biệt; chúng không tự nối hai project với nhau.

### Bước 6: Chứng minh dữ liệu Redis không lẫn nhau

Ghi khóa `owner` với giá trị khác nhau:

~~~bash
docker compose --env-file .env.alpha -p app_alpha exec cache redis-cli SET owner alpha
docker compose --env-file .env.beta -p app_beta exec cache redis-cli SET owner beta

docker compose --env-file .env.alpha -p app_alpha exec cache redis-cli GET owner
docker compose --env-file .env.beta -p app_beta exec cache redis-cli GET owner
~~~

Kết quả:

~~~text
# GET ở app_alpha:
"alpha"

# GET ở app_beta:
"beta"
~~~

Hai project có cùng tên service `cache`, cùng lệnh Redis và cùng tên volume **trong file YAML** là `cache_data`, nhưng dữ liệu không lẫn nhau vì Compose đã tạo **hai volume vật lý khác nhau** theo project.

### Bước 7: Dừng một bản sao, giữ bản sao kia hoạt động

~~~bash
docker compose --env-file .env.alpha -p app_alpha stop

docker compose --env-file .env.alpha -p app_alpha ps -a
docker compose --env-file .env.beta -p app_beta ps
~~~

Project A dừng các container nhưng vẫn giữ chúng; project B không bị dừng. B tiếp tục phục vụ ở `http://localhost:8082`.

Chạy lại A:

~~~bash
docker compose --env-file .env.alpha -p app_alpha start
docker compose --env-file .env.alpha -p app_alpha exec cache redis-cli GET owner
~~~

Giá trị `owner=alpha` vẫn còn vì container và volume của A được giữ lại.

### Bước 8: Gỡ một bản sao rồi tạo lại

~~~bash
docker compose --env-file .env.alpha -p app_alpha down
docker compose --env-file .env.beta -p app_beta ps
~~~

`down` của A gỡ container và network **thuộc A**. B vẫn hoạt động. Named volume `app_alpha_cache_data` của A **không bị xóa** theo mặc định.

Dựng lại A và kiểm tra:

~~~bash
docker compose --env-file .env.alpha -p app_alpha up -d
docker compose --env-file .env.alpha -p app_alpha exec cache redis-cli GET owner
~~~

Khóa `owner` vẫn có giá trị `alpha` nhờ volume được dùng lại.

### Bước 9: Dọn riêng từng project

Khi đã hoàn tất và chắc chắn dữ liệu lab có thể xóa:

~~~bash
docker compose --env-file .env.alpha -p app_alpha down -v
docker compose --env-file .env.beta -p app_beta down -v
~~~

`down -v` xóa container, network và named volume do **project tương ứng** quản lý. Không áp dụng `-v` cho môi trường có database/file cần bảo tồn. Nếu muốn giữ dữ liệu volume để chạy lại sau, dùng `down` **không có** `-v`.

## 5. Quản lý nhiều bản sao nhất quán trong thực tế

### 5.1. Không trộn lẫn project name giữa các lệnh

Một lỗi điển hình:

~~~bash
docker compose -p test_01 up -d
docker compose logs web
docker compose down
~~~

Hai lệnh sau có thể thao tác trên **project mặc định** thay vì `test_01`. Hãy thống nhất:

~~~bash
docker compose -p test_01 up -d
docker compose -p test_01 logs web
docker compose -p test_01 down
~~~

Nếu file yêu cầu biến nội suy từ `--env-file`, hãy truyền **cùng file môi trường** cho mỗi lệnh như lab trên. Điều này ngăn script vô tình dùng cấu hình cổng/biến của bản sao khác khi cập nhật lại bằng `up`.

### 5.2. Đặt tên theo mục tiêu và vòng đời

Có thể dùng quy ước:

| Ngữ cảnh | Ví dụ project name | Đặc điểm |
| --- | --- | --- |
| Dev cá nhân | `dev_an` | Cố định, có thể giữ volume qua nhiều ngày |
| Tích hợp tính năng | `feature_login_17` | Gắn với nhánh hoặc mục tiêu thử nghiệm |
| CI theo pipeline | `ci_4821` | Cần đủ duy nhất giữa các job cùng Docker Engine |
| Preview tạm thời | `preview_pr_42` | Dọn tài nguyên khi hết vòng đời preview |

Tên project nên **ngắn, rõ và ổn định trong suốt vòng đời bản sao**, đồng thời không chứa thông tin bí mật hoặc dữ liệu cá nhân không cần thiết. Nếu nhiều job cùng máy dùng lại một project name, chúng có thể thao tác nhầm lên cùng container hoặc volume.

### 5.3. Project name có thể đổi, nhưng tài nguyên cũ không tự được đổi tên

Nếu đã chạy:

~~~bash
docker compose -p app_alpha up -d
~~~

sau đó đổi sang:

~~~bash
docker compose -p app_gamma up -d
~~~

Compose hiểu đây là **project mới**. Container, network và volume của `app_alpha` không tự chuyển tên sang `app_gamma`. Nếu muốn dừng/xóa A, phải tiếp tục chỉ định `-p app_alpha`; đừng xóa thủ công những volume chưa xác định dữ liệu.

Chạy `docker compose ls --all` để quan sát các project Compose mà Docker phát hiện; dùng `docker compose -p app_alpha ps -a` để xem cụ thể service/container của A. Nếu có cùng tên project ở nhiều thư mục, cần đặc biệt cẩn thận vì Docker Compose sử dụng project name để quản lý tài nguyên; tên folder khác nhau **không bảo đảm** tách biệt.

### 5.4. Bind mount, image, secrets và tài nguyên external

Project name có tác dụng rõ ràng với tài nguyên do Compose đặt tên mặc định, nhưng bạn vẫn cần thiết kế cấu hình các phần sau:

- **Bind mount:** `./data:/data` trên cùng thư mục host có thể làm cả A và B ghi chung dữ liệu. Với dữ liệu cần tách, dùng đường dẫn khác nhau theo `INSTANCE_ID` hoặc dùng named volume mặc định theo project.
- **Image:** các project có thể chia sẻ image, phù hợp để tiết kiệm dung lượng. Khi nhiều pipeline cùng build/tag một image bằng **tag tĩnh** trên cùng Engine, nên cân nhắc tag riêng cho từng build để tránh cập nhật nhầm.
- **Secrets/configs:** tên tài nguyên có thể được Compose quản lý theo project, nhưng file nguồn trên host hoặc tài nguyên khai báo `external: true` vẫn có thể dùng chung. Không nhầm việc đổi project name với việc cô lập thông tin bí mật.
- **Network external:** nếu hai project đều nối vào cùng một network external, các container có thể truy cập nhau theo kết nối network đó; không còn sự tách biệt theo default network.
- **Tài nguyên có `name:` tường minh:** top-level `volumes.*.name` hoặc `networks.*.name` được dùng **nguyên tên**, không tự thêm prefix project. Hãy tránh tên chung khi muốn nhân nhiều bản sao độc lập.

### 5.5. Tài nguyên host dùng chung vẫn cần giới hạn

Dù tên container, network và volume khác nhau, hai stack vẫn cạnh tranh CPU, bộ nhớ, I/O và các cổng trên host. Với nhiều job CI song song, có thể cần giới hạn tài nguyên cho service, chính sách retry, healthcheck phù hợp và chiến lược cấp phát cổng tránh trùng. Healthcheck và `depends_on` giúp điều phối service **bên trong mỗi project**; chúng không đảm bảo các project khác trên host đã sẵn sàng.

## 6. Xử lý lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra, khắc phục |
| --- | --- | --- |
| Chạy bản sao B báo `port is already allocated` | Cả A và B publish cùng host port | Đổi `WEB_PORT`; kiểm tra `docker ps` và dịch vụ host đang chiếm cổng |
| Tạo B báo conflict với tên container A | Cả hai dùng `container_name` giống nhau | Bỏ `container_name` để Compose tự đặt tên |
| Ghi Redis ở A nhưng B cũng thấy dữ liệu | Có thể dùng cùng volume có `name:` tường minh, volume external hoặc cùng bind mount | Kiểm tra `docker compose config`, `docker volume inspect` và đường mount |
| Đổi `-p` xong không thấy container cũ | Đang xem project khác | Chạy `docker compose ls --all` và kiểm tra nhãn project trên container |
| `down` xóa nhầm stack | Lệnh dùng sai project name hoặc chung project | Luôn truyền đúng `-p` và `--env-file`; xem `ps` trước khi `down` |
| `up` báo `WEB_PORT must be set` | Không truyền biến nội suy | Dùng đúng `--env-file` hoặc biến môi trường shell |
| `up` B làm thay đổi A | Cùng project name hoặc sử dụng lại cùng tài nguyên tĩnh | So sánh `docker compose config`, nhãn `com.docker.compose.project`, tên volume/network |
| Container B không truy cập được `cache` của A | Hai project có network riêng, `cache` được phân giải trong network B | Kiểm tra mạng và mục đích kết nối; chỉ kết nối network chung khi thực sự cần |

**Thao tác chẩn đoán gợi ý:**

~~~bash
docker compose ls --all
docker compose --env-file .env.alpha -p app_alpha config
docker compose --env-file .env.alpha -p app_alpha ps -a
docker ps --filter label=com.docker.compose.project=app_alpha
docker network ls --filter label=com.docker.compose.project=app_alpha
docker volume ls --filter label=com.docker.compose.project=app_alpha
~~~

Trước khi chạy lệnh gây mất dữ liệu như `down -v`, xác nhận tên project **và** tên volume thật sự thuộc project đó. `docker compose down` mặc định giữ named volume, còn `down -v` có thể xóa dữ liệu không thể phục hồi.

## 7. Tự kiểm tra

**Câu 1.** Hai lần gọi `docker compose up -d` từ cùng thư mục, cùng project name có tạo hai ứng dụng độc lập không?  
**Đáp án:** Không. Compose thường quản lý cùng một project, có thể cập nhật hoặc tạo lại container hiện có.

**Câu 2.** Khi `name: local-app` đã có trong YAML, tùy chọn nào ghi đè để tạo bản sao `test_42`?  
**Đáp án:** `docker compose -p test_42 up -d`.

**Câu 3.** Vì sao hai project khác nhau vẫn gặp lỗi `address already in use`?  
**Đáp án:** Cổng publish trên host không được phân vùng theo project; mỗi bản sao phải dùng địa chỉ/cổng host phù hợp, không xung đột.

**Câu 4.** Có được giữ cùng tên logical `cache_data` trong `volumes:` của cả hai project không?  
**Đáp án:** Có, nếu để Compose tự quản lý tên volume theo project. Cần cẩn thận nếu khai báo `name:` tường minh hoặc `external: true`.

**Câu 5.** Sau khi chạy `-p app_alpha`, vì sao `docker compose down` không có `-p` có thể không dừng đúng container?  
**Đáp án:** Vì lệnh đó có thể xác định project name khác từ môi trường, `name:` hoặc thư mục.

**Câu 6.** Để dọn project A mà giữ project B, cách gọi phù hợp là gì?  
**Đáp án:** `docker compose --env-file .env.alpha -p app_alpha down`. Chỉ thêm `-v` nếu dữ liệu volume của A có thể xóa.

## Tài liệu tham khảo

- Docker Docs — [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): cách chọn tên, thứ tự ưu tiên và ký tự hợp lệ.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): network theo project và DNS theo service.
- Docker Docs — [Volumes in Compose](https://docs.docker.com/reference/compose-file/volumes/): named volume, `name:` và `external:`.
- Docker Docs — [Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `--env-file`, `${VAR}` và giá trị mặc định/bắt buộc.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/) và [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): tạo, cập nhật và gỡ tài nguyên.
- Docker Docs — [Compose services](https://docs.docker.com/reference/compose-file/services/): `depends_on`, `healthcheck`, `container_name` và các thuộc tính service.
