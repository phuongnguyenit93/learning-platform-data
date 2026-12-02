# Kiểm tra và xem mô hình cấu hình hiệu lực bằng `docker compose config`

## Mục tiêu học tập

Trong Docker Compose, file `compose.yaml` là **đầu vào khai báo**; còn cấu hình mà Compose thực sự sử dụng có thể chịu ảnh hưởng của biến môi trường, tệp override, tên project và cách Compose chuẩn hóa giá trị. Trước khi chạy một ứng dụng nhiều container, bạn cần biết chính xác Compose đã hiểu cấu hình như thế nào.

Sau bài này, bạn có thể:

- Dùng `docker compose config` để kiểm tra cú pháp và mô hình Compose, đồng thời đọc kết quả đã nội suy và chuẩn hóa.
- Giải thích sự khác biệt giữa **YAML gốc**, **mô hình cấu hình hiệu lực** và **trạng thái container khi chạy**.
- Kiểm tra service, network, volume, secret, port mapping, biến môi trường, healthcheck và phụ thuộc bằng những lệnh phù hợp.
- Hiểu tác động của `.env`, biến môi trường trong shell, `--env-file`, nhiều tệp `-f` và `-p` tới kết quả.
- Chẩn đoán lỗi thường gặp trước khi chạy stack phát triển hoặc kiểm thử tích hợp, tránh đưa mật khẩu vào đầu ra được chia sẻ.

> Các lệnh sử dụng Docker Compose v2 với cú pháp `docker compose` (có khoảng trắng). Hãy chạy trong thư mục chứa các tệp ví dụ. Một số tùy chọn nâng cao có thể thay đổi giữa các bản Compose v2; kiểm tra `docker compose version` và `docker compose config --help` trên máy của bạn.

## 1. Vì sao phải kiểm tra cấu hình hiệu lực?

Một file YAML hợp lệ về mặt cú pháp **chưa bảo đảm Compose đã hiểu đúng ý định**. Chẳng hạn, bạn viết cổng web dưới dạng `"127.0.0.1:${WEB_PORT:-8080}:80"`, một đồng đội khai báo `WEB_PORT=8090` trong shell, còn file `.env` ghi `WEB_PORT=8080`. Khi chạy Compose, cổng được publish có thể là 8090. Chỉ đọc `compose.yaml` sẽ không cho bạn thấy toàn bộ kết quả.

Lệnh:

~~~bash
docker compose config
~~~

đọc các tệp Compose được chọn, nội suy những biến được hỗ trợ, áp dụng quy tắc gộp nếu có nhiều tệp, rồi tạo ra mô hình cấu hình ở dạng nhất quán. Lệnh này giúp phát hiện một số lỗi cấu trúc và hiển thị cấu hình mà Compose đã phân giải.

~~~mermaid
flowchart TD
    A["compose.yaml<br/>và các file -f bổ sung"] --> D["Docker Compose CLI"]
    B["Biến shell, .env hoặc --env-file"] --> D
    C["-p / tên project và tùy chọn CLI"] --> D
    D --> E["Nội suy, gộp, kiểm tra,<br/>chuẩn hóa mô hình"]
    E --> F["docker compose config<br/>YAML hoặc JSON"]
    E -.-> G["docker compose up<br/>tạo tài nguyên thực tế"]
    G -.-> H["Container, network, volume,<br/>healthcheck và ứng dụng đang chạy"]
~~~

### Ba lớp cần phân biệt

| Lớp | Ví dụ | Có thể biết điều gì? |
|---|---|---|
| **Nguồn khai báo** | `compose.yaml`, `compose.test.yaml`, `.env` | Người viết cấu hình đã khai báo điều gì, nhưng giá trị có thể còn placeholder hoặc bị file sau ghi đè. |
| **Mô hình hiệu lực** | Kết quả `docker compose config` | Compose đã phân giải những service, cổng, môi trường, mạng, volume và phụ thuộc nào. |
| **Trạng thái runtime** | `docker compose ps`, `logs`, `exec`, `curl` | Container có chạy được không, image có tải được không, database có sẵn sàng không và ứng dụng có trả lời yêu cầu thật không. |

