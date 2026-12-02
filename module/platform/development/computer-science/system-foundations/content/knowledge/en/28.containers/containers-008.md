# PID 1, truyền tín hiệu, thu hồi tiến trình con và tắt container

Container thường được khởi chạy như một nhóm tiến trình nằm trong các namespace và cgroup riêng. Trong PID namespace của container, tiến trình đầu tiên nhận PID 1. Tiến trình này có vai trò đặc biệt trong nhân Linux: nó là gốc của cây tiến trình trong namespace, nhận các tiến trình mồ côi khi không còn tiến trình cha phù hợp và phải thu hồi trạng thái của những tiến trình con đã kết thúc. Khi container được yêu cầu dừng, runtime thường gửi tín hiệu đến tiến trình chính này trước.

Nếu PID 1 không xử lý tín hiệu đúng cách hoặc không thu hồi tiến trình con, container có thể mất nhiều thời gian để dừng, bỏ qua bước dọn dẹp hoặc tích lũy tiến trình zombie. Hiểu vòng đời của PID 1 giúp thiết kế image, entrypoint và ứng dụng có thể khởi động, giám sát và kết thúc ổn định.

Sau bài học, người học có thể:

- Giải thích PID 1 trong PID namespace khác PID 1 trên máy host như thế nào.
- Mô tả vai trò của PID 1 trong việc nhận tín hiệu và thu hồi tiến trình con.
- Phân biệt tiến trình mồ côi với tiến trình zombie.
- Giải thích cách Docker và Kubernetes yêu cầu container tắt, cùng ý nghĩa của SIGTERM và SIGKILL.
- Chọn cách chạy ứng dụng, shell wrapper hoặc init nhỏ để truyền tín hiệu và dọn dẹp tiến trình đúng cách.

## 1. PID 1 trong PID namespace

PID (process identifier) là mã định danh một tiến trình trong một PID namespace. Một container thông thường có PID namespace riêng, vì vậy tiến trình chính của nó nhìn thấy mình là PID 1. Trên máy host, cùng tiến trình đó có thể mang một PID khác. PID 1 trong container không phải PID 1 của toàn bộ hệ thống Linux.

Ví dụ, tiến trình máy chủ có thể có PID 24870 trên host nhưng nhìn thấy PID 1 bên trong container. Một tiến trình worker con có thể có PID 24891 trên host và PID 7 trong container. Hai cách đánh số cùng mô tả các tiến trình đó ở hai namespace khác nhau.

~~~text
PID namespace của host
  PID 1       systemd
  PID 24870   tiến trình chính của container
  PID 24891     worker con

PID namespace của container
  PID 1       tiến trình chính của container
  PID 7         worker con
~~~

PID 1 là gốc của cây tiến trình trong namespace. Nó thường đảm nhiệm ba việc:

1. Chạy chương trình chính hoặc một init nhỏ làm tiến trình trung gian.
2. Nhận và xử lý tín hiệu dừng do runtime gửi đến tiến trình chính.
3. Thu hồi trạng thái của tiến trình con khi chúng kết thúc, kể cả những tiến trình mồ côi được chuyển quyền quản lý về PID 1.

Container không bị giới hạn chỉ có một tiến trình. Một ứng dụng có thể tạo worker, subprocess hoặc tiến trình phụ trợ. Tuy vậy, container thường được tổ chức quanh một dịch vụ chính; các tiến trình còn lại phải có cơ chế quản lý vòng đời rõ ràng.

## 2. Vì sao PID 1 có hành vi đặc biệt?

Trên Linux, tiến trình PID 1 trong một PID namespace đóng vai trò init của namespace đó. Một số hành vi mặc định của tín hiệu đối với PID 1 khác với tiến trình thông thường. Chẳng hạn, nếu PID 1 chưa cài trình xử lý cho SIGTERM, hành động mặc định vốn thường kết thúc tiến trình có thể không làm PID 1 thoát. SIGKILL và SIGSTOP là ngoại lệ: chúng vẫn có hiệu lực và không thể bị bắt hoặc bỏ qua.

