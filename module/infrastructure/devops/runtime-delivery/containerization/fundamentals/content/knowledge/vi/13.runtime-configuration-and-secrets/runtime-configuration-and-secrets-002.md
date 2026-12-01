# Truyền cấu hình bằng biến môi trường, env file và tệp cấu hình

> **Chương:** Cấu hình runtime và quản lý thông tin nhạy cảm

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Một image có thể được chạy ở nhiều môi trường như development, staging và production. Để dùng cùng một image cho các môi trường đó, cấu hình cần được truyền vào lúc tạo hoặc khởi chạy container.

Docker cung cấp nhiều cách truyền cấu hình: biến môi trường khi chạy container, file chứa các cặp tên/giá trị, và tệp cấu hình được mount vào filesystem của container. Mỗi cách có đặc điểm riêng về cấu trúc dữ liệu, khả năng kiểm soát, cập nhật và bảo mật. Chọn đúng cơ chế giúp image có thể tái sử dụng, cấu hình dễ kiểm tra và thông tin nhạy cảm được bảo vệ phù hợp.

## 1. Vì sao cần tách cấu hình khỏi image?

Image nên chứa ứng dụng và những thành phần cần thiết để chạy ứng dụng. Các giá trị thay đổi theo môi trường như hostname database, port, log level, feature flag, endpoint dịch vụ hoặc đường dẫn dữ liệu nên được cung cấp khi triển khai.

Ví dụ, cùng image `orders-api:2.4` có thể chạy ở ba môi trường:

| Cấu hình | Development | Staging | Production |
|---|---|---|---|
| `APP_ENV` | development | staging | production |
| `LOG_LEVEL` | debug | info | warn |
| `DB_HOST` | db-dev | db-stage | db-prod.internal |
| `DB_PORT` | 5432 | 5432 | 5432 |
| `HTTP_PORT` | 8080 | 8080 | 8080 |

Nếu mỗi môi trường cần một image khác chỉ vì hostname hoặc log level khác nhau, quy trình build và phát hành sẽ phức tạp. Tách cấu hình khỏi image cho phép build một artifact đã kiểm thử rồi triển khai cùng artifact đó với các cấu hình phù hợp.

Cần phân biệt:

- **Image:** ứng dụng, runtime, thư viện và nội dung filesystem bất biến của phiên bản phát hành.
- **Runtime configuration:** các giá trị được cung cấp khi tạo hoặc chạy container.
- **Persistent data:** dữ liệu cần tồn tại qua vòng đời container, thường lưu ở volume hoặc hệ thống lưu trữ bên ngoài.
- **Secret:** thông tin nhạy cảm như mật khẩu, token, private key hoặc credential.

Không nên dùng image layer để lưu cấu hình riêng của production hoặc secret. Thay đổi cấu hình không nên đòi hỏi build lại ứng dụng nếu artifact không thay đổi.

## 2. Ba cách truyền cấu hình thường dùng

| Cơ chế | Dữ liệu phù hợp | Cách đưa vào container | Điểm cần lưu ý |
|---|---|---|---|
| Biến môi trường | Giá trị đơn giản như port, mode, log level, endpoint | `-e`, `--env`, Compose `environment` | Khó biểu diễn cấu trúc lồng nhau; có thể lộ qua metadata/process |
| Env file | Nhiều biến môi trường được quản lý theo nhóm | `--env-file`, Compose `env_file` | Cần quản lý quyền file, format và precedence |
| Tệp cấu hình | YAML, JSON, TOML, properties, certificate công khai hoặc cấu hình nhiều dòng | Bind mount, volume hoặc Compose config | Cần quản lý đường dẫn, quyền đọc, tính nhất quán và cập nhật |

Một ứng dụng có thể kết hợp cả ba. Ví dụ, `APP_ENV` và `LOG_LEVEL` truyền bằng biến môi trường; env file chứa nhóm endpoint không nhạy cảm; tệp `application.yaml` chứa cấu hình có cấu trúc. Mật khẩu và token cần cơ chế secret riêng, không nên xem env file thông thường là kho secret an toàn.

## 3. Truyền biến môi trường khi chạy container