**Giới hạn quan trọng:** `docker compose config` không tạo container, không kéo image, không mở cổng, không bảo đảm network kết nối được hay secret có quyền đọc đúng lúc chạy. Một cấu hình hợp lệ vẫn có thể gặp lỗi image, cổng bị chiếm, database khởi tạo chậm hoặc ứng dụng không kết nối được dependency. Do đó `config` là **bước kiểm tra trước khi chạy**, không thay thế `up` và các phép kiểm thử thực tế.

## 2. Chuẩn bị ví dụ Compose nhiều service

Ta dùng một stack phát triển WordPress + MariaDB:

- `web` nhận yêu cầu HTTP từ host, kết nối database bằng tên service `db`.
- `db` lưu dữ liệu MariaDB vào named volume để giữ lại khi container được tạo lại.
- Hai service dùng một network `backend`.
- MariaDB có `healthcheck`; WordPress chờ `db` healthy lúc khởi động.
- Mật khẩu được đưa qua **secret file**, trong khi `.env` chỉ chứa thông số cấu hình không nhạy cảm.

Tạo cấu trúc thư mục như sau:

~~~text
cms-lab/
├── compose.yaml
├── .env
├── .gitignore
└── secrets/
    ├── db_password.txt
    └── db_root_password.txt
~~~

Hai file trong `secrets/` chứa hai mật khẩu mạnh và khác nhau, mỗi file một giá trị. Không commit chúng. Bạn có thể tạo bằng lệnh sau trong Bash khi máy có OpenSSL:

~~~bash
mkdir -p secrets
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

Trong `.gitignore`, thêm:

~~~gitignore
secrets/
~~~

### 2.1. File `compose.yaml`

~~~yaml
name: cms-lab

services:
  db:
    image: mariadb:11.4
    restart: unless-stopped
    environment:
      MARIADB_DATABASE: ${DB_NAME:-wordpress}
      MARIADB_USER: ${DB_USER:-wp}
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  web:
    image: wordpress:php8.3-apache
    restart: unless-stopped
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      WORDPRESS_DB_HOST: db:3306
      WORDPRESS_DB_NAME: ${DB_NAME:-wordpress}
      WORDPRESS_DB_USER: ${DB_USER:-wp}
      WORDPRESS_DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - web_data:/var/www/html
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  backend:

volumes:
  db_data:
  web_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

Cấu hình sử dụng đúng các nhóm đối tượng thường gặp của Compose: `services`, `networks`, `volumes`, `secrets`, `environment`, `ports`, `healthcheck` và `depends_on`. Để kiểm tra hiệu lực, ta chưa cần chạy WordPress hay database.

Trong file `.env`:

~~~dotenv
WEB_PORT=8080
DB_NAME=wordpress_dev
DB_USER=wp_app
~~~

Dữ liệu ở trên chỉ là thông số cấu hình. File `.env` có thể dùng cho biến nội suy, nhưng không phải nơi phù hợp để lưu mật khẩu thật rồi chia sẻ lên Git.

### 2.2. Kiểm tra lần đầu

Từ thư mục `cms-lab/`:

~~~bash
docker compose config
~~~

Đầu ra thường dài hơn file gốc vì Compose chuẩn hóa và bổ sung các giá trị mặc định của mô hình. Ví dụ **trích lược minh họa**, không phải bản output byte-for-byte của mọi phiên bản:

~~~yaml
name: cms-lab
services:
  web:
    environment:
      WORDPRESS_DB_HOST: db:3306
      WORDPRESS_DB_NAME: wordpress_dev
      WORDPRESS_DB_USER: wp_app
      WORDPRESS_DB_PASSWORD_FILE: /run/secrets/db_password
    ports:
      - mode: ingress
        target: 80
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
    depends_on:
      db:
        condition: service_healthy
  db:
    environment:
      MARIADB_DATABASE: wordpress_dev
      MARIADB_USER: wp_app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
# ... các trường image, network, volume, secret, healthcheck khác ...
~~~

Hãy quan sát:

