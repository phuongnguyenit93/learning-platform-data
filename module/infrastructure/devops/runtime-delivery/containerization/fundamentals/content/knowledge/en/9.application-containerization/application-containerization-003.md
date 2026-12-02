# Chạy tiến trình ứng dụng trực tiếp và tránh daemon hóa bên trong container

Trong container, tiến trình chính cần tiếp tục chạy ở foreground để container runtime theo dõi được vòng đời của ứng dụng. Nếu chương trình tự daemon hóa, fork ra background rồi để tiến trình cha kết thúc, runtime có thể xem container đã hoàn tất và dừng các tiến trình còn lại. Cách tổ chức phù hợp là để ứng dụng chạy trực tiếp làm tiến trình chính, nhận tín hiệu dừng từ runtime, ghi log ra stdout/stderr và kết thúc có trật tự.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này giải thích mối quan hệ giữa tiến trình chính và vòng đời container, vai trò của PID 1, cách viết ENTRYPOINT/CMD, xử lý tín hiệu, quản lý tiến trình con và cấu hình những ứng dụng vốn thường chạy dưới dạng daemon.

## 1. Container sống theo tiến trình chính

Container không phải là một máy chủ nhỏ cần khởi động một hệ thống init đầy đủ. Container runtime tạo môi trường cô lập rồi khởi chạy một tiến trình được chỉ định làm tiến trình chính. Khi tiến trình chính kết thúc, container chuyển sang trạng thái exited; runtime không tiếp tục giữ container sống chỉ vì một tiến trình nền nào đó còn tồn tại.

Mô hình đơn giản:

~~~text
Container runtime
       |
       | tạo container và khởi chạy command
       v
PID 1: tiến trình chính của container
       |
       +---- xử lý request
       +---- ghi log ra stdout/stderr
       +---- quản lý tiến trình con nếu có
       |
       v
Nhận SIGTERM -> dừng nhận việc -> đóng tài nguyên -> thoát
~~~

Khi tiến trình chính thoát, runtime ghi nhận exit code và container dừng. Writable layer và metadata của container vẫn còn nếu container không được cấu hình tự xóa, nhưng các tiến trình trong container không tiếp tục chạy như một dịch vụ độc lập.

Điều này khác với cách quản trị máy chủ truyền thống, nơi một lệnh khởi động có thể trả quyền điều khiển về shell trong khi daemon tiếp tục chạy ở background. Trong container, runtime cần một tiến trình chính có vòng đời rõ ràng để giám sát, gửi tín hiệu và thu thập trạng thái.

## 2. Foreground và daemon hóa khác nhau như thế nào?

Một chương trình chạy ở **foreground** giữ tiến trình chính ở trạng thái hoạt động và không tự tách khỏi terminal hoặc tiến trình gọi. Runtime có thể theo dõi tiến trình này, nhận exit code và gửi tín hiệu dừng trực tiếp.

Một chương trình **daemon hóa** thường thực hiện một số thao tác như fork, tạo session mới, đóng file descriptor hoặc chuyển tiến trình sang background. Tiến trình cha ban đầu có thể kết thúc sau khi tiến trình daemon được tạo. Cách chạy này phù hợp với mô hình máy chủ truyền thống, nhưng gây khó khăn cho vòng đời container.

Ví dụ khái quát:

~~~text
Chạy foreground:
container
  └── PID 1: app-server
        └── worker process

Daemon hóa:
container
  └── PID 1: launcher
        └── app-server fork ra background
~~~

Trong mô hình daemon, launcher có thể thoát ngay sau khi tạo app-server. Khi PID 1 thoát, container kết thúc và runtime dừng các tiến trình còn lại. Nếu launcher cố ở lại chỉ để giữ container sống, nó trở thành một tiến trình giám sát tự chế và phải xử lý tín hiệu, exit code, tiến trình con và trạng thái lỗi đúng cách.

Vì vậy, hãy dùng chế độ foreground do ứng dụng cung cấp thay vì yêu cầu ứng dụng tự daemon hóa.

## 3. PID 1 có vai trò gì trong container?

Mỗi PID namespace có hệ thống đánh số tiến trình riêng. Tiến trình đầu tiên trong namespace có PID 1 và giữ vai trò đặc biệt:

- Là tiến trình chính mà runtime khởi chạy và theo dõi.
- Nhận tín hiệu dừng do runtime gửi tới container.
- Có trách nhiệm thu nhận (reap) trạng thái của các tiến trình con đã kết thúc khi chúng trở thành tiến trình mồ côi được chuyển về PID 1.
- Có một số quy tắc xử lý tín hiệu đặc biệt so với tiến trình thông thường trong Linux.

Một tiến trình ứng dụng thông thường có thể không được thiết kế để làm PID 1. Chẳng hạn, ứng dụng có thể không cài signal handler cho SIGTERM hoặc không gọi wait để thu nhận tiến trình con. Khi đó, container có thể dừng chậm, không dừng đúng cách hoặc để lại zombie process trong suốt vòng đời của nó.

Zombie là tiến trình đã kết thúc nhưng entry trong process table vẫn còn vì tiến trình cha chưa thu nhận exit status. Zombie không còn thực thi CPU như tiến trình bình thường, nhưng vẫn chiếm một mục trong bảng tiến trình. Nếu một ứng dụng sinh nhiều tiến trình con và không thu nhận chúng, số lượng zombie có thể tăng.

Không phải container nào cũng cần một init system đầy đủ. Nếu ứng dụng là một tiến trình đơn và tự xử lý tín hiệu cũng như tiến trình con đúng cách, ứng dụng có thể chạy trực tiếp làm PID 1. Nếu ứng dụng không đảm nhiệm tốt việc này, có thể dùng một init shim nhỏ như tùy chọn --init của Docker.

## 4. Dùng exec form cho ENTRYPOINT và CMD

Dockerfile hỗ trợ hai cách khai báo lệnh:

- **Exec form:** dùng mảng JSON để chỉ định executable và từng đối số.
- **Shell form:** viết lệnh dưới dạng chuỗi; Docker chạy lệnh thông qua shell mặc định, thường là /bin/sh -c trên Linux.

Ví dụ exec form:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY service.jar /app/service.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Ở đây, tiến trình Java được khởi chạy trực tiếp làm tiến trình chính của container. Runtime có thể gửi SIGTERM đến tiến trình đó; JVM có thể nhận tín hiệu và chạy shutdown hook nếu ứng dụng được cấu hình phù hợp.

Ví dụ shell form:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
CMD node server.js
~~~

Với shell form, Docker chạy shell làm tiến trình đầu tiên rồi shell khởi chạy ứng dụng con. Sơ đồ thường là:

~~~text
PID 1: /bin/sh -c node server.js
  └── node server.js
~~~

Runtime gửi tín hiệu đến PID 1 là shell. Shell không nhất thiết chuyển tiếp tín hiệu đến tiến trình Node theo cách ứng dụng cần. Kết quả có thể là ứng dụng không nhận SIGTERM, khiến Docker phải chờ hết thời gian grace period rồi gửi SIGKILL.

Viết exec form:

~~~dockerfile
CMD ["node", "server.js"]
~~~

Khi đó Node trở thành tiến trình chính, giúp việc nhận tín hiệu và theo dõi exit code rõ ràng hơn.

## 5. Kết hợp ENTRYPOINT và CMD

ENTRYPOINT xác định chương trình chính; CMD cung cấp lệnh hoặc đối số mặc định. Khi dùng exec form, Docker kết hợp hai phần theo quy tắc:

~~~dockerfile
ENTRYPOINT ["node", "/app/server.js"]
CMD ["--port", "8080"]
~~~

Lệnh mặc định tương đương:

~~~text
node /app/server.js --port 8080
~~~

Người vận hành có thể thay đối số mặc định khi tạo container:

~~~bash
docker run --rm my-node-app --port 9090
~~~

Node vẫn là tiến trình chính, còn đối số port được thay bằng giá trị mới. Cách thiết kế này cho phép image giữ một executable cố định và cho phép cấu hình tham số khi chạy.

Nếu cần command có thể thay thế hoàn toàn, dùng CMD phù hợp. Nếu cần một executable luôn được gọi và cho phép thay đối số, dùng ENTRYPOINT kết hợp CMD. Dù chọn cách nào, ưu tiên exec form để tránh shell trung gian không cần thiết.

## 6. Dùng exec trong entrypoint script

Một số ứng dụng cần script khởi tạo trước khi chạy, chẳng hạn tạo thư mục, kiểm tra biến môi trường, render cấu hình hoặc chờ mount sẵn sàng. Khi đó có thể dùng entrypoint script, nhưng script nên thay thế chính nó bằng ứng dụng qua lệnh **exec**.