### 3.1. Dùng -e hoặc --env

Docker cho phép truyền từng biến bằng `-e` hoặc `--env`:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV=production \
  -e HTTP_PORT=8080 \
  -e LOG_LEVEL=info \
  -p 8080:8080 \
  orders-api:2.4
```

Ứng dụng đọc các biến này từ environment của tiến trình. Biến được truyền khi chạy có thể ghi đè giá trị `ENV` được khai báo trong image.

Có thể dùng dạng không chỉ định giá trị:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV \
  orders-api:2.4
```

Trong cách dùng này, Docker lấy giá trị `APP_ENV` từ environment của tiến trình Docker CLI trên máy gọi lệnh nếu biến đó được đặt. Nếu biến không tồn tại ở môi trường gọi lệnh, biến có thể không được đặt trong container. Hãy kiểm tra môi trường shell trước khi dựa vào cách truyền này.

### 3.2. Khai báo giá trị mặc định bằng ENV trong Dockerfile

Dockerfile có thể đặt mặc định:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/

ENV APP_ENV=production
ENV HTTP_PORT=8080
ENV LOG_LEVEL=info

EXPOSE 8080
CMD ["node", "src/server.js"]
```

Các giá trị `ENV` được lưu trong metadata image và có mặt trong environment của container khi chạy. Người triển khai có thể ghi đè chúng:

```bash
docker run -d \
  --name orders-api \
  -e LOG_LEVEL=debug \
  orders-api:2.4
```

Trong ví dụ, `APP_ENV` và `HTTP_PORT` dùng giá trị mặc định của image, còn `LOG_LEVEL` nhận giá trị `debug` từ runtime.

Chỉ đặt giá trị mặc định không nhạy cảm trong Dockerfile. Không ghi mật khẩu, token, private key hoặc credential vào `ENV`, vì chúng có thể xuất hiện trong image metadata và được truy xuất bằng công cụ inspect.

### 3.3. Phân biệt ARG và ENV

`ARG` và `ENV` có mục đích khác nhau:

| Chỉ thị | Thời điểm sử dụng | Có sẵn mặc định khi container chạy? |
|---|---|---|
| `ARG` | Trong quá trình build image | Không |
| `ENV` | Trong image và environment của container | Có, trừ khi bị ghi đè |

Ví dụ:

```dockerfile
ARG BUILD_VERSION=local
ENV APP_ENV=production
LABEL org.example.build-version=$BUILD_VERSION
```

`BUILD_VERSION` là tham số build, còn `APP_ENV` là biến runtime. Không dùng `ARG` để truyền secret trong build vì giá trị có thể bị lưu trong metadata, history hoặc cache tùy cách build. Với secret cần cho build, dùng cơ chế secret mount của BuildKit.

## 4. Dùng env file với docker run

Khi có nhiều biến, truyền từng `-e` có thể làm lệnh dài và khó quản lý. `--env-file` cho phép đọc các cặp tên/giá trị từ file.

Ví dụ tạo `config/production.env`:

```dotenv
APP_ENV=production
HTTP_PORT=8080
LOG_LEVEL=warn
DB_HOST=db-prod.internal
DB_PORT=5432
FEATURE_CHECKOUT_V2=true
```

Chạy container:

```bash
docker run -d \
  --name orders-api \
  --env-file ./config/production.env \
  -p 8080:8080 \
  orders-api:2.4
```

Docker đọc các dòng trong file và đưa biến vào environment của container. Env file nên được lưu bên ngoài image và được cung cấp từ thư mục triển khai hoặc hệ thống cấu hình của pipeline.

Có thể chỉ định nhiều file:

```bash
docker run -d \
  --name orders-api \
  --env-file ./config/common.env \
  --env-file ./config/production.env \
  orders-api:2.4
```

Khi một biến xuất hiện ở nhiều env file, file được chỉ định sau có thể ghi đè giá trị trước. Giá trị truyền trực tiếp bằng `-e` có độ ưu tiên cao hơn giá trị trong `--env-file`. Nên ghi rõ thứ tự file và không lặp biến không cần thiết để tránh khó hiểu khi vận hành.

### 4.1. Quy tắc viết env file

Dùng format đơn giản:

```dotenv
# Cấu hình HTTP
APP_ENV=production
HTTP_PORT=8080

