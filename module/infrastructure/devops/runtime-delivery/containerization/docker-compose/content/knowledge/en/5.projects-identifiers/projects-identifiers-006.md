# Sử dụng labels để truy vết tài nguyên thuộc project trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Project và định danh  
> **Bài học:** Sử dụng labels để truy vết tài nguyên thuộc project

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **project** trong Docker Compose là gì và vì sao một Docker Engine có thể chứa nhiều stack tương tự nhau.
2. Phân biệt **tên project**, **tên service**, **tên tài nguyên Docker** và **label**; nhận biết labels nào do Compose tự gắn.
3. Dùng `docker container ls`, `docker network ls`, `docker volume ls` và `docker ... inspect` để tìm tài nguyên theo label project.
4. Thêm labels tùy chỉnh cho service, network, volume để phục vụ truy vết trong môi trường phát triển, kiểm thử tích hợp và CI.
5. Xác định tình huống **container đã bị xóa nhưng named volume còn lại**, hoặc tài nguyên không có nhãn project vì được khai báo `external`.
6. Kiểm tra an toàn trước khi dọn tài nguyên, tránh xóa nhầm dữ liệu bền vững của project khác.

## 1. Bài toán: Một Docker Engine chạy nhiều project

Hãy tưởng tượng một máy phát triển hoặc CI có ba stack Compose:

- `shop_dev`: giao diện kiểm thử và database của ứng dụng bán hàng.
- `shop_test`: cùng source code nhưng chạy bộ dữ liệu riêng để test tích hợp.
- `billing_dev`: ứng dụng kế toán cũng có service tên `db`.

Cả ba có thể khai báo service `db`, network `backend` và volume `dbdata`. Nếu chỉ nhìn tên `db` trong YAML, ta không biết container hay volume nào thuộc về stack nào. Khi một pipeline lỗi, người vận hành cần trả lời nhanh:

- Container PostgreSQL đang xem thuộc project nào?
- Network nào đã được Compose tạo cho project đó?
- Vì sao `docker compose down` đã chạy nhưng vẫn còn một volume trên Docker Engine?
- Có container cũ của service đã bị xóa khỏi cấu hình hay không?
- Hai lần kiểm thử có thực sự tách biệt dữ liệu và tài nguyên chưa?

Docker Compose xử lý việc nhóm và truy vết này bằng **project** và **labels (nhãn metadata)**. Mỗi tài nguyên do Compose quản lý có thể được gắn những cặp khóa–giá trị, giúp công cụ Docker lọc theo project ngay cả khi người vận hành không nhớ chính xác tên tài nguyên.

### Labels là gì?

Docker label là metadata dạng **`key=value`** gắn vào tài nguyên Docker. Docker Engine lưu labels với tài nguyên, cho phép:

- Tìm container, network, volume theo thuộc tính.
- Phân loại tài nguyên theo project, service, nhóm sở hữu hoặc môi trường.
- Xem nguồn gốc của tài nguyên khi điều tra sự cố và dọn môi trường thử nghiệm.
- Tự động hóa lệnh giám sát hoặc báo cáo mà không phụ thuộc hoàn toàn vào quy tắc đặt tên.

Labels **không phải** khóa bảo mật, cơ chế phân quyền hoặc bảo đảm về tính xác thực của nguồn gốc. Một người có quyền tạo tài nguyên Docker có thể đặt labels của riêng họ. Không lưu mật khẩu hay token trong labels vì người có quyền inspect tài nguyên có thể xem chúng.

## 2. Định danh trong Compose: project, service, tên Docker và label

Một Compose project là nhóm logic các service và tài nguyên mà Compose quản lý. Khi thực thi `docker compose up`, Compose dựa vào **tên project** và nội dung cấu hình để đặt tên, tạo mạng, volume, container và gắn metadata liên quan.

| Khái niệm | Ví dụ | Cách dùng |
| --- | --- | --- |
| Tên project | `shop_dev` | Nhóm các tài nguyên thuộc cùng một stack |
| Khóa service | `db`, `api` | Định nghĩa thành phần trong `services` |
| Tên container thực tế | Ví dụ `shop_dev-db-1` | Định danh container hiển thị trong Docker CLI; có thể thay đổi theo cấu hình/phiên bản |
| Tên network thực tế | Ví dụ `shop_dev_backend` | Thường được Compose tạo từ project và khóa mạng |
| Tên named volume thực tế | Ví dụ `shop_dev_dbdata` | Thường được Compose tạo từ project và khóa volume |
| Label chuẩn của container | `com.docker.compose.project=shop_dev` | Truy vết project bất kể tên container |
| Label chuẩn của service container | `com.docker.compose.service=db` | Truy vết service định nghĩa trong YAML |

Ví dụ, trên cùng một Engine, hai container có thể mang labels:

~~~text
Container A:
  com.docker.compose.project = shop_dev
  com.docker.compose.service = db

Container B:
  com.docker.compose.project = shop_test
  com.docker.compose.service = db
