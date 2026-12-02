# Chạy ứng dụng bằng người dùng không phải root trong image

Trong chương **Bảo mật runtime và giảm quyền của container**, một nguyên tắc quan trọng là chạy tiến trình ứng dụng bằng tài khoản không có quyền root bên trong container. Nhiều image mặc định chạy bằng root nếu Dockerfile không khai báo người dùng khác. Khi ứng dụng bị khai thác, quyền của tiến trình bị xâm nhập sẽ ảnh hưởng trực tiếp tới phạm vi thiệt hại mà kẻ tấn công có thể gây ra.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, container cung cấp cơ chế đóng gói và cô lập tiến trình, nhưng container không tự động biến mọi tiến trình thành người dùng ít quyền. Người xây dựng image phải tạo tài khoản ứng dụng, cấp quyền đúng cho các thư mục cần ghi và khai báo người dùng mặc định bằng chỉ thị USER. Khi triển khai, cần kiểm tra thêm UID/GID, bind mount, volume, capability và cấu hình runtime để bảo đảm tiến trình thực sự chạy với quyền mong muốn.

## 1. Vì sao không nên chạy ứng dụng bằng root?

Trong Linux, root là người dùng có UID 0. Root có quyền quản trị rất rộng trong phạm vi mà kernel và các cơ chế cô lập cho phép. Nếu tiến trình ứng dụng chạy bằng root và bị khai thác, kẻ tấn công có thể có nhiều khả năng hơn để:

- Sửa hoặc xóa file mà tiến trình root có quyền truy cập.
- Thay đổi file cấu hình và dữ liệu của ứng dụng.
- Tạo tiến trình hoặc thay đổi trạng thái runtime.
- Truy cập tài nguyên được mount vào container nếu quyền cho phép.
- Khai thác các capability còn được cấp cho tiến trình.
- Tận dụng lỗ hổng kernel hoặc cấu hình container yếu để tìm cách vượt ranh giới cô lập.

Chạy bằng UID/GID riêng cho ứng dụng giúp giảm quyền truy cập filesystem và giảm phạm vi thao tác của tiến trình khi bị xâm nhập. Đây là một lớp phòng thủ theo nguyên tắc **least privilege**: mỗi tiến trình chỉ có những quyền cần thiết để hoàn thành công việc.

### 1.1. Container root không đồng nghĩa host root trong mọi cấu hình

Trong cấu hình Docker thông thường, UID 0 bên trong container thường được ánh xạ tới root của host theo cách phụ thuộc runtime và user namespace. Các cơ chế như user namespace remapping hoặc rootless Docker có thể ánh xạ UID container sang UID không đặc quyền trên host.

Tuy vậy, không nên dựa vào điều này để chạy ứng dụng bằng root. Một tiến trình root trong container vẫn có quyền rất lớn bên trong namespace, có thể sửa các file root-owned, truy cập tài nguyên được cấp và sử dụng capability được giữ lại. Nếu container có mount nhạy cảm hoặc capability rộng, hậu quả có thể nghiêm trọng hơn.

Chạy ứng dụng bằng người dùng không phải root làm giảm quyền ngay từ trong container và bổ sung một lớp bảo vệ độc lập với cách daemon ánh xạ UID.

### 1.2. Non-root container và rootless Docker là hai khái niệm khác nhau

Hai khái niệm thường bị nhầm:

| Khái niệm | Ý nghĩa |
|---|---|
| Non-root process trong container | Tiến trình ứng dụng có UID khác 0 bên trong container |
| Rootless Docker | Docker daemon và container chạy dưới tài khoản không đặc quyền của host, không cần daemon root thông thường |
| User namespace remapping | UID/GID trong container được ánh xạ sang dải UID/GID khác trên host |

Có thể chạy tiến trình non-root trên Docker daemon thông thường. Cũng có thể chạy container root bên trong rootless Docker; UID 0 đó vẫn bị giới hạn bởi danh tính không đặc quyền của daemon trên host. Các cơ chế này có thể kết hợp nhưng giải quyết những lớp rủi ro khác nhau.

## 2. Dockerfile mặc định chạy bằng người dùng nào?

Nếu Dockerfile không khai báo USER, container thường chạy bằng root theo mặc định của image nền. Ví dụ:

~~~dockerfile
FROM alpine:3.20

WORKDIR /app
COPY app.sh /app/app.sh
CMD ["sh", "/app/app.sh"]
~~~

Nếu image alpine không được cấu hình USER khác, tiến trình khởi chạy sẽ chạy bằng root. Có thể kiểm tra:

~~~bash
docker run --rm example/app:1.0 id
~~~

Kết quả thường có dạng:

~~~text
uid=0(root) gid=0(root)
~~~

Để đặt người dùng mặc định, dùng chỉ thị USER:

~~~dockerfile
USER 10001:10001
~~~

Từ chỉ thị này trở đi, các chỉ thị runtime như CMD và ENTRYPOINT được thực thi bằng UID 10001 và GID 10001, trừ khi cấu hình lúc tạo container ghi đè người dùng.

### 2.1. USER ảnh hưởng giai đoạn nào?

USER trong Dockerfile đặt user và group mặc định cho các lệnh build tiếp theo cùng cấu hình runtime của image. Cần chú ý thứ tự:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S app && adduser -S -G app app

WORKDIR /app
COPY app.sh /app/app.sh

USER app