# Tùy chọn ứng dụng
LOG_LEVEL=info
FEATURE_REPORTS=false
```

Lưu ý:

- Mỗi dòng biểu diễn một biến theo dạng `KEY=VALUE`.
- Dòng trống và comment giúp phân nhóm cấu hình.
- Tên biến nên thống nhất, thường dùng chữ hoa và dấu gạch dưới.
- Không đặt khoảng trắng tùy ý quanh tên biến.
- Giá trị chứa ký tự đặc biệt, khoảng trắng hoặc dấu nháy cần tuân theo parser của công cụ đang dùng.
- Không giả định mọi parser env file có cùng quy tắc escape, quote hoặc interpolation.

Với `docker run --env-file`, nên giữ format đơn giản và kiểm tra theo phiên bản Docker CLI đang triển khai. Cú pháp env file của Docker Compose có thêm quy tắc xử lý quote và interpolation; không nên sao chép một file phức tạp giữa các công cụ mà chưa kiểm tra cách chúng phân tích.

### 4.2. Giá trị rỗng và biến không được đặt

Hai trường hợp có ý nghĩa khác nhau:

```dotenv
OPTIONAL_LABEL=
```

Biến `OPTIONAL_LABEL` được đặt với giá trị chuỗi rỗng. Điều này khác với việc biến không tồn tại trong environment. Ứng dụng cần xác định rõ giá trị rỗng có nghĩa là tắt tính năng, dùng mặc định hay là cấu hình không hợp lệ.

Không dùng một biến trống để biểu diễn nhiều trạng thái khác nhau nếu ứng dụng không có quy ước rõ ràng. Có thể dùng giá trị tường minh như `FEATURE_ENABLED=false` hoặc bỏ biến để ứng dụng áp dụng default, tùy thiết kế.

## 5. Truyền cấu hình bằng Docker Compose

Compose giúp khai báo cấu hình cạnh service trong một file YAML. Ví dụ:

```yaml
services:
  api:
    image: orders-api:2.4
    ports:
      - "8080:8080"
    environment:
      APP_ENV: production
      HTTP_PORT: "8080"
      LOG_LEVEL: info
    env_file:
      - ./config/common.env
      - ./config/production.env
```

Trường `environment` khai báo biến trực tiếp cho container. Trường `env_file` nạp nhiều biến từ file. Nếu cùng một biến xuất hiện trong cả `environment` và `env_file`, giá trị ở `environment` được ưu tiên.

Có thể dùng dạng danh sách:

```yaml
services:
  api:
    image: orders-api:2.4
    environment:
      - APP_ENV=production
      - HTTP_PORT=8080
```

Dạng mapping thường dễ đọc hơn khi có nhiều biến và ít rủi ro nhầm lẫn giữa dấu `=` với giá trị. Dù dùng dạng nào, hãy kiểm tra cấu hình render cuối cùng trước khi triển khai.

### 5.1. Phân biệt .env và env_file trong Compose

Hai khái niệm này dễ bị nhầm:

- File `.env` cạnh Compose file thường cung cấp biến cho quá trình Compose nội suy các giá trị trong `compose.yaml`.
- Trường `env_file` trong một service đưa các biến từ file vào environment của container.
- Trường `environment` khai báo trực tiếp các biến container nhận được.

Ví dụ file `.env` dùng cho interpolation:

```dotenv
IMAGE_TAG=2.4
DEPLOY_ENV=staging
```

Compose file:

```yaml
services:
  api:
    image: orders-api:2.4
    environment:
      APP_ENV: "${DEPLOY_ENV}"
      LOG_LEVEL: info
