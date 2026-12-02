# ARMS và APM cho ứng dụng Java trên Alibaba Cloud

## 1. Mục tiêu học tập và bối cảnh

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng, triển khai và vận hành ứng dụng trên Alibaba Cloud, từ ECS, VPC, OSS, cơ sở dữ liệu đến container, phân quyền, giám sát và kiểm soát chi phí. Bài này thuộc chương **Quan sát hệ thống**, tập trung vào **ARMS và APM cho ứng dụng Java**: cách thu thập tín hiệu về hiệu năng, nhận diện điểm nghẽn và xử lý sự cố trong ứng dụng Spring Boot chạy trên ECS hoặc Container Service for Kubernetes (ACK).

Sau bài học, người học có thể:

1. Phân biệt **Application Performance Monitoring (APM)** với việc chỉ theo dõi CPU/RAM hoặc xem log.
2. Giải thích quan hệ giữa **Application Real-Time Monitoring Service (ARMS)**, **Application Monitoring**, **Managed Service for OpenTelemetry**, Prometheus và Simple Log Service (SLS).
3. Kết nối ứng dụng Java/Spring Boot vào ARMS bằng Java agent thủ công hoặc tự động trong ACK.
4. Đọc latency, throughput, error rate, JVM metrics, application topology và distributed trace.
5. Xây dựng một quy trình từ cảnh báo đến tìm nguyên nhân, đồng thời lưu ý quyền truy cập, dữ liệu nhạy cảm, chi phí và tác động hiệu năng.

**Tình huống xuyên suốt:** hệ thống thương mại điện tử có `api-gateway`, `order-service`, `inventory-service` và cơ sở dữ liệu. Khách hàng phản ánh thao tác đặt hàng đôi khi mất hơn 2 giây. Hệ thống ECS/ACK vẫn báo CPU bình thường. Cần xác định lỗi nằm ở lớp HTTP, gọi dịch vụ tồn kho, truy vấn SQL, JVM hay mạng.

## 2. APM là gì và tại sao Java cần APM?

Theo dõi hạ tầng trả lời: *máy còn tài nguyên không?* APM trả lời: *giao dịch cụ thể chậm hoặc lỗi ở đâu, liên quan dịch vụ nào và ảnh hưởng người dùng ra sao?*

| Tín hiệu | Ví dụ | Giá trị khi điều tra |
| --- | --- | --- |
| Metrics | Số yêu cầu/giây, p95 latency, tỷ lệ lỗi, GC pause | Xác định **khi nào**, **mức độ** và **xu hướng** sự cố |
| Traces | Một yêu cầu đi qua gateway → order → inventory → DB | Xác định **đường đi và công đoạn tốn thời gian** |
| Logs | Exception, mã đơn hàng giả lập, ngữ cảnh nghiệp vụ | Giải thích **chi tiết lỗi**; cần gắn với trace ID nếu muốn tìm nhanh |
| Profiling/JVM | Heap, GC, thread, CPU profile | Xác định nút thắt thực thi trong JVM, nếu tính năng và agent hỗ trợ |

Ba trụ cột quan sát phổ biến là **metrics, traces, logs**. Profiling bổ sung góc nhìn mã nguồn và runtime. Không có một tín hiệu nào đủ cho mọi sự cố: RAM thấp không loại trừ chậm I/O, một log lỗi không cho thấy dịch vụ phía trước đã chờ bao lâu, và một trace được lấy mẫu không thay thế đầy đủ số liệu tổng hợp.

### 2.1. RED và JVM/USE

Với endpoint hoặc dịch vụ, bộ chỉ số **RED** thường hữu ích:

- **Rate:** lưu lượng, ví dụ số yêu cầu/giây (RPS/QPS).
- **Errors:** số hoặc tỷ lệ yêu cầu thất bại, cần thống nhất cách định nghĩa thất bại (HTTP 5xx, exception, timeout, lỗi nghiệp vụ...).
- **Duration:** thời gian xử lý yêu cầu, ưu tiên p95/p99 bên cạnh trung bình.

Với tài nguyên, có thể xét **USE** (Utilization, Saturation, Errors) như CPU usage, thread pool bão hòa hoặc lỗi kết nối. Ở Java cần đặc biệt chú ý heap/non-heap, tỷ lệ và thời gian GC, số thread, pool kết nối JDBC, tình trạng deadlock hoặc timeout.

Công thức minh họa, áp dụng cho một cửa sổ quan sát cố định:

```text
error_rate (%) = failed_requests / total_requests * 100
availability (%) = successful_requests / total_requests * 100

Ví dụ: 10.000 yêu cầu, 120 yêu cầu lỗi -> error_rate = 1,2%
```

**Lưu ý:** p95 = 900 ms có nghĩa khoảng 95% quan sát có độ trễ không quá 900 ms trong tập dữ liệu đang xét; nó không có nghĩa 95% request đều mất đúng 900 ms. Đơn vị, cửa sổ thời gian và chính sách lấy mẫu phải thống nhất khi so sánh.

## 3. ARMS trong hệ sinh thái Alibaba Cloud

**ARMS (Application Real-Time Monitoring Service)** là nền tảng quan sát ứng dụng của Alibaba Cloud. Trong đó:

| Thành phần | Vai trò chính | Khi nào chọn |
| --- | --- | --- |
| **ARMS Application Monitoring** | APM cho ứng dụng; agent thu thập topology, API, lỗi, giao dịch chậm, JVM và các khả năng phân tích tùy phiên bản | Java/Spring Boot, Dubbo, ứng dụng cần điều tra hiệu năng chuyên sâu |
| **ARMS Managed Service for OpenTelemetry** | Tiếp nhận, tìm kiếm và phân tích distributed traces theo các giao thức/công cụ mở | Hệ đa ngôn ngữ, dùng OpenTelemetry SDK/Collector, chuẩn hóa trace |
| **Managed Service for Prometheus** | Thu thập và truy vấn time-series metrics, gồm metrics hạ tầng/Kubernetes và ứng dụng | Dashboard/alert theo metrics toàn hệ thống |
| **Simple Log Service (SLS)** | Thu thập, lưu trữ và truy vấn log | Lọc exception, audit và đối chiếu log với trace |
| **Grafana/Alert Management** | Trực quan hóa và điều phối cảnh báo (tùy sản phẩm/thiết lập) | Theo dõi SLI/SLO và chuyển cảnh báo đến người xử lý |

Không đồng nhất *ARMS* với một tệp agent: ARMS là nền tảng/dịch vụ; **Java agent** là thành phần gắn vào JVM để thực hiện *instrumentation*. Cũng không đồng nhất SLS với tracing: log thường là các bản ghi sự kiện, còn trace biểu diễn quan hệ cha–con của các lần gọi.

### 3.1. Luồng dữ liệu điển hình

```mermaid
flowchart LR
  U[Người dùng] --> G[API Gateway]
  G --> O[order-service<br/>Spring Boot]
  O --> I[inventory-service]
  O --> DB[(RDS / MySQL)]
  I --> DB
  O -. Java agent .-> A[ARMS Application Monitoring]
  I -. Java agent .-> A
  G -. Trace context .-> O
  A --> T[Topology / Trace Explorer / APM metrics]
  O -. Application logs .-> S[Simple Log Service]
  I -. Application logs .-> S
  P[Prometheus / Cloud Monitoring] --> M[Metrics & Alerts]
```

Các mũi tên nét đứt chỉ luồng thu thập/tương quan. Chúng **không** khẳng định ARMS tự thu mọi log hoặc mọi metrics của toàn hệ thống; cần bật và cấu hình nguồn dữ liệu tương ứng.

Một yêu cầu tạo đơn thường có một **trace ID** chung, các đoạn công việc là **span**: xử lý HTTP, gọi REST/RPC, truy vấn JDBC... Mỗi span có thời điểm bắt đầu, thời lượng, thuộc tính và quan hệ với span cha. Để thấy trace xuyên suốt, các dịch vụ tham gia cần được instrument và truyền trace context qua giao thức được hỗ trợ.

### 3.2. Hai hướng triển khai

**Hướng A – ARMS Java agent:** instrument tự động nhiều framework bằng cơ chế agent/bytecode, giảm yêu cầu sửa mã nguồn. Phù hợp khi hệ thống tập trung vào Java và muốn có thêm góc nhìn JVM, SQL, profiling theo mức hỗ trợ.

**Hướng B – OpenTelemetry:** chủ động instrument bằng SDK/Java agent/Collector và gửi dữ liệu đến dịch vụ tương thích. Phù hợp khi nhiều ngôn ngữ, cần chuẩn mở hoặc tự tạo span nghiệp vụ. ARMS cũng có thể tiếp nhận trace OpenTelemetry; lựa chọn tùy tính năng cần dùng và mô hình dữ liệu. Tránh bật hai bộ auto-instrumentation trên cùng một JVM khi chưa kiểm tra tương thích, vì có thể phát sinh span/metric trùng lặp và tăng overhead.

