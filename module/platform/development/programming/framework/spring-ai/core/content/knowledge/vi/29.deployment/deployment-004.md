# Tách trạng thái sẵn sàng của ứng dụng khỏi sức khỏe nhà cung cấp

Ứng dụng Spring Boot dùng Spring AI phụ thuộc vào provider bên ngoài để tạo câu trả lời, embedding hoặc xử lý nội dung đa phương thức. Provider có thể chậm, giới hạn tốc độ hoặc tạm thời không khả dụng trong khi tiến trình Spring Boot vẫn hoạt động bình thường. Vì vậy, cần phân biệt **sức khỏe của tiến trình**, **khả năng nhận traffic của ứng dụng** và **trạng thái của dịch vụ AI bên ngoài**.

Nếu dùng trạng thái provider làm liveness probe, một đợt gián đoạn bên ngoài có thể khiến Kubernetes liên tục khởi động lại các pod vốn vẫn khỏe mạnh. Nếu dùng một health endpoint tổng hợp không phân biệt thành phần, hệ thống điều phối cũng có thể loại pod khỏi Service dù ứng dụng vẫn phục vụ được các chức năng khác. Bài này trình bày cách thiết kế health checks với Spring Boot Actuator và Kubernetes để tránh nhầm lẫn đó.

## 1. Phân biệt liveness, readiness và dependency health

Ba khái niệm trả lời ba câu hỏi khác nhau:

| Trạng thái | Câu hỏi | Hành động thường gắn với nó |
|---|---|---|
| Liveness | Tiến trình còn hoạt động và có khả năng tiếp tục không? | Nếu thất bại liên tục, orchestrator có thể restart container |
| Readiness | Pod có thể nhận và xử lý traffic hiện tại không? | Nếu thất bại, pod bị loại khỏi các endpoint nhận traffic |
| Dependency health | Một dịch vụ phụ thuộc như AI provider có đang đáp ứng không? | Cảnh báo, circuit breaker, fallback hoặc giới hạn tính năng |

Liveness nên tập trung vào trạng thái nội bộ của ứng dụng: event loop/thread không bị treo, tiến trình còn đáp ứng và không rơi vào trạng thái không thể phục hồi. Nó không nên gọi OpenAI, Azure OpenAI hoặc provider khác qua mạng.

Readiness thể hiện ứng dụng có thể nhận traffic theo hợp đồng dịch vụ. Ứng dụng có thể vẫn ready khi một tính năng AI đang degraded nếu các endpoint còn lại vẫn phục vụ được hoặc có fallback/queue phù hợp. Nếu AI là chức năng bắt buộc duy nhất và ứng dụng không thể xử lý request nào khi provider ngừng hoạt động, readiness có thể phản ánh điều kiện đó theo chính sách được thiết kế rõ ràng.

Dependency health cho biết trạng thái của provider hoặc dịch vụ ngoài. Nó hữu ích cho dashboard, alert và quyết định phục hồi. Trạng thái này không tự động quyết định liveness/readiness.

## 2. Điều gì xảy ra nếu gộp các trạng thái?

Giả sử provider AI gặp timeout trong vài phút:

~~~mermaid
flowchart TD
    P[AI provider timeout] --> H[Health check gọi provider]
    H --> L[Liveness báo DOWN]
    L --> K[Kubernetes restart pod]
    K --> R[Pod khởi động lại và tạo kết nối mới]
    R --> H
    H --> C[Restart loop và tải tăng]
~~~

Restart ứng dụng không thể sửa lỗi nằm ở provider bên ngoài. Nó còn có thể làm mất cache, tăng cold start, làm gián đoạn request đang chạy và tạo thêm kết nối khi provider vẫn đang lỗi.

Nếu provider chỉ là một dependency của tính năng AI, một trạng thái riêng giúp ứng dụng giữ các chức năng không phụ thuộc AI hoạt động. Người vận hành vẫn nhìn thấy provider đang degraded và có thể quyết định bật fallback, đưa request vào queue hoặc thông báo giới hạn tính năng.

## 3. Spring Boot Actuator cung cấp những gì?