Điều này giải thích một lỗi phổ biến: ứng dụng được khởi chạy trực tiếp làm PID 1 nhưng không cài handler cho SIGTERM. Khi người vận hành chạy lệnh dừng container, runtime gửi SIGTERM, ứng dụng tiếp tục chạy vì không xử lý tín hiệu đó. Hết thời gian chờ, runtime phải gửi SIGKILL để buộc container kết thúc.

PID 1 cũng có trách nhiệm thu hồi tiến trình con. Khi một tiến trình con kết thúc, kernel giữ lại một phần thông tin của nó, bao gồm mã thoát, cho đến khi tiến trình cha đọc trạng thái đó bằng một lời gọi như wait() hoặc waitpid(). Trong khoảng thời gian này, tiến trình đã kết thúc được gọi là zombie. Việc đọc trạng thái và giải phóng mục thông tin còn lại được gọi là reaping (thu hồi tiến trình con).

### Tiến trình mồ côi và tiến trình zombie

Hai khái niệm này mô tả hai trạng thái khác nhau:

| Khái niệm | Ý nghĩa | Điều xảy ra tiếp theo |
|---|---|---|
| Tiến trình mồ côi (orphan) | Tiến trình vẫn đang chạy nhưng tiến trình cha đã kết thúc | Kernel chuyển nó cho tiến trình nhận nuôi phù hợp, thường là PID 1 trong namespace nếu không có child subreaper gần hơn |
| Tiến trình zombie | Tiến trình con đã kết thúc nhưng cha chưa đọc trạng thái thoát | Tiến trình cha phải gọi wait()/waitpid() để thu hồi |

Một tiến trình mồ côi vẫn thực thi bình thường. Một zombie đã ngừng thực thi; nó chỉ còn giữ một mục trạng thái trong bảng tiến trình để cha có thể đọc kết quả kết thúc. Zombie thường không chiếm bộ nhớ của chương trình như một tiến trình đang chạy, nhưng vẫn giữ PID và tài nguyên quản lý của kernel. Nếu tích lũy quá nhiều zombie, hệ thống có thể cạn chỗ cấp PID.

Khi tiến trình cha kết thúc, kernel gán các tiến trình con còn sống cho một tiến trình nhận nuôi. Trong một PID namespace, đích nhận nuôi thường là PID 1. Một tiến trình được cấu hình làm child subreaper có thể nhận các tiến trình mồ côi trước PID 1. Dù được chuyển cho ai, tiến trình nhận nuôi phải thu hồi các tiến trình con đã kết thúc.

~~~mermaid
flowchart TD
    A[PID 1 trong container] --> B[Tiến trình cha]
    B --> C[Tiến trình con đang chạy]
    B --> D[Tiến trình con đã kết thúc]
    C -->|Cha kết thúc trước| E[Tiến trình mồ côi]
    E -->|Được nhận nuôi| A
    D -->|Chưa được wait| F[Zombie]
    A -->|wait hoặc waitpid| G[Đã thu hồi]
    F -->|Cha hoặc tiến trình nhận nuôi thu hồi| G
~~~

### Thu hồi bằng wait và waitpid

Một tiến trình cha thường gọi wait() hoặc waitpid() để lấy trạng thái kết thúc của con. Nếu ứng dụng tự tạo và quản lý các tiến trình con trực tiếp, ứng dụng phải chờ chúng kết thúc và thu hồi trạng thái của chúng. Nếu ứng dụng có thể nhận các tiến trình mồ côi khác, nó cần cơ chế thu hồi mọi tiến trình con đã được chuyển đến mình, thay vì chỉ chờ một PID đã biết.

