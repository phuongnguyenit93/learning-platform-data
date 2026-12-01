# Phân biệt env file truyền cho container với tệp env dùng để nội suy

Docker và Docker Compose đều có thể đọc file chứa các cặp tên và giá trị biến môi trường. Tuy nhiên, những file này có thể phục vụ hai giai đoạn khác nhau. Một file dùng để **truyền biến môi trường vào tiến trình trong container**; một file khác dùng để **nội suy biến vào cấu hình Compose trước khi container được tạo**. Hai mục đích này thường bị nhầm vì đều có tên gần giống nhau và đều chứa cú pháp KEY=value.

Với Docker CLI, tùy chọn --env-file của lệnh docker run đọc các biến rồi đưa chúng vào môi trường của container. Với Docker Compose, thuộc tính env_file của một service cũng truyền biến vào container. Trong khi đó, file .env mặc định hoặc file được chỉ định bằng docker compose --env-file chủ yếu cung cấp giá trị để Compose thay thế biểu thức như biến APP_PORT hoặc IMAGE_TAG trong file Compose. Chỉ có giá trị được nội suy vào thuộc tính environment hoặc env_file của service mới trở thành biến môi trường của container theo cách đó.

Phân biệt hai giai đoạn giúp tránh lỗi cấu hình như nghĩ rằng đặt DATABASE_URL trong .env sẽ tự động làm ứng dụng nhìn thấy biến đó, hoặc nghĩ rằng file env_file của service sẽ tự động quyết định image tag và port mapping. Nội dung thuộc chương **Cấu hình runtime và quản lý thông tin nhạy cảm** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói, chạy và bảo mật container, quản lý cấu hình, lưu trữ, mạng, tài nguyên và vòng đời triển khai.

## 1. Hai giai đoạn xử lý biến môi trường

Khi triển khai bằng Compose, có thể hình dung quy trình thành hai giai đoạn:

1. **Nội suy cấu hình:** Compose đọc file YAML, lấy giá trị từ môi trường shell và nguồn env phục vụ interpolation, sau đó thay các biểu thức như biến APP_PORT trong cấu hình.
2. **Tạo môi trường container:** sau khi mô hình Compose được xử lý, Compose tạo container và đưa các biến được khai báo qua environment, env_file hoặc nguồn khác vào cấu hình môi trường của container.

Sơ đồ:

~~~mermaid
flowchart TD
    A[Shell environment] --> I[Compose interpolation]
    B[.env hoặc docker compose --env-file] --> I
    C[compose.yaml có biểu thức biến] --> I
    I --> M[Mô hình Compose đã nội suy]
    D[service env_file] --> E[Môi trường service]
    F[service environment] --> E
    M --> E
    E --> G[Container process environment]
~~~

File .env hoặc --env-file ở giai đoạn đầu cung cấp giá trị để Compose dựng mô hình. File env_file trong service ở giai đoạn sau cung cấp biến cho container. Một giá trị từ file nội suy chỉ đi vào container nếu Compose YAML đưa nó vào thuộc tính environment, hoặc nếu nó được truyền qua env_file của service.

### 1.1. Ví dụ phân biệt nhanh

Giả sử thư mục dự án có hai file:

**.env**

~~~dotenv
IMAGE_TAG=1.8.2
APP_PORT=8088
LOG_LEVEL=info
~~~

**runtime.env**

~~~dotenv
DATABASE_HOST=db.internal
DATABASE_NAME=orders
FEATURE_REPORTS=true
~~~

Compose file:

~~~yaml
services:
  app:
    image: "example/orders:${IMAGE_TAG}"
    ports:
      - "${APP_PORT}:8080"
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: ${LOG_LEVEL}
~~~

Kết quả:

- IMAGE_TAG được dùng để tạo tên image mà Compose yêu cầu.
- APP_PORT được dùng để tạo port mapping.
- DATABASE_HOST, DATABASE_NAME và FEATURE_REPORTS được đưa vào môi trường của container qua service env_file.
- LOG_LEVEL được nội suy từ .env rồi đưa vào môi trường container qua environment.