CMD ["sh", "/app/app.sh"]
~~~

RUN xuất hiện trước USER vẫn chạy với user hiện tại của build stage, thường là root. Sau USER app, các lệnh RUN tiếp theo cũng chạy bằng app. Vì vậy, các thao tác cài package hệ thống, tạo user và thiết lập quyền cần được thực hiện trước khi chuyển sang user ứng dụng, hoặc dùng cơ chế phù hợp nếu build cần quyền cao hơn.

Một Dockerfile rõ ràng thường thực hiện các bước chuẩn bị filesystem bằng root, chuyển quyền sở hữu cho tài khoản ứng dụng, rồi đặt USER gần cuối stage runtime.

## 3. Tạo user và group dành riêng cho ứng dụng

Không nên dùng tài khoản chung như root hoặc tài khoản có quyền quản trị rộng cho nhiều workload. Tạo một user và group riêng cho ứng dụng giúp xác định rõ quyền sở hữu file và giới hạn truy cập.

Có thể dùng UID/GID cố định, ví dụ 10001, để quyền sở hữu dễ dự đoán giữa các lần build. UID/GID cần được chọn sao cho không xung đột với tài khoản đã có trong image và phù hợp chính sách của môi trường triển khai.

### 3.1. Debian hoặc Ubuntu base image

Ví dụ:

~~~dockerfile
FROM debian:bookworm-slim

RUN groupadd --system --gid 10001 app \
    && useradd --system \
       --uid 10001 \
       --gid app \
       --home-dir /nonexistent \
       --no-create-home \
       --shell /usr/sbin/nologin \
       app

WORKDIR /app
COPY app.jar /app/app.jar

RUN install -d -o 10001 -g 10001 /var/lib/app /var/log/app

USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong ví dụ:

- groupadd tạo group app có GID 10001.
- useradd tạo user app có UID 10001 và group chính app.
- --no-create-home tránh tạo home directory không cần thiết.
- /usr/sbin/nologin hạn chế việc dùng tài khoản này để đăng nhập shell theo cơ chế hệ thống.
- install -d tạo thư mục và đặt owner/group ngay khi tạo.
- USER 10001:10001 đặt danh tính mặc định khi container chạy.

Tên shell nologin và đường dẫn có thể khác giữa các distro. Với image tối giản hoặc distroless, có thể không có shell hay file passwd đầy đủ; khi đó cần chọn cách tạo user phù hợp với base image.

### 3.2. Alpine base image

Alpine sử dụng các tiện ích quản lý tài khoản khác:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app

WORKDIR /app
COPY app.sh /app/app.sh

RUN install -d -o 10001 -g 10001 /var/lib/app /var/log/app

USER 10001:10001

CMD ["/bin/sh", "/app/app.sh"]
~~~

Các tùy chọn -S, -D, -H và -G của adduser/addgroup có semantics theo Alpine BusyBox. Không sao chép nguyên lệnh useradd từ Debian sang Alpine hoặc ngược lại.

### 3.3. Chọn UID/GID cố định hay theo môi trường?

UID/GID cố định giúp:

- File trong volume có owner nhất quán.
- Quyền truy cập bind mount dễ thiết lập trước.
- Quy trình backup/restore dễ giữ metadata.
- Các image build lặp lại có danh tính ứng dụng ổn định.

Một số nền tảng có thể cấp UID động hoặc yêu cầu image chạy với arbitrary UID. Khi đó, image không nên phụ thuộc vào tên user cụ thể hoặc giả định UID luôn bằng 10001. Thiết kế cần dựa vào quyền group, thư mục ghi được hoặc cơ chế permission của nền tảng.

Không chọn UID 0 để giải quyết xung đột quyền file. Hãy điều chỉnh ownership, group hoặc mount permission đúng với mô hình triển khai.

## 4. Cấp quyền filesystem trước khi chuyển sang USER

Một nguyên nhân phổ biến khiến ứng dụng không chạy được sau khi chuyển sang non-root là thư mục cần ghi vẫn thuộc root và không cho user ứng dụng ghi.

Ví dụ sai:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S app && adduser -S -G app app

WORKDIR /app
COPY app.jar /app/app.jar

USER app
CMD ["java", "-jar", "/app/app.jar"]
~~~

Nếu ứng dụng cần tạo file trong /app, nhưng thư mục được tạo bởi root và không có quyền ghi cho app, ứng dụng có thể gặp Permission denied.

### 4.1. Chỉ cấp quyền ghi cho đường dẫn thực sự cần thiết

Ví dụ:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && install -d -o 10001 -g 10001 /app /var/lib/app /var/log/app /tmp/app

WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar

USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Thư mục /app, /var/lib/app, /var/log/app và /tmp/app thuộc user ứng dụng. Các thư mục hệ thống khác vẫn có thể giữ quyền root-owned và chỉ đọc.

Không dùng chmod -R 777 /app để khắc phục lỗi permission. Quyền 777 cho mọi user có thể đọc, ghi và thực thi tùy loại file, làm tăng khả năng sửa file hoặc chèn nội dung ngoài ý muốn.

### 4.2. Dùng COPY --chown

Docker hỗ trợ đặt owner/group khi sao chép file vào image:

~~~dockerfile
COPY --chown=10001:10001 app.jar /app/app.jar
COPY --chown=10001:10001 config/ /app/config/
~~~