~~~

Hai container đều thực thi service `db` nhưng thuộc **hai project khác nhau**. Bộ lọc theo cả hai nhãn xác định đúng container cần quan sát.

**Không dùng tên container làm nguồn sự thật duy nhất.** Tên có thể bị tùy chỉnh qua `container_name`, có thể thay đổi khi scale hoặc khi Compose điều chỉnh quy tắc đặt tên; labels project/service là thông tin truy vết rõ ràng hơn đối với container do Compose tạo. Khi nhiều bản sao service tồn tại, nhiều container có thể chia sẻ cùng một cặp nhãn project/service.

## 3. Các label chuẩn do Docker Compose gắn

Compose sử dụng tiền tố **`com.docker.compose.`** cho nhãn thuộc chính công cụ. Những nhãn thường dùng để truy vết:

| Loại tài nguyên | Label | Giá trị mẫu | Ý nghĩa |
| --- | --- | --- | --- |
| Container của service | `com.docker.compose.project` | `shop_dev` | Tên project Compose |
| Container của service | `com.docker.compose.service` | `api` | Khóa service trong YAML |
| Network do Compose tạo | `com.docker.compose.project` | `shop_dev` | Project tạo/quản lý network |
| Network do Compose tạo | `com.docker.compose.network` | `backend` | Khóa network trong YAML |
| Named volume do Compose tạo | `com.docker.compose.project` | `shop_dev` | Project tạo/quản lý volume |
| Named volume do Compose tạo | `com.docker.compose.volume` | `dbdata` | Khóa volume trong YAML |

Compose có thể thêm **các label nội bộ khác** để theo dõi số thứ tự container, cấu hình, phiên bản hoặc thao tác triển khai. Không xây dựng logic cốt lõi dựa vào các nhãn nội bộ chưa được chuẩn hóa: chi tiết có thể khác theo phiên bản Compose.

### Label chuẩn khác label do nhóm tự đặt ra sao?

Compose tự gắn nhãn như `com.docker.compose.project` và `com.docker.compose.service` khi tạo tài nguyên phù hợp. Người viết **không phải** thêm các nhãn này thủ công trong `compose.yaml`.

Bạn có thể thêm nhãn tùy chỉnh như:

~~~yaml
services:
  api:
    image: nginx:alpine
    labels:
      com.example.team: platform
      com.example.environment: development
~~~

Ví dụ, `com.example.team` được đặt theo quy ước của nhóm để phân loại chủ sở hữu. Nên dùng namespace riêng theo dạng tên miền ngược như `com.example.*`, tránh va chạm với nhãn do Docker hoặc phần mềm khác quản lý. **Không sử dụng tiền tố dành riêng `com.docker.compose.*` cho nhãn tự định nghĩa** trong YAML; Compose bảo lưu namespace này và có thể báo lỗi khi cấu hình cố ghi đè.

### Một cảnh báo quan trọng về phạm vi

Các nhãn `com.docker.compose.*` nói trên áp dụng cho **tài nguyên do Compose tạo/quản lý**. Những đối tượng được tham chiếu bằng `external: true` đã tồn tại độc lập, vì thế Compose không tự tạo hoặc gắn lại nhãn project lên chúng. Một bind mount chỉ là đường dẫn trên filesystem host, không phải Docker named volume để tra cứu bằng `docker volume ls`. Image cũng không nên được coi là “thuộc độc quyền” một project chỉ vì có service sử dụng image đó.

## 4. Tên project được quyết định như thế nào?

Để lọc đúng label `com.docker.compose.project`, trước hết phải xác định **tên project thực sự** mà Compose đang dùng.

Trong những trường hợp phổ biến, thứ tự ưu tiên từ cao xuống thấp là:

1. Cờ `-p` hoặc `--project-name` trên lệnh Compose.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Khóa `name:` ở cấp gốc của cấu hình Compose (nếu dùng nhiều tệp, giá trị phù hợp sau khi merge).
4. Tên cơ sở của thư mục project, thường gắn với nơi chứa tệp Compose đầu tiên hoặc thư mục chỉ định bằng `--project-directory`.
5. Tên thư mục làm việc hiện hành trong tình huống không có nguồn đặt tên rõ hơn.

Ví dụ:

~~~yaml
name: shop_dev

services:
  web:
    image: nginx:alpine
~~~

Với file này, lệnh:

~~~bash
docker compose up -d
~~~

sử dụng project `shop_dev` nếu không có nguồn ưu tiên cao hơn.

Còn lệnh:

~~~bash
docker compose -p shop_ci_42 up -d
~~~

chọn project **`shop_ci_42`** dù YAML có `name: shop_dev`. Khi đó container của service `web` có nhãn `com.docker.compose.project=shop_ci_42`.

### Quy ước đặt tên project

Tên project nên ổn định, dễ đọc, duy nhất trong **phạm vi cùng Docker Engine** và tương thích quy tắc tên Compose: chữ thường, chữ số, gạch ngang hoặc gạch dưới; bắt đầu bằng chữ thường hoặc chữ số.

