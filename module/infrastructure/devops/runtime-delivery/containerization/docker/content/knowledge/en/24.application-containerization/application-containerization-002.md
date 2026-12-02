# Đưa cấu hình ra ngoài image và ghi nhật ký ra stdout/stderr

Một nhóm đóng gói Java API thành image `company/api:1.4.0`. Khi triển khai staging, họ sửa Dockerfile để đặt địa chỉ database staging, build một image mới. Khi đưa lên production, họ lại sửa Dockerfile để chèn địa chỉ database production và mật khẩu, rồi build lần nữa. Mỗi môi trường có **một image khác nhau**, khó đối chiếu artifact đã kiểm thử; mật khẩu có nguy cơ đi vào layer/metadata. Trong khi đó, ứng dụng ghi lỗi vào `/app/logs/error.log` bên trong container: khi container bị tạo lại, người vận hành không thể xem lịch sử lỗi bằng `docker logs` và có thể mất file nếu không có cơ chế lưu trữ phù hợp.

Hai thay đổi kiến trúc giải quyết phần lớn vấn đề:

1. **Image chỉ chứa ứng dụng và những giá trị mặc định không nhạy cảm.** Cấu hình thay đổi theo môi trường được cấp **lúc tạo container** qua biến môi trường, file mount, Compose configs hoặc secrets phù hợp.
2. **Ứng dụng phát nhật ký ra luồng chuẩn của tiến trình:** thông tin hoạt động thường qua **stdout**; lỗi và thông tin nghiêm trọng có thể qua **stderr**. Docker Engine thu thập các luồng này bằng logging driver, từ đó người vận hành có thể xem bằng `docker logs`/`docker compose logs` hoặc chuyển tiếp vào hạ tầng log tập trung.

Bài thuộc chương **Container hóa ứng dụng** của module Docker về Docker Engine, image, container, volume, mạng, Dockerfile, BuildKit, Compose, vận hành và bảo mật chuỗi cung ứng. Trọng tâm là **tách cấu hình khỏi image** và **ghi nhật ký theo mô hình container**, không nhầm cấu hình với dữ liệu bền vững hay bản thân hệ thống lưu trữ log.

**Sau bài học**, bạn cần biết thiết kế đường đi của configuration, lựa chọn đúng giữa env/file/secrets, phân biệt `.env` với `env_file`, viết Dockerfile không hard-code môi trường và không ghi secret, cấu hình ứng dụng log ra stdout/stderr, kiểm tra logging driver/rotation, xử lý thay đổi cấu hình khi deploy và điều tra trường hợp không thấy log hoặc log bị mất khi recreate.

## 1. Nguyên tắc kiến trúc: một image, nhiều môi trường

### 1.1. Image là artifact được xây dựng, config là input lúc chạy

Một image Docker nên có thể được kiểm thử ở CI, lưu trong registry bằng version/digest, sau đó **triển khai cùng artifact** vào development, staging và production, miễn là các môi trường tương thích về kiến trúc CPU/OS và dependency.

~~~mermaid
flowchart TD
    SRC["Source + Dockerfile + lockfiles"] --> BUILDKIT["BuildKit: build/test/scan"]
    BUILDKIT --> REG["Registry: image tag/digest cố định"]
    REG --> DEV["Container development"]
    REG --> STAGE["Container staging"]
    REG --> PROD["Container production"]
    DEV_CFG["Dev config và secret riêng"] --> DEV
    STG_CFG["Staging config và secret riêng"] --> STAGE
    PRD_CFG["Production config và secret riêng"] --> PROD
    DEV --> LOG["stdout/stderr → Docker logging driver"]
    STAGE --> LOG
    PROD --> LOG
~~~

Điều thay đổi theo môi trường là **input runtime**, không phải nội dung binary trong image:

| Thành phần | Nên ở đâu? | Vì sao? |
|---|---|---|
| Source đã biên dịch, thư viện, runtime | Image | Cho phép phát hành và kiểm thử artifact nhất quán |
| Port lắng nghe bên trong, khi không phụ thuộc môi trường | Có thể có default không nhạy cảm trong image | Giảm cấu hình lặp; runtime vẫn có quyền override nếu app hỗ trợ |
| URL database, endpoint API, feature flag theo môi trường | Environment/file cấu hình bên ngoài image | Thay theo nơi triển khai mà không build lại |
| Password, API key, private key | Secret store/Compose secrets hoặc cơ chế cấp phát bí mật được bảo vệ | Hạn chế lưu credential trong image và metadata |
| Upload, database, trạng thái bền vững | Volume/storage service thích hợp | Recreate container không làm mất dữ liệu cần giữ |
| Log hoạt động và lỗi | stdout/stderr, được logging driver thu thập và chuyển tới backend | Quan sát được qua Docker và hệ thống log tập trung |
| Lớp cache build/package manager | BuildKit cache hoặc cơ chế cache có kiểm soát | Giúp build nhanh, không phải nơi cấp runtime secret |

### 1.2. Điều gì xảy ra nếu nhúng cấu hình môi trường vào image?

Ví dụ **không nên dùng**:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/api.jar /app/api.jar
ENV DB_HOST=database.production.internal
ENV DB_PASSWORD=example-password-do-not-use
CMD ["java", "-jar", "/app/api.jar"]
~~~

Hệ quả:

- Image đã phụ thuộc production, khó test chính xác artifact đó trên staging.
- Giá trị `DB_PASSWORD` có thể hiển thị qua image metadata, container environment và các công cụ inspect.
- Đổi password/URL bắt buộc chỉnh cấu hình build hoặc image, làm pipeline phức tạp.
- Một image bị sao chép sang registry hoặc máy khác có thể mang dữ liệu nhạy cảm không cần thiết.
- Việc gỡ một dòng secret ở Dockerfile về sau **không đảm bảo xóa dấu vết** khỏi image cũ, build history, cache, registry hoặc log; cần kiểm tra và rotate credential nếu đã lộ.

Dùng image có thông số vận hành được cấp lúc chạy:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 build/libs/api.jar /app/api.jar
USER 10001:10001
EXPOSE 8080
CMD ["java", "-jar", "/app/api.jar"]
~~~

Các đường dẫn JAR chỉ là ví dụ; project dùng Maven/Gradle có thể có output khác và nhiều ứng dụng cần multi-stage build. Ở runtime, cung cấp `DB_HOST` và bí mật bằng hệ thống triển khai, không nhét giá trị production vào image.

### 1.3. Tính bất biến không đồng nghĩa không được cấu hình

“Immutable image” nghĩa là không nên sửa thủ công nội dung image/container để chuẩn bị từng môi trường. **Container vẫn có cấu hình runtime**, chẳng hạn:

- Biến môi trường.
- File mount chỉ đọc.
- Command/arguments khi khởi động.
- Secret file.
- Service discovery/DNS và network.
- Tài nguyên cgroup, healthcheck và chính sách logging do Engine/Compose cấp.

Một image có thể chạy bằng nhiều cấu hình khác nhau. Muốn có tính lặp lại, cần quản lý cả **image digest và cấu hình triển khai** (không chỉ tag image).

## 2. Chọn cơ chế cấu hình: env, file, config hay secret?

### 2.1. Bảng quyết định

| Nhu cầu | Cơ chế phù hợp | Điểm cần lưu ý |
|---|---|---|
| `APP_ENV=staging`, `LOG_LEVEL=INFO`, tính năng bật/tắt | Biến môi trường | Dễ cấu hình nhưng có thể lộ qua inspect/process/debug log |
| Thông số nhiều trường/đa dòng, cấu trúc JSON/YAML | File bind mount chỉ đọc hoặc Compose config | App phải đọc file đúng đường dẫn; kiểm tra permission/format |
| Config không nhạy cảm dùng chung nhiều service | Compose `configs` nếu backend hỗ trợ | File mount, không tự hot-reload ứng dụng |
| Password/key/certificate nhạy cảm | Compose `secrets`, secret manager, cơ chế cấp phát an toàn | App phải hiểu cách đọc file; bảo vệ source/rotation |
| Upload, database, queue state | Named volume/storage bền vững | Đây là **dữ liệu**, không phải config hay log |
| Tham số chỉ cần khi compile/build | `ARG` **không nhạy cảm**, BuildKit secret mount nếu cần credential | Không đưa build secret vào layer/`ENV` |

Một cấu hình cụ thể có thể cần **nhiều cơ chế**: biến môi trường chọn chế độ/đường dẫn, file mount chứa cấu hình có cấu trúc và secret file chứa credential.

### 2.2. Phân biệt cấu hình, secret và trạng thái

- **Configuration:** ảnh hưởng hành vi ứng dụng, có thể thay giữa môi trường; ví dụ `APP_MODE=production`, danh sách endpoint và log level.
- **Secret:** thông tin có thể cho phép truy cập trái phép nếu lộ; ví dụ token, password, private key. Secret là **một loại input cấu hình cần bảo vệ đặc biệt**, không chỉ “một biến environment khác”.
- **State/data:** thông tin được ứng dụng tạo/sửa theo thời gian; ví dụ record PostgreSQL, file upload, message queue offset. Không coi dữ liệu cần lưu bền vững là một file cấu hình được COPY vào image.
- **Log:** chuỗi sự kiện để quan sát và điều tra; log có thể chứa dữ liệu nhạy cảm nếu thiết kế sai, nên cũng cần chính sách truy cập/lưu giữ.