Ở mức C trên Linux, waitpid(-1, &status, WNOHANG) có thể được gọi lặp lại để thu hồi tất cả tiến trình con đã kết thúc mà không chặn luồng thực thi. Khi không có con nào sẵn sàng thu hồi, lời gọi trả về 0; khi không còn tiến trình con nào, nó trả về -1 và errno là ECHILD. Mã thực tế còn phải xử lý EINTR và phối hợp vòng lặp này với logic của ứng dụng.

Không nên giả định rằng chỉ cần nhận SIGCHLD là kernel tự xóa zombie. SIGCHLD thông báo rằng trạng thái của một tiến trình con đã thay đổi; tiến trình cha vẫn cần thực hiện thao tác chờ phù hợp, hoặc chủ động cấu hình chính sách SIGCHLD/SA_NOCLDWAIT theo đúng yêu cầu của chương trình.

## 3. Tín hiệu và cách truyền tín hiệu trong container

Signal (tín hiệu) là cơ chế Linux dùng để thông báo một sự kiện hoặc yêu cầu tiến trình thực hiện hành động. Runtime container thường gửi tín hiệu đến tiến trình chính của container. Tín hiệu đó không mặc nhiên được chuyển tiếp đến mọi tiến trình con hoặc mọi tiến trình hậu duệ.

| Tín hiệu | Ý nghĩa thường gặp | Lưu ý khi chạy container |
|---|---|---|
| SIGTERM | Yêu cầu tiến trình kết thúc có trật tự | Ứng dụng nên cài handler để ngừng nhận việc mới và dọn dẹp |
| SIGINT | Yêu cầu ngắt, thường phát sinh từ thao tác tương tác | Có thể dùng chung logic dừng với SIGTERM |
| SIGCHLD | Báo trạng thái tiến trình con đã thay đổi | Tiến trình cha dùng wait()/waitpid() để thu hồi |
| SIGKILL | Buộc tiến trình kết thúc ngay | Không thể bắt, chặn hoặc bỏ qua; không có cơ hội chạy cleanup handler |
| SIGSTOP | Tạm dừng tiến trình | Không thể bắt, chặn hoặc bỏ qua; đây không phải tín hiệu kết thúc |

Khi PID 1 nhận SIGTERM, nó cần xử lý tín hiệu và quyết định cách dừng các tiến trình con. Nếu PID 1 là ứng dụng, ứng dụng chịu trách nhiệm cho việc này. Nếu PID 1 là một init nhỏ, init có thể chuyển tiếp tín hiệu đến tiến trình ứng dụng chính và thu hồi các tiến trình con mồ côi.

### Chạy ứng dụng trực tiếp bằng exec form

Dockerfile hỗ trợ hai cách viết ENTRYPOINT và CMD. Dạng shell form chạy lệnh thông qua shell, thường là /bin/sh -c. Khi đó shell có thể trở thành PID 1 và ứng dụng là tiến trình con. Shell wrapper không nhất thiết chuyển tiếp tín hiệu đến ứng dụng theo cách ứng dụng cần.

Ví dụ shell form:

~~~dockerfile
ENTRYPOINT python -m myapp
~~~

Ví dụ exec form:

~~~dockerfile
ENTRYPOINT ["python", "-m", "myapp"]
~~~

Với exec form, Docker chạy ứng dụng trực tiếp làm tiến trình chính trong container. Ứng dụng nhận tín hiệu từ runtime và có thể xử lý shutdown của chính nó.

Nếu cần script khởi tạo, script có thể chuẩn bị cấu hình rồi thay thế chính nó bằng ứng dụng bằng lệnh exec:

~~~sh
#!/bin/sh
set -eu

# Chuẩn bị cấu hình hoặc quyền truy cập cần thiết tại đây.
exec "$@"
~~~

~~~dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["python", "-m", "myapp"]
~~~

Lệnh exec thay tiến trình shell hiện tại bằng ứng dụng. Vì vậy, ứng dụng trở thành PID 1 và nhận tín hiệu trực tiếp. Cách này phù hợp khi script chỉ cần khởi tạo môi trường rồi khởi chạy một chương trình chính.