## 4. Chuẩn bị triển khai thực tế

Giả sử ứng dụng mẫu:

- Java 17, Spring Boot 3, đóng gói `order-service.jar`.
- Chạy trên ECS Linux hoặc pod trong ACK, gọi REST đến `inventory-service` và JDBC tới RDS MySQL.
- Có quyền xem/cấu hình ARMS phù hợp, quyền cài agent lên nơi ứng dụng chạy, và đường mạng từ runtime đến điểm tiếp nhận dữ liệu theo **region**.
- Có lưu lượng thử nghiệm để tạo request và một môi trường staging trước khi áp dụng production.

**Kiểm tra tương thích:** agent ARMS và JDK hỗ trợ thay đổi theo phiên bản; phải xem danh sách framework/JDK hiện hành, không mặc định mọi Spring Boot, Servlet container, JDBC driver đều được instrument giống nhau. Tài liệu Alibaba Cloud nêu Java 8/11/17/21 và các bản mới hơn với điều kiện phiên bản agent cụ thể; Java 7 đã hết hỗ trợ ở dòng agent mới. Với ví dụ, chọn Java 17 và agent phù hợp.

**Ngưỡng bộ nhớ:** tài liệu hướng dẫn cài ARMS yêu cầu heap JVM tối thiểu khoảng 256 MB (trang dành cho ACK/ACS quy định `-Xmx` lớn hơn 256 MB). Khi chạy container, phải chừa thêm bộ nhớ cho metaspace, stack và overhead của agent; `-Xmx` không phải toàn bộ mức sử dụng RAM của pod.

**Quản lý bí mật:** ARMS `LicenseKey` là thông tin xác thực để agent báo cáo dữ liệu. Chỉ lấy từ kênh chính thức của tài khoản/region; không đưa key thật vào Markdown, Dockerfile, mã nguồn, ảnh chụp hoặc log. Với ECS, cấp qua hệ thống quản lý secret/cấu hình được kiểm soát; với ACK, ưu tiên cơ chế ủy quyền và injection chuẩn của cụm.

## 5. Cách 1 – Cài Java agent thủ công trên ECS/VM

Đây là đường đi phù hợp với ứng dụng Spring Boot chạy bằng `java -jar` trên ECS, máy ảo hoặc môi trường không dùng tự động injection.

### 5.1. Tải agent đúng region và kiểm tra đường dẫn

Trong **ARMS Console → Integration Center → Java Application Monitor → Manual Installation**, chọn hướng dẫn/địa chỉ tải tương ứng region, sau đó tải gói `AliyunJavaAgent.zip`. Không dùng tùy tiện URL OSS khác region vì điểm truy cập và giấy phép có thể không khớp.

Ví dụ, sau khi đã có gói ZIP tải từ giao diện:

```bash
# Ví dụ trên ECS Linux; đã tải gói agent từ ARMS Console
sudo mkdir -p /opt/arms
sudo unzip AliyunJavaAgent.zip -d /opt/arms
test -f /opt/arms/AliyunJavaAgent/aliyun-java-agent.jar
```

Đường dẫn trong ví dụ áp dụng cho các gói agent hiện hành có JAR `AliyunJavaAgent/aliyun-java-agent.jar`. Với agent cũ, tên thư mục/JAR có thể khác; luôn kiểm tra cấu trúc gói đã tải trước khi chạy.

### 5.2. Khởi động Spring Boot với agent

```bash
# Nạp LicenseKey từ nơi quản lý secret; không commit giá trị thật.
# Biến ARMS_LICENSE_KEY cần được cấp bởi cơ chế triển khai.
test -n "$ARMS_LICENSE_KEY" || { echo "Missing ARMS_LICENSE_KEY"; exit 1; }

java \
  -javaagent:/opt/arms/AliyunJavaAgent/aliyun-java-agent.jar \
  -Darms.licenseKey="$ARMS_LICENSE_KEY" \
  -Darms.appName=order-service \
  -jar /opt/apps/order-service.jar
```

Giải thích:

- `-javaagent:...`: nạp mã instrument cùng JVM trước khi chạy ứng dụng; đặt **trước** `-jar`.
- `-Darms.licenseKey`: chứng thực agent; phải phù hợp tài khoản/region theo hướng dẫn trong console.
- `-Darms.appName`: tên ứng dụng hiển thị trong ARMS; các instance cùng dịch vụ thường dùng chung tên này.
- `-jar`: ứng dụng Spring Boot cần theo dõi.

