# Phối hợp SIGTERM hoặc tín hiệu nền tảng với việc dừng ứng dụng

Một tiến trình Java chạy trong production không chỉ cần biết cách khởi động mà còn phải dừng đúng cách khi hệ điều hành, container runtime hoặc nền tảng điều phối yêu cầu kết thúc. Nếu tiến trình bị kết thúc ngay lập tức, ứng dụng có thể bỏ dở request đang xử lý, mất dữ liệu chưa ghi, không đóng kết nối hoặc không flush log và telemetry.

Trên hệ thống Unix-like, SIGTERM là tín hiệu kết thúc thông thường mà trình quản lý tiến trình gửi trước khi buộc tiến trình dừng. JVM có cơ chế shutdown hook để ứng dụng thực hiện một quy trình dọn dẹp khi VM bắt đầu kết thúc có trật tự. Để cơ chế này hoạt động đáng tin cậy, ứng dụng cần phối hợp với readiness, cân bằng tải, thời gian chờ của nền tảng và giới hạn thời gian shutdown.

Mục tiêu của graceful shutdown là ngừng nhận công việc mới, cho công việc đang chạy một khoảng thời gian hoàn tất, đóng tài nguyên theo thứ tự và kết thúc trước khi nền tảng buộc tiến trình dừng.

## 1. Phân biệt yêu cầu dừng và việc tiến trình thực sự kết thúc

Một yêu cầu dừng có thể đến từ nhiều nguồn:

- Người vận hành dừng dịch vụ hoặc gửi tín hiệu từ hệ điều hành.
- Container runtime dừng container.
- Orchestrator thay thế Pod hoặc thu hẹp số replica.
- Service manager khởi động lại dịch vụ sau khi cập nhật.
- Ứng dụng gọi System.exit sau khi hoàn tất công việc.

Các nguồn này có thể kích hoạt cùng một quy trình shutdown trong JVM, nhưng cách gửi yêu cầu, thời gian chờ và hành vi cưỡng chế phụ thuộc nền tảng.

| Cơ chế | Ý nghĩa | Có cơ hội chạy shutdown hook? |
|---|---|---|
| SIGTERM trên hệ thống Unix-like | Yêu cầu tiến trình kết thúc | Thông thường có, nếu JVM nhận và xử lý tín hiệu theo cơ chế shutdown |
| SIGINT, thường từ Ctrl+C | Yêu cầu ngắt tiến trình | Thông thường có |
| System.exit(status) | Yêu cầu JVM kết thúc có trật tự | Có |
| Runtime.exit(status) | Tương đương yêu cầu kết thúc VM | Có |
| Luồng non-daemon cuối cùng kết thúc | Không còn luồng non-daemon giữ VM sống | JVM thực hiện shutdown |
| Runtime.halt(status) | Dừng VM ngay lập tức | Không |
| SIGKILL | Hệ điều hành buộc tiến trình kết thúc | Không thể bắt hoặc xử lý bằng Java |

SIGTERM không có nghĩa là ứng dụng đã dừng. Nó là yêu cầu bắt đầu quá trình kết thúc. JVM cần có thời gian để chạy shutdown hook; ứng dụng cần chủ động hoàn thành các bước dọn dẹp trong khoảng thời gian nền tảng cho phép.

SIGKILL khác căn bản: hệ điều hành kết thúc tiến trình mà không cho JVM chạy mã dọn dẹp. Tương tự, mất điện, kernel panic hoặc lỗi tiến trình nghiêm trọng có thể khiến shutdown hook không chạy. Vì vậy, hook là cơ chế cải thiện khả năng dừng sạch, không phải bảo đảm dữ liệu luôn được ghi thành công.

## 2. JVM xử lý shutdown hook như thế nào?

Java cung cấp API Runtime để đăng ký một thread làm shutdown hook:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> {
        System.out.println("Application is shutting down");
        // Release application resources.
    }, "application-shutdown")
);
~~~

Khi JVM bắt đầu shutdown có trật tự, các hook đã đăng ký được khởi chạy. JVM chờ các hook kết thúc trước khi hoàn tất quá trình shutdown. Những hook khác nhau có thể chạy đồng thời; không có bảo đảm về thứ tự giữa chúng.

Các nguyên tắc quan trọng:

- Đăng ký hook sớm, trước khi ứng dụng bắt đầu nhận traffic hoặc công việc nền.
- Dùng một điểm điều phối shutdown để quy định thứ tự dừng các thành phần phụ thuộc nhau.
- Giữ hook ngắn gọn, có giới hạn thời gian cho thao tác chờ và I/O.
- Không giả định hook của thư viện hoặc framework khác đã chạy trước hook của ứng dụng.
- Không gọi System.exit hoặc Runtime.halt từ bên trong hook để cố kết thúc nhanh hơn.
- Không phụ thuộc vào một thread nền chạy bất đồng bộ sau khi hook kết thúc; JVM có thể kết thúc ngay khi các hook hoàn thành.

Một hook có thể được đăng ký bằng addShutdownHook. Nếu shutdown đã bắt đầu, JVM không cho đăng ký thêm hook; thao tác có thể ném IllegalStateException. Việc gỡ hook bằng removeShutdownHook cũng không thể thực hiện sau khi shutdown đã bắt đầu.

Không nên tạo nhiều hook độc lập cùng đóng các tài nguyên có quan hệ phụ thuộc. Vì các hook chạy đồng thời, thứ tự đóng connection pool, message consumer, server và telemetry exporter có thể không đúng như ứng dụng mong đợi. Một hook điều phối duy nhất giúp thể hiện rõ thứ tự cần thiết.

## 3. Quy trình graceful shutdown của một dịch vụ

Một dịch vụ nhận yêu cầu dừng nên đi qua các bước có thứ tự:

1. **Đánh dấu không còn sẵn sàng:** readiness endpoint trả về trạng thái không nhận traffic mới.
2. **Ngừng nhận công việc mới:** dừng accept kết nối mới, ngừng lấy message hoặc từ chối tác vụ mới.
3. **Drain công việc đang chạy:** chờ request, transaction hoặc message đang xử lý hoàn tất trong thời gian cho phép.
4. **Xử lý phần việc còn lại:** khi hết thời gian drain, hủy hoặc rollback phần việc chưa hoàn tất theo chính sách của ứng dụng.
5. **Đóng tài nguyên:** đóng server, consumer, connection pool, executor, file và các tài nguyên khác theo thứ tự.
6. **Flush dữ liệu quan sát:** hoàn tất việc ghi log, metric hoặc trace trong giới hạn thời gian.
7. **Kết thúc tiến trình:** để JVM hoàn tất shutdown hook và thoát với mã trạng thái phù hợp.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Nền tảng gửi SIGTERM"] --> B["JVM bắt đầu shutdown"]
    B --> C["Shutdown hook bắt đầu"]
    C --> D["Đánh dấu readiness = false"]
    D --> E["Ngừng nhận công việc mới"]
    E --> F["Drain request / message đang xử lý"]
    F --> G{"Hoàn tất trong thời gian cho phép?"}
    G -- "Có" --> H["Đóng tài nguyên"]
    G -- "Không" --> I["Hủy hoặc rollback công việc còn lại"]
    I --> H
    H --> J["Flush log và telemetry"]
    J --> K["Hook kết thúc"]
    K --> L["JVM kết thúc"]
~~~

Không phải ứng dụng nào cũng có đủ các bước trên. Một batch job có thể không có readiness hay HTTP server; một consumer có thể cần dừng polling và hoàn tất message hiện tại. Hãy điều chỉnh quy trình theo loại công việc, nhưng luôn xác định rõ thời điểm ngừng nhận việc mới và giới hạn thời gian chờ.

### 3.1. Readiness và liveness có vai trò khác nhau

Readiness trả lời câu hỏi: tiến trình có sẵn sàng nhận công việc mới không? Liveness trả lời câu hỏi: tiến trình còn hoạt động và có khả năng tiếp tục chạy không?

Khi shutdown bắt đầu:

- Readiness nên chuyển sang false để nền tảng ngừng đưa traffic mới đến instance.
- Liveness không nhất thiết phải chuyển false ngay lập tức. Nếu liveness thất bại quá sớm, nền tảng có thể khởi động lại hoặc kết thúc container theo chính sách riêng.
- Ứng dụng vẫn phải tự ngừng nhận request mới, vì cập nhật trạng thái readiness và việc các bộ cân bằng tải ngừng gửi traffic không diễn ra tức thời.

Đánh dấu readiness không thay thế cho việc đóng listener hoặc từ chối request mới. Hai bước này bổ trợ nhau: readiness giúp hệ thống điều phối traffic, còn ứng dụng kiểm soát trực tiếp việc nhận công việc.

### 3.2. Drain request và message