### Khi ứng dụng tạo tiến trình con

Nếu ứng dụng tạo subprocess, ứng dụng cần có trách nhiệm quản lý chúng. Khi nhận SIGTERM, ứng dụng nên dừng nhận yêu cầu mới, gửi tín hiệu phù hợp đến các tiến trình con, chờ chúng kết thúc và thu hồi trạng thái. Nếu tiến trình con tạo thêm hậu duệ rồi thoát, các tiến trình mồ côi có thể được chuyển về PID 1; ứng dụng phải có khả năng thu hồi chúng hoặc dùng một init chuyên trách.

Một ví dụ Python minh họa cách biến SIGTERM thành yêu cầu dừng để luồng chính thực hiện cleanup:

~~~python
import signal
import threading

stopping = threading.Event()

def request_shutdown(signum, frame):
    stopping.set()

signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

def main():
    start_server()
    try:
        while not stopping.wait(timeout=0.5):
            process_background_work()
    finally:
        stop_accepting_requests()
        finish_inflight_requests()
        close_connections()

if __name__ == "__main__":
    main()
~~~

Các hàm start_server(), process_background_work() và cleanup trong ví dụ đại diện cho logic của ứng dụng. Handler chỉ ghi nhận yêu cầu dừng; phần công việc dọn dẹp được thực hiện trong luồng chính để dễ phối hợp với trạng thái của dịch vụ. Nếu ứng dụng tạo subprocess, phần cleanup còn phải terminate/kill khi cần và gọi wait() cho từng tiến trình con do ứng dụng quản lý.

## 4. Vòng đời tắt container

Tắt container có hai giai đoạn chính: yêu cầu dừng có trật tự và buộc dừng nếu hết thời gian chờ.

Với Docker, lệnh docker stop mặc định gửi SIGTERM đến tiến trình chính của container. Image có thể khai báo tín hiệu dừng khác bằng chỉ thị STOPSIGNAL. Runtime chờ trong khoảng thời gian cho phép; nếu tiến trình vẫn chưa kết thúc, runtime gửi SIGKILL. Có thể đặt thời gian chờ bằng tùy chọn -t:

~~~sh
docker stop -t 30 my-container
~~~

Lệnh này cho tiến trình chính tối đa 30 giây để hoàn tất quá trình dừng. Tín hiệu đầu tiên chỉ đến tiến trình chính; việc truyền tiếp cho worker và thu hồi tiến trình con phụ thuộc vào ứng dụng hoặc init đang chạy trong container.

Lệnh docker kill có hành vi khác: nếu không chỉ định tín hiệu, nó mặc định gửi SIGKILL. Có thể chỉ định tín hiệu khác, nhưng để dừng có trật tự, docker stop thường diễn đạt đúng ý định hơn.

Với Kubernetes, khi container bị kết thúc, kubelet có thể chạy lifecycle hook preStop trước, sau đó runtime gửi tín hiệu dừng (thường là SIGTERM) đến tiến trình chính. Container được cấp thời gian trong terminationGracePeriodSeconds để kết thúc. Khi thời gian này hết, các tiến trình còn lại bị buộc dừng bằng SIGKILL. Thời gian chạy preStop được tính trong khoảng thời gian kết thúc đó.

Một quy trình shutdown có trật tự thường gồm:

1. Nhận SIGTERM hoặc tín hiệu dừng đã cấu hình.
2. Ngừng nhận kết nối hoặc công việc mới.
3. Hoàn tất hoặc hủy có kiểm soát các yêu cầu đang xử lý.
4. Yêu cầu các tiến trình con dừng và chờ chúng kết thúc.
5. Đóng kết nối mạng, flush dữ liệu cần ghi và giải phóng tài nguyên.
6. Thoát trước khi runtime hết thời gian chờ.

