# Dùng init tối giản khi ứng dụng không thu hồi tiến trình con

Trong container, tiến trình chính thường chạy với PID 1 bên trong PID namespace của container. PID 1 có trách nhiệm quan trọng đối với vòng đời tiến trình: nhận tín hiệu dừng, chuyển tín hiệu đến ứng dụng và thu hồi tiến trình con đã kết thúc. Một ứng dụng được viết cho môi trường máy chủ thông thường có thể không thực hiện đầy đủ các trách nhiệm này. Khi đó, một init tối giản như Tini hoặc dumb-init có thể đứng làm PID 1, chuyển tín hiệu đến ứng dụng và thu hồi các tiến trình mồ côi đã được chuyển giao cho nó.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quản lý PID 1 và tiến trình con là một phần thiết yếu của vận hành container ổn định, đặc biệt khi cần dừng ứng dụng có trật tự và tránh tích tụ zombie process.

## 1. Vì sao container cần quan tâm đến PID 1?

Container không phải một máy chủ Linux đầy đủ với hệ thống init thông thường. Runtime tạo ra các namespace và cấu hình cần thiết rồi khởi chạy tiến trình được khai báo làm tiến trình chính. Trong PID namespace của container, tiến trình đầu tiên được tạo có PID 1.

Tiến trình PID 1 có vai trò đặc biệt trong kernel:

- Là điểm nhận tín hiệu dừng chính mà runtime hoặc công cụ điều khiển container gửi đến.
- Nhận trách nhiệm nhận nuôi các tiến trình mồ côi trong PID namespace khi chúng không còn parent phù hợp.
- Phải thu hồi các tiến trình con đã kết thúc bằng cơ chế wait để giải phóng entry tương ứng trong bảng tiến trình.
- Khi PID 1 của một PID namespace kết thúc, kernel sẽ kết thúc các tiến trình còn lại trong namespace đó.

Trên máy chủ thông thường, vai trò này thường do init system như systemd đảm nhiệm. Trong container một tiến trình, ứng dụng thường được chạy trực tiếp làm PID 1. Nếu ứng dụng chỉ được thiết kế để xử lý request mà không quản lý tín hiệu và tiến trình con, nó có thể không thực hiện tốt các trách nhiệm của PID 1.

### 1.1. Cây tiến trình trong container

Ví dụ một ứng dụng web tạo tiến trình phụ để chạy tác vụ nền:

~~~text
PID 1  app-server
 ├─ PID 8  worker
 └─ PID 9  helper
~~~

Khi một tiến trình cha kết thúc trong khi tiến trình con vẫn còn chạy, tiến trình con trở thành orphan process. Kernel chuyển tiến trình mồ côi cho một tiến trình nhận nuôi phù hợp: trước hết là tiến trình được đăng ký làm child subreaper gần nhất trong cùng PID namespace, nếu có; nếu không, tiến trình init của PID namespace sẽ nhận nuôi.

Tiến trình nhận nuôi cần gọi wait hoặc waitpid để thu hồi tiến trình con sau khi nó kết thúc. Nếu không, tiến trình đã kết thúc có thể vẫn tồn tại dưới trạng thái zombie.

### 1.2. Zombie process là gì?

Khi một tiến trình con kết thúc, kernel giữ lại một phần thông tin của nó, bao gồm PID và trạng thái kết thúc, để tiến trình cha có thể đọc kết quả thông qua wait. Trong thời gian chờ cha thu hồi, tiến trình ở trạng thái zombie, thường được hiển thị bằng ký tự Z trong cột trạng thái của ps.

Zombie process:

- Đã kết thúc và không còn thực thi mã hoặc tiêu thụ CPU như một tiến trình đang chạy.
- Vẫn giữ một entry trong bảng tiến trình để cha có thể lấy exit status.
- Được loại bỏ khỏi bảng tiến trình khi parent gọi wait hoặc khi tiến trình được chuyển giao cho một tiến trình nhận nuôi và tiến trình đó thu hồi.
- Có thể tích tụ nếu parent liên tục tạo child process nhưng không thu hồi chúng.

Zombie không giống tiến trình đang chạy nền. Gửi SIGKILL đến một zombie không giải quyết được vấn đề vì tiến trình đó đã kết thúc; cần xử lý parent có trách nhiệm gọi wait hoặc để tiến trình được nhận nuôi và thu hồi đúng cách.