Trong CI, có thể đặt tên theo job/lượt chạy, ví dụ `shop_ci_42`, để tách container, network và named volume của những lượt kiểm thử. Tuy nhiên, **tên project khác không giải quyết xung đột host port**: hai stack vẫn không thể cùng bind `127.0.0.1:8080` trên một Engine tại cùng thời điểm. Hãy đặt cổng host khác nhau hoặc chỉ dùng mạng nội bộ khi không cần publish.

### Cách kiểm tra tên đang được áp dụng

~~~bash
docker compose config
docker compose ls --all
~~~

`docker compose config` cho thấy cấu hình sau khi Compose phân tích và nội suy, thường bao gồm tên project hiệu lực. `docker compose ls --all` giúp quan sát các project Compose được CLI nhận diện, gồm cả trường hợp có container đã dừng khi được hỗ trợ.

Nếu chưa chắc một stack chạy dưới tên nào, hãy xem nhãn trực tiếp bằng Docker CLI ở các phần tiếp theo; việc đổi thư mục shell sau khi chạy không làm thay đổi labels của container đã tồn tại.

## 5. Thực hành: Tạo stack có nhãn project và nhãn tùy chỉnh

Ví dụ sau dùng **PostgreSQL** làm database và **Adminer** làm giao diện web. Mục tiêu chính là học cách nhận diện tài nguyên theo nhãn, đồng thời duy trì các nguyên tắc vận hành Compose: sử dụng network riêng, named volume, secret, biến môi trường và healthcheck.

### 5.1. Chuẩn bị thư mục

~~~text
labels-lab/
├── compose.yaml
├── .env
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Tạo thư mục `labels-lab` rồi mở terminal tại thư mục này. Ví dụ trên Bash/Zsh:

~~~bash
mkdir -p labels-lab/secrets
cd labels-lab
printf '%s' 'demo-local-password' > secrets/db_password.txt
~~~

Trên PowerShell:

~~~powershell
New-Item -ItemType Directory -Force labels-lab\secrets | Out-Null
Set-Location labels-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'demo-local-password',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Sử dụng mật khẩu này **chỉ cho bài thực hành cục bộ**. Cấu hình `.gitignore`:

~~~gitignore
.env
secrets/
~~~

Tạo `.env` chứa cổng host cho Adminer:

~~~dotenv
ADMINER_PORT=8080
~~~

### 5.2. Nội dung `compose.yaml`

~~~yaml
name: labels_lab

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
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    labels:
      com.example.team: platform
      com.example.purpose: label-training
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:latest
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend
    labels:
      com.example.team: platform
      com.example.purpose: label-training

networks:
  backend:
    labels:
      com.example.team: platform
      com.example.purpose: label-training

volumes:
  dbdata:
    labels:
      com.example.team: platform
      com.example.purpose: label-training

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Điều cần quan sát trong cấu hình:**

- `name: labels_lab` chọn tên project trong trường hợp không bị `-p` hoặc `COMPOSE_PROJECT_NAME` ghi đè.
- Hai service có nhãn tùy chỉnh `com.example.team=platform`, `com.example.purpose=label-training`. Tên service thực tế vẫn là `db` và `adminer`.
- Mạng `backend` và volume `dbdata` có **khối `labels` riêng ở cấp khai báo tài nguyên**. Label dưới `services.db.labels` chỉ áp dụng cho container `db`; nó không tự lan sang network/volume.
- Compose vẫn tự thêm labels chuẩn `com.docker.compose.project`, `com.docker.compose.service`, `com.docker.compose.network` và `com.docker.compose.volume` lên các tài nguyên tương ứng.
- `POSTGRES_PASSWORD_FILE` yêu cầu PostgreSQL đọc secret tại `/run/secrets/db_password`. Tệp nguồn nằm trên host ở `./secrets/db_password.txt`.
- `dbdata` lưu dữ liệu database bền vững khi tạo lại container, nhưng không thay thế backup.
- `depends_on: condition: service_healthy` đợi PostgreSQL qua healthcheck trước khi khởi tạo Adminer. Healthcheck `pg_isready` kiểm tra PostgreSQL nhận kết nối, **không phải phép kiểm chứng mật khẩu**.
- Cặp ký tự `$$` trong lệnh healthcheck giữ dấu `$` cho shell bên trong container, tránh Compose nội suy biến từ môi trường host.
- `127.0.0.1` chỉ publish cổng Adminer trên loopback host. Service database không công bố cổng ra host.

Image `adminer:latest` đủ cho demo nhưng không bảo đảm cùng phiên bản ở mọi lần pull. Với CI cần tái lập chặt chẽ, pin image tag hoặc digest đã kiểm thử.

### 5.3. Sơ đồ đối tượng và labels

