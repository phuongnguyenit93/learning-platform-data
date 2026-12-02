# Gửi tín hiệu, dừng có thời hạn và buộc kết thúc container

## 1. Mục tiêu và phạm vi

Một container thường chạy một tiến trình chính. Khi cần triển khai phiên bản mới, thu hẹp số bản sao, dừng workload hoặc xử lý sự cố, nền tảng phải yêu cầu tiến trình kết thúc. Nếu ứng dụng dừng ngay lập tức, yêu cầu đang xử lý có thể bị ngắt, dữ liệu chưa ghi có thể mất và kết nối chưa được đóng đúng cách. Vì vậy, container cần một quy trình shutdown có kiểm soát, có thời hạn và có phương án kết thúc cưỡng bức khi tiến trình không phản hồi.

Linux sử dụng **signal** để thông báo sự kiện hoặc yêu cầu đến tiến trình. Docker cung cấp lệnh dừng container theo thời hạn và lệnh gửi signal trực tiếp. Các nền tảng điều phối cũng dùng tín hiệu và khoảng thời gian chờ để thay thế hoặc kết thúc workload.

Bài học thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, tập trung vào cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Việc dừng tiến trình đúng cách là một phần của vòng đời container: image có thể được tái sử dụng, nhưng mỗi container đang chạy cần kết thúc an toàn trước khi tài nguyên được thu hồi.

Sau bài học, người học có thể:

- Phân biệt signal yêu cầu kết thúc với signal buộc tiến trình dừng ngay.
- Giải thích vai trò của tiến trình PID 1 và cách signal đến ứng dụng trong container.
- Mô tả trình tự graceful shutdown, thời hạn chờ và force kill.
- Sử dụng docker stop, docker kill, docker wait, docker inspect và các tùy chọn timeout.
- Thiết kế ứng dụng để dừng an toàn khi được triển khai hoặc thu hẹp.

## 2. Signal trong Linux

### 2.1. Signal là gì?

Signal là một cơ chế thông báo bất đồng bộ của kernel đến tiến trình hoặc nhóm tiến trình. Signal có thể xuất hiện do người dùng, tiến trình khác, kernel hoặc một điều kiện trong quá trình thực thi. Khi nhận signal, tiến trình sẽ xử lý theo hành vi mặc định hoặc theo handler mà ứng dụng đã đăng ký, nếu signal cho phép thay đổi cách xử lý.

Một số signal thường gặp:

| Signal | Số thường dùng trên Linux | Ý nghĩa phổ biến | Có thể xử lý hoặc bỏ qua? |
|---|---:|---|---|
| SIGTERM | 15 | Yêu cầu tiến trình kết thúc | Có |
| SIGINT | 2 | Ngắt tiến trình, thường từ Ctrl+C | Có |
| SIGQUIT | 3 | Yêu cầu kết thúc và thường tạo core dump theo cấu hình | Có |
| SIGHUP | 1 | Hangup; nhiều ứng dụng dùng làm tín hiệu reload cấu hình | Có |
| SIGKILL | 9 | Buộc kernel kết thúc tiến trình | Không |
| SIGSTOP | 19 trên nhiều kiến trúc Linux | Tạm dừng tiến trình | Không thể bắt hoặc bỏ qua |
| SIGCONT | 18 trên nhiều kiến trúc Linux | Tiếp tục tiến trình đang bị dừng | Có thể quan sát qua handler |

Số signal có thể khác giữa một số kiến trúc hoặc hệ điều hành. Trong lệnh và cấu hình, nên dùng tên signal thay vì tự giả định số khi cần tính tương thích.

### 2.2. SIGTERM và SIGKILL khác nhau thế nào?