Nếu bỏ thuộc tính environment cho LOG_LEVEL, biến LOG_LEVEL trong file .env không tự động xuất hiện trong container. Nếu bỏ service env_file, các biến DATABASE_* trong runtime.env cũng không được truyền vào container. Đây là điểm phân biệt quan trọng nhất.

## 2. File env dùng để nội suy trong Docker Compose

Compose hỗ trợ file .env mặc định và tùy chọn --env-file để cung cấp giá trị cho quá trình nội suy file Compose. File này thường nằm ở thư mục dự án hoặc được chỉ định rõ trong lệnh chạy.

Ví dụ file .env:

~~~dotenv
APP_IMAGE=registry.example.com/team/orders
IMAGE_TAG=1.8.2
PUBLIC_PORT=8088
WORKER_COUNT=3
~~~

Compose file:

~~~yaml
services:
  app:
    image: "${APP_IMAGE}:${IMAGE_TAG}"
    ports:
      - "${PUBLIC_PORT}:8080"
    deploy:
      replicas: ${WORKER_COUNT}
~~~

Compose đọc giá trị trong .env để nội suy các biểu thức trong YAML. File .env này không phải là danh sách biến tự động được thêm vào container. Nếu ứng dụng cần đọc PUBLIC_PORT hoặc WORKER_COUNT trong tiến trình, phải khai báo chúng trong environment hoặc service env_file một cách rõ ràng.

### 2.1. File mặc định .env

Khi chạy Compose, file .env mặc định được tìm theo quy tắc thư mục dự án và cách gọi Compose. Với dự án đơn giản, file thường nằm cạnh compose.yaml:

~~~text
orders/
├── compose.yaml
├── .env
├── runtime.env
└── src/
~~~

Chạy:

~~~bash
docker compose up -d
~~~

Compose đọc .env để nội suy các biến được tham chiếu trong mô hình. Khi dự án có nhiều file Compose, thay đổi working directory, dùng -f hoặc --project-directory, vị trí file mặc định có thể gây nhầm lẫn. Để triển khai tự động có thể tái lập, nên chỉ định rõ project directory và file env khi cần, rồi kiểm tra mô hình đã render bằng lệnh config.

### 2.2. Chọn file nội suy bằng --env-file

Tùy chọn --env-file của lệnh docker compose chỉ định file chứa biến dùng cho interpolation:

~~~bash
docker compose --env-file ./config/staging.env up -d
~~~

Ví dụ staging.env:

~~~dotenv
APP_IMAGE=registry.example.com/team/orders
IMAGE_TAG=staging-2026.12
PUBLIC_PORT=18088
~~~

Lệnh này chọn staging.env làm nguồn giá trị cho quá trình nội suy Compose. Nó không tương đương với khai báo env_file trong service. Nếu muốn các biến trong staging.env đi vào container, phải đưa chúng vào service environment hoặc service env_file theo thiết kế.

Có thể chỉ định nhiều file --env-file trong các phiên bản Compose hỗ trợ; các file được đọc theo thứ tự và giá trị ở file sau có thể ghi đè giá trị file trước. Biến môi trường của shell vẫn có độ ưu tiên cao trong quá trình nội suy theo quy tắc Compose. Hãy kiểm tra tài liệu phiên bản Compose đang triển khai nếu dùng nhiều file.

### 2.3. Kiểm tra giá trị nội suy

Lệnh sau hiển thị các biến môi trường mà Compose dùng cho interpolation:

~~~bash
docker compose --env-file ./config/staging.env config --environment
~~~

Lệnh config dựng mô hình Compose sau khi nội suy:

~~~bash
docker compose --env-file ./config/staging.env config
~~~

Đầu ra có thể chứa giá trị cấu hình nhạy cảm nếu file Compose nội suy secret vào thuộc tính hoặc hiển thị giá trị môi trường. Không gửi log config lên nơi công khai và không lưu nó như artifact không được bảo vệ.

## 3. File env truyền biến vào container

Có hai cách phổ biến để truyền biến môi trường vào container bằng file.

### 3.1. Docker CLI: docker run --env-file

Lệnh docker run hỗ trợ --env-file:

~~~bash
docker run --rm --env-file ./runtime.env example/orders:1.8.2
~~~

