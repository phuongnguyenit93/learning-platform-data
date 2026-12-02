# Thứ tự ưu tiên cấu hình và cách xác định giá trị ứng dụng thực nhận

Trong chương **Cấu hình runtime và quản lý thông tin nhạy cảm**, cấu hình thường đi qua nhiều lớp trước khi trở thành giá trị mà ứng dụng sử dụng: giá trị mặc định trong mã nguồn, file cấu hình, biến môi trường trong image, biến được truyền lúc chạy container, cấu hình từ Docker Compose hoặc nền tảng điều phối, và tham số dòng lệnh. Nếu không hiểu thứ tự ưu tiên, một giá trị có vẻ đã được cập nhật trong file vẫn có thể bị một nguồn khác ghi đè.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, ứng dụng được đóng gói thành image và chạy trong những môi trường khác nhau. Image nên chứa chương trình cùng các mặc định an toàn; cấu hình theo môi trường được đưa vào lúc triển khai. Người vận hành cần truy vết được giá trị cuối cùng, biết nguồn nào đã cung cấp nó và xác minh ứng dụng thực sự nhận giá trị đó. Việc này đặc biệt quan trọng với endpoint, cổng, feature flag, giới hạn tài nguyên, thông tin kết nối và secret.

## 1. Cấu hình đi qua nhiều lớp

Một ứng dụng container có thể nhận cấu hình từ nhiều nguồn:

- Giá trị mặc định được viết trong mã nguồn.
- File cấu hình được đóng gói trong image.
- Biến môi trường được khai báo bằng ENV trong Dockerfile.
- Tham số lúc tạo container như docker run -e hoặc --env-file.
- Cấu hình service trong Docker Compose.
- File được mount từ host hoặc secret/config store.
- Tham số dòng lệnh truyền vào tiến trình.
- Cấu hình được lấy động từ dịch vụ bên ngoài khi ứng dụng khởi động hoặc trong lúc chạy.

Không có một thứ tự ưu tiên chung cho mọi ứng dụng. Docker và Compose quyết định môi trường của container được tạo như thế nào; framework và chính ứng dụng quyết định cách kết hợp environment, file cấu hình, command-line argument và giá trị mặc định.

Vì vậy, cần tách hai câu hỏi:

1. **Container nhận những đầu vào nào?** Đây là phần thuộc Docker, Compose hoặc nền tảng điều phối.
2. **Ứng dụng chọn giá trị nào từ các đầu vào đó?** Đây là phần thuộc cơ chế cấu hình của ứng dụng.

Một biến môi trường có thể tồn tại trong container nhưng ứng dụng không đọc biến đó. Ngược lại, ứng dụng có thể đọc file được mount và ưu tiên file đó hơn environment variable. Chỉ xem docker inspect hoặc printenv chưa đủ để kết luận giá trị nghiệp vụ cuối cùng.

## 2. Phân biệt cấu hình build-time và runtime

Một lỗi phổ biến là nhầm dữ liệu được dùng khi build image với cấu hình được dùng khi container chạy.

### 2.1. ARG là đầu vào build

Dockerfile có thể khai báo ARG:

~~~dockerfile
FROM alpine:3.20

ARG BUILD_VERSION=dev
RUN echo "Building version: $BUILD_VERSION"

CMD ["sh", "-c", "echo container started"]
~~~

ARG được dùng trong quá trình build. Giá trị có thể được truyền bằng:

~~~bash
docker build --build-arg BUILD_VERSION=1.2.0 -t example/app:1.2.0 .
~~~

ARG không tự động trở thành biến môi trường của tiến trình trong container. Nếu ứng dụng cần một giá trị lúc runtime, hãy khai báo ENV hoặc truyền biến lúc tạo container.

Không dùng ARG để truyền password, token hoặc private key. Build argument có thể xuất hiện trong metadata, lịch sử build hoặc thông tin cache tùy cách sử dụng và công cụ. Hãy dùng secret mount dành cho build khi một bước build cần credential.

### 2.2. ENV là mặc định trong image

Dockerfile có thể khai báo ENV:

~~~dockerfile
FROM eclipse-temurin:21-jre

ENV APP_PORT=8080
ENV APP_PROFILE=default

WORKDIR /app
COPY app.jar /app/app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Các giá trị ENV được lưu trong cấu hình image và được kế thừa khi tạo container. Chúng là mặc định runtime, có thể được ghi đè bằng biến môi trường khi tạo container.

Ví dụ:

~~~bash
docker run --rm example/app:1.0
docker run --rm -e APP_PORT=9090 example/app:1.0
~~~

Container đầu tiên nhận APP_PORT=8080 từ image. Container thứ hai nhận APP_PORT=9090 từ tham số runtime.

### 2.3. Bảng phân biệt

| Nguồn | Thời điểm áp dụng | Có tự thành environment runtime? |
|---|---|---|
| ARG | Build image | Không, trừ khi được dùng để tạo ENV hoặc dữ liệu khác |
| ENV | Định nghĩa image và runtime | Có |
| docker run -e | Tạo container | Có |
| docker run --env-file | Tạo container | Có |
| Compose environment | Tạo service container | Có |
| File được mount | Khi container chạy | Không tự động; ứng dụng phải đọc file |
| Tham số command/entrypoint | Khi tiến trình khởi chạy | Không phải environment; ứng dụng phải phân tích tham số |
| Secret mount | Khi container chạy | Không tự động thành environment; ứng dụng đọc file hoặc provider tương ứng |