- `${DB_NAME:-wordpress}` được thay thành `wordpress_dev` và `${DB_USER:-wp}` thành `wp_app` do `.env`.
- `${WEB_PORT:-8080}` thành `8080`; cú pháp port ngắn có thể xuất hiện dưới **dạng object** với `target`, `published`, `host_ip`.
- `depends_on` được giữ dưới dạng quan hệ phụ thuộc có điều kiện `service_healthy`.
- Các đường dẫn tương đối đến file secret/bind mount (nếu có) thường được Compose phân giải theo đường dẫn của project/tệp Compose.
- Một số giá trị mặc định và tên tài nguyên được hiện rõ trong mô hình đã chuẩn hóa.

Thứ tự trường, kiểu biểu diễn, trường mặc định xuất hiện và đường dẫn tuyệt đối có thể khác theo phiên bản Compose hoặc hệ điều hành. **Đọc ý nghĩa của trường**, đừng viết kiểm thử phụ thuộc vào đúng thứ tự dòng YAML của `config`.

## 3. Những cách dùng `docker compose config` cần nhớ

### 3.1. Xem toàn bộ cấu hình

~~~bash
docker compose config
~~~

Dùng khi muốn kiểm tra kết quả nội suy, gộp file và chuẩn hóa các đối tượng. Với project lớn, đầu ra có thể dài; nên xem từng nhóm để đối chiếu với những mục bạn vừa chỉnh.

### 3.2. Chỉ kiểm tra hợp lệ, không in toàn bộ YAML

~~~bash
docker compose config --quiet
~~~

`--quiet` (hay `-q`) chỉ kiểm tra cấu hình và thường không in mô hình thành công. Exit code bằng `0` khi Compose chấp nhận cấu hình, khác `0` khi gặp lỗi. Cách này thích hợp làm một bước kiểm tra trong CI:

~~~bash
docker compose config -q
docker compose up -d
~~~

Khi dùng script CI, bảo đảm script dừng khi bước `config -q` thất bại (ví dụ sử dụng `set -e` trong Bash hoặc kiểm tra exit code). **Không coi exit code 0 là bảo đảm ứng dụng sẽ chạy được**.

### 3.3. Liệt kê các thành phần được khai báo

~~~bash
docker compose config --services
docker compose config --networks
docker compose config --volumes
docker compose config --images
docker compose config --profiles
~~~

Những tùy chọn này lần lượt hỗ trợ quan sát tên service, network, volume, image và profile trong mô hình tương ứng. Ví dụ `--services` giúp nhận ra một service bị gõ sai tên, `--images` giúp kiểm kê image sẽ được tham chiếu trong stack. `--profiles` in tên profile được khai báo; với cấu hình hiện tại không khai báo profile nào nên có thể không có dòng kết quả.

**Không nhầm** tên logic như `db_data` trong danh sách volume với tên volume vật lý trên Docker Engine, thường có tiền tố project như `cms-lab_db_data`. Tương tự, `--services` là thông tin từ **cấu hình**, không phải danh sách các tiến trình container hiện đang chạy; muốn biết container đang chạy dùng `docker compose ps`.

### 3.4. Định dạng JSON để máy khác xử lý

~~~bash
docker compose config --format json
~~~

Dạng JSON hữu ích khi CI, script hoặc công cụ kiểm tra chính sách muốn đọc chính xác các trường đã chuẩn hóa. Ví dụ với máy có `jq`:

~~~bash
docker compose config --format json | jq '.services.web.ports'
docker compose config --format json | jq '.services.db.healthcheck'
~~~

Các ví dụ này đọc dữ liệu của mô hình sau khi Compose phân giải; chúng không truy vấn Docker Engine. Chỉ dựa vào output thật để viết đường dẫn truy vấn JSON, vì cấu trúc một số trường ngắn trong YAML có thể được chuyển sang object hoặc array.

### 3.5. Xem biểu thức trước khi nội suy

~~~bash
docker compose config --no-interpolate
~~~

Tùy chọn này hữu ích khi cần nhìn lại biểu thức như `${WEB_PORT:-8080}` để xác định giá trị nào đến từ biến và giá trị nào được viết trực tiếp. Đây là công cụ **chẩn đoán**; kết quả giữ placeholder không nhất thiết phù hợp làm file đã hoàn chỉnh để chạy.

