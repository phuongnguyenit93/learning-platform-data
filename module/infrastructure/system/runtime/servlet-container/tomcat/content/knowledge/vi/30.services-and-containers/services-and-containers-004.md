# Chạy foreground trong container và truyền tín hiệu dừng

Khi Apache Tomcat chạy như một dịch vụ trên máy chủ truyền thống, quản trị viên có thể dùng systemd hoặc script để khởi động, dừng và giám sát tiến trình. Trong **Docker** hoặc **Kubernetes**, mô hình vận hành khác đi: runtime quản lý **tiến trình chính của container**. Khi triển khai phiên bản mới, thu nhỏ số replicas hoặc xóa Pod, hệ thống không thể chỉ “dừng một web application” theo cảm tính; nó phải **gửi tín hiệu cho đúng tiến trình**, cho Tomcat và ứng dụng đủ thời gian đóng tài nguyên, rồi kết thúc container trong deadline.

Vì vậy, hai yếu tố thường quyết định một bản triển khai có dừng sạch hay không:

1. **Tomcat hoặc tiến trình Java phải chạy ở foreground, dưới sự giám sát trực tiếp của container runtime**, thay vì được daemon hóa và chỉ giữ container sống bằng một lệnh `tail -f`.
2. **Tín hiệu dừng (thường là `SIGTERM` trên Linux) phải đến đúng tiến trình Java**, để JVM có cơ hội chạy shutdown hooks, Tomcat dừng Connector/Context, application cleanup các background jobs và hệ thống điều phối chuyển traffic đi nơi khác.

Nếu một shell wrapper không chuyển tiếp signal, container có thể bị ép `SIGKILL` khi hết thời gian chờ. Khi ấy request có thể bị cắt, session mất, giao dịch bị retry trùng, file tạm không được dọn và logs không ghi được nguyên nhân rõ ràng. Ngược lại, **có nhận SIGTERM cũng không tự đảm bảo “zero downtime”**: cần phối hợp readiness, load balancer draining, deadline của request, session/WebSocket và các dependency.

Bài học nằm trong chương **Dịch vụ và container** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, tập trung vào Tomcat dưới dạng container runtime cho Java web apps: từ `catalina.sh run`, Dockerfile, `ENTRYPOINT`/`CMD`, PID 1 và tín hiệu POSIX tới graceful shutdown ở Docker Compose, Kubernetes và những bước xác minh production.

> Phạm vi: các ví dụ Docker/Kubernetes giả định **Linux containers**. Trên Windows containers, mô hình signal và hành vi stop khác; không áp nguyên các ví dụ `SIGTERM`. Các lệnh/thuộc tính phụ thuộc phiên bản Tomcat, JDK, Docker và Kubernetes; luôn kiểm tra image và orchestration runtime được sử dụng. Code, YAML và Dockerfile bên dưới là **mẫu để tùy chỉnh/kiểm thử**, không phải bằng chứng đã chạy trên một hệ thống thực tế.

## 1. Foreground nghĩa là gì trong container?

**Foreground** ở đây có nghĩa tiến trình thực thi Tomcat/Java **không cố tình tách khỏi cây tiến trình mà container runtime đang giám sát**. Khi process chính thoát, container kết thúc; khi runtime gửi stop signal, process nhận và có cơ hội xử lý.

Hình dung hai cách khởi động:

~~~mermaid
flowchart TD
    R[Docker / container runtime] --> G{Cách khởi động}
    G -->|Đúng: foreground| J[Java / Tomcat process]
    G -->|Sai: daemonize + tail| S[Shell PID 1]
    S --> B[Tomcat background process]
    S --> T[tail -f file log]
    R -.->|SIGTERM tới PID 1| S
    R -.->|Nếu PID 1 là Java| J
    S -.->|Có thể không forward signal| B
~~~

### 1.1. Khi Tomcat chạy foreground

Một container chạy `catalina.sh run` hoặc `java -jar application.jar` theo cách phù hợp có đặc điểm:

- Container có một tiến trình được runtime theo dõi liên tục; khi tiến trình chính chết, container không giả vờ còn khỏe chỉ vì một lệnh `tail` vẫn tồn tại.
- Startup và error output có thể được gắn vào stdout/stderr để hệ thống log collection lấy dữ liệu.
- Container runtime có đường gửi stop signal rõ ràng đến PID 1; nếu Java là PID 1 hoặc có init/wrapper chuyển tiếp đúng, JVM nhận được yêu cầu dừng.
- Process exit code phản ánh tốt hơn trạng thái ứng dụng, giúp restart policy/health probes và alerts có ý nghĩa.
- Khi deploy lại, có thể chủ động thực hiện graceful stop bằng deadline và quan sát thời điểm exit.

**Foreground không nhất thiết yêu cầu Java luôn là PID 1.** Nếu dùng một init process tối giản như `tini` hoặc `docker run --init`, init có thể là PID 1 và **chuyển tiếp tín hiệu + thu hồi zombie children** cho Java. Điều kiện quan trọng là cây tiến trình và luồng signal đúng.

### 1.2. Một container không cần chạy `service tomcat start`

Trong một VM có init system, câu lệnh `service tomcat start` hoặc `systemctl start tomcat` có thể khởi động daemon và trả quyền điều khiển về shell. Nhưng trong container tối giản, systemd thường không chạy; dùng lệnh quản trị service theo kiểu VM có thể thất bại hoặc khiến PID 1 không đại diện cho Tomcat.

Không nên thiết kế:

~~~dockerfile
# SAI: script start daemon rồi giữ container sống bằng tail.
CMD ["sh", "-c", "catalina.sh start && tail -f /usr/local/tomcat/logs/catalina.out"]
~~~

Vì:

- `catalina.sh start` thường khởi động Tomcat theo cơ chế background/daemon-style.
- PID 1 là shell/tail hoặc wrapper, không trực tiếp là lifecycle của JVM.
- Nếu JVM chết, `tail` có thể vẫn chạy; container trông còn hoạt động dù app đã hỏng.
- `docker stop` có thể gửi SIGTERM cho shell/tail mà không đến JVM.
- Việc truyền exit status, log và cleanup trở nên thiếu tin cậy.

## 2. Phân biệt `catalina.sh run`, `start` và `stop`

Tomcat standalone có scripts như `catalina.sh`, `startup.sh` và `shutdown.sh` trong `CATALINA_HOME/bin`. Khi dùng Linux container image, cách gọi script có ảnh hưởng trực tiếp tới process tree.

| Lệnh | Ý định | Trong container |
|---|---|---|
| `catalina.sh run` | Khởi động Tomcat ở foreground | **Thường phù hợp** khi dùng Tomcat standalone image |
| `catalina.sh start` | Khởi động Tomcat ở background | Không phù hợp làm tiến trình chính nếu không có supervisor chuẩn |
| `startup.sh` | Wrapper gọi cơ chế startup truyền thống | Không nên dùng làm main command của container |
| `catalina.sh stop` | Cố yêu cầu Tomcat đang chạy dừng qua cơ chế script/bootstrap tương ứng | Không thay thế việc runtime gửi SIGTERM tới foreground process |
| `shutdown.sh` | Wrapper shutdown server Tomcat độc lập | Chỉ phù hợp khi đã thiết lập đúng điều kiện điều khiển của Tomcat |

### 2.1. `catalina.sh run`

Ví dụ chạy Tomcat trong thư mục đã cấu hình:

~~~bash
cd /usr/local/tomcat
bin/catalina.sh run
~~~

Trong nhiều bản Tomcat, nhánh `run` của script cuối cùng **`exec` Java process** để giữ JVM làm tiến trình chính. Nhưng không nên suy từ tên script mà khẳng định mọi bản image/custom wrapper đều có cùng process tree: hãy kiểm tra thực tế bằng `docker top`, `/proc/1/cmdline` hoặc công cụ tương đương trong runtime.

`run` **không phải lệnh giữ Tomcat trong vòng lặp giả tạo**. Nếu Tomcat exit, lệnh chính nên kết thúc để container có thể restart/alert. Một Tomcat đã dừng không nên được che bởi tiến trình phụ còn chạy.

### 2.2. `catalina.sh start`

Lệnh này dành cho mô hình quản lý server theo kiểu daemon/background:

~~~bash
# Không dùng làm main command duy nhất trong container.
bin/catalina.sh start
~~~

Nếu script trả về sớm, PID 1/command có thể kết thúc và container tắt ngay. Một workaround kiểu thêm `tail -f` chỉ làm mất khả năng quản lý lifecycle. Nếu cần một supervisor vì thực sự có nhiều tiến trình, dùng supervisor có chức năng restart, reap và forward signal được kiểm thử, thay vì thêm tail.

### 2.3. `catalina.sh stop` và shutdown port

Tomcat standalone từng hỗ trợ điều khiển stop qua cấu hình `<Server port="..." shutdown="...">` và bootstrap control. Nhiều deployment production **tắt shutdown port** bằng `port="-1"` vì không muốn expose một kênh quản trị không cần thiết.

Vì vậy:

- `catalina.sh stop` không luôn hoạt động trong mọi image/configuration.
- Nó không phải API mặc định của Docker/Kubernetes để dừng container.
- Không bật một shutdown port công khai chỉ để stop container; đó là bề mặt tấn công không cần thiết.
- Nếu image được thiết kế để quản lý bằng SIGTERM/PID 1, hãy sử dụng stop lifecycle của container runtime.
- Hành vi Tomcat với JVM shutdown hook, connector pause và request drain cần được xác minh theo version và ứng dụng thực tế.