Không đổ tất cả dữ liệu vào một bind mount `/app`. Điều này có thể che binary trong image, khó quản lý quyền và làm nhòe ranh giới giữa immutable artifact và runtime state.

## 3. Đưa cấu hình ra runtime bằng `docker run -e`

### 3.1. Cấp biến môi trường không nhạy cảm

~~~bash
docker run --rm \
  -e APP_ENV=staging \
  -e LOG_LEVEL=INFO \
  alpine:3.21 \
  sh -c 'printf "app=%s level=%s\n" "$APP_ENV" "$LOG_LEVEL"'
~~~

Output kỳ vọng:

~~~text
app=staging level=INFO
~~~

Docker chuyển các key/value này vào môi trường của tiến trình container tại **thời điểm tạo container**. App phải tự đọc biến bằng API của ngôn ngữ/framework, ví dụ `System.getenv("APP_ENV")` (Java), `process.env.APP_ENV` (Node.js), hoặc `os.getenv("APP_ENV")` (Python).

**Không phải mọi sửa đổi biến trên host sau đó đều tự đi vào container đang chạy.** Restart cùng container vẫn sử dụng cấu hình đã ghi nhận khi tạo.

### 3.2. Cấp nhiều biến qua `--env-file` của `docker run`

File `runtime.env` chỉ dùng giá trị demo:

~~~dotenv
APP_ENV=staging
LOG_LEVEL=DEBUG
WELCOME_MESSAGE=hello-from-env-file
~~~

Chạy:

~~~bash
docker run --rm --env-file ./runtime.env \
  alpine:3.21 \
  sh -c 'printf "app=%s\n" "$APP_ENV"'
~~~

Lưu ý cú pháp/dotenv parsing có thể khác giữa `docker run --env-file` và **Docker Compose CLI interpolation**. Không mặc định Docker CLI hiểu tất cả biểu thức `${VAR}`, multi-file merge hay quote giống Compose.

### 3.3. Vì sao không nên dùng env cho bí mật có độ nhạy cao?

Env tiện lợi nhưng không phải kênh bảo mật tuyệt đối:

- Người có quyền phù hợp trên Docker host có thể xem cấu hình container, ví dụ `docker inspect ... .Config.Env`.
- Ứng dụng có thể vô tình in toàn bộ environment vào log hoặc crash report.
- Biến có thể được kế thừa bởi child process.
- Một số công cụ giám sát/troubleshooting có thể thu thập env nếu cấu hình không thận trọng.
- Credential có thể xuất hiện trong CI logs, shell history hoặc file .env sao lưu.

Đừng đưa password production trong ví dụ `docker run -e PASSWORD=...` trên terminal dùng chung, vì lệnh có thể đi vào history hoặc bị quan sát. Khi ứng dụng hỗ trợ file secret, ưu tiên cơ chế secrets được quản lý phù hợp.

## 4. Docker Compose: hai giai đoạn biến môi trường dễ nhầm nhất

Docker Compose sử dụng cả **nguồn biến nội suy Compose model** và **nguồn biến thực sự của container**. Hai nhóm này không giống nhau.

### 4.1. `.env` và `docker compose --env-file`: nội suy Compose model

Ví dụ file `.env`:

~~~dotenv
IMAGE_TAG=1.3.0
HOST_PORT=18082
~~~

Trong `compose.yaml`:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-dev}"
    ports:
      - "127.0.0.1:${HOST_PORT:-18082}:8080"
~~~

Compose nội suy `IMAGE_TAG` và `HOST_PORT` để **chọn image và host port**. Nhưng hai biến **không tự được truyền xuống process trong container** nếu không khai báo qua `environment` hoặc `env_file` của service.

Cần hiểu độ ưu tiên: shell environment thường **cao hơn** `.env` và các nguồn file nội suy. Một biến `IMAGE_TAG=latest` vô tình còn trong shell/CI có thể khiến Compose dùng artifact khác. Kiểm tra bằng:

~~~bash
docker compose config
docker compose config --environment
~~~

**Cảnh báo:** hai lệnh có thể hiển thị giá trị cấu hình/secret được nội suy. Không in chúng nguyên vẹn ra log công khai.

### 4.2. `env_file` trong service: môi trường container

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.3.0
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: WARN
~~~

Nếu `runtime.env` có `LOG_LEVEL=DEBUG`, giá trị literal `environment.LOG_LEVEL=WARN` **ghi đè** giá trị từ `env_file`. Trong Compose, một key được định nghĩa ở `environment` có ưu tiên hơn `env_file` ngay cả khi rỗng hoặc unresolved theo các quy tắc áp dụng.

Với nhiều `env_file`, file sau có thể ghi đè key từ file trước. Dockerfile `ENV` chỉ là default thấp hơn các nguồn runtime tương ứng.

### 4.3. File env của service có phải secret store không?

**Không.** `env_file` giúp tổ chức các biến runtime, nhưng key/value vẫn trở thành environment của container. Nên dùng cho thông số không nhạy cảm hoặc khi tổ chức đã chấp nhận rủi ro và có kiểm soát phù hợp; với credential quan trọng, dùng secrets hay secret manager.

### 4.4. Biến bắt buộc phải có giá trị

Ví dụ:

~~~yaml
environment:
  APP_ENV: "${APP_ENV:?APP_ENV must be set and non-empty}"
~~~

Cú pháp `:?` yêu cầu biến **được đặt và không rỗng** trước khi Compose tạo model. Điều này giúp fail-fast khi CI thiếu biến deployment. Nó không kiểm tra ý nghĩa nghiệp vụ; app vẫn phải validate đầu vào (URL, port, log level, enum, vùng network...).

Không dùng default kiểu `${APP_ENV:-development}` cho production nếu việc thiếu biến có thể chuyển ứng dụng vào chế độ không an toàn.

## 5. Cấu hình file bên ngoài image bằng bind mount chỉ đọc

Các ứng dụng Java/Spring, Nginx, ứng dụng đọc JSON/YAML hoặc certificate thường cần file thay vì chuỗi env.

### 5.1. Gắn một file config vào container

Giả sử trên host Docker Engine đã có file `/srv/api/config/application.yml`. Dùng:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/api/config/application.yml,target=/run/config/application.yml,readonly \
  -e APP_CONFIG_FILE=/run/config/application.yml \
  alpine:3.21 \
  sh -c 'test -f "$APP_CONFIG_FILE" && echo "config-file-present"'
~~~

Đây là **ví dụ cú pháp**, không phải lệnh bảo đảm chạy trên mọi host: file `/srv/api/config/application.yml` phải tồn tại trên **host của Docker Engine**, có đúng loại regular file và quyền đọc phù hợp. Không cần copy file cấu hình này vào image.

`--mount type=bind` thông thường **báo lỗi nếu source path không tồn tại**, trong khi dạng `-v /host/missing:/container/path` có thể tạo **thư mục host** mới ở source thiếu và gây lỗi file-vs-directory. Với file bắt buộc, ưu tiên fail-fast và kiểm tra loại/tồn tại nội dung trước triển khai.

### 5.2. `readonly` là kiểm soát ghi, không phải mã hóa hay quyền bí mật tuyệt đối

Gắn readonly giúp app không ghi vào file qua mount, nhưng:

- File source vẫn tồn tại/được quản lý trên host; host permissions, backup và phân quyền vẫn cần đúng.
- Process có quyền đọc vẫn **có thể đọc nội dung**, nên readonly không thay thế bảo vệ secret.
- Một container có quyền/namespace đặc biệt hoặc cấu hình host không phù hợp có thể gây rủi ro khác; không dùng `--privileged` hoặc mount Docker socket cho app chỉ đọc config.
- Trên Docker Desktop, host path được chia sẻ vào Linux VM/WSL theo backend và quyền chia sẻ file có thể tạo khác biệt.
- Với remote Docker Engine, source path thuộc **remote host**, không tự được upload từ máy gọi CLI.

### 5.3. File config và cập nhật tại runtime

Đổi nội dung file trên host **không đồng nghĩa app tự reload cấu hình**:

1. **App chỉ đọc file lúc startup:** phải restart process/container hoặc dùng cơ chế reload của app để đọc lại.
2. **App xem lại file mỗi request:** có thể thấy nội dung mới (nếu filesystem/mount cung cấp bản mới), nhưng cần tránh cấu hình nửa chừng.
3. **App watch file:** phải hỗ trợ cơ chế change notification/reload phù hợp, test trên Docker Desktop/Linux; không mặc định filesystem event xuyên host ↔ VM luôn giống native.
4. **Bind mount trực tiếp một file:** nếu host thay file bằng thao tác **atomic rename/replacement**, container có thể vẫn nhìn inode/file cũ của mount, thay vì nội dung mới. Với nhu cầu hot reload, cân nhắc mount **cả thư mục** và app re-open path, hoặc recreate container theo quy trình.