**SIGTERM** là yêu cầu kết thúc có cơ hội xử lý. Ứng dụng có thể nhận signal, ngừng nhận công việc mới, hoàn tất hoặc hủy công việc đang xử lý, ghi dữ liệu cần thiết và đóng kết nối trước khi thoát. Ứng dụng cũng có thể không đăng ký handler hoặc không phản hồi, vì vậy việc gửi SIGTERM không bảo đảm tiến trình sẽ kết thúc trong một khoảng thời gian cụ thể.

**SIGKILL** yêu cầu kernel kết thúc tiến trình ngay khi có thể. Tiến trình không thể bắt, chặn hoặc bỏ qua signal này, nên không có cơ hội chạy logic dọn dẹp của ứng dụng. Buffer chưa flush, giao dịch chưa hoàn tất và tệp tạm có thể để lại trạng thái không mong muốn.

Có thể ghi nhớ:

- SIGTERM tạo cơ hội cho ứng dụng tự dừng an toàn.
- SIGKILL kết thúc cưỡng bức khi thời hạn đã hết hoặc cần dừng ngay.
- Gửi SIGTERM không đồng nghĩa ứng dụng chắc chắn đã dừng.
- Gửi SIGKILL không thay thế được quy trình flush, commit hoặc đóng tài nguyên.

### 2.3. Ai gửi signal?

Signal có thể được gửi từ terminal, một tiến trình khác, công cụ quản lý hoặc runtime container. Ví dụ, Ctrl+C ở terminal tương tác thường tạo SIGINT cho tiến trình foreground. Lệnh kill của Linux gửi signal đến PID được chỉ định; tên lệnh không có nghĩa signal mặc định luôn là SIGKILL.

~~~bash
# Gửi SIGTERM đến một PID
kill -TERM 1234

# Gửi SIGINT
kill -INT 1234

# Buộc kết thúc PID
kill -KILL 1234
~~~

Các lệnh trên tác động đến tiến trình trên host theo PID mà hệ điều hành nhìn thấy. Khi thao tác với container, nên dùng giao diện quản lý container để runtime gửi signal đến tiến trình chính của container theo đúng vòng đời của nó.

## 3. Vai trò của tiến trình chính và PID 1 trong container

### 3.1. Runtime gửi signal đến tiến trình chính

Khi khởi chạy container, runtime tạo tiến trình chính từ cấu hình image và lệnh chạy. Tiến trình này thường là PID 1 trong PID namespace của container. Các lệnh dừng hoặc gửi signal của Docker tác động đến tiến trình chính đó.

Nếu tiến trình chính là ứng dụng, ứng dụng phải nhận và xử lý signal phù hợp. Nếu tiến trình chính là shell script hoặc một chương trình wrapper, wrapper cần chuyển tiếp signal đến tiến trình con và chờ tiến trình con kết thúc.

~~~mermaid
flowchart TD
    D["docker stop / docker kill"] --> R["Docker daemon và runtime"]
    R --> P["Tiến trình chính: PID 1 trong container"]
    P --> A["Ứng dụng hoặc tiến trình con"]
    A --> C["Đóng kết nối, hoàn tất công việc, thoát"]
~~~

Việc một tiến trình con nhận signal phụ thuộc cấu trúc process tree và cách tiến trình PID 1 chuyển tiếp signal. Không nên giả định mọi tiến trình trong container tự động nhận cùng signal chỉ vì container được yêu cầu dừng.

### 3.2. PID 1 có trách nhiệm đặc biệt

PID 1 trong PID namespace là init process của namespace đó. Nó có trách nhiệm thu hồi tiến trình con đã kết thúc nhưng chưa được tiến trình cha thu hồi (reap zombie). PID 1 cũng cần xử lý tín hiệu dừng phù hợp.

Trong Linux, PID 1 có một số hành vi signal đặc biệt đối với các signal có hành vi mặc định là kết thúc. Một ứng dụng chạy trực tiếp làm PID 1 cần chủ động cài đặt handler nếu muốn phản ứng với SIGTERM. Nếu ứng dụng không xử lý signal hoặc không thu hồi tiến trình con, container có thể dừng không đúng kỳ vọng hoặc để lại tiến trình zombie trong thời gian chạy.

