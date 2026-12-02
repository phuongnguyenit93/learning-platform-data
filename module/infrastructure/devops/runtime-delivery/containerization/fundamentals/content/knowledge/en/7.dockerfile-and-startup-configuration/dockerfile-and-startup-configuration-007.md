# Vai trò của ENTRYPOINT, CMD và cách ghi đè khi chạy

## 1. Mục tiêu và phạm vi

Dockerfile mô tả cách đóng gói ứng dụng thành image. Khi container được tạo từ image, runtime cần biết tiến trình nào sẽ khởi chạy và những đối số mặc định nào được truyền cho tiến trình đó. Hai chỉ thị quan trọng để cấu hình hành vi này là **ENTRYPOINT** và **CMD**.

ENTRYPOINT xác định chương trình chính mà image được thiết kế để chạy. CMD cung cấp lệnh mặc định hoặc các đối số mặc định cho chương trình đó. Khi chạy container, người vận hành có thể thay đổi CMD bằng cách truyền lệnh hoặc đối số sau tên image; trong trường hợp cần thay cả chương trình chính, có thể dùng tùy chọn --entrypoint.

Bài học thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học cũng thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. ENTRYPOINT và CMD là cầu nối giữa image đã build với tiến trình thực tế khi container bắt đầu chạy.

Sau bài học, người học có thể:

- Giải thích mục đích của ENTRYPOINT và CMD.
- Phân biệt exec form với shell form.
- Dự đoán lệnh thực tế được chạy khi kết hợp ENTRYPOINT, CMD và đối số của docker run.
- Ghi đè lệnh mặc định hoặc chương trình chính khi chạy container.
- Thiết kế Dockerfile có hành vi khởi chạy rõ ràng, nhận signal đúng và dễ vận hành.

## 2. ENTRYPOINT và CMD giải quyết hai vai trò khác nhau

### 2.1. ENTRYPOINT xác định chương trình chính

ENTRYPOINT xác định executable hoặc chương trình chính mà container sẽ khởi chạy. Nó thể hiện mục đích của image. Ví dụ:

- Image API có thể luôn khởi chạy server.
- Image worker có thể luôn khởi chạy tiến trình tiêu thụ message.
- Image công cụ dòng lệnh có thể luôn khởi chạy một CLI, còn người dùng truyền subcommand hoặc tham số.
- Image xử lý ảnh có thể khởi chạy chương trình chuyển đổi ảnh, còn đối số xác định tệp đầu vào và đầu ra.

Nếu image được thiết kế để luôn chạy một chương trình cụ thể, ENTRYPOINT giúp cố định chương trình đó trong cấu hình image.

### 2.2. CMD cung cấp mặc định

CMD có ba cách dùng phổ biến:

1. Khai báo lệnh mặc định nếu image không có ENTRYPOINT.
2. Cung cấp các đối số mặc định cho ENTRYPOINT ở exec form.
3. Khai báo lệnh mặc định theo shell form.

Ví dụ, image server có thể khai báo chương trình chính và các đối số mặc định:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
~~~

Khi chạy image mà không truyền thêm đối số, lệnh thực tế tương đương:

~~~bash
java -jar /app/app.jar --server.port=8080
~~~

ENTRYPOINT giữ vai trò chương trình chính; CMD cung cấp đối số mặc định. Khi chạy container với đối số mới, các đối số CMD mặc định được thay thế.

### 2.3. Bảng phân biệt

| Chỉ thị | Vai trò chính | Khi chạy docker run IMAGE | Khi có đối số sau IMAGE |
|---|---|---|---|
| ENTRYPOINT | Chọn chương trình chính | Được thực thi | Với exec form, vẫn chạy và nhận đối số mới |
| CMD | Cung cấp lệnh hoặc đối số mặc định | Được dùng nếu không bị ghi đè | Bị thay bằng đối số do người dùng truyền |
| ENTRYPOINT + CMD | Chương trình chính và tham số mặc định | ENTRYPOINT chạy với các đối số CMD | ENTRYPOINT chạy với đối số mới thay cho CMD |

Có thể xem ENTRYPOINT là hợp đồng về chương trình mà image cung cấp, còn CMD là bộ giá trị mặc định để người dùng có thể thay đổi theo từng lần chạy.