Một lựa chọn chắc chắn cho thay đổi lớn là **cấp config phiên bản mới, recreate có kiểm soát và xác nhận health**. Đừng giả định chỉ cần sửa file host là mọi instance đã dùng cấu hình mới.

### 5.4. Tách thư mục và quyền

Nên mount ở đường dẫn riêng như `/run/config` hoặc `/etc/myapp`, không mount chồng lên toàn bộ `/app` khiến binary/library trong image bị che.

Với user không phải root trong container, file host/config cần có quyền đọc phù hợp cho UID/GID thực. Không giải quyết `Permission denied` bằng `chmod -R 777` hoặc cấp root mặc định cho ứng dụng.

## 6. Compose `configs` và `secrets`: hai mục đích khác nhau

### 6.1. `configs` dành cho dữ liệu cấu hình

Ví dụ một service cần file cấu hình **không nhạy cảm**:

~~~yaml
services:
  api:
    image: example/api:1.3.0
    configs:
      - source: api_settings
        target: /run/config/settings.yaml

configs:
  api_settings:
    file: ./config/settings.yaml
~~~

Compose cấp nội dung config dưới dạng file cho service, theo backend và phiên bản hỗ trợ. Ứng dụng phải đọc đúng target. Khái niệm `configs` giúp khai báo rõ **đây là runtime configuration**, không phải file đã COPY vào image.

Với local Docker Compose, config có nguồn là file có thể được triển khai qua bind-mount-like mechanism; các thuộc tính `uid`/`gid`/`mode` có giới hạn hỗ trợ tùy nguồn/backend. Không tự coi Compose configs là hệ thống quản lý secret hay tự động hot-reload.

### 6.2. `secrets` dành cho bí mật cần bảo vệ

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.3.0
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

App phải **hỗ trợ đọc nội dung từ file** tại `/run/secrets/db_password`; Docker không tự giải nghĩa `DB_PASSWORD_FILE` cho mọi framework. Với Docker Compose local, nguồn secret từ file vẫn được lưu ở host theo phương thức file-based; cần bảo vệ quyền file và backup. Đừng mặc định nó có cùng cơ chế lưu trữ mã hóa như một secret manager chuyên dụng.

**Không cam kết secret không bao giờ lộ**: ứng dụng có thể vô tình in nội dung file secret vào log, diagnostic endpoint hoặc exception. Cần nguyên tắc least privilege, hạn chế truy cập Docker API, mã hóa/lưu trữ thích hợp và rotation.

### 6.3. Có nên nhúng config file vào image để “tiện dùng”?

Có thể có **default config không nhạy cảm** đi cùng image, nhưng config production phải có thể override và không làm image phụ thuộc riêng một môi trường. Nếu default ảnh hưởng bảo mật (debug, cho phép guest, tin mọi TLS certificate), phải bảo đảm production **không rơi về default không an toàn** khi runtime config thiếu.

Một cách kiểm soát tốt là yêu cầu app **fail-fast** với biến/file production bắt buộc; thông báo lỗi rõ nhưng không in secret.

## 7. Vì sao stdout/stderr là điểm thu thập log tự nhiên của container?

### 7.1. File log bên trong container có thể gây rủi ro

Nếu app chỉ ghi vào `/app/logs/app.log` trong writable layer:

- `docker logs` không mặc nhiên đọc file tùy ý trong filesystem.
- Khi Compose recreate container, writable layer cũ có thể bị xóa cùng instance, làm mất những file chưa chuyển đi.
- Khó kết hợp log từ nhiều replica hoặc nhiều node.
- File có thể tăng vô hạn, làm đầy storage/image filesystem của Docker.
- Người vận hành phải biết đường dẫn bên trong container, quyền đọc và chính sách rotation riêng.

**Không phải file logging luôn sai:** có hệ thống legacy, audit log, thư viện bắt buộc ghi file hoặc agent cần tail file. Nhưng khi thiết kế ứng dụng container mới, **ưu tiên stream**; nếu bắt buộc dùng file, phải có mount bền vững, rotation, quyền, shipper và chính sách lưu giữ độc lập.

### 7.2. Docker thu thập stdout/stderr như thế nào?

~~~mermaid
flowchart LR
    APP["Process ứng dụng<br/>PID 1 + process con"] --> STDOUT["File descriptor 1<br/>stdout"]
    APP --> STDERR["File descriptor 2<br/>stderr"]
    STDOUT --> DOCKER["Docker Engine<br/>logging driver"]
    STDERR --> DOCKER
    DOCKER --> CLI["docker logs / compose logs<br/>khi driver hỗ trợ"]
    DOCKER --> STORE["Local log storage<br/>hoặc logging backend"]
    STORE --> AGG["Collector / alert / retention<br/>tùy kiến trúc"]
~~~

Mô hình Docker tiêu chuẩn kết nối output stream của tiến trình container đến logging driver của daemon. Với image không chạy daemon hóa bên trong, tiến trình chính giữ stdout/stderr mở, giúp log có thể quan sát qua Docker.

**Chạy container ở chế độ detached `-d` không phải tắt logging.** Container chạy nền vẫn có stdout/stderr và Docker có thể thu thập. `docker logs`/`docker compose logs` giúp người vận hành đọc lại khi backend hỗ trợ.

### 7.3. Phân vai stdout và stderr

| Luồng | Đề xuất dùng | Lưu ý |
|---|---|---|
| **stdout** (fd 1) | Sự kiện bình thường: startup, request đã xử lý, thay đổi trạng thái không nhạy cảm | Có thể có nhiều level INFO/DEBUG; log phải có level rõ trong record |
| **stderr** (fd 2) | Lỗi, warning nghiêm trọng, stack trace khi cần | Không mặc định mọi dòng stderr đều là lỗi nghiêm trọng; nhiều runtime/framework ghi diagnostic vào stderr |
| **Log backend** | Lưu giữ, lọc, phân tích, cảnh báo xuyên nhiều container/host | Cần retention, access control, sampling, bảo vệ PII/secret |

Docker **không quyết định level INFO/ERROR** chỉ dựa trên stream ở mọi logging backend. Nên ghi field `level` rõ ràng (đặc biệt khi dùng structured logs), đồng thời dùng stderr phù hợp.

### 7.4. Không để ứng dụng tự daemonize/fork mù quáng

Ứng dụng container nên chạy ở foreground. Không dùng `service start`, `nohup ... &` rồi thoát PID 1, hoặc chạy Java server dưới một supervisor không forward signal/log nếu không thực sự cần.

Ví dụ Dockerfile đúng hướng:

~~~dockerfile
CMD ["java", "-jar", "/app/api.jar"]
~~~

Ví dụ nên tránh nếu không hiểu rõ signal/output:

~~~dockerfile
CMD java -jar /app/api.jar > /app/logs/api.log 2>&1 &
~~~

Dạng sau có thể làm process nền tách khỏi PID 1 và chuyển log khỏi stdout/stderr. Docker quản lý vòng đời container theo process chính; nếu PID 1 kết thúc, container có thể dừng dù process con từng được khởi động.

## 8. Các kiểu ghi log phổ biến trong ứng dụng

### 8.1. Python

~~~python
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stdout,
    format="%(asctime)s %(levelname)s %(message)s",
)

logging.info("app_started port=%d", 8080)
logging.error("request_failed status=%d", 500)
~~~

Đoạn trên đưa cả log vào stdout theo cấu hình một handler. Nếu muốn **lỗi ra stderr**, cần handler riêng hoặc dùng `print(..., file=sys.stderr, flush=True)`. Không nên dựa vào mặc định `logging.basicConfig` rồi tuyên bố mọi INFO ở stdout: handler `StreamHandler` mặc định dùng stderr nếu không chỉ định stream.

Đối với Python chạy container, nên dùng `python -u` hoặc `PYTHONUNBUFFERED=1` để hạn chế hiện tượng output stdout bị buffer khi không gắn terminal.

### 8.2. Node.js

~~~javascript
console.log("app_started port=8080");
console.error("request_failed status=500");
~~~

Thông thường `console.log` ghi stdout, `console.error` ghi stderr. Với service thực, dùng structured logger, request ID, redaction và định dạng một JSON object mỗi dòng để backend dễ parse.

### 8.3. Java / Spring Boot

Với Java service, dùng console appender của hệ thống logging (Logback/Log4j2/JUL phù hợp) thay vì chỉ cấu hình `RollingFileAppender` trỏ vào đường dẫn trong writable layer.

Ví dụ khái niệm cho Logback:

~~~xml
<configuration>
    <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.out</target>
        <encoder>
            <pattern>%d{ISO8601} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDOUT"/>
    </root>
</configuration>
~~~