## 2. Ứng dụng không thu hồi tiến trình con gây ra vấn đề gì?

Một ứng dụng có thể tạo tiến trình con bằng fork, spawn hoặc một thư viện thực thi lệnh ngoài. Khi child kết thúc, parent phải thu hồi trạng thái của nó. Trên hệ thống dài hạn, việc bỏ sót wait có thể khiến số lượng zombie tăng dần.

Ví dụ, một service gọi chương trình xử lý file cho mỗi request. Nếu chương trình con kết thúc nhưng service không gọi wait, mỗi lần xử lý có thể để lại một zombie. Sau nhiều request, bảng tiến trình có thể chứa rất nhiều zombie và hệ thống có thể gặp giới hạn PID hoặc khó tạo tiến trình mới.

Các dấu hiệu thường thấy:

- Lệnh ps hiển thị nhiều tiến trình có trạng thái Z hoặc Z+.
- Số lượng process tăng dần dù tải ứng dụng không tăng tương ứng.
- Ứng dụng gặp lỗi tạo tiến trình mới hoặc log xuất hiện lỗi tài nguyên.
- Container khó dừng sạch vì tiến trình chính không xử lý tín hiệu đúng cách.

### 2.1. Phân biệt zombie với orphan

Hai trạng thái thường bị nhầm:

| Khái niệm | Ý nghĩa | Ai cần xử lý? |
|---|---|---|
| Orphan process | Tiến trình còn chạy nhưng parent đã kết thúc | Kernel chuyển cho child subreaper gần nhất hoặc PID 1 của namespace |
| Zombie process | Tiến trình con đã kết thúc nhưng chưa được parent thu hồi | Parent hiện tại phải gọi wait; nếu được nhận nuôi thì tiến trình nhận nuôi thu hồi |

Một orphan process không nhất thiết là zombie. Nó có thể tiếp tục chạy bình thường dưới parent mới. Sau khi nó kết thúc, parent nhận nuôi phải gọi wait để tránh zombie.

### 2.2. Giới hạn quan trọng: init không thay parent thu hồi mọi child trực tiếp

Init tối giản giúp thu hồi các tiến trình mồ côi được chuyển giao cho nó. Nó không thể tự ý thu hồi zombie vẫn còn là child của một ứng dụng parent đang sống. Nếu ứng dụng tạo một child, child kết thúc và ứng dụng vẫn giữ quan hệ parent nhưng không gọi wait, zombie đó tiếp tục thuộc ứng dụng. Init ở phía trên không thể gọi wait thay ứng dụng cho child trực tiếp này.

Vì vậy, init tối giản không thay thế việc sửa lỗi quản lý tiến trình trong ứng dụng. Nếu chính ứng dụng liên tục tạo child process trực tiếp và bỏ qua wait trong khi vẫn chạy, cần sửa ứng dụng hoặc thay đổi thiết kế để parent thu hồi child đúng cách.

## 3. Init tối giản thực hiện những nhiệm vụ nào?

Một init tối giản được đặt làm PID 1 và thường chạy ứng dụng như child process của nó. Công cụ init nhỏ gọn tập trung vào một số trách nhiệm cốt lõi:

1. Khởi chạy chương trình ứng dụng được truyền làm đối số.
2. Nhận tín hiệu gửi đến PID 1 và chuyển tiếp tín hiệu đến ứng dụng hoặc nhóm tiến trình theo cấu hình.
3. Theo dõi child process và gọi wait để thu hồi các tiến trình mồ côi đã được chuyển giao.
4. Chờ tiến trình ứng dụng chính kết thúc, sau đó trả exit status phù hợp để runtime ghi nhận kết quả container.

Luồng tiến trình điển hình:

~~~mermaid
flowchart TD
    A[Docker Engine hoặc runtime] -->|SIGTERM| B[Init tối giản, PID 1]
    B -->|Chuyển tín hiệu| C[Ứng dụng]
    C --> D[Ứng dụng dừng nhận việc mới]
    D --> E[Hoàn tất hoặc hủy công việc đang chạy]
    E --> F[Ứng dụng kết thúc]
    F --> B
    B -->|wait và thu hồi child đã kết thúc| G[Exit status của container]
~~~

Sơ đồ mô tả luồng khái quát. Tín hiệu thực tế được chuyển tiếp theo hành vi và tùy chọn của init; một số công cụ có chế độ gửi đến process group để xử lý cả cây tiến trình.