Ví dụ dùng biến môi trường để minh họa thay vì ghi cứng credential, nhưng **giá trị truyền qua JVM system property vẫn có thể lộ trong thông tin process/JVM hoặc công cụ chẩn đoán**. Hạn chế quyền truy cập máy và log, dùng cơ chế secret phù hợp trong thực tế. Nếu phiên bản agent hỗ trợ tệp cấu hình, cân nhắc tệp chỉ tài khoản vận hành được đọc; đừng coi tệp cấu hình là mã hóa bí mật.

Nếu đã gắn agent mới nhưng không thấy dữ liệu, xác nhận tiến trình thực sự chứa `-javaagent`:

```bash
ps -ef | grep '[j]ava'
```

Lưu ý quá trình kiểm tra này có thể hiển thị JVM arguments; không chia sẻ nguyên văn kết quả chứa LicenseKey. Kiểm tra tiếp log khởi tạo agent, kết nối mạng và tình trạng dữ liệu trong ARMS Console.

### 5.3. Xác minh hoạt động

1. Khởi động lại ứng dụng sau khi cấu hình agent.
2. Gửi request thật hoặc lưu lượng thử vào endpoint của ứng dụng.
3. Vào **Application Monitoring → Application List**, chọn `order-service`.
4. Kiểm tra application overview có số request/thời gian phản hồi, mở một trace và nhìn thấy ít nhất span HTTP server.
5. Nếu đã kết nối DB hoặc service phụ trợ và framework tương thích, kiểm tra thêm JDBC/HTTP client spans, dependencies, instance JVM metrics.

Tài liệu chính thức cho biết dữ liệu thường bắt đầu báo cáo sau khoảng một phút; thời gian thực tế phụ thuộc kết nối mạng và có lưu lượng hay không. Ứng dụng hiển thị trạng thái **No Data** khi không phát sinh traffic hoặc dữ liệu chưa đến được backend.

## 6. Cách 2 – Tự động gắn agent khi chạy Java trên ACK/ACS

Với **Container Service for Kubernetes (ACK)** hoặc **Container Compute Service (ACS)**, Alibaba Cloud hướng dẫn cài thành phần **`ack-onepilot`** để tự động instrument pod có nhãn thích hợp. Đây là thành phần thay cho `arms-pilot` cũ; cần triển khai và cấp quyền theo loại cụm, không chỉ thêm nhãn là đủ.

Quy trình:

1. Trong ACK Console, mở cluster → **Add-ons**, cài `ack-onepilot`.
2. Cấu hình quyền của ARMS cho cluster theo hướng dẫn; với ACK managed cluster có thể kiểm tra secret `addon.arms.token` trong namespace `kube-system`. Không tự tạo token giả.
3. Gắn nhãn vào **`spec.template.metadata.labels` của Deployment** để pod mới được inject.
4. Apply cấu hình; chờ rollout và phát request để xác minh dữ liệu.

Ví dụ phần cấu hình Deployment (đổi image/namespace theo môi trường):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: shop-observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
        armsPilotAutoEnable: "on"
        armsPilotCreateAppName: "order-service"
        aliyun.com/app-language: java
    spec:
      containers:
        - name: order-service
          image: registry.example.com/shop/order-service:1.0.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
```

**Điểm dễ sai:** `armsPilotAutoEnable`, `armsPilotCreateAppName` và `aliyun.com/app-language` nằm ở **pod template labels**, không phải `metadata.labels` ở cấp Deployment. Nhãn ở sai vị trí có thể khiến ứng dụng chạy bình thường nhưng không có dữ liệu APM.

Kiểm tra cấu hình đã được rollout:

```bash
kubectl -n shop-observability rollout status deployment/order-service
kubectl -n shop-observability get pods -l app=order-service
kubectl -n shop-observability get deployment order-service -o yaml
```

Ví dụ giả định namespace đã được tạo, quyền pull image đã được cấp, cluster có `ack-onepilot` đang hoạt động và image là ứng dụng Java phù hợp. `registry.example.com` là địa chỉ minh họa **không phải image có thể chạy trực tiếp**. Sau rollout, kiểm tra mô tả pod/log agent nếu có lỗi injection và vào ARMS Application List để xác nhận dữ liệu.

Không nên đồng thời gắn `-javaagent` thủ công trong image và để `ack-onepilot` tự injection khi chưa có chủ đích: có thể khiến instrumentation lặp.

## 7. Thử với một ứng dụng Spring Boot nhỏ

Mục đích là tạo lưu lượng thành công, chậm và lỗi để học cách đọc biểu đồ. Mẫu dưới đây dùng Spring Boot Web 3.x trên Java 17; phần khởi tạo dự án và build được giả định đã có.

```java
package com.example.orders;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/demo")
public class DemoController {