Có thể dùng tên user/group nếu chúng tồn tại trong image tại thời điểm COPY được thực hiện:

~~~dockerfile
COPY --chown=app:app app.jar /app/app.jar
~~~

Dùng UID/GID số giúp giảm phụ thuộc vào file /etc/passwd và /etc/group trong một số image tối giản. Nếu dùng tên, builder cần phân giải được tên user/group trong stage đích.

COPY --chown tránh phải chạy một lệnh chown riêng sau khi copy, đồng thời giúp Dockerfile thể hiện rõ ownership mong muốn.

### 4.3. Không cấp quyền ghi toàn bộ filesystem

Ứng dụng thường chỉ cần ghi vào một số đường dẫn:

| Đường dẫn | Quyền thường phù hợp |
|---|---|
| Binary hoặc JAR ứng dụng | Chỉ đọc và thực thi nếu cần |
| File cấu hình đóng gói | Chỉ đọc |
| Thư mục dữ liệu ứng dụng | Đọc/ghi cho user ứng dụng |
| Thư mục log | Đọc/ghi nếu ứng dụng ghi file log tại đây |
| Thư mục cache hoặc temp | Đọc/ghi với giới hạn phù hợp |
| Thư mục hệ thống | Không cho ứng dụng ghi nếu không cần |

Tách dữ liệu runtime khỏi binary giúp image dễ chuyển sang read-only root filesystem và giảm nguy cơ ứng dụng tự sửa mã hoặc cấu hình trong lúc chạy.

## 5. Đặt USER đúng vị trí trong Dockerfile

Một Dockerfile thực tế thường có thứ tự:

1. Chọn base image.
2. Cài dependency cần thiết.
3. Tạo group và user ứng dụng.
4. Tạo các thư mục runtime.
5. Copy artifact và cấu hình với ownership phù hợp.
6. Đặt quyền file cần thiết.
7. Khai báo USER.
8. Khai báo ENTRYPOINT hoặc CMD.

Ví dụ:

~~~dockerfile
FROM eclipse-temurin:21-jre

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home app \
    && install -d -o 10001 -g 10001 /app /var/lib/app

WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar

ENV APP_HOME=/app

USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

USER được đặt sau các bước cần quyền quản trị. Sau đó tiến trình Java mặc định chạy bằng UID/GID 10001.

EXPOSE chỉ mô tả cổng ứng dụng dự kiến lắng nghe. Nó không thay đổi quyền user và cũng không publish cổng ra host.

### 5.1. USER theo tên hoặc UID/GID

Có thể khai báo:

~~~dockerfile
USER app
~~~

hoặc:

~~~dockerfile
USER 10001:10001
~~~

Dùng tên giúp Dockerfile dễ đọc nhưng phụ thuộc user/group có trong image. Dùng UID/GID số phù hợp với image tối giản và môi trường arbitrary UID, nhưng ứng dụng có thể cần thông tin user trong /etc/passwd để xác định home directory hoặc hiển thị tên.

Nếu ứng dụng gọi getpwuid, đọc HOME hoặc cần resolve tên user, hãy bảo đảm image cung cấp account entry phù hợp. Chỉ có UID trong kernel credential không đồng nghĩa mọi thư viện trong user space đều tìm thấy tên user.

### 5.2. USER có thể chỉ định group

Cú pháp:

~~~dockerfile
USER 10001:10001
~~~

đặt cả UID và primary GID. Nếu chỉ khai báo UID:

~~~dockerfile
USER 10001
~~~

group mặc định có thể phụ thuộc user database của image. Để hành vi rõ ràng và dễ kiểm soát quyền file, nên chỉ định cả UID và GID khi thiết kế image cần ownership xác định.

Supplementary groups có thể được thiết lập ở runtime hoặc thông qua cơ chế phù hợp của nền tảng. Đừng giả định một group bổ sung trong /etc/group luôn được áp dụng như mong đợi nếu runtime thay đổi user/group của tiến trình.

## 6. Multi-stage build vẫn cần USER ở runtime stage

Trong multi-stage build, stage build có thể cần compiler, package manager và quyền cao hơn để cài dependency. Stage runtime nên chỉ chứa artifact cần chạy và user ít quyền.

Ví dụ:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -B package -DskipTests

FROM eclipse-temurin:21-jre

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home app \
    && install -d -o 10001 -g 10001 /app

WORKDIR /app
COPY --from=build --chown=10001:10001 /src/target/app.jar /app/app.jar

USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Stage build có thể chạy bằng root để cài công cụ build. Điều quan trọng là stage runtime đặt USER non-root và chỉ nhận artifact cần thiết. Không nên giả định USER được khai báo trong stage build tự động áp dụng cho stage runtime mới; mỗi FROM bắt đầu một stage mới với cấu hình riêng.

### 6.1. Chỉ đưa artifact cần thiết sang runtime

Multi-stage build giúp tránh mang compiler, package manager, source code và credential build sang image runtime. Kết hợp với non-root user, image runtime có ít công cụ và ít quyền hơn, giảm bề mặt tấn công.

Nếu cần file cấu hình, certificate hoặc thư viện runtime, hãy copy rõ ràng từ stage phù hợp và đặt quyền sở hữu đúng. Không copy toàn bộ thư mục build nếu trong đó có cache, token hoặc file không cần thiết.

## 7. Chạy non-root với bind mount và volume

