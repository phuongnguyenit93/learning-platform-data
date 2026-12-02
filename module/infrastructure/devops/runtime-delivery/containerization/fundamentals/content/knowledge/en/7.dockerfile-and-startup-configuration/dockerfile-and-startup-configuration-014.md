# Khai báo STOPSIGNAL phù hợp với tiến trình ứng dụng

> **Chương:** Viết Dockerfile và cấu hình khởi chạy ứng dụng

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi container cần dừng, container engine phải thông báo cho tiến trình chính để ứng dụng có cơ hội hoàn tất công việc, đóng kết nối và giải phóng tài nguyên.

Dockerfile cung cấp chỉ thị **STOPSIGNAL** để khai báo tín hiệu dừng mặc định của image. Chọn đúng tín hiệu giúp ứng dụng thực hiện shutdown theo cách mà chính nó hỗ trợ. Tuy nhiên, chỉ khai báo tín hiệu không tự làm cho ứng dụng xử lý được tín hiệu đó; tiến trình chính, entrypoint và mã ứng dụng phải phối hợp để hoàn tất quá trình dừng an toàn.

## 1. STOPSIGNAL giải quyết vấn đề gì?

Một container thường kết thúc khi tiến trình chính của nó kết thúc. Khi người vận hành chạy lệnh **docker stop**, Docker gửi một tín hiệu đến tiến trình chính để yêu cầu tiến trình dừng. Nếu tiến trình không kết thúc trong khoảng thời gian chờ, Docker gửi **SIGKILL** để kết thúc nó.

Mặc định, tín hiệu dừng là **SIGTERM**. Đây là lựa chọn phù hợp với nhiều ứng dụng vì nhiều runtime và framework hỗ trợ xử lý tín hiệu này. Tuy vậy, mỗi chương trình có thể định nghĩa hành vi shutdown khác nhau:

- Một web server có thể hỗ trợ tín hiệu riêng để đóng kết nối đang xử lý một cách nhẹ nhàng.
- Một tiến trình nền có thể xử lý SIGTERM bằng cách ngừng nhận công việc mới, hoàn tất hàng đợi và thoát.
- Một ứng dụng Java có thể dùng shutdown hook để đóng pool kết nối, flush dữ liệu và giải phóng tài nguyên khi nhận SIGTERM.
- Một ứng dụng chỉ xử lý SIGINT hoặc một tín hiệu khác có thể không phản ứng như mong đợi nếu container engine gửi SIGTERM.

STOPSIGNAL cho phép image khai báo tín hiệu phù hợp với cách ứng dụng được thiết kế. Chỉ thị này lưu thông tin cấu hình trong image để runtime có thể sử dụng khi yêu cầu dừng container.

## 2. Cú pháp và giá trị mặc định

Cú pháp Dockerfile:

```dockerfile
STOPSIGNAL signal
```

Giá trị có thể là tên tín hiệu, chẳng hạn SIGTERM, SIGINT hoặc SIGQUIT, hoặc số tương ứng theo hệ điều hành. Ví dụ:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Nếu Dockerfile không khai báo STOPSIGNAL, tín hiệu dừng mặc định thường là SIGTERM. Khai báo rõ ràng giúp người đọc biết ý định shutdown của image, đặc biệt khi ứng dụng cần một tín hiệu khác với mặc định.

Nên ưu tiên tên tín hiệu thay vì số. Tên như SIGTERM thể hiện ý nghĩa rõ ràng và dễ đọc hơn số như 15. Số hiệu tín hiệu có thể khác giữa một số kiến trúc hoặc hệ điều hành; tên tín hiệu giúp Dockerfile dễ hiểu và ít phụ thuộc hơn.

STOPSIGNAL là chỉ thị cấu hình image. Nó không phải lệnh chạy trong container và không tự đăng ký signal handler trong ứng dụng.

## 3. Phân biệt các tín hiệu thường gặp

Trên Linux, các tín hiệu thường được cân nhắc khi dừng ứng dụng gồm:

| Tín hiệu | Ý nghĩa thường gặp | Đặc điểm khi shutdown |
|---|---|---|
| SIGTERM | Yêu cầu tiến trình kết thúc | Tín hiệu mặc định phổ biến; ứng dụng có thể xử lý để shutdown nhẹ nhàng |
| SIGINT | Ngắt tiến trình, thường tương ứng thao tác Ctrl+C | Nhiều ứng dụng CLI xử lý; hành vi phụ thuộc chương trình |
| SIGQUIT | Yêu cầu thoát; một số server dùng cho graceful shutdown | Có thể có hành vi riêng như hoàn tất request đang xử lý |
| SIGHUP | Hangup hoặc yêu cầu reload tùy ứng dụng | Thường được server dùng để nạp lại cấu hình; không phải lựa chọn dừng phổ quát |
| SIGKILL | Kết thúc tiến trình ngay lập tức | Không thể bắt, chặn hoặc xử lý; không cho ứng dụng cleanup |
| SIGSTOP | Tạm dừng tiến trình | Không thể bắt hoặc xử lý; không phải tín hiệu shutdown |

Tên tín hiệu chỉ mô tả loại sự kiện mà kernel chuyển đến tiến trình. Hành vi thực tế do chương trình quyết định. Ví dụ, SIGQUIT có thể yêu cầu graceful shutdown ở một server nhưng không có ý nghĩa tương tự ở ứng dụng khác.

Không chọn SIGKILL làm STOPSIGNAL cho một ứng dụng cần shutdown an toàn. Nếu tiến trình nhận SIGKILL, nó không thể chạy shutdown hook, flush buffer, đóng kết nối hoặc xóa trạng thái tạm. SIGSTOP cũng không phù hợp vì nó chỉ tạm dừng tiến trình.

## 4. Chọn tín hiệu dựa trên hành vi ứng dụng

Nguyên tắc quan trọng nhất là đọc tài liệu của server, runtime hoặc framework để biết tín hiệu nào được hỗ trợ và tín hiệu đó thực hiện hành động gì. Không nên chọn tín hiệu chỉ dựa trên tên nghe có vẻ phù hợp.

### 4.1. Dùng SIGTERM cho ứng dụng hỗ trợ shutdown thông thường

Nhiều ứng dụng được thiết kế để nhận SIGTERM và bắt đầu quá trình dừng:

1. Ngừng nhận request hoặc công việc mới.
2. Cho các request hoặc tác vụ đang xử lý hoàn tất trong giới hạn thời gian.
3. Đóng kết nối database, message broker và các dịch vụ bên ngoài.
4. Flush log hoặc dữ liệu còn trong buffer.
5. Giải phóng tài nguyên và kết thúc tiến trình.

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Với ứng dụng Java, JVM thường thực thi shutdown hook khi nhận SIGTERM. Ứng dụng cần đăng ký hook hoặc cơ chế shutdown phù hợp và bảo đảm các bước cleanup hoàn tất trước khi tiến trình thoát.

### 4.2. Chọn tín hiệu đặc thù cho server

Một số server phân biệt tín hiệu dừng nhanh và dừng nhẹ nhàng. Nginx trên Linux là ví dụ thường gặp:

- SIGQUIT yêu cầu graceful shutdown: master process chờ worker xử lý các request đang có rồi kết thúc theo cơ chế của Nginx.
- SIGTERM hoặc SIGINT yêu cầu shutdown nhanh hơn.
- SIGHUP thường dùng để reload cấu hình và quản lý worker.

Nếu image chạy Nginx và mục tiêu là graceful shutdown theo hành vi của Nginx, có thể khai báo:

```dockerfile
FROM nginx:stable
STOPSIGNAL SIGQUIT
```

Đây là lựa chọn dựa trên hành vi riêng của Nginx. Không áp dụng SIGQUIT cho mọi web server hoặc mọi ứng dụng. Hãy xác minh tài liệu của phiên bản server đang đóng gói.

### 4.3. Với ứng dụng Node.js hoặc Python