## 3. Exec form và shell form

Cả ENTRYPOINT và CMD đều có thể viết theo exec form hoặc shell form. Cú pháp ảnh hưởng trực tiếp đến cách Docker tạo tiến trình và chuyển đối số.

### 3.1. Exec form

Exec form dùng mảng JSON, mỗi phần tử là một đối số riêng:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
~~~

Docker khởi chạy executable trực tiếp mà không chèn shell mặc định vào giữa. Các phần tử được truyền như những đối số độc lập, vì vậy khoảng trắng trong một đối số được giữ nguyên theo phần tử tương ứng.

Exec form thường là lựa chọn phù hợp cho tiến trình chính của container vì:

- Tiến trình ứng dụng có thể trở thành PID 1 trong PID namespace.
- Signal từ runtime được gửi đến đúng tiến trình chính.
- Không có shell trung gian cần chuyển tiếp signal.
- Việc phân tích đối số rõ ràng và ít phụ thuộc shell.

Exec form không tự thực hiện biến môi trường hoặc command substitution của shell. Ví dụ sau không tự mở rộng biến PORT:

~~~dockerfile
CMD ["app-server", "--port", "$PORT"]
~~~

Ứng dụng sẽ nhận chuỗi $PORT nguyên văn nếu không có thành phần nào khác mở rộng nó. Nếu cần dùng biến môi trường, hãy để ứng dụng đọc biến trực tiếp hoặc gọi shell một cách có chủ đích.

### 3.2. Shell form

Shell form viết lệnh như một chuỗi thông thường:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
CMD java -jar /app/app.jar --server.port=8080
~~~

Trên Linux, shell form thường được thực thi qua /bin/sh -c. Shell phân tích chuỗi lệnh, hỗ trợ một số tính năng như biến môi trường, toán tử shell và chuyển hướng.

Ví dụ:

~~~dockerfile
CMD echo "Starting service on port $PORT"
~~~

Ở đây shell có thể mở rộng biến môi trường PORT khi container chạy.

Shell form có một số hệ quả quan trọng:

- Shell thường trở thành tiến trình chính thay vì executable ứng dụng.
- Signal gửi đến PID 1 có thể không được chuyển tiếp như ứng dụng mong muốn.
- Nếu ENTRYPOINT dùng shell form, CMD và đối số truyền trên docker run sẽ không được ghép theo cách thông thường; chúng bị bỏ qua.
- Cú pháp chuỗi có thể phụ thuộc shell và cần chú ý quoting.

Vì vậy, với server hoặc worker chạy lâu dài, nên ưu tiên exec form. Dùng shell form khi thực sự cần xử lý qua shell và đã thiết kế rõ cách chuyển tiếp signal.

### 3.3. So sánh hai dạng

| Tiêu chí | Exec form | Shell form |
|---|---|---|
| Cú pháp | ["executable", "arg1"] | executable arg1 |
| Shell trung gian | Không mặc định | Có, thường là /bin/sh -c trên Linux |
| Mở rộng biến shell | Không tự động | Có thể thực hiện |
| Chuyển signal | Tiến trình executable nhận signal trực tiếp nếu là PID 1 | Shell có thể giữ PID 1 và không chuyển tiếp signal |
| Ghép đối số docker run | Theo quy tắc ENTRYPOINT/CMD | Bị giới hạn; shell-form ENTRYPOINT bỏ qua CMD và đối số runtime |
| Trường hợp phù hợp | Tiến trình chính, server, worker, CLI | Lệnh ngắn cần cú pháp shell hoặc wrapper có kiểm soát |

## 4. Quy tắc kết hợp ENTRYPOINT và CMD

### 4.1. Không có ENTRYPOINT

Khi chỉ có CMD, CMD xác định lệnh mặc định:

~~~dockerfile
FROM alpine:3.20
CMD ["date"]
~~~

Chạy image:

~~~bash
docker run --rm clock-image
~~~

Docker thực thi date. Nếu truyền lệnh sau tên image:

~~~bash
docker run --rm clock-image echo "Hello from container"
~~~

Lệnh echo thay thế CMD mặc định. Docker không nối echo vào sau date.

### 4.2. ENTRYPOINT exec form cùng CMD exec form