Quyền file trong container được kiểm tra dựa trên UID/GID và mode/ACL của file. Khi mount dữ liệu từ host vào container, UID/GID của file nguồn có thể không khớp với user ứng dụng.

Ví dụ container chạy UID 10001:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --mount type=bind,source=/srv/app-data,target=/var/lib/app \
  example/app:1.0
~~~

Nếu /srv/app-data trên host thuộc root và chỉ cho root ghi, tiến trình UID 10001 trong container sẽ không ghi được. Docker không tự động đổi owner của bind mount thành user trong image.

### 7.1. Chuẩn bị quyền trên host

Trên Linux host, người quản trị có thể tạo thư mục và đặt owner phù hợp:

~~~bash
sudo install -d -o 10001 -g 10001 /srv/app-data
~~~

Hoặc dùng group và quyền ACL theo chính sách của host. Không nên chmod 777 thư mục dữ liệu chỉ để container chạy được.

Với Docker Desktop trên Windows hoặc macOS, bind mount đi qua lớp chia sẻ filesystem của Docker Desktop. Quyền POSIX và ánh xạ UID/GID có thể khác Linux host trực tiếp. Hãy kiểm tra hành vi trên nền tảng thật và chọn cách cấp quyền tương thích.

### 7.2. Named volume và ownership ban đầu

Named volume do Docker quản lý. Khi một volume rỗng được gắn vào thư mục đã có nội dung trong image, Docker thường khởi tạo volume bằng cách copy nội dung có sẵn tại mount point, trừ khi tắt hành vi copy. Metadata quyền sở hữu của dữ liệu khởi tạo có thể ảnh hưởng tới khả năng ghi của user non-root.

Ví dụ:

~~~bash
docker volume create app-data

docker run --rm \
  --mount type=volume,source=app-data,target=/var/lib/app \
  example/app:1.0
~~~

Nếu volume được tạo trước đó và chứa file thuộc UID/GID khác, user ứng dụng có thể không ghi được. Cần có quy trình khởi tạo quyền volume rõ ràng, chạy một bước init có kiểm soát hoặc dùng group permission phù hợp.

### 7.3. Không dựa vào entrypoint chạy root để chown mỗi lần

Một số image chạy entrypoint bằng root, chown toàn bộ data directory rồi hạ quyền xuống user ứng dụng. Cách này có thể cần thiết trong một số trường hợp, nhưng có nhược điểm:

- Tiến trình khởi đầu vẫn có quyền root.
- Chown đệ quy trên volume lớn làm startup chậm.
- Có thể không hoạt động trong rootless hoặc user namespace.
- Có thể thất bại trên filesystem không cho đổi owner.
- Làm tăng độ phức tạp của entrypoint.

Ưu tiên chuẩn bị ownership ở build hoặc ở bước provisioning volume. Chỉ dùng init process có quyền cao khi thật sự cần, giới hạn phạm vi thao tác và hạ quyền trước khi chạy ứng dụng chính.

## 8. Ghi dữ liệu vào các thư mục runtime

Ứng dụng non-root cần một danh sách rõ ràng các đường dẫn ghi:

- Data directory.
- Cache directory.
- Temporary directory.
- Runtime socket hoặc PID directory nếu ứng dụng cần.
- Log directory nếu không ghi stdout/stderr.

Có thể dùng biến môi trường để chỉ định đường dẫn:

~~~dockerfile
ENV APP_DATA_DIR=/var/lib/app
ENV TMPDIR=/tmp/app

RUN install -d -o 10001 -g 10001 /var/lib/app /tmp/app

USER 10001:10001
~~~

Ứng dụng nên ghi dữ liệu vào các thư mục được cấp quyền thay vì cố ghi vào /, /usr, /etc hoặc thư mục binary.

### 8.1. Dùng stdout và stderr cho log

Trong container, cách phổ biến là ghi log ra stdout/stderr để runtime thu thập. Điều này tránh cần cấp quyền ghi vào file log trong image và giúp tách log khỏi filesystem của container.

Nếu ứng dụng bắt buộc ghi log file, mount riêng thư mục log và cấp quyền tối thiểu. Không cần cho user ứng dụng ghi toàn bộ /var/log nếu chỉ cần một thư mục con.

### 8.2. Temporary directory

Nhiều runtime mặc định dùng /tmp. Nếu root filesystem được đặt read-only, /tmp cũng có thể không ghi được trừ khi có tmpfs hoặc mount ghi riêng.

Có thể tạo thư mục tạm riêng và cấp quyền:

~~~dockerfile
RUN install -d -o 10001 -g 10001 /tmp/app
ENV TMPDIR=/tmp/app
~~~

Nếu môi trường hỗ trợ, mount tmpfs vào đường dẫn temp để dữ liệu tạm có vòng đời ngắn. Cần tính dung lượng tmpfs vào memory budget và hiểu dữ liệu sẽ mất khi container dừng.

## 9. Kết hợp non-root với read-only root filesystem

Chạy non-root là một lớp bảo vệ. Có thể giảm quyền ghi thêm bằng cách đặt root filesystem ở chế độ chỉ đọc khi runtime hỗ trợ.

Ví dụ:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  --tmpfs /run:rw,noexec,nosuid,nodev,size=16m \
  --user 10001:10001 \
  example/app:1.0
~~~