## 3. PID 1 và đường truyền tín hiệu trong Linux container

Trong Linux PID namespace của container, process ID 1 có những trách nhiệm và semantics đặc biệt. Container runtime thông thường gửi tín hiệu dừng cho **main process/PID 1** mà nó quản lý. Nếu PID 1 là một shell script và JVM là process con, JVM không mặc nhiên nhận được SIGTERM theo cách bạn mong muốn.

### 3.1. Exec form và shell form

Docker hỗ trợ hai hình thức của `ENTRYPOINT`/`CMD`:

~~~dockerfile
# Exec form: gọi chương trình trực tiếp, không tự thêm shell.
ENTRYPOINT ["java", "-jar", "/app/orders-service.jar"]
~~~

~~~dockerfile
# Shell form: thông qua shell do image/runtime cấu hình.
ENTRYPOINT java -jar /app/orders-service.jar
~~~

**Exec form là lựa chọn an toàn và dễ dự đoán hơn cho một chương trình Java.** Shell form thường tương đương thực thi qua `/bin/sh -c`; shell có thể không forward signal hoặc không đợi child đúng cách. Một số shell tối ưu bằng cách `exec` lệnh cuối, nhưng không được dựa vào hành vi đó như một bảo đảm portability.

Khi dùng shell form có logic phức tạp, cách tốt hơn là script có `exec` tường minh để thay shell bằng Java/Tomcat process.

### 3.2. `exec` khác với gọi chương trình con

Script sai:

~~~sh
#!/bin/sh
set -eu

echo "Starting orders..."
java -jar /app/orders-service.jar
# Shell vẫn là process cha, tín hiệu tới shell không tự được chuyển đúng.
~~~

Script đúng khi không cần giữ supervisor:

~~~sh
#!/bin/sh
set -eu

echo "Starting orders..."
# Thao tác cấu hình nhanh, có giới hạn và không chạy ngầm.
exec java -jar /app/orders-service.jar
~~~

`exec` thay thế shell process bằng chương trình Java, **không sinh thêm một Java child phía dưới shell**. Với script wrapper được gọi làm PID 1, Java trở thành PID 1; điều này giúp Docker stop signal tới đúng JVM.

### 3.3. Wrapper chuyển tiếp mọi tham số

Nếu image muốn giữ tính linh hoạt của `ENTRYPOINT`/`CMD`, dùng:

~~~sh
#!/bin/sh
set -eu

# Ví dụ bước prepare cần thiết, không được start Tomcat nền ở đây.
exec "$@"
~~~

Dockerfile tương ứng:

~~~dockerfile
COPY docker/entrypoint.sh /opt/entrypoint.sh
RUN chmod 0755 /opt/entrypoint.sh

ENTRYPOINT ["/opt/entrypoint.sh"]
CMD ["catalina.sh", "run"]
~~~

Ở đây `"$@"` giữ nguyên từng argument mà không nối tất cả thành một chuỗi lệnh dễ sai quotation. Đối với `exec "$@"`, process chính của script được thay bằng lệnh trong `CMD`. Điều này **chỉ đúng khi script thực sự kết thúc bằng exec** và không thêm một shell mới/daemon ở phía sau.

### 3.4. Vì sao không dùng `nohup`, `&` và `tail`?

Những patterns sau thường gây vấn đề:

~~~sh
# Không khuyến nghị cho tiến trình chính:
nohup java -jar app.jar >/tmp/app.log 2>&1 &
tail -f /tmp/app.log
~~~

Dấu `&` tách JVM khỏi tiến trình đang được container theo dõi. `nohup` chủ yếu liên quan `SIGHUP`, không tự dạy runtime cách graceful stop. `tail` có thể sống khi JVM chết; shutdown deadline và exit code trở nên sai lệch. Nếu cần chạy ứng dụng nền ở môi trường khác, hãy để systemd/service supervisor chịu trách nhiệm, không dùng một file log làm nguồn “liveness” của container.

## 4. Khi nào cần init process như `tini`?

Trong một container có duy nhất JVM, `java -jar`/`catalina.sh run` làm process chính thường đủ cho bài toán signal. Tuy nhiên, chương trình có thể tạo **child processes** (ví dụ gọi một native converter), và PID 1 trên Linux còn phải xử lý trách nhiệm **reap orphaned zombie children**. Một init process tối giản có thể giúp:

- Forward SIGTERM/SIGINT tới child process hoặc process group theo chế độ cấu hình.
- Reap zombie processes để không tích lũy process entries.
- Trả exit code của ứng dụng cho container runtime theo hành vi supervisor.
- Không đòi chạy systemd đầy đủ trong container ứng dụng.

Docker có tùy chọn:

~~~bash
docker run --init \
  --name orders-demo \
  -p 127.0.0.1:8080:8080 \
  registry.example.test/orders-service:tested
~~~

`registry.example.test` và tag `tested` là **giá trị minh họa**, không phải image công khai có thật. Khi dùng `--init`, **PID 1 có thể là init** và Java là child. Điều đó không sai, miễn init được thiết kế và kiểm chứng để forward signal/exit đúng.

**Không phải mọi process manager đều được phép thêm tự động vào Kubernetes.** Nếu dùng `tini` trong image/entrypoint, phải package đúng binary, cấu hình phiên bản được review và kiểm tra nó thật sự forward signal khi Pod bị terminate. Không nên tạo thêm supervisor chỉ vì sợ “Java là PID 1”: lựa chọn dựa trên process tree thực tế và nhu cầu reap child processes.

### 4.1. Các trường hợp init không tự sửa

- Custom Java thread không đáp ứng `interrupt` hay I/O bị block vô hạn.
- Spring/Tomcat chưa có graceful shutdown logic.
- Background queue consumer còn nhận message khi process sắp exit.
- External side effects chưa idempotent.
- Proxy gửi request mới vào instance đang drain.
- Container bị SIGKILL/OOMKill trước khi task hoàn tất.

Init giúp **signal và child process management**, không thay application lifecycle.

## 5. Chuỗi `docker stop`: SIGTERM, grace period, SIGKILL

Với Linux containers và image không tùy chỉnh stop signal, khi chạy `docker stop`, Docker thường gửi **SIGTERM** đến main process, đợi trong một khoảng thời gian rồi dùng **SIGKILL** nếu container không dừng. Image có thể khai báo `STOPSIGNAL` và CLI/Compose có thể điều chỉnh thời gian chờ. Vì vậy, cần kiểm tra **stop signal hiệu lực** thay vì cho rằng mọi image dùng đúng mặc định.

~~~mermaid
sequenceDiagram
    participant O as Docker runtime
    participant P as PID 1 (Java hoặc init)
    participant J as JVM / Tomcat
    participant A as Web application
    O->>P: Stop signal (thường SIGTERM)
    alt PID 1 là Java
        P->>J: JVM bắt đầu shutdown
    else PID 1 là init
        P->>J: Init forward signal
    end
    J->>A: Stop lifecycle / cleanup hooks
    A-->>J: Close DB/SDK, stop tasks, release resources
    J-->>O: Process exits within grace period
    opt Vượt stop deadline
        O->>P: SIGKILL (không có Java cleanup)
    end
~~~

### 5.1. SIGTERM không phải SIGKILL

- **SIGTERM (15)**: yêu cầu process chấm dứt; trên JVM thông thường kích hoạt đường Java shutdown. Đây là cơ hội để Tomcat dừng các dịch vụ và app cleanup.
- **SIGINT (2)**: thường đến khi người dùng bấm Ctrl+C ở terminal, có thể kích hoạt đường shutdown phù hợp; không lấy hành vi Ctrl+C làm bằng chứng Docker stop giống hệt.
- **SIGKILL (9)**: kernel chấm dứt process, không thể catch; Java shutdown hooks và `finally` của threads bị kill **không có cơ hội chạy**.
- **OOMKill**: khi container/cgroup thiếu memory, process có thể bị kill đột ngột, không có graceful cleanup.
- **Tín hiệu tùy biến**: Dockerfile `STOPSIGNAL` hoặc runtime stop signal có thể khác; chỉ dùng khi đã có contract ứng dụng rõ.

Không suy “container exit code 143 thì chắc chắn cleanup thành công”. Exit code thường thể hiện nguyên nhân process thoát theo quy ước shell/runtime (ví dụ 128 + signal), nhưng cách JVM xử lý signal và giá trị process trả về có thể khác; phải đối chiếu **logs, events, OOM flag và trạng thái ứng dụng**.

### 5.2. Chạy lệnh stop với deadline có chủ đích

~~~bash
# Chỉ dùng với container staging/test đã tạo cho bài thực hành.
docker stop --time 45 orders-demo
docker inspect --format '{{.State.ExitCode}}' orders-demo
docker logs --tail 100 orders-demo
~~~

Tùy Docker version, `--time`/`-t` cấu hình số giây đợi trước khi kill. Không dùng `docker kill -s KILL` như “cách shutdown chuẩn”; nó bỏ qua cleanup và thường chỉ phù hợp fault-injection có kiểm soát hoặc trường hợp incident đặc biệt.

### 5.3. Stop signal không làm ứng dụng tự động draining hoàn hảo