SIGKILL không cho tiến trình cơ hội chạy handler hay hoàn tất các bước trên. Vì vậy, dữ liệu cần được ghi an toàn trong quá trình hoạt động bình thường; không thể dựa vào cleanup khi bị buộc dừng.

## 5. Chọn PID 1 phù hợp

Có ba mẫu triển khai thường gặp:

| Mẫu | Khi phù hợp | Trách nhiệm chính |
|---|---|---|
| Ứng dụng chạy trực tiếp làm PID 1 | Container chỉ chạy một ứng dụng và ứng dụng xử lý tín hiệu, tiến trình con đúng cách | Ứng dụng xử lý SIGTERM, cleanup và wait() |
| Shell entrypoint rồi exec ứng dụng | Cần bước chuẩn bị ngắn trước khi chạy ứng dụng | Script phải dùng exec để ứng dụng thay thế shell |
| Init nhỏ như tini hoặc dumb-init | Ứng dụng không được thiết kế để làm init, hoặc có tiến trình con mồ côi cần thu hồi | Init chuyển tiếp tín hiệu và thu hồi tiến trình con mồ côi |

Docker có tùy chọn --init để chèn một init nhỏ làm PID 1:

~~~sh
docker run --init --name my-app my-image
~~~

Init nhỏ như tini có thể chuyển tiếp tín hiệu đến tiến trình ứng dụng chính và thu hồi tiến trình con đã được nhận nuôi. Ứng dụng vẫn phải xử lý shutdown của chính nó và quản lý các subprocess mà nó tạo ra. Init không thay thế logic đóng giao dịch, flush dữ liệu hay hoàn tất yêu cầu đang xử lý của ứng dụng.

Nếu dùng Docker Compose, tùy chọn init: true có thể bật init cho service:

~~~yaml
services:
  app:
    image: my-image
    init: true
~~~

Nếu một container cần vận hành nhiều dịch vụ dài hạn, cần một process supervisor có khả năng giám sát, khởi động lại và dừng các dịch vụ theo thứ tự. Trong kiến trúc container, cũng nên cân nhắc tách các dịch vụ độc lập thành các container riêng để mỗi container có vòng đời dễ quản lý.

## 6. Ví dụ cấu hình và kiểm tra

Một image chạy ứng dụng Python trực tiếp bằng exec form có thể viết như sau:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
STOPSIGNAL SIGTERM
ENTRYPOINT ["python", "-m", "myapp"]
~~~

Ứng dụng là PID 1 trong PID namespace. Khi nhận SIGTERM, ứng dụng cần thực hiện shutdown có trật tự. Nếu ứng dụng tạo tiến trình con, nó phải quản lý và chờ các tiến trình đó.

Có thể quan sát cây tiến trình trong container bằng:

~~~sh
docker exec my-container ps -o pid,ppid,stat,comm -e
docker top my-container
~~~

Các cột PID và PPID lần lượt cho biết PID và PID của tiến trình cha trong namespace mà lệnh đang quan sát. Cột STAT có ký tự Z nếu tiến trình đang ở trạng thái zombie. Khi thấy nhiều zombie có PPID là 1, cần kiểm tra tiến trình PID 1 có thu hồi tiến trình con hay không.

Thử dừng container với khoảng chờ đủ dài và xem log:

~~~sh
docker stop -t 30 my-container
docker logs my-container
docker inspect --format "{{.State.ExitCode}} {{.State.OOMKilled}}" my-container
~~~

Mã thoát 143 thường tương ứng quy ước tiến trình kết thúc do SIGTERM (128 + 15); mã 137 thường tương ứng SIGKILL (128 + 9). Đây là quy ước phổ biến, không phải bằng chứng duy nhất về nguyên nhân. Mã 137 cũng có thể xuất hiện khi tiến trình bị hệ thống kết thúc do thiếu bộ nhớ. Hãy kiểm tra thêm trạng thái OOMKilled, log và sự kiện của runtime trước khi kết luận.

