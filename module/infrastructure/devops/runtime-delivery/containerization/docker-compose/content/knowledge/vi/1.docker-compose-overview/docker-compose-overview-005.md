# Phân biệt chạy nhiều lệnh Docker `run` với quản lý một ứng dụng bằng Docker Compose

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao việc chạy được nhiều container bằng `docker run` chưa đồng nghĩa với việc đã quản lý được **một ứng dụng nhiều container**.
- Chuyển các cấu hình `--network`, `--mount`, `-e`, `-p`, `--health-*` của `docker run` sang khai báo `services`, `networks`, `volumes`, `environment`, `ports` và `healthcheck` trong Compose.
- Dùng `docker compose up`, `ps`, `logs`, `exec`, `down` để vận hành và xử lý sự cố cho toàn bộ stack.
- Phân biệt thứ tự khởi động với trạng thái sẵn sàng, dữ liệu bền vững với vòng đời container, và biến cấu hình với thông tin bí mật.

**Bối cảnh:** Một ứng dụng thường gồm nhiều thành phần: giao diện web, API, cơ sở dữ liệu, cache hoặc worker. Docker Engine vẫn là nơi chạy các container; Docker Compose là cách **khai báo và vận hành chúng như một dự án** trên Docker Engine đang được chọn, thường là một máy phục vụ phát triển và kiểm thử tích hợp. Compose không tự biến một Docker Engine thành hệ điều phối nhiều máy như Kubernetes.

## 1. Hai cách tiếp cận cùng một ứng dụng

Giả sử cần chạy một website WordPress dùng MariaDB:

- Container **web** chạy WordPress và lắng nghe cổng HTTP 80 trong container.
- Container **db** chạy MariaDB, lưu dữ liệu trong volume và chỉ trao đổi nội bộ với web.
- Web kết nối tới cơ sở dữ liệu qua tên DNS `db` trên mạng Docker.
- Mật khẩu cơ sở dữ liệu đến từ tệp secret cục bộ; dữ liệu database nằm ngoài lớp ghi tạm của container.

`docker run` thao tác với **từng container riêng lẻ**. Người vận hành tự tạo mạng, volume, container, truyền cấu hình, kiểm tra trạng thái và thu dọn tài nguyên theo đúng thứ tự.

`docker compose` thao tác với **một ứng dụng được mô tả bằng tệp YAML**. Compose đọc mô hình dịch vụ, tạo các tài nguyên cần thiết, đặt các container chung một project, hỗ trợ khởi động, theo dõi log và dừng stack bằng những lệnh nhất quán.

~~~mermaid
flowchart LR
    Browser["Trình duyệt trên máy phát triển"] -->|"localhost:8080"| Web["web: WordPress\ncổng container 80"]
    Web -->|"db:3306 · mạng backend"| DB["db: MariaDB"]
    DB --> Volume[("Volume db_data\nlưu dữ liệu")]
    Secrets["Tệp secret ở host"] -.-> Web
    Secrets -.-> DB
~~~

**Điểm cốt lõi:** Docker Compose **không thay thế container, image, network hay volume** của Docker. Nó mô tả mối quan hệ giữa các tài nguyên đó và giúp tái lập cách vận hành ứng dụng. Việc gõ lần lượt hai lệnh `docker run` không tự tạo ra khái niệm project, dependency hay cấu hình khai báo có thể review trong Git.

## 2. Cách thủ công: dùng nhiều lệnh `docker run`

Ví dụ dưới dùng **Bash** trên Linux/macOS hoặc môi trường shell tương thích (chẳng hạn WSL). Trên PowerShell, cú pháp xuống dòng, `$PWD` và dấu nháy khi dùng bind mount cần điều chỉnh. Yêu cầu: Docker Engine đang chạy và có thể kéo image.

### 2.1. Chuẩn bị hai tệp secret

Tạo thư mục `secrets/` trong thư mục bài thực hành. Tạo hai tệp `secrets/db_password.txt` và `secrets/db_root_password.txt`, mỗi tệp chứa **một mật khẩu mạnh, khác nhau**, không đưa lên Git. Có thể dùng lệnh dưới nếu máy có OpenSSL:

~~~bash
mkdir -p secrets
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