    @GetMapping("/fast")
    public String fast() {
        return "ok";
    }

    @GetMapping("/slow")
    public String slow() throws InterruptedException {
        Thread.sleep(800); // Chỉ mô phỏng độ trễ cho môi trường học tập
        return "slow-ok";
    }

    @GetMapping("/error")
    public String error() {
        throw new ResponseStatusException(
            HttpStatus.INTERNAL_SERVER_ERROR, "simulated failure");
    }
}
```

Gọi thử từng nhóm request trên một môi trường không phục vụ người dùng thật:

```bash
for i in 1 2 3 4 5; do curl -s -o /dev/null -w '%{http_code} %{time_total}\n' http://localhost:8080/demo/fast; done
curl -s -o /dev/null -w '%{http_code} %{time_total}\n' http://localhost:8080/demo/slow
curl -s -o /dev/null -w '%{http_code} %{time_total}\n' http://localhost:8080/demo/error
```

Trong ARMS, người học kỳ vọng thấy request đến `/demo/fast` nhanh hơn `/demo/slow` và có request thất bại tại `/demo/error`. Số liệu cụ thể phụ thuộc môi trường, warm-up, agent và thống kê backend. `Thread.sleep` chỉ phục vụ tạo ví dụ đo lường, không phải cách tổ chức xử lý công việc bất đồng bộ trong production.

**Mở rộng thực tế:** cho `order-service` gọi `inventory-service` bằng REST client và gọi RDS MySQL qua JDBC. Khi cả hai service được instrument và context truyền đúng, trace có thể cho biết thời gian chờ REST hay SQL đang chiếm ưu thế.

## 8. Đọc dashboard và phân tích distributed trace

### 8.1. Bắt đầu từ biểu đồ tổng quan

Vào **Application Monitoring → Application List → order-service** rồi xem:

- **Response Time:** tăng đồng thời ở mọi API hay chỉ ở một endpoint?
- **Requests/Throughput:** lỗi xuất hiện khi tải tăng hay ngay cả lúc lưu lượng thấp?
- **Errors/Exceptions:** có cú tăng 5xx hoặc exception nào tương ứng không?
- **Instances:** sự cố ở mọi instance hay chỉ một pod/ECS cụ thể?
- **Dependencies/SQL:** một dịch vụ khác hoặc DB có độ trễ tăng?
- **JVM metrics:** GC pause, heap, thread, CPU có biểu hiện bất thường?

Ví dụ: p95 tăng từ 200 ms lên 1,4 s trong khi RPS giữ nguyên và heap ổn định. Điều này hướng tới phụ thuộc hoặc truy vấn chậm hơn là suy ngay ra thiếu CPU; cần mở trace để kiểm tra giả thuyết.

### 8.2. Đọc cây spans và waterfall

Minh họa một trace giả định của `POST /orders`:

```text
Trace ID: abc123...  |  Tổng thời gian: 1.280 ms
api-gateway      POST /orders                    1.280 ms
└─ order-service POST /orders                    1.210 ms
   ├─ inventory-service POST /reserve              95 ms
   ├─ JDBC SELECT inventory                        40 ms
   └─ JDBC INSERT orders                          910 ms