Trong Docker đơn lẻ, runtime gửi SIGTERM cho container nhưng **không tự hiểu logic HTTP routing của load balancer phía ngoài**. Nếu có Nginx/LB, cần cơ chế rút instance khỏi traffic trước hoặc trong khi stop. Nếu proxy vẫn tiếp tục kết nối tới instance đang đóng, người dùng có thể thấy `502`/`503`/reset dù JVM nhận SIGTERM đúng.

## 6. Java shutdown hook và lifecycle của Tomcat

Một Java process có thể đăng ký `Runtime.addShutdownHook(...)`. Khi JVM shutdown theo những trường hợp được hỗ trợ, các hooks có thể được chạy để đóng tài nguyên. Tomcat standalone có cơ chế lifecycle/shutdown của container; Spring Boot cũng đăng ký các bước đóng ApplicationContext và embedded server theo cơ chế của framework.

Không được hiểu đơn giản rằng: **“JVM đã nhận SIGTERM → mọi HTTP request tự hoàn tất thành công.”** JVM chỉ bắt đầu shutdown. Trình tự stop Connector, Context, background threads và mức hỗ trợ graceful requests phụ thuộc Tomcat/Boot version, workload và cấu hình.

### 6.1. Với Tomcat standalone trong container

Khi Java nhận signal, Tomcat có thể thực hiện các bước như:

1. Bắt đầu quá trình shutdown qua JVM/container lifecycle.
2. Dừng/đóng Connector theo cơ chế Tomcat được cấu hình.
3. Dừng Context: Servlet/Filter/listener lifecycle tương ứng được gọi khi được hỗ trợ.
4. Đóng JNDI resources, threads và background components **do Tomcat sở hữu**.
5. Kết thúc JVM khi các hoạt động còn lại không ngăn process exit.

**Không giả định thứ tự tuyệt đối của mọi callback.** Ví dụ một `ServletContextListener` cần dùng SDK để flush dữ liệu, nên phải xem resource nào đang được close trước; nếu app tự tạo SDK/Executor riêng, nó cũng phải quản lý shutdown của chính mình. Tomcat không biết tất cả resource library tạo ra.

### 6.2. Với Spring Boot embedded Tomcat

Spring Boot có hỗ trợ graceful shutdown theo dòng framework/embedded server. Một ví dụ cấu hình Boot 3:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

Mục tiêu là cho phép request đang được xử lý kết thúc trong thời hạn của shutdown phase thay vì đóng ngay mọi thứ, theo khả năng của embedded Tomcat và framework.

Nhưng vẫn cần kiểm chứng:

- Readiness và load balancer không gửi nhiều request mới vào instance đã bắt đầu shutdown.
- HTTP workers và asynchronous request handling có kết thúc trong timeout hay không.
- SDK HTTP/JDBC, message consumers, schedulers được dừng đúng lifecycle.
- WebSocket/SSE và long polling có thể cần chính sách đóng và reconnect riêng.
- Tổng thời gian shutdown **không vượt** Docker/Kubernetes grace period.

`spring.lifecycle.timeout-per-shutdown-phase` không phải một quyền “gia hạn” được Kubernetes tự chấp nhận. Nếu Pod bị SIGKILL sau 30 giây trong khi Boot vẫn chờ tối đa 60 giây, application cleanup sẽ bị cắt ở mốc Pod deadline.

### 6.3. Không đăng ký shutdown hook trùng lặp thiếu kiểm soát

Khi ứng dụng đã có Spring Boot lifecycle, không nên tự đăng ký thêm JVM hook gọi `Tomcat.stop()` một lần nữa trên server do Spring sở hữu: dễ gây double shutdown, race hoặc nhầm thứ tự. Đối với raw embedded Tomcat thuần, hook có thể cần được chính ứng dụng đăng ký đúng một lần; với Boot, ưu tiên `@PreDestroy`, `DisposableBean` hoặc Spring lifecycle APIs cho resource của ứng dụng.

JVM shutdown hook **không dùng để thay `ServletContextListener.contextDestroyed()` trong bài toán hot redeploy WAR**: hot redeploy có thể chỉ dừng một Context khi JVM vẫn chạy, còn JVM shutdown hook chạy ở process shutdown.

## 7. Dockerfile cho Tomcat standalone chạy foreground

Ví dụ Dockerfile minh họa đưa một WAR vào image Tomcat và khởi động bằng `catalina.sh run`:

~~~dockerfile
# Chọn bản patch/digest Tomcat/JDK được phê duyệt trước release.
FROM tomcat:10.1-jdk17-temurin

# Giả định đã build target/orders.war bằng pipeline riêng.
COPY target/orders.war /usr/local/tomcat/webapps/orders.war

EXPOSE 8080
STOPSIGNAL SIGTERM

# Command chính của container; không dùng startup.sh hoặc tail -f.
CMD ["catalina.sh", "run"]
~~~

**Đây là ví dụ Dockerfile chưa được build/test tại thời điểm viết.** Image tag có thể đổi theo thời gian; trong CI/production hãy pin image digest đã kiểm tra an ninh và license, chạy dependency/CVE scan và thực hiện smoke test trên image đã tạo.

Cấu trúc WAR được đặt dưới `/usr/local/tomcat/webapps/orders.war` theo layout của image ví dụ, nên thường truy cập dưới Context path `/orders` nếu deploy đúng. Các image official/enterprise có thể thay CATALINA_BASE, auto-deploy policy và danh mục apps, vì vậy phải **kiểm tra image/runtime cụ thể**.

### 7.1. Nên chạy non-root và thiết kế writable paths

Một image gốc có thể khởi động bằng root hoặc user mặc định của nhà cung cấp. Với production, nên chạy với UID không có quyền root, nhưng không chỉ thêm `USER 10001` rồi kỳ vọng mọi thứ hoạt động:

- Tomcat cần đọc cấu hình, WAR, JARs, keystore/truststore.
- Tomcat/ứng dụng có thể cần ghi logs, `work/`, `temp/` và upload staging.
- Read-only root filesystem cần mount writable paths/volumes đúng quyền.
- Port nhỏ hơn 1024 và Linux capabilities có yêu cầu khác; một listener 8080 thường thuận tiện hơn.
- File quyền sở hữu và `fsGroup`/securityContext phải nhất quán giữa image và runtime.
- Tránh mount host socket/docker daemon hoặc secrets không cần thiết vào container.

**Không chạy bằng root chỉ để sửa một lỗi permission trên temporary directory.** Xác định path nào cần ghi, cấp quyền tối thiểu, rồi kiểm thử dưới UID thực tế.

### 7.2. Log: foreground khác redirect ra file

`catalina.sh run` khiến output của JVM dễ hiển thị qua stdout/stderr, nhưng **Tomcat JULI và AccessLogValve vẫn có thể ghi file riêng theo cấu hình**. `docker logs` không tự thu thập mọi file trong `logs/` hoặc file do AccessLogValve tạo.

Một chiến lược có thể gồm:

- Console/structured application logs ra stdout/stderr.
- Tomcat internal logs cần được route/collect theo logging configuration.
- HTTP access logs ở ingress hoặc Tomcat, với retention và request ID.
- Không ghi trùng logs vào cả stdout và nhiều files nếu không có nhu cầu.
- Giới hạn disk/log size, quyền truy cập và dữ liệu nhạy cảm (Authorization, cookies, payload).

Không làm container sống bằng `tail -f catalina.out` chỉ để “hiện được log”. Cấu hình log pipeline đúng thay vì bẻ sai process lifecycle.

## 8. Dockerfile cho executable JAR với Tomcat nhúng

Với Spring Boot hoặc raw embedded Tomcat, tiến trình chính có thể là `java -jar`. Ví dụ:

~~~dockerfile
# Trong CI cần chọn bản JDK/JRE base image có digest đã kiểm tra.
FROM eclipse-temurin:17-jre

WORKDIR /app
COPY target/orders-service.jar /app/orders-service.jar

USER 10001:10001
EXPOSE 8080
STOPSIGNAL SIGTERM

ENTRYPOINT ["java", "-jar", "/app/orders-service.jar"]
~~~

Ví dụ giả định JAR có manifest/launcher và đã package dependencies cần thiết. Không có Tomcat standalone trong image; Tomcat được tạo khi Spring Boot/application main khởi động.

Điều kiện triển khai:

1. JAR phải thật sự chạy được ở clean runtime, không phụ thuộc Maven cache.
2. Application logs nên được định tuyến rõ tới stdout/stderr hoặc collector đã cấu hình.
3. Resource directories cần writable nếu app sử dụng temp/uploads/access logs.
4. Spring Boot graceful shutdown phải được cấu hình và kiểm thử; `ENTRYPOINT` chỉ giải quyết **đường truyền signal**, không tự bảo đảm request drain.
5. Các cổng và `server.address` phải phù hợp networking của container.
6. JVM memory limits phải chừa native memory, metaspace, direct buffers và thread stacks ngoài heap.
7. Build artifact không được chứa plaintext secrets hoặc private keys.

### 8.1. Khác biệt với WAR trên standalone Tomcat

| Câu hỏi | WAR + `catalina.sh run` | Executable JAR + `java -jar` |
|---|---|---|
| Ai tạo Tomcat? | Catalina bootstrap của Tomcat standalone | Main/framework của ứng dụng |
| Cấu hình server thường nằm đâu? | `CATALINA_BASE/conf`, image/environment | `application.properties`, environment, Java code |
| Ai quản lý JVM shutdown? | Tomcat bootstrap/JVM/container | Spring Boot/app main/JVM/container |
| Có thể hot redeploy WAR trong JVM không? | Có thể, tùy deployment policy | Thường thay toàn process/JAR |
| Mỗi thay đổi Tomcat cần rebuild app? | Không nhất thiết, nếu Tomcat ngoài WAR | Thường có vì Tomcat là dependency |
| Access log mặc định cùng chỗ? | Theo cấu hình Catalina/JULI/Valves | Theo embedded server/framework logging setup |
| Foreground có quan trọng không? | Có | Có |