Với HTTP server, drain có thể gồm việc từ chối kết nối mới, cho request đang chạy hoàn tất và đóng keep-alive connection theo chính sách server. Với message consumer, drain thường gồm dừng polling, xử lý xong message hiện tại, commit acknowledgment hoặc rollback theo semantics của hệ thống.

Không nên xác nhận một message đã xử lý thành công trước khi công việc và dữ liệu liên quan được lưu bền vững. Nếu nền tảng buộc dừng trước khi xử lý hoàn tất, message có thể được gửi lại; consumer cần có cơ chế idempotency hoặc xử lý trùng phù hợp.

## 4. Viết shutdown hook có kiểm soát trong Java

Ví dụ sau minh họa một điểm điều phối duy nhất. Interface ApplicationLifecycle đại diện cho các thao tác mà HTTP server, worker hoặc framework cung cấp:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

interface ApplicationLifecycle {
    void start();
    void markNotReady();
    void stopAcceptingNewWork();
    boolean awaitInFlight(Duration timeout) throws InterruptedException;
    void cancelOutstandingWork();
    void closeResources();
}

public final class ShutdownCoordinator {
    private final AtomicBoolean stopping = new AtomicBoolean(false);
    private final ApplicationLifecycle application;

    public ShutdownCoordinator(ApplicationLifecycle application) {
        this.application = application;
    }

    public void registerHook() {
        Runtime.getRuntime().addShutdownHook(
            new Thread(this::shutdown, "application-shutdown")
        );
    }

    private void shutdown() {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        runStep("mark-not-ready", application::markNotReady);
        runStep("stop-accepting", application::stopAcceptingNewWork);

        try {
            boolean drained = application.awaitInFlight(Duration.ofSeconds(20));
            if (!drained) {
                runStep("cancel-outstanding", application::cancelOutstandingWork);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            runStep("cancel-outstanding", application::cancelOutstandingWork);
        } catch (RuntimeException e) {
            System.err.println("Shutdown step failed: drain: " + e);
            runStep("cancel-outstanding", application::cancelOutstandingWork);
        }

        runStep("close-resources", application::closeResources);
    }

    private static void runStep(String name, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException e) {
            System.err.println("Shutdown step failed: " + name + ": " + e);
        }
    }
}
~~~

Đoạn mã dùng AtomicBoolean để tránh chạy quy trình dừng nhiều lần nếu ứng dụng có thêm đường gọi shutdown chủ động. Mỗi bước được xử lý riêng để lỗi ở một bước không ngăn các bước đóng tài nguyên phía sau.

Trong ứng dụng thực tế, các thao tác như markNotReady, stopAcceptingNewWork và closeResources cần có hành vi xác định, an toàn khi gọi lặp và có timeout nếu chúng thực hiện I/O. Ví dụ chỉ đặt timeout cho awaitInFlight là chưa đủ nếu closeResources có thể chờ vô hạn.

Đăng ký hook trước khi bắt đầu phục vụ:

~~~java
ApplicationLifecycle application = createApplication();

ShutdownCoordinator shutdown = new ShutdownCoordinator(application);
shutdown.registerHook();

application.start();
~~~

Ví dụ trên tập trung vào cấu trúc điều phối; cách chờ vòng đời của main thread và cách khởi chạy server phụ thuộc framework. Nếu main kết thúc ngay sau application.start trong khi service cần tiếp tục nhận traffic, ứng dụng phải có cơ chế giữ tiến trình sống cho đến khi nhận yêu cầu dừng.

## 5. Phối hợp với thời gian chờ của nền tảng

Container runtime và orchestrator thường cho tiến trình một khoảng thời gian để dừng sạch. Hết khoảng thời gian đó, nền tảng có thể gửi SIGKILL.

Vì vậy, thời gian shutdown của ứng dụng phải nằm trong ngân sách kết thúc do nền tảng cấp:

~~~text
Thời gian grace của nền tảng
    - thời gian preStop / bước chuẩn bị
    - thời gian propagation để ngừng traffic
    - thời gian drain request hoặc message
    - thời gian đóng tài nguyên và flush log
    - khoảng dự phòng
    = ngân sách còn lại cho ứng dụng
~~~

Ví dụ nếu nền tảng cho 30 giây tổng cộng, không nên cấu hình drain 30 giây rồi mới bắt đầu đóng tài nguyên. Thời gian thực tế phải dành chỗ cho các bước khác và cho độ trễ của hệ thống.

Các timeout nên có quan hệ rõ ràng:

- Timeout drain nhỏ hơn ngân sách shutdown tổng.
- Timeout cho mỗi thao tác mạng hoặc đóng tài nguyên phải hữu hạn.
- Khi hết timeout, ứng dụng có hành vi dự phòng đã định nghĩa: hủy request, rollback transaction, bỏ metric không quan trọng hoặc kết thúc với mã lỗi.
- Nền tảng phải có một khoảng dự phòng để gửi SIGKILL nếu ứng dụng bị treo.

Không thể bảo đảm mọi request hoàn tất nếu thời gian xử lý dài hơn grace period. Với công việc cần độ bền cao, hãy lưu tiến độ hoặc thiết kế khả năng tiếp tục sau khi khởi động lại thay vì dựa hoàn toàn vào thời gian drain.

## 6. SIGTERM trong container và Kubernetes

### 6.1. Đảm bảo Java nhận được tín hiệu

Trong container, tiến trình PID 1 có vai trò đặc biệt. Nếu shell làm PID 1 và khởi chạy Java như một tiến trình con mà không chuyển tiếp tín hiệu đúng cách, Java có thể không nhận được SIGTERM như dự kiến.

Nên dùng exec form cho ENTRYPOINT:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/opt/service/service.jar"]
~~~

Nếu cần wrapper script, hãy thay shell bằng tiến trình Java bằng exec:

~~~sh
#!/usr/bin/env sh
set -eu
exec java -jar /opt/service/service.jar
~~~

Tránh shell form nếu wrapper không xử lý và chuyển tiếp tín hiệu đúng cách:

~~~dockerfile
ENTRYPOINT java -jar /opt/service/service.jar
~~~

Với shell form, Docker có thể chạy lệnh qua shell trung gian. Tín hiệu gửi đến PID 1 có thể không được chuyển tiếp như mong đợi đến tiến trình Java. Nếu bắt buộc dùng shell để chuẩn bị môi trường, script cần kết thúc bằng exec để Java trở thành tiến trình thay thế.

### 6.2. Vòng đời kết thúc Pod trong Kubernetes

Khi Pod bị xóa hoặc cần kết thúc, Kubernetes thực hiện quy trình termination theo cấu hình Pod và node:

- Bắt đầu khoảng thời gian termination grace.
- Chạy lifecycle hook preStop nếu được cấu hình; thời gian hook này được tính trong grace period.
- Container runtime gửi tín hiệu kết thúc (thông thường SIGTERM) đến tiến trình chính trong container.
- Kubelet chờ tiến trình kết thúc trong thời gian còn lại.
- Khi hết grace period, tiến trình còn chạy có thể bị kết thúc bằng SIGKILL.

Giá trị terminationGracePeriodSeconds mặc định thường là 30 giây nếu không được cấu hình khác. Hãy xác nhận cấu hình thực tế của workload; không nên giả định mọi Pod đều có cùng ngân sách shutdown.

Một lifecycle preStop hook có thể gọi endpoint nội bộ để yêu cầu ứng dụng chuyển sang trạng thái draining. Tuy nhiên, không nên dùng preStop để tiêu thụ hết grace period rồi mới mong JVM có thời gian chạy shutdown hook. Hãy tính thời gian của preStop, propagation của readiness và thời gian drain vào cùng một ngân sách.

Ví dụ cấu hình rút gọn:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: service
      image: example/service:1.2.3
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "wget -q -O- http://127.0.0.1:8080/internal/drain || true"]
~~~

Đây chỉ là ví dụ minh họa. Endpoint drain phải được ứng dụng triển khai và bảo vệ phù hợp; lệnh trong container cần có công cụ tương ứng. Nếu ứng dụng đã xử lý SIGTERM bằng shutdown hook, preStop không nhất thiết phải lặp lại toàn bộ quy trình.

### 6.3. Kiểm tra hành vi khi dừng container

Có thể kiểm tra trong môi trường thử nghiệm:

~~~shell
docker stop --time 45 service-container
~~~

Lệnh yêu cầu Docker dừng container và cho tối đa 45 giây trước khi buộc kết thúc. Cần quan sát log ứng dụng để xác nhận hook chạy, readiness chuyển trạng thái, công việc đang xử lý được drain và tài nguyên được đóng.

Với Kubernetes, kiểm tra sự kiện và log trong quá trình xóa Pod:

~~~shell
kubectl describe pod <pod-name>
kubectl logs <pod-name> --timestamps
~~~

Nếu container đã bị thay thế, có thể cần dùng tùy chọn xem log của container trước đó khi runtime còn giữ log. Hãy kiểm tra grace period thực tế, preStop, readiness probe và cách container nhận tín hiệu.