```

Trong ví dụ, **JDBC INSERT ~910 ms** là nghi phạm ưu tiên. Các span có thể lồng nhau hoặc chạy song song, vì vậy **không cộng tất cả thời gian span để tính tổng latency**. Hãy đối chiếu timestamp bắt đầu/kết thúc, parent/child, thời gian chờ pool và tình trạng DB; 910 ms trên span JDBC không tự chứng minh câu SQL thực thi đủ 910 ms ở server DB, vì còn chi phí round-trip và lớp driver/instrumentation.

Quy trình điều tra điển hình:

1. Chọn thời gian trùng với khi xảy ra sự cố, lọc endpoint `POST /orders`.
2. Xác định trace chậm/lỗi trong **Trace Explorer**.
3. Mở waterfall, chọn span chiếm phần lớn critical path.
4. Đối chiếu dependency, DB monitoring, thời gian connection pool, log có trace ID, biến động tài nguyên.
5. Hình thành giả thuyết có thể kiểm chứng, ví dụ “INSERT chậm do lock wait”.
6. Xác nhận qua số liệu DB/explain/lock logs rồi mới sửa query/index hoặc thay đổi pool.
7. So sánh latency/error rate trước và sau khi triển khai sửa chữa ở cùng điều kiện tải.

Khi span phía sau bị thiếu, cần hỏi liệu dịch vụ đó đã có agent chưa, giao thức truyền context có được instrument hay không, hoặc trace đã bị lấy mẫu ở đâu. Không suy rằng thành phần chưa instrument không tồn tại.

### 8.3. JVM và profiling cho sự cố Java

Một số dấu hiệu thường gặp:

| Dấu hiệu | Giả thuyết cần kiểm tra | Cách kiểm chứng bổ sung |
| --- | --- | --- |
| Heap tăng dần, GC hoạt động dày đặc | Áp lực cấp phát hoặc giữ tham chiếu | Heap/GC time series, allocation/profile, heap dump trong điều kiện an toàn |
| RPS giảm, số thread chờ tăng | Thread pool nghẽn hoặc blocking I/O | Thread view/dump, pool queue, dependency latency |
| CPU tăng mạnh, network/DB bình thường | Mã tính toán hoặc vòng lặp tốn CPU | Continuous profiling/flamegraph nếu tính năng hỗ trợ |
| SQL span chậm, RDS có lock wait | Lock hoặc thiếu index | RDS metrics, slow query log, EXPLAIN theo dữ liệu thực |
| Chỉ một instance có lỗi | Cấu hình hoặc tài nguyên không đồng đều | So sánh instance/pod, release version, GC, network |

Các tính năng như profiling liên tục, thread profiling hoặc chẩn đoán Arthas phụ thuộc edition, agent, JDK và quyền; phải xác minh trong console, không mặc định được bật trên mọi môi trường.

## 9. Thiết kế cảnh báo từ APM

Báo động có ích là báo động dựa trên **triệu chứng tác động tới người dùng**, có đủ ngữ cảnh và hướng xử lý. Với `order-service`, có thể bắt đầu bằng bộ quy tắc mẫu:

| Chỉ số | Ngưỡng học tập minh họa | Hành động đầu tiên |
| --- | --- | --- |
| Error rate của `POST /orders` | `> 2%` liên tục 5 phút, chỉ đánh giá khi đủ lưu lượng | So sánh HTTP 5xx, exception và upstream dependency |
| p95 latency của `POST /orders` | `> 1.000 ms` trong 5 phút | Mở slow traces cùng khoảng thời gian |
| JVM heap/GC pause tăng bất thường | So với baseline của chính ứng dụng | Xác định instance bị ảnh hưởng, xem GC và profiling |
| Số instance báo dữ liệu giảm | Ít hơn mức triển khai mong đợi | Kiểm tra health/rollout/agent/network trước khi kết luận ứng dụng down |

Các ngưỡng trên là **ví dụ để học**, không phải SLO hay ngưỡng mặc định của Alibaba Cloud. Trong production, đặt mục tiêu theo đặc tính nghiệp vụ, độ nhạy với lỗi, traffic theo giờ, chính sách lấy mẫu và chi phí cảnh báo.

Ví dụ khái niệm SLO:

```text
SLI = số yêu cầu tạo đơn thành công dưới 1 giây
      / tổng số yêu cầu tạo đơn hợp lệ