Thiết kế rõ build-time và runtime giúp cùng một image có thể chạy ở development, staging và production với cấu hình khác nhau mà không phải build lại image cho từng môi trường.

## 3. Thứ tự ưu tiên ở lớp Docker

Khi image có ENV và người tạo container truyền biến cùng tên, giá trị runtime được ưu tiên.

Ví dụ Dockerfile:

~~~dockerfile
FROM alpine:3.20
ENV APP_MODE=image-default
CMD ["sh", "-c", "printf 'APP_MODE=%s\\n' \"$APP_MODE\""]
~~~

Build image:

~~~bash
docker build -t config-demo:1.0 .
~~~

Chạy theo mặc định:

~~~bash
docker run --rm config-demo:1.0
~~~

Kết quả:

~~~text
APP_MODE=image-default
~~~

Ghi đè khi tạo container:

~~~bash
docker run --rm -e APP_MODE=staging config-demo:1.0
~~~

Kết quả:

~~~text
APP_MODE=staging
~~~

Có thể dùng env file:

~~~text
APP_MODE=testing
LOG_LEVEL=debug
~~~

~~~bash
docker run --rm --env-file ./app.env config-demo:1.0
~~~

Trong ví dụ này, APP_MODE từ app.env thay thế giá trị mặc định trong image.

### 3.1. Truyền biến không ghi giá trị

Docker CLI cho phép truyền tên biến mà không chỉ định giá trị:

~~~bash
docker run --rm -e APP_MODE config-demo:1.0
~~~

Docker lấy giá trị APP_MODE từ môi trường của tiến trình Docker client nếu biến đó được đặt. Nếu biến không tồn tại trong môi trường client, kết quả có thể là biến không được đặt trong container.

Điều này khác với:

~~~bash
docker run --rm -e APP_MODE= config-demo:1.0
~~~

Cách thứ hai đặt biến APP_MODE thành chuỗi rỗng. Ứng dụng có thể phân biệt ba trạng thái: không có biến, biến có giá trị rỗng và biến có giá trị cụ thể. Cần xác định chính sách fallback cho từng trạng thái.

### 3.2. Nhiều env file

Docker CLI hỗ trợ truyền nhiều file:

~~~bash
docker run --rm \
  --env-file ./base.env \
  --env-file ./production.env \
  example/app:1.0
~~~

Khi cùng một biến xuất hiện nhiều lần, giá trị được khai báo sau có thể ghi đè giá trị trước theo thứ tự xử lý của CLI. Biến truyền trực tiếp bằng -e cũng có thể ghi đè giá trị từ env file.

Để tránh phụ thuộc vào trí nhớ của người vận hành, nên quy định rõ file nền, file theo môi trường và biến override có chủ đích. Không để nhiều file cùng định nghĩa một biến quan trọng mà không có quy tắc ưu tiên được ghi lại.

## 4. Thứ tự ưu tiên trong Docker Compose

Compose có thêm một lớp xử lý: nó nội suy biến trong file Compose trước khi tạo container. Cần phân biệt biến dùng để **nội suy cấu hình Compose** với biến thực sự được đưa vào môi trường container.

### 4.1. File .env chủ yếu phục vụ nội suy

Ví dụ file .env ở thư mục dự án:

~~~dotenv
IMAGE_TAG=1.4.0
APP_PORT=8080
~~~

File Compose:

~~~yaml
services:
  api:
    image: example/api:$IMAGE_TAG
    ports:
      - "$APP_PORT:8080"
~~~

Compose dùng IMAGE_TAG và APP_PORT để tạo cấu hình image và port mapping. Điều đó không có nghĩa mọi biến trong .env tự động xuất hiện bên trong container.

Muốn đưa biến vào container, khai báo environment hoặc env_file:

~~~yaml
services:
  api:
    image: example/api:$IMAGE_TAG
    env_file:
      - ./app.env
    environment:
      APP_MODE: production
      LOG_LEVEL: info
~~~

Ở đây, app.env và environment mới là các nguồn cấu hình môi trường của container. File .env được dùng để nội suy các biểu thức trong Compose, trừ khi được tham chiếu rõ ràng qua env_file hoặc environment.

### 4.2. Thứ tự ưu tiên phổ biến

Khi cùng một biến được cung cấp từ nhiều nguồn Compose, quy tắc ưu tiên thường được hiểu theo thứ tự cao xuống thấp như sau:

1. Giá trị truyền trực tiếp qua docker compose run -e cho lệnh run một lần.
2. Giá trị environment hoặc env_file được nội suy từ shell hay nguồn interpolation của Compose.
3. Giá trị khai báo trong environment của service.
4. Giá trị trong env_file của service.
5. Giá trị ENV mặc định trong image.

Chi tiết có thể khác theo cách khai báo, phiên bản Compose và lệnh đang dùng. Hãy xem kết quả cấu hình đã được Compose phân giải và kiểm tra môi trường của container thực tế.

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./app.env
    environment:
      APP_MODE: compose
      LOG_LEVEL: info