Container chỉ có thể ghi vào những mount được cấu hình cho phép. Ứng dụng phải được thiết kế để không ghi vào các đường dẫn khác trong root filesystem.

### 9.1. Kiểm tra mọi đường dẫn ghi trước khi bật read-only

Một số ứng dụng ghi:

- File PID trong /run.
- Cache trong /var/cache.
- File tạm trong /tmp.
- Log file trong /var/log.
- File runtime trong thư mục làm việc.

Trước khi bật read-only, hãy xác định các đường dẫn này và tạo mount ghi riêng. Không giải quyết bằng cách bỏ read-only toàn bộ nếu chỉ một thư mục cần ghi.

### 9.2. Read-only không thay thế non-root

Một tiến trình root trong container read-only vẫn có quyền root đối với những mount được ghi và những thao tác khác mà capability cho phép. Ngược lại, non-root vẫn có thể sửa file trong thư mục được cấp quyền ghi.

Kết hợp non-root, read-only root filesystem, capability tối thiểu và mount có quyền rõ ràng tạo lớp phòng thủ tốt hơn.

## 10. Chạy ứng dụng trên cổng không đặc quyền

Trên Linux, bind vào cổng thấp hơn 1024 thường cần capability phù hợp, thường là CAP_NET_BIND_SERVICE. Một ứng dụng non-root có thể gặp lỗi khi cố lắng nghe cổng 80 hoặc 443 trong container.

Giải pháp thường đơn giản là cho ứng dụng lắng nghe cổng cao hơn, ví dụ 8080, rồi publish port host theo nhu cầu:

~~~bash
docker run -d \
  --name web \
  -p 8080:8080 \
  example/web:1.0
~~~

Nếu host cần nhận cổng 80, có thể ánh xạ host 80 tới container 8080:

~~~bash
docker run -d \
  --name web \
  -p 80:8080 \
  example/web:1.0
~~~

Tiến trình trong container vẫn chỉ bind 8080. Docker xử lý ánh xạ port ở lớp mạng.

Một lựa chọn khác là cấp riêng CAP_NET_BIND_SERVICE nếu ứng dụng thực sự phải bind cổng thấp trong container. Không nên cấp toàn bộ quyền root hoặc toàn bộ capability chỉ để giải quyết một cổng.

## 11. Entrypoint và script phải tương thích non-root

Một image có thể khai báo USER non-root nhưng entrypoint lại giả định chạy bằng root. Ví dụ script gọi apt-get, sửa /etc, chown hoặc ghi vào thư mục hệ thống sẽ thất bại.

### 11.1. Không cài package lúc container khởi động

Cài package nên được thực hiện trong quá trình build image. Runtime container nên chứa sẵn dependency cần thiết. Việc cài package khi khởi động vừa cần quyền cao vừa làm thời gian startup khó dự đoán.

### 11.2. Dùng exec form để tiến trình nhận signal

Ví dụ entrypoint:

~~~sh
#!/bin/sh
set -eu

echo "Starting application"
exec java -jar /app/app.jar
~~~

Lệnh exec thay shell bằng tiến trình Java, giúp tiến trình chính nhận signal như SIGTERM trực tiếp hơn. Nếu script chạy command mà không dùng exec, shell có thể tiếp tục làm PID 1 và signal handling cần được thiết kế cẩn thận.

Script cần có quyền thực thi và quyền đọc phù hợp:

~~~dockerfile
COPY --chmod=0555 entrypoint.sh /usr/local/bin/entrypoint.sh
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

COPY --chmod được hỗ trợ trong các phiên bản Dockerfile frontend phù hợp. Nếu phiên bản không hỗ trợ, đặt mode trong build stage bằng chmod trước khi chuyển sang user non-root.

### 11.3. Tránh sudo và su trong container

Không nên cài sudo chỉ để tiến trình ứng dụng có thể tự nâng quyền. Nếu entrypoint cần thực hiện một bước init có quyền cao, hãy thiết kế rõ bước đó, giới hạn thao tác và hạ quyền trước khi chạy ứng dụng. Image runtime đơn giản nhất là image mà tiến trình chính ngay từ đầu chạy non-root và không cần nâng quyền.

## 12. Override user ở runtime

USER trong Dockerfile là mặc định của image, nhưng người tạo container có thể override.

Docker CLI:

~~~bash
docker run --rm \
  --user 20002:20002 \
  example/app:1.0 \
  id
~~~

Docker Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
~~~

Runtime override hữu ích khi môi trường có yêu cầu UID/GID riêng. Tuy nhiên, nếu user override khác UID/GID được chuẩn bị trong image, ứng dụng có thể không đọc được file hoặc ghi được volume.

### 12.1. Kiểm tra user hiệu lực

Có thể kiểm tra cấu hình user trong image:

~~~bash
docker image inspect --format '{{.Config.User}}' example/app:1.0
~~~

Kiểm tra cấu hình user của container:

~~~bash
docker inspect --format '{{.Config.User}}' api
~~~

Và kiểm tra danh tính thực tế của tiến trình:

~~~bash
docker exec api id
~~~

Nếu container không có lệnh id hoặc shell, có thể kiểm tra /proc/1/status hoặc dùng công cụ chẩn đoán tương thích. Cần phân biệt user cấu hình ở image/container với danh tính thực tế sau khi entrypoint hoặc ứng dụng tự đổi UID.

### 12.2. Không mặc định runtime override luôn an toàn