Spring Boot Actuator cung cấp health endpoint và các health contributor. Với ứng dụng chạy trên Kubernetes, Spring Boot có thể cung cấp các health group cho liveness và readiness. Có thể bật rõ ràng để hành vi giống nhau giữa môi trường local, staging và production.

Ví dụ cấu hình:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
      show-details: when-authorized
~~~

Với cấu hình này, các endpoint chính gồm:

| Endpoint | Ý nghĩa |
|---|---|
| /actuator/health/liveness | Health group cho liveness |
| /actuator/health/readiness | Health group cho readiness |
| /livez | Đường dẫn probe bổ sung trên cổng ứng dụng chính |
| /readyz | Đường dẫn probe bổ sung trên cổng ứng dụng chính |
| /actuator/health | Health tổng hợp của các contributor được cấu hình |

Thuộc tính add-additional-paths giúp probe có thể đi qua cùng cổng ứng dụng như traffic chính, tránh trường hợp management port còn hoạt động trong khi web server chính đã lỗi. Nếu môi trường không cần path bổ sung, có thể dùng trực tiếp hai endpoint health group.

Chỉ expose các endpoint cần thiết. Chi tiết health có thể tiết lộ tên dependency, trạng thái hạ tầng hoặc thông tin nội bộ; dùng quyền truy cập phù hợp và không trả secret trong health details.

## 4. Không đưa AI provider vào liveness group

Liveness group nên phản ánh tình trạng tiến trình. Ví dụ, có thể giữ group chỉ gồm livenessState:

~~~yaml
management:
  endpoint:
    health:
      group:
        liveness:
          include: livenessState
~~~

Không thêm health indicator gọi provider vào group này. Một lỗi DNS, HTTP 429 hoặc provider timeout không có nghĩa JVM đã chết hoặc ứng dụng cần restart.

Các thành phần nội bộ thực sự thiết yếu có thể cần được xem xét riêng. Tuy nhiên, cũng không nên đưa mọi database, cache hoặc hệ thống ngoài vào liveness một cách mặc định. Nếu dependency mất kết nối nhưng tiến trình có thể phục hồi bằng reconnect, retry hoặc circuit breaker, restart liên tục thường không giúp ích.

## 5. Readiness phản ánh khả năng phục vụ của ứng dụng

Readiness không phải danh sách tất cả dependency phải luôn UP. Nó nên thể hiện liệu ứng dụng có thể nhận traffic theo thiết kế hiện tại hay không.

Ví dụ:

- Ứng dụng có trang quản trị, lịch sử hội thoại và API nội bộ vẫn phục vụ được khi provider AI tạm lỗi: pod có thể tiếp tục ready.
- Ứng dụng có thể xếp request AI vào queue và xử lý sau: pod vẫn có thể ready nếu queue và lưu trữ cần thiết hoạt động.
- Ứng dụng chỉ có một endpoint AI đồng bộ, không fallback và không có khả năng nhận request khi provider unavailable: nhóm vận hành có thể quyết định readiness phụ thuộc trạng thái dịch vụ AI, nhưng phải có cơ chế chống dao động và phục hồi.

Đặt readiness theo khả năng phục vụ thực tế giúp tránh loại toàn bộ pod khỏi Service chỉ vì một tính năng phụ trợ bị gián đoạn. Với hệ thống có nhiều loại endpoint, có thể dùng routing hoặc gateway theo capability thay vì một readiness flag chung cho mọi chức năng.

## 6. Trạng thái readiness trong Spring Boot

Spring Boot có ApplicationAvailability và các trạng thái LivenessState, ReadinessState. Khi ứng dụng khởi động, trạng thái readiness chuyển sang ACCEPTING_TRAFFIC khi application ready. Trong quá trình shutdown, trạng thái có thể chuyển sang REFUSING_TRAFFIC để ngừng nhận request mới.

Nếu ứng dụng có một điều kiện nội bộ cần ngừng nhận traffic, có thể phát AvailabilityChangeEvent:

~~~java
import org.springframework.context.ApplicationContext;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.stereotype.Component;

@Component
public class ApplicationTrafficGate {

    private final ApplicationContext applicationContext;

    public ApplicationTrafficGate(ApplicationContext applicationContext) {
        this.applicationContext = applicationContext;
    }