Các cặp KEY=value trong runtime.env được đưa vào môi trường của container. Chương trình bên trong có thể đọc chúng qua API môi trường của ngôn ngữ, chẳng hạn os.environ trong Python, process.env trong Node.js hoặc System.getenv trong Java.

Ví dụ:

~~~dotenv
DATABASE_HOST=db.internal
DATABASE_NAME=orders
LOG_LEVEL=info
~~~

File này có tác động đến môi trường container vì nó được truyền trực tiếp cho docker run. Nó không được dùng để nội suy image name, port mapping hoặc các biểu thức trong một file Compose.

Có thể truyền thêm một biến hoặc ghi đè giá trị bằng tùy chọn -e:

~~~bash
docker run --rm --env-file ./runtime.env -e LOG_LEVEL=debug example/orders:1.8.2
~~~

Giá trị truyền trực tiếp bằng -e được áp dụng cho biến tương ứng của lần chạy đó. Không cần sửa file env chung chỉ để thử một cấu hình tạm thời.

### 3.2. Docker Compose: service env_file

Trong Compose, thuộc tính env_file của service truyền các biến từ file vào môi trường container:

~~~yaml
services:
  app:
    image: example/orders:1.8.2
    env_file:
      - ./runtime.env
~~~

File runtime.env được đọc khi Compose tạo môi trường cho service app. Những biến trong file được cung cấp cho tiến trình trong container. Chúng không tự thay thế biểu thức ở các thuộc tính khác của Compose YAML như image, ports hoặc volumes.

Có thể dùng danh sách nhiều file:

~~~yaml
services:
  app:
    image: example/orders:1.8.2
    env_file:
      - ./runtime-common.env
      - ./runtime-staging.env
~~~

Khi nhiều file có cùng tên biến, giá trị từ file được đọc sau có thể ghi đè giá trị trước theo thứ tự khai báo. Cần xác nhận quy tắc và phiên bản Compose khi dùng các tùy chọn nâng cao của env_file.

### 3.3. environment truyền biến tường minh

Thuộc tính environment khai báo trực tiếp các biến môi trường cho container:

~~~yaml
services:
  app:
    image: example/orders:1.8.2
    environment:
      LOG_LEVEL: info
      FEATURE_REPORTS: "true"
      HTTP_TIMEOUT_SECONDS: "15"
~~~

Giá trị được khai báo trong environment đi vào môi trường container. Có thể dùng dạng mapping hoặc list:

~~~yaml
services:
  app:
    environment:
      - LOG_LEVEL=info
      - HTTP_TIMEOUT_SECONDS=15
~~~

Khi cần nội suy, environment có thể nhận giá trị từ nguồn interpolation:

~~~yaml
services:
  app:
    environment:
      LOG_LEVEL: ${LOG_LEVEL:-info}
      HTTP_TIMEOUT_SECONDS: ${HTTP_TIMEOUT_SECONDS:-15}
~~~

Trong trường hợp này, Compose lấy giá trị LOG_LEVEL và HTTP_TIMEOUT_SECONDS trong môi trường shell hoặc nguồn nội suy rồi đưa kết quả vào container. Khác biệt nằm ở việc thuộc tính environment là cầu nối rõ ràng từ cấu hình Compose sang container.

## 4. So sánh các cơ chế và vị trí sử dụng

| Cơ chế | Công cụ/vị trí | Mục đích chính | Tự động vào container? |
|---|---|---|---|
| .env mặc định | Docker Compose project | Cung cấp giá trị nội suy Compose | Không |
| docker compose --env-file | Tùy chọn CLI Compose | Chọn file biến cho interpolation | Không |
| env_file của service | compose.yaml dưới service | Đưa biến trong file vào container | Có |
| environment của service | compose.yaml dưới service | Khai báo biến trực tiếp hoặc nội suy rồi truyền vào container | Có |
| docker run --env-file | Tùy chọn Docker CLI | Đưa biến từ file vào container | Có |
| docker run -e | Tùy chọn Docker CLI | Đưa hoặc ghi đè một biến cho container | Có |