Một nền tảng có thể cho phép người vận hành override user. Nếu deployment manifest vô tình đặt user về 0, cấu hình runtime sẽ ghi đè ý định non-root của image. Nên kiểm tra policy và deployment configuration để ngăn việc chạy root ngoài chủ đích.

## 13. UID/GID, supplementary groups và quyền volume

Linux kiểm tra quyền file chủ yếu dựa trên UID, GID, supplementary groups và mode/ACL của file. Tên user chỉ là nhãn được tra cứu từ user database; kernel làm việc với ID số.

Ví dụ file trên host:

~~~text
-rw-r----- 1 10001 20001 4096 app.db
~~~

Tiến trình có UID 10001 có thể đọc/ghi theo quyền owner. Một tiến trình có UID khác nhưng thuộc group 20001 có thể đọc theo quyền group, nhưng không ghi vì group chỉ có quyền r--.

Nếu container cần đọc dữ liệu qua group, có thể bổ sung group runtime theo cơ chế hỗ trợ:

~~~bash
docker run --rm \
  --user 10002:10002 \
  --group-add 20001 \
  example/app:1.0
~~~

Điều này chỉ hữu ích nếu filesystem mount và nền tảng thực sự áp dụng group ID tương ứng. Với NFS, CIFS, Docker Desktop hoặc user namespace remapping, quyền có thể có thêm quy tắc ánh xạ.

### 13.1. Umask

Umask quyết định những bit permission bị loại bỏ khi ứng dụng tạo file hoặc thư mục mới. Ví dụ umask 0027 thường tạo file với quyền tối đa 0640 và thư mục với quyền tối đa 0750 nếu ứng dụng dùng mode 0666 và 0777 tương ứng.

Có thể thiết lập trong entrypoint:

~~~sh
umask 027
exec /app/server
~~~

Không nên dùng umask 000 để làm mọi file dễ truy cập. Chọn umask dựa trên nhóm tiến trình cần chia sẻ dữ liệu.

### 13.2. Chạy với arbitrary UID

Một số nền tảng cấp UID không cố định khi chạy container. Image có thể được thiết kế để:

- Các file ứng dụng chỉ đọc được bởi mọi user cần chạy.
- Thư mục dữ liệu có group phù hợp và quyền group-write có kiểm soát.
- Ứng dụng không phụ thuộc vào tên user hoặc home directory cố định.
- Entrypoint không yêu cầu UID cụ thể.
- Runtime cấp supplementary group hoặc volume permission theo chính sách nền tảng.

Không giải quyết arbitrary UID bằng cách chmod -R 777 toàn bộ image. Hãy giới hạn quyền theo group và chỉ trên thư mục cần ghi.

## 14. Non-root trong Kubernetes

Khi image được chạy trong Kubernetes, securityContext có thể chỉ định UID/GID runtime và kiểm soát root filesystem.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-api
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
  containers:
    - name: api
      image: example/catalog-api:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: app-data
          mountPath: /var/lib/app
  volumes:
    - name: app-data
      emptyDir: {}
~~~

Trong ví dụ:

- runAsNonRoot yêu cầu container chạy bằng user không phải root.
- runAsUser và runAsGroup đặt UID/GID tiến trình.
- fsGroup có thể làm cho volume được cấp quyền group phù hợp theo loại volume và driver.
- allowPrivilegeEscalation: false ngăn tiến trình nâng quyền qua một số cơ chế.
- readOnlyRootFilesystem làm root filesystem chỉ đọc.
- capabilities drop ALL loại bỏ các Linux capability được cấp mặc định trong phạm vi cấu hình này.

Kubernetes có thể từ chối khởi chạy container nếu runAsNonRoot được đặt nhưng image có user là root hoặc không thể xác định an toàn danh tính non-root. Nên khai báo UID rõ ràng và xác minh image.

### 14.1. fsGroup không áp dụng giống nhau cho mọi volume

Tác động của fsGroup phụ thuộc loại volume và CSI driver. Một số volume được kubelet điều chỉnh quyền sở hữu; một số driver hỗ trợ fsGroup delegation; một số loại storage không cho đổi owner. Không giả định fsGroup luôn chown toàn bộ dữ liệu volume ngay khi Pod khởi động.

Kiểm tra tài liệu của storage driver và quyền thực tế trong container. Với volume lớn, thay đổi ownership đệ quy có thể làm startup chậm.

## 15. Kết hợp non-root với các biện pháp giảm quyền khác

Non-root là nền tảng, nhưng không thay thế các biện pháp bảo mật runtime khác.

Có thể kết hợp:

- Drop Linux capabilities không cần thiết.
- Tắt privilege escalation.
- Dùng read-only root filesystem.
- Mount dữ liệu chỉ đọc khi có thể.
- Dùng tmpfs cho dữ liệu tạm phù hợp.
- Bật seccomp profile phù hợp.
- Dùng AppArmor hoặc SELinux theo môi trường.
- Giới hạn memory, CPU và PIDs.
- Không mount Docker socket vào ứng dụng nếu không cần.
- Giới hạn network và secret mà service được truy cập.

Ví dụ Docker CLI:

~~~bash
docker run -d \
  --name api \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m \
  --memory=512m \
  --pids-limit=128 \
  example/api:1.0
~~~