Một số cách xử lý:

- Thiết kế ứng dụng làm PID 1 có handler shutdown và logic thu hồi tiến trình con phù hợp.
- Dùng init nhỏ như tini để nhận signal, chuyển tiếp đến ứng dụng con và reap zombie.
- Với Docker, có thể bật tùy chọn --init để dùng init process do Docker cung cấp.

~~~bash
docker run --init --name orders-api registry.example.com/team/orders-api:1.0
~~~

Init process không tự làm cho ứng dụng shutdown an toàn. Ứng dụng vẫn cần xử lý tín hiệu và kết thúc trong thời hạn được cấp.

### 3.3. Shell form và exec form của ENTRYPOINT/CMD

Cách viết lệnh trong Dockerfile ảnh hưởng đến tiến trình nào trở thành PID 1.

Exec form chạy chương trình trực tiếp:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Shell form thường chạy thông qua shell, chẳng hạn /bin/sh -c:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

Với shell form, shell có thể trở thành PID 1 và chạy ứng dụng như tiến trình con. Nếu shell không chuyển tiếp signal đúng cách, ứng dụng có thể không nhận SIGTERM. Vì vậy, nên ưu tiên exec form khi có thể.

Nếu cần script làm entrypoint, script có thể khởi tạo cấu hình rồi dùng exec để thay thế shell bằng ứng dụng:

~~~sh
#!/bin/sh
set -e

# Chuẩn bị cấu hình hoặc thư mục cần thiết
mkdir -p /var/app

# Thay tiến trình shell bằng ứng dụng
exec /app/start-server
~~~

Lệnh exec làm ứng dụng thay thế shell trong cùng PID, nhờ đó ứng dụng trở thành tiến trình chính nhận signal trực tiếp.

## 4. Graceful shutdown: dừng ứng dụng an toàn

### 4.1. Trình tự shutdown điển hình

Graceful shutdown là quy trình ứng dụng kết thúc có kiểm soát sau khi nhận yêu cầu dừng. Mục tiêu là ngừng nhận công việc mới, xử lý phần việc đang thực hiện theo chính sách, giải phóng tài nguyên và thoát trước deadline.

~~~mermaid
flowchart TD
    A["Nhận SIGTERM hoặc stop signal"] --> B["Đánh dấu trạng thái đang shutdown"]
    B --> C["Ngừng nhận request / message mới"]
    C --> D["Drain request và công việc đang chạy"]
    D --> E["Commit hoặc rollback giao dịch"]
    E --> F["Flush dữ liệu, log và buffer"]
    F --> G["Đóng kết nối và tài nguyên"]
    G --> H["Tiến trình thoát với exit code"]
    H --> I["Runtime hoàn tất container"]
~~~

Thứ tự chi tiết phụ thuộc loại ứng dụng. Với HTTP server, có thể cần ngừng nhận kết nối mới và chờ request đang xử lý. Với worker queue, cần ngừng lấy message mới, hoàn tất hoặc trả lại message đang xử lý theo semantics của queue. Với ứng dụng dữ liệu, cần đảm bảo giao dịch được commit hoặc rollback và dữ liệu đã ghi bền vững trước khi thoát.

### 4.2. Các việc ứng dụng nên thực hiện

Một shutdown handler thường cần:

1. **Đánh dấu trạng thái shutdown:** readiness hoặc health endpoint phản ánh rằng instance không còn nhận traffic mới.
2. **Ngừng nhận việc mới:** đóng listener, ngừng polling queue hoặc yêu cầu load balancer ngừng gửi request.
3. **Drain công việc đang chạy:** chờ request, job hoặc giao dịch đang thực hiện trong giới hạn cho phép.
4. **Giải quyết công việc chưa hoàn tất:** commit, rollback, nack hoặc trả message về queue theo thiết kế.
5. **Flush dữ liệu:** ghi buffer, log, checkpoint và trạng thái cần lưu.
6. **Đóng tài nguyên:** đóng connection pool, socket, thread pool, file descriptor và client.
7. **Thoát có kiểm soát:** trả exit code phù hợp và không giữ tiến trình vô thời hạn.