```

Ở ví dụ này, `DEPLOY_ENV` được Compose dùng để tạo giá trị `APP_ENV` trong cấu hình service. Việc có `.env` không tự động đưa mọi dòng trong file đó vào environment của container. Muốn đưa biến từ file vào container, khai báo `env_file` hoặc `environment`.

Có thể xem cấu hình đã render bằng:

```bash
docker compose config
```

Lệnh này hữu ích để phát hiện biến interpolation chưa được đặt hoặc giá trị cuối khác dự kiến. Tuy nhiên, output có thể hiển thị giá trị cấu hình nhạy cảm đã được nội suy. Không chia sẻ log hoặc output này ở nơi công khai nếu file cấu hình có chứa secret.

### 5.2. Thứ tự ưu tiên cấu hình trong Compose

Khi một biến được khai báo ở nhiều nơi, Compose áp dụng thứ tự ưu tiên. Ở mức sử dụng thường gặp, có thể ghi nhớ:

1. Giá trị truyền bằng `docker compose run -e` cho lệnh chạy một lần.
2. Giá trị được nội suy từ shell hoặc `.env` vào trường `environment` hoặc `env_file`.
3. Giá trị khai báo trực tiếp trong `environment`.
4. Giá trị từ `env_file`.
5. Giá trị `ENV` mặc định trong image.

Chi tiết còn phụ thuộc cách khai báo biến, biến có được nội suy hay không và lệnh Compose được dùng. Khi có xung đột, kiểm tra cấu hình hiệu lực bằng `docker compose config` và environment thực tế trong container thay vì suy đoán từ một file riêng lẻ.

Đặt mỗi biến ở một nguồn chính khi có thể. Nếu bắt buộc có override, ghi rõ nguồn và thứ tự ưu tiên trong tài liệu triển khai.

## 6. Dùng tệp cấu hình cho dữ liệu có cấu trúc

Biến môi trường phù hợp với các giá trị đơn giản. Khi cấu hình có nhiều nhóm, danh sách, cấu trúc lồng nhau hoặc cần giữ nguyên định dạng, tệp cấu hình thường dễ quản lý hơn.

Ví dụ `config/application.yaml`:

```yaml
server:
  port: 8080
  shutdown: graceful

logging:
  level: info
  format: json

database:
  host: db-prod.internal
  port: 5432
  name: orders

features:
  checkoutV2: true
  reportExport: false
```

Mount file vào container ở chế độ chỉ đọc:

```bash
docker run -d \
  --name orders-api \
  --mount type=bind,source="$(pwd)/config/application.yaml",target=/etc/orders/application.yaml,readonly \
  -e CONFIG_FILE=/etc/orders/application.yaml \
  -p 8080:8080 \
  orders-api:2.4
```

Ứng dụng đọc file từ đường dẫn `/etc/orders/application.yaml`. Bind mount giúp thay đổi cấu hình mà không cần build lại image. Dùng chế độ read-only nếu ứng dụng chỉ cần đọc file để giảm nguy cơ ghi đè cấu hình trên host.

Đường dẫn source của bind mount phải tồn tại trên máy host hoặc môi trường daemon thực hiện mount. Với Docker daemon từ xa, đường dẫn được xét trên máy chạy daemon, không nhất thiết là máy đang chạy Docker CLI. Trên Windows hoặc macOS, cú pháp đường dẫn và quyền chia sẻ thư mục phụ thuộc Docker Desktop.

### 6.1. Dùng Compose để mount file cấu hình

```yaml
services:
  api:
    image: orders-api:2.4
    environment:
      CONFIG_FILE: /etc/orders/application.yaml
    volumes:
      - type: bind
        source: ./config/application.yaml
        target: /etc/orders/application.yaml
        read_only: true
    ports:
      - "8080:8080"
```

Đường dẫn tương đối được giải quyết theo vị trí Compose file theo quy tắc của Compose. Kiểm tra thư mục dự án và file được mount đúng trước khi chạy service.

Nếu ứng dụng cần nhiều file, có thể mount cả thư mục cấu hình:

```yaml
services:
  api:
    image: orders-api:2.4
    volumes:
      - ./config:/etc/orders:ro