### 3.1. Chuyển tiếp tín hiệu

Khi chạy lệnh dừng container, Docker thường gửi stop signal được cấu hình, mặc định là SIGTERM, đến tiến trình chính của container. Nếu init tối giản là PID 1, nó nhận tín hiệu rồi chuyển tiếp đến ứng dụng. Ứng dụng có thể xử lý tín hiệu để:

- Ngừng nhận request hoặc công việc mới.
- Hoàn tất request đang xử lý trong giới hạn thời gian.
- Đóng kết nối database, message broker và socket.
- Ghi dữ liệu cần thiết và giải phóng tài nguyên.
- Kết thúc với exit status phù hợp.

Nếu container không dừng trong thời gian grace period, runtime có thể gửi SIGKILL để kết thúc các tiến trình còn lại. SIGKILL không thể bị bắt hoặc bỏ qua, vì vậy ứng dụng không còn cơ hội thực hiện cleanup sau khi tín hiệu này được gửi.

PID 1 có quy tắc xử lý tín hiệu đặc biệt trong Linux. Một số tín hiệu có hành động mặc định là kết thúc tiến trình có thể không làm PID 1 kết thúc nếu PID 1 chưa cài handler phù hợp. Vì vậy, ứng dụng chạy trực tiếp làm PID 1 cần chủ động cài signal handler. Init tối giản thường giải quyết phần nhận và chuyển tiếp tín hiệu, nhưng ứng dụng vẫn phải xử lý tín hiệu được chuyển đến.

### 3.2. Chuyển tín hiệu đến tiến trình hay process group?

Một ứng dụng có thể tạo thêm nhiều tiến trình con. Nếu init chỉ chuyển tín hiệu đến child trực tiếp, tiến trình con đó cần tiếp tục chuyển tín hiệu đến các tiến trình con của nó. Nếu ứng dụng không làm việc này, một số tiến trình trong cây có thể không nhận tín hiệu dừng.

Một số init hỗ trợ chuyển tiếp tín hiệu đến process group thay vì chỉ child trực tiếp. Ví dụ Tini có tùy chọn process-group forwarding. Việc chọn chế độ nào phụ thuộc cách ứng dụng tạo tiến trình và cách chúng quản lý nhóm tiến trình. Cần đọc tài liệu của công cụ đang dùng và thử nghiệm với cây tiến trình thực tế.

Không nên mặc định rằng mọi init tối giản đều chuyển tín hiệu theo cùng một cách. Hãy kiểm tra hành vi khi ứng dụng tạo subprocess, shell hoặc worker riêng.

### 3.3. Thu hồi tiến trình mồ côi

Init tối giản ở vị trí PID 1 có thể nhận nuôi orphan process trong PID namespace khi parent của chúng kết thúc. Sau khi các tiến trình đó kết thúc, init gọi wait hoặc waitpid để lấy exit status và giải phóng entry zombie.

Một số init cũng có chế độ child subreaper khi chạy không phải PID 1. Khi đó, tiến trình có thể nhận nuôi các orphan descendant trong phạm vi tiến trình của nó theo quy tắc của kernel. Đây là cơ chế riêng với việc đơn thuần làm PID 1; hãy kiểm tra tùy chọn và tài liệu công cụ trước khi dựa vào hành vi này.

## 4. Chọn init tối giản nào?

Hai công cụ thường gặp là Tini và dumb-init. Chúng được thiết kế nhỏ gọn để làm PID 1 cho container và giải quyết các vấn đề về tín hiệu, tiến trình mồ côi.

| Công cụ | Vai trò chính | Điểm cần lưu ý |
|---|---|---|
| Tini | Init tối giản, chuyển tín hiệu và thu hồi child process | Có thể dùng trực tiếp trong image hoặc thông qua tùy chọn init của Docker |
| dumb-init | Init tối giản, quản lý tín hiệu và tiến trình con | Có hành vi chuyển tín hiệu theo process group; kiểm tra tùy chọn khi cần thay đổi |
| Init system đầy đủ | Quản lý nhiều service, dependency và vòng đời hệ thống | Thường nặng hơn nhu cầu của container chỉ chạy một ứng dụng |