Đây là cách kết hợp phổ biến cho image có chương trình chính cố định và đối số mặc định:

~~~dockerfile
FROM alpine:3.20
ENTRYPOINT ["printf", "%s\n"]
CMD ["Hello from image"]
~~~

Chạy image không có đối số:

~~~bash
docker run --rm message-image
~~~

Lệnh thực tế tương đương:

~~~bash
printf "%s\n" "Hello from image"
~~~

Truyền đối số mới:

~~~bash
docker run --rm message-image "Hello from runtime"
~~~

Lệnh thực tế tương đương:

~~~bash
printf "%s\n" "Hello from runtime"
~~~

Đối số truyền sau tên image thay thế CMD. ENTRYPOINT vẫn được giữ và nhận đối số mới.

### 4.3. ENTRYPOINT exec form cùng CMD dạng danh sách tham số

Một ứng dụng server có thể dùng:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080", "--spring.profiles.active=prod"]
~~~

Khi chạy mặc định, Java nhận cả hai tham số. Khi muốn dùng port khác:

~~~bash
docker run --rm orders-api:1.0 --server.port=9090
~~~

Lệnh runtime thay toàn bộ CMD mặc định. Kết quả tương đương:

~~~bash
java -jar /app/app.jar --server.port=9090
~~~

Tham số profile mặc định --spring.profiles.active=prod không còn được truyền. Nếu muốn giữ profile và chỉ thay port, hãy truyền cả hai đối số cần thiết:

~~~bash
docker run --rm orders-api:1.0 --server.port=9090 --spring.profiles.active=prod
~~~

### 4.4. ENTRYPOINT dạng shell

Ví dụ:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
CMD ["--server.port=8080"]
~~~

Vì ENTRYPOINT dùng shell form, shell chạy chuỗi lệnh. CMD không được ghép thành đối số theo cách exec form; Docker bỏ qua CMD và đối số được truyền sau tên image đối với shell-form ENTRYPOINT.

Nếu cần dùng shell để mở rộng biến hoặc xử lý logic, nên viết script entrypoint và kết thúc bằng exec để thay shell bằng ứng dụng:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["--server.port=8080"]
~~~

Nội dung script:

~~~sh
#!/bin/sh
set -e

APP_HOME=/app
cd "$APP_HOME"

exec java -jar app.jar "$@"
~~~

Script nhận các đối số CMD hoặc đối số runtime qua $@, sau đó dùng exec để thay shell bằng ứng dụng Java. Khi đó ứng dụng trở thành tiến trình chính và nhận signal trực tiếp.

## 5. Ghi đè lệnh khi chạy container

Có hai thao tác khác nhau: ghi đè đối số mặc định CMD và thay thế ENTRYPOINT.

### 5.1. Ghi đè CMD bằng đối số sau tên image

Với image:

~~~dockerfile
ENTRYPOINT ["python", "/app/worker.py"]
CMD ["--queue", "default"]
~~~

Chạy mặc định:

~~~bash
docker run --rm worker-image
~~~

Tương đương:

~~~bash
python /app/worker.py --queue default
~~~

Ghi đè đối số:

~~~bash
docker run --rm worker-image --queue priority
~~~

Tương đương:

~~~bash
python /app/worker.py --queue priority
~~~

Docker giữ ENTRYPOINT và thay CMD bằng phần đối số được truyền sau tên image. Nếu ứng dụng cần nhiều tùy chọn, hãy truyền đầy đủ các tùy chọn cần thiết.

### 5.2. Thay ENTRYPOINT bằng --entrypoint

Khi cần chạy chương trình khác trong image, có thể dùng --entrypoint:

~~~bash
docker run --rm --entrypoint /bin/sh worker-image -c 'ls -la /app'
~~~

Lệnh này thay ENTRYPOINT đã khai báo trong image bằng /bin/sh. Các đối số sau tên image được truyền cho chương trình thay thế, trong ví dụ là -c và chuỗi lệnh.

Tùy chọn --entrypoint thường được dùng để:

- Mở shell phục vụ debug trong image có shell.
- Chạy công cụ kiểm tra hoặc migration.
- Thực hiện một tác vụ bảo trì đặc biệt.
- Kiểm tra filesystem và cấu hình khi ứng dụng chính không khởi động được.