Handler phải có giới hạn thời gian. Nếu một dependency bị treo, việc shutdown không nên chờ mãi. Nên có timeout riêng cho từng giai đoạn và một deadline tổng thể nhỏ hơn thời hạn mà runtime cho phép.

### 4.3. Ví dụ xử lý SIGTERM trong ứng dụng

Ví dụ Python minh họa việc nhận SIGTERM, đặt cờ dừng và để vòng lặp chính thoát có kiểm soát:

~~~python
import signal
import time

stopping = False

def request_shutdown(signum, frame):
    global stopping
    stopping = True

signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

while not stopping:
    # Lấy và xử lý một đơn vị công việc
    time.sleep(0.5)

# Thực hiện cleanup trước khi thoát
print("Shutdown requested; closing resources")
~~~

Ví dụ này chỉ minh họa cơ chế signal. Trong ứng dụng thật, phần xử lý công việc cần có timeout, cơ chế dừng thread/async task, drain request và đóng tài nguyên cụ thể. Không nên thực hiện công việc blocking kéo dài trong signal handler; handler nên thông báo cho vòng lặp hoặc cơ chế điều phối shutdown của ứng dụng.

## 5. Docker stop: dừng có thời hạn

### 5.1. Trình tự của docker stop

Lệnh docker stop yêu cầu Docker dừng container theo quy trình có thời hạn:

1. Docker gửi stop signal đến tiến trình chính của container. Signal mặc định là SIGTERM, trừ khi image hoặc lệnh dừng chỉ định signal khác.
2. Docker chờ tiến trình kết thúc trong khoảng thời gian grace period.
3. Nếu tiến trình vẫn chạy khi thời hạn hết, Docker gửi SIGKILL để buộc container kết thúc.

~~~mermaid
sequenceDiagram
    participant U as Người vận hành
    participant D as Docker
    participant P as PID 1 trong container
    U->>D: docker stop --timeout 30 api
    D->>P: Stop signal (mặc định SIGTERM)
    Note over P: Ngừng nhận việc mới và cleanup
    alt Tiến trình thoát trước deadline
        P-->>D: Process exit
        D-->>U: Container stopped
    else Hết thời hạn vẫn chưa thoát
        D->>P: SIGKILL
        P-->>D: Process terminated
        D-->>U: Container stopped
    end
~~~

Trên Linux, thời gian chờ mặc định của Docker CLI khi stop thường là 10 giây nếu không cấu hình khác. Có thể đặt timeout rõ ràng để phù hợp với thời gian drain của ứng dụng. Giá trị mặc định có thể khác theo nền tảng và cấu hình, vì vậy nên kiểm tra phiên bản và môi trường triển khai thực tế.

### 5.2. Cú pháp và ví dụ

~~~bash
# Dừng container, dùng timeout mặc định
docker stop orders-api

# Chờ tối đa 30 giây trước khi buộc kết thúc
docker stop --timeout 30 orders-api

# Gửi SIGINT thay cho stop signal mặc định, chờ tối đa 20 giây
docker stop --signal SIGINT --timeout 20 orders-api
~~~

Tùy chọn --timeout quy định số giây chờ trước khi Docker gửi SIGKILL. Tùy chọn --signal chọn signal gửi ban đầu. Chỉ nên chọn signal mà ứng dụng được thiết kế để xử lý; thay đổi signal không tự tạo ra logic shutdown tương ứng.

### 5.3. STOPSIGNAL trong Dockerfile