Ứng dụng Node.js có thể đăng ký handler cho SIGTERM hoặc SIGINT để ngừng nhận request, gọi đóng server và chờ tác vụ đang xử lý hoàn tất. Ví dụ khái quát:

```javascript
const server = app.listen(3000);

process.on("SIGTERM", () => {
  server.close(() => {
    process.exit(0);
  });
});
```

Đoạn mã minh họa ý tưởng. Trong ứng dụng thực tế, cần thêm xử lý timeout cho các kết nối hoặc tác vụ không kết thúc, đóng dependency và ghi nhận lỗi cleanup.

Với Python, có thể dùng module signal để đăng ký handler, đặt cờ shutdown và để vòng lặp chính kết thúc có kiểm soát. Handler không nên thực hiện quá nhiều thao tác blocking hoặc gọi các hàm không an toàn trong ngữ cảnh xử lý tín hiệu; thường nên thông báo cho luồng chính thực hiện cleanup.

Nếu ứng dụng đã hỗ trợ SIGTERM đúng cách, giữ mặc định hoặc khai báo tường minh STOPSIGNAL SIGTERM là lựa chọn dễ hiểu. Chỉ đổi sang tín hiệu khác khi ứng dụng có tài liệu và handler tương ứng.

## 5. STOPSIGNAL, tiến trình PID 1 và ENTRYPOINT

Tín hiệu dừng được container engine gửi đến tiến trình chính của container. Trong PID namespace của container, tiến trình này thường là PID 1. Vì vậy, cách viết ENTRYPOINT và wrapper script ảnh hưởng trực tiếp đến việc ứng dụng có nhận được tín hiệu hay không.

### 5.1. Ưu tiên exec form

Ví dụ:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Với exec form, Docker khởi chạy trực tiếp tiến trình Java làm tiến trình chính. Khi container nhận tín hiệu dừng, tín hiệu được gửi đến tiến trình ứng dụng theo cấu hình runtime.

Shell form như:

```dockerfile
ENTRYPOINT java -jar /app/app.jar
```

có thể tạo shell trung gian chạy ứng dụng như tiến trình con. Shell không nhất thiết chuyển tiếp tín hiệu theo cách ứng dụng mong đợi. Khi đó, dù STOPSIGNAL được khai báo đúng, ứng dụng vẫn có thể không nhận được tín hiệu hoặc không shutdown đúng hạn.

### 5.2. Dùng wrapper script thì cần exec

Một wrapper script có thể chuẩn bị thư mục, quyền hoặc cấu hình trước khi chạy ứng dụng. Khi hoàn tất phần chuẩn bị, dùng exec để thay thế shell bằng ứng dụng:

```sh
#!/bin/sh
set -eu

# Chuẩn bị cấu hình hoặc thư mục cần thiết
mkdir -p /var/lib/myapp

# Thay shell bằng tiến trình ứng dụng
exec "$@"
```

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
COPY app.jar /app/app.jar
RUN chmod 0555 /usr/local/bin/entrypoint.sh
STOPSIGNAL SIGTERM
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["java", "-jar", "/app/app.jar"]
```

Với cấu hình trên, Docker truyền command mặc định vào script. Lệnh exec "$@" thay shell bằng tiến trình Java, giúp Java trở thành tiến trình chính và nhận tín hiệu dừng trực tiếp.

Nếu wrapper cần tiếp tục chạy như một supervisor để quản lý nhiều tiến trình con, script phải chủ động cài signal trap, chuyển tiếp tín hiệu đến đúng tiến trình, chờ tiến trình con và trả lại exit code phù hợp. Khi đó, chỉ dùng exec có thể không đáp ứng yêu cầu giám sát nhiều tiến trình.

### 5.3. Vai trò của init nhỏ

Ứng dụng có thể tạo nhiều tiến trình con và không tự thu gom chúng. Có thể dùng init nhỏ như tini hoặc tùy chọn --init của Docker để làm PID 1, chuyển tiếp tín hiệu và thu gom tiến trình mồ côi.

Khi dùng init, cần hiểu tiến trình nào nhận tín hiệu đầu tiên và init chuyển tiếp tín hiệu ra sao. Kiểm tra tài liệu của init được chọn và thử nghiệm shutdown trong đúng cấu hình chạy thực tế. STOPSIGNAL vẫn cần khớp với tín hiệu mà tiến trình chính hoặc init có thể xử lý và chuyển tiếp.

## 6. STOPSIGNAL ảnh hưởng thế nào đến docker stop?

Khi chạy:

```bash
docker stop --time 30 api-service
```

Docker yêu cầu container dừng bằng stop signal đã cấu hình. Nếu tiến trình kết thúc trong thời gian chờ, container chuyển sang trạng thái exited. Nếu tiến trình chưa kết thúc khi hết thời gian, Docker gửi SIGKILL để buộc kết thúc.

Có thể hình dung trình tự:

```mermaid
sequenceDiagram
    participant U as Người vận hành
    participant D as Docker Engine
    participant P as Tiến trình chính
    participant K as Linux kernel
    U->>D: docker stop --time 30
    D->>P: Gửi STOPSIGNAL
    P->>P: Ngừng nhận việc mới và cleanup
    alt Tiến trình kết thúc trong 30 giây
        P-->>D: Tiến trình thoát
        D-->>U: Container stopped
    else Hết thời gian chờ
        D->>K: Gửi SIGKILL
        K-->>P: Kết thúc tiến trình
        D-->>U: Container stopped
    end
```

Thời gian chờ có thể cấu hình theo workload. Một ứng dụng web nhỏ có thể dừng nhanh; worker cần hoàn tất công việc hoặc ứng dụng ghi dữ liệu lớn có thể cần khoảng grace period dài hơn. Thời gian chờ quá ngắn có thể khiến Docker phải gửi SIGKILL trước khi cleanup hoàn tất.

docker kill có hành vi khác với quy trình graceful stop thông thường. Mặc định, lệnh này gửi SIGKILL; có thể chỉ định tín hiệu khác để kiểm thử hoặc điều khiển trực tiếp. Không dùng nó thay cho quy trình shutdown có thời gian chờ khi cần ứng dụng cleanup.

## 7. Ghi đè stop signal khi chạy container

STOPSIGNAL đặt giá trị mặc định trong image. Docker cho phép điều chỉnh tín hiệu ở thời điểm tạo container hoặc trong lệnh dừng, tùy nhu cầu vận hành.

Ghi đè khi tạo container:

```bash
docker run -d --name api-service --stop-signal SIGINT api-image:1.0
```

Ghi đè tín hiệu cho một lần dừng:

```bash
docker stop --signal SIGQUIT --time 30 api-service
```

Chỉ sử dụng giá trị ghi đè khi đã xác nhận ứng dụng hỗ trợ tín hiệu đó. Nếu Dockerfile khai báo SIGTERM nhưng lệnh vận hành ghi đè thành SIGQUIT, lần dừng đó sẽ dùng tín hiệu được chỉ định trên lệnh.

Khi dùng Docker Compose, có thể khai báo tín hiệu dừng và thời gian chờ ở service:

```yaml
services:
  api:
    image: api-image:1.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

stop_signal cho biết tín hiệu Compose dùng khi dừng service; stop_grace_period quy định thời gian chờ trước khi buộc kết thúc. Hãy giữ cấu hình Compose nhất quán với hành vi ứng dụng và cấu hình image để người vận hành không phải đoán tín hiệu thực tế.

## 8. Kiểm tra stop signal trong image và container

Sau khi build image, có thể đọc cấu hình stop signal bằng docker image inspect:

```bash
docker image inspect --format '{{.Config.StopSignal}}' api-image:1.0
```

Nếu image không khai báo giá trị riêng, trường có thể rỗng hoặc không thể hiện stop signal tùy phiên bản và cách runtime hiển thị; khi đó Docker dùng mặc định phù hợp, thường là SIGTERM.