Đây là cấu hình **in log ra console**. Nếu muốn ERROR đi riêng stderr, có thể cấu hình ConsoleAppender `System.err` cùng filter level phù hợp, tránh **ghi trùng** mỗi sự kiện vào cả hai stream.

Java application cần log framework configuration đúng classpath/version. Không hard-code password, API token hay payload nhạy cảm trong pattern hoặc statement logging.

### 8.4. Nginx và ứng dụng legacy

Một số server truyền thống ghi file `access.log` và `error.log` theo cấu hình. Image Nginx chính thức thường thiết kế để log được chuyển vào stdout/stderr, ví dụ qua đường dẫn đặc biệt `/dev/stdout` và `/dev/stderr` khi phù hợp.

Cú pháp cấu hình Nginx minh họa:

~~~nginx
access_log /dev/stdout;
error_log  /dev/stderr warn;
~~~

Không mặc định mọi image, user runtime và filesystem đều cho phép cùng đường dẫn đặc biệt. Với service khác, ưu tiên tùy chọn console logging chính thức của ứng dụng; nếu phải redirect file, kiểm tra symlink/FD, quyền và cơ chế rotate.

## 9. Docker logging driver: nơi stream được lưu và xem

### 9.1. Docker CLI đọc log như thế nào?

~~~bash
docker logs CONTAINER_NAME
docker logs --tail 100 CONTAINER_NAME
docker logs --follow --tail 20 CONTAINER_NAME
docker logs --since 10m --timestamps CONTAINER_NAME
~~~

`docker logs` đọc lịch sử log **đã được Docker thu thập** của container theo khả năng của logging driver. `--follow` tiếp tục nhận bản ghi mới cho tới khi bạn dừng bằng Ctrl+C. `--timestamps` thêm timestamp của Docker khi hiển thị, không thay thế timestamp do app tự ghi trong structured log.

Với Compose project:

~~~bash
docker compose logs api
docker compose logs --tail 50 --follow api
docker compose logs --since 10m --timestamps api
~~~

Compose giúp lọc theo service và thường thêm tên service/container vào dòng log. Khi service có nhiều replica, đây là cách dễ xem log nhóm; với hệ thống lớn, cần backend tập trung để tìm theo request ID/trace ID xuyên node.

### 9.2. Logging driver không phải một thư mục tùy ý trong container

Docker Engine hỗ trợ các logging driver như `json-file`, `local`, `journald` hoặc driver gửi log tới các backend từ xa tùy nền tảng. Không nên kết luận rằng **mọi cấu hình** đều lưu được lịch sử với `docker logs` như nhau; tính năng đọc lại phụ thuộc driver và cơ chế cache/dual logging được hỗ trợ.

Xem driver mặc định mà Engine báo:

~~~bash
docker info --format 'default-logging-driver={{.LoggingDriver}}'
~~~

Xem cấu hình của một container:

~~~bash
docker inspect CONTAINER_NAME \
  --format 'driver={{.HostConfig.LogConfig.Type}} opts={{json .HostConfig.LogConfig.Config}}'
~~~

Thay placeholder bằng container có thật. Một container có thể dùng driver/config khác với mặc định hiện tại do Compose hoặc tùy chọn `docker run --log-driver`, và thay mặc định daemon **không tự sửa cấu hình logging của container đã tạo**.

### 9.3. `json-file` và `local`

- **`json-file`** thường ghi từng log record vào file JSON do Docker quản lý. Nếu không cấu hình rotation, dữ liệu có thể tăng rất lớn. Không chỉnh sửa trực tiếp file log nội bộ trong Docker data root.
- **`local`** là logging driver định hướng dùng storage hiệu quả và hỗ trợ cơ chế rotation. Docker khuyến nghị nó cho nhiều trường hợp cần lưu log local; phải kiểm tra cấu hình/phiên bản cụ thể.
- **`journald`** phù hợp khi host có systemd journal và quy trình thu thập tương ứng.
- **Driver gửi log ra remote backend** cần quan tâm network, auth/TLS, backpressure, chế độ delivery và chính sách đọc lại qua CLI. Không mặc định mạng mất kết nối thì log vẫn được giữ vĩnh viễn.

Đường lưu trữ của Docker Desktop thường nằm trong Linux VM/WSL, không phải thư mục dễ nhìn thấy như một file log thông thường của Windows/macOS. Dùng Docker CLI/UI và công cụ quản trị được hỗ trợ, thay vì sửa file hệ thống Docker trực tiếp.

## 10. Giới hạn dung lượng log và thời gian lưu giữ

### 10.1. Ví dụ cấu hình rotation ở cấp container

Compose cho phép đặt logging driver và một số tùy chọn:

~~~yaml
services:
  api:
    image: example/api:1.3.0
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

Ý nghĩa theo khả năng driver:

- `max-size`: giới hạn kích thước mỗi log file/segment trước khi rotation.
- `max-file`: số lượng file/segment được giữ theo chính sách rotation.
- `10m` và `3` là **giá trị minh họa**, không phải preset chuẩn cho mọi service.
- Phạm vi là **log local do driver của container quản lý**, không đồng nghĩa toàn bộ hệ thống log tập trung giữ đúng 30 MB hay trong một khoảng ngày cố định.

Tùy driver, ý nghĩa/giới hạn thông số khác nhau; không copy `max-size/max-file` sang mọi driver rồi coi có hiệu lực.

### 10.2. Khác biệt “kích thước” và “retention”

Dùng rotation theo size giúp hạn chế mức disk usage trong một phạm vi, nhưng **không bảo đảm lưu đủ 7 ngày**. Một service ghi quá nhiều có thể xoay hết log của một ngày trong vài phút. Muốn retention theo thời gian, tìm kiếm nhiều node và audit, cần log backend có chính sách lưu trữ phù hợp.

### 10.3. Tại sao log không còn sau recreate?

Khi Compose recreate, container ID thay đổi; container cũ có thể bị xóa cùng metadata và log local tương ứng. `docker logs <old-container>` không đọc được khi container object đã bị xóa. Đó là một lý do cần **log aggregation bên ngoài lifecycle container** nếu cần điều tra sự cố lịch sử.

Cũng không nên ghi log duy nhất vào named volume để “khỏi mất” mà bỏ qua rotation/collector: volume có thể đầy hoặc gây khó khi tìm theo replica, timestamp và request ID.

### 10.4. Bài học cho vận hành

- Cấu hình rotation ở đúng driver.
- Giám sát dung lượng Docker data root và ổ host/VM.
- Gửi log quan trọng tới hệ thống tập trung theo chính sách truy cập/retention.
- Đặt alert cho log volume tăng bất thường; tránh DEBUG quá nhiều trong production.
- Đừng dùng `docker system prune -a --volumes` như cách “xử lý log đầy” khi chưa xác định volume/image nào chứa dữ liệu cần giữ.
- Khi cần giữ bằng chứng sự cố, thu log/trace trước khi xóa container.

## 11. Structured logging: hữu ích hơn chuỗi tự do

Một dòng JSON cho mỗi sự kiện giúp hệ thống log parse và lọc tốt hơn so với các chuỗi tùy ý.

~~~json
{"time":"2026-11-30T10:00:00Z","level":"INFO","service":"api","version":"1.3.0","event":"http_request","request_id":"a1b2c3","path":"/healthz","status":200,"duration_ms":3}
~~~

Bản ghi trên là ví dụ **hình thức**, không phải metric thực tế từ một dịch vụ đang chạy.

### 11.1. Những trường hữu ích

| Trường | Ý nghĩa | Điều cần tránh |
|---|---|---|
| `time`/`timestamp` | Thời điểm sự kiện, nên thống nhất UTC/ISO 8601 | Dùng nhiều timezone không ghi offset |
| `level` | DEBUG, INFO, WARN, ERROR | Coi mọi dòng stderr đều chắc chắn ERROR |
| `service`, `version` | Xác định ứng dụng/artifact | Phụ thuộc mỗi container name động |
| `event` | Loại sự kiện ngắn, ổn định | Log thông báo tự do không thể lọc |
| `request_id`/`trace_id` | Ghép sự kiện cùng request xuyên service | Tạo dữ liệu cá nhân không cần thiết trong ID |
| `status`/`duration_ms` | Trạng thái và độ trễ | Ghi request body/raw token |
| `dependency`/`error_code` | Phân loại lỗi | In credential, DB URL chứa password hoặc stack trace nhạy cảm |

### 11.2. Một event nên là một record

Với JSON Lines, mỗi sự kiện nên được in trong **một dòng** rồi newline; Docker logging driver dễ phân tách theo record. Stack trace nhiều dòng có thể được đóng gói vào một field string có escaping, hoặc dựa vào parsing/multiline handling của hệ thống log tập trung.

Không ghi 50.000 event DEBUG mỗi giây nếu không có lý do: log quá nhiều có thể tăng CPU/I/O, network egress, chi phí lưu trữ và làm mất những tín hiệu quan trọng khác do rotation.

### 11.3. PII, token và dữ liệu nghiệp vụ

Không log:

- `Authorization`/cookie/session token.
- Password, private key, database connection string chứa credential.
- Số định danh cá nhân, thông tin tài chính hoặc payload người dùng không cần thiết.
- Toàn bộ biến môi trường hoặc cấu hình đã merge từ nhiều file.
- Query string có token bí mật.

Nếu cần diagnostic context, dùng redaction và allowlist field. URL path `/login` có thể hữu ích, nhưng query `?token=...` không nên in nguyên văn. Với lỗi, cân nhắc stack trace/exception message có thể chứa giá trị nhạy cảm; bảo vệ kênh log và thời gian lưu giữ.

## 12. Lab đầy đủ — Một image, cấu hình runtime và log stdout/stderr

Lab sử dụng **Python thư viện chuẩn**, không có dependency ngoài và không cần database. Ta build **một image** có HTTP server, đưa `APP_ENV` và `LOG_LEVEL` từ `runtime.env`; đưa thông điệp mặc định từ file JSON **mount chỉ đọc**; rồi quan sát stdout (INFO) và stderr (ERROR) bằng Docker CLI/Compose.

**Yêu cầu:** Docker Engine chạy Linux containers, Docker Compose plugin, có thể pull `python:3.12-slim` lần đầu; môi trường Bash/WSL/macOS hoặc PowerShell khi chạy lệnh Docker; một thư mục lab mới. Không chạy trên Docker context remote/production nếu không được phép. Các giá trị demo không chứa secret.

### 12.1. Cấu trúc

~~~text
config-logs-lab/
├── app.py
├── Dockerfile
├── compose.yaml
├── runtime.env
├── .dockerignore
└── config/
    └── app.json
~~~

Tên thư mục chỉ để tổ chức lab. Các lệnh bên dưới chạy từ **thư mục có `compose.yaml`**; tránh dùng tên image/service trùng với dự án khác trên cùng Engine.

### 12.2. File `app.py` — HTTP server có cấu hình và structured logging

~~~python
import json
import os
import signal
import sys
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

APP_ENV = os.getenv("APP_ENV", "development")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
PORT = int(os.getenv("PORT", "8080"))
SETTINGS_FILE = os.getenv("APP_SETTINGS_FILE")

settings = {}
if SETTINGS_FILE:
    with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
        settings = json.load(file)
    if not isinstance(settings, dict):
        raise ValueError("configuration must be a JSON object")

WELCOME_MESSAGE = os.getenv(
    "WELCOME_MESSAGE",
    settings.get("welcome_message", "hello-default"),
)
levels = {"DEBUG": 10, "INFO": 20, "WARN": 30, "ERROR": 40}
min_level = levels.get(LOG_LEVEL, 20)


def log(level, event, **details):
    if levels[level] < min_level:
        return
    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "event": event,
        "app_env": APP_ENV,
        **details,
    }
    stream = sys.stderr if level in ("WARN", "ERROR") else sys.stdout
    print(json.dumps(record, ensure_ascii=False), file=stream, flush=True)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        request_id = uuid.uuid4().hex[:12]

        if path == "/healthz":
            status = 200
            payload = {"status": "ok"}
        elif path == "/":
            status = 200
            payload = {"message": WELCOME_MESSAGE, "environment": APP_ENV}
        elif path == "/fail":
            status = 500
            payload = {"error": "simulated_failure"}
            log("ERROR", "simulated_failure", request_id=request_id)
        else:
            status = 404
            payload = {"error": "not_found"}

        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

        # Chỉ log path, không log query string hoặc request body.
        log("INFO", "http_request", path=path, status=status,
            request_id=request_id)

    def log_message(self, format, *args):
        # Bỏ logging mặc định của HTTPServer lên stderr để tránh trùng.
        pass


server = HTTPServer(("0.0.0.0", PORT), Handler)
stop_event = threading.Event()


def on_stop(signal_number, _frame):
    log("INFO", "shutdown_requested", signal=signal_number)
    stop_event.set()


signal.signal(signal.SIGTERM, on_stop)
signal.signal(signal.SIGINT, on_stop)

worker = threading.Thread(target=server.serve_forever, daemon=True)
worker.start()
log("INFO", "startup", port=PORT, settings_file=SETTINGS_FILE)

stop_event.wait()
server.shutdown()
server.server_close()
worker.join()
log("INFO", "shutdown_complete")
~~~

**Giải thích thiết kế:**

- `APP_ENV`, `LOG_LEVEL`, `PORT` và `WELCOME_MESSAGE` là runtime env; mặc định không nhạy cảm.
- `APP_SETTINGS_FILE` trỏ đến file cấu hình **bên ngoài image**. File JSON được đọc **một lần khi tiến trình khởi động**.
- `WELCOME_MESSAGE` nếu được cấp qua env sẽ **ưu tiên** hơn `welcome_message` từ JSON, theo quy tắc **do ứng dụng tự đặt** — không phải quy tắc tự động của Docker.
- `log(...)` ghi một JSON object mỗi dòng và `flush=True`, chọn stdout cho INFO/DEBUG và stderr cho WARN/ERROR.
- Endpoint `/fail` cố tình trả HTTP 500 và ghi một sự kiện ERROR, để kiểm tra luồng stderr; không tạo lỗi dữ liệu thật.
- `urlsplit(self.path).path` tránh đưa query string vào log, giảm rủi ro lộ token trên URL.
- Signal handler đặt event; `server.shutdown()` được gọi từ **thread khác với thread chạy `serve_forever()`**, tránh deadlock. Ví dụ dùng HTTPServer đơn giản một request tại một thời điểm, không phải web framework production.
- Đây là **ứng dụng lab**, chưa có authentication, TLS, concurrency/scaling thực tế, tracing hay secret backend.

Nếu file cấu hình bắt buộc thiếu hoặc JSON sai, app sẽ fail-fast trước khi start HTTP server và Python có thể in traceback ra stderr. Trong hệ thống thực, nên log lỗi cấu hình với mã lỗi rõ ràng **nhưng không in nội dung secret**.

### 12.3. Dockerfile — không chứa config production

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080
STOPSIGNAL SIGTERM
CMD ["python", "/app/app.py"]
~~~

Đặc điểm:

- `PYTHONUNBUFFERED=1` là default runtime không nhạy cảm, giúp log hiển thị sớm.
- `COPY` chỉ đưa **mã ứng dụng** vào image. Không COPY `runtime.env` hay `config/app.json`.
- `USER 10001:10001` chạy non-root, cổng 8080 không cần quyền bind cổng privileged.
- `CMD` dùng exec form để Python nhận stop signal trực tiếp khi là process chính.
- Không lưu token, password hoặc môi trường production trong layer/metadata.

### 12.4. `.dockerignore` — loại cấu hình khỏi build context

~~~text
.git/
.env
*.env
config/
__pycache__/
*.pyc
*.log
secrets/
~~~

`.dockerignore` giảm các file không cần thiết gửi vào build context và tránh copy nhầm dữ liệu nhạy cảm khi Dockerfile được mở rộng. Nó **không tự là cơ chế bảo mật duy nhất**: người build vẫn phải kiểm tra Dockerfile, build args, secret mounts và quyền registry.

### 12.5. File `runtime.env` và JSON config

`runtime.env`:

~~~dotenv
APP_ENV=staging
LOG_LEVEL=INFO
PORT=8080
~~~

`config/app.json`:

~~~json
{
  "welcome_message": "hello-from-external-config"
}
~~~

Không có password/token thật trong hai file. Lab cố ý đặt thông điệp trong JSON file ngoài image để chứng minh cùng image có thể nhận **file cấu hình khác** mà không rebuild.

### 12.6. `compose.yaml` — cấp env, readonly config và logging driver

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: config-logs-lab:1.0
    init: true
    ports:
      - "127.0.0.1:18082:8080"
    env_file:
      - ./runtime.env
    environment:
      APP_SETTINGS_FILE: /run/config/app.json
    volumes:
      - type: bind
        source: ./config/app.json
        target: /run/config/app.json
        read_only: true
        bind:
          create_host_path: false
    stop_grace_period: 15s
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

Các điểm quan trọng:

- `env_file` cung cấp `APP_ENV`, `LOG_LEVEL`, `PORT` vào **container**.
- `environment.APP_SETTINGS_FILE` chỉ định nơi app đọc config JSON đã mount.
- `volumes.type=bind` với `read_only: true` gắn đúng một file host có thật; `bind.create_host_path: false` yêu cầu không tự tạo source khi thiếu trên phiên bản Compose hỗ trợ.
- `ports` chỉ mở web demo trên **IPv4 loopback host**, không định công khai Internet.
- `logging.driver: local` và rotation minh họa cách giới hạn dung lượng local logs.
- `init: true` thêm init tối thiểu để forward signal/reap child theo cơ chế Compose/Docker; Python vẫn có handler SIGTERM riêng.
- Không có named volume vì bài tập không cần lưu dữ liệu ứng dụng.

### 12.7. Build và chạy

Trong thư mục `config-logs-lab`:

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d api
docker compose ps
docker compose logs --tail 30 api
~~~