Một file có thể được dùng cho nhiều mục đích nếu được khai báo ở nhiều vị trí, nhưng không nên dựa vào tên file để suy luận tác dụng. Tác dụng đến từ tùy chọn hoặc thuộc tính cụ thể mà file được gắn vào.

## 5. Quy tắc nội suy trong Compose

Compose hỗ trợ biểu thức biến trong file YAML. Các cú pháp thường dùng:

| Cú pháp | Hành vi |
|---|---|
| ${VAR} | Dùng giá trị VAR; nếu không có giá trị, Compose có thể cảnh báo và thay bằng chuỗi rỗng |
| ${VAR:-default} | Dùng default nếu VAR chưa được đặt hoặc có giá trị rỗng |
| ${VAR-default} | Dùng default nếu VAR chưa được đặt; giá trị rỗng vẫn được giữ |
| ${VAR:?message} | Báo lỗi nếu VAR chưa được đặt hoặc rỗng |
| ${VAR?message} | Báo lỗi nếu VAR chưa được đặt |
| ${VAR:+replacement} | Dùng replacement nếu VAR được đặt và không rỗng |
| ${VAR+replacement} | Dùng replacement nếu VAR được đặt, kể cả giá trị rỗng |

Ví dụ:

~~~yaml
services:
  app:
    image: "example/orders:${IMAGE_TAG:-dev}"
    ports:
      - "${PUBLIC_PORT:-8080}:8080"
    environment:
      DATABASE_HOST: ${DATABASE_HOST:?DATABASE_HOST is required}
~~~

IMAGE_TAG có mặc định dev; PUBLIC_PORT mặc định 8080; DATABASE_HOST bắt buộc phải được cung cấp. Dùng cú pháp bắt buộc giúp cấu hình thất bại sớm thay vì tạo container với giá trị rỗng khó chẩn đoán.

### 5.1. Khác biệt giữa giá trị rỗng và biến chưa đặt

Hai biểu thức VAR:-default và VAR-default không giống nhau:

- Dấu hai chấm trước dấu trừ kiểm tra cả trường hợp biến chưa đặt lẫn biến có giá trị rỗng.
- Không có dấu hai chấm chỉ dùng giá trị mặc định khi biến chưa được đặt.

Ví dụ, nếu LOG_LEVEL được đặt thành chuỗi rỗng:

~~~yaml
environment:
  LOG_LEVEL_A: ${LOG_LEVEL:-info}
  LOG_LEVEL_B: ${LOG_LEVEL-info}
~~~

LOG_LEVEL_A nhận info, còn LOG_LEVEL_B giữ chuỗi rỗng. Khác biệt này hữu ích khi chuỗi rỗng là một giá trị có ý nghĩa trong cấu hình.

### 5.2. Escape dấu dollar

Nếu cần giữ nguyên biểu thức dollar để shell hoặc tiến trình bên trong container xử lý sau này, dùng hai dấu dollar:

~~~yaml
services:
  app:
    command: ["sh", "-c", "echo $${RUNTIME_VALUE}"]
~~~

Compose không nội suy biểu thức được escape theo cách thông thường; một dấu dollar được giữ lại trong giá trị đầu ra để shell xử lý ở giai đoạn chạy. Cần chú ý shell form và exec form của command vì chúng quyết định có shell thực thi hay không.

## 6. Định dạng file env

File env thường gồm các dòng KEY=value:

~~~dotenv
DATABASE_HOST=db
DATABASE_PORT=5432
DATABASE_NAME=orders
LOG_LEVEL=info
~~~

Nên dùng tên biến rõ ràng, tránh khoảng trắng không cần thiết và ghi chú cho những biến có đơn vị hoặc quy ước đặc biệt.

### 6.1. Giá trị có dấu cách hoặc ký tự đặc biệt

Trong file .env của Compose, có thể dùng dấu nháy để bao giá trị có khoảng trắng hoặc ký tự cần bảo vệ:

~~~dotenv
APP_DISPLAY_NAME="Orders API"
WELCOME_MESSAGE='Hello from the orders service'
~~~