Có thể xem cấu hình của container đã tạo:

```bash
docker inspect --format 'Image={{.Config.Image}} StopSignal={{.Config.StopSignal}}' api-service
```

Cấu hình container có thể phản ánh giá trị được kế thừa từ image hoặc giá trị ghi đè lúc tạo container. Khi điều tra, hãy kiểm tra cả image và container, đồng thời xem lệnh tạo container hoặc Compose file để hiểu cấu hình có bị override hay không.

## 9. Thực hành kiểm tra graceful shutdown

Bài thực hành sau giúp xác nhận tín hiệu đã chọn thực sự được ứng dụng xử lý.

### Bước 1: Chuẩn bị ứng dụng có log khi nhận tín hiệu

Dùng một ứng dụng mẫu có thể ghi log khi nhận SIGTERM và đợi cleanup hoàn tất. Ví dụ Node.js:

```javascript
const http = require("http");

const server = http.createServer((req, res) => {
  res.end("ok");
});

server.listen(3000, () => {
  console.log("server ready");
});

process.on("SIGTERM", () => {
  console.log("SIGTERM received; shutting down");
  server.close(() => {
    console.log("server closed");
    process.exit(0);
  });
});
```

Đoạn mã minh họa ý tưởng. Trong ứng dụng thực tế, cần thêm xử lý timeout cho các kết nối hoặc tác vụ không kết thúc, đóng dependency và ghi nhận lỗi cleanup.