Cấu hình này cần được thử nghiệm với ứng dụng. Nếu ứng dụng cần capability, đường dẫn ghi hoặc syscall cụ thể, hãy cấp đúng quyền cần thiết thay vì bỏ toàn bộ cơ chế bảo vệ.

## 16. Xác minh image thực sự chạy non-root

Không nên chỉ đọc Dockerfile rồi kết luận image an toàn. Cần kiểm tra image đã build, container được tạo và tiến trình đang chạy.

### 16.1. Kiểm tra cấu hình image

~~~bash
docker image inspect --format '{{.Config.User}}' example/app:1.0
~~~

Nếu output rỗng, image không khai báo user mặc định; Docker thường dùng root. Nếu output là UID/GID hoặc tên user, đó là user được cấu hình trong image.

### 16.2. Kiểm tra container

~~~bash
docker inspect --format '{{.Config.User}}' app
docker exec app id
~~~

Config.User cho biết user cấu hình cho container. id cho biết danh tính của tiến trình exec mới trong container. Nếu entrypoint đổi UID cho tiến trình chính, cần kiểm tra PID 1 thay vì chỉ dựa vào tiến trình exec.

### 16.3. Kiểm tra PID 1

Trên Linux container có procfs:

~~~bash
docker exec app sh -c 'grep -E "^(Uid|Gid):" /proc/1/status'
~~~

Các trường Uid và Gid thể hiện real, effective, saved và filesystem ID của tiến trình PID 1. Với tiến trình chính, effective UID khác 0 là bằng chứng quan trọng rằng ứng dụng đang chạy non-root.

Nếu image không có shell hoặc grep, có thể dùng một công cụ quan sát phù hợp hoặc kiểm tra từ host theo PID và namespace. Không cần thêm shell vào image production chỉ để debug.

### 16.4. Kiểm tra quyền ghi

Chạy một phép thử trong thư mục dữ liệu mà ứng dụng cần sử dụng:

~~~bash
docker exec app sh -c 'touch /var/lib/app/permission-test'
~~~

Nếu thành công, user hiện tại có quyền ghi tại đường dẫn đó. Nếu thất bại, kiểm tra mount, owner, group, mode, ACL và UID/GID mapping. Sau khi thử, xóa file kiểm tra nếu không còn cần.

Không chỉ kiểm tra /tmp rồi kết luận toàn bộ ứng dụng có đủ quyền. Hãy kiểm tra đúng các thư mục runtime mà ứng dụng thực sự cần.

## 17. Các lỗi thường gặp khi chuyển ứng dụng sang non-root

**Ứng dụng không khởi động sau khi thêm USER.** Có thể binary, JAR, script hoặc thư mục làm việc không đọc được. Kiểm tra owner và mode của file.

**Permission denied khi ghi dữ liệu.** Thư mục vẫn thuộc root hoặc volume/bind mount có UID/GID không khớp. Cấp quyền đúng cho đường dẫn cần ghi.

**Không bind được cổng 80.** Tiến trình non-root không có capability bind cổng thấp. Dùng cổng nội bộ cao hơn như 8080 và publish host port phù hợp, hoặc cấp capability tối thiểu nếu thật sự cần.

**Entrypoint gọi package manager hoặc chown.** Script đang giả định chạy bằng root. Đưa thao tác cài đặt vào build stage và chuẩn bị quyền trước khi chuyển USER.

**Không tìm thấy HOME hoặc tên user.** Image có thể chỉ có UID số hoặc không có passwd entry. Tạo account entry phù hợp hoặc cấu hình HOME rõ ràng nếu ứng dụng cần.

**Volume hoạt động trên máy phát triển nhưng lỗi ở production.** UID/GID, NFS, CSI driver, user namespace hoặc filesystem host khác nhau. Kiểm tra quyền trên môi trường triển khai thật.

**Container chạy root dù image khai báo non-root.** Runtime hoặc orchestrator có thể override user. Kiểm tra Docker Compose user, docker run --user và Kubernetes securityContext.

**Read-only root filesystem làm ứng dụng lỗi.** Ứng dụng đang ghi vào /tmp, /run hoặc thư mục hệ thống. Mount writable riêng cho đường dẫn cần thiết.

**Không nhận signal khi dừng.** Entrypoint shell không dùng exec hoặc tiến trình chính không xử lý signal. Dùng exec form và kiểm tra shutdown behavior.

**Chmod 777 để sửa lỗi quyền.** Quyền quá rộng làm tăng phạm vi ghi. Dùng UID/GID, group, ACL và mode tối thiểu.

## 18. Quy trình chuyển một image sang non-root

Khi harden một image hiện có, thực hiện theo trình tự:

1. Xác định tiến trình chính, entrypoint và mọi script khởi tạo.
2. Liệt kê các file và thư mục ứng dụng cần đọc hoặc ghi.
3. Tạo user/group riêng với UID/GID phù hợp.
4. Cấp ownership và mode tối thiểu cho thư mục runtime.
5. Dùng COPY --chown cho artifact và file cần thuộc user ứng dụng.
6. Đặt USER trước ENTRYPOINT/CMD của runtime stage.
7. Điều chỉnh cổng ứng dụng để không cần quyền bind cổng thấp nếu có thể.
8. Kiểm tra bind mount, named volume và UID/GID trên host.
9. Loại bỏ các thao tác root không cần thiết khỏi entrypoint.
10. Thử nghiệm với read-only root filesystem và capability tối thiểu.
11. Build image mới và kiểm tra Config.User.
12. Chạy container, xác minh effective UID/GID của PID 1.
13. Kiểm tra chức năng đọc/ghi, health check, signal và shutdown.
14. Kiểm tra runtime/orchestrator không override user về root.
15. Ghi nhận UID/GID, đường dẫn ghi và yêu cầu volume trong tài liệu triển khai.