```

Chỉ mount những file cần thiết. Mount cả thư mục rộng có thể vô tình cung cấp cho container file `.env`, private key hoặc dữ liệu phát triển không liên quan.

### 6.2. Tách cấu hình mặc định và cấu hình môi trường

Có thể đặt cấu hình mặc định không nhạy cảm trong image, sau đó mount file override theo môi trường. Ví dụ:

```text
/etc/orders/
├── application-default.yaml
└── application.yaml
```

Ứng dụng có thể nạp file mặc định trước rồi nạp file override. Thứ tự này do framework hoặc mã ứng dụng quyết định; Docker chỉ mount file, không tự hợp nhất các cấu hình.

Cần tài liệu hóa quy tắc precedence ở cấp ứng dụng, ví dụ:

- Default trong ứng dụng.
- File mặc định trong image.
- File môi trường được mount.
- Biến môi trường.
- Tham số dòng lệnh.

Không có một thứ tự chung tự động áp dụng cho mọi framework. Xác định thứ tự trong ứng dụng và kiểm thử khi cùng một khóa xuất hiện ở nhiều nguồn.

## 7. Đọc và kiểm tra cấu hình trong ứng dụng

Ứng dụng nên có một bước nạp cấu hình tập trung khi khởi động. Không nên để mỗi module tự đọc environment và tự đặt default theo cách khác nhau.

Ví dụ Node.js:

```javascript
function readConfig(env) {
  const port = Number(env.HTTP_PORT ?? "8080");
  const logLevel = env.LOG_LEVEL ?? "info";
  const appEnv = env.APP_ENV ?? "development";

  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error("HTTP_PORT must be an integer from 1 to 65535");
  }

  const allowedLevels = new Set(["debug", "info", "warn", "error"]);
  if (!allowedLevels.has(logLevel)) {
    throw new Error("LOG_LEVEL is invalid");
  }

  return Object.freeze({
    port,
    logLevel,
    appEnv
  });
}

const config = readConfig(process.env);
```

Ví dụ này minh họa việc chuyển kiểu và xác thực. Environment luôn là chuỗi; giá trị `"false"` không tự trở thành boolean false và `"5432"` không tự trở thành số. Ứng dụng phải parse rõ ràng.

Với tệp cấu hình, cần xác thực schema trước khi mở listener hoặc nhận công việc. Nếu thiếu trường bắt buộc hoặc giá trị sai định dạng, nên dừng khởi động với thông báo rõ tên khóa và nguyên nhân, nhưng không ghi giá trị secret vào log.

### 7.1. Giá trị mặc định và giá trị bắt buộc

Phân loại biến:

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Bắt buộc | `DB_HOST`, `DB_NAME` | Thiếu thì từ chối khởi động |
| Có default an toàn | `HTTP_PORT`, `LOG_LEVEL` | Dùng giá trị mặc định đã tài liệu hóa |
| Boolean | `FEATURE_EXPORT` | Parse theo quy ước rõ ràng, không coi mọi chuỗi khác rỗng là true |
| Số có giới hạn | `DB_POOL_SIZE` | Parse số nguyên và kiểm tra min/max |
| Danh sách | `ALLOWED_ORIGINS` | Quy định delimiter và cách xử lý khoảng trắng |
| Đường dẫn file | `CONFIG_FILE` | Kiểm tra file tồn tại và quyền đọc |

Không dùng default giả cho cấu hình bắt buộc. Ví dụ, tự đặt `DB_HOST=localhost` khi biến bị thiếu có thể làm ứng dụng kết nối nhầm database và khiến lỗi khó phát hiện.

### 7.2. Không ghi toàn bộ environment vào log

Ghi log cấu hình đã được làm sạch:

```javascript
console.log({
  appEnv: config.appEnv,
  port: config.port,
  logLevel: config.logLevel
});
```

Không log toàn bộ `process.env`, nội dung env file hoặc object cấu hình chứa password và token. Nếu cần chẩn đoán, chỉ log tên khóa, trạng thái có/không hoặc giá trị đã được che theo quy tắc rõ ràng.

## 8. Env file và tệp cấu hình có nên nằm trong image?

Thông thường, cấu hình riêng môi trường nên được cung cấp khi triển khai. Không đưa `production.env` hoặc `application-production.yaml` chứa endpoint nội bộ và thông tin nhạy cảm vào image dùng chung.

Một số cấu hình mặc định không nhạy cảm có thể được đóng gói trong image để ứng dụng có giá trị khởi đầu. Ví dụ, file schema hoặc `application-default.yaml` chỉ chứa default chung. File cấu hình môi trường thực tế được mount hoặc truyền vào lúc chạy.

Không copy file `.env` vào image rồi dựa vào việc xóa file sau đó. Nếu file được ghi ở layer trước, xóa ở layer sau không loại bỏ dữ liệu khỏi các layer cũ. Ngoài ra, image history, metadata và cache có thể làm lộ dữ liệu được đóng gói sai cách.

Có thể thêm quy tắc `.dockerignore`:

```text
.env
.env.*
config/production.env
secrets/
*.key
*.pem
```

Điều chỉnh theo quy trình build nếu có file chứng thư công khai cần đưa vào image. `.dockerignore` giúp loại file khỏi build context nhưng không thay thế việc quản lý secret, phân quyền repository hoặc quét artifact.

## 9. Bảo vệ secret: không coi env file là secret store

Mật khẩu database, API token, private key và credential cần được quản lý như secret. Env file thông thường chỉ là một cách tiện lợi để nạp biến; file vẫn có thể bị đọc bởi người có quyền trên host, bị commit nhầm hoặc bị sao chép vào log/backup.

Biến môi trường cũng có rủi ro:

- Có thể xuất hiện trong `docker inspect` dưới cấu hình container.
- Có thể được tiến trình con kế thừa.
- Có thể bị ghi vào log hoặc crash dump nếu ứng dụng dump environment.
- Có thể bị lộ qua công cụ giám sát hoặc quyền truy cập host quá rộng.

Với Docker Compose, có thể khai báo secret dưới dạng file được mount:

```yaml
services:
  api:
    image: orders-api:2.4
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Trong container, secret được cung cấp dưới dạng file theo cơ chế Compose, thường ở đường dẫn `/run/secrets/db_password`. Ứng dụng có thể đọc file đó thay vì nhận password qua biến môi trường.