Dockerfile có thể khai báo stop signal mặc định bằng chỉ thị STOPSIGNAL:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Nếu không khai báo STOPSIGNAL, Docker mặc định dùng SIGTERM khi stop container. Có thể chọn một signal khác nếu ứng dụng thực sự sử dụng signal đó làm yêu cầu shutdown. Không nên dùng signal reload cấu hình hoặc signal không được ứng dụng xử lý làm stop signal.

Tùy chọn --signal trong lệnh docker stop có thể ghi đè signal được chọn từ image. Khi thiết kế, hãy ghi rõ hợp đồng signal của ứng dụng để người vận hành không phải đoán.

## 6. Docker kill: gửi signal trực tiếp hoặc buộc kết thúc

### 6.1. Hành vi mặc định

Lệnh docker kill gửi signal đến tiến trình chính của container. Signal mặc định là SIGKILL, nên container thường bị kết thúc ngay mà không có giai đoạn chờ graceful shutdown.

~~~bash
docker kill orders-api
~~~

Lệnh này phù hợp khi container không phản hồi và cần kết thúc cưỡng bức, hoặc khi chính sách vận hành yêu cầu dừng ngay. Không nên dùng làm lệnh dừng thông thường cho ứng dụng có request, giao dịch hoặc dữ liệu cần flush.

### 6.2. Gửi signal khác bằng docker kill

docker kill cũng có thể gửi signal do người vận hành chỉ định:

~~~bash
# Gửi SIGTERM trực tiếp, không dùng cơ chế timeout của docker stop
docker kill --signal SIGTERM orders-api

# Gửi SIGUSR1 nếu ứng dụng định nghĩa signal này cho một tác vụ riêng
docker kill --signal SIGUSR1 orders-api

# Buộc kết thúc ngay
docker kill --signal SIGKILL orders-api
~~~

Khi dùng docker kill --signal SIGTERM, Docker gửi signal được chỉ định. Lệnh này không tạo chu trình grace period rồi tự động gửi SIGKILL giống docker stop. Nếu ứng dụng không xử lý hoặc không thoát, container vẫn có thể tiếp tục chạy cho đến khi được gửi signal khác hoặc bị dừng theo cách khác.

### 6.3. So sánh stop và kill

| Tiêu chí | docker stop | docker kill |
|---|---|---|
| Mục đích | Yêu cầu container kết thúc có thời hạn | Gửi signal trực tiếp đến tiến trình chính |
| Signal mặc định | Stop signal của image, mặc định SIGTERM | SIGKILL |
| Thời gian chờ | Có grace period, sau đó SIGKILL nếu cần | Không có grace period tự động |
| Khả năng cleanup | Có cơ hội xử lý nếu ứng dụng nhận và xử lý signal | Với SIGKILL, ứng dụng không có cơ hội cleanup |
| Cách dùng phù hợp | Triển khai, scale down, dừng dịch vụ thông thường | Kết thúc cưỡng bức hoặc gửi signal chuyên biệt |

## 7. Exit code và trạng thái sau khi container dừng

### 7.1. Exit code của tiến trình chính

Khi tiến trình chính kết thúc, runtime ghi nhận exit code và trạng thái container. Ứng dụng có thể chủ động trả mã 0 khi kết thúc bình thường hoặc mã khác 0 khi có lỗi. Nếu tiến trình bị kết thúc bởi signal, shell và công cụ quản lý có thể biểu diễn exit code theo quy ước 128 cộng với số signal.

Một số giá trị thường gặp trên Linux:

| Exit code | Cách diễn giải thường gặp |
|---:|---|
| 0 | Kết thúc bình thường |
| 1 | Lỗi chung do ứng dụng quy định |
| 137 | Thường tương ứng 128 + SIGKILL (9) |
| 143 | Thường tương ứng 128 + SIGTERM (15) |

Không thể chỉ dựa vào exit code để xác định nguyên nhân. Ví dụ, exit code 137 có thể xuất hiện khi Docker gửi SIGKILL sau timeout, khi người vận hành dùng docker kill, hoặc khi tiến trình bị OOM killer kết thúc. Cần kiểm tra trạng thái OOMKilled, log và sự kiện của runtime.