Bạn cũng có thể kiểm tra `docker compose config --help` để xem các tùy chọn như `--no-normalize` và `--no-path-resolution` mà bản Compose đang cài cung cấp. Các tùy chọn này thay đổi cách trình bày hoặc phân giải mô hình, không thay đổi nguyên tắc rằng `config` là bước xử lý cấu hình.

## 4. Tìm giá trị thực tế của biến môi trường

### 4.1. `.env` và biến môi trường của shell

Cú pháp nội suy hay gặp:

| Cú pháp trong YAML | Ý nghĩa |
|---|---|
| `${WEB_PORT}` | Dùng giá trị biến; nếu không có, Compose có thể cảnh báo rồi thay bằng chuỗi rỗng. |
| `${WEB_PORT:-8080}` | Dùng `8080` nếu biến không được đặt **hoặc rỗng**. |
| `${WEB_PORT-8080}` | Dùng `8080` chỉ khi biến **không được đặt**; biến rỗng vẫn là rỗng. |
| `${WEB_PORT:?WEB_PORT is required}` | Báo lỗi khi biến không được đặt hoặc rỗng, thích hợp với cấu hình bắt buộc. |
| `$$` | Giữ ký tự dollar cho container/ứng dụng xử lý sau, thay vì nội suy tại lớp Compose. |

Thông thường biến đã export trong shell có ưu tiên cao hơn giá trị của `.env` dùng cho nội suy. Ví dụ file `.env` khai báo `WEB_PORT=8080` nhưng shell Bash đặt:

~~~bash
WEB_PORT=8090 docker compose config
~~~

Kết quả hiệu lực sẽ tham chiếu port host `8090`. Cú pháp trên áp dụng cho Bash. Với PowerShell:

~~~powershell
$env:WEB_PORT = "8090"
docker compose config
~~~

Khi kiểm tra cấu hình trên máy của người khác, hãy hỏi **có biến nào đang được đặt trong shell hoặc pipeline CI không**; không kết luận chỉ bằng giá trị trong `.env`.

Có thể xem các giá trị biến mà Compose sử dụng cho nội suy bằng:

~~~bash
docker compose config --environment
~~~

Lệnh này có thể in **giá trị biến thật**, kể cả biến nhạy cảm nếu người dùng lỡ dùng chúng để nội suy. Chỉ chạy trong môi trường đáng tin cậy, không đăng toàn bộ kết quả lên issue, tài liệu hoặc log công khai.

### 4.2. Chọn file môi trường khác

Để kiểm tra cấu hình môi trường test, tạo `.env.test` với nội dung:

~~~dotenv
WEB_PORT=8081
DB_NAME=wordpress_test
DB_USER=wp_test
~~~

Sau đó chạy:

~~~bash
docker compose --env-file .env.test config
~~~

Cách này chọn tệp biến phục vụ nội suy. Giá trị được truyền trực tiếp từ shell vẫn có thể ghi đè những giá trị cùng tên trong tệp. `--env-file` là **tùy chọn CLI**; nó không giống với trường `env_file:` bên trong một service.

| Cơ chế | Vai trò |
|---|---|
| `.env` ở phạm vi Compose hoặc `docker compose --env-file .env.test` | Cấp giá trị cho biểu thức `${VARIABLE}` trong các tệp Compose. |
| `services.web.environment` | Khai báo biến sẽ được đặt trong môi trường của container `web`. |
| `services.web.env_file` | Đọc file biến môi trường để cấp biến cho container `web`. |
| `services.web.secrets` | Gắn file secret vào container được cấp quyền; ứng dụng cần biết cách đọc đường dẫn secret. |

Một biến có trong `.env` **không tự động** xuất hiện trong container. Trong ví dụ, `DB_NAME` được Compose nội suy thành biến `WORDPRESS_DB_NAME` cho WordPress; container WordPress không nhất thiết có biến tên `DB_NAME`.

### 4.3. Bắt lỗi biến bắt buộc ngay ở bước config

Nếu muốn port phải được khai báo rõ ràng, thay:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

bằng:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:?Please set WEB_PORT}:80"
~~~