**Kết luận nhỏ:** deployment artifact khác nhau nhưng yêu cầu về PID 1, signal và termination deadline không thay đổi.

## 9. Docker Compose: stop signal và thời gian chờ

Docker Compose có thể mô tả stop behavior cho một service, nhưng điều đó không thay thế graceful shutdown trong Tomcat. Ví dụ file minh họa:

~~~yaml
services:
  orders:
    image: registry.example.test/orders-service:approved
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 45s
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      SERVER_PORT: "8080"
~~~

Các giá trị image chỉ là placeholders. Ý nghĩa:

- `init: true` yêu cầu runtime thêm init process nhỏ theo khả năng Compose/Docker đã được hỗ trợ, giúp forward signal/reap children. Không phải ứng dụng nào cũng cần.
- `stop_signal: SIGTERM` chọn tín hiệu dừng Linux; image và orchestrator vẫn cần được kiểm tra ở runtime thực tế.
- `stop_grace_period: 45s` dành một khoảng thời gian trước khi cưỡng bức kết thúc nếu process chưa thoát.
- Binding `127.0.0.1:8080:8080` chỉ publish lên localhost của host minh họa, giảm việc mở trực tiếp public backend; một ingress cấu hình khác có thể dùng network nội bộ thay vì host port.
- `SERVER_PORT` chỉ có tác dụng nếu ứng dụng hỗ trợ property binding tương ứng (ví dụ Spring Boot). Với standalone Tomcat WAR, cấu hình Connector thường nằm ở `server.xml`/image config, không tự đọc `SERVER_PORT`.

### 9.1. Dừng Compose và quan sát

~~~bash
# Trên môi trường thực hành/staging do bạn quản lý:
docker compose up -d
docker compose ps
docker compose stop
docker compose logs --tail=100 orders
~~~

Kỳ vọng là tiến trình Java/ Tomcat nhận stop signal, ghi lifecycle events và kết thúc trong deadline. Nếu container buộc kill sau 45 giây, phải tìm nguyên nhân ở request đang xử lý, SDK I/O, thread shutdown hoặc signal forwarding, không chỉ tăng timeout vô hạn.

### 9.2. Restart policy không phải graceful stop policy

`restart: on-failure` hoặc `restart: unless-stopped` chỉ ảnh hưởng việc khởi động lại trong những tình huống nhất định. Nó **không đảm bảo** request đang xử lý hoàn tất, không giúp signal đi qua shell wrapper, và có thể khiến một service lỗi khởi động lặp lại liên tục. Nên kiểm tra cả liveness/readiness và restart loop, tránh coi “container luôn Up” là service thực sự khỏe.

## 10. Kubernetes: vòng đời Pod khi bị terminate

Khi Pod bị xóa do rollout, scale-down, node drain hoặc một nguyên nhân khác, Kubernetes xử lý termination với **grace period**. Một luồng đơn giản hóa trên Linux:

1. Pod bắt đầu trạng thái terminating, endpoint traffic cần được rút khỏi cân bằng tải.
2. Nếu container có `preStop` hook, kubelet yêu cầu thực hiện hook trong phạm vi termination grace.
3. Runtime gửi stop signal tới container process (thường là SIGTERM trên Linux).
4. Ứng dụng/Java/Tomcat tiến hành graceful shutdown, dừng nhận công việc mới và giải phóng resource.
5. Nếu vượt deadline, runtime/kernel cưỡng bức chấm dứt process; cleanup không còn được đảm bảo.
6. Khi container đã dừng, hệ thống xử lý phần còn lại của Pod deletion theo controller/kubelet.

~~~mermaid
sequenceDiagram
    participant A as Kubernetes API / Controller
    participant E as EndpointSlice / Ingress / LB
    participant K as Kubelet
    participant P as Container PID 1
    participant T as JVM / Tomcat
    A->>K: Pod deletion/rollout
    A->>E: Endpoint terminating, không chọn cho traffic mới
    Note over E: Quy tắc routing có propagation delay
    K->>K: Grace timer bắt đầu
    opt Có preStop hook
        K->>P: Execute preStop action
    end
    K->>P: Stop signal (thường SIGTERM)
    P->>T: Java nhận signal hoặc init forward
    T->>T: Pause/stop server, cleanup jobs
    T-->>K: Java exits
    opt Vượt grace period
        K->>P: SIGKILL
    end
~~~

**Điểm cần phân biệt:** `preStop` chạy **trước** stop signal của container theo lifecycle bình thường và **tiêu thụ cùng termination grace period**, không mở thêm một khoảng chờ độc lập. Khi hook chạy chậm, Java có ít thời gian hơn để shutdown. Kubernetes có cơ chế extension ngắn trong một vài tình huống hook vượt grace tùy version/runtime, nhưng không nên thiết kế ứng dụng phụ thuộc vào extension này.

### 10.1. Endpoint và readiness trong quá trình terminate

Khi Pod được đánh dấu terminating, Kubernetes biểu diễn trạng thái endpoint phù hợp để hệ thống cân bằng tải tránh chọn endpoint đó cho traffic **mới**; với EndpointSlice, terminating endpoints có readiness tương ứng không dùng cho traffic thông thường. Nhưng:

- Việc endpoint thay đổi tới kube-proxy, ingress controller, cloud load balancer hoặc client **không xảy ra đồng thời tức thì**.
- Một kết nối TCP/HTTP keep-alive đã thiết lập có thể tiếp tục gửi request tùy L7 proxy/server behavior.
- Không thể coi readiness=false là bằng chứng mọi in-flight request đã hoàn tất.
- Một ingress ngoài Kubernetes có thể có quy trình health-check/draining riêng.
- Một ứng dụng có long polling/WebSocket/SSE cần hợp đồng reconnect/closing riêng.

Do đó, khi bắt đầu shutdown, ứng dụng cần **từ chối/giới hạn công việc mới đúng cách** và xử lý những request đang chạy trong deadline; hạ tầng phải chờ propagation/draining hợp lý.

### 10.2. Đặt `terminationGracePeriodSeconds`

Ví dụ trong Pod spec:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
~~~

Con số 60 giây chỉ là giá trị minh họa. Nó phải tính đến:

- Thời gian load balancer/ngress rút endpoint.
- Thời gian preStop hook nếu sử dụng.
- Thời gian để ứng dụng hoàn tất các request có thể cho phép tiếp tục.
- Thời gian đóng Servlet Context, Executor và các SDK/DB pool.
- Thời gian ghi logs/flushing, commit/ack message và biên dự phòng.

Không coi một request không có deadline có thể kéo dài vô hạn mà vẫn “graceful”. Nếu các luồng nghiệp vụ có thể chạy nhiều phút, nên chuyển sang durable jobs/async workflow và response semantics phù hợp thay vì buộc Pod chờ vô thời hạn.

### 10.3. `preStop` không phải công tắc magical draining

Một pattern thực hành đôi khi là thêm một độ trễ ngắn trong `preStop` để dành thời gian endpoint propagation:

~~~yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 5"]
~~~

Đây **không** phải cấu hình khuyến nghị mặc định cho mọi cluster. Nó chỉ có ý nghĩa nếu đã đo/kiểm chứng cần 5 giây trước signal, và image thực sự có `/bin/sh` cùng `sleep`. Nó **làm giảm thời gian còn lại** cho Java shutdown. Với distroless image không có shell, hook trên sẽ thất bại.

Một phương án khác là preStop gọi một endpoint nội bộ để app chuyển trạng thái draining, nhưng endpoint đó phải **được ứng dụng triển khai an toàn và xác thực**, có idempotency, timeout, audit và xử lý race conditions. Đừng tạo một endpoint công khai có thể bị người ngoài gọi để tự làm service unavailable.

### 10.4. Ví dụ Deployment tối giản

YAML dưới đây mô tả cơ chế chính, **không phải manifest sẵn sàng triển khai**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-tomcat
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders
          image: registry.example.test/orders-tomcat:approved
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /orders/health/live
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /orders/health/live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /orders/health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
~~~

**Chỉ hoạt động nếu** WAR/ứng dụng thực sự cung cấp hai endpoint `/orders/health/live` và `/orders/health/ready` với semantics tương ứng. Image placeholder cần thay bằng image/version/digest thật; CPU/memory limits được chọn từ load test, không copy nguyên cho mọi dự án.

- **Startup probe** tránh liveness restart quá sớm trong khi Tomcat khởi động; cửa sổ được tính từ period/failure threshold và những tham số khác.
- **Liveness** nên kiểm tra tiến trình/Servlet có còn khả năng chạy hay không; không nên phụ thuộc cứng vào database nếu DB lỗi ngắn hạn sẽ gây vòng lặp restart toàn fleet.
- **Readiness** thể hiện instance có thể phục vụ traffic theo contract hay không, có thể xét phụ thuộc thiết yếu nhưng tránh readiness flapping/hết toàn bộ endpoints khi downstream gặp sự cố.
- **Resources** và memory limit cần chừa headroom cho native/direct buffers, metaspace, threads và memory ngoài Java heap.
- Manifest không bao gồm Service/Ingress, RBAC, securityContext, volume mounts, autoscaling, network policies, anti-affinity và secret injection: production phải thiết kế thêm.