Sau đó thử trên Bash/macOS/WSL:

~~~bash
curl -i http://127.0.0.1:18082/healthz
curl -i http://127.0.0.1:18082/
curl -i http://127.0.0.1:18082/fail
~~~

Trên Windows PowerShell, có thể dùng `curl.exe` để tránh alias khác nhau. Request `/fail` **được thiết kế trả HTTP 500**; đó là test log error, không phải sự cố của lab.

Kỳ vọng:

~~~text
GET /healthz  → HTTP 200, {"status":"ok"}
GET /         → HTTP 200, {"message":"hello-from-external-config","environment":"staging"}
GET /fail     → HTTP 500, {"error":"simulated_failure"}
~~~

Nội dung trên là mô tả kết quả, không phải raw output chính xác của `curl -i`.

### 12.8. Xem stdout/stderr qua Docker

~~~bash
docker compose logs --tail 50 api
docker compose logs --follow --tail 20 api
~~~

Trong terminal khác gọi lại `/` và `/fail`. Bạn sẽ thấy các event JSON:

~~~json
{"time":"2026-11-30T10:00:00+00:00","level":"INFO","event":"http_request","app_env":"staging","path":"/","status":200,"request_id":"example123"}
{"time":"2026-11-30T10:00:01+00:00","level":"ERROR","event":"simulated_failure","app_env":"staging","request_id":"example456"}
~~~

Đây là **sample rút gọn**; thực tế timestamp/request ID thay đổi, Compose có thể thêm prefix, và event ERROR sẽ có thêm record INFO cho request HTTP 500 nếu mức log cho phép.

Để xác định chính xác logging driver của container:

~~~bash
docker compose ps -q api
docker inspect CONTAINER_ID \
  --format 'driver={{.HostConfig.LogConfig.Type}} config={{json .HostConfig.LogConfig.Config}}'
~~~

Thay `CONTAINER_ID` bằng ID in bởi lệnh `docker compose ps -q api`. Dự kiến driver của lab là `local` và các tùy chọn rotation đã cấu hình. Docker stdout/stderr không yêu cầu ứng dụng tự tạo `/app/logs/*.log`.

## 13. Lab biến thể A — Cùng image, đổi runtime env không build lại

Mục đích là chứng minh **đổi cấu hình không cần sửa image**, nhưng container thường phải **được recreate** để nhận environment mới.

### 13.1. Sửa `runtime.env`

Đổi:

~~~dotenv
APP_ENV=production-like
LOG_LEVEL=DEBUG
PORT=8080
WELCOME_MESSAGE=hello-from-env-override
~~~

Đây chỉ là nhãn mô phỏng production; không có credential hoặc điều kiện production thật.

Chạy:

~~~bash
docker compose config
docker compose restart api
curl -fsS http://127.0.0.1:18082/
~~~

**Điểm cần quan sát:** `docker compose restart` sử dụng container hiện tại với environment đã được chốt khi tạo. Vì vậy app sau restart có thể vẫn thấy `APP_ENV=staging` và thông điệp từ JSON, dù file env đã đổi.

Nếu bạn chỉ sửa `runtime.env` rồi gọi `restart`, không được mặc định env mới được áp dụng. Đây là khác biệt giữa **file nguồn của Compose** và **biến môi trường trong container object**.

### 13.2. Áp dụng qua recreate, không build

~~~bash
docker compose up -d --no-build api
docker compose ps
curl -fsS http://127.0.0.1:18082/
docker compose logs --tail 30 api
~~~

Trong Compose hiện đại, nếu giá trị environment của service đã resolve thay đổi, `up` có thể recreate để áp dụng. Dự kiến:

~~~json
{"message":"hello-from-env-override","environment":"production-like"}
~~~

Image `config-logs-lab:1.0` **không đổi** vì không sửa app.py hoặc Dockerfile và dùng `--no-build`; container ID có thể đổi vì service config/env khác.

Nếu không thấy thay đổi, kiểm tra:

- File `runtime.env` đã lưu đúng chỗ chưa?
- Compose đang dùng đúng project/context chưa?
- Có `environment` hoặc biến shell ghi đè key không?
- `docker compose config` cho thấy giá trị gì (tránh in secret)?
- Có `--no-recreate` đang áp dụng không?
- Container có thực sự được recreate không?

### 13.3. Trở lại cơ chế ưu tiên file JSON

Nếu xóa dòng `WELCOME_MESSAGE` khỏi `runtime.env` rồi chạy `docker compose up -d --no-build api` để áp dụng, app lại dùng `welcome_message` từ file JSON. **Đó là quy tắc ưu tiên do code app định nghĩa**, không phải Docker tự quyết định “file luôn thấp hơn env” ở mọi ứng dụng.

## 14. Lab biến thể B — Sửa file config mount và cách app reload

### 14.1. Sửa JSON bên ngoài image

Trong `config/app.json`, đổi thành:

~~~json
{
  "welcome_message": "hello-from-config-v2"
}
~~~

Đảm bảo `WELCOME_MESSAGE` đã được gỡ khỏi `runtime.env` ở mục 13.3, vì nếu env còn tồn tại thì code sẽ tiếp tục dùng env override.

Lúc này, app lab **đọc JSON một lần lúc startup**, nên request HTTP tới instance đang chạy có thể vẫn trả thông điệp cũ. Compose cũng không nhất thiết recreate chỉ vì **nội dung file bind mount** đổi.

### 14.2. Dùng restart để app đọc lại file

~~~bash
docker compose restart api
curl -fsS http://127.0.0.1:18082/
~~~

Khi restart, process Python mới đọc file JSON ở path đã mount. Nếu file hiện tại thực sự nhìn thấy trong container, kết quả sẽ là:

~~~json
{"message":"hello-from-config-v2","environment":"production-like"}
~~~

**Vì sao khác với env_file?** Environment đã được Docker ghi nhận trong container lúc tạo; thay file env source trên host **không sửa environment của container đã có**. Trong khi đó, file bind mount **nằm ngoài image/container writable layer** và process có thể đọc nội dung của nó khi khởi động lại.

### 14.3. Lưu ý file-level bind mount và atomic replace

Nếu editor/automation cập nhật `config/app.json` bằng cách ghi một file mới rồi **đổi tên thay thế (atomic rename)**, một file bind mount trực tiếp có thể vẫn tham chiếu inode cũ. Khi đó ngay cả restart cùng container vẫn có thể đọc nội dung cũ.

Để giảm rủi ro với hot reload, cân nhắc:

- Mount **cả thư mục** `./config:/run/config:ro` rồi app mở lại path trong thư mục.
- Cập nhật file theo cơ chế phù hợp, kiểm tra atomicity và reader behavior.
- Hoặc recreate container với mount mới khi cần bảo đảm thay đổi được áp dụng.

Không tuyên bố mọi file mount đều live-update giống nhau trên Linux, Docker Desktop VM/WSL, remote Engine và các filesystem.

### 14.4. Cấu hình không hợp lệ phải fail-fast

Thử trong **bản lab riêng** (không production) sửa file JSON thành chuỗi sai cú pháp rồi restart. App sẽ thất bại lúc `json.load`, có thể in traceback ra stderr và container dừng. Kiểm tra:

~~~bash
docker compose ps -a
docker compose logs --tail 50 api
~~~

Sau khi xem lỗi, khôi phục JSON hợp lệ rồi `docker compose up -d api`. Điều này cho thấy **có logs stderr** giúp nhận diện lỗi config sớm; nhưng không nên in nội dung secret trong exception.

## 15. Lab biến thể C — Lỗi và debug logs không được làm lộ secret

### 15.1. Phân biệt log level

Code lab chỉ hiển thị sự kiện có level không thấp hơn `LOG_LEVEL`; hiện tại sự kiện startup/request là INFO, error mô phỏng là ERROR.

- `LOG_LEVEL=INFO`: in INFO, WARN, ERROR.
- `LOG_LEVEL=WARN`: không in INFO trong logger của app, vẫn in ERROR.
- `LOG_LEVEL=DEBUG`: cho phép DEBUG nếu code có sự kiện DEBUG.
- Nếu set level không được hỗ trợ, app lab fallback INFO; hệ thống production nên **validate và fail-fast** với giá trị lạ để tránh lỗi cấu hình âm thầm.

Không dùng “chuyển DEBUG rồi in toàn bộ headers/body/config” như cách chẩn đoán mặc định. Nếu hệ thống cần debug, nên chọn log field allowlist và redaction.

### 15.2. Error event ở stderr có thể vẫn xuất hiện qua `docker logs`

Vì Docker logging driver thường thu thập **cả stdout và stderr**, một lệnh `docker compose logs api` có thể hiển thị cùng lúc startup INFO và simulated failure ERROR. Nó không nhất thiết phân biệt bằng màu hay level field ở mọi driver.

Nếu bạn cần chia routing/alert theo stream, hãy kiểm tra format của logging backend để biết có trường stream metadata hay không. Dòng JSON của app đã có trường `level`, thuận tiện cho lọc phân tích.