Ví dụ:

~~~sh
#!/bin/sh
set -e

if [ -n "$APP_CONFIG_TEMPLATE" ]; then
  envsubst < "$APP_CONFIG_TEMPLATE" > /app/config.yml
fi

exec "$@"
~~~

Dockerfile:

~~~dockerfile
FROM alpine:3.20
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
WORKDIR /app
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["./server"]
~~~

Lệnh exec thay shell script bằng tiến trình được chỉ định, nên ứng dụng trở thành PID 1. Shell không còn đứng giữa để nhận tín hiệu thay ứng dụng.

Nếu bỏ exec:

~~~sh
"$@"
~~~

script vẫn là tiến trình cha và ứng dụng là tiến trình con. Khi runtime gửi SIGTERM đến script, script cần chủ động forward tín hiệu, đợi tiến trình con kết thúc và trả đúng exit code. Nếu không cần xử lý phức tạp, dùng exec là cách đơn giản và dễ dự đoán hơn.

Script entrypoint cũng cần tránh chạy ứng dụng ở background bằng dấu **&** rồi thoát. Làm như vậy có thể khiến container kết thúc ngay sau script, trước khi ứng dụng phục vụ công việc.

## 7. Xử lý tín hiệu dừng và thoát có trật tự

Khi chạy **docker stop**, Docker gửi tín hiệu dừng mặc định là SIGTERM đến tiến trình chính của container. Docker chờ một khoảng thời gian grace period; nếu tiến trình chưa thoát, engine gửi SIGKILL.

Ví dụ:

~~~bash
docker stop --time 30 api-service
~~~

Ứng dụng nên xử lý SIGTERM để:

1. Ngừng nhận request hoặc công việc mới.
2. Đánh dấu instance không còn nhận thêm việc nếu có cơ chế readiness.
3. Hoàn tất hoặc từ chối công việc đang xử lý theo chính sách.
4. Đóng kết nối database, message broker và socket.
5. Flush buffer và ghi trạng thái cần thiết.
6. Thu nhận tiến trình con nếu ứng dụng tạo worker.
7. Kết thúc trước khi grace period hết.

Nếu ứng dụng cần tín hiệu khác, Dockerfile có thể khai báo STOPSIGNAL:

~~~dockerfile
STOPSIGNAL SIGQUIT
~~~

Chỉ đặt STOPSIGNAL khi ứng dụng thực sự hiểu và xử lý tín hiệu đó. SIGTERM là lựa chọn phổ biến; đổi tín hiệu mà không cập nhật hành vi ứng dụng có thể khiến việc dừng không đúng kỳ vọng.

Trong hệ thống điều phối, thời gian grace period cần đủ cho ứng dụng hoàn tất shutdown. Nếu ứng dụng thường xuyên bị SIGKILL vì dừng quá chậm, hãy điều tra shutdown hook, request đang xử lý, kết nối bị treo và thời gian chờ trước khi chỉ tăng timeout.

## 8. Khi nào cần init shim như --init?

Nếu tiến trình chính có thể tạo tiến trình con nhưng không thu nhận zombie hoặc không chuyển tiếp tín hiệu đúng cách, có thể đặt một init shim nhỏ làm PID 1. Docker hỗ trợ tùy chọn **--init**:

~~~bash
docker run --init --name worker my-worker:1.0
~~~

Init shim như tini thường thực hiện các trách nhiệm cơ bản:

- Làm PID 1 trong PID namespace.
- Forward tín hiệu đến tiến trình ứng dụng.
- Thu nhận tiến trình con đã kết thúc để tránh zombie.
- Theo dõi tiến trình ứng dụng và phản ánh trạng thái thoát.

Ứng dụng khi đó chạy như tiến trình con của init shim:

~~~text
PID 1: init shim
  └── PID 2: application
        ├── worker child
        └── helper child
~~~

Với Docker Compose có thể bật init:

~~~yaml
services:
  worker:
    image: my-worker:1.0
    init: true
~~~

Init shim hữu ích khi ứng dụng có nhiều tiến trình con hoặc runtime của ứng dụng không xử lý đầy đủ việc thu nhận tiến trình. Nó không thay thế việc ứng dụng phải xử lý shutdown đúng cách, đóng tài nguyên và trả exit code có ý nghĩa.

Không cần thêm một init system đầy đủ chỉ để giữ container sống. Nếu chỉ có một tiến trình ứng dụng, chạy trực tiếp ở foreground thường đơn giản hơn.