~~~mermaid
flowchart TB
    P["Project: labels_lab"] --> C1["Container: db<br/>project=labels_lab<br/>service=db"]
    P --> C2["Container: adminer<br/>project=labels_lab<br/>service=adminer"]
    P --> N["Network: backend<br/>project=labels_lab<br/>network=backend"]
    P --> V["Volume: dbdata<br/>project=labels_lab<br/>volume=dbdata"]
    C1 --- N
    C2 --- N
    C1 --- V
~~~

Nhánh từ project biểu thị **quan hệ quản lý theo nhãn**, không phải kết nối mạng. Network kết nối các service với nhau; volume phục vụ lưu trữ của PostgreSQL.

### 5.4. Khởi động và xác nhận

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=30 db
~~~

Các lệnh này lần lượt kiểm tra cấu hình, tạo tài nguyên rồi quan sát trạng thái. Nếu cổng 8080 bận, đổi `ADMINER_PORT=8081` trong `.env` trước khi chạy lại `up -d`.

Khi `db` healthy và `adminer` running, có thể mở `http://127.0.0.1:8080`, chọn PostgreSQL và đăng nhập:

| Trường | Giá trị |
| --- | --- |
| Server | `db` |
| Username | `app` |
| Password | Nội dung của `secrets/db_password.txt` |
| Database | `appdb` |

Lưu ý trọng tâm của bài học là truy vết labels; thao tác đăng nhập chỉ giúp xác nhận stack hoạt động.

## 6. Tìm container thuộc project bằng label

### 6.1. Liệt kê tất cả container của project

~~~bash
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
~~~

- `docker container ls -a` hiển thị container đang chạy **và đã dừng**.
- `--filter "label=KEY=VALUE"` chọn container có label `KEY` bằng `VALUE`.
- Lệnh áp dụng cho **Docker Engine đang được CLI kết nối**. Nếu đổi Docker context, tập tài nguyên được truy vấn cũng thay đổi.

Kết quả thường gồm hai container `db` và `adminer` của project `labels_lab`. Tên container có thể mang tiền tố project, nhưng nên dựa vào label để tránh phụ thuộc vào cách đặt tên.

### 6.2. Chỉ tìm một service trong project

~~~bash
docker container ls -a \
  --filter "label=com.docker.compose.project=labels_lab" \
  --filter "label=com.docker.compose.service=db"
~~~