Image tối giản có thể không chứa /bin/sh, bash hoặc các tiện ích như ls. Khi đó cần dùng công cụ có trong image hoặc một image debug phù hợp.

Khi thay ENTRYPOINT, hãy truyền rõ command/arguments cần chạy. Không nên dựa vào việc CMD mặc định sẽ tiếp tục được ghép như khi ENTRYPOINT gốc vẫn còn.

### 5.3. Phân biệt ba cách chạy

Giả sử image có:

~~~dockerfile
ENTRYPOINT ["app"]
CMD ["serve", "--port", "8080"]
~~~

| Lệnh | Chương trình và đối số thực tế |
|---|---|
| docker run my-image | app serve --port 8080 |
| docker run my-image migrate | app migrate |
| docker run my-image serve --port 9090 | app serve --port 9090 |
| docker run --entrypoint sh my-image -c 'echo test' | sh -c 'echo test' |

Cách đọc nhanh: phần sau tên image thay CMD; --entrypoint thay ENTRYPOINT. Cả hai có thể dùng cùng lúc nếu muốn thay cả chương trình chính và đối số.

## 6. ENTRYPOINT và CMD trong các loại image

### 6.1. Image ứng dụng server

Server thường có chương trình chính ổn định, còn tham số có thể thay đổi theo môi trường:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

ENV JAVA_OPTS=""
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
~~~

Trong ví dụ này, ENTRYPOINT chạy Java trực tiếp và CMD cung cấp port mặc định. Lưu ý JAVA_OPTS ở dạng ENV không tự được chèn vào lệnh Java trong exec form. Nếu muốn hỗ trợ JVM options, cần dùng wrapper script hoặc khai báo từng tham số trực tiếp theo thiết kế rõ ràng.

### 6.2. Image CLI

Image CLI thường có ENTRYPOINT là công cụ và CMD là subcommand hoặc tham số mặc định:

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
ENTRYPOINT ["curl"]
CMD ["--help"]
~~~

Chạy mặc định hiển thị trợ giúp:

~~~bash
docker run --rm curl-tool
~~~

Truyền URL để thay CMD:

~~~bash
docker run --rm curl-tool https://example.com
~~~

Cách thiết kế này giúp image hoạt động như một lệnh CLI có thể tái sử dụng trong script hoặc pipeline.

### 6.3. Image worker

Worker thường chạy liên tục và nhận cấu hình queue hoặc concurrency qua đối số:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY worker.py .

ENTRYPOINT ["python", "/app/worker.py"]
CMD ["--queue", "default", "--concurrency", "4"]
~~~

Có thể tạo worker dùng queue khác:

~~~bash
docker run --rm worker-image --queue priority --concurrency 8
~~~

Ứng dụng worker cần xử lý signal dừng để ngừng lấy message mới, hoàn tất hoặc trả lại message đang xử lý và đóng kết nối trước khi runtime hết grace period.

## 7. Ghi đè trong Compose và Kubernetes

Ngoài docker run, các nền tảng triển khai cũng cho phép ghi đè cấu hình khởi chạy.

### 7.1. Docker Compose

Trong Compose, trường entrypoint ghi đè ENTRYPOINT của image; trường command ghi đè CMD của image. Ví dụ:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api:1.0
    command: ["--server.port=9090"]

  migration:
    image: registry.example.com/team/orders-api:1.0
    entrypoint: ["java", "-jar", "/app/app.jar"]
    command: ["--spring.main.web-application-type=none", "db-migrate"]
~~~

Service api giữ chương trình chính của image và thay tham số CMD. Service migration khai báo chương trình chính và tham số riêng. Cú pháp string và list có cách xử lý khác nhau; với lệnh cần kiểm soát đối số chính xác, nên ưu tiên dạng list.

### 7.2. Kubernetes

Trong Pod spec, trường command ghi đè lệnh ENTRYPOINT của image và trường args ghi đè CMD. Nếu không khai báo, Kubernetes dùng cấu hình mặc định trong image.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
spec:
  containers:
    - name: api
      image: registry.example.com/team/orders-api:1.0
      args:
        - "--server.port=9090"
~~~