Nên chuyển từng workload và thử nghiệm trong môi trường kiểm thử trước khi áp dụng đồng loạt. Những lỗi permission thường xuất hiện ở đường dẫn ít được chú ý như cache, upload, temp hoặc thư mục runtime.

## 19. Bài thực hành: tạo image chạy bằng user riêng

Bài thực hành tạo một image Alpine đơn giản, tạo tài khoản app và xác minh tiến trình chạy với UID không phải 0. Cần có Docker Engine hoặc Docker Desktop.

### 19.1. Tạo Dockerfile

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && install -d -o 10001 -g 10001 /app /var/lib/app

WORKDIR /app

COPY --chown=10001:10001 app.sh /app/app.sh
RUN chmod 0555 /app/app.sh

USER 10001:10001

CMD ["/bin/sh", "/app/app.sh"]
~~~

### 19.2. Tạo script ứng dụng

~~~sh
#!/bin/sh
set -eu

echo "Application identity:"
id

echo "Write test:"
date > /var/lib/app/started-at.txt
cat /var/lib/app/started-at.txt

exec sleep 3600
~~~

### 19.3. Build image

~~~bash
docker build -t nonroot-lab:1.0 .
~~~

### 19.4. Kiểm tra user mặc định

~~~bash
docker image inspect --format '{{.Config.User}}' nonroot-lab:1.0
~~~

Kết quả mong đợi là UID/GID 10001:10001 hoặc danh tính tương ứng theo image.

### 19.5. Chạy container và xác minh PID 1

~~~bash
docker run -d --name nonroot-lab nonroot-lab:1.0
docker logs nonroot-lab
docker exec nonroot-lab id
docker exec nonroot-lab sh -c 'grep -E "^(Uid|Gid):" /proc/1/status'
~~~

Kết quả phải cho thấy tiến trình ứng dụng có UID hiệu lực khác 0. File started-at.txt phải được tạo trong /var/lib/app.

### 19.6. Thử ghi vào đường dẫn không được cấp quyền

~~~bash
docker exec nonroot-lab sh -c 'touch /root/should-fail'
~~~

Lệnh dự kiến thất bại vì user ứng dụng không có quyền ghi vào /root. Đây là hành vi mong muốn của least privilege.

### 19.7. Dọn container

~~~bash
docker rm -f nonroot-lab
~~~

Image lab có thể được giữ lại để tiếp tục thử nghiệm hoặc xóa theo chính sách dọn dẹp môi trường.

## 20. Checklist chạy ứng dụng non-root

- [ ] Dockerfile runtime khai báo USER khác UID 0.
- [ ] User/group có UID/GID phù hợp với môi trường.
- [ ] Không dùng root chỉ để tránh xử lý permission.
- [ ] Binary, JAR, script và file cấu hình đọc được bởi user ứng dụng.
- [ ] Chỉ thư mục runtime cần thiết được cấp quyền ghi.
- [ ] COPY --chown hoặc cơ chế ownership tương đương được dùng phù hợp.
- [ ] Entrypoint không yêu cầu package manager, sudo hoặc chown runtime không cần thiết.
- [ ] Tiến trình bind vào cổng không đặc quyền nếu có thể.
- [ ] Bind mount và named volume có UID/GID, group và mode phù hợp.
- [ ] Không dùng chmod 777 để khắc phục lỗi permission.
- [ ] HOME, passwd entry và supplementary group được xử lý nếu ứng dụng cần.
- [ ] Đã kiểm tra arbitrary UID nếu nền tảng yêu cầu.
- [ ] Có thể bật read-only root filesystem và mount riêng các đường dẫn ghi.
- [ ] Capability không cần thiết đã được loại bỏ.
- [ ] Runtime hoặc orchestrator không override user về root.
- [ ] Đã xác minh effective UID/GID của PID 1.
- [ ] Đã kiểm tra đọc/ghi, health check, signal và shutdown.
- [ ] Không có secret hoặc dữ liệu nhạy cảm bị ghi vào image layer.

## 21. Kết luận

Chạy ứng dụng bằng người dùng không phải root giúp giới hạn quyền của tiến trình ngay từ bên trong container. Dockerfile cần tạo user/group riêng, chuẩn bị ownership cho binary và các thư mục runtime, sau đó khai báo USER ở stage chạy ứng dụng. Với multi-stage build, phải đặt USER trong runtime stage; user ở stage build không tự động áp dụng sang stage mới.

Khi triển khai, cần kiểm tra UID/GID của bind mount và volume, quyền của thư mục ghi, cổng ứng dụng, entrypoint và cấu hình runtime có thể override user. Kết hợp non-root với read-only root filesystem, capability tối thiểu, mount có quyền rõ ràng và xác minh effective UID/GID giúp giảm phạm vi ảnh hưởng khi ứng dụng gặp lỗ hổng. Image chỉ thực sự chạy non-root khi tiến trình chính có danh tính khác UID 0 và vẫn hoạt động với tập quyền tối thiểu cần thiết.