Khi `WEB_PORT` vắng hoặc rỗng, `docker compose config` sẽ báo lỗi thay vì ngầm dùng giá trị trống. Trong môi trường triển khai có nhiều bước, đây là cách phát hiện thiếu cấu hình sớm.

## 5. Khi một project có nhiều file Compose

Mô hình hiệu lực có thể đến từ nhiều tệp. Giả sử bạn có thêm file `compose.test.yaml` để điều chỉnh cách chạy khi kiểm thử:

~~~yaml
services:
  db:
    restart: "no"

  web:
    restart: "no"
    environment:
      WORDPRESS_DEBUG: "1"
~~~

Kiểm tra kết quả gộp:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config
~~~

Với thứ tự trên, file đầu cung cấp cấu hình cơ sở, file sau bổ sung hoặc ghi đè theo quy tắc merge của Compose. Trong mô hình hiệu lực, `web` sẽ có các biến môi trường đã khai báo ở file gốc **và** `WORDPRESS_DEBUG: "1"`; `restart` của hai service thành `"no"`. Các volume, secret, network và healthcheck không bị thay đổi vì file test không sửa chúng.

### Các nguyên tắc cần nhớ

1. **Thứ tự file có ý nghĩa.** File đứng sau có thể ghi đè giá trị đơn hoặc mục mapping của file trước theo quy tắc Compose.
2. **Không phải mọi list đều thay thế nguyên danh sách.** Một số list được gộp hoặc áp dụng quy tắc duy nhất theo các trường như port/mount. Vì vậy đừng giả định đổi `ports` trong override sẽ tự xóa port cũ; hãy quan sát `config` sau merge.
3. **Đường dẫn tương đối cần có ngữ cảnh.** Khi dùng nhiều `-f`, Compose thông thường giải quyết đường dẫn tương đối so với thư mục của tệp Compose cơ sở (tệp `-f` đầu tiên), trừ khi dùng tùy chọn ảnh hưởng project directory. Nên chạy lệnh từ thư mục dự án và kiểm tra kết quả path.
4. **Nội suy diễn ra trước khi gộp trên từng tệp.** Nếu cùng một biến được tham chiếu ở nhiều file, đừng kỳ vọng giá trị từ một mapping trong file sau sẽ thay đổi cách một placeholder ở file trước được nội suy.
5. **Dùng đúng cùng bộ file và biến ở bước kiểm tra lẫn chạy.** Kiểm tra `config` với `-f compose.yaml -f compose.test.yaml` rồi chạy `up` không có `-f` có thể tạo ra **một mô hình khác**.

Để kiểm tra chính xác stack test, kết hợp cả file và môi trường:

~~~bash
docker compose \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  config

docker compose \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  up -d
~~~

Cấu hình hiệu lực lúc này phải phản ánh cả giá trị `.env.test` và override trong `compose.test.yaml`. Nếu lệnh đầu không đạt, hãy xử lý lỗi trước khi chạy lệnh thứ hai.

### Lưu ý về file override mặc định

Khi không dùng `-f` và file `compose.override.yaml` có mặt bên cạnh file Compose mặc định, Compose có thể tự đọc và gộp file override đó. Vì vậy một thay đổi bất ngờ trong output `config` có thể đến từ file override mặc định. Khi cần quy trình kiểm thử có thể tái tạo, ghi rõ danh sách file `-f` và thứ tự sử dụng trong script hoặc tài liệu vận hành.

## 6. Tên project làm thay đổi mô hình hiệu lực

Trong ví dụ, phần đầu `compose.yaml` có:

~~~yaml
name: cms-lab
~~~

Nếu không có cấu hình ưu tiên khác, tên này định danh project. Các tên tài nguyên Compose quản lý có thể nhận tiền tố từ project, ví dụ network `cms-lab_backend` và volume `cms-lab_db_data`. Bạn có thể kiểm tra biến thể theo tên project:

~~~bash
docker compose -p cms-preview config
~~~

`-p` chọn tên project cho invocation đó và có ưu tiên so với `name:` trong file Compose. Kết quả `config` sẽ thể hiện tên project mới cũng như các tên tài nguyên được suy ra tương ứng. Cách này hữu ích khi cùng một cấu hình cần chạy nhiều bản test độc lập.