Với Docker Swarm, secrets có cơ chế quản lý riêng và được cung cấp cho service dưới dạng file trong container. Cần phân biệt Swarm secrets với file-backed secrets của Compose chạy cục bộ: mức bảo vệ, lưu trữ và quản lý phụ thuộc nền tảng. Không giả định một file local tự động được mã hóa hoặc bảo vệ như secret manager.

Ứng dụng có thể hỗ trợ quy ước biến dạng `_FILE`, ví dụ `DB_PASSWORD_FILE=/run/secrets/db_password`, nhưng đây là quy ước do image hoặc ứng dụng triển khai, không phải hành vi tự động của mọi image. Kiểm tra tài liệu image và mã nạp cấu hình trước khi sử dụng.

## 10. Cập nhật cấu hình khi container đang chạy

Thay đổi env file trên host không tự thay đổi environment của tiến trình đang chạy. Environment được thiết lập khi container được tạo và khởi chạy. Để áp dụng giá trị environment mới, thường cần tạo lại container.

Với Compose:

```bash
docker compose up -d --force-recreate api
```

Lệnh này tạo lại service container theo cấu hình hiện tại. Hãy bảo đảm dữ liệu cần giữ nằm trong volume hoặc hệ thống lưu trữ bền vững; filesystem ghi tạm của container có thể mất khi container bị thay thế.

Với file cấu hình được bind mount, nội dung file trên host có thể nhìn thấy trong container theo hành vi filesystem, nhưng ứng dụng không nhất thiết tự nạp lại. Có ba cách phổ biến:

1. **Restart service/container:** ứng dụng đọc lại file khi khởi động.
2. **Reload có kiểm soát:** ứng dụng nhận signal hoặc endpoint quản trị để nạp lại cấu hình.
3. **Watch file:** ứng dụng theo dõi thay đổi, xác thực file mới rồi chuyển sang cấu hình mới.

Không ghi đè file cấu hình đang được đọc theo cách có thể khiến ứng dụng thấy nội dung nửa chừng. Nên ghi file mới rồi thay thế nguyên tử nếu hệ điều hành và cách mount hỗ trợ, hoặc triển khai versioned config và restart có kiểm soát.

Khi đổi cấu hình ảnh hưởng đến connection pool, database endpoint hoặc security policy, cần có quy trình chuyển đổi và rollback. Không phải mọi cấu hình đều an toàn để reload nóng.