### 10.5. Không nhầm `preStop` với Java shutdown hook

| Mechanism | Nơi chạy | Khi nào | Điều không bảo đảm |
|---|---|---|---|
| Kubernetes `preStop` | Kubelet/container hook action | Trước stop signal trong termination lifecycle | Không tự bảo đảm Java dừng sạch |
| `SIGTERM` | OS/container runtime tới process | Khi runtime yêu cầu process dừng | Không tự hoàn tất in-flight HTTP |
| JVM shutdown hook | Java process | Khi JVM bắt đầu shutdown theo trường hợp hỗ trợ | Không chạy sau SIGKILL/OOMKill |
| Spring Boot graceful | Spring context/embedded web server | ApplicationContext đóng | Không dừng tất cả custom workers tự động |
| `ServletContextListener.contextDestroyed` | Servlet container | Khi Context bị stop | Không thể thay việc cleanup ở SDK ngoài app scope |
| LB draining | Proxy/LB/service discovery | Khi endpoint rời rotation | Không hoàn tất logic nghiệp vụ chưa được idempotent |

Không đặt toàn bộ trách nhiệm shutdown vào một lớp; các lớp phải phối hợp và có thứ tự, deadline rõ.

## 11. Budget thời gian dừng: tính trước khi deploy

Một quy trình có thể dùng **termination grace 60 giây** để đảm bảo app có cơ hội đóng. Ví dụ giả định (không phải số đo của production):

| Công đoạn | Khoảng dự kiến trong kịch bản | Ghi chú |
|---|---:|---|
| Endpoint propagation/preStop | 5 giây | Phụ thuộc ingress; chỉ dùng khi có bằng chứng |
| Request đang chạy có deadline | 35 giây | Nên thấp hơn grace period và business deadline |
| Stop listeners/background jobs, SDK pools | 10 giây | Các bước có thể chồng nhau nhưng không được giả định |
| Logging/close/margin | 10 giây | Dự phòng cho stop lifecycle |
| **Tổng budget** | **60 giây** | Tối đa, không bảo đảm mọi trường hợp hoàn thành |

Trong thực tế, các bước không nhất thiết nối tiếp tuyến tính; cũng có runtime overhead/side effects. Mục đích của budget là làm rõ **thời gian giới hạn mà app có để hoàn tất** và kiểm tra rằng mọi timeout nội bộ không vượt deadline của orchestrator.

Nếu `server.shutdown=graceful` chờ 45 giây, preStop 15 giây, và còn các background jobs cần 20 giây, grace 60 giây có thể thiếu. Cần điều chỉnh tổng thiết kế, không chỉ tăng một thuộc tính riêng rồi cho rằng stop đã an toàn.

### 11.1. Long-lived HTTP requests và streaming

Các loại kết nối khác nhau có hành vi shutdown khác nhau:

- **Request ngắn**: thường có thể hoàn tất nếu không nhận request mới và deadline đủ.
- **Large file uploads**: có thể đang đọc body từ client rất chậm; nên có size, rate và request timeout.
- **SSE/long polling**: có thể giữ response mở lâu, cần close/retry protocol và tránh chờ vô hạn.
- **WebSocket**: là kết nối lâu dài; cần thông báo reconnect/close code và làm mới subscription/state.
- **HTTP/2 multiplexing**: nhiều streams chung connection; phải kiểm chứng graceful handling của proxy/Tomcat version.
- **Asynchronous Servlet tasks**: HTTP thread có thể rảnh nhưng task vẫn chạy; phải quản lý AsyncContext deadlines/cancellation và executor shutdown.
- **Message consumers**: không phải HTTP request nhưng có thể còn xử lý message; cần stop consumption, xử lý ack/retry và ownership.

“Đã dừng nhận kết nối mới” không đồng nghĩa “không còn công việc đang xử lý”, nhất là trong ứng dụng dùng nhiều asynchronous executors.

## 12. App cleanup khi Tomcat dừng Context

Tomcat gọi các lifecycle hooks khi Context stop; ứng dụng tự tạo tài nguyên phải dọn đúng. Ví dụ một webapp có scheduled refresh task do WAR tạo.

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