Tuy nhiên nếu cả hai bản đều publish `127.0.0.1:8080`, chỉ một bản có thể chiếm cổng đó tại một thời điểm. **Tách tên project không tự giải quyết xung đột cổng host.** Cần điều chỉnh `WEB_PORT` cho từng instance. Tương tự, thay project name có thể khiến Compose tạo volume khác với volume project cũ; hãy đối chiếu tên volume thực tế khi điều tra dữ liệu tưởng như “biến mất”.

## 7. Cách đọc kết quả config theo từng thành phần

Bạn có thể dùng bảng sau khi review một ứng dụng Compose nhiều container:

| Thành phần trong mô hình | Những điểm cần đối chiếu với ý định |
|---|---|
| `name` | Có đang dùng đúng tên project cho dev/test, tránh chồng tài nguyên không mong muốn không? |
| `services` và `image` / `build` | Có đủ vai trò của stack, image/tag hoặc build context có đúng không? |
| `ports` | `host_ip`, `published` (host port), `target` (container port) đã đúng chưa? Có expose database ra host ngoài ý muốn không? |
| `networks` | Các service cần giao tiếp có cùng network không? Tên service nội bộ có được dùng đúng trong cấu hình ứng dụng không? |
| `volumes` | Đường dẫn container, loại mount và tên volume có đúng không? Đường dẫn bind trên host sau chuẩn hóa có bị lệch thư mục không? |
| `environment` và `env_file` | Giá trị nội suy đã đúng môi trường chưa? Biến nào thực sự được truyền vào container? |
| `secrets` | File secret được khai báo đúng đường dẫn, và chỉ service cần thiết mới tham chiếu tới secret? |
| `healthcheck` | Lệnh kiểm tra, timeout, retry và start period có phù hợp việc khởi tạo chậm không? |
| `depends_on` | Phụ thuộc có điều kiện `service_healthy` khi cần readiness hay chỉ `service_started`? |
| `profiles` | Những service tùy chọn có profile phù hợp, không vô tình được bật trong môi trường khác? |

Một số điều **không thể kiểm tra đủ bằng config**: image có tồn tại trên registry, port có rảnh không, path bind có quyền đọc/ghi phù hợp lúc chạy không, secret file chứa đúng mật khẩu hay không, volume có dữ liệu cũ hay database có thể hoàn tất khởi tạo. Đây là công việc của bước chạy và kiểm tra runtime.

## 8. Lỗi cấu hình thường gặp và cách chẩn đoán

### 8.1. Compose không tìm thấy file

Ví dụ lỗi dạng `no configuration file provided` hoặc báo không thể mở file `-f`. Hãy kiểm tra thư mục hiện tại và tên file đang được dùng:

~~~bash
docker compose -f ./compose.yaml config
~~~

Đường dẫn `-f` phải trỏ đúng file mong muốn. Nếu file Compose nằm ở thư mục khác, cần nhất quán nơi chạy lệnh và nơi giải quyết các đường dẫn liên quan.

### 8.2. Sai thụt lề, khóa hoặc kiểu dữ liệu YAML

Ví dụ không đúng cấu trúc:

~~~yaml
services:
  web:
    image: nginx:alpine
  ports:
    - "8080:80"
~~~

Ở đây `ports` bị đặt ngang mức `web` nên có thể bị hiểu như một tên service `ports` với kiểu dữ liệu không hợp lệ. Đúng phải là:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

YAML dùng khoảng trắng để thể hiện cấu trúc. Khi `config` báo lỗi cấu trúc, đọc vị trí báo lỗi, kiểm tra level của thuộc tính và chạy lại `docker compose config -q`.

### 8.3. Placeholder rỗng hoặc biến bất ngờ

Triệu chứng: Compose cảnh báo biến chưa đặt và dùng chuỗi rỗng, hoặc output hiển thị cổng/database khác với file `.env`.

Cách làm:

1. Kiểm tra cú pháp `${VAR}`, `${VAR:-default}` hoặc `${VAR:?message}`.
2. Kiểm tra biến đã export trong shell, file `.env` và mọi `--env-file` đang dùng.
3. Chạy `docker compose config` để quan sát giá trị cuối, hoặc `--no-interpolate` để xem biểu thức nguồn.
4. Nếu cần in `--environment`, chỉ thực hiện trong môi trường có quyền hạn thích hợp và **không chia sẻ biến nhạy cảm**.

### 8.4. Port mapping không như kỳ vọng

Triệu chứng: cấu hình gốc ghi 8080 nhưng output có cổng khác, hoặc gộp file dẫn đến nhiều mapping.

Cách làm: xem mục `services.web.ports` trong output sau khi đã truyền đủ `-f` và `--env-file`. Phân biệt `target: 80` (cổng trong container) với `published: "8080"` (cổng host), và kiểm tra `host_ip` để biết dịch vụ bị bind ra mọi interface hay chỉ loopback. Muốn khắc phục, sửa nguồn khai báo hoặc giá trị nội suy tương ứng rồi kiểm tra lại.

### 8.5. Đường dẫn bind mount hoặc secret sai

Triệu chứng: `config` hiện một đường dẫn host không như dự kiến; lúc `up` service có thể lỗi mount hoặc ứng dụng không đọc được file.

Cách làm: xác định file Compose gốc, thư mục cơ sở của đường dẫn tương đối, các tệp `-f` và biến đường dẫn nếu có. Quan sát phần đã chuẩn hóa. Sau đó xác minh file/permission tại host và log runtime khi container chạy. `config` **không chứng minh dữ liệu secret hợp lệ** và không thay thế kiểm tra quyền truy cập thực tế.

### 8.6. Cấu hình hợp lệ nhưng ứng dụng vẫn lỗi

Ví dụ `docker compose config -q` trả exit code 0 nhưng `docker compose up -d` lỗi `port is already allocated`, hoặc WordPress báo không kết nối MariaDB. Đây không phải mâu thuẫn: `config` đã xác nhận mô hình cấu hình, trong khi lỗi xuất hiện khi Docker thực thi hoặc ứng dụng hoạt động.

Quy trình sau bước config:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=100 db web
curl -i http://127.0.0.1:8080/
~~~

Nếu đã chọn `--env-file` hoặc `-f`, hãy dùng lại **chính những tùy chọn đó** khi chạy `up`, `ps` và `logs`. Với dịch vụ web phải chờ database, xem healthcheck và log init; `depends_on: condition: service_healthy` chỉ hỗ trợ đồng bộ lúc khởi tạo, không thay thế retry ở tầng ứng dụng khi database mất kết nối sau đó.

## 9. Bảo vệ thông tin nhạy cảm khi review config

Một số trường trong kết quả `config`, đặc biệt `environment`, `build.args` hoặc giá trị được nội suy, có thể chứa thông tin nhạy cảm **nếu bạn đặt secret trực tiếp vào chúng**. Lệnh `docker compose config --environment` còn có thể in môi trường nội suy.

Thực hành nên áp dụng:

- Không hardcode mật khẩu, token, khóa truy cập vào `compose.yaml` được commit.
- Với image hỗ trợ, dùng secret file và biến `*_FILE` chỉ đến `/run/secrets/...`; cách này giúp cấu hình tham chiếu đường dẫn thay vì in mật khẩu vào `environment`.
- Thêm đường dẫn file secret cục bộ vào `.gitignore` và quản lý việc phân phối, cấp quyền, luân chuyển secret theo môi trường thực tế.
- Trước khi lưu `docker compose config > effective.yaml`, đăng kết quả vào issue hoặc tải log CI lên hệ thống khác, kiểm tra xem đầu ra có chứa biến, đường dẫn hoặc tham số nhạy cảm không.
- Không hiểu Compose secret file trong môi trường local là một hệ thống vault mã hóa: file vẫn nằm trên host và cần bảo vệ bằng quyền truy cập phù hợp.

## 10. Thực hành: review mô hình trước khi chạy

### Bài A — Quan sát nội suy và chuẩn hóa

Với `compose.yaml` và `.env` ở phần 2:

~~~bash
docker compose config -q
docker compose config --services
docker compose config --volumes
docker compose config --format json
~~~

**Tiêu chí đạt:** Lệnh kiểm tra hợp lệ có exit code 0; danh sách service chứa `db` và `web`; volume logic chứa `db_data` và `web_data`; trong output JSON, `WORDPRESS_DB_NAME` và `MARIADB_DATABASE` dùng cùng giá trị `wordpress_dev`, port host được phân giải từ `WEB_PORT`.

### Bài B — Thay biến và đối chiếu kết quả

Tạo `.env.test` như phần 4 rồi chạy:

~~~bash
docker compose --env-file .env.test config
~~~

**Tiêu chí đạt:** Mô hình cho thấy cổng host `8081`, tên database `wordpress_test` và user `wp_test`. Giải thích vì sao cổng trong container vẫn là 80 và hostname nội bộ database vẫn là `db`.

### Bài C — Gộp file mà không làm mất cấu hình chính

Thêm file `compose.test.yaml` như phần 5:

~~~bash
docker compose --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  config
~~~

**Tiêu chí đạt:** `WORDPRESS_DEBUG: "1"` xuất hiện trong service web, `restart` thành `"no"`, các service vẫn giữ network, volume, secret và healthcheck. Đối chiếu với output khi không dùng file test để xác định chỗ bị thay đổi.

### Bài D — Phát hiện lỗi trước khi chạy

Tạm đổi expression cổng thành `${WEB_PORT:?Please set WEB_PORT}`; bảo đảm không có `WEB_PORT` trong shell và file biến đang sử dụng. Chạy `docker compose config -q` và quan sát lỗi. Sau đó khôi phục cấu hình hợp lệ rồi chạy lại.

**Tiêu chí đạt:** Người học phân biệt được lỗi **cấu hình bắt buộc chưa có biến** với lỗi **runtime** như cổng bị chiếm hoặc image không thể tải.

### Bài E — Xác minh bằng chạy thật (tùy chọn)

Sau khi `config` hợp lệ và secret file đã chuẩn bị đúng:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=80 db web
curl -i http://127.0.0.1:8080/
~~~

Màn hình cài đặt WordPress hoặc phản hồi HTTP từ web cùng trạng thái service phù hợp là bằng chứng runtime cần thiết. Lần đầu database có thể mất thời gian khởi tạo; dùng log và healthcheck để xác định khi nào sẵn sàng. Nếu thực hiện với `.env.test`, hãy truy cập cổng 8081 và dùng nhất quán tùy chọn CLI.

Dọn dẹp container/network bằng:

~~~bash
docker compose down
~~~

`down` mặc định không xóa named volume của project. Đừng dùng `docker compose down -v` nếu muốn giữ dữ liệu database hoặc WordPress để làm tiếp.

## Câu hỏi tự kiểm tra

1. Vì sao `docker compose config` có thể hiển thị port khác với giá trị mặc định viết trong `compose.yaml`?
2. `docker compose config -q` trả exit code 0 đã đủ để khẳng định database kết nối được, secret đọc được và HTTP trả `200` chưa? Vì sao?
3. `.env` dùng cho nội suy khác gì `services.web.env_file` và `services.web.environment`?
4. Nếu thêm một file `compose.test.yaml`, vì sao cần giữ nguyên thứ tự `-f` giữa bước `config` và `up`?
5. Khi `docker compose -p cms-preview config` thay tên project, những tên tài nguyên và giới hạn nào có thể thay đổi?
6. Có những thông tin nhạy cảm nào có thể vô tình lọt vào kết quả `config`, và nên xử lý ra sao trước khi đưa kết quả vào log CI?

**Ghi nhớ:** Dùng `docker compose config` để xem **Compose thực sự hiểu cấu hình gì** sau nội suy, gộp tệp và chuẩn hóa. Dùng `docker compose ps`, `logs`, `exec` cùng yêu cầu HTTP hoặc thao tác nghiệp vụ để kiểm tra **ứng dụng thực tế có chạy đúng hay không**. Hai lớp kiểm tra bổ sung cho nhau khi xây dựng stack Docker Compose có thể tái tạo.