### 15.3. Thêm request ID để truy vấn

App tạo `request_id` mới cho mỗi request demo. Trong microservice thật, request ID/trace ID nên **được propagate** từ ingress/tracing context theo chuẩn đã chọn, không tạo rời rạc tại mọi service nếu mục tiêu là liên kết chuỗi sự kiện.

Log cần phục vụ chẩn đoán nhưng không nên chứa URL query/body nhạy cảm. Nếu đã lộ token qua logs, không chỉ xóa log local: phải thực hiện rotate credential và xử lý bản sao ở log backend, backup, alert/export theo policy.

## 16. Thay logging driver/config cần recreate phù hợp

Sửa `logging.driver` hoặc `logging.options` trong Compose là thay đổi **cấu hình tạo container**, không phải một lệnh yêu cầu ứng dụng tự đổi log sink.

Ví dụ chuyển từ:

~~~yaml
logging:
  driver: local
  options:
    max-size: "10m"
    max-file: "3"
~~~

sang cấu hình logging khác phải được áp dụng qua Compose `up` để tạo container theo cấu hình mới khi cần. Không mặc định `docker compose restart` là đủ để đổi driver đã gắn với container cũ.

### 16.1. Log driver có thể bị policy ở daemon/host chi phối

- Docker daemon có logging driver mặc định và tùy chọn mặc định.
- Compose service có thể override theo policy hỗ trợ của Engine.
- Docker Desktop thường chạy Engine trong Linux VM/WSL; quyền/config có thể bị tổ chức quản lý.
- Một số remote logging drivers không bảo đảm `docker logs` đọc lại được mọi sự kiện, hoặc phụ thuộc cache.
- Khi logging backend không sẵn sàng, cần hiểu chiến lược blocking/non-blocking, drop, buffering và ảnh hưởng đến ứng dụng theo driver.

**Tránh sửa file `daemon.json` trên máy production trong bài lab.** Việc thay logging driver ở daemon có thể yêu cầu restart và ảnh hưởng nhiều container; chỉ người vận hành được phân quyền nên thực hiện theo kế hoạch.

### 16.2. Đo hiệu quả logging trên host

Trên Docker Engine có thể xem:

~~~bash
docker info --format 'default={{.LoggingDriver}}'
docker compose ps
docker compose logs --tail 20 api
docker system df
~~~

Không dùng `docker system df` như một công cụ duy nhất để tính dung lượng mọi log driver: có logging backend lưu ở ngoài Engine và các báo cáo storage có phạm vi khác. Kết hợp số liệu host filesystem, Docker data root và backend log tập trung.

## 17. Ứng dụng Java: mô hình runtime config và console logs

Một case thường gặp trong dự án Java:

- Build CI tạo file `api.jar` một lần bằng Maven/Gradle.
- Dockerfile đóng gói JAR trong JRE image và chạy bằng exec-form.
- Compose cấp `SPRING_PROFILES_ACTIVE`, URL database không nhạy cảm và secrets qua cơ chế phù hợp.
- Spring/Logback cấu hình ConsoleAppender hoặc mặc định console logging.
- Khi image được deploy lên staging và production, **digest image không đổi**, còn runtime inputs khác.
- Logging driver của Docker thu thập stdout/stderr, shipper đẩy log vào backend tập trung.

### 17.1. Dockerfile mẫu runtime Java

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --chown=10001:10001 build/libs/api.jar /app/api.jar

USER 10001:10001
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=70.0"

EXPOSE 8080
STOPSIGNAL SIGTERM
CMD ["java", "-jar", "/app/api.jar"]
~~~

Giải thích:

- `JAVA_TOOL_OPTIONS` là default **không chứa bí mật**, cần được đánh giá theo cgroup memory limit/heap/native memory của dịch vụ.
- Không cấu hình URL database hoặc password trong Dockerfile.
- Signal SIGTERM giúp JVM/framework có cơ hội chạy shutdown hooks; application phải thật sự hỗ trợ graceful shutdown.
- Dùng runtime image được cập nhật và pin version/digest theo policy supply chain.

### 17.2. Compose cấp cấu hình Java API

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.3.0
    environment:
      SPRING_PROFILES_ACTIVE: "${APP_PROFILE:?APP_PROFILE is required}"
      SERVER_PORT: "8080"
      DB_HOST: database
    secrets:
      - db_password
    networks:
      - backend
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
    stop_grace_period: 30s

secrets:
  db_password:
    file: ./secrets/db_password.txt

networks:
  backend:
~~~

Đây là **sơ đồ Compose để minh họa**, chưa đủ cho ứng dụng Java cụ thể: app cần cấu hình datasource thực tế, cách đọc secret và service `database` có thật nếu dùng tên DNS như trên. Không mặc định mọi framework Spring Boot tự hiểu `DB_HOST` hoặc file `/run/secrets/db_password` nếu chưa cấu hình property/source tương ứng.

**Điểm cốt lõi:** cùng một image có thể được cấu hình lại qua Compose khi tạo container mới, và log vẫn đi qua stdout/stderr mà không cần ghi file tùy ý trong image.

## 18. Chẩn đoán: nguyên nhân khi app “không đọc config” hoặc “không có logs”

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Thay file `.env` nhưng container vẫn config cũ | `.env` là nguồn interpolation, `restart` không recreate environment | `docker compose config`, `up` áp dụng thay đổi |
| Biến trong `.env` không xuất hiện trong container | Chưa khai báo `environment`/`env_file` | Tách interpolation với runtime env |
| `environment` đang là chuỗi rỗng | Key override `env_file` hoặc interpolation biến thiếu | Validate required và giá trị cuối, không in secrets |
| Config file lỗi `No such file` | Bind source chưa tồn tại, Docker context remote hoặc target sai | Kiểm tra source trên Engine host, mount type và path |
| File `app.json` bị tạo thành directory | `-v` tự tạo host path thiếu thành directory | Preflight regular file và `--mount type=bind` |
| Container không đọc được config readonly | UID/GID/mode/SELinux hoặc mount target sai | Xác minh quyền host/container, không dùng privileged |
| Sửa file host mà app vẫn thấy giá trị cũ | App chỉ đọc startup hoặc file bind mount tham chiếu inode cũ | Restart/recreate có kiểm soát, mount directory, reload |
| Bind mount làm mất file trong image | Mount che nội dung image ở cùng target | `docker inspect .Mounts`, chỉnh target riêng |
| Container chạy nhưng `docker logs` trống | App ghi file nội bộ, redirect stream hoặc chưa flush | Kiểm tra stdout/stderr, CMD/ENTRYPOINT, buffering |
| Docker logs chỉ có vài dòng gần đây | Rotation/retention đã xoay, container recreate | Xem logging driver, log backend, container ID |
| Error log không thấy trong output | Log framework chỉ ghi vào file/không có ConsoleAppender | Cấu hình console, đúng log level và driver |
| Python log chỉ xuất hiện khi exit | stdout bị buffer | `python -u`, `PYTHONUNBUFFERED=1` hoặc flush |
| `docker logs` báo không hỗ trợ đọc | Driver remote/config readback khác nhau | Kiểm tra `LogConfig.Type` và log collector phù hợp |
| Log tăng nhanh, disk gần đầy | Debug spam, thiếu log rotation hoặc backend lỗi | Giảm level, rotation/retention, giám sát storage |
| Log có password/token | Debug quá rộng, in env/URL/query/headers | Redact và rotate secret, xử lý log copies |
| Build image mới nhưng config không đổi | Runtime env/mount của container không đổi hoặc chưa recreate | Kiểm tra source runtime, `docker compose config` |
| Container OOM khi log quá nhiều | Bản ghi lớn/buffer/sidecar/đọc log không phù hợp hoặc workload thiếu RAM | `docker stats`, cgroup memory, logging throughput |
| Healthcheck pass nhưng app lỗi | Probe quá nông, không kiểm tra dependency thiết yếu | Thiết kế readiness, smoke test và metrics |
| Image chạy ở dev nhưng prod fail | Thiếu config/secret hoặc đường dẫn/permission khác | Fail-fast, deployment validation, logs an toàn |

### 18.1. Trình tự kiểm tra khi config sai

1. Đang dùng đúng `docker context show`, Compose project và file `-f` không?
2. Image/container ID là phiên bản nào?
3. `docker compose config` đã resolve env/volume đúng chưa (ẩn secrets trước khi chia sẻ)?
4. Biến có đang bị shell/`environment`/`env_file` ghi đè không?
5. Host source của file config có tồn tại đúng loại và quyền tại Engine host không?
6. Container có mount đúng path, đúng read-only không? Xem `docker inspect ... .Mounts`.
7. App đọc env/file ở startup hay dynamic reload?
8. Thay đổi đã được áp dụng qua recreate/restart đúng cơ chế chưa?
9. Có lỗi parse config/permission trong stderr không?
10. Sau fix, healthcheck và nghiệp vụ có thực sự hoạt động không?