~~~

Nếu app.env có:

~~~dotenv
APP_MODE=file
LOG_LEVEL=debug
CACHE_ENABLED=true
~~~

container nhận:

- APP_MODE=compose vì environment của service ghi đè env_file.
- LOG_LEVEL=info vì environment ghi đè env_file.
- CACHE_ENABLED=true vì chỉ có trong env_file, không bị nguồn cao hơn ghi đè.

Nếu image khai báo ENV APP_MODE=image, giá trị Compose vẫn được ưu tiên.

### 4.3. Override cho một lần chạy

Lệnh:

~~~bash
docker compose run -e APP_MODE=diagnostic api
~~~

cung cấp override cho container được tạo bởi lệnh compose run. Nó hữu ích khi chạy một tác vụ kiểm tra hoặc command tạm thời.

Đây không phải thay đổi vĩnh viễn file Compose. Lần docker compose up tiếp theo vẫn dùng cấu hình service được khai báo trong project.

### 4.4. Xem cấu hình Compose đã nội suy

Dùng:

~~~bash
docker compose config
~~~

Lệnh này hiển thị mô hình Compose sau khi nội suy và hợp nhất các file cấu hình. Nó giúp phát hiện biến chưa được thay thế, đường dẫn sai hoặc cấu hình service không như mong đợi.

Tuy nhiên, output có thể chứa giá trị nhạy cảm nếu chúng được khai báo trực tiếp trong cấu hình. Không đưa output đầy đủ vào ticket công khai, log CI hoặc chat không được kiểm soát. Khi chia sẻ kết quả, hãy che password, token, private endpoint và dữ liệu nhạy cảm.

## 5. Thứ tự ưu tiên bên trong ứng dụng

Sau khi container được tạo, ứng dụng vẫn có thể nhận nhiều nguồn cấu hình. Ví dụ một ứng dụng có:

- Mặc định trong mã nguồn.
- application.yaml được đóng gói trong image.
- File cấu hình mount tại runtime.
- Environment variables.
- Command-line arguments.
- Cấu hình từ remote config service.

Thứ tự ưu tiên giữa các nguồn này phụ thuộc framework và cách ứng dụng được viết. Một mô hình thường gặp là:

~~~text
Giá trị mặc định trong mã nguồn
             |
             v
File cấu hình mặc định trong image
             |
             v
File cấu hình theo môi trường được mount
             |
             v
Environment variables
             |
             v
Command-line arguments
             |
             v
Giá trị cuối ứng dụng sử dụng
~~~

Đây chỉ là mô hình minh họa, không phải quy tắc chung của mọi framework. Một số framework đặt file cấu hình ngoài image cao hơn environment; một số cho command-line arguments ưu tiên cao nhất; một số ứng dụng tự đọc file sau khi đã bind environment và ghi đè giá trị.

Không được suy ra thứ tự từ tên file hoặc từ cách một framework khác hoạt động. Hãy đọc tài liệu cấu hình của framework và xác minh trong ứng dụng đang triển khai.

### 5.1. Ví dụ cấu hình ứng dụng Java

Một ứng dụng Java có thể nhận tham số:

~~~bash
java -jar app.jar --server.port=9090
~~~

Hoặc đọc environment:

~~~text
SERVER_PORT=8080
~~~

Nếu framework hỗ trợ ánh xạ SERVER_PORT thành server.port và command-line argument được ưu tiên hơn environment, ứng dụng sẽ lắng nghe cổng 9090. Nhưng kết quả cuối cùng vẫn phụ thuộc framework, thứ tự property source và mã khởi tạo của ứng dụng.

Trong Spring Boot, command-line properties thông thường có độ ưu tiên cao hơn environment variables và application config data. Tuy nhiên, các profile, import, property source tùy chỉnh hoặc code tự ghi đè có thể làm kết quả phức tạp hơn. Khi dùng framework cụ thể, hãy xác minh theo phiên bản và cấu hình thực tế.

### 5.2. Ví dụ ứng dụng tự đọc file

Giả sử container có:

~~~text
APP_MODE=production
~~~

và file mount:

~~~yaml
mode: maintenance
~~~

Nếu code ứng dụng đọc file sau khi lấy APP_MODE rồi gán mode từ file vào cùng đối tượng cấu hình, giá trị cuối có thể là maintenance. Docker không quyết định thứ tự này; đó là logic trong ứng dụng.

Vì vậy, cần biết không chỉ nguồn nào có mặt mà còn thời điểm và thứ tự ứng dụng nạp chúng.

## 6. File cấu hình được mount và đường dẫn runtime

Một cách phổ biến để cung cấp cấu hình là mount file từ host hoặc volume vào container.

Ví dụ:

~~~bash
docker run -d \
  --name api \
  --mount type=bind,source=/srv/catalog/config,target=/app/config,readonly \
  example/api:1.0
~~~

Ứng dụng có thể đọc /app/config/application.yaml. Mount readonly ngăn tiến trình container ghi thay đổi trở lại nguồn mount theo đường dẫn đó.

Cần kiểm tra:

- Đường dẫn source trên host có tồn tại và đúng nội dung không.
- Target trong container có đúng với đường dẫn ứng dụng đọc không.
- Quyền đọc file có phù hợp với user chạy container không.
- Mount có che khuất file cấu hình được đóng gói trong image không.
- Ứng dụng đọc file lúc startup hay theo dõi thay đổi trong lúc chạy.

### 6.1. Mount có thể che khuất nội dung trong image

Nếu image chứa /app/config/default.yaml và bind mount một thư mục rỗng vào /app/config, file mặc định trong image bị che khuất trong lúc container chạy.

Ứng dụng có thể báo thiếu file dù file vẫn tồn tại trong image layer. Hãy kiểm tra mount target khi chẩn đoán cấu hình không được đọc.

### 6.2. Thay file trên host không bảo đảm ứng dụng tự cập nhật

Bind mount cho phép container nhìn thấy dữ liệu tại đường dẫn mount theo cơ chế filesystem. Nhưng ứng dụng có thể chỉ đọc file một lần khi startup. Nếu file thay đổi sau đó, ứng dụng không nhất thiết tự nạp lại.

Một số framework hỗ trợ reload, watcher hoặc refresh endpoint; số khác cần restart/recreate container. Phải kiểm tra cơ chế reload của ứng dụng trước khi dựa vào cập nhật file nóng.

## 7. Giá trị rỗng, không tồn tại và giá trị mặc định

Ba trạng thái cấu hình thường bị nhầm lẫn:

| Trạng thái | Ví dụ | Ý nghĩa có thể có |
|---|---|---|
| Không được đặt | Không có APP_MODE trong environment | Ứng dụng dùng fallback hoặc báo lỗi |
| Chuỗi rỗng | APP_MODE= | Biến tồn tại nhưng không có nội dung |
| Giá trị cụ thể | APP_MODE=production | Ứng dụng nhận chuỗi production |

Ứng dụng cần quy định rõ cách xử lý từng trạng thái. Ví dụ:

- Nếu không có biến, dùng mặc định.
- Nếu biến rỗng, từ chối khởi động vì cấu hình thiếu.
- Nếu biến có giá trị, xác thực và sử dụng.

Hoặc một ứng dụng có thể xem chuỗi rỗng tương đương không được đặt. Đây là quyết định ở tầng ứng dụng, không nên để các thành viên tự suy đoán.

### 7.1. Boolean và kiểu dữ liệu

Environment variables luôn là chuỗi. Ứng dụng cần parse và xác thực kiểu dữ liệu.

Ví dụ:

~~~dotenv
FEATURE_ENABLED=false
HTTP_TIMEOUT_SECONDS=5
MAX_CONNECTIONS=40
~~~

Các lỗi phổ biến:

- Đọc chuỗi false như một giá trị truthy vì code chỉ kiểm tra biến có tồn tại.
- Parse số thất bại nhưng âm thầm dùng 0.
- Nhầm đơn vị milliseconds với seconds.
- Không giới hạn giá trị âm hoặc giá trị vượt ngưỡng.
- Chấp nhận giá trị không hợp lệ rồi lỗi ở một thời điểm muộn.

Hãy parse cấu hình một lần trong giai đoạn khởi động, kiểm tra kiểu, phạm vi và quan hệ giữa các giá trị. Nếu cấu hình bắt buộc sai, ứng dụng nên báo lỗi rõ ràng và dừng với mã thoát phù hợp thay vì tiếp tục ở trạng thái không xác định.

## 8. Xác định giá trị ứng dụng thực nhận

Để biết ứng dụng đang dùng giá trị nào, cần quan sát theo từng lớp. Không nên chỉ kiểm tra file nguồn rồi kết luận.

### 8.1. Kiểm tra cấu hình image

Xem ENV mặc định trong image:

~~~bash
docker image inspect example/api:1.0
~~~

Có thể lọc trường cấu hình:

~~~bash
docker image inspect --format '{{json .Config.Env}}' example/api:1.0
~~~

Kết quả cho biết các biến được lưu trong cấu hình image. Nó không phản ánh override khi container được tạo hoặc giá trị ứng dụng cuối cùng sau khi xử lý file và command-line arguments.

### 8.2. Kiểm tra cấu hình container

Xem biến môi trường đã gắn vào container:

~~~bash
docker inspect --format '{{json .Config.Env}}' api
~~~

Trường Config.Env phản ánh environment được cấu hình cho container. Đây là nơi hữu ích để kiểm tra giá trị từ image và runtime đã được hợp nhất.

Lưu ý: output có thể chứa password hoặc token. Không hiển thị hoặc lưu output nguyên vẹn nếu container có secret trong environment. Chỉ truy vấn biến không nhạy cảm hoặc dùng cách lọc và che giá trị.

### 8.3. Kiểm tra environment của tiến trình

Có thể xem environment của tiến trình chính trong container:

~~~bash
docker exec api printenv APP_MODE
docker exec api printenv LOG_LEVEL
~~~

Lệnh docker exec khởi chạy một tiến trình mới trong container và cho nó kế thừa environment của container, trừ khi có override riêng cho lệnh exec. Kết quả này hữu ích để kiểm tra biến mà một tiến trình mới nhìn thấy.