### 7.2. Kiểm tra trạng thái container

~~~bash
# Chờ container kết thúc và in exit code
docker wait orders-api

# Xem trạng thái và exit code
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' orders-api

# Xem thêm OOMKilled, thời điểm kết thúc và lỗi runtime
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}} {{.State.FinishedAt}} {{.State.Error}}' orders-api
~~~

docker wait chờ đến khi container kết thúc rồi trả exit code. docker inspect cho phép kiểm tra trạng thái đã lưu. Nếu container bị OOM kill, trường OOMKilled có thể giúp phân biệt với trường hợp tiến trình nhận SIGKILL do timeout hoặc do người vận hành gửi.

Có thể xem log trước khi xóa container:

~~~bash
docker logs --timestamps orders-api
~~~

Sau khi container bị xóa, log có thể không còn truy cập được qua Docker CLI tùy logging driver và hệ thống lưu trữ log. Trong production, nên chuyển log đến hệ thống tập trung và giữ sự kiện phục vụ điều tra.

## 8. Thiết kế thời hạn shutdown hợp lý

### 8.1. Thời hạn phải phù hợp với công việc

Nếu ứng dụng cần 5 giây để ngừng nhận request, drain request đang xử lý và đóng connection, grace period 2 giây sẽ quá ngắn. Ngược lại, đặt timeout 10 phút cho một API không cần drain lâu có thể khiến rollout và scale down bị chậm khi ứng dụng treo.

Nên xác định thời hạn theo:

- Thời gian tối đa của request hoặc job đang chạy.
- Thời gian drain traffic và ngừng nhận công việc mới.
- Thời gian commit/rollback và flush dữ liệu.
- Thời gian đóng connection pool, socket và thread pool.
- Khoảng dự phòng cho runtime và hệ thống điều phối hoàn tất việc dừng.

Tổng thời gian cleanup của ứng dụng nên nhỏ hơn grace period được cấp, có phần dự phòng. Nếu ứng dụng có job không thể hoàn tất trong thời hạn, cần thiết kế checkpoint, retry hoặc chuyển công việc về queue thay vì kéo dài shutdown vô hạn.

### 8.2. Tránh xung đột giữa timeout các tầng

Một hệ thống có thể có nhiều timeout:

- Timeout graceful shutdown bên trong ứng dụng.
- Timeout của container runtime, ví dụ docker stop --timeout.
- Grace period của nền tảng điều phối.
- Timeout của load balancer hoặc service proxy khi drain kết nối.

Các thời hạn phải được sắp xếp nhất quán. Ứng dụng cần đủ thời gian hoàn tất trước khi runtime gửi SIGKILL. Nền tảng điều phối cần đủ thời gian cho hook, signal và cleanup trước khi hết grace period tổng thể.

Ví dụ, nếu ứng dụng cần tối đa 20 giây để drain và đóng kết nối, có thể đặt Docker timeout 30 giây để có thêm khoảng dự phòng. Con số cụ thể cần dựa trên phép đo thực tế và yêu cầu SLA.

### 8.3. Kubernetes và termination grace period

Trong Kubernetes, khi Pod bị xóa hoặc container cần kết thúc, kubelet thực hiện quy trình termination. Hook preStop (nếu có) chạy trong khoảng grace period; sau đó kubelet gửi tín hiệu dừng đến tiến trình container theo cấu hình runtime/image. Nếu container chưa kết thúc khi thời hạn hết, tiến trình bị buộc kết thúc bằng SIGKILL.

Trường terminationGracePeriodSeconds của Pod quy định khoảng thời gian chờ tổng thể; giá trị mặc định phổ biến là 30 giây nếu không khai báo. Thời gian preStop hook cũng tiêu thụ trong khoảng này, vì vậy không nên cộng thêm thời gian hook bên ngoài deadline một cách tùy ý.