SLO thử nghiệm = SLI >= 99% trong 30 ngày
```

SLO này định nghĩa thành công và ngưỡng latency theo nghiệp vụ; cần quyết định rõ có loại bỏ các trường hợp do client chủ động hủy hoặc yêu cầu không hợp lệ hay không. Thiết lập các chiều lọc ổn định như service, route, environment, region. Tránh nhúng user ID, order ID hoặc trace ID làm nhãn metric vì cardinality rất cao.

### 9.1. Runbook khi nhận cảnh báo

1. **Xác định phạm vi:** môi trường, version, region, số instance và API có vấn đề.
2. **Định lượng tác động:** request volume, p95/p99, error rate trong cùng khoảng thời gian.
3. **Đi từ triệu chứng đến trace:** mở trace chậm, xem dependency và JVM.
4. **Liên kết bằng chứng:** tra log theo trace ID (nếu đã cấu hình tương quan), xem RDS/ACK/ECS metrics.
5. **Giảm tác động:** cân nhắc rollback bản phát hành gây lỗi, giảm tải hoặc xử lý dependency theo quy trình vận hành.
6. **Đánh giá kết quả:** đối chiếu các SLI sau thay đổi, lập nguyên nhân gốc và hành động ngăn tái diễn.

## 10. Vận hành an toàn, overhead và chi phí

**Quyền và secrets.** Chỉ cấp quyền RAM cần thiết để đọc/thiết lập ARMS cho người và workload; dùng quyền riêng cho môi trường test/production. Giữ LicenseKey/token trong hệ thống secret, kiểm soát rotation, không commit vào Git. Cẩn thận với JVM system properties xuất hiện trong công cụ quan sát process hoặc các bản xuất chẩn đoán.

**Dữ liệu nhạy cảm.** Trace attributes, HTTP headers, URL query string, SQL bind parameters và log exception có thể chứa số điện thoại, email, access token hoặc nội dung đặt hàng. Xác định rõ chính sách mask/drop trước khi thu thập và truyền dữ liệu; chỉ giữ dữ liệu phục vụ chẩn đoán, áp dụng retention và quyền truy vấn phù hợp. Trong ví dụ `/orders/{id}`, chuẩn hóa route dạng `/orders/{id}` khi làm metric dimension, không biến mỗi ID thành một chuỗi thời gian riêng.

**Hiệu năng.** Instrumentation có overhead về CPU, bộ nhớ, I/O và mạng. Đo baseline có/không có agent trong staging với lưu lượng đại diện; kiểm tra p95/p99, GC, memory RSS, startup time và mức tăng dữ liệu. Không tự áp dụng sampling = 100% trên hệ thống lưu lượng lớn; chính sách sampling, retention và mức phân tích chi tiết cần bám nhu cầu chẩn đoán.

**Chi phí.** ARMS có thể tính phí theo lượng dữ liệu quan sát ghi vào; các thành phần khác nhau có cách tính riêng và chính sách free quota có thể thay đổi. Kiểm tra bảng giá hiện hành theo region/edition, thiết lập budget và theo dõi ingest volume. Sampling làm thay đổi số trace lưu, còn metrics tổng hợp có thể có đường thu riêng; không lấy số trace đã sample để tính trực tiếp toàn bộ RPS.

**Region và mạng.** Kiểm tra agent và backend cùng vùng cấu hình cần thiết, điểm kết nối outbound từ ECS/VPC/pod, proxy/firewall và DNS. Với môi trường ngoài Alibaba Cloud, có thể cần public endpoint và thiết kế kết nối được bảo vệ; không suy rằng VPC endpoint của một region dùng được ở mọi nơi.

## 11. Sự cố thường gặp và cách khoanh vùng

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm tra / xử lý |
| --- | --- | --- |
| Không thấy ứng dụng trong ARMS | JVM không nạp agent, sai `LicenseKey`/region, không có traffic, chặn egress | Xác minh startup flags, log agent, endpoint, Application List |
| Có app nhưng trạng thái **No Data** | Không có request hoặc telemetry bị gián đoạn | Tạo request kiểm thử, so thời gian, kết nối và log agent |
| ACK có nhãn nhưng không tự inject | Nhãn nằm sai cấp, `ack-onepilot` chưa cài hoặc thiếu quyền | Kiểm tra `spec.template.metadata.labels`, addon, permission, rollout/pod |
| Chỉ thấy HTTP root span | Framework/client chưa được hỗ trợ, service downstream thiếu instrumentation, mất trace context | Kiểm tra ma trận tương thích, HTTP/RPC headers và cả hai phía |
| Nhiều span trùng lặp | Hai agent hoặc SDK cùng instrument một công đoạn | Rà soát `-javaagent`, `JAVA_TOOL_OPTIONS`, auto injection, OpenTelemetry auto-instrumentation |
| JVM tăng CPU/RAM sau tích hợp | Agent overhead, sampling chi tiết, instrumentation nhiều | So baseline, xem phiên bản agent và chỉnh policy theo tài liệu |
| Dữ liệu xuất hiện dưới tên app sai | `arms.appName`/nhãn ACK không nhất quán | Quy ước tên theo service và environment, tránh đổi tên tùy tiện |

Có thể kiểm tra log agent trong thư mục giải nén (manual) hoặc vị trí log mà phương thức cài đặt ghi nhận. Tùy phiên bản/cách cài, đường dẫn khác nhau; sử dụng tài liệu “FAQs about ARMS agent installation” và log startup thay vì giả định đường dẫn cố định.

## 12. Bài thực hành có tiêu chí hoàn thành

**Bài toán:** theo dõi một ứng dụng `order-service` Spring Boot trên ECS **hoặc** ACK, tái hiện request chậm và HTTP 500, rồi giải thích nguyên nhân trên ARMS.

**Dữ liệu đầu vào:** Java 17, một ứng dụng với ba endpoint demo ở mục 7, tài khoản Alibaba Cloud có ARMS và ít nhất một môi trường triển khai thử nghiệm. Không dùng credential production cho bài lab.

**Các bước:**

1. Chọn ECS để cài agent thủ công hoặc ACK để dùng `ack-onepilot`; ghi rõ lý do lựa chọn và region.
2. Xác minh JDK/agent tương thích, thiết lập quyền và mạng; triển khai ứng dụng, tạo traffic.
3. Chụp/sao chép số liệu tổng quan: RPS, error rate, latency p95, số instance theo khoảng thời gian.
4. Chạy lần lượt `/demo/fast`, `/demo/slow` và `/demo/error`; quan sát thay đổi ở biểu đồ và Trace Explorer.
5. Với `/demo/slow`, xác định span HTTP và thời gian quan sát; với `/demo/error`, xác định trạng thái lỗi/exception được ghi nhận.
6. Bổ sung một HTTP downstream hoặc JDBC nếu môi trường cho phép và chỉ ra span gây chậm lớn nhất.
7. Đề xuất một cảnh báo phù hợp, nêu lý do chọn threshold và trình bày cách kiểm tra false positive.
8. Viết báo cáo ngắn về chi phí telemetry và biện pháp bảo vệ dữ liệu nhạy cảm.

**Tiêu chí đạt:** ARMS hiển thị ứng dụng và ít nhất một trace; người học phân biệt được request chậm với request lỗi; giải thích được vì sao span chậm là tín hiệu điều tra chứ chưa đủ chứng minh nguyên nhân gốc; nhận diện được ít nhất hai rủi ro vận hành (chẳng hạn LicenseKey lộ và ingest volume tăng).

**Câu hỏi tự kiểm tra:**

1. Vì sao CPU trên ECS bình thường nhưng p95 của `POST /orders` vẫn có thể tăng cao?
2. Trong ACK, khác biệt giữa `metadata.labels` của Deployment và `spec.template.metadata.labels` là gì?
3. Nếu `order-service` có agent nhưng `inventory-service` chưa instrument, trace sẽ thiếu thông tin gì?
4. Tại sao không nên lấy số lượng trace đã sampled làm tổng số request để tính error rate?
5. Khi trace cho thấy span JDBC chậm, cần đối chiếu dữ liệu nào trước khi tối ưu SQL?
6. Khi nào nên chọn ARMS Application Monitoring thay vì Managed Service for OpenTelemetry, và khi nào dùng kết hợp?

## 13. Tài liệu tham khảo chính thức

Tài liệu sản phẩm và màn hình điều khiển có thể thay đổi theo thời điểm, region và phiên bản agent. Các đường dẫn sau dùng để kiểm tra thông số khi triển khai thực tế:

1. [Application Real-Time Monitoring Service – Tổng quan](https://www.alibabacloud.com/help/en/arms/product-overview/what-is-arms).
2. [Application Monitoring – Giới thiệu APM](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/overview-9).
3. [Cài đặt ARMS agent thủ công cho Java](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/manually-install-arms-agent-for-java-applications).
4. [Cài agent Java trong ACK/ACS qua ack-onepilot](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/install-arms-agent-for-java-applications-deployed-in-ack-and-acs).
5. [Danh sách JDK, framework và thành phần Java được hỗ trợ](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/developer-reference/java-components-and-frameworks-supported-by-arms).
6. [Tích hợp OpenTelemetry với ARMS](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/use-opentelemetry-to-import-trace-data-from-java-applications).
7. [So sánh Application Monitoring và Managed Service for OpenTelemetry](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/differences-between-arms-and-opentelemetry).
8. [Câu hỏi thường gặp khi cài agent](https://www.alibabacloud.com/help/en/arms/application-monitoring/support/faqs-about-agent-integration).

**Ghi nhớ khi làm dự án thật:** lựa chọn agent theo JDK/framework và môi trường triển khai; kiểm chứng dữ liệu bằng lưu lượng mẫu; điều tra sự cố dựa trên metrics → trace → dependency/log/JVM; đánh giá overhead, dữ liệu nhạy cảm và chi phí trước khi bật giám sát đại trà.