### 18.2. Trình tự kiểm tra khi logs thiếu

1. App có thật sự ghi tới stdout/stderr không? Hay chỉ ghi file?
2. Process có chạy foreground/exec-form, output stream được nối với container không?
3. Có buffering (Python, runtime, framework) hoặc async logging chưa flush không?
4. Docker logging driver của **container thực tế** là gì?
5. `docker logs` và `docker compose logs` có hỗ trợ driver/config đang dùng không?
6. Container ID đã bị recreate/xóa chưa? Có đang xem log của bản cũ không?
7. Rotation/retention đã xóa bản ghi cũ chưa?
8. Collector hoặc backend remote có nhận/ghi log bình thường không?
9. Error có bị log-level filter chặn hoặc framework đưa sang sink khác không?
10. Quyền xem logs/tài liệu audit có phù hợp chính sách bảo mật không?

## 19. Quy trình release có cấu hình tách biệt và logging an toàn

### 19.1. Các bước đề xuất

1. **Build/test** source và Dockerfile trong CI, kiểm tra dependency lockfile và scan image.
2. **Định danh artifact** bằng tag version và digest, lưu SBOM/provenance khi áp dụng.
3. **Không build lại theo môi trường** chỉ để đổi URL, feature flag, log level hoặc credential.
4. **Cấp env/config/secrets** từ nguồn được quản lý đúng môi trường; kiểm tra các biến bắt buộc.
5. **Kiểm tra Compose model** đúng project/context/profile trước khi deploy, không tiết lộ secrets ra log.
6. **Triển khai/recreate có kiểm soát** để nhận env mới; với file mount, xác định cách app reload.
7. **Kiểm tra health/readiness** và các request nghiệp vụ, không chỉ `container running`.
8. **Kiểm tra log streams**: startup INFO, lỗi ERROR, request ID, timestamp và log redaction.
9. **Đặt rotation và retention**, chuyển log quan trọng tới backend tập trung.
10. **Duy trì rollback** cho image/config/schema và kế hoạch backup của dữ liệu volume.

### 19.2. Hai điều phải xác minh trước khi rollback

- **Image và cấu hình phải tương thích nhau.** Quay lại image cũ trong khi env/schema mới không tương thích có thể vẫn làm ứng dụng lỗi.
- **Logs phải được giữ độc lập với container đã bị xóa** nếu muốn điều tra sự cố rollback. Đừng chỉ trông chờ `docker logs` trên container đã bị Compose thay thế.

### 19.3. Ranh giới bảo mật và vận hành

| Ranh giới | Kiểm soát tối thiểu |
|---|---|
| Image/registry | Không nhúng secret, scan/pin version/digest, quyền push/pull tối thiểu |
| Runtime env/config | Validate schema/required, quản lý từng môi trường, tránh override tình cờ |
| File config | Read-only khi có thể, UID/GID/mode đúng, không mount dư filesystem |
| Secrets | Secret manager/file được bảo vệ, rotation, hạn chế nơi xuất hiện |
| Logs | Redaction, quyền truy cập, retention, giám sát lưu lượng và disk usage |
| Container lifecycle | Foreground PID 1, SIGTERM, startup/health, recreate đúng thời điểm |
| Data/volume | Backup/restore, không để dữ liệu cần giữ ở writable layer |
| Docker host/Engine | Hạn chế quyền Docker API, quản lý remote context, firewall và Docker Desktop VM |

## 20. Bài tập tổng hợp và tự đánh giá

**Tình huống:** nhóm có ứng dụng Java API và Redis, cùng một Dockerfile được build riêng cho staging/prod chỉ vì hai môi trường khác nhau ở `DB_HOST` và log level. Developer đưa password vào `ARG` để build, ứng dụng chỉ ghi `/var/log/api.log` trong container. CI gọi `docker compose up -d --build` mỗi lần deploy; sau khi recreate, log của bản trước không còn, khó biết vì sao API từng báo lỗi. Ban vận hành muốn giữ **một image đã kiểm thử**, mỗi môi trường có config và secret riêng, logs có thể tìm theo request ID, không làm lộ token.

### 20.1. Nhiệm vụ thực hành

| Bước | Minh chứng cần tạo | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Vẽ source → image → runtime config + secret → process/logging driver | Vì sao config environment không nên quyết định image artifact? |
| 2 | Phân loại `DB_HOST`, `DB_PASSWORD`, `LOG_LEVEL` và database records | Cái nào là env, secret, state? |
| 3 | Viết Dockerfile chỉ copy ứng dụng và chạy foreground | Vì sao không hard-code password/URL? |
| 4 | Dùng `env_file` của Compose | Nó khác `.env` nội suy ra sao? |
| 5 | Dùng bind config read-only hoặc Compose configs | Khi nào file ngoài image phù hợp hơn env? |
| 6 | Triển khai lab Python `app.py` và gọi `/`, `/healthz`, `/fail` | Phân biệt stdout INFO và stderr ERROR |
| 7 | Đọc `docker compose logs --tail 50 api` | Vì sao không cần ssh/exec để xem log file? |
| 8 | Đổi `runtime.env` rồi chỉ restart | Vì sao environment container thường vẫn giữ giá trị cũ? |
| 9 | Áp dụng `up -d --no-build` | Tại sao cùng image nhưng container/env có thể thay đổi? |
| 10 | Đổi `config/app.json` và restart | Sự khác nhau giữa file mount và env runtime lúc tạo container |
| 11 | Kiểm tra logging driver/rotation | Vì sao stdout không đồng nghĩa log được giữ mãi? |
| 12 | Thiết kế secrets, log redaction, backend tập trung và rollback | Làm sao giảm nguy cơ lộ token và mất log khi recreate? |

### 20.2. Câu hỏi tự kiểm tra nhanh

- **Có cần build image khác nhau chỉ để thay `DB_HOST` không?** Không; nên đưa cấu hình thay đổi theo môi trường vào runtime.
- **`ENV DB_PASSWORD=...` trong Dockerfile có phải cách bảo mật tốt?** Không; image metadata/cache/registry có thể lưu bí mật.
- **`ARG PASSWORD` có bảo đảm bí mật không nằm trong build history/provenance không?** Không. Khi build cần secret, dùng BuildKit secret mounts.
- **File `.env` của Compose có tự chèn mọi key vào container không?** Không; đó chủ yếu là nguồn interpolation.
- **`env_file` trong service dùng để làm gì?** Cung cấp biến môi trường cho container của service.
- **Có thể dùng file JSON/YAML qua bind mount không?** Có; app phải biết path, file tồn tại và permission phù hợp.
- **`readonly` có mã hóa nội dung secret không?** Không. Nó chỉ giới hạn ghi qua mount.
- **Thay `runtime.env` rồi `docker compose restart` có cập nhật env process không?** Không theo nguyên tắc chung; cần áp dụng cấu hình qua recreate.
- **Thay nội dung file bind mount có luôn tự reload app không?** Không; phụ thuộc cách app đọc file và ngữ nghĩa filesystem/mount.
- **`docker logs` đọc file `/app/logs/error.log` bất kỳ không?** Không; nó thu log qua stdout/stderr theo driver.
- **Để Python hiện log kịp thời nên làm gì?** Dùng `PYTHONUNBUFFERED=1`, `python -u` hoặc flush đúng.
- **`docker compose up -d` có tắt stdout/stderr của app không?** Không; detached mode không có nghĩa disable logging.
- **`stderr` có luôn biểu thị ERROR ở mọi logger không?** Không; framework có thể đưa nhiều mức log qua stderr.
- **Cấu hình rotation 10 MB × 3 file có bảo đảm retention 7 ngày không?** Không; đó là giới hạn theo kích thước/số segment, không phải theo thời gian.
- **Container bị recreate thì `docker logs` của container cũ còn truy cập mãi không?** Không; cần log aggregation/retention bên ngoài lifecycle container.
- **Có nên log mọi request header/query/body khi DEBUG không?** Không; cần redaction/allowlist để tránh lộ PII/token.
- **Có phải dùng named volume để lưu application logs không?** Không bắt buộc; mặc định nên stream log và dùng backend thu thập, file+volume chỉ khi có nhu cầu rõ.
- **Healthcheck 200 có chứng minh logs/secret management đúng không?** Không; health, logging và security là các kiểm soát khác nhau.

**Kết luận:** **Container hóa ứng dụng hiệu quả khi image chứa artifact bất biến, cấu hình được đưa vào đúng lúc chạy và log được phát ra stdout/stderr để Docker thu thập.** Cách này giúp dùng lại cùng image trên nhiều môi trường, giảm rủi ro nhúng secret, triển khai qua Compose nhất quán, xem logs dễ dàng và hỗ trợ chẩn đoán sau sự cố. Tuy nhiên, env không phải kho secret, bind mount không tự reload, stdout/stderr không tự bảo đảm retention vô hạn; cần thêm logging driver phù hợp, rotation, backend tập trung, kiểm tra cấu hình, healthcheck và quy trình rollback để vận hành an toàn.