## 11. Ví dụ triển khai hoàn chỉnh với Docker Compose

Cấu trúc dự án:

```text
orders-service/
├── compose.yaml
├── config/
│   └── application.yaml
├── env/
│   ├── common.env
│   └── production.env
└── secrets/
    └── db_password.txt
```

`env/common.env`:

```dotenv
HTTP_PORT=8080
LOG_LEVEL=info
DB_HOST=db.internal
DB_PORT=5432
```

`env/production.env`:

```dotenv
APP_ENV=production
LOG_LEVEL=warn
DB_NAME=orders
```

`config/application.yaml`:

```yaml
server:
  port: 8080
logging:
  format: json
database:
  connectTimeoutSeconds: 5
```

`compose.yaml`:

```yaml
services:
  api:
    image: orders-api:2.4
    restart: unless-stopped
    env_file:
      - ./env/common.env
      - ./env/production.env
    environment:
      CONFIG_FILE: /etc/orders/application.yaml
      APP_ENV: production
    volumes:
      - type: bind
        source: ./config/application.yaml
        target: /etc/orders/application.yaml
        read_only: true
    secrets:
      - db_password
    ports:
      - "127.0.0.1:8080:8080"

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Trong cấu hình này:

- `env_file` cung cấp nhóm biến môi trường theo thứ tự.
- `environment` đặt các biến tường minh và ghi đè biến trùng tên trong env file.
- `CONFIG_FILE` chỉ đường dẫn đến file YAML đã mount.
- File cấu hình được mount read-only.
- Password database được mount qua secret file thay vì viết trực tiếp trong env file.
- Host port chỉ bind vào loopback để reverse proxy hoặc tiến trình trên host truy cập.

Ví dụ cần điều chỉnh theo image, framework và nền tảng Compose thực tế. Nếu ứng dụng không hỗ trợ đọc secret từ file, cần bổ sung adapter nạp secret hoặc dùng secret manager phù hợp. Không giả định trường `secrets` bảo vệ file local ở cùng mức với một hệ thống quản lý secret tập trung.

Kiểm tra cấu hình trước khi chạy:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs api
```

Tránh đưa output cấu hình đã render vào log chia sẻ nếu nó chứa thông tin nhạy cảm.

## 12. Troubleshooting cấu hình runtime

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ứng dụng dùng giá trị mặc định dù đã đặt env file | File không được truyền vào container hoặc sai đường dẫn | Kiểm tra `docker run`/Compose và environment thực tế |
| Biến có giá trị rỗng | Biến được đặt nhưng value rỗng hoặc interpolation không có giá trị | Kiểm tra nguồn biến và default |
| Giá trị từ env file không được dùng | `environment` hoặc `-e` ghi đè | Kiểm tra precedence |
| Compose không thay biến trong YAML | Nhầm `.env` với `env_file` hoặc biến không được đặt | Chạy `docker compose config` trong môi trường an toàn |
| Không đọc được config file | Sai mount path, file không tồn tại hoặc permission không phù hợp | Kiểm tra mount và quyền đọc trong container |
| File thay đổi nhưng ứng dụng không đổi cấu hình | Ứng dụng không tự reload hoặc environment đã cố định lúc start | Restart hoặc triển khai cơ chế reload |
| Container chạy local nhưng sai cấu hình production | Env file hoặc Compose override không đúng môi trường | Kiểm tra file được chọn và cấu hình render |
| Secret xuất hiện trong inspect/log | Secret truyền qua environment hoặc bị log | Chuyển sang secret file/secret manager và loại log nhạy cảm |
| Giá trị boolean hoạt động sai | Ứng dụng parse chuỗi không đúng | Parse rõ `true`/`false` và từ chối giá trị lạ |
| Cấu hình có lỗi nhưng ứng dụng vẫn start | Thiếu validation hoặc default không an toàn | Validate schema và fail fast khi cấu hình bắt buộc sai |

### 12.1. Các lệnh kiểm tra hữu ích

Xem biến môi trường của container:

```bash
docker exec orders-api printenv
```