    public void stopAcceptingTraffic() {
        AvailabilityChangeEvent.publish(
            applicationContext, this, ReadinessState.REFUSING_TRAFFIC);
    }

    public void resumeAcceptingTraffic() {
        AvailabilityChangeEvent.publish(
            applicationContext, this, ReadinessState.ACCEPTING_TRAFFIC);
    }
}
~~~

Đây là trạng thái của toàn ứng dụng. Không gọi stopAcceptingTraffic() chỉ vì một request AI thất bại. Chỉ dùng khi có quyết định ở cấp service rằng pod không thể phục vụ traffic an toàn, chẳng hạn đang drain, mất một thành phần nội bộ bắt buộc hoặc không còn năng lực xử lý theo chính sách.

## 7. Theo dõi AI provider riêng biệt

Có thể tạo health indicator riêng để hiển thị trạng thái provider tại endpoint chẩn đoán. Health indicator này nên đọc trạng thái đã được quan sát gần đây từ request thật hoặc một probe chủ động có giới hạn. Không nên thực hiện một model generation mới mỗi khi Kubernetes gọi readiness hoặc liveness.

Ví dụ lưu snapshot kết quả quan sát:

~~~java
import java.time.Instant;

public record AiProviderSnapshot(
    boolean available,
    Instant checkedAt,
    String reasonCode
) {
}
~~~

Một bean giữ snapshot:

~~~java
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;

@Component
public class AiProviderStatus {

    private final AtomicReference<AiProviderSnapshot> latest =
        new AtomicReference<>();

    public void recordSuccess() {
        latest.set(new AiProviderSnapshot(true, Instant.now(), "OK"));
    }

    public void recordFailure(String reasonCode) {
        latest.set(new AiProviderSnapshot(
            false, Instant.now(), reasonCode));
    }

    public Optional<AiProviderSnapshot> latest() {
        return Optional.ofNullable(latest.get());
    }
}
~~~

Service gọi AI có thể cập nhật trạng thái sau khi nhận kết quả hoặc lỗi đã được phân loại. Chỉ lưu mã lỗi an toàn như RATE_LIMITED, TIMEOUT hoặc AUTH_FAILED; không lưu API key, prompt hay response vào snapshot.

Health indicator đọc snapshot và đánh dấu dữ liệu cũ:

~~~java
import java.time.Duration;
import java.time.Instant;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("aiProvider")
public class AiProviderHealthIndicator implements HealthIndicator {

    private static final Duration MAX_AGE = Duration.ofMinutes(2);

    private final AiProviderStatus providerStatus;

    public AiProviderHealthIndicator(AiProviderStatus providerStatus) {
        this.providerStatus = providerStatus;
    }

    @Override
    public Health health() {
        var snapshot = providerStatus.latest();
        if (snapshot.isEmpty()) {
            return Health.unknown()
                .withDetail("reason", "NO_RECENT_OBSERVATION")
                .build();
        }

        AiProviderSnapshot value = snapshot.get();
        boolean stale = Duration.between(
            value.checkedAt(), Instant.now()).compareTo(MAX_AGE) > 0;

        if (stale) {
            return Health.unknown()
                .withDetail("reason", "OBSERVATION_STALE")
                .withDetail("checkedAt", value.checkedAt())
                .build();
        }

        if (!value.available()) {
            return Health.down()
                .withDetail("reason", value.reasonCode())
                .withDetail("checkedAt", value.checkedAt())
                .build();
        }

        return Health.up()
            .withDetail("checkedAt", value.checkedAt())
            .build();
    }
}
~~~

Indicator trên chỉ đọc bộ nhớ cục bộ nên không tạo request mạng trong lúc health endpoint được gọi. Snapshot có thể chưa tồn tại hoặc đã cũ; UNKNOWN giúp thể hiện rằng hệ thống chưa có quan sát đủ mới, thay vì khẳng định provider đang UP.

Snapshot này chỉ phản ánh các request được xử lý bởi chính pod đó. Trong deployment nhiều replica, một pod có thể chưa có traffic hoặc có kết quả khác pod bên cạnh. Dashboard cấp hệ thống nên tổng hợp nhiều quan sát theo provider/region; không diễn giải một snapshot cục bộ thành kết luận toàn cục về provider.

## 8. Tạo health group riêng cho provider