Ví dụ chỉ khai báo args nên giữ ENTRYPOINT của image và thay CMD. Nếu khai báo command, Kubernetes dùng command mới thay cho ENTRYPOINT. Cần xem command và args như hai phần riêng biệt để tránh vô tình bỏ mất chương trình khởi chạy mặc định.

## 8. Quan sát cấu hình khởi chạy của image và container

### 8.1. Kiểm tra image config

Có thể xem cấu hình Entrypoint và Cmd trong image bằng:

~~~bash
docker image inspect orders-api:1.0
~~~

Trong kết quả JSON, chú ý các trường:

- .Config.Entrypoint: danh sách executable và đối số thuộc ENTRYPOINT.
- .Config.Cmd: lệnh hoặc đối số mặc định thuộc CMD.
- .Config.WorkingDir: thư mục làm việc mặc định.
- .Config.User: user mặc định của tiến trình.
- .Config.Env: biến môi trường mặc định được khai báo trong image.

Có thể truy vấn riêng hai trường khởi chạy:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}}' orders-api:1.0
docker image inspect --format '{{json .Config.Cmd}}' orders-api:1.0
~~~

### 8.2. Kiểm tra cấu hình container sau khi tạo

~~~bash
docker inspect orders-api
~~~

Image config là cấu hình mặc định được đóng gói. Container config phản ánh cấu hình khi tạo container, có thể đã bị ghi đè bởi lệnh chạy hoặc nền tảng triển khai. Khi điều tra lệnh thực tế, cần xem cả hai và trạng thái tiến trình.

Các thông tin hữu ích khác gồm .Path và .Args trong phần State/Container metadata tùy phiên bản Docker, cùng trạng thái, exit code và thời điểm bắt đầu/kết thúc. Có thể dùng:

~~~bash
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' orders-api
~~~

### 8.3. Xem tiến trình trong container

~~~bash
docker top orders-api
~~~

Lệnh này hiển thị tiến trình của container theo góc nhìn host. Nếu image có công cụ ps, có thể xem từ bên trong:

~~~bash
docker exec orders-api ps -ef
~~~

Không phải image production nào cũng có shell hoặc ps. Việc thiếu công cụ debug trong image tối giản là bình thường; có thể dùng docker top, inspect, log hoặc công cụ quan sát của host.

## 9. Những lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Tham số truyền sau tên image không có tác dụng | ENTRYPOINT dùng shell form | Chuyển sang exec form hoặc script wrapper có xử lý đối số |
| Ứng dụng không nhận SIGTERM | Shell trở thành PID 1 và không chuyển tiếp signal | Dùng exec form hoặc kết thúc script bằng exec |
| Biến môi trường xuất hiện nguyên văn $PORT | Dùng exec form và mong shell tự mở rộng biến | Để ứng dụng đọc ENV hoặc dùng shell wrapper có chủ đích |
| Đối số mặc định biến mất khi chạy container | Đối số sau tên image thay toàn bộ CMD | Truyền lại đầy đủ đối số cần giữ |
| Container chạy sai chương trình khi debug | --entrypoint thay chương trình chính | Chỉ dùng khi muốn thay ENTRYPOINT; truyền rõ lệnh và tham số |
| Script entrypoint thoát trước ứng dụng | Script không dùng exec hoặc không chờ tiến trình con | Dùng exec hoặc quản lý tiến trình con bằng init/supervisor |
| Image CLI khó dùng với nhiều subcommand | ENTRYPOINT/CMD không phản ánh đúng giao diện CLI | Đặt ENTRYPOINT là executable, CMD là subcommand mặc định hoặc bỏ CMD nếu không cần |
| Dockerfile có nhiều CMD/ENTRYPOINT | Chỉ chỉ thị cuối cùng cùng loại có hiệu lực | Giữ một CMD và một ENTRYPOINT rõ ràng |

### Lỗi 1: dùng shell form cho server

Dockerfile:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
CMD ["--server.port=8080"]
~~~

Ứng dụng có thể không nhận đối số như dự kiến vì shell-form ENTRYPOINT bỏ qua CMD. Ngoài ra shell có thể giữ vai trò PID 1 và không chuyển tiếp signal đúng cách. Cách sửa phù hợp:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
~~~