## 7. Phối hợp với systemd và service manager

Trên Linux, systemd thường yêu cầu dịch vụ dừng bằng SIGTERM rồi chờ trong thời gian TimeoutStopSec đã cấu hình. Nếu tiến trình chưa kết thúc khi timeout hết, systemd có thể gửi tín hiệu cưỡng chế theo cấu hình KillMode và SendSIGKILL.

Ví dụ unit file rút gọn:

~~~ini
[Service]
Type=simple
WorkingDirectory=/opt/service
ExecStart=/opt/service/bin/start.sh
KillSignal=SIGTERM
TimeoutStopSec=45s
Restart=on-failure
~~~

Các thuộc tính có ý nghĩa:

- ExecStart xác định cách khởi động dịch vụ.
- KillSignal xác định tín hiệu dùng khi yêu cầu dừng.
- TimeoutStopSec đặt thời gian systemd chờ quá trình dừng.
- Restart quyết định chính sách khởi động lại theo kết quả thoát.

Hành vi cụ thể còn phụ thuộc KillMode, ExecStop, service type và các tùy chọn unit khác. Nếu có ExecStop, cần tính thời gian thực thi lệnh này trong quy trình dừng. Đừng để script ExecStop và shutdown hook cùng đóng tài nguyên theo hai đường không đồng bộ.

Khi triển khai Java trực tiếp dưới systemd, nên để tiến trình Java là tiến trình dịch vụ được giám sát. Nếu dùng wrapper, wrapper cần chuyển tiếp tín hiệu hoặc dùng exec.

## 8. Xử lý timeout và công việc chưa hoàn tất

Graceful shutdown là một quy trình có deadline, không phải chờ vô hạn. Khi hết thời gian, ứng dụng cần quyết định cách xử lý phần việc còn lại.

| Loại công việc | Cách xử lý khi hết thời gian drain |
|---|---|
| HTTP request đang chạy | Cho hoàn tất nếu còn thời gian; sau deadline thì hủy hoặc trả lỗi phù hợp |
| Message chưa acknowledge | Không acknowledge; để broker gửi lại theo chính sách |
| Transaction chưa commit | Rollback nếu có thể; không báo thành công khi chưa commit |
| Batch job | Lưu checkpoint để tiếp tục sau khi khởi động lại |
| Scheduled task | Ngừng lên lịch mới và quyết định có chờ tác vụ hiện tại hay không |
| Log/telemetry buffer | Flush trong thời gian hữu hạn; ưu tiên dữ liệu cần thiết |

Cần phân biệt timeout của ứng dụng với timeout của nền tảng. Nếu ứng dụng đặt drain 60 giây nhưng container chỉ được cấp 30 giây, nền tảng có thể gửi SIGKILL trước khi drain kết thúc. Cấu hình timeout của ứng dụng phải nhỏ hơn ngân sách nền tảng với khoảng dự phòng hợp lý.

Đối với công việc ghi dữ liệu, nên dùng transaction, checkpoint, idempotency key hoặc cơ chế retry phù hợp. Shutdown hook không thể thay thế các bảo đảm nhất quán dữ liệu của hệ thống lưu trữ.

## 9. Các lỗi thường gặp khi xử lý tín hiệu dừng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy log shutdown hook | SIGKILL, tiến trình bị crash, hook chưa đăng ký hoặc Java không nhận tín hiệu | Kiểm tra exit code, log container, PID 1 và command line |
| Java không dừng sau SIGTERM | Hook chờ vô hạn hoặc tác vụ đóng tài nguyên bị block | Đo thời gian từng bước, đặt timeout cho I/O |
| Container bị SIGKILL | Shutdown vượt termination grace period | So sánh thời gian drain với grace period và preStop |
| Request bị lỗi khi rollout | Readiness chưa chuyển false hoặc server vẫn nhận request mới | Kiểm tra readiness, listener và load balancer |
| Message bị xử lý trùng | Consumer bị dừng trước acknowledgment hoặc broker gửi lại | Kiểm tra semantics ack, idempotency và transaction |
| Một số tài nguyên chưa đóng | Các shutdown hook độc lập chạy không theo thứ tự | Gom điều phối vào một hook và quy định thứ tự |
| Java không nhận SIGTERM trong container | Shell hoặc tiến trình trung gian giữ PID 1 và không chuyển tiếp tín hiệu | Kiểm tra ENTRYPOINT, process tree và dùng exec form |