Đăng ký indicator vào một health group riêng:

~~~yaml
management:
  endpoint:
    health:
      group:
        ai-provider:
          include: aiProvider
~~~

Endpoint chẩn đoán là /actuator/health/ai-provider. Có thể dùng endpoint này cho dashboard hoặc một hệ thống monitoring có quyền truy cập. Giữ aiProvider ngoài liveness và readiness groups nếu provider không phải điều kiện bắt buộc để tiến trình tồn tại hoặc nhận traffic.

Nếu endpoint tổng hợp /actuator/health được dùng bởi một hệ thống giám sát, cần hiểu rằng nó có thể phản ánh trạng thái DOWN của provider indicator. Đừng cấu hình Kubernetes probe trỏ vào health tổng hợp nếu mục đích của probe là liveness/readiness. Hãy trỏ đúng /livez và /readyz.

## 9. Cập nhật trạng thái provider từ lời gọi Spring AI

Ví dụ service có thể ghi nhận thành công hoặc lỗi đã chuẩn hóa:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SupportAiService {

    private final ChatClient chatClient;
    private final AiProviderStatus providerStatus;

    public SupportAiService(
            ChatClient.Builder builder,
            AiProviderStatus providerStatus) {
        this.chatClient = builder.build();
        this.providerStatus = providerStatus;
    }

    public String answer(String question) {
        try {
            String result = chatClient.prompt()
                .user(question)
                .call()
                .content();

            providerStatus.recordSuccess();
            return result;
        }
        catch (RuntimeException ex) {
            providerStatus.recordFailure(classify(ex));
            throw ex;
        }
    }

    private String classify(RuntimeException error) {
        // Ánh xạ exception provider sang mã đã chuẩn hóa.
        // Không đưa exception message hoặc request body vào health details.
        return "AI_REQUEST_FAILED";
    }
}
~~~

Đoạn code rút gọn minh họa nơi cập nhật snapshot. Trong ứng dụng thực tế, chỉ nên đánh dấu provider unavailable với lỗi thực sự phản ánh tình trạng provider/network. Lỗi validation của prompt, người dùng không có quyền hoặc lỗi nghiệp vụ ở tool không nên làm provider health chuyển DOWN. Nên phân loại exception trước khi cập nhật.

Với streaming, chỉ ghi nhận thành công khi stream hoàn tất theo hợp đồng; nếu stream đã phát một số delta rồi bị lỗi, ghi nhận lỗi provider/stream nhưng không xóa các event đã gửi. Cần quyết định riêng liệu một lỗi đơn lẻ có đủ để đổi trạng thái health hay phải dùng cửa sổ quan sát và ngưỡng.

## 10. Không biến một lỗi đơn lẻ thành trạng thái provider DOWN lâu dài

Provider health có thể dao động. Nếu một request timeout duy nhất lập tức đánh dấu DOWN và request kế tiếp thành công lại đánh dấu UP, dashboard sẽ nhấp nháy và không phản ánh trạng thái ổn định.

Có thể dùng các nguyên tắc:

- Ghi nhận success/failure theo cửa sổ thời gian.
- Phân loại lỗi provider, lỗi mạng, rate limit và lỗi request riêng.
- Chỉ đánh dấu DOWN khi tỷ lệ lỗi hoặc số lần liên tiếp vượt ngưỡng.
- Dùng circuit breaker state làm tín hiệu bổ sung, không coi mọi lỗi nghiệp vụ là provider failure.
- Dùng thời gian hết hạn snapshot để chuyển sang UNKNOWN khi không có quan sát mới.
- Thêm hysteresis để tránh chuyển UP/DOWN liên tục.

Ví dụ: chỉ hiển thị provider DOWN sau nhiều lỗi kết nối/5xx liên tiếp trong cửa sổ ngắn; 401 có thể báo cấu hình credential sai thay vì provider outage; 429 có thể báo rate limited. Ngưỡng cụ thể cần phù hợp traffic và SLA.

## 11. Khi nào readiness có thể phụ thuộc AI provider?

Không có một quy tắc chung cho mọi sản phẩm. Hãy phân tích khả năng phục vụ:

| Tình huống | Readiness thường phù hợp |
|---|---|
| Ứng dụng có nhiều chức năng, chỉ chat AI bị gián đoạn | Vẫn ready nếu các chức năng khác phục vụ được |
| Request AI có thể xếp hàng và xử lý sau | Ready nếu queue và dữ liệu cần thiết hoạt động |
| Có fallback model/provider được phê duyệt | Ready nếu fallback hoạt động và còn capacity |
| AI là chức năng duy nhất, không fallback/queue | Có thể chuyển not-ready theo policy khi outage kéo dài |
| Chỉ một model capability bị lỗi, các capability khác còn hoạt động | Không nhất thiết đánh dấu toàn pod not-ready |

Nếu quyết định readiness phụ thuộc provider, tránh thực hiện live network probe trong mỗi lần gọi /readyz. Thay vào đó, dùng trạng thái đã được tổng hợp từ circuit breaker/monitoring và áp dụng ngưỡng, thời gian giữ trạng thái cùng điều kiện phục hồi. Đồng thời bảo đảm có một đường phục hồi để pod có thể trở lại ready khi provider hoạt động.

Nếu toàn bộ pod cùng bị đánh dấu not-ready, Kubernetes có thể không còn endpoint nào để nhận request. Điều đó phù hợp nếu ứng dụng thực sự không thể phục vụ, nhưng có thể làm gián đoạn cả những chức năng độc lập. Hãy xem xét gateway cấp tính năng hoặc trả lỗi degraded cho riêng API AI nếu kiến trúc cho phép.

## 12. Cấu hình Kubernetes probes

Ví dụ deployment dùng các path probe bổ sung của Spring Boot:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spring-ai-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: spring-ai-service
  template:
    metadata:
      labels:
        app: spring-ai-service
    spec:
      containers:
        - name: app
          image: example/spring-ai-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Các giá trị trong ví dụ chỉ là điểm khởi đầu. startupProbe cho ứng dụng thời gian khởi động; trong thời gian startup probe chưa thành công, Kubernetes chưa chạy liveness/readiness probe theo cách thông thường. livenessProbe quyết định khi nào container cần restart. readinessProbe quyết định pod có nhận traffic qua Service hay không.

Nếu dùng management port riêng, hãy kiểm tra port và network binding. Probe trên cổng chính có lợi thế là kiểm tra đúng web server phục vụ traffic. Đảm bảo security policy cho phép kubelet truy cập các path probe và không yêu cầu authentication tương tác.

## 13. Graceful shutdown và ngừng nhận traffic

Khi pod bị terminate hoặc triển khai phiên bản mới, ứng dụng nên chuyển sang REFUSING_TRAFFIC, ngừng nhận request mới và hoàn tất request đang chạy trong khoảng thời gian cho phép. Cấu hình graceful shutdown của Spring Boot cùng terminationGracePeriodSeconds cần đủ thời gian cho drain.

Ví dụ:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

Kubernetes:

~~~yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 30
~~~

Thời gian thực tế cần căn cứ vào thời lượng request AI, stream, timeout provider và ngân sách shutdown. Không giữ pod vô hạn để chờ model hoàn tất; cần chính sách hủy stream và xử lý request đang chạy khi hết deadline.

## 14. Tách dashboard và alert theo từng lớp

Nên có dashboard riêng cho:

**Ứng dụng**

- Liveness/readiness state.
- Số pod ready và số lần restart.
- JVM heap, GC, CPU, thread và connection pool.
- HTTP request rate, latency và error rate.

**AI provider**

- Provider/model/region.
- Tỷ lệ lỗi theo 401, 403, 429, 5xx và timeout.
- Circuit breaker state.
- Request latency, TTFT và stream failure.
- Retry count, quota và token usage.

**Tính năng**

- Tỷ lệ request AI thành công.
- Tỷ lệ request dùng fallback hoặc queue.
- Số tác vụ đang chờ.
- Tỷ lệ structured output/tool call hợp lệ.
- Tỷ lệ chức năng bị degraded.

Alert provider outage nên báo cho nhóm vận hành và kích hoạt quy trình fallback. Alert liveness failure nên phản ánh vấn đề của tiến trình cần restart. Hai loại cảnh báo không nên dùng cùng một ngưỡng hoặc cùng một hành động.