Quy tắc xử lý dấu nháy, comment, escape và nội suy phụ thuộc loại file env cùng chế độ parser. File .env của Compose và file được dùng bởi Docker CLI không nên được giả định là có toàn bộ quy tắc giống hệt nhau. Hãy dùng định dạng đơn giản KEY=value khi cần tính tương thích rộng, và kiểm tra parser của đúng công cụ.

### 6.2. File env không phải file shell script

File env không nên chứa lệnh shell như:

~~~bash
export DATABASE_HOST=db
DATABASE_HOST=$(discover-db)
source ./other-file
~~~

Đây là cú pháp shell, không phải định dạng env portable. Docker và Compose đọc file theo parser riêng; họ không chạy file đó như một script shell. Hãy chuẩn bị giá trị trước bằng hệ thống triển khai hoặc script có kiểm soát rồi cung cấp file KEY=value.

### 6.3. File env cho service và biến nội suy có parser khác nhau

Compose có thể hỗ trợ các thuộc tính nâng cao cho env_file theo phiên bản, chẳng hạn format raw để chuyển giá trị gần như nguyên văn và không nội suy nội dung file theo quy tắc thông thường. Một số thuộc tính khác như required cũng chỉ có trên các phiên bản Compose mới.

Nếu dùng tính năng theo phiên bản, hãy xác nhận phiên bản Docker Compose của CI và production. Với dự án cần tương thích nhiều môi trường, ưu tiên cú pháp cơ bản hoặc khóa phiên bản Compose rõ ràng.

## 7. Thứ tự ưu tiên giá trị

Có hai nhóm ưu tiên cần tách riêng: ưu tiên khi Compose nội suy YAML và ưu tiên khi xây dựng môi trường container.

### 7.1. Ưu tiên cho interpolation

Giá trị từ môi trường shell của tiến trình chạy Compose thường có ưu tiên cao hơn file .env hoặc file được chọn bằng --env-file. Vì vậy, một biến tồn tại trong shell có thể ghi đè giá trị bạn mong đợi từ file.

Ví dụ:

~~~bash
export IMAGE_TAG=local-test
docker compose --env-file ./config/staging.env config
~~~

Nếu staging.env đặt IMAGE_TAG=staging-2026.12, biến IMAGE_TAG đã export trong shell có thể được Compose dùng trước khi đọc giá trị trong file. Kết quả image tag vì vậy có thể là local-test.

Trong CI, hãy kiểm soát các biến được export sẵn trên runner. Khi kết quả interpolation bất ngờ, kiểm tra shell environment cùng file được chọn, không chỉ mở .env.

### 7.2. Ưu tiên cho môi trường container

Trong Compose, giá trị environment được khai báo trực tiếp có thể ghi đè giá trị cùng tên đến từ env_file của service. Các giá trị được nội suy vào environment cũng được tính theo giá trị Compose đã phân giải. Với lệnh one-off docker compose run, tùy chọn -e có thể ghi đè biến cho lần chạy đó.

Ví dụ:

~~~yaml
services:
  app:
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: debug
~~~

Nếu runtime.env chứa LOG_LEVEL=info, container nhận LOG_LEVEL=debug vì environment khai báo tường minh có độ ưu tiên cao hơn env_file của service.

Với Docker CLI:

~~~bash
docker run --rm --env-file ./runtime.env -e LOG_LEVEL=debug example/orders:1.8.2
~~~

Giá trị truyền bằng -e được dùng cho biến LOG_LEVEL của container trong lần chạy này.

### 7.3. Không trộn hai bảng ưu tiên

Một file có thể tham gia interpolation hoặc truyền biến vào container tùy cách khai báo. Thứ tự ưu tiên của interpolation không phải thứ tự ưu tiên khi Compose tạo môi trường container. Khi debug, trước tiên xác định biến đang sai ở giai đoạn nào:

- Nếu image, port hoặc volume path sai, kiểm tra interpolation.
- Nếu tiến trình trong container không nhìn thấy biến, kiểm tra environment và service env_file.
- Nếu giá trị trong container khác file env, kiểm tra environment, env_file và biến override lúc chạy.

## 8. Ví dụ hoàn chỉnh cho môi trường staging

Cấu trúc dự án:

~~~text
orders/
├── compose.yaml
├── .env
├── env/
│   ├── staging.compose.env
│   └── staging.runtime.env
└── app/
~~~

File env phục vụ interpolation:

~~~dotenv
APP_IMAGE=registry.example.com/team/orders
IMAGE_TAG=staging-2026.12
PUBLIC_PORT=18088
LOG_LEVEL=info
~~~

File env truyền vào container:

~~~dotenv
DATABASE_HOST=orders-db.internal
DATABASE_PORT=5432
DATABASE_NAME=orders_staging
FEATURE_REPORTS=true
~~~

Compose file:

~~~yaml
services:
  app:
    image: "${APP_IMAGE}:${IMAGE_TAG}"
    ports:
      - "${PUBLIC_PORT:-8080}:8080"
    env_file:
      - ./env/staging.runtime.env
    environment:
      LOG_LEVEL: ${LOG_LEVEL:-info}
      APP_ENV: staging
    restart: unless-stopped
~~~

Chạy:

~~~bash
docker compose --env-file ./env/staging.compose.env up -d
~~~

Trong cấu hình này:

- APP_IMAGE và IMAGE_TAG quyết định image được pull hoặc chạy.
- PUBLIC_PORT quyết định cổng host được ánh xạ tới cổng 8080 của container.
- DATABASE_HOST, DATABASE_PORT, DATABASE_NAME và FEATURE_REPORTS được truyền qua service env_file.
- LOG_LEVEL được nội suy rồi truyền vào container qua environment.
- APP_ENV được khai báo trực tiếp trong Compose và đi vào container.

Nếu muốn ứng dụng cũng đọc PUBLIC_PORT, phải thêm biến đó vào environment hoặc runtime env file. Nếu muốn đổi image tag mà không thay file Compose, cập nhật file interpolation hoặc biến shell theo quy trình triển khai.

## 9. Ví dụ hoàn chỉnh với Docker CLI

Không dùng Compose, Docker CLI có thể truyền biến từ file bằng --env-file:

~~~text
orders-cli/
├── runtime.env
└── app/
~~~

runtime.env:

~~~dotenv
APP_ENV=production
LOG_LEVEL=warn
DATABASE_HOST=orders-db.internal
DATABASE_PORT=5432
~~~

Chạy container:

~~~bash
docker run -d --name orders --env-file ./runtime.env -p 8080:8080 example/orders:1.8.2
~~~

Trong lệnh này, runtime.env truyền biến cho container. Docker CLI không dùng file đó để thay thế tag image hoặc port mapping trong chính câu lệnh. Nếu muốn chọn image tag động, shell hoặc script triển khai phải chuẩn bị giá trị và dựng lệnh phù hợp; đó là một bước khác với --env-file.

## 10. Xác minh biến ở đúng giai đoạn

Khi debug, không nên chỉ xem nội dung file env. Hãy xác minh cả mô hình Compose đã nội suy và môi trường thực tế của container.

### 10.1. Xem biến dùng cho interpolation

~~~bash
docker compose --env-file ./env/staging.compose.env config --environment
~~~

Lệnh này giúp xác nhận Compose đang nhìn thấy biến nào trong môi trường interpolation. Đầu ra có thể chứa giá trị nhạy cảm, cần được bảo vệ.

### 10.2. Xem cấu hình Compose sau nội suy

~~~bash
docker compose --env-file ./env/staging.compose.env config
~~~

Kiểm tra trường image, ports, volumes và các thuộc tính environment đã được thay thế. Lưu ý lệnh config hiển thị mô hình cấu hình, không phải bằng chứng rằng một container đã được tạo với đúng giá trị.

### 10.3. Xem môi trường trong container

Có thể xem các biến của container đang chạy:

~~~bash
docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' orders
~~~

Hoặc dùng lệnh trong container:

~~~bash
docker exec orders printenv
~~~

Không phải image nào cũng có printenv hoặc shell. Nếu image tối giản, dùng docker inspect hoặc endpoint chẩn đoán an toàn của ứng dụng. Tránh in toàn bộ môi trường vào log công khai vì có thể chứa password, token hoặc connection string.

### 10.4. Kiểm tra giá trị ứng dụng thực sự sử dụng