Thêm `secrets/` vào `.gitignore` của dự án. Đây là cách dùng tệp secret tại máy phát triển; không nên coi tệp trong thư mục dự án là một hệ thống quản lý bí mật tập trung. Không ghi mật khẩu trực tiếp vào lệnh chạy hoặc file YAML được commit.

### 2.2. Tạo network và volume trước

~~~bash
docker network create cms-backend
docker volume create cms-db-data
~~~

Mạng cho phép hai container tìm nhau bằng tên/alias nội bộ. Volume `cms-db-data` giữ thư mục dữ liệu ngay cả khi container `db` bị xóa và tạo lại.

### 2.3. Chạy database và tự cấu hình healthcheck

~~~bash
docker run -d \
  --name cms-db \
  --network cms-backend --network-alias db \
  --restart unless-stopped \
  --mount type=volume,src=cms-db-data,dst=/var/lib/mysql \
  --mount "type=bind,src=$PWD/secrets/db_password.txt,dst=/run/secrets/db_password,readonly" \
  --mount "type=bind,src=$PWD/secrets/db_root_password.txt,dst=/run/secrets/db_root_password,readonly" \
  -e MARIADB_DATABASE=wordpress \
  -e MARIADB_USER=wp \
  -e MARIADB_PASSWORD_FILE=/run/secrets/db_password \
  -e MARIADB_ROOT_PASSWORD_FILE=/run/secrets/db_root_password \
  --health-cmd="healthcheck.sh --connect --innodb_initialized" \
  --health-interval=10s --health-timeout=5s \
  --health-retries=10 --health-start-period=30s \
  mariadb:11.4
~~~

Trong ví dụ này **không publish cổng 3306 ra host**: WordPress chỉ cần truy cập MariaDB qua mạng Docker. `MARIADB_PASSWORD_FILE` và `MARIADB_ROOT_PASSWORD_FILE` là biến được image MariaDB hỗ trợ để đọc mật khẩu từ file, thay vì đặt giá trị mật khẩu trong biến môi trường.

Lệnh trên trả về sau khi container được tạo; database có thể **chưa sẵn sàng** trong lúc khởi tạo dữ liệu. Xem trạng thái:

~~~bash
docker inspect --format '{{.State.Health.Status}}' cms-db
docker logs --tail 50 cms-db
~~~

Đợi cho tới khi kết quả health là `healthy` trước khi chạy web. Nếu muốn tự động hóa quy trình thủ công, bạn phải tự viết thêm logic chờ, kiểm tra lỗi và retry.

### 2.4. Chạy WordPress và ghép mạng thủ công

~~~bash
docker run -d \
  --name cms-web \
  --network cms-backend \
  --restart unless-stopped \
  -p 127.0.0.1:8080:80 \
  --mount "type=bind,src=$PWD/secrets/db_password.txt,dst=/run/secrets/db_password,readonly" \
  -e WORDPRESS_DB_HOST=db:3306 \
  -e WORDPRESS_DB_USER=wp \
  -e WORDPRESS_DB_NAME=wordpress \
  -e WORDPRESS_DB_PASSWORD_FILE=/run/secrets/db_password \
  wordpress:php8.3-apache
~~~

Mở `http://localhost:8080` và hoàn tất màn hình cài đặt WordPress. Tên `db` ở `WORDPRESS_DB_HOST` hoạt động nhờ `--network-alias db` của container database. Nếu quên gắn cùng network hoặc dùng sai alias, web không thể phân giải tên database.

Để xem và thu dọn stack thủ công:

~~~bash
docker ps
docker logs --tail 50 cms-web
docker logs --tail 50 cms-db
docker rm -f cms-web cms-db
docker network rm cms-backend
~~~

Các lệnh xóa container và network **không xóa volume** `cms-db-data`. Chỉ dùng `docker volume rm cms-db-data` khi thật sự muốn xóa dữ liệu thực hành. Nếu đổi tên container, đổi cấu hình, hoặc thêm cache/worker, bạn phải sửa và chạy lại các bước tương ứng trong script hoặc trong tài liệu hướng dẫn.

## 3. Cách khai báo: một tệp `compose.yaml` cho cả stack

Đặt tệp `compose.yaml` cạnh thư mục `secrets/` đã tạo. Tệp sau diễn tả cùng hai container và cùng các quan hệ cần thiết:

~~~yaml
name: cms-lab