Tuy nhiên, nó không chứng minh tiến trình ứng dụng hiện tại đã đọc lại hoặc đang sử dụng đúng giá trị đó. Nếu ứng dụng đọc cấu hình khi startup, environment của tiến trình hiện tại là snapshot tại thời điểm tiến trình được tạo.

Không chạy printenv không tham số trên production nếu environment chứa secret. Chỉ truy vấn tên biến cần kiểm tra và che giá trị nhạy cảm.

### 8.4. Kiểm tra tham số tiến trình

Xem command và entrypoint của container:

~~~bash
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' api
~~~

Tham số dòng lệnh có thể ghi đè environment hoặc file cấu hình trong ứng dụng. Cần kiểm tra command thực tế, wrapper script và cách entrypoint xây dựng lệnh chạy.

Nếu entrypoint shell tự tạo tham số từ environment, giá trị cuối có thể khác giá trị nhìn thấy trong Config.Env.

### 8.5. Kiểm tra qua ứng dụng

Cách đáng tin cậy nhất là cung cấp cơ chế quan sát cấu hình đã parse ở tầng ứng dụng, ví dụ:

- Endpoint nội bộ chỉ hiển thị cấu hình không nhạy cảm.
- Log startup ghi tên nguồn cấu hình và giá trị đã chuẩn hóa.
- Diagnostic command in cấu hình hiệu lực đã che secret.
- Metric hoặc trạng thái cho biết profile, mode và phiên bản cấu hình đang hoạt động.

Không tạo endpoint công khai trả toàn bộ configuration object. Không ghi password, token, private key, connection string đầy đủ hoặc dữ liệu cá nhân vào log.

Một báo cáo cấu hình tốt có thể hiển thị:

~~~text
APP_MODE=production        source=environment
HTTP_PORT=8080             source=default
FEATURE_X_ENABLED=false    source=mounted-file
DATABASE_PASSWORD=[REDACTED] source=secret-file
~~~

Nguồn và giá trị phải được lấy từ đối tượng cấu hình sau khi ứng dụng đã giải quyết precedence, không chỉ tổng hợp từ các file đầu vào.

## 9. Thay đổi cấu hình có cần tạo lại container không?

Khi container được tạo, Docker thiết lập environment cho tiến trình. Sửa file .env trên host hoặc thay biến trong shell sau đó không tự thay đổi environment của tiến trình đang chạy.

Các trường hợp thường gặp:

| Thay đổi | Có tự cập nhật tiến trình đang chạy? |
|---|---|
| Sửa file .env dùng để nội suy Compose | Không |
| Sửa giá trị environment trong Compose | Không, cần tạo lại container |
| Chạy docker exec -e | Chỉ ảnh hưởng tiến trình exec được tạo bởi lệnh đó |
| Sửa ENV trong Dockerfile | Cần build image mới và tạo container mới |
| Sửa file bind mount | Container có thể nhìn thấy file mới, nhưng ứng dụng phải hỗ trợ reload |
| Thay secret/config mount | Phụ thuộc loại mount và cơ chế cập nhật của nền tảng; ứng dụng vẫn cần đọc lại |
| Gửi signal reload | Chỉ có tác dụng nếu ứng dụng hỗ trợ signal đó |

### 9.1. Recreate container sau khi đổi environment

Với Compose:

~~~bash
docker compose up -d --force-recreate api
~~~

Lệnh này tạo lại container theo cấu hình hiện tại. Cần bảo đảm dữ liệu bền vững nằm trong volume hoặc storage độc lập, vì writable layer của container cũ sẽ không được chuyển sang container mới.

Có thể dùng:

~~~bash
docker compose config
docker compose up -d api
~~~

Compose thường nhận ra thay đổi cấu hình và tạo lại service container khi cần. --force-recreate buộc tạo lại ngay cả khi Compose không nhận diện khác biệt. Hãy chọn lệnh theo mục tiêu và kiểm tra tác động tới các service phụ thuộc.

### 9.2. Không dùng docker exec -e để sửa ứng dụng đang chạy

Ví dụ:

~~~bash
docker exec -e LOG_LEVEL=debug api printenv LOG_LEVEL
~~~

Lệnh trên tạo một tiến trình printenv mới với LOG_LEVEL=debug. Nó không thay đổi environment của tiến trình API đang chạy và không sửa cấu hình container.

Để thay đổi cấu hình của ứng dụng, hãy cập nhật nguồn cấu hình có thẩm quyền rồi reload theo cơ chế ứng dụng hỗ trợ hoặc tạo lại container.

## 10. Cấu hình và secret trong Docker Compose

Compose có thể cung cấp cấu hình không nhạy cảm qua environment hoặc file mount, và có thể cấp secret dưới dạng file trong những môi trường hỗ trợ.

Ví dụ dùng file cấu hình:

~~~yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./config/runtime.env
    volumes:
      - type: bind
        source: ./config/application.yaml
        target: /app/config/application.yaml
        read_only: true
~~~

Ví dụ khai báo secret:

~~~yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Ứng dụng đọc secret từ file được mount theo vị trí mà Compose cung cấp. Với Compose local, cần hiểu rõ cách triển khai và bảo vệ file nguồn trên host; không nên giả định mọi tính năng secret local có cùng mô hình bảo vệ như Docker Swarm hoặc secret manager của nền tảng điều phối.