Container có thể nhận biến đúng nhưng ứng dụng vẫn dùng giá trị mặc định vì:

- Tên biến sai chính tả hoặc sai chữ hoa/chữ thường.
- Framework yêu cầu tiền tố hoặc cấu trúc tên khác.
- Ứng dụng đọc file cấu hình khác và ưu tiên file đó.
- Giá trị có kiểu không đúng, ví dụ chuỗi false bị code xử lý như chuỗi truthy.
- Tiến trình không được restart sau khi cấu hình thay đổi.

Nên có health check hoặc endpoint chẩn đoán chỉ hiển thị các cấu hình không nhạy cảm, chẳng hạn APP_ENV và LOG_LEVEL. Không tạo endpoint trả toàn bộ biến môi trường.

## 11. Quản lý bảo mật cho env file

Env file thuận tiện cho cấu hình nhưng không phải kho bí mật. Giá trị được truyền vào container thường có thể xem qua metadata của container bởi người có quyền truy cập Docker API hoặc daemon. Biến môi trường cũng có thể bị lộ qua log, crash dump, diagnostic endpoint hoặc tiến trình con.

Các nguyên tắc nên áp dụng:

- Không commit file chứa password, API token, private key hoặc connection string thật vào Git.
- Đặt file runtime env ngoài build context nếu Dockerfile không cần nó.
- Dùng .dockerignore để tránh đưa file env vào context và image một cách vô tình.
- Giới hạn quyền đọc file trên host cho tài khoản triển khai.
- Dùng secret manager hoặc cơ chế secrets của nền tảng cho dữ liệu nhạy cảm.
- Không in toàn bộ environment vào log CI hoặc log ứng dụng.
- Không truyền secret qua build ARG hoặc ghi vào ENV của image.
- Xoay vòng credential nếu file env bị lộ.

### 11.1. Phân biệt cấu hình và secret

Những giá trị như APP_ENV, LOG_LEVEL, số worker hoặc port thường là cấu hình không nhạy cảm. Password database, API token, private key và credential proxy là secret.

Compose secrets có thể mount nội dung secret thành file trong container theo hỗ trợ của runtime:

~~~yaml
services:
  app:
    image: example/orders:1.8.2
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Trong container, secret thường được cung cấp tại đường dẫn dưới /run/secrets theo tên secret. Ứng dụng cần được cấu hình để đọc file đó. Khả năng bảo vệ secret của Compose local phụ thuộc nguồn secret và quyền truy cập host; không nên mặc định nó có cùng mô hình mã hóa và quản trị như secret manager hoặc Docker Swarm secrets.

### 11.2. Không đưa runtime env file vào image

Dockerfile không nên COPY runtime.env hoặc .env chứa cấu hình triển khai vào image. Image nên có thể được dùng ở nhiều môi trường; cấu hình được cấp lúc chạy.

Có thể thêm quy tắc ignore:

~~~text
.env
.env.*
runtime.env
env/*.runtime.env
secrets/
*.pem
*.key
~~~

Chỉ dùng các pattern phù hợp với cấu trúc dự án. Nếu build thực sự cần một file mẫu không chứa secret, giữ file mẫu riêng như .env.example và không dùng nó để chứa giá trị production.

## 12. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Container không thấy biến trong .env | .env đang chỉ phục vụ interpolation | Thêm biến vào environment hoặc service env_file |
| Image tag không thay đổi dù sửa runtime.env | Service env_file không dùng cho interpolation image | Cập nhật file interpolation hoặc shell environment |
| Port mapping rỗng hoặc sai | Biến interpolation chưa được cung cấp hoặc bị shell ghi đè | Kiểm tra config --environment và giá trị shell |
| Service không nhận biến từ env_file | Đường dẫn tương đối sai hoặc file không được khai báo cho service | Kiểm tra Compose file và project directory |
| Giá trị container khác file env | environment hoặc override lúc chạy có độ ưu tiên cao hơn | Kiểm tra tất cả nguồn cấu hình container |
| File env chứa export nhưng biến không xuất hiện | Parser env không chạy file như shell script | Dùng dòng KEY=value |
| Giá trị có dấu cách bị cắt hoặc đổi | Dùng sai quy tắc quote của parser | Kiểm tra cú pháp và phiên bản công cụ |
| CI và máy local nội suy khác nhau | Shell runner có biến cùng tên | Kiểm tra environment của tiến trình Compose |
| Secret xuất hiện trong inspect hoặc log | Secret được truyền dưới dạng environment hoặc bị in ra | Chuyển sang secret mount/secret manager và hạn chế log |

## 13. Quy trình tổ chức file env

Một dự án có thể dùng cách tổ chức:

~~~text
orders/
├── compose.yaml
├── .env.example
├── env/
│   ├── development.compose.env
│   ├── staging.compose.env
│   ├── development.runtime.env
│   └── staging.runtime.env
├── secrets/
└── .dockerignore
~~~

Quy ước:

- File có hậu tố compose.env chứa giá trị phục vụ interpolation như image tag, port và số replica.
- File có hậu tố runtime.env chứa biến ứng dụng cần nhận khi container chạy.
- File .env.example chỉ chứa tên biến và giá trị mẫu không nhạy cảm.
- File secrets được quản lý ngoài Git và ngoài build context.
- Tên file và đường dẫn được khai báo tường minh trong lệnh hoặc Compose file.

Tên hậu tố là quy ước dự án, không phải tên đặc biệt mà Docker tự hiểu. Tác dụng vẫn do vị trí khai báo --env-file, env_file hoặc environment quyết định.

### 13.1. Chạy theo môi trường

Development:

~~~bash
docker compose --env-file ./env/development.compose.env up -d
~~~

Staging:

~~~bash
docker compose --env-file ./env/staging.compose.env up -d
~~~

Mỗi Compose env file chọn image tag, port hoặc các tham số nội suy phù hợp môi trường. File runtime tương ứng được khai báo trong service env_file hoặc được cấp qua secret/config mechanism riêng.

Không nên đặt mọi giá trị của mọi môi trường vào một file duy nhất rồi dựa vào người vận hành nhớ ghi đè đúng biến. Tách nguồn theo mục đích giúp giảm lỗi nhầm staging và production.

## 14. Checklist trước khi triển khai

- Đã xác định file nào phục vụ interpolation và file nào truyền biến vào container.
- File interpolation được chỉ định bằng .env mặc định hoặc docker compose --env-file.
- File runtime được khai báo bằng service env_file, environment hoặc docker run --env-file.
- Không giả định .env tự động xuất hiện trong container.
- Đã kiểm tra giá trị shell có thể ghi đè file interpolation.
- Đã kiểm tra environment có thể ghi đè service env_file.
- Biểu thức bắt buộc dùng cú pháp báo lỗi khi thiếu giá trị quan trọng.
- Đường dẫn file env tương đối được xác định từ đúng working/project directory.
- File env dùng cú pháp KEY=value thay vì shell script.
- File runtime không bị COPY vào image.
- Secret được quản lý qua cơ chế phù hợp và không in vào log.
- Đã kiểm tra mô hình bằng docker compose config và kiểm tra container bằng docker inspect.
- Giá trị ứng dụng sử dụng đã được xác minh qua kiểm thử an toàn.

## 15. Nguyên tắc kết luận

Hãy nhớ phân biệt **nguồn biến để Compose nội suy cấu hình** với **nguồn biến được truyền vào môi trường container**. File .env mặc định và docker compose --env-file phục vụ giai đoạn Compose dựng mô hình; service env_file, service environment và docker run --env-file phục vụ giai đoạn tạo môi trường tiến trình trong container. Một giá trị từ file nội suy chỉ đi vào container khi được ánh xạ rõ ràng qua cấu hình service.

Tách file theo mục đích, kiểm soát thứ tự ưu tiên, xác minh mô hình đã nội suy và môi trường container thực tế. Dùng env file cho cấu hình không nhạy cảm, quản lý secret bằng cơ chế phù hợp và tránh đưa file runtime vào image. Cách tổ chức này giúp cấu hình triển khai rõ ràng, dễ tái lập và ít nhầm lẫn giữa build, compose model và runtime.