services:
  db:
    image: mariadb:11.4
    restart: unless-stopped
    environment:
      MARIADB_DATABASE: wordpress
      MARIADB_USER: wp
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
      WORDPRESS_DB_USER: wp
      WORDPRESS_DB_NAME: wordpress
      WORDPRESS_DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

**Cách đọc bản khai báo:**

- `services` mô tả hai vai trò: `web` và `db`. Compose tạo container theo project và service, không cần đặt `container_name` cố định.
- `networks.backend` tạo mạng riêng cho project. Trong mạng đó, hostname `db` được Compose ánh xạ tới dịch vụ database; không cần khai báo `--network-alias`.
- `volumes.db_data` tạo named volume do project quản lý và gắn vào `/var/lib/mysql`. Tên vật lý thường được thêm tiền tố project, ví dụ `cms-lab_db_data`.
- `secrets` khai báo nguồn tệp cục bộ và cấp quyền gắn vào đúng những service cần nó tại `/run/secrets/...`. Với Docker Compose chạy local, file vẫn được lưu trên host; Compose secret **không tự mã hóa hoặc tự luân chuyển mật khẩu**.
- `environment` chứa các giá trị cấu hình và **đường dẫn** đến secret, không chứa trực tiếp mật khẩu. Image sử dụng biến `*_FILE` để đọc tệp.
- `healthcheck` yêu cầu Docker kiểm tra trạng thái MariaDB; `depends_on.db.condition: service_healthy` khiến Compose chờ healthcheck của `db` thành công rồi mới khởi động `web` trong quá trình `up`.
- `ports` chỉ publish WordPress tới loopback của host. `WEB_PORT` là cấu hình có thể thay đổi khi chạy Compose.

Bạn có thể tạo tệp `.env` như sau:

~~~dotenv
WEB_PORT=8080
~~~

Compose đọc `.env` để **thay thế biến trong YAML**; biểu thức `${WEB_PORT:-8080}` dùng giá trị mặc định `8080` khi chưa được cung cấp. Đừng nhầm `.env` phục vụ nội suy Compose với `env_file:` dùng để truyền biến vào môi trường của container. Chúng có chức năng khác nhau; các biến đã nội suy trong YAML cũng **không mặc nhiên** được truyền vào container nếu không được tham chiếu trong `environment` hoặc `env_file`.

### 3.1. Vận hành cả ứng dụng bằng Compose

Chạy các lệnh từ thư mục chứa `compose.yaml`:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs -f --tail=50
~~~

`docker compose config` giúp kiểm tra việc parse, nội suy biến và cấu trúc cấu hình trước khi chạy. `up -d` tạo network, volume và các container cần thiết, sau đó trả về terminal; `ps` cho biết trạng thái dịch vụ. Dừng lệnh theo dõi log bằng `Ctrl+C` không dừng container.

Một số tác vụ thường dùng:

| Mục đích | Lệnh |
|---|---|
| Xem log riêng WordPress | `docker compose logs -f web` |
| Xem log database | `docker compose logs --tail=100 db` |
| Mở shell trong container web đang chạy | `docker compose exec web sh` |
| Kiểm tra trạng thái container theo project | `docker compose ps -a` |
| Tạo lại service theo cấu hình mới khi cần | `docker compose up -d` |
| Dừng và xóa container/network của project | `docker compose down` |
| Dừng và **xóa cả named volume của project** | `docker compose down -v` |

Lệnh `down` mặc định giữ named volume, nên dữ liệu database có thể được dùng lại ở lần `up` tiếp theo. `down -v` xóa volume do Compose khai báo và dữ liệu trong đó: chỉ thực hiện với stack thử nghiệm mà bạn chấp nhận xóa dữ liệu.

Nếu muốn chạy nhiều bản độc lập cùng cấu hình, có thể thay project name bằng `docker compose -p cms-test up -d`. Lưu ý hai project cùng publish `127.0.0.1:8080` sẽ **đụng cổng**; hãy cấp `WEB_PORT` khác nhau cho mỗi bản.

### 3.2. Compose có thực sự bảo đảm mọi dependency đã sẵn sàng?

Có ba khái niệm khác nhau:

1. **Container đã được tạo:** Docker biết container tồn tại.
2. **Container đang chạy:** Tiến trình chính đã chạy, nhưng ứng dụng có thể chưa tiếp nhận kết nối.
3. **Service đủ khỏe:** Healthcheck cụ thể trả về thành công theo tiêu chí được cấu hình.

`depends_on` dạng ngắn, ví dụ `depends_on: [db]`, chủ yếu điều khiển thứ tự start/stop; **không tự chờ database sẵn sàng xử lý truy vấn**. Dạng dài dùng `condition: service_healthy` kết hợp healthcheck mới chờ trạng thái healthy lúc khởi tạo. Ngay cả vậy, sự cố database xảy ra **sau** lúc stack đã lên vẫn có thể làm web lỗi. Ứng dụng nên có timeout, retry và xử lý mất kết nối hợp lý; Compose không thay thế cơ chế phục hồi ở tầng ứng dụng.

## 4. Bảng đối chiếu trực tiếp

| Với nhiều lệnh `docker run` | Trong `compose.yaml` | Điểm khác biệt khi vận hành |
|---|---|---|
| Một lệnh `docker run` cho mỗi container | Một mục trong `services` cho mỗi vai trò | Cùng tệp mô tả các thành phần của cả ứng dụng |
| `docker network create` và `--network` | `networks` và gán mạng cho service | Compose tạo mạng theo project và cung cấp DNS theo tên service |
| `docker volume create` và `--mount` | `volumes` và mục `volumes` trong service | Named volume có vòng đời tách khỏi container |
| `-p 127.0.0.1:8080:80` | `ports: ["127.0.0.1:8080:80"]` | Cùng cơ chế port mapping của Docker Engine |
| `-e NAME=value`, `--env-file` | `environment`, `env_file` | Dễ review cấu hình của nhiều service cùng lúc |
| Tự bind mount tệp mật khẩu | `secrets` và danh sách secret theo service | Tập trung khai báo service nào được gắn tệp nào |
| `--health-cmd` và các `--health-*` | `healthcheck` | Có thể kết hợp với `depends_on: condition: service_healthy` |
| Tự kiểm tra thứ tự và readiness | `depends_on` cùng healthcheck | Có khai báo phụ thuộc khi khởi tạo, vẫn cần retry trong app |
| Lệnh `docker logs`, `docker exec` cho từng tên container | `docker compose logs`, `exec` theo tên service | Một giao diện vận hành xuyên suốt project |
| Tự xóa đúng container, network, volume | `docker compose down` / `down -v` | Thao tác vòng đời nhất quán theo project |

**Lưu ý về cấu hình có thể tái tạo:** Bản YAML giúp mọi thành viên dùng cùng cấu trúc. Tuy nhiên tag image có thể được cập nhật, dữ liệu trong volume thay đổi, file secret do mỗi máy tự cung cấp và những port đang chiếm vẫn khác nhau. Với môi trường cần tính bất biến cao, nên kiểm soát phiên bản và cân nhắc pin image theo digest; không hiểu `up -d` là bảo đảm mọi máy luôn có byte-for-byte cùng trạng thái dữ liệu.

## 5. Bài thực hành: kiểm tra sự khác biệt

**Bài A — Thay đổi cổng và khởi tạo lại.** Trong `.env` đặt `WEB_PORT=8081`, chạy `docker compose config` để xem mapping đã nội suy, rồi `docker compose up -d`. Truy cập `http://localhost:8081`. Với cách `docker run`, port của container đã tạo không thể tự đổi bằng một biến trong tệp khai báo; cần tạo lại container web với `-p` mới.

**Bài B — Kiểm tra dữ liệu có bền vững hay không.** Sau khi cài WordPress, chạy `docker compose down` rồi `docker compose up -d` và truy cập lại. Database đã khởi tạo vẫn nằm ở named volume. Hãy đối chiếu `docker volume ls` trước và sau; đừng chạy `down -v` nếu muốn giữ bài thực hành.

**Bài C — Quan sát phụ thuộc.** Khi mới bắt đầu với volume trống, chạy `docker compose up -d` và xem `docker compose ps`, `docker compose logs db`. Quan sát trạng thái health của MariaDB và thời điểm web được khởi động. Sau đó thử `docker compose stop db` và truy cập WordPress: healthcheck/`depends_on` khi `up` không có nghĩa web tự đảm bảo xử lý mọi lần mất database.