Chọn công cụ dựa trên nhu cầu thực tế. Với container chỉ chạy một ứng dụng và cần chuyển tín hiệu cùng thu hồi orphan, init nhỏ thường đủ. Nếu container thực sự phải chạy nhiều service độc lập, cần dependency, restart policy nội bộ và quản lý log riêng, hãy cân nhắc supervisor hoặc thiết kế tách thành nhiều container.

## 5. Dùng init tối giản với Docker

### 5.1. Dùng tùy chọn --init

Docker CLI hỗ trợ tùy chọn **--init** khi tạo container. Docker sẽ chèn một init process nhỏ làm PID 1 và chạy lệnh container bên dưới nó.

~~~bash
docker run -d \
  --name worker-api \
  --init \
  example/worker-api:1.0
~~~

Với cách này, image không nhất thiết phải tự đóng gói Tini nếu Docker Engine được cài đặt và cấu hình hỗ trợ init binary. Init process do engine cung cấp sẽ làm PID 1, chuyển tiếp tín hiệu và thu hồi tiến trình con theo hành vi của init đó.

Trong Docker Compose, có thể bật init cho service:

~~~yaml
services:
  worker-api:
    image: example/worker-api:1.0
    init: true
    stop_grace_period: 30s
~~~

Thuộc tính stop_grace_period đặt thời gian chờ trước khi Compose buộc dừng container theo chính sách runtime. Giá trị cần dựa trên thời gian cleanup thực tế của ứng dụng.

### 5.2. Đóng gói Tini trong image

Nếu muốn image tự mang theo init binary và không phụ thuộc tùy chọn của người chạy container, có thể cài hoặc copy Tini vào image rồi đặt làm ENTRYPOINT:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache tini
WORKDIR /app
COPY server /app/server
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["/app/server"]
~~~

Đường dẫn Tini phụ thuộc package và image nền. Hãy kiểm tra đường dẫn binary trong image thực tế. Dấu phân cách -- báo cho Tini biết các đối số sau đó là chương trình cần khởi chạy.

Với image distroless hoặc image tối giản không có package manager, có thể copy binary init đã được xác minh từ một build stage phù hợp. Cần kiểm tra kiến trúc CPU, thư viện runtime, nguồn tải, digest và chữ ký của binary trước khi đưa vào image phát hành.

### 5.3. Dùng wrapper script đúng cách

Một số image cần script để chuẩn bị cấu hình hoặc quyền trước khi chạy ứng dụng. Script nên thay thế chính nó bằng ứng dụng bằng lệnh exec:

~~~sh
#!/bin/sh
set -eu

# Chuẩn bị cấu hình hoặc thư mục cần thiết
exec "$@"
~~~

Dockerfile có thể khai báo:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/app/server"]
~~~

Lệnh exec thay tiến trình shell bằng chương trình đích, giúp ứng dụng trở thành child trực tiếp của init hoặc trở thành PID 1 nếu không có init trung gian. Nếu script chạy ứng dụng như một child mà không exec, shell vẫn là parent và có thể không chuyển tín hiệu hoặc thu hồi tiến trình con đúng cách.

## 6. Vòng đời dừng container khi có init

Khi dừng một container, quy trình thường diễn ra như sau:

1. Người vận hành hoặc nền tảng yêu cầu dừng container.
2. Runtime gửi stop signal đến PID 1 của container; mặc định Docker thường dùng SIGTERM.
3. Init tối giản nhận tín hiệu và chuyển tiếp theo chính sách của nó.
4. Ứng dụng ngừng nhận công việc mới, hoàn tất hoặc hủy công việc đang chạy và đóng tài nguyên.
5. Ứng dụng kết thúc; init thu hồi child process đã kết thúc và trả exit status.
6. Nếu hết grace period mà container vẫn chưa dừng, runtime gửi SIGKILL để buộc kết thúc.

Có thể chỉ định thời gian chờ khi dừng container:

~~~bash
docker stop --time 30 worker-api
~~~

Giá trị 30 là ví dụ tính bằng giây. Thời gian phù hợp phụ thuộc thời gian xử lý request, đóng kết nối và hoàn tất công việc nền. Nếu thời gian quá ngắn, runtime có thể buộc dừng trước khi ứng dụng hoàn tất cleanup. Nếu quá dài, quá trình rollout hoặc thay thế container có thể chậm.

### 6.1. Exit status

Init tối giản thường trả exit status của tiến trình ứng dụng chính sau khi tiến trình đó kết thúc. Nhờ vậy, Docker và hệ thống điều phối có thể nhận biết container kết thúc thành công hay thất bại.