Ví dụ cấu hình:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: registry.example.com/team/orders-api:1.0
~~~

Giá trị 45 giây chỉ là ví dụ. Cần đặt theo thời gian shutdown đã đo, thời gian hook và yêu cầu triển khai. Nếu ứng dụng cần xử lý signal đặc biệt, cần xác nhận runtime và image hỗ trợ stop signal tương ứng.

## 9. Các lỗi shutdown thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Container luôn chờ đến hết timeout rồi bị kill | Ứng dụng không xử lý SIGTERM hoặc bị treo trong cleanup | Kiểm tra PID 1, signal handler và log shutdown |
| Ứng dụng con không nhận SIGTERM | Shell wrapper không chuyển tiếp signal | Dùng exec form hoặc init process có forwarding |
| Request đang chạy bị ngắt | Ứng dụng thoát ngay thay vì drain request | Tắt readiness/nhận request mới rồi chờ request đang chạy |
| Worker xử lý trùng message sau restart | Message chưa được ack hoặc trạng thái xử lý không bền vững | Thiết kế retry, idempotency và checkpoint |
| Container thoát với code 137 | SIGKILL do timeout, kill trực tiếp hoặc OOM | Kiểm tra OOMKilled, event, timeout và log |
| Container thoát với code 143 | Thường nhận SIGTERM rồi kết thúc | Kiểm tra log để xác nhận shutdown có hoàn tất đúng quy trình |
| Có tiến trình zombie trong container | PID 1 không reap tiến trình con | Dùng init phù hợp hoặc sửa ứng dụng quản lý child process |
| Dừng container làm mất dữ liệu | Ghi dữ liệu vào writable layer hoặc chưa flush | Dùng volume/storage bền vững và xác nhận flush trước khi thoát |

### Tình huống: API không dừng trước deadline

Một API nhận SIGTERM nhưng vẫn tiếp tục nhận request mới. Khi Docker hết timeout, runtime gửi SIGKILL và một số request bị ngắt. Điều tra cho thấy readiness vẫn trả trạng thái healthy trong thời gian shutdown và server chưa ngừng accept kết nối.

Cách khắc phục là khi nhận SIGTERM, ứng dụng đánh dấu readiness không sẵn sàng, ngừng nhận request mới, chờ request đang xử lý trong một khoảng thời gian hữu hạn rồi đóng server và connection pool. Grace period của container được đặt dài hơn thời gian drain tối đa có đo lường.

### Tình huống: shell entrypoint giữ PID 1

Một Dockerfile dùng shell form cho ENTRYPOINT. Shell trở thành PID 1 và khởi chạy ứng dụng như tiến trình con. Khi Docker gửi SIGTERM, shell không chuyển tiếp signal theo cách ứng dụng mong đợi; container chờ đến timeout rồi bị SIGKILL.

Có thể chuyển sang exec form hoặc thêm exec ở cuối script entrypoint. Nếu container quản lý nhiều tiến trình, dùng init/supervisor phù hợp và xác định rõ cách forwarding signal cũng như thu hồi tiến trình con.

## 10. Quy trình vận hành khi cần dừng container

Một quy trình dừng dịch vụ có thể thực hiện như sau:

1. **Chuẩn bị:** xác định đúng container, kiểm tra trạng thái, tải hiện tại, request/job đang xử lý và chính sách lưu dữ liệu.
2. **Ngừng nhận tải mới:** đưa instance ra khỏi load balancer hoặc readiness, ngừng gửi job mới nếu hệ thống hỗ trợ.
3. **Yêu cầu graceful stop:** dùng docker stop với timeout phù hợp.
4. **Theo dõi:** xem log, trạng thái, exit code và thời điểm kết thúc; xác nhận ứng dụng đã đóng tài nguyên.
5. **Xử lý timeout:** nếu container chưa dừng, kiểm tra tiến trình và log; xác định nguyên nhân trước khi force kill khi có thể.
6. **Buộc kết thúc khi cần:** dùng docker kill hoặc để runtime gửi SIGKILL sau grace period đã cấu hình.
7. **Xác minh:** kiểm tra trạng thái cuối, OOMKilled, exit code và dữ liệu đã được lưu.
8. **Dọn dẹp:** chỉ xóa container khi đã thu thập log và thông tin cần cho điều tra, đồng thời xác nhận volume và dữ liệu bền vững được quản lý đúng.