Lệnh này có thể hiển thị secret nếu ứng dụng truyền secret qua environment. Chỉ dùng trong môi trường kiểm soát và tránh lưu output vào log hoặc ticket công khai.

Xem metadata cấu hình container:

```bash
docker inspect --format '{{json .Config.Env}}' orders-api
```

Kiểm tra mount:

```bash
docker inspect --format '{{json .Mounts}}' orders-api
```

Kiểm tra file bên trong container nếu image có shell:

```bash
docker exec orders-api sh -c 'ls -l /etc/orders && test -r /etc/orders/application.yaml'
```

Image distroless hoặc scratch có thể không có shell và tiện ích `printenv`. Khi đó, dùng endpoint chẩn đoán an toàn của ứng dụng, log đã làm sạch hoặc công cụ inspect từ host.

## 13. Nguyên tắc đặt tên và tổ chức cấu hình

Để cấu hình dễ bảo trì giữa các môi trường:

- Dùng tên biến nhất quán, ví dụ `DB_HOST`, `DB_PORT`, `HTTP_PORT`, `LOG_LEVEL`.
- Nhóm biến theo chức năng và ghi tài liệu về ý nghĩa, kiểu dữ liệu, default và giá trị hợp lệ.
- Tách file theo môi trường nhưng tránh sao chép toàn bộ cấu hình chung vào mọi file.
- Chỉ đặt default an toàn; biến bắt buộc cần được xác thực.
- Chỉ lưu cấu hình không nhạy cảm trong repository.
- Đặt quyền đọc file env/config phù hợp với tài khoản triển khai.
- Không đưa file môi trường production vào build context hoặc image.
- Ghi rõ nguồn cấu hình và thứ tự override.
- Có kiểm tra cấu hình trong pipeline trước khi deploy.
- Lưu version hoặc checksum của config để truy vết lần triển khai.

Nếu có nhiều service, tránh dùng một env file khổng lồ chứa mọi biến cho toàn hệ thống. Mỗi service chỉ nên nhận các biến nó cần. Điều này giảm coupling và giới hạn phạm vi khi một container bị lộ hoặc bị truy cập trái phép.

## 14. Checklist trước khi triển khai

Trước khi chạy container ở môi trường thật, xác nhận:

- [ ] Image không chứa cấu hình riêng môi trường hoặc secret.
- [ ] Biến môi trường được đặt đúng ở runtime hoặc Compose.
- [ ] Đã phân biệt `.env` dùng cho interpolation và `env_file` cấp biến cho container.
- [ ] Env file đúng format, đúng đường dẫn và được bảo vệ quyền đọc.
- [ ] Thứ tự override giữa image `ENV`, env file và `environment` đã rõ.
- [ ] Tệp cấu hình được mount đúng vị trí và read-only nếu chỉ cần đọc.
- [ ] Ứng dụng parse kiểu dữ liệu và validate giá trị khi khởi động.
- [ ] Biến bắt buộc không bị thay bằng default giả.
- [ ] Secret được cấp qua secret manager hoặc secret file phù hợp.
- [ ] Log và công cụ chẩn đoán không làm lộ giá trị nhạy cảm.
- [ ] Quy trình restart/recreate hoặc reload khi đổi cấu hình đã được xác định.
- [ ] Có cách rollback về cấu hình đã biết hoạt động.

## 15. Kết luận

Biến môi trường phù hợp cho các giá trị runtime đơn giản; env file giúp quản lý một nhóm biến; tệp cấu hình phù hợp với dữ liệu có cấu trúc và cần mount vào filesystem. Docker Compose cung cấp `environment`, `env_file`, `.env` cho interpolation và volume mount để phối hợp các nguồn cấu hình.

Hãy tách cấu hình môi trường khỏi image, xác định rõ thứ tự ưu tiên, xác thực kiểu và giá trị ở ứng dụng, đồng thời quản lý secret bằng cơ chế chuyên biệt. Khi cấu hình thay đổi, chọn recreate hoặc reload có kiểm soát và kiểm tra cấu hình hiệu lực trước khi nhận traffic. Cách làm này giúp cùng một image được triển khai nhất quán ở nhiều môi trường và dễ truy vết khi có sự cố.