Trên HotSpot Unix-like, SIGQUIT thường được dùng để yêu cầu thread dump và không phải tín hiệu graceful shutdown thông thường. Đừng dùng SIGQUIT thay cho SIGTERM trong script dừng dịch vụ nếu mục tiêu là kết thúc tiến trình.

Tùy chọn JVM -Xrs làm giảm việc JVM sử dụng một số tín hiệu hệ điều hành. Khi dùng tùy chọn này, hành vi xử lý tín hiệu và shutdown hook có thể khác so với mặc định; chỉ bật khi đã hiểu tác động trên đúng nền tảng và đã kiểm thử quy trình dừng.

## 10. Kiểm thử graceful shutdown

Không nên chỉ kiểm thử rằng tiến trình có thoát. Cần xác nhận các điều kiện nghiệp vụ và vận hành:

1. Khởi động dịch vụ với đúng image, JVM options và grace period như production.
2. Gửi một request hoặc message có thời gian xử lý đủ dài để quan sát drain.
3. Gửi SIGTERM đến đúng tiến trình Java hoặc dùng lệnh dừng container.
4. Xác nhận readiness chuyển false và hệ thống ngừng gửi việc mới.
5. Xác nhận công việc đang chạy hoàn tất hoặc được xử lý theo deadline.
6. Xác nhận connection pool, consumer, executor và tài nguyên được đóng.
7. Xác nhận log/telemetry quan trọng được flush.
8. Đo thời gian từ lúc nhận tín hiệu đến lúc tiến trình thoát; kết quả phải nằm trong grace period với khoảng dự phòng.
9. Kiểm tra exit code và log để phân biệt kết thúc bình thường với bị nền tảng cưỡng chế.

Trên Linux có thể gửi tín hiệu trực tiếp trong môi trường thử nghiệm:

~~~shell
kill -TERM <pid>
~~~

Sau đó kiểm tra tiến trình và log. Không nên thử SIGKILL như một cách kiểm tra hook; SIGKILL được thiết kế để kết thúc ngay và không chạy mã Java. Nếu muốn kiểm thử timeout cưỡng chế, hãy thực hiện riêng trong môi trường có thể chấp nhận mất công việc thử nghiệm.

Các tình huống cần kiểm thử thêm:

- Hook được gọi khi service chưa hoàn tất startup.
- Một bước đóng tài nguyên ném exception.
- Drain vượt timeout.
- Tiến trình nhận yêu cầu shutdown lặp lại.
- Nền tảng gửi tín hiệu khi ứng dụng đang có tải cao.
- Pod bị xóa khi preStop đang chạy.
- Một dependency bên ngoài không phản hồi khi ứng dụng đóng kết nối.

Kết quả kiểm thử nên được lưu cùng cấu hình triển khai: thời gian grace, timeout drain, phiên bản ứng dụng và phiên bản runtime. Nhờ vậy, thay đổi timeout hoặc JDK có thể được đánh giá lại một cách có căn cứ.

## 11. Ghi nhớ

- SIGTERM là yêu cầu kết thúc có trật tự; JVM thường khởi chạy shutdown hook khi nhận tín hiệu này trên nền tảng Unix-like.
- Shutdown hook chạy khi JVM bắt đầu shutdown có trật tự; các hook chạy đồng thời và không có thứ tự bảo đảm.
- SIGKILL, Runtime.halt và sự cố hệ thống không cho ứng dụng cơ hội chạy shutdown hook.
- Quy trình dừng nên đánh dấu không sẵn sàng, ngừng nhận việc mới, drain công việc đang chạy, đóng tài nguyên và flush dữ liệu quan trọng.
- Grace period của container hoặc service manager là ngân sách tổng; preStop, drain và cleanup đều tiêu thụ thời gian trong ngân sách đó.
- Trong container, dùng exec-form ENTRYPOINT hoặc wrapper kết thúc bằng exec để Java nhận tín hiệu trực tiếp.
- Thiết kế shutdown idempotent, có timeout, có hành vi dự phòng và kiểm thử bằng SIGTERM trong môi trường tương tự production.

Khi một ứng dụng Java bị kết thúc trong quá trình rollout hoặc bảo trì, hãy đối chiếu tín hiệu nền tảng gửi, tiến trình nhận tín hiệu, thời gian grace còn lại và từng bước shutdown. Những bằng chứng này cho biết ứng dụng đã dừng sạch, vượt timeout hay bị kết thúc cưỡng chế.