## 9. Cấu hình các ứng dụng thường chạy dưới dạng daemon

Nhiều phần mềm máy chủ có tùy chọn foreground riêng:

| Phần mềm | Cách chạy trong container | Ghi chú |
|---|---|---|
| Nginx | **nginx -g 'daemon off;'** | Không fork vào background |
| Apache HTTP Server | **httpd -DFOREGROUND** | Giữ tiến trình server ở foreground |
| Redis | **redis-server --daemonize no** | Tắt chế độ daemon |
| Supervisord | **supervisord -n** | Chạy supervisor ở foreground nếu thực sự cần quản lý nhiều process |
| Node.js | **node server.js** | Chạy tiến trình Node trực tiếp |
| Java | **java -jar app.jar** | JVM chạy làm tiến trình chính |
| Gunicorn | **gunicorn --workers 4 module:app** | Không dùng tùy chọn daemon hóa |

Ví dụ Dockerfile cho Nginx:

~~~dockerfile
FROM nginx:alpine
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
~~~

Ví dụ Dockerfile cho Redis:

~~~dockerfile
FROM redis:7
CMD ["redis-server", "--daemonize", "no"]
~~~

Các image chính thức thường đã cấu hình chế độ foreground phù hợp. Khi dùng image tự xây dựng hoặc thay command mặc định, hãy kiểm tra tài liệu của phiên bản phần mềm để chọn tùy chọn foreground chính xác.

## 10. Một container có nên chạy nhiều tiến trình?

Nguyên tắc phổ biến là mỗi container tập trung vào một dịch vụ hoặc một vai trò chính. Điều này giúp vòng đời, log, scaling, health check và tài nguyên dễ quản lý. Tuy nhiên, không có quy tắc tuyệt đối rằng container chỉ được phép có một process.

Một số trường hợp có thể cần nhiều tiến trình gắn bó chặt chẽ:

- Một ứng dụng cần helper process để xử lý tác vụ phụ.
- Tiến trình chính cần một agent cục bộ hoặc proxy sidecar chạy trong cùng container.
- Một image đóng gói dịch vụ legacy có nhiều tiến trình cần khởi chạy đồng thời.

Nếu chạy nhiều tiến trình trong cùng container, cần một process supervisor hoặc init phù hợp làm PID 1. Supervisor phải:

- Khởi chạy từng tiến trình với cấu hình rõ ràng.
- Theo dõi trạng thái và exit code của từng tiến trình.
- Forward tín hiệu dừng đến các tiến trình con.
- Đợi các tiến trình kết thúc và thu nhận chúng.
- Quyết định container nên thoát khi tiến trình thiết yếu lỗi hay có chính sách restart nội bộ.
- Ghi log ra stdout/stderr hoặc chuyển đến hệ thống log có thể quan sát.

Không nên tạo shell script tự chạy nhiều lệnh ở background rồi chờ vô hạn mà không giám sát trạng thái. Nếu một tiến trình thiết yếu chết, container có thể vẫn ở trạng thái running dù dịch vụ thực tế đã hỏng.

## 11. Log và health check khi tiến trình chạy foreground

Ứng dụng container nên ghi log vận hành ra stdout và stderr để runtime hoặc nền tảng triển khai thu thập:

~~~bash
docker logs --follow api-service
~~~

Tránh chỉ ghi log vào file bên trong writable layer nếu không có cơ chế mount, rotate và thu thập phù hợp. Khi container bị xóa, writable layer có thể bị loại bỏ và log cũng mất theo.

Health check giúp đánh giá trạng thái ứng dụng ngoài việc tiến trình còn sống hay không:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -q -O - http://127.0.0.1:8080/health || exit 1
~~~

Health check không thay thế việc chạy foreground. Tiến trình chính vẫn phải tồn tại và xử lý tín hiệu; health check chỉ bổ sung tín hiệu về khả năng phục vụ của ứng dụng.

Một tiến trình có thể đang running nhưng health check báo unhealthy. Ngược lại, health check thành công trong một thời điểm không bảo đảm ứng dụng sẽ tiếp tục hoạt động. Kết hợp trạng thái tiến trình, log, health check và giám sát bên ngoài để đánh giá dịch vụ.

## 12. Thực hành so sánh foreground với daemon hóa

Tạo một Dockerfile thử nghiệm:

~~~dockerfile
FROM alpine:3.20
CMD ["sh", "-c", "while true; do date; sleep 5; done"]
~~~

Build và chạy ở foreground:

~~~bash
docker build -t foreground-demo:1.0 .
docker run --name foreground-demo foreground-demo:1.0
~~~

Tiến trình shell giữ container hoạt động và ghi thời gian theo chu kỳ. Mở terminal khác để kiểm tra:

~~~bash
docker ps --filter name=foreground-demo
docker top foreground-demo
~~~

Dừng container:

~~~bash
docker stop --time 10 foreground-demo
~~~

Với ví dụ daemon hóa, dùng một chương trình có tùy chọn fork/background và quan sát tiến trình cha kết thúc. Khi tiến trình chính kết thúc, container sẽ chuyển sang exited; các tiến trình còn lại trong container không được runtime giữ như một dịch vụ độc lập.

Có thể quan sát exit code và thời điểm kết thúc:

~~~bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} finished={{.State.FinishedAt}}' \
  foreground-demo
~~~

Thực hành này minh họa mối liên hệ giữa tiến trình chính và trạng thái container. Khi hoàn tất, xóa container và image thử nghiệm:

~~~bash
docker rm foreground-demo
docker image rm foreground-demo:1.0
~~~

## 13. Những lỗi thường gặp khi ứng dụng daemon hóa

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Container thoát ngay sau khi khởi động | Tiến trình cha daemon hóa rồi kết thúc | Dùng chế độ foreground của ứng dụng |
| Container running nhưng không có dịch vụ | Shell hoặc wrapper còn sống trong khi ứng dụng con đã chết | Dùng exec form, giám sát exit code của tiến trình chính |
| docker stop chờ hết timeout rồi SIGKILL | PID 1 không nhận hoặc không forward SIGTERM | Dùng exec form, sửa entrypoint script và signal handler |
| Có nhiều zombie process | PID 1 không thu nhận tiến trình con | Sửa ứng dụng hoặc dùng init shim như --init |
| Log không xuất hiện trong docker logs | Ứng dụng ghi vào file hoặc chuyển log sang background | Cấu hình log ra stdout/stderr |
| Container không thoát khi ứng dụng đã lỗi | Wrapper hoặc supervisor không phát hiện tiến trình thiết yếu đã chết | Theo dõi process con và truyền exit status phù hợp |
| Shutdown làm mất dữ liệu | Ứng dụng không xử lý SIGTERM hoặc grace period quá ngắn | Thực hiện graceful shutdown và lưu dữ liệu bền vững |

## 14. Checklist chuẩn bị tiến trình ứng dụng

Trước khi phát hành image, hãy xác nhận:

- Command chính chạy ở foreground và không tự daemon hóa.
- ENTRYPOINT/CMD dùng exec form khi phù hợp.
- Nếu có entrypoint script, script dùng exec để thay thế chính nó bằng ứng dụng.
- Tiến trình chính xử lý SIGTERM và thoát có trật tự.
- Grace period đủ cho ứng dụng hoàn tất shutdown.
- Ứng dụng ghi log ra stdout/stderr hoặc có cơ chế thu thập rõ ràng.
- Tiến trình con được thu nhận; dùng init shim nếu ứng dụng không tự làm tốt.
- Nếu chạy nhiều process, có supervisor quản lý trạng thái và tín hiệu.
- Health check phản ánh khả năng phục vụ của ứng dụng.
- Dữ liệu cần giữ được lưu trên volume hoặc storage bền vững, không phụ thuộc writable layer.
- Không dùng một tiến trình giả hoặc vòng lặp vô hạn chỉ để giữ container ở trạng thái running.

## Kết luận

Container runtime theo dõi tiến trình chính để xác định vòng đời container. Chạy ứng dụng trực tiếp ở foreground giúp runtime gửi tín hiệu, nhận exit code và giám sát trạng thái rõ ràng. Dùng exec form cho ENTRYPOINT/CMD, kết thúc entrypoint script bằng exec và cấu hình daemon chạy foreground để tránh shell trung gian hoặc tiến trình cha thoát quá sớm. PID 1 cần xử lý tín hiệu và thu nhận tiến trình con; nếu ứng dụng chưa đảm nhiệm tốt, có thể dùng init shim như --init. Khi kết hợp graceful shutdown, log stdout/stderr và health check, ứng dụng sẽ vận hành dễ dự đoán hơn trong container.