### Bước 2: Khai báo Dockerfile

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY server.js /app/server.js
STOPSIGNAL SIGTERM
EXPOSE 3000
CMD ["node", "server.js"]
```

### Bước 3: Build và chạy

```bash
docker build -t signal-demo:1.0 .
docker run -d --name signal-demo -p 3000:3000 signal-demo:1.0
```

Kiểm tra cấu hình:

```bash
docker image inspect --format '{{.Config.StopSignal}}' signal-demo:1.0
docker inspect --format '{{.State.Status}}' signal-demo
```

### Bước 4: Gửi yêu cầu dừng

```bash
docker stop --time 20 signal-demo
docker logs signal-demo
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} FinishedAt={{.State.FinishedAt}}' signal-demo
```

Kết quả mong đợi: log cho thấy ứng dụng nhận SIGTERM, đóng server và thoát trước khi hết thời gian chờ. Container chuyển sang exited với mã thoát phù hợp.

### Bước 5: Thử nghiệm tín hiệu khác trong môi trường lab

Nếu ứng dụng có handler cho SIGINT, có thể tạo container thử nghiệm với --stop-signal SIGINT rồi quan sát log. Không thay đổi tín hiệu production chỉ để thử nghiệm nếu chưa xác nhận hành vi cleanup và thời gian chờ.

Sau khi kiểm tra, xóa container thử nghiệm:

```bash
docker rm signal-demo
```

## 10. Lựa chọn grace period theo công việc của ứng dụng

STOPSIGNAL và thời gian chờ dừng là hai cấu hình liên quan nhưng khác nhau:

- STOPSIGNAL xác định loại tín hiệu yêu cầu tiến trình dừng.
- Grace period xác định thời gian tiến trình có để hoàn tất trước khi runtime buộc kết thúc.

Một tín hiệu đúng nhưng grace period quá ngắn vẫn có thể dẫn đến SIGKILL. Ngược lại, thời gian chờ dài không giúp ích nếu ứng dụng không xử lý tín hiệu hoặc wrapper không chuyển tiếp tín hiệu đến ứng dụng.

Khi lựa chọn grace period, cân nhắc:

| Loại workload | Điều cần hoàn tất trước khi thoát |
|---|---|
| HTTP API | Ngừng nhận request mới, hoàn tất request đang xử lý, đóng kết nối |
| Worker hàng đợi | Ngừng lấy job mới, hoàn tất hoặc trả lại job đang xử lý |
| Ứng dụng Java | Chạy shutdown hook, đóng thread pool và connection pool |
| Tiến trình ghi dữ liệu | Flush buffer, hoàn tất transaction và đồng bộ dữ liệu |
| Server proxy | Ngừng nhận kết nối mới, drain kết nối đang hoạt động |

Đặt thời gian chờ dựa trên thời gian cleanup thực tế và yêu cầu nền tảng. Có thể đo thời gian dừng qua log, metric hoặc thời gian từ lúc gửi tín hiệu đến lúc container exited.

## 11. Lỗi thường gặp khi cấu hình STOPSIGNAL

**Container vẫn bị SIGKILL dù đã khai báo STOPSIGNAL.** Kiểm tra ứng dụng có handler cho tín hiệu đó không, tiến trình có nhận được tín hiệu không, wrapper có chuyển tiếp không và grace period có đủ dài không.

**Ứng dụng không nhận tín hiệu dù Dockerfile khai báo đúng.** Kiểm tra ENTRYPOINT có dùng shell form hoặc wrapper script giữ vai trò PID 1 hay không. Dùng exec form hoặc exec trong script nếu phù hợp.

**Chọn SIGQUIT khiến ứng dụng thoát bất thường.** Tín hiệu này có ý nghĩa riêng theo từng chương trình. Đọc tài liệu server và thử nghiệm trong môi trường lab trước khi dùng.

**Ứng dụng thoát ngay, không có thời gian cleanup.** Kiểm tra code xử lý signal có gọi thoát ngay lập tức hay không, hoặc có lỗi trong shutdown hook. Thiết kế cleanup theo từng bước và có timeout.

**Container dừng chậm hơn dự kiến.** Có thể ứng dụng đang chờ request hoặc job chưa kết thúc. Kiểm tra log shutdown, thời gian chờ và các dependency. Nếu tiến trình bị treo, cần xác định nguyên nhân thay vì chỉ tăng grace period vô hạn.

**Cấu hình trong Docker Compose khác Dockerfile.** Kiểm tra stop_signal, stop_grace_period, tùy chọn --stop-signal khi tạo container và tín hiệu ghi đè trong lệnh docker stop.

**Nhầm SIGTERM với SIGKILL.** SIGTERM là yêu cầu kết thúc có thể xử lý; SIGKILL buộc kernel kết thúc tiến trình và không chạy handler. Không thể dùng handler để bắt SIGKILL.

## 12. Checklist thiết kế shutdown cho image

Trước khi phát hành image, xác nhận các điểm sau:

1. Đã đọc tài liệu của ứng dụng để xác định tín hiệu shutdown được hỗ trợ.
2. STOPSIGNAL được khai báo đúng với tín hiệu mà ứng dụng xử lý.
3. ENTRYPOINT dùng exec form hoặc wrapper script chuyển tiếp tín hiệu đúng cách.
4. Tiến trình chính có thể hoàn tất công việc đang xử lý và đóng dependency.
5. Grace period đủ dài cho workload nhưng vẫn đáp ứng thời gian triển khai.
6. Đã thử docker stop và xác nhận log, exit code, thời gian dừng.
7. Đã kiểm tra các cấu hình ghi đè từ Docker CLI hoặc Compose.
8. Không dùng SIGKILL hoặc SIGSTOP làm tín hiệu shutdown mặc định.

## 13. Kết luận

STOPSIGNAL khai báo tín hiệu mà container runtime sử dụng để yêu cầu tiến trình chính dừng. Mặc định phổ biến là SIGTERM; chỉ nên chọn SIGINT, SIGQUIT hoặc tín hiệu khác khi ứng dụng có hành vi shutdown được tài liệu hóa và kiểm thử rõ ràng.

Để shutdown an toàn, cần phối hợp ba yếu tố: tín hiệu phù hợp, tiến trình chính nhận được tín hiệu và grace period đủ cho cleanup. Hãy dùng exec form hoặc wrapper có chuyển tiếp tín hiệu đúng cách, kiểm tra cấu hình image/container bằng inspect và thử dừng container trong môi trường lab trước khi áp dụng vào triển khai thực tế.