@WebListener
public final class RefreshLifecycleListener
        implements ServletContextListener {
    private ScheduledExecutorService scheduler;
    private ScheduledFuture<?> task;
    private final AtomicBoolean stopping = new AtomicBoolean();

    @Override
    public void contextInitialized(ServletContextEvent event) {
        scheduler = Executors.newSingleThreadScheduledExecutor();
        task = scheduler.scheduleWithFixedDelay(
            () -> {
                if (stopping.get()) return;
                // Chỉ minh họa: công việc thực tế cần I/O timeout.
                refreshCacheSafely();
            },
            5, 60, TimeUnit.SECONDS);
    }

    private void refreshCacheSafely() {
        // Business logic có deadline và chính sách retry riêng.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        stopping.set(true);
        if (task != null) task.cancel(true);
        if (scheduler == null) return;

        scheduler.shutdown();
        try {
            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
                if (!scheduler.awaitTermination(2, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Background refresh did not stop in time");
                }
            }
        } catch (InterruptedException interrupted) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Ví dụ dùng `jakarta.servlet.*` (Tomcat 10+); Tomcat 9 dùng `javax.servlet.*`. Code chỉ minh họa vòng đời; mỗi scheduled task vẫn phải được thiết kế để **hợp tác với interruption**, có timeout I/O và xử lý không nhất quán dữ liệu nếu bị hủy. `shutdownNow()` không cưỡng bức dừng thread đang block trong thư viện native/driver.

### 12.1. Tài nguyên nên được đóng theo owner

| Tài nguyên | Ai sở hữu? | Khi Tomcat/Context stop |
|---|---|---|
| Scheduler/Executor do WAR tạo | Webapp | Ngừng nhận task, cancel, shutdown và await |
| `ThreadLocal`/MDC theo request | Code/Filter đặt giá trị | `remove()` trong `finally` trên đúng thread |
| JNDI DataSource do Tomcat tạo | Tomcat Context/factory | Container stop resource; app vẫn trả logical connections |
| HikariCP/DataSource do app tạo | Spring/app | Close trong app lifecycle hooks |
| HTTP client/SDK gRPC/Netty | Component ứng dụng tạo | Close/stop theo API library |
| Queue consumer | Message processing subsystem | Stop receive, xử lý ack/rollback, close |
| JMX/metrics/logging app-owned | Component đăng ký | Flush/unregister/stop có deadline |
| Tomcat Connector/Executor dùng chung | Tomcat server | Không tự stop bừa từ một WAR |

Không đóng shared Tomcat Executor từ một Servlet listener của một WAR chỉ vì Context đó được undeploy. Ngược lại, không chờ Tomcat tự biết phải cleanup một scheduler được app tự tạo.

### 12.2. Không giữ request/transaction trong shutdown hook

`ServletContextListener.contextDestroyed()` hoặc Spring `@PreDestroy` không phải nơi để bắt đầu một batch job mất vài phút. Lúc này hạ tầng đang rút traffic và termination clock đang chạy. Hoạt động cleanup nên ngắn, idempotent, có deadline và có khả năng fail-safe.

Với một transaction gửi thanh toán chưa rõ kết quả, không thể chỉ interrupt rồi cho rằng đã rollback. Phải dùng idempotency key, business recovery/job state và một nguồn sự thật durable để không tạo thao tác trùng sau restart.

### 12.3. Shutdown hook không cứu được SIGKILL

Tất cả cơ chế Java cleanup đều có giới hạn: process kill bất ngờ, node power loss hoặc kernel OOM có thể làm hook không chạy. Vì vậy thiết kế production cần:

- Không dựa vào local memory để lưu giao dịch có giá trị lâu dài.
- Có recovery sau crash, retry với idempotency.
- Có TTL/lease cho resource do process giữ.
- Có cleanup sau crash cho temp files hoặc orphaned jobs.
- Có cách xác minh business outcome của request mà client không nhận response.

“Graceful shutdown đã cấu hình” chỉ là **best-effort trong deadline**, không thay thế crash consistency.

## 13. Readiness, liveness và draining: ba khái niệm khác nhau

Một Service/Pod có thể còn liveness=healthy nhưng **đã không nên nhận request mới** vì sắp terminate.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Liveness | Process/app còn khả năng hoạt động cơ bản không? | Tomcat có xử lý được một health response? |
| Readiness | Instance này có nên nhận user traffic mới không? | Startup xong, chưa drain, dependencies thiết yếu đáp ứng |
| Startup probe | Cho phép warm-up trước khi liveness được áp dụng? | Boot migration, classloading, cache warming có giới hạn |
| Draining | Làm sao ngừng nhận việc mới nhưng hoàn tất việc cũ? | LB endpoint removal, keep-alive policy, in-flight grace |
| Termination | Khi nào process phải dừng hẳn? | SIGTERM + shutdown deadline, sau đó forced kill |

Liveness không nên phụ thuộc quá mạnh vào một database dùng chung: nếu DB down, restart tất cả Tomcat pods cùng lúc có thể tạo **restart storm** và làm tình trạng xấu hơn. Readiness cũng cần được thiết kế cẩn thận để không loại bỏ toàn bộ backend một cách vô nghĩa khi shared dependency đang hỏng.

### 13.1. Cơ chế app tự chuyển readiness

Nếu vận hành cần app chủ động chuyển sang draining trước stop, có thể giữ một trạng thái nội bộ:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public final class ServiceAvailability {
    private static final AtomicBoolean DRAINING = new AtomicBoolean();

    public static boolean isReady() {
        return !DRAINING.get();
    }

    public static void beginDrain() {
        DRAINING.set(true);
    }

    private ServiceAvailability() {}
}
~~~

Đây chỉ là state holder minh họa. Cần tích hợp với readiness endpoint và lifecycle đúng framework; nếu dùng Spring Boot, có thể sử dụng availability events/Actuator readiness model thay vì một flag tùy ý. Không làm một public endpoint cho bất kỳ client nào gọi `beginDrain()` gây từ chối phục vụ; điều khiển draining phải được bảo vệ bằng trusted network/authentication và có audit.

### 13.2. Thời điểm báo not-ready

Một số cluster thông báo endpoint terminating trước khi Java nhận SIGTERM. App có thể không kịp báo not-ready trên readiness endpoint trước khi nhận tín hiệu; đó không phải vấn đề duy nhất. Điều cần kiểm chứng là **load balancer không tiếp tục chọn backend đang dừng trong khoảng thời gian nguy hiểm**, và nếu còn request đi tới, ứng dụng xử lý từ chối/retry một cách rõ ràng.

Không viết `preStop sleep 30` rồi mặc định “đã drain xong”; phải đo propagation, connection reuse và error rate thực tế.

## 14. Session, WebSocket và in-flight work khi thay container

### 14.1. Session đang nằm trong RAM

Một Tomcat instance có session lưu local memory; khi process bị thay, session đó biến mất nếu không có cơ chế bảo toàn state phù hợp. Với nhiều replicas:

- Sticky session có thể giữ người dùng vào một node cho tới khi node bị dừng, nhưng **không giải quyết việc node mất**.
- Distributed session store hoặc session replication có điều kiện về serialization, consistency và security.
- Authentication có thể cần client re-login/refresh token theo policy.
- `JSESSIONID` cookie security, session fixation defense và logout semantics phải giữ đúng.

Đừng đánh giá graceful shutdown thành công chỉ bằng việc request cuối trả HTTP 200, trong khi sau đó người dùng mất trạng thái đăng nhập ngoài dự kiến.

### 14.2. WebSocket và SSE

Khi node dừng, những kết nối lâu dài phải được đóng hoặc chuyển theo cách client hiểu:

1. Không để backend chấp nhận vô hạn WebSocket connections mới trong giai đoạn drain.
2. Nếu có protocol-level closing handshake, dùng mã/lý do phù hợp và tránh lộ thông tin nội bộ.
3. Client có reconnect backoff/jitter, khôi phục subscription/state theo ID phù hợp.
4. Những message chưa ack cần lưu durable/replay theo business semantics.
5. Kiểm thử traffic spike khi nhiều clients reconnect đồng thời sau rolling update.

Ngay cả khi JVM có thời gian 60 giây, một WebSocket có thể tồn tại nhiều giờ. Không thể đợi mọi client “tự kết thúc” để xóa một Pod; phải có **hợp đồng đóng/kết nối lại**.

### 14.3. External jobs và message consumers

Nếu Tomcat WAR cũng chạy consumer đọc message broker, việc dừng HTTP Connector **không tự chứng minh** consumer đã dừng nhận message. Cần stop poll/subscribe, giải quyết inflight messages bằng ack/rollback phù hợp, close client và đảm bảo không có hai phiên bản code cùng thực thi một job không được thiết kế cho concurrency.

Không giữ JDBC transaction mở cho toàn bộ giai đoạn graceful shutdown. Công việc dài nên có checkpoint/recovery và giới hạn thời gian.

## 15. Signal delivery và process tree: kiểm tra bằng công cụ

Một lệnh `CMD ["catalina.sh","run"]` nhìn có vẻ đúng nhưng một image có thể có `ENTRYPOINT` wrapper khác ở phía trước. Để biết signal có đến Java hay không, kiểm tra **image configuration và live process tree**, không suy từ Dockerfile trích đoạn.

### 15.1. Docker inspect, top và logs

~~~bash
# Dùng với container staging đã khởi động.
docker inspect --format '{{.Config.Entrypoint}} {{.Config.Cmd}}' orders-demo
docker inspect --format '{{.Config.StopSignal}}' orders-demo
docker top orders-demo
docker logs --tail 100 orders-demo
~~~

Nếu `docker top` cho thấy một `sh -c` làm main process còn JVM là child, hãy xem shell wrapper có `exec`/signal traps/forwarding đúng không. Không mặc định `ps` có sẵn trong image: distroless/minimal images có thể không chứa `ps`, `bash` hoặc `sh`. Dùng công cụ trên host/runtime khi cần.

### 15.2. Kiểm tra PID 1 từ bên trong (nếu image cho phép)

~~~bash
# Chỉ dùng khi image có /bin/sh và tr; một số image tối giản không có.
docker exec orders-demo sh -c 'tr "\000" " " </proc/1/cmdline'
~~~

Nếu dùng tini hoặc `--init`, PID 1 có thể hiện init và Java là child: đó là thiết kế hợp lệ. Nếu PID 1 là `tail -f`, container không đại diện trực tiếp cho Tomcat lifecycle. Nếu PID 1 là Java, xác nhận Java nhận signal và thoát trong deadline qua log/test thực tế.

### 15.3. Exit code và OOM status

~~~bash
# Sau khi container dừng, nhưng chưa xoá container.
docker inspect --format '{{.State.ExitCode}}' orders-demo
docker inspect --format '{{.State.OOMKilled}}' orders-demo
docker logs --tail 200 orders-demo
~~~

`137` thường gợi ý process bị SIGKILL (bao gồm OOMKill hoặc runtime force kill), còn `143` thường được diễn giải là SIGTERM theo quy ước 128+signal. Tuy nhiên, **exit codes không tự phân biệt OOMKill với force kill** và không chứng minh Java đã chạy shutdown hook; phải xem `OOMKilled`, event timeline và logs. Một shutdown thành công có thể trả mã riêng theo launcher/app; ghi nhận baseline của image thực tế.

## 16. Thực hành: chứng minh SIGTERM đến Java và Tomcat dừng sạch

Một hình ảnh đẹp của Dockerfile không chứng minh đường signal đã đúng. Test cần chạy trên **image sẽ được triển khai**, với stop action giống production và có bằng chứng process/lifecycle.

### 16.1. Kiểm thử container đơn lẻ

Giả sử đã build một image Tomcat chứa WAR `orders.war` và có HTTP endpoint `/orders/health/live`, trên **môi trường thử nghiệm có quyền**:

~~~bash
# Đặt tag local riêng để không nhầm production image.
docker build -t orders-tomcat:signal-lab .

# Không dùng --rm ở đây vì cần inspect sau khi container thoát.
docker run -d --name orders-signal-lab \
  -p 127.0.0.1:8080:8080 \
  orders-tomcat:signal-lab

docker top orders-signal-lab
docker logs --tail 50 orders-signal-lab
curl -i http://127.0.0.1:8080/orders/health/live

# Gửi stop và cho tối đa 45 giây; quan sát thời điểm thoát.
docker stop --time 45 orders-signal-lab

docker inspect --format '{{.State.ExitCode}}' orders-signal-lab
docker inspect --format '{{.State.OOMKilled}}' orders-signal-lab
docker logs --tail 200 orders-signal-lab

# Chỉ dọn đúng container vừa tạo cho bài thử.
docker rm orders-signal-lab
~~~

**Endpoint và image ở trên phải thực sự tồn tại trong dự án thực hành**; nếu WAR không có `/health/live`, thay bằng URL được bảo vệ/thiết kế sẵn, không suy liveness từ `404`. Đừng chạy thử trực tiếp trên Pod/host production hoặc port mà dịch vụ thật đang sử dụng.

Điều cần xem:

1. `docker top` có cho thấy Tomcat/Java process là PID 1 hoặc child của init forward signal đúng không?
2. Stop signal có đến JVM, hay container chỉ bị kill sau 45 giây?
3. Có log Context stop, background resource close và application shutdown hoàn tất không?
4. Exit status và `OOMKilled` có phù hợp với logs/runtime events không?
5. Container có thoát khi Java thoát, hay một shell/tail vẫn giữ nó sống?
6. Sau stop, DB connections, message consumers và file descriptors có giảm như kỳ vọng không?

### 16.2. Kiểm thử request đang xử lý

Tạo trong **staging** một endpoint test có hành vi chậm nhưng có deadline và không tác động dữ liệu thật (ví dụ `/orders/test/slow` chỉ chờ tối đa 10 giây). Quy trình:

1. Khởi động container/test instance, đợi readiness.
2. Gửi một request dài vào test endpoint và theo dõi correlation ID.
3. Trong lúc request đang chạy, gửi `docker stop --time 30` hoặc Kubernetes termination.
4. Quan sát client nhận HTTP response đầy đủ, kết nối reset hay timeout.
5. Đối chiếu application log, Tomcat access log, LB log và thời điểm JVM exit.
6. Lặp với request duration thấp hơn, gần bằng và cao hơn graceful deadline.
7. Lặp với client ngắt giữa chừng và với background job pending.

**Kỳ vọng thực tế không luôn là request hoàn thành.** Nếu request lớn hơn deadline hoặc client đã bị LB disconnect, thiết kế đúng có thể là trả lỗi/abort và cho phép idempotent retry. Điều quan trọng là hành vi có **giới hạn, dễ hiểu và không làm sai kết quả nghiệp vụ**.

### 16.3. Kiểm thử một kịch bản buộc kill

Chỉ trên staging, có thể thử một scenario ép quá termination deadline hoặc gửi SIGKILL vào một process test để kiểm tra crash recovery. Mục tiêu:

- JVM shutdown hooks **không chạy** khi bị SIGKILL.
- Sau khi process thay mới, temp files/orphan tasks được dọn theo policy.
- Queue messages không mất hoặc xử lý trùng vượt business contract.
- Database transactions đã commit/rollback nhất quán.
- Client retry an toàn, state có thể được khôi phục.
- Monitoring phân biệt graceful stop và forced termination.

Không cố ý làm OOM hoặc giết tiến trình production để chứng minh bài học. Nếu cần fault injection, sử dụng môi trường và quyền hạn được phê duyệt.

## 17. Kiểm thử trên Kubernetes: rollout, readiness và stop timeline

Với manifest của Deployment `orders-tomcat` từ mục 10, quy trình staging điển hình:

~~~bash
# Thay staging và workload bằng namespace/name được phép.
kubectl get deployment orders-tomcat -n staging
kubectl get pods -n staging -l app=orders-tomcat

# Chỉ thực hiện rollout restart trên môi trường được phép.
kubectl rollout restart deployment/orders-tomcat -n staging
kubectl rollout status deployment/orders-tomcat -n staging

# Quan sát Pod/Events theo thời gian.
kubectl get pods -n staging -l app=orders-tomcat -w
~~~

Trong một terminal khác, ghi nhận traffic ở edge và kiểm tra không có spike `502/503/504`. Kết quả kỳ vọng:

- Pod mới hoàn tất startup và readiness trước khi nhận traffic.
- Pod cũ bắt đầu terminating, endpoint được rút khỏi normal routing.
- Java process nhận stop signal và đóng trong deadline.
- Không có duplicate consumer, resource leak hoặc session loss vượt design.
- Request đang xử lý được hoàn tất hoặc chuyển sang recovery rõ ràng.
- SLO latency/error không suy giảm đáng kể khi rolling update.

Nếu cần xem logs của container **vừa restart trong cùng Pod**, `kubectl logs --previous` có thể hữu ích. Nhưng Pod bị **xóa hẳn** sau rollout có thể không còn logs truy cập được bằng lệnh đó; production cần log aggregation tập trung, không phụ thuộc vào một Pod đã biến mất.

### 17.1. Ghi timeline stop để tìm khoảng trễ

Một timeline có ích nên ghi timestamp từ các nguồn:

~~~text
T0       Pod có deletionTimestamp / rollout scale-down
T0 + Δ1  Ingress/LB ngừng chọn endpoint cho request mới
T0 + Δ2  preStop hook hoàn thành (nếu dùng)
T0 + Δ3  Java nhận SIGTERM / bắt đầu Context shutdown
T0 + Δ4  Request cuối kết thúc hoặc bị abort có chủ đích
T0 + Δ5  Background jobs/DB/HTTP clients đã đóng
T0 + Δ6  JVM process exit
Deadline  Kubernetes/container runtime buộc kill nếu vẫn còn chạy
~~~

`Δ1...Δ6` là khoảng thời gian **phải đo**, không phải giá trị tiêu chuẩn. Nếu logs chỉ có “Pod terminated” mà không biết khi nào Java bắt đầu shutdown, không thể biết do signal không đến, app block hay deadline quá ngắn. Cần bổ sung timestamp logs/metrics/event tracing theo điều kiện security policy.

### 17.2. Test rolling khi vẫn có traffic

Một test tốt cần ít nhất:

- **HTTP request thường:** RPS đều, kiểm tra 5xx/latency/connection resets.
- **HTTP request chậm:** deadline rõ và backend thật có worker bận.
- **WebSocket/SSE:** kiểm tra reconnect khi Pod cũ bị đóng.
- **Session:** xác nhận login/session continuity theo sticky/external store policy.
- **Async work:** job đang chạy, còn request context/transaction.
- **Dependency unavailable:** database down hoặc broker fail trong môi trường thử, ứng dụng vẫn dừng có deadline.
- **Scale-down nhiều pods:** tránh loại hết endpoints trước khi pods mới ready.

Kết quả dùng để quyết định preStop, readiness, `terminationGracePeriodSeconds`, Boot graceful timeout và ingress draining settings. Không copy blind một khoảng sleep từ ví dụ khác.

## 18. Chẩn đoán: tại sao container không dừng đúng?

| Hiện tượng | Nguyên nhân có thể | Bằng chứng cần kiểm tra | Hướng xử lý |
|---|---|---|---|
| `docker stop` đợi hết deadline rồi kill | PID 1 không forward SIGTERM hoặc Java shutdown bị block | `docker top`, logs, thread dump | Sửa wrapper `exec`; thêm deadline cho task/I/O |
| Container vẫn Up dù JVM đã chết | Shell/tail giữ process chính sống | Process tree, image CMD | Bỏ `tail -f` workaround, chạy foreground |
| Container tắt ngay sau startup | Dùng `catalina.sh start` rồi script exit | CMD/ENTRYPOINT và container logs | Dùng `catalina.sh run` |
| SIGTERM có log nhưng Pod vẫn bị SIGKILL | Cleanup dài hơn grace, preStop chiếm deadline | Timeline, timeout từng resource | Rút ngắn/giới hạn shutdown, chỉnh grace có cơ sở |
| Exit code gợi ý kill và `OOMKilled=true` | JVM/cgroup memory exhaustion | Container metrics, kernel/runtime events | Sửa memory budgets/heap/native buffers |
| Kubernetes `502/503` trong rollout | LB propagation, readiness, drain hoặc Connector đóng quá sớm | Ingress status, EndpointSlices, app logs | Đồng bộ endpoint removal và graceful stop |
| Các Pod liên tục restart khi DB down | Liveness check phụ thuộc DB shared | Probe configs, kubelet events | Phân biệt liveness và readiness |
| App chỉ dừng khi gửi `catalina.sh stop` | Script stop pathway khác signal/JVM lifecycle | Tomcat version/config, process tree | Xác định contract SIGTERM và test |
| Client nhận connection reset khi upload | Body/stream chưa hoàn tất, deadline ngắn | Proxy/Connector logs, request timing | Size/timeouts, idempotent retry, chunking |
| WebSocket clients reconnect cùng lúc | Node drain cắt kết nối dài | Connection stats, reconnect rate | Backoff/jitter, protocol resume |
| Queue message bị xử lý trùng | Consumer cũ chưa stop/ack đúng | Broker events, version logs | Consumer lifecycle + idempotency |
| Không thấy shutdown log | Signal không tới JVM, SIGKILL hoặc logging flush lỗi | PID tree, stop events, stdout/file logs | Sửa signal forwarding và log collection |
| JVM exit chậm do non-daemon threads | Thread/socket SDK không shutdown | Thread dumps, resource inventory | Close SDK, awaitTermination với deadline |
| Health 200 nhưng app không phục vụ traffic | Chỉ đo liveness, sai readiness/service routing | Probe URL, LB, metrics | Thiết kế readiness + synthetic checks |
| Shutdown hook chạy hai lần hoặc dừng lỗi | Framework và custom hook tranh ownership | Stack/exception logs, lifecycle code | Một resource owner; idempotent cleanup |

### 18.1. Triệu chứng “đã nhận SIGTERM nhưng vẫn không thoát”

Nếu Java có log bắt đầu shutdown nhưng process còn sống đến mốc kill:

1. Tìm thread vẫn sống bằng thread dump có kiểm soát, xem stack và tên thread.
2. Kiểm tra DB/HTTP client I/O có timeout không; SDK close có đang chờ vô hạn không.
3. Xem Servlet async tasks, blocking upload, WebSocket, scheduler hoặc message consumer.
4. Phân biệt task đang **thực hiện công việc hợp lệ** nhưng deadline quá ngắn với task đã deadlock/leak.
5. Đảm bảo shutdown hook không tự chặn vô thời hạn hoặc chờ một condition chỉ có thread đã stop mới phát tín hiệu.
6. Điều chỉnh code/lifecycle trước; chỉ tăng termination grace nếu yêu cầu nghiệp vụ và tính toán capacity cho phép.

Đừng giải quyết bằng cách đặt `terminationGracePeriodSeconds` hàng giờ chỉ để giữ một background worker vô hạn. Một node không thể được thay trong incident sẽ ảnh hưởng availability cả cụm.

### 18.2. Triệu chứng “shutdown logs bình thường nhưng request vẫn lỗi”

Nếu Java đã stop gọn mà edge vẫn có `502`/`503` khi rollout, nguyên nhân có thể nằm **ngoài ứng dụng**:

- Ingress/LB còn connection tới Pod cũ.
- Readiness endpoint bị rút quá muộn hoặc chưa propagate.
- Client retry chưa được cấu hình hoặc application endpoints không idempotent.
- Hạ tầng thiếu ready replicas trong quá trình rollout.
- Health checks quá nặng làm backend flapping hoặc scale-down quá nhanh.

Cần correlate request IDs, LB target statuses, readiness/EndpointSlice events và app shutdown timeline. Không chỉ nhìn một dòng “Tomcat stopped” rồi kết luận deployment an toàn.

## 19. Bảo mật và tính đúng đắn khi stop process

Một thiết kế foreground đúng có thể vẫn không an toàn nếu những điều kiện khác chưa được kiểm soát.

### 19.1. Chạy không có quyền root

- Dùng UID/GID được phê duyệt, giữ read-only code/secret files.
- Chỉ mount thư mục ghi cần thiết cho Tomcat `temp/`, `work/`, logs và upload staging.
- Không chmod 777 toàn bộ `CATALINA_HOME` hoặc cho container truy cập Docker socket.
- Dùng restricted service account/NetworkPolicy và hạn chế Linux capabilities.
- Kiểm tra volume mounts có chủ sở hữu phù hợp với non-root UID.
- Không mở Tomcat shutdown port, Manager hoặc JMX công khai để phục vụ stop control.

### 19.2. Không lộ secrets khi ghi shutdown logs

Shutdown code và health endpoints không nên in full environment, request headers, Authorization tokens, DB passwords hoặc session IDs để “debug”. Heap/thread dumps có thể chứa dữ liệu người dùng và secrets; chỉ thu thập có quyền, lưu an toàn và đặt retention.

### 19.3. Shutdown không đồng nghĩa mọi tác dụng phụ đã được hoàn tất

Nếu client không nhận response do node bị kill, một giao dịch có thể **đã commit ở database**. Retry lại mà không có idempotency có thể tạo bản ghi hoặc thanh toán trùng. Vì vậy:

- Dùng transaction boundaries rõ và key định danh request nghiệp vụ.
- Thiết kế retry/backoff có giới hạn; chỉ retry unsafe methods khi có idempotency contract.
- Dùng durable message/outbox/job checkpoint khi có công việc cần sống qua restart.
- Tách trạng thái HTTP connection khỏi trạng thái đã commit của business operation.
- Khi forced stop, có quy trình reconciliation và kiểm toán side effects.

Khi chạy với autoscaling, node drain, rolling updates, OOM hoặc host failure là sự kiện **có thể xảy ra thường xuyên**, không được thiết kế như ngoại lệ không bao giờ xảy ra.

## 20. Tình huống production: `tail -f` khiến restart policy không phát hiện crash

Giả sử team đóng gói WAR và dùng:

~~~dockerfile
CMD ["sh", "-c", "catalina.sh start && tail -f /usr/local/tomcat/logs/catalina.out"]
~~~

Trong một đợt tải lớn, JVM Tomcat bị OOM và thoát. `tail` vẫn chạy, Docker báo container “Up”, trong khi health endpoint không trả lời, ingress bắt đầu ghi `502`.

Điều tra:

1. `docker top` cho thấy PID 1 là shell/tail, không còn JVM.
2. `docker logs` không có thông tin shutdown rõ và container exit code chưa thay đổi.
3. Restart policy không kích hoạt vì main process chưa thoát.
4. Đội vận hành phải restart bằng tay và sau đó ứng dụng hoạt động tạm thời.

**Sửa:** chuyển thành foreground `CMD ["catalina.sh","run"]` với entrypoint forward signal đúng, thêm liveness/readiness theo khả năng thực tế của app, quản lý JVM/container memory, rồi kiểm thử OOM/crash trên staging. Không giữ một `tail` để chứng minh container “healthy”.

**Xác minh sau sửa:** JVM exit khiến container exit; logs có thể được thu thập; restart behavior phù hợp policy; user impact giảm và alert phát hiện sự cố sớm. Dù vậy, vẫn phải sửa nguyên nhân OOM chứ không chỉ thay CMD.

## 21. Tình huống production: Kubernetes rollout cắt request ở 30 giây

Giả sử một dịch vụ Spring Boot + embedded Tomcat xử lý job export có thể chạy 45 giây. Pod được cấu hình:

~~~yaml
terminationGracePeriodSeconds: 30
~~~

Trong khi:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=60s
~~~

Khi rollout, Pod nhận stop signal và Boot bắt đầu đợi các request. Nhưng ở khoảng 30 giây từ lúc termination bắt đầu (có thể bao gồm preStop), kubelet/runtime có thể buộc kill process. Một số client nhận response bị cắt, còn export đang ghi file tạm.

**Cách giải quyết không chỉ là tăng một con số:**

1. Đo request duration distribution và loại request 45 giây đó có nên là synchronous endpoint không.
2. Nếu cần xử lý dài, chuyển sang asynchronous export job với durable state, trả job ID và cho client poll/download sau.
3. Nếu vẫn cần synchronous, điều chỉnh graceful deadline, Pod grace và LB draining **cùng nhau**, chừa margin.
4. Dọn/quarantine file tạm và bảo đảm job không bị xử lý trùng sau restart.
5. Kiểm tra readiness, ingress target removal, in-flight requests và client retry strategy.
6. Test rollout/staging có tải thực, đo error ratio/p99 và verify completeness của file export.
7. Có canary/rollback nếu request termination behavior xấu đi.

Một request HTTP còn chạy 45 giây trên một node đang bị loại bỏ có thể được cho hoàn tất nếu deadline và hệ thống đủ điều kiện; nhưng nếu quá lâu, kiến trúc durable async thường linh hoạt hơn.

## 22. Checklist trước khi đưa Tomcat container lên production

### A. Process và startup

- [ ] Main command là `catalina.sh run` hoặc `java -jar` tương ứng, không phải `startup.sh`/`catalina.sh start` rồi tail log.
- [ ] Đã kiểm tra thực tế PID 1/child process bằng công cụ runtime, không chỉ đọc Dockerfile.
- [ ] Wrapper script dùng `exec` hoặc có supervisor/init được kiểm chứng để forward signal và reap children.
- [ ] Không có `nohup`/background daemon vô tình che việc Java process đã chết.
- [ ] Image có version/digest được kiểm duyệt và được scan trước release.
- [ ] Cổng, bind address, quyền non-root, temp/log directories được cấu hình phù hợp.

### B. Signal và deadline

- [ ] Stop signal hiệu lực được xác minh (thường là SIGTERM trên Linux).
- [ ] Đã kiểm chứng JVM/Tomcat nhận signal và thực thi shutdown lifecycle.
- [ ] Docker/Compose stop grace hoặc Kubernetes termination grace đủ theo số đo.
- [ ] Nếu có preStop, đã đo tác động vào budget chung và endpoint propagation.
- [ ] Các task/SDK/HTTP/JDBC clients app-owned có cleanup với timeout hữu hạn.
- [ ] Không dựa vào shutdown hooks cho SIGKILL/OOMKill hoặc sự cố mất điện.

### C. Readiness và draining

- [ ] Startup, liveness và readiness probes có endpoint đúng và semantics rõ ràng.
- [ ] Liveness không restart toàn bộ fleet vì một dependency shared tạm lỗi.
- [ ] LB/Ingress/EndpointSlice propagation và old keep-alive connections được thử trong rollout.
- [ ] Request in-flight có deadline, retry và idempotency contract phù hợp.
- [ ] WebSocket/SSE có reconnect/resume/backoff; không đợi connection sống vô hạn.
- [ ] Stateful sessions được xử lý theo kiến trúc HA, không giả định node cũ sống mãi.
- [ ] Background message consumers không tiếp tục nhận việc mới sau drain.

### D. Monitoring và kiểm chứng

- [ ] Có startup/shutdown logs với timestamp, build ID và instance metadata.
- [ ] Container exit code, OOMKilled, restarts và Kubernetes termination events có monitoring.
- [ ] Có edge HTTP error/latency SLIs, Tomcat worker/connection metrics và JVM memory/GC.
- [ ] Đã thử `docker stop`, rollout và request chậm trên staging, có PASS/FAIL rõ.
- [ ] Đã thử forced termination/fault injection ở môi trường được phép để kiểm chứng recovery.
- [ ] Logs/JFR/thread dumps bảo vệ secrets và có retention phù hợp.
- [ ] Có canary/rollback plan và runbook cho SIGTERM không tới Java, stop timeout và forced kill.
- [ ] Sau rollout, xác minh kết quả nghiệp vụ và user-facing SLO, không chỉ Pod status “Running”.

## Kết luận

**Chạy Tomcat foreground là điều kiện nền tảng để container runtime quản lý đúng vòng đời của Java process.** Với Tomcat standalone, thường dùng `catalina.sh run`; với Tomcat nhúng trong Spring Boot hoặc executable JAR, dùng `java -jar`. Tránh `startup.sh`, `catalina.sh start` kết hợp `tail -f`, và shell wrappers không dùng `exec` hoặc không forward signal đúng.

Trong Linux containers, **PID 1** là điểm nhận stop signal; Docker/Kubernetes thường gửi **SIGTERM** rồi buộc dừng bằng **SIGKILL** nếu vượt grace period. Để graceful shutdown thực sự hữu ích, cần đồng bộ **Tomcat/Boot shutdown lifecycle**, readiness/endpoint draining, termination deadline, HTTP in-flight handling, session/WebSocket strategy và cleanup của SDK/background jobs. Không một cấu hình đơn lẻ nào bảo đảm không mất request khi node bị xóa.

Một hệ thống sẵn sàng production phải chứng minh qua kiểm thử rằng **signal đến đúng JVM, process kết thúc trong deadline, không để lại tác dụng phụ bất ngờ và traffic của người dùng được phục hồi an toàn sau rollout hoặc crash**. Đó mới là mục tiêu của foreground execution và truyền tín hiệu dừng trong Apache Tomcat container.