Không đặt secret trực tiếp trong file Compose được commit vào repository. File secret nguồn cần có quyền truy cập hạn chế, được quản lý vòng đời và không bị đưa vào build context.

## 11. Cấu hình trong nền tảng điều phối

Khi chạy trên Kubernetes hoặc nền tảng điều phối khác, một lớp cấu hình nữa xuất hiện. Ví dụ Kubernetes có ConfigMap và Secret.

### 11.1. Environment từ ConfigMap và Secret

Pod có thể đưa dữ liệu từ ConfigMap hoặc Secret vào environment:

~~~yaml
env:
  - name: APP_MODE
    value: production
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: api-config
        key: log-level
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: api-secret
        key: database-password
~~~

Các biến được thiết lập cho container khi Pod được tạo. Nếu ConfigMap hoặc Secret thay đổi, environment của container đang chạy không tự cập nhật. Thường cần rollout/restart Pod để tiến trình mới nhận giá trị mới.

### 11.2. Mount ConfigMap hoặc Secret thành file

Kubernetes cũng có thể mount ConfigMap hoặc Secret thành volume. Nội dung file có thể được cập nhật theo cơ chế của kubelet, nhưng ứng dụng cần hỗ trợ đọc lại file. Một số kiểu mount như subPath có hành vi cập nhật khác và thường không nhận cập nhật nội dung theo cách volume directory thông thường.

Nếu ứng dụng chỉ đọc file một lần khi startup, hãy dùng rollout hoặc cơ chế reload rõ ràng sau khi cấu hình thay đổi.

### 11.3. Nguồn nào có quyền ưu tiên?

Kubernetes quyết định giá trị được đưa vào environment hoặc filesystem của container. Ứng dụng tiếp tục quyết định thứ tự ưu tiên giữa environment, file cấu hình và command-line arguments.

Không nên giả định ConfigMap luôn cao hơn Secret hoặc file luôn cao hơn environment. Nếu hai nguồn cùng ánh xạ tới một property, quy tắc nằm ở cách khai báo Pod và framework ứng dụng.

## 12. Xác thực và chuẩn hóa cấu hình khi startup

Ứng dụng nên xử lý cấu hình tập trung thay vì đọc biến môi trường tùy tiện ở nhiều nơi trong code.

Một quy trình startup phù hợp:

1. Nạp các nguồn cấu hình được hỗ trợ.
2. Áp dụng thứ tự ưu tiên đã xác định.
3. Parse kiểu dữ liệu.
4. Kiểm tra giá trị bắt buộc.
5. Kiểm tra miền giá trị và quan hệ giữa các property.
6. Chuẩn hóa giá trị như URL, path, duration hoặc enum.
7. Tạo đối tượng cấu hình bất biến hoặc có quy tắc cập nhật rõ ràng.
8. Log nguồn cấu hình và giá trị không nhạy cảm.
9. Chỉ bắt đầu nhận traffic khi cấu hình hợp lệ.

Ví dụ kiểm tra:

~~~text
HTTP_PORT phải là số nguyên trong khoảng 1..65535
HTTP_TIMEOUT phải lớn hơn 0
APP_MODE thuộc dev, staging hoặc production
DATABASE_URL phải có scheme và hostname hợp lệ
DATABASE_PASSWORD phải được cung cấp từ secret source
~~~

Nếu cấu hình không hợp lệ, ứng dụng nên dừng sớm và đưa ra thông báo cụ thể về tên property, nguồn hoặc lỗi parse. Không đưa giá trị secret vào thông báo lỗi.

### 12.1. Không âm thầm fallback với cấu hình bắt buộc

Giả sử DATABASE_HOST bị thiếu. Nếu ứng dụng tự động dùng localhost, container có thể khởi động nhưng kết nối database thất bại về sau. Điều này làm lỗi khó tìm hơn.

Với cấu hình bắt buộc, nên fail fast. Với cấu hình tùy chọn, có thể dùng mặc định an toàn và ghi nhận rõ việc fallback.

### 12.2. Phân biệt cấu hình và secret

Cấu hình thông thường có thể gồm cổng, profile, log level, feature flag và timeout. Secret gồm password, token, private key và credential.

Không nên dùng cùng một cách quản lý cho cả hai. Secret cần quyền truy cập chặt, mã hóa khi lưu/truyền, audit và quy trình rotate. Environment variable có thể tiện nhưng thường dễ xuất hiện trong inspect, dump hoặc diagnostic output. Khi phù hợp, dùng secret file hoặc secret manager.

## 13. Quy trình truy vết một giá trị bị sai

Giả sử API lắng nghe cổng 8080 dù file Compose đặt APP_PORT=9090. Hãy truy vết theo thứ tự:

1. **Xác định property ứng dụng đọc:** ứng dụng dùng APP_PORT, SERVER_PORT hay một tên khác?
2. **Kiểm tra mặc định trong code:** có giá trị fallback 8080 không?
3. **Kiểm tra file cấu hình:** application.yaml có đặt port 8080 không?
4. **Kiểm tra image ENV:** image có ENV APP_PORT hoặc SERVER_PORT không?
5. **Kiểm tra cấu hình Compose đã phân giải:** environment, env_file và interpolation có đúng không?
6. **Kiểm tra container Config.Env:** container thực tế có nhận 9090 không?
7. **Kiểm tra command/entrypoint:** có tham số --server.port=8080 hoặc script ghi đè không?
8. **Kiểm tra property source trong ứng dụng:** framework đang ưu tiên nguồn nào?
9. **Kiểm tra listener thực tế:** ứng dụng đang bind cổng nào?
10. **Xác minh sau recreate/reload:** tiến trình mới đã nhận cấu hình mới chưa?

Các lệnh hỗ trợ:

~~~bash
docker compose config
docker inspect --format '{{json .Config.Env}}' api
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' api
docker exec api printenv APP_PORT
docker logs --tail 100 api
~~~

Các lệnh inspect có thể làm lộ secret. Hãy chỉ chạy phần truy vấn cần thiết, không chia sẻ output thô và xóa/che giá trị nhạy cảm trước khi đưa vào hệ thống ghi nhận sự cố.

### 13.1. Kiểm tra cổng thực sự đang lắng nghe

Environment có thể báo APP_PORT=9090 nhưng ứng dụng vẫn bind 8080 vì đọc property khác hoặc tham số dòng lệnh ghi đè.

Nếu image có công cụ phù hợp:

~~~bash
docker exec api ss -lnt
~~~

Hoặc kiểm tra endpoint từ đúng network namespace. Kết quả listener và request thực tế mới xác nhận cổng đang được sử dụng.

### 13.2. Ghi nhận nguồn cấu hình

Một ứng dụng có thể cung cấp diagnostic report:

~~~text
Property: http.port
Effective value: 9090
Source: command-line argument
Validation: passed
Sensitive: no
~~~

Đối với secret:

~~~text
Property: database.password
Effective value: [REDACTED]
Source: mounted secret file
Validation: passed
Sensitive: yes
~~~

Báo cáo nên thể hiện nguồn, trạng thái validation và việc che giá trị. Đây là cách hiệu quả để phân biệt cấu hình đã được truyền với cấu hình ứng dụng thực sự chọn.

## 14. Các lỗi thường gặp

**Sửa .env nhưng container vẫn dùng giá trị cũ.** File .env được dùng cho nội suy Compose; container đang chạy không tự nhận environment mới. Kiểm tra cách khai báo và recreate container.

**Nhầm .env với env_file.** .env thường cung cấp biến nội suy cho Compose; env_file đưa biến vào environment của service.

**ENV trong Dockerfile luôn thắng runtime.** Biến truyền lúc tạo container có thể ghi đè ENV mặc định trong image.

**ARG được dùng như runtime variable.** ARG chỉ thuộc build scope trừ khi được chuyển sang ENV hoặc dữ liệu khác.

**Biến tồn tại nhưng ứng dụng không dùng.** Ứng dụng có thể đọc tên property khác, ưu tiên file hoặc command-line argument, hoặc chỉ đọc environment lúc startup.

**Đổi biến bằng docker exec -e để sửa tiến trình chính.** Override chỉ dành cho tiến trình exec mới, không sửa environment của tiến trình đang chạy.

**File mount đã đổi nhưng ứng dụng vẫn dùng giá trị cũ.** Ứng dụng có thể chỉ đọc file khi startup và chưa hỗ trợ reload.

**Không phân biệt biến rỗng và biến không tồn tại.** Fallback có thể hoạt động sai hoặc cấu hình bắt buộc bị bỏ qua.

**In toàn bộ environment để debug.** Output có thể chứa credential. Chỉ kiểm tra biến cần thiết và che secret.

**Secret được ghi vào Dockerfile ENV hoặc image layer.** Secret có thể bị lưu trong image metadata/layer và lộ qua inspect hoặc registry. Dùng secret management phù hợp.

**Tạo container mới nhưng mất dữ liệu.** Writable layer bị thay mới. Dữ liệu cần giữ phải nằm trong volume hoặc storage độc lập.

**Compose config hiển thị secret trong CI log.** Cấu hình đã nội suy có thể chứa giá trị nhạy cảm. Che output và giới hạn quyền truy cập log.

## 15. Bài thực hành: truy vết cấu hình từ image tới ứng dụng

Bài thực hành dùng một container Alpine để quan sát cách Docker hợp nhất ENV trong image với giá trị runtime. Cần có Docker Engine hoặc Docker Desktop.

### 15.1. Tạo Dockerfile

~~~dockerfile
FROM alpine:3.20

ENV APP_MODE=image
ENV LOG_LEVEL=warn

CMD ["sh", "-c", "printf 'APP_MODE=%s\\nLOG_LEVEL=%s\\n' \"$APP_MODE\" \"$LOG_LEVEL\""]
~~~

Build:

~~~bash
docker build -t config-precedence-lab:1.0 .
~~~

### 15.2. Chạy với mặc định image

~~~bash
docker run --rm config-precedence-lab:1.0
~~~

Kết quả:

~~~text
APP_MODE=image
LOG_LEVEL=warn
~~~