### Lỗi 2: nghĩ rằng đối số runtime được nối thêm vào CMD

Image:

~~~dockerfile
ENTRYPOINT ["app"]
CMD ["serve", "--port", "8080"]
~~~

Lệnh:

~~~bash
docker run my-image migrate
~~~

Kết quả là app migrate, không phải app serve --port 8080 migrate. Đối số runtime thay CMD mặc định. Nếu cần các tham số khác, phải truyền đầy đủ theo giao diện ứng dụng.

### Lỗi 3: entrypoint script không thay shell

Script:

~~~sh
#!/bin/sh
set -e
/app/start-server
~~~

Shell vẫn là tiến trình của script và ứng dụng là tiến trình con. Khi script kết thúc hoặc nhận signal, việc chuyển tiếp và chờ tiến trình con phụ thuộc cách script được viết. Nếu ứng dụng cần là PID 1, nên dùng:

~~~sh
#!/bin/sh
set -e
exec /app/start-server "$@"
~~~

## 10. Quy trình thiết kế ENTRYPOINT và CMD

Khi tạo image mới, có thể thực hiện theo các bước:

1. **Xác định loại image:** server, worker, CLI hay image tiện ích dùng cho một tác vụ.
2. **Chọn chương trình chính:** nếu image có một executable chủ đạo, khai báo bằng ENTRYPOINT exec form.
3. **Chọn mặc định hợp lý:** dùng CMD cho tham số mặc định hoặc lệnh mặc định có thể thay thế.
4. **Xác định giao diện ghi đè:** quy định người dùng sẽ truyền đối số nào sau tên image và khi nào cần --entrypoint.
5. **Xử lý biến môi trường:** để ứng dụng đọc ENV hoặc dùng wrapper script nếu cần shell expansion.
6. **Xử lý signal:** bảo đảm tiến trình chính nhận SIGTERM và shutdown có thời hạn; dùng exec trong wrapper.
7. **Kiểm tra cấu hình:** inspect image và container để xác nhận Entrypoint, Cmd, Path và Args.
8. **Thử các trường hợp chạy:** mặc định, ghi đè đối số, thay ENTRYPOINT, chạy lệnh debug và dừng container.

Có thể kiểm thử bằng một bảng tình huống:

| Trường hợp | Câu hỏi cần xác nhận |
|---|---|
| docker run IMAGE | Lệnh mặc định có chạy đúng không? |
| docker run IMAGE ARG... | CMD có bị thay đúng và ENTRYPOINT có nhận đối số không? |
| docker run --entrypoint CMD IMAGE ARG... | Chương trình chính có được thay như mong muốn không? |
| Dùng biến môi trường | Giá trị ENV có đến đúng ứng dụng không? |
| Gửi SIGTERM | Tiến trình chính có nhận signal và kết thúc an toàn không? |
| Chạy dưới Compose/Kubernetes | command/args hoặc entrypoint/command có ghi đè đúng phần cần thiết không? |

## 11. Kết luận

ENTRYPOINT xác định chương trình chính mà image được thiết kế để chạy; CMD cung cấp lệnh hoặc các đối số mặc định. Với ENTRYPOINT exec form kết hợp CMD exec form, Docker chạy ENTRYPOINT và truyền CMD làm tham số. Khi người dùng truyền đối số sau tên image, các đối số mặc định CMD được thay thế. Tùy chọn --entrypoint thay chương trình chính và thường được dùng cho debug hoặc tác vụ đặc biệt.

Exec form thường phù hợp với tiến trình chính vì tránh shell trung gian, giữ cách truyền đối số rõ ràng và giúp signal đến ứng dụng trực tiếp. Shell form hữu ích khi cần cú pháp shell hoặc mở rộng biến, nhưng phải xử lý việc chuyển tiếp signal và ghép đối số. Nếu dùng script entrypoint, nên dùng exec để thay shell bằng ứng dụng.

Thiết kế ENTRYPOINT và CMD tốt giúp image có giao diện khởi chạy nhất quán, dễ ghi đè khi triển khai, dễ debug và dừng an toàn. Hãy kiểm tra cấu hình image lẫn container, thử các trường hợp ghi đè và xác nhận tiến trình chính nhận đúng đối số cùng signal trong môi trường chạy thực tế.