Không nên để wrapper script luôn trả về mã 0 bất kể kết quả ứng dụng. Nếu script hoặc supervisor che mất exit status, hệ thống giám sát và chính sách restart có thể đánh giá sai trạng thái workload.

### 6.2. Init không thay thế health check

Init quản lý tín hiệu và tiến trình con. Nó không chứng minh ứng dụng đã sẵn sàng nhận traffic, không kiểm tra database, không tự phục hồi lỗi nghiệp vụ và không thay thế health check. Cần cấu hình health check hoặc readiness probe phù hợp với nền tảng triển khai.

## 7. Kiểm tra ứng dụng có cần init tối giản hay không

Không phải container nào cũng cần thêm init. Nếu ứng dụng đã xử lý tín hiệu, gọi wait đúng cách, quản lý cây tiến trình và chạy trực tiếp làm PID 1, có thể không cần init trung gian. Tuy nhiên, với ứng dụng legacy, ứng dụng gọi subprocess qua thư viện hoặc workload có nhiều child process, init tối giản có thể tăng độ tin cậy khi vận hành.

### 7.1. Quan sát tiến trình trong container

Nếu image có công cụ ps, có thể xem cây tiến trình và trạng thái:

~~~bash
docker exec worker-api ps -o pid,ppid,stat,cmd
~~~

Trạng thái có ký tự Z cho biết zombie. Có thể kiểm tra thêm từ host bằng:

~~~bash
docker top worker-api
~~~

Lệnh hiển thị tiến trình của container từ góc nhìn host; PID host có thể khác PID trong PID namespace container. Khi đối chiếu, cần phân biệt PID hiển thị trong namespace và PID của host.

### 7.2. Thử nghiệm hành vi dừng

Trong môi trường kiểm thử, chạy container với và không có init, sau đó:

- Quan sát PID 1 và cây tiến trình.
- Tạo workload thử nghiệm sinh child process rồi để child kết thúc.
- Kiểm tra tiến trình mồ côi được nhận nuôi và thu hồi hay không.
- Gửi SIGTERM bằng cách dừng container và quan sát ứng dụng có cleanup đúng không.
- Đo thời gian dừng và kiểm tra exit status.
- Xác nhận không còn tiến trình ngoài dự kiến sau khi container kết thúc.

Không dùng một thử nghiệm chỉ tạo child process trực tiếp rồi bỏ qua wait để kết luận rằng init đã xử lý được lỗi. Nếu parent ứng dụng vẫn sống và giữ child zombie, init không thể thu hồi thay parent. Bài thử nên mô phỏng đúng kiểu quan hệ parent-child của workload thực tế.

### 7.3. Chẩn đoán các dấu hiệu thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Container bỏ qua SIGTERM rồi bị SIGKILL | PID 1 không cài handler phù hợp hoặc ứng dụng không nhận tín hiệu | Dùng init chuyển tiếp tín hiệu và sửa ứng dụng xử lý graceful shutdown |
| Có nhiều zombie process | Parent không gọi wait hoặc tiến trình mồ côi không được init thu hồi | Xác định PPID; sửa parent hoặc thêm init để thu hồi orphan |
| Tiến trình con không dừng cùng ứng dụng | Tín hiệu chỉ đến child trực tiếp hoặc wrapper không chuyển tiếp | Kiểm tra process group và cấu hình forwarding |
| Container thoát nhưng mã lỗi không đúng | Wrapper hoặc init không giữ exit status mong muốn | Kiểm tra ENTRYPOINT, exec và hành vi trả mã thoát |
| Ứng dụng vẫn mất dữ liệu khi dừng | Grace period quá ngắn hoặc ứng dụng không hoàn tất cleanup | Điều chỉnh thời gian dừng và xử lý tín hiệu trong ứng dụng |

## 8. Những trường hợp init tối giản không giải quyết được

Init tối giản không phải process supervisor đầy đủ. Nó không tự động:

- Khởi động lại ứng dụng con khi ứng dụng bị lỗi.
- Quản lý dependency giữa nhiều dịch vụ.
- Khởi chạy cron, logging agent hoặc nhiều daemon độc lập theo thứ tự.
- Sửa lỗi ứng dụng giữ zombie child trực tiếp trong khi parent vẫn còn sống.
- Bảo đảm ứng dụng xử lý SIGTERM, flush dữ liệu hoặc hoàn tất request.
- Thay thế health check, readiness, liveness hoặc giám sát tài nguyên.