## 15. Kiểm thử hành vi health check

Kiểm thử không chỉ xác nhận endpoint trả HTTP 200. Cần mô phỏng trạng thái provider và quan sát tác động lên probe:

1. Ứng dụng khởi động: readiness chuyển sang accepting traffic sau khi app sẵn sàng.
2. Provider AI hoạt động: diagnostic provider hiển thị UP sau khi có quan sát thành công.
3. Provider timeout hoặc 5xx: diagnostic chuyển degraded/DOWN theo ngưỡng; liveness vẫn UP.
4. Provider 429: hiển thị rate limited riêng, không coi là JVM failure.
5. Lỗi API key: cảnh báo cấu hình/credential; không restart pod liên tục.
6. Chức năng không dùng AI vẫn hoạt động: readiness giữ UP nếu policy cho phép.
7. Dependency nội bộ bắt buộc mất kết nối: readiness phản ánh khả năng phục vụ theo thiết kế.
8. Shutdown: readiness chuyển refusing traffic và pod drain request.
9. Provider phục hồi: snapshot/circuit breaker cho phép trạng thái trở lại UP/ready theo ngưỡng.

Với indicator dùng snapshot, unit test có thể cập nhật AiProviderStatus rồi gọi health() để xác minh UP, DOWN và UNKNOWN. Integration test nên gọi /livez, /readyz và /actuator/health/ai-provider trong môi trường thử nghiệm với provider được mock hoặc gateway giả lập.

## 16. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi model thật trong liveness probe | Restart loop khi provider lỗi | Liveness chỉ kiểm tra tiến trình |
| Đưa mọi dependency vào readiness | Pod bị loại dù vẫn phục vụ được | Chỉ đưa điều kiện thiết yếu của service vào readiness |
| Probe vào /actuator/health tổng hợp | Provider DOWN làm probe thất bại ngoài ý muốn | Probe đúng /livez và /readyz |
| Health indicator thực hiện HTTP call không timeout | Probe treo hoặc tiêu thụ tài nguyên | Dùng snapshot hoặc timeout rất ngắn có kiểm soát |
| Một lỗi AI làm readiness DOWN ngay | Trạng thái dao động và loại pod quá mức | Dùng ngưỡng, cửa sổ và hysteresis |
| Không có cách phục hồi readiness | Pod bị loại khỏi Service mãi | Cập nhật trạng thái theo quan sát mới và có điều kiện phục hồi |
| Dùng readiness để restart container | Lẫn hành vi loại traffic với restart | Dùng liveness cho restart, readiness cho routing |
| Không drain stream khi shutdown | Request bị cắt hoặc pod giữ quá lâu | Graceful shutdown, deadline và cancellation |

## 17. Quy trình thiết kế health checks

1. Liệt kê chức năng ứng dụng và dependency bắt buộc cho từng chức năng.
2. Xác định điều kiện nội bộ khiến tiến trình không thể tiếp tục (liveness).
3. Xác định điều kiện khiến pod không thể nhận traffic an toàn (readiness).
4. Tạo health indicator riêng cho AI provider và dependency bên ngoài.
5. Không gọi model generation trong liveness/readiness request.
6. Dùng snapshot, circuit breaker hoặc probe chủ động có giới hạn cho dependency health.
7. Cấu hình Spring Boot health groups và Kubernetes paths đúng mục đích.
8. Kiểm thử provider outage, rate limit, credential error, recovery và graceful shutdown.
9. Thiết lập dashboard/alert riêng cho app, provider và từng tính năng.
10. Rà soát lại khi kiến trúc fallback, queue hoặc mức độ phụ thuộc AI thay đổi.

Tách readiness khỏi sức khỏe provider giúp ứng dụng Spring AI tránh restart không cần thiết và giữ các chức năng độc lập hoạt động khi dịch vụ AI gặp sự cố. Liveness cần phản ánh khả năng sống của tiến trình; readiness cần phản ánh khả năng phục vụ traffic; dependency health cần cung cấp tín hiệu vận hành riêng. Với Spring Boot Actuator và Kubernetes probes được cấu hình đúng, đội ngũ có thể phát hiện provider outage mà không nhầm nó với lỗi của chính ứng dụng.