## 7. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Container chỉ dừng sau khi hết timeout | PID 1 bỏ qua SIGTERM mặc định hoặc không xử lý tín hiệu | Cài handler cho tín hiệu dừng và kiểm tra logic shutdown |
| Ứng dụng không nhận SIGTERM | Shell đang làm PID 1 và không chuyển tiếp tín hiệu | Dùng exec form hoặc kết thúc script entrypoint bằng exec |
| Worker vẫn chạy trong lúc ứng dụng dừng | PID 1 chỉ nhận tín hiệu nhưng không chuyển tiếp cho tiến trình con | Quản lý subprocess, gửi tín hiệu cho chúng và chờ kết thúc |
| Số lượng zombie tăng dần | Tiến trình cha không gọi wait()/waitpid() | Sửa logic thu hồi hoặc dùng init nhỏ để nhận nuôi và thu hồi tiến trình mồ côi |
| Dữ liệu chưa được flush khi container kết thúc | Ứng dụng bị SIGKILL trước khi cleanup hoàn tất | Rút ngắn shutdown, đặt timeout phù hợp và ghi dữ liệu an toàn trong quá trình hoạt động |

Khi điều tra, nên kiểm tra theo thứ tự: xác định tiến trình có PID 1; xác nhận runtime gửi tín hiệu nào; xem ứng dụng có handler tương ứng không; kiểm tra shell wrapper có dùng exec không; sau đó quan sát các tiến trình con và trạng thái zombie. Cách kiểm tra này giúp khoanh vùng vấn đề ở khâu nhận tín hiệu, chuyển tiếp tín hiệu hay thu hồi tiến trình.

## 8. Những điểm cần nhớ

- PID 1 trong container thuộc PID namespace của container; PID trên host có thể khác.
- PID 1 có vai trò init của namespace và cần xử lý tín hiệu dừng cũng như thu hồi tiến trình con.
- Tiến trình mồ côi vẫn đang chạy và cần được nhận nuôi; zombie đã kết thúc nhưng chưa được cha thu hồi bằng wait()/waitpid().
- Runtime thường gửi tín hiệu dừng đến tiến trình chính. Tín hiệu không tự động lan đến mọi tiến trình hậu duệ.
- Exec form giúp ứng dụng trở thành tiến trình chính và nhận tín hiệu trực tiếp.
- SIGTERM cho phép shutdown có trật tự; SIGKILL buộc kết thúc và không chạy cleanup handler.
- Init nhỏ hữu ích khi cần chuyển tiếp tín hiệu và thu hồi tiến trình mồ côi, nhưng ứng dụng vẫn phải tự dọn dẹp tài nguyên của nó.

## 9. Tự kiểm tra cách hiểu

Hãy thử giải thích các tình huống sau:

1. Một ứng dụng chạy làm PID 1 không cài handler SIGTERM. Vì sao docker stop có thể chờ đến timeout rồi mới kết thúc container?
2. Một tiến trình cha kết thúc trong khi worker của nó vẫn chạy. Worker đó trở thành loại tiến trình nào, và ai có thể nhận nuôi nó?
3. Một tiến trình con đã thoát nhưng vẫn xuất hiện với trạng thái Z. Lời gọi hệ thống nào giúp thu hồi nó?
4. Vì sao ENTRYPOINT ["python", "-m", "myapp"] thường xử lý tín hiệu rõ ràng hơn ENTRYPOINT python -m myapp?
5. Nếu container thường xuyên thoát với mã 137, cần kiểm tra thêm thông tin nào trước khi kết luận ứng dụng bị timeout khi shutdown?

Một hệ thống container ổn định cần có đường đi rõ ràng từ tín hiệu dừng của runtime đến handler của ứng dụng, từ handler đến các tiến trình con, rồi đến thao tác wait() thu hồi trạng thái. Khi mỗi bước có chủ thể chịu trách nhiệm, container có thể dừng nhanh, giải phóng tài nguyên và tránh để lại tiến trình zombie.