Lệnh minh họa:

~~~bash
# Kiểm tra container và log trước khi dừng
docker inspect orders-api
docker logs --tail 100 orders-api

# Yêu cầu graceful shutdown trong tối đa 30 giây
docker stop --timeout 30 orders-api

# Nếu cần, kiểm tra trạng thái sau lệnh stop
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' orders-api
~~~

Nếu stop hết thời hạn và container vẫn không thoát, cần xác định ứng dụng bị treo ở bước nào. Force kill có thể cần thiết để giải phóng tài nguyên, nhưng cần đánh giá tác động đến giao dịch và dữ liệu đang ghi.

## 11. Checklist thiết kế và kiểm thử graceful shutdown

Trước khi đưa container vào production, hãy xác nhận:

- Ứng dụng nhận được stop signal ở đúng tiến trình PID 1.
- Ứng dụng xử lý SIGTERM hoặc signal được khai báo trong STOPSIGNAL.
- Readiness chuyển sang trạng thái không nhận traffic mới khi shutdown bắt đầu.
- Request và job đang chạy có chính sách drain, timeout, retry hoặc checkpoint.
- Kết nối database, message broker, file và socket được đóng đúng cách.
- Buffer và log quan trọng được flush trước khi thoát.
- Tiến trình con được quản lý và reap; có init process nếu cần.
- Timeout ứng dụng nhỏ hơn grace period của container/runtime.
- Hệ thống có quan sát log, exit code, OOMKilled và thời gian shutdown.
- Đã thử cả trường hợp shutdown thành công lẫn trường hợp ứng dụng không phản hồi và bị force kill.

Một bài kiểm thử hữu ích là gửi SIGTERM khi ứng dụng đang xử lý request hoặc message, sau đó xác nhận request được hoàn tất hoặc trả về theo chính sách, dữ liệu được ghi bền vững và container thoát trước deadline. Tiếp theo, mô phỏng ứng dụng treo để xác nhận runtime buộc kết thúc sau timeout và hệ thống có thể phục hồi workload.

## 12. Kết luận

Dừng container an toàn bắt đầu từ việc gửi một signal mà tiến trình chính có thể xử lý. SIGTERM cho ứng dụng cơ hội ngừng nhận công việc, drain request, hoàn tất hoặc hủy tác vụ, flush dữ liệu và đóng tài nguyên. Docker stop cung cấp khoảng chờ có thời hạn; nếu container chưa kết thúc, runtime gửi SIGKILL. Docker kill gửi signal trực tiếp và mặc định là SIGKILL, nên phù hợp với tình huống cần kết thúc cưỡng bức.

Tiến trình PID 1, cách viết ENTRYPOINT/CMD và việc chuyển tiếp signal quyết định ứng dụng có thực sự nhận được yêu cầu dừng hay không. Thời hạn shutdown phải phù hợp với thời gian xử lý thực tế và grace period của nền tảng điều phối. Khi kiểm tra exit code, cần đối chiếu trạng thái OOMKilled, log và sự kiện để xác định nguyên nhân.

Một container được vận hành tốt cần có quy trình shutdown có thể dự đoán, giới hạn thời gian rõ ràng và khả năng phục hồi khi bị kết thúc cưỡng bức. Điều này giúp giảm request bị ngắt, hạn chế mất dữ liệu và làm cho rollout, scale down cùng xử lý sự cố đáng tin cậy hơn.