**Bài D — Mở rộng ý tưởng.** Nếu ứng dụng có thêm Redis và worker, hãy xác định tên service, network nào cần tham gia, volume có thực sự cần hay không, biến cấu hình và điều kiện health phù hợp. Với `docker run`, số lệnh, trình tự và quy trình dọn dẹp tăng theo số thành phần; với Compose, các thành phần mới có thể được thể hiện trong cùng một mô hình.

### Tình huống lỗi thường gặp

| Triệu chứng | Kiểm tra / hướng xử lý |
|---|---|
| Web báo không kết nối database | Xem `docker compose ps` và `logs db web`; kiểm tra `WORDPRESS_DB_HOST=db:3306`, cả hai cùng `backend` và mật khẩu từ secret |
| `db` chạy nhưng web không khởi động | Kiểm tra healthcheck bằng `docker compose ps` và `docker inspect`; đọc log init MariaDB, quyền truy cập file secret và dữ liệu volume cũ |
| Báo cổng 8080 đã được dùng | Sửa `WEB_PORT` hoặc giải phóng cổng; chạy lại `docker compose up -d` |
| Thay mật khẩu trong file mà DB cũ vẫn dùng mật khẩu trước | Các biến khởi tạo MariaDB thường áp dụng khi thư mục dữ liệu còn trống; phải đổi mật khẩu **trong database** theo quy trình riêng, không xóa volume để chữa lỗi trên dữ liệu cần giữ |
| Thay `compose.yaml` nhưng container chưa nhận cấu hình | Chạy `docker compose config`, rồi `docker compose up -d` để Compose đối chiếu/tạo lại khi cần; `docker compose restart` chỉ khởi động lại container hiện hữu |
| File secret không tồn tại hoặc không đọc được | Kiểm tra đường dẫn tương đối với thư mục Compose, tồn tại của file và quyền đọc; không đưa nội dung secret vào log/chat |
| Dữ liệu biến mất sau khi dọn dẹp | Kiểm tra có từng chạy `down -v` hoặc thay project name (tạo volume mang tên project khác) hay không |

## 6. Khi nào chọn cách nào?

**Dùng `docker run`** khi cần thử nhanh một image, chạy lệnh một lần, kiểm tra một container độc lập hoặc học rõ từng đối tượng Docker. Các lệnh thủ công vẫn hợp lệ và có thể được viết thành script; vấn đề là script phải tự xử lý quan hệ, kiểm tra lỗi và vòng đời cho cả stack.

**Dùng Docker Compose** khi một ứng dụng có nhiều service cần giao tiếp, nhóm cần chia sẻ cách dựng môi trường phát triển, hoặc pipeline kiểm thử tích hợp cần khởi động và dọn dẹp stack lặp lại. Compose đặc biệt hữu ích khi service, network, volume, biến môi trường, secret và healthcheck phải được quản lý nhất quán. Dù vậy, việc deploy nhiều node, rolling upgrade quy mô lớn và scheduling trên cụm máy cần những cơ chế điều phối khác.

### Tự kiểm tra hiểu bài

1. Nếu cả hai container đều có trạng thái `running` nhưng website lỗi kết nối DB, thiếu bước kiểm tra nào? Vì sao `depends_on` dạng ngắn chưa đủ?
2. Vì sao chạy `docker compose down` không nhất thiết làm mất dữ liệu MariaDB, còn `down -v` có thể làm mất?
3. Nếu thêm một worker kết nối database, đâu là các cấu hình cần bổ sung vào Compose? Với `docker run`, những lệnh và kiểm tra nào phải làm thêm?
4. Vì sao password nên nằm trong secret file và không nên ghi thẳng vào `compose.yaml` hoặc câu lệnh CLI được lưu trong lịch sử shell?
5. Compose giúp tái tạo những phần nào của stack, và những yếu tố nào vẫn khác nhau giữa các máy?

**Kết luận thực hành:** Nhiều lệnh `docker run` đủ để **chạy** một tập hợp container; tệp Compose giúp đội ngũ **mô tả, dựng lại, kiểm tra và vận hành** chúng như một ứng dụng. Hiểu rõ image, network, volume và healthcheck ở lớp Docker giúp bạn đọc Compose đúng và xử lý sự cố hiệu quả hơn.