Trong Bash/Zsh, dấu `\` nối dòng như trên. Trên PowerShell, có thể viết một dòng:

~~~powershell
docker container ls -a --filter "label=com.docker.compose.project=labels_lab" --filter "label=com.docker.compose.service=db"
~~~

Hai bộ lọc được kết hợp để chọn container đáp ứng **cả project và service**. Bộ lọc chỉ theo `com.docker.compose.service=db` có thể trả về database của nhiều project khác nhau trên cùng Engine.

### 6.3. Tìm theo nhãn do nhóm tự khai báo

~~~bash
docker container ls -a --filter "label=com.example.team=platform"
docker container ls -a --filter "label=com.example.purpose=label-training"
~~~

Vì labels tùy chỉnh có thể xuất hiện ở nhiều project, nên thêm bộ lọc `com.docker.compose.project` khi muốn giới hạn một stack.

**Lưu ý:** `docker compose ps` tiện khi bạn biết project và đang ở đúng thư mục Compose. `docker container ls --filter label=...` có ích hơn khi bạn đang điều tra cả Engine, khi thư mục Compose không còn hoặc khi một container không thuộc danh sách service hiện tại.

## 7. Tìm network và volume của project

Docker CLI có bộ lọc label cho các loại tài nguyên này, không chỉ container.

### 7.1. Network

~~~bash
docker network ls --filter "label=com.docker.compose.project=labels_lab"
docker network ls --filter "label=com.docker.compose.network=backend"
~~~

Với mạng Compose tạo trong ví dụ, nhãn `com.docker.compose.network=backend` là **khóa mạng trong YAML**. Nó khác với **tên network thật** mà Docker hiển thị, thường là `labels_lab_backend`. Khi có nhiều project cùng khai báo `backend`, nên lọc đồng thời theo project:

~~~bash
docker network ls \
  --filter "label=com.docker.compose.project=labels_lab" \
  --filter "label=com.docker.compose.network=backend"
~~~

### 7.2. Named volume

~~~bash
docker volume ls --filter "label=com.docker.compose.project=labels_lab"
docker volume ls --filter "label=com.docker.compose.volume=dbdata"
~~~

Tương tự, `com.docker.compose.volume=dbdata` thể hiện **khóa volume** trong cấu hình. Tên Docker hiển thị thường là `labels_lab_dbdata`. Với mục đích xác định volume của đúng project, kết hợp cả hai:

~~~bash
docker volume ls \
  --filter "label=com.docker.compose.project=labels_lab" \
  --filter "label=com.docker.compose.volume=dbdata"
~~~

### 7.3. Bảng lệnh cần nhớ

| Tài nguyên | Lệnh liệt kê | Nhãn bổ sung để lọc hẹp |
| --- | --- | --- |
| Container | `docker container ls -a --filter "label=com.docker.compose.project=labels_lab"` | `com.docker.compose.service=db` |
| Network | `docker network ls --filter "label=com.docker.compose.project=labels_lab"` | `com.docker.compose.network=backend` |
| Volume | `docker volume ls --filter "label=com.docker.compose.project=labels_lab"` | `com.docker.compose.volume=dbdata` |

Không có một lệnh `docker ... ls` chung cho mọi loại tài nguyên. Để điều tra toàn bộ footprint của project, cần truy vấn **theo từng loại**; việc container biến mất không có nghĩa volume cũng biến mất.

## 8. Xem nhãn thực tế bằng `inspect`

Lệnh `ls --filter` giúp tìm tài nguyên; `inspect` giúp xem metadata cụ thể để đối chiếu.

### 8.1. Inspect container

~~~bash
docker compose ps -q db
~~~

Lệnh trên trả về ID container `db` trong project từ cấu hình hiện tại. Sao chép ID rồi chạy:

~~~bash
docker container inspect CONTAINER_ID
~~~

Trong kết quả JSON, tìm `Config.Labels`:

~~~json
{
  "com.docker.compose.project": "labels_lab",
  "com.docker.compose.service": "db",
  "com.example.team": "platform",
  "com.example.purpose": "label-training"
}
~~~

Đây là **trích đoạn minh họa của đối tượng labels**, không phải toàn bộ JSON mà `docker container inspect` trả về. Docker có thể tự gắn thêm các labels nội bộ khác.

Không cần đoán tên container: có thể lấy ID từ `docker compose ps -q` hoặc danh sách `docker container ls -a --filter ...`.

### 8.2. Inspect network

Đầu tiên tìm tên/ID mạng:

~~~bash
docker network ls --filter "label=com.docker.compose.project=labels_lab"
~~~

Sau đó:

~~~bash
docker network inspect NETWORK_ID_OR_NAME
~~~

Trong JSON của network, trường `Labels` có thể chứa:

~~~json
{
  "com.docker.compose.project": "labels_lab",
  "com.docker.compose.network": "backend",
  "com.example.team": "platform",
  "com.example.purpose": "label-training"
}
~~~

### 8.3. Inspect volume

~~~bash
docker volume ls --filter "label=com.docker.compose.project=labels_lab"
docker volume inspect VOLUME_NAME
~~~

Trường `Labels` của named volume do Compose tạo có thể chứa:

~~~json
{
  "com.docker.compose.project": "labels_lab",
  "com.docker.compose.volume": "dbdata",
  "com.example.team": "platform",
  "com.example.purpose": "label-training"
}
~~~

Để kiểm tra chính xác loại tài nguyên, hãy dùng đúng `docker container inspect`, `docker network inspect` hoặc `docker volume inspect`. Các ví dụ trên dùng chỗ giữ vị trí `CONTAINER_ID`, `NETWORK_ID_OR_NAME` và `VOLUME_NAME`: thay bằng ID/tên lấy được từ lệnh trước khi chạy.

### Vì sao `docker compose config` không đủ để biết nhãn runtime?

`docker compose config` kiểm tra và hiển thị cấu hình Compose sau khi nội suy. Nó có thể hiển thị **labels tùy chỉnh** đã viết trong YAML, nhưng các nhãn chuẩn được Compose gắn **lúc quản lý tài nguyên trên Docker Engine** mới có thể xem chắc chắn bằng `inspect`. Do đó:

1. Dùng `config --quiet` để xác nhận cấu hình đầu vào hợp lệ.
2. Dùng `up -d` để tạo stack khi cần kiểm tra runtime.
3. Dùng bộ lọc label và `inspect` để kiểm chứng nhãn thực tế.

## 9. Điều gì xảy ra với labels trong vòng đời project?

### 9.1. Khi `up` hoặc tạo lại container

Khi Compose tạo container mới cho service `db`, container đó nhận labels chuẩn project/service và labels tùy chỉnh theo cấu hình. Nếu service được tạo lại (ví dụ do thay image hoặc cấu hình), **ID container có thể thay đổi**, nhưng labels project/service vẫn biểu thị vai trò trong stack. Đây là lý do theo dõi bằng labels hữu ích hơn lưu cứng container ID.

### 9.2. Khi `stop`

~~~bash
docker compose stop
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
~~~

Container đã dừng vẫn tồn tại và vẫn mang labels, nên cần `-a` để thấy chúng. Network và volume cũng không bị xóa chỉ vì `stop`.

### 9.3. Khi `down`

~~~bash
docker compose down
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
docker network ls --filter "label=com.docker.compose.project=labels_lab"
docker volume ls --filter "label=com.docker.compose.project=labels_lab"
~~~

Sau `down` bình thường, container và mạng mặc định do project tạo thường đã bị xóa, nhưng **named volume vẫn được giữ**. Vì thế hai lệnh lọc container/network có thể không còn kết quả, trong khi `docker volume ls` vẫn hiển thị `dbdata`. Đây là hành vi có chủ đích để bảo toàn dữ liệu.

Không nên coi volume còn lại là “rác” chỉ vì project không còn container đang chạy. Trước khi xóa một volume, cần xác định dữ liệu có còn được sử dụng, cần backup hay không và có kế hoạch khôi phục nếu xóa nhầm.

**`docker compose down -v` có thể xóa named volume chứa dữ liệu database.** Chỉ dùng cho môi trường thử nghiệm được phép hủy dữ liệu; những volume được đánh dấu `external` không thuộc phạm vi xóa của Compose như volume nội bộ.

### 9.4. Service bị loại khỏi YAML: dấu vết của “orphan”

Giả sử một phiên bản cũ có service `worker`. Sau khi bạn xóa `worker` khỏi `compose.yaml` và chạy lại `up -d`, một container cũ vẫn có thể tồn tại dưới cùng project. Đây là **orphan container** theo cách hiểu của Compose.

Truy tìm bằng nhãn:

~~~bash
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
~~~

So sánh nhãn `com.docker.compose.service` của những container tìm được với service hiện có trong:

~~~bash
docker compose config --services
~~~

Nếu thấy một service đã bị loại khỏi cấu hình, hãy xác minh container đó thực sự cần dọn và không thuộc một stack khác vô tình trùng project name. Khi đã xác nhận, Compose hỗ trợ tùy chọn `--remove-orphans` cho các thao tác phù hợp, chẳng hạn `docker compose up -d --remove-orphans` hoặc `docker compose down --remove-orphans`. Đây là thao tác xóa container; không áp dụng bừa cho project đang dùng chung bởi nhiều nhóm.

## 10. Tài nguyên `external` và các giới hạn truy vết

Không phải mọi thứ mà service sử dụng đều được Compose gắn nhãn project.

### 10.1. Network dùng chung giữa nhiều project

Ví dụ network `shared_backend` đã được quản trị viên tạo trước:

~~~yaml
services:
  api:
    image: nginx:alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: shared_backend
~~~

Compose chỉ **tham chiếu** network `shared_backend`. Nó không tạo network mới mang nhãn `com.docker.compose.project` cho project hiện tại; không thể mặc định tìm network dùng chung bằng cách lọc nhãn project.

Vì network tồn tại độc lập, hãy inspect network trực tiếp và đối chiếu danh sách container kết nối đến mạng. Một network có thể phục vụ nhiều project cùng lúc; nhãn project nếu tình cờ có trên network không có nghĩa tất cả container kết nối tới nó cùng project.

### 10.2. External volume

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - shared_dbdata:/var/lib/postgresql/data

volumes:
  shared_dbdata:
    external: true
    name: existing_dbdata
~~~

Compose sử dụng volume đã tồn tại `existing_dbdata`, **không tạo hay tự gắn nhãn project hiện tại**. Kiểm tra tài nguyên này bằng `docker volume inspect existing_dbdata`; không kết luận nó không được dùng chỉ vì bộ lọc `label=com.docker.compose.project=...` không trả về.

### 10.3. Bind mount và secrets dựa trên file

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    volumes:
      - ./config:/app/config:ro
~~~

`./config` là đường dẫn trên filesystem host. Không có một Docker named volume tương ứng để liệt kê qua `docker volume ls`, do đó không có label volume tự động cho bind mount này.

Trong môi trường Compose đơn máy, secret lấy từ một file cục bộ thường được cấp cho container bằng cơ chế gắn file, chứ không phải một Swarm secret do `docker secret ls` quản lý. Với mục đích điều tra, kiểm tra cấu hình `secrets`, container được cấp quyền sử dụng và tệp nguồn an toàn; không giả định mỗi secret sẽ xuất hiện như một Docker object có project label.

### 10.4. Labels không phải quyền sở hữu toàn cục

Một label project chỉ có ý nghĩa trên **Docker Engine đang được truy vấn**. Hai máy hoặc hai Docker contexts khác nhau có thể cùng chứa project `labels_lab` mà không liên quan nhau. Khi điều tra CI, trước tiên hãy xác định:

~~~bash
docker context show
docker info
~~~

Sau đó mới dùng bộ lọc labels trên đúng Engine. Tránh đưa lệnh xóa vào script nếu chưa chắc Docker context và tên project đang trỏ đúng môi trường.

## 11. Quản lý labels tùy chỉnh có hệ thống

Ngoài labels chuẩn, đội vận hành có thể khai báo metadata riêng để tìm tài nguyên dễ hơn.

### 11.1. Đặt nhãn thống nhất

Ví dụ:

~~~yaml
services:
  api:
    image: nginx:alpine
    labels:
      org.example.owner: team-platform
      org.example.env: integration
      org.example.cost-center: cc-123

networks:
  backend:
    labels:
      org.example.owner: team-platform

volumes:
  appdata:
    labels:
      org.example.owner: team-platform
      org.example.retention: manual-review
~~~

Lựa chọn nhãn tùy chỉnh phụ thuộc quy ước nội bộ của dự án. Một số nguyên tắc hữu ích:

- Dùng tên khóa ổn định, có namespace riêng để tránh va chạm.
- Giá trị phải là metadata **không nhạy cảm**, không chứa secret hoặc dữ liệu riêng tư.
- Gắn nhãn ở **đúng loại tài nguyên** nếu muốn lọc tương ứng bằng `container ls`, `network ls` hay `volume ls`.
- Với biến thay đổi theo từng lượt CI, đảm bảo giá trị được nội suy đúng và không dùng thông tin nhạy cảm.
- Không dựa vào labels tùy chỉnh để thay cơ chế quyền truy cập Docker, network policy hoặc backup.

### 11.2. Dạng mapping và dạng danh sách labels

Compose cho phép khai báo container labels theo mapping:

~~~yaml
services:
  api:
    image: nginx:alpine
    labels:
      org.example.env: dev
      org.example.owner: platform
~~~

Hoặc dạng danh sách:

~~~yaml
services:
  api:
    image: nginx:alpine
    labels:
      - "org.example.env=dev"
      - "org.example.owner=platform"
~~~

Với các giá trị tương ứng, cả hai có cùng mục tiêu gắn metadata cho container. Mapping thường dễ đọc khi số nhãn tăng; list thuận tiện với các mẫu `KEY=VALUE`. Khi chuyển cách viết, hãy giữ đúng tên khóa và giá trị.

**Không nhầm `services.api.labels` với `deploy.labels`:** trong các môi trường hỗ trợ mô hình deploy theo service, `deploy.labels` có ngữ nghĩa khác. Khi muốn lọc **container Compose cục bộ** bằng `docker container ls --filter label=...`, đặt labels trực tiếp dưới service như các ví dụ trên.

## 12. Kịch bản điều tra thực tế: “Project đã down, sao vẫn còn dữ liệu?”

Giả sử một job kiểm thử đã chạy `docker compose down`, nhưng trên Engine vẫn có volume tên gần giống `labels_lab_dbdata`. Thay vì xóa ngay, thực hiện các bước:

**Bước 1 — Xác nhận Engine đang kiểm tra.**

~~~bash
docker context show
docker info
~~~

Nếu job CI chạy trên Engine khác, kết quả trên máy của bạn không thể dùng để suy ra trạng thái job đó.

**Bước 2 — Liệt kê tài nguyên theo nhãn project.**

~~~bash
docker container ls -a --filter "label=com.docker.compose.project=labels_lab"
docker network ls --filter "label=com.docker.compose.project=labels_lab"
docker volume ls --filter "label=com.docker.compose.project=labels_lab"
~~~

Nếu không có container và network nhưng volume vẫn hiện, điều này phù hợp với hành vi mặc định của `down`.

**Bước 3 — Inspect volume trước khi đưa ra quyết định.**

~~~bash
docker volume inspect VOLUME_NAME
~~~

Kiểm tra `Labels`, tên volume, driver, mountpoint và thông tin phụ trợ. Nhãn `com.docker.compose.volume=dbdata` hỗ trợ đối chiếu với khóa volume trong Compose YAML. Nhãn không cho biết volume còn dữ liệu cần giữ hay không; điều đó cần kiểm tra theo ngữ cảnh database/ứng dụng.

**Bước 4 — Chọn hành động phù hợp.**

- Nếu sẽ chạy lại project và cần giữ dữ liệu: **giữ nguyên volume** rồi `docker compose up -d` khi cần.
- Nếu volume là dữ liệu test được phép xóa: xác nhận tên và scope, bảo đảm không bị stack khác dùng; sau đó mới dùng quy trình dọn đã được chấp thuận.
- Nếu đó là external/shared volume: xác định project và chủ sở hữu thực tế trước khi thay đổi, vì nhãn Compose không đủ để kết luận quyền quản lý.

Điểm mấu chốt: **truy vết bằng labels hỗ trợ xác định nguồn gốc, nhưng không thay thế đánh giá tác động trước khi xóa dữ liệu**.

## 13. Lỗi thường gặp khi lọc tài nguyên theo label

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `docker container ls` không thấy container cần tìm | Lệnh mặc định chỉ hiển thị container đang chạy | Dùng `docker container ls -a` |
| Bộ lọc project không có kết quả | Nhập sai tên project, nhầm `-p`/`COMPOSE_PROJECT_NAME` hoặc sai Docker context | Kiểm tra `docker compose config`, `docker context show`, inspect container |
| Cùng service `db` hiện ở nhiều nơi | Nhiều project có service cùng tên | Kết hợp filter `project` và `service` |
| Tên container không như dự đoán | Quy tắc đặt tên thay đổi hoặc dùng `container_name` | Dùng nhãn project/service làm điểm truy vết |
| Network dùng được nhưng không thấy theo project label | Network khai báo `external: true` hoặc do người khác tạo | Inspect network theo tên/ID thực tế |
| Volume còn lại sau `down` | Named volume được giữ theo mặc định | Xác định nhu cầu dữ liệu; không tự xóa |
| Volume hiện trong cấu hình nhưng filter không thấy | Volume `external`, chưa được tạo hoặc đang xem sai Engine | Kiểm tra phần `volumes`, `docker volume inspect` và context |
| Có nhãn `com.example.team` trên container nhưng network không có | Chỉ đặt labels dưới `services` | Thêm labels riêng ở khai báo `networks` nếu cần |
| Tự đặt `com.docker.compose.project` trong YAML bị lỗi | Tiền tố `com.docker.compose.` được Compose bảo lưu | Bỏ nhãn tự đặt, sử dụng project name hợp lệ |
| Label thay đổi nhưng tài nguyên cũ vẫn giữ giá trị cũ | Labels được gắn lúc tạo; không phải mọi cập nhật cấu hình đều thay thế resource | Kiểm tra resource thực tế, quy trình tái tạo phù hợp và tác động tới dữ liệu |
| Bản test khác không chạy được vì `port is already allocated` | Project name khác vẫn dùng trùng host port | Chọn cổng publish khác hoặc không publish nếu chỉ cần mạng nội bộ |
| Xóa theo tên project nhầm stack | Hai nhóm sử dụng trùng project name trên cùng Engine | Dùng namespace tên project theo team/job, xác nhận context và labels trước thao tác |

### Quy trình kiểm tra ngắn

~~~text
Xác nhận Docker context
          │
          ▼
Xác định project name hiệu lực
          │
          ▼
Lọc container / network / volume bằng project label
          │
          ▼
Inspect tài nguyên nghi vấn
          │
          ▼
Đối chiếu service/network/volume với Compose YAML
          │
          ▼
Quyết định giữ, tái tạo hoặc dọn có kiểm soát
~~~

## 14. Bài tập thực hành

**Bài 1 — Nhận diện project.** Với cấu hình có `name: labels_lab`, hãy giải thích giá trị label project khi chạy:

~~~bash
docker compose up -d
docker compose -p labels_ci_7 up -d
~~~

Giải thích vì sao hai lần chạy trên một Engine không tự tránh được xung đột host port 8080.

**Bài 2 — Truy vết ba loại tài nguyên.** Sau khi chạy stack `labels_lab`, tìm:

1. Tất cả container thuộc project.
2. Chỉ container của service `db`.
3. Network có khóa `backend`.
4. Named volume có khóa `dbdata`.

Sử dụng `--filter "label=..."` thay vì đoán tên container.

**Bài 3 — Inspect và giải thích.** Inspect lần lượt container `db`, network `backend` và volume `dbdata`. Nêu ít nhất hai labels chuẩn có ý nghĩa cho từng loại tài nguyên; phân biệt khóa trong YAML với tên Docker thật.

**Bài 4 — Thử vòng đời.** Chạy `docker compose stop`, kiểm tra container bằng `container ls -a`, rồi chạy `docker compose down`. So sánh danh sách container, network và volume trước/sau; giải thích vì sao volume có thể vẫn tồn tại.

**Bài 5 — Nhãn tùy chỉnh.** Thêm `org.example.course: devops` cho service `adminer` và network `backend`. Sau khi cập nhật stack, dùng filter label để kiểm tra tài nguyên có nhãn mới. Vì sao volume không tự nhận nhãn đó?

**Bài 6 — Tài nguyên bên ngoài.** Giả sử một project dùng network `shared_backend` với `external: true`. Hãy giải thích vì sao lọc network theo `com.docker.compose.project` có thể không tìm thấy network đó, dù service của project đã kết nối thành công.

**Bài 7 — Tình huống CI.** Hai lượt test dùng chung Engine, cấu hình giống nhau và tên service đều là `db`. Hãy đề xuất tên project, cách lọc logs/container theo project và cách giữ volume của từng lượt không lẫn nhau. Nêu ít nhất một trường hợp mà khác tên project vẫn chưa đủ để tránh xung đột.

**Tiêu chí hoàn thành:** Bạn xác định được tên project hiệu lực, lọc đúng container/network/volume theo nhãn, đọc nhãn bằng `inspect`, phân biệt tài nguyên do Compose quản lý với external/bind mount, và giải thích được dấu vết volume sau khi stack bị dỡ.

## Kết luận

Labels là cơ chế quan trọng để trả lời câu hỏi **“tài nguyên Docker này thuộc project nào và đóng vai trò gì?”**. Docker Compose gắn các nhãn chuẩn cho container, network và named volume do nó quản lý; người dùng có thể bổ sung metadata riêng để truy vết môi trường và chủ sở hữu. Việc kết hợp **project name đúng, bộ lọc label, `inspect` và hiểu vòng đời của container/network/volume** giúp vận hành các stack phát triển và kiểm thử tích hợp nhiều container có hệ thống, đặc biệt khi cần tìm lỗi, phân biệt các lượt chạy hoặc bảo vệ dữ liệu bền vững trước thao tác dọn môi trường.