Nếu container cần nhiều tiến trình độc lập, hãy đánh giá xem chúng có thể tách thành các container riêng hay không. Mỗi container có vòng đời, health check và chính sách restart riêng sẽ dễ quan sát và mở rộng hơn. Nếu nhiều tiến trình bắt buộc phải cùng một đơn vị triển khai, dùng supervisor phù hợp và xác định rõ trách nhiệm restart, log, tín hiệu và exit status.

## 9. Lưu ý khi triển khai trên nền tảng điều phối

Các nền tảng điều phối thường gửi tín hiệu kết thúc đến tiến trình chính của container rồi chờ trong một khoảng thời gian trước khi buộc dừng. Vì vậy, ứng dụng cần xử lý tín hiệu đúng cách và container cần có PID 1 phù hợp.

Trong Kubernetes, thời gian chờ kết thúc Pod được kiểm soát bằng termination grace period. Container nhận tín hiệu kết thúc theo cấu hình runtime và sau đó có thể bị kết thúc cưỡng bức khi hết thời gian. Kubernetes không tự động bảo đảm ứng dụng trong mọi image có một init tối giản chuyển tiếp tín hiệu; nếu cần, hãy đóng gói init trong image hoặc dùng cơ chế phù hợp của runtime và nền tảng.

Khi dùng init, cần kiểm tra:

- Init có thực sự là PID 1 trong PID namespace của container không.
- Tín hiệu kết thúc được chuyển đến đúng tiến trình hoặc process group không.
- Grace period đủ cho ứng dụng hoàn tất cleanup không.
- Ứng dụng trả exit status đúng và không để tiến trình nền ngoài dự kiến.
- Các probe và cơ chế restart phản ánh trạng thái ứng dụng thay vì chỉ trạng thái init.

## 10. Những hiểu lầm thường gặp

**“PID 1 chỉ là một PID như mọi PID khác.”** PID 1 trong PID namespace có trách nhiệm đặc biệt đối với tín hiệu, nhận nuôi orphan và vòng đời namespace.

**“Chỉ cần thêm init là mọi zombie sẽ biến mất.”** Init thu hồi tiến trình mồ côi đã được chuyển giao. Zombie vẫn là child của ứng dụng parent đang sống phải được chính parent đó thu hồi.

**“Zombie đang dùng CPU nên cần kill.”** Zombie đã kết thúc và không chạy mã. Cần xử lý parent gọi wait; gửi SIGKILL cho zombie không giải phóng entry của nó.

**“Init tối giản sẽ tự khởi động lại ứng dụng khi ứng dụng lỗi.”** Nhiệm vụ chính của init nhỏ là chuyển tín hiệu và thu hồi tiến trình. Restart policy thuộc runtime hoặc supervisor phù hợp.

**“Có init thì ứng dụng không cần signal handler.”** Init chuyển tín hiệu đến ứng dụng; ứng dụng vẫn cần xử lý graceful shutdown nếu muốn hoàn tất công việc và giải phóng tài nguyên.

**“Shell form và exec form của ENTRYPOINT tương đương.”** Shell form có thể đặt shell làm tiến trình trung gian và làm phức tạp việc chuyển tín hiệu. Exec form hoặc wrapper dùng exec giúp tiến trình đích nhận tín hiệu trực tiếp hơn.

## 11. Nguyên tắc vận hành

Hãy xác định tiến trình nào là PID 1 trong container và kiểm tra cách ứng dụng quản lý child process. Nếu ứng dụng không thu hồi orphan process hoặc không phù hợp với vai trò PID 1, dùng init tối giản để làm PID 1, chuyển tiếp tín hiệu và thu hồi tiến trình mồ côi. Đồng thời, sửa ứng dụng nếu nó bỏ qua wait đối với child trực tiếp vẫn còn thuộc quyền quản lý của nó.

Kết hợp init với exec form, signal handling trong ứng dụng, grace period phù hợp, health check và giám sát số lượng zombie. Khi container có nhiều tiến trình độc lập, chọn supervisor hoặc tách workload theo trách nhiệm rõ ràng. Cách tổ chức này giúp container dừng có trật tự, tránh tích tụ tiến trình mồ côi và cung cấp exit status đáng tin cậy cho hệ thống triển khai.