### 15.3. Override bằng -e

~~~bash
docker run --rm \
  -e APP_MODE=staging \
  -e LOG_LEVEL=info \
  config-precedence-lab:1.0
~~~

Kết quả:

~~~text
APP_MODE=staging
LOG_LEVEL=info
~~~

### 15.4. Override bằng env file

Tạo app.env:

~~~dotenv
APP_MODE=testing
LOG_LEVEL=debug
~~~

Chạy:

~~~bash
docker run --rm --env-file ./app.env config-precedence-lab:1.0
~~~

Kết quả phản ánh giá trị trong file env.

### 15.5. Kiểm tra cấu hình container

Chạy container nền:

~~~bash
docker run -d \
  --name config-check \
  -e APP_MODE=production \
  config-precedence-lab:1.0
~~~

Container có thể thoát ngay sau khi in cấu hình. Với bài thực hành cần giữ container để inspect, có thể dùng image lab khác với tiến trình sleep hoặc thêm command phù hợp.

Xem image default và container config:

~~~bash
docker image inspect --format '{{json .Config.Env}}' config-precedence-lab:1.0
docker inspect --format '{{json .Config.Env}}' config-check
~~~

So sánh hai kết quả để nhận biết giá trị trong image và giá trị sau khi tạo container. Không dùng cách này để in secret trong môi trường thật.

Dọn tài nguyên:

~~~bash
docker rm -f config-check
~~~

## 16. Quy trình thiết kế thứ tự ưu tiên cấu hình

Khi xây dựng ứng dụng container, nhóm có thể áp dụng quy trình sau:

1. Liệt kê property cần cấu hình và phân loại bắt buộc/tùy chọn.
2. Xác định nguồn có thẩm quyền cho từng property.
3. Quy định thứ tự ưu tiên giữa mặc định, file, environment, command line và remote config.
4. Tách ARG build-time khỏi ENV runtime.
5. Giữ image có mặc định an toàn, không chứa secret theo môi trường.
6. Đưa cấu hình theo môi trường qua environment hoặc file mount có kiểm soát.
7. Quản lý secret qua secret manager hoặc secret mount phù hợp.
8. Parse, validate và chuẩn hóa cấu hình ở startup.
9. Ghi log tên nguồn và giá trị không nhạy cảm.
10. Cung cấp diagnostic an toàn để xem giá trị hiệu lực.
11. Xác định cấu hình nào cần restart/recreate và cấu hình nào hỗ trợ reload.
12. Thử nghiệm các trường hợp biến thiếu, rỗng, bị override và sai kiểu.
13. Kiểm tra lại sau triển khai bằng listener, health check và hành vi ứng dụng.

Nên quản lý tên biến thống nhất giữa Dockerfile, Compose, pipeline và ứng dụng. Nếu một property có nhiều alias, hãy xác định alias nào được ưu tiên và có thời hạn loại bỏ alias cũ.

## 17. Checklist xác định giá trị ứng dụng thực nhận

- [ ] Đã phân biệt ARG build-time và ENV runtime.
- [ ] Đã xác định mặc định được lưu trong image.
- [ ] Đã kiểm tra biến được truyền bằng docker run hoặc Compose.
- [ ] Đã phân biệt .env nội suy với env_file của service.
- [ ] Đã xem cấu hình Compose sau khi nội suy.
- [ ] Đã xác định file cấu hình được mount và thứ tự ứng dụng đọc file.
- [ ] Đã kiểm tra command, entrypoint và tham số dòng lệnh.
- [ ] Đã đọc quy tắc precedence của framework thực tế.
- [ ] Đã phân biệt biến không tồn tại, chuỗi rỗng và giá trị cụ thể.
- [ ] Đã parse và validate kiểu dữ liệu cùng miền giá trị.
- [ ] Đã xác định thay đổi nào cần reload hoặc recreate container.
- [ ] Đã kiểm tra giá trị hiệu lực từ tầng ứng dụng.
- [ ] Diagnostic và log đã che secret.
- [ ] Secret không được lưu trong Dockerfile, image layer hoặc output CI.
- [ ] Đã xác minh hành vi sau triển khai bằng kiểm tra chức năng thực tế.

## 18. Kết luận

Thứ tự ưu tiên cấu hình có ít nhất hai lớp: Docker/Compose quyết định environment và file được cung cấp cho container; ứng dụng hoặc framework quyết định nguồn nào thắng khi kết hợp các đầu vào đó. ENV trong image là mặc định runtime, biến được truyền khi tạo container có thể ghi đè nó, còn ARG chủ yếu phục vụ build. File .env của Compose thường dùng cho nội suy; env_file và environment mới đưa biến vào service.

Muốn xác định giá trị ứng dụng thực nhận, hãy truy vết từ image, cấu hình Compose, container environment, command/entrypoint, file mount đến property source trong ứng dụng. Xác minh giá trị sau khi parse, kiểm tra listener hoặc hành vi thực tế và ghi nhận nguồn cấu hình mà không làm lộ secret. Quy tắc precedence được tài liệu hóa, validation lúc startup và diagnostic an toàn giúp cùng một image chạy nhất quán qua nhiều môi trường mà vẫn kiểm soát được cấu hình runtime.
