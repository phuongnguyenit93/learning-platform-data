# Phối hợp ngừng nhận yêu cầu, hoàn tất yêu cầu đang xử lý và timeout tắt

Khi thay phiên bản hoặc thu nhỏ số instance, ứng dụng cần rời khỏi luồng phục vụ mà không cắt ngang công việc một cách không kiểm soát. Chỉ bật graceful shutdown hoặc tăng timeout chưa đủ: hạ tầng phải ngừng gửi việc mới, ứng dụng phải chờ những việc được phép hoàn tất và toàn bộ quá trình phải nằm trong ngân sách kết thúc tiến trình.

Spring Boot Actuator cung cấp tín hiệu readiness để quan sát khả năng tiếp nhận lưu lượng. Spring Boot cung cấp graceful shutdown cho web server được hỗ trợ. Các cơ chế này cần phối hợp với load balancer, container runtime và vòng đời tài nguyên trong ứng dụng.

Bài học tập trung vào một dịch vụ HTTP chạy liên tục. Các công việc nền, message consumer và kết nối dài được xem xét riêng vì chúng không tự có cùng ranh giới hoàn tất với một HTTP request.

## 1. Ba việc cần phối hợp

| Việc cần làm | Mục tiêu | Cơ chế liên quan |
|---|---|---|
| Ngừng giao việc mới | Không tăng khối lượng cần drain | Readiness, discovery, load balancer, admission policy |
| Hoàn tất việc đang xử lý | Giảm request bị cắt và tác vụ dở dang | Graceful shutdown, lifecycle của worker và tài nguyên |
| Giới hạn thời gian chờ | Tiến trình kết thúc trong ngân sách | Timeout của ứng dụng, container và nền tảng |

Một mô hình điều phối:

```mermaid
flowchart LR
    A[Yêu cầu rút instance] --> B[Đánh dấu không nhận lưu lượng]
    B --> C[Hạ tầng cập nhật đường định tuyến]
    C --> D[Drain công việc đã nhận]
    D --> E[Đóng tài nguyên và thoát]
    D --> F[Hết ngân sách: kết thúc theo chính sách]
```

Sơ đồ thể hiện ý định phối hợp. Trong triển khai thực tế, cập nhật routing và đóng server có thể diễn ra đồng thời, không phải một chuỗi đã có xác nhận tức thời giữa mọi bước.

Hai câu hỏi phải được tách biệt:

- “Router còn chọn instance này cho request mới không?”
- “Instance còn cho phép request mới đi vào xử lý không?”

Một readiness probe không tự thay thế cơ chế đóng nhận request của web server. Ngược lại, đóng server không tự chứng minh mọi proxy đã bỏ instance khỏi danh sách đích.

## 2. Bật graceful shutdown rõ ràng

Ví dụ cấu hình:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

Cấu hình nêu rõ ý định để dễ đọc giữa các môi trường và phiên bản. Không dựa vào giả định mọi phiên bản Spring Boot có cùng giá trị mặc định.

Graceful shutdown diễn ra khi application context đóng: web server ngừng cho phép request mới theo cơ chế của server và dành một khoảng chờ cho request đang xử lý. Thuộc tính `timeout-per-shutdown-phase` điều chỉnh thời gian chờ theo shutdown phase. [Hướng dẫn graceful shutdown của Spring Boot](https://docs.spring.io/spring-boot/3.3/reference/web/graceful-shutdown.html)

Nếu không còn request đang xử lý, ứng dụng không phải đợi đủ `30 s`. Đó là giới hạn chờ cho phase, không phải độ trễ cố định trước khi tắt.

Hành vi với request mới phụ thuộc web server, giao thức và kết nối persistent. Client có thể thấy kết nối bị từ chối/đóng hoặc phản hồi không sẵn sàng; không hứa mọi server đều trả HTTP `503` theo một cách giống nhau. [Hành vi từ chối request khi shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html)

## 3. Phân biệt readiness với ngừng nhận kết nối

Có thể bật health probe groups để quan sát trạng thái:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    health:
      probes:
        enabled: true
```

Các URL mặc định:

```text
GET /actuator/health/readiness
GET /actuator/health/liveness
```

Readiness giúp hạ tầng quyết định có nên gửi lưu lượng tới instance. Trong một quy trình rút instance có chủ đích, trạng thái không nhận lưu lượng cần được bên định tuyến tiêu thụ.

Nếu ứng dụng phát `ReadinessState.REFUSING_TRAFFIC`, đó là tín hiệu nội bộ được biểu diễn qua probe tương ứng. Nó không tự cài một bộ lọc từ chối mọi request tới địa chỉ instance và cũng không tự hủy request đã chạy.

Có các độ trễ cần đo:

```text
Phát trạng thái hoặc bắt đầu termination
  → cập nhật probe/discovery
  → router nhận cấu hình mới
  → lưu lượng mới tới instance giảm
```

Một client gọi thẳng IP instance có thể bỏ qua hoàn toàn readiness. Kết nối keep-alive hoặc connection pool ở phía proxy cũng cần được kiểm chứng trên đường mạng thực tế.

Nếu cần một giai đoạn rút route trước khi đóng server, phải thiết kế cơ chế drain rõ ràng. Không giả định chỉ thêm một khoảng ngủ sẽ chứng minh mọi router đã cập nhật xong.

## 4. Request nào đang được chờ hoàn tất?

Với một request đồng bộ thông thường, chuỗi có thể là:

```text
Nhận request
  → chạy nghiệp vụ và gọi downstream
  → hoàn tất response
```

Nếu server đã nhận request trước khi graceful shutdown bắt đầu, nó được tạo cơ hội hoàn tất trong giới hạn hỗ trợ của server. Đây là “có thời gian để hoàn tất”, không phải bảo đảm mọi request luôn thành công.

Những nguyên nhân vẫn có thể gây lỗi:

- Request dài hơn thời gian chờ còn lại.
- Downstream bị treo hoặc timeout không phù hợp.
- Proxy/client hết thời gian chờ trước ứng dụng.
- Tiến trình bị nền tảng kết thúc cưỡng bức.
- Tài nguyên cần dùng bị thành phần khác đóng sớm.

Thời gian cần drain là **phần công việc còn lại** của các request đang chạy tại thời điểm đó. Không nhất thiết bằng tổng thời lượng ban đầu của request dài nhất.

Với nhiều request song song, không cộng mọi thời lượng thành một thời gian shutdown tuyến tính. Tuy nhiên, cạnh tranh tài nguyên trong lúc drain có thể kéo dài thời gian hoàn tất thực tế; cần đo dưới mức đồng thời đại diện.

## 5. Timeout có nhiều lớp

| Lớp | Ví dụ | Hết hạn có thể dẫn tới |
|---|---|---|
| Downstream call | Timeout HTTP client, query timeout | Bỏ cuộc gọi đang chờ theo cơ chế tương ứng |
| Request | Deadline nghiệp vụ hoặc timeout async | Request trả lỗi hoặc hủy theo implementation |
| Proxy/client | Gateway timeout, client timeout | Client không tiếp tục đợi dù server có thể vẫn chạy |
| Shutdown phase | `timeout-per-shutdown-phase` | Lifecycle tiếp tục đóng sau giới hạn chờ |
| Container/platform | Thời gian grace trước force kill | Tiến trình còn chạy có thể bị kết thúc cưỡng bức |

Tăng timeout shutdown không tự tăng timeout của gateway hoặc downstream. Một client đã bỏ cuộc có thể không nhận được response thành công dù server kịp ghi dữ liệu trước lúc thoát.

Đặt deadline phù hợp cho các thao tác bên trong để request không chờ vô hạn. Với một request gồm nhiều bước nối tiếp và retry, tính ngân sách cho cả chuỗi thay vì mỗi lần gọi đều được chờ trọn cùng một timeout lớn.

Không dùng timeout shutdown như cơ chế kiểm soát độ trễ của request trong vận hành thường ngày. Đó là hai mục tiêu khác nhau.

## 6. timeout-per-shutdown-phase không phải timeout toàn tiến trình

Spring có thể dừng nhiều nhóm `SmartLifecycle` theo phase. Các thành phần phase cao thường dừng trước phase thấp; thành phần dừng bất đồng bộ phải gọi callback hoàn tất đúng lúc. [API SmartLifecycle](https://docs.spring.io/spring-framework/docs/6.2.9/javadoc-api/org/springframework/context/SmartLifecycle.html)

Vì thế cấu hình `30 s` không có nghĩa từ lúc nhận tín hiệu dừng đến khi JVM thoát luôn nhỏ hơn `30 s`. Ngoài phase web server còn có thể có các phase khác, cleanup và những thành phần cần đóng.

Cần đo:

```text
Thời gian shutdown ứng dụng
= thời gian thực tế của các bước/phases liên quan
  + cleanup và các phần kết thúc khác
```

Đây là mô hình ngân sách, không phải công thức rằng mọi phase đều chạy đủ timeout hoặc mọi tác vụ đều nối tiếp. Nếu phải ước lượng giới hạn bảo thủ, xét các phase nối tiếp thực sự tồn tại trong ứng dụng và kiểm tra bằng quan sát.

Khi tự triển khai lifecycle cho worker:

- Ngừng nhận việc mới trước khi thông báo đã dừng.
- Chỉ gọi callback sau khi công việc theo chính sách đã kết thúc hoặc đã được bàn giao hợp lệ.
- Không quên callback khiến lifecycle chờ tới hết hạn.
- Không báo hoàn tất sớm trong khi tác vụ còn dùng các tài nguyên sắp bị đóng.

Tránh chọn một phase tùy ý mà chưa đối chiếu với phase của những thành phần liên quan trong phiên bản đang dùng.

## 7. Thiết kế ngân sách kết thúc của nền tảng

Nếu nền tảng có thời gian grace hữu hạn, nên lập ngân sách:

```text
T_hook + T_application_shutdown + T_margin < T_platform_grace
```

Trong đó:

- `T_hook`: thời gian hook trước khi gửi tín hiệu dừng, nếu có.
- `T_application_shutdown`: thời gian đóng ứng dụng thực tế cần được cho phép.
- `T_margin`: phần dư cho độ trễ điều phối và biến động.
- `T_platform_grace`: giới hạn bên ngoài trước khi kết thúc cưỡng bức.

Ví dụ giả định:

| Khoản | Ngân sách minh họa |
|---|---:|
| Hook phục vụ rút route | 10 s |
| Drain HTTP và các phần đóng ứng dụng đã đo | 40 s |
| Dư địa | 15 s |
| Grace của nền tảng | 75 s |

`10 + 40 + 15 = 65 s`, còn khoảng trống so với `75 s`. Các số này chỉ minh họa cách suy nghĩ, không phải cấu hình mặc định nên sao chép.

Nếu ứng dụng có request hợp lệ kéo dài vài phút, giải quyết yêu cầu đó ở mô hình nghiệp vụ: tăng ngân sách có cơ sở, chia nhỏ công việc hoặc chuyển sang job bền vững. Một timeout tùy ý rất lớn có thể làm rollout và phục hồi kéo dài mà vẫn không bảo đảm request hoàn tất khi có lỗi máy.

## 8. Phối hợp trong Kubernetes

Khi Pod termination bắt đầu, kubelet và control plane thực hiện các công việc liên quan tới dừng container và cập nhật endpoint. Không nên hình dung đây là một giao dịch đồng bộ có xác nhận mọi proxy đã nhận cấu hình trước khi tiến trình bắt đầu đóng. [Quy trình termination của Pod](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)

Một phần Pod spec minh họa:

```yaml
spec:
  terminationGracePeriodSeconds: 75
  containers:
    - name: checkout
      image: checkout-service:example
      ports:
        - containerPort: 8080
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: 8080
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 1
```

Đây là đoạn trích, không phải manifest hoàn chỉnh. Image, port, xác thực probe và health path phải phù hợp với triển khai thực tế.

Nếu thêm `preStop`, thời gian của hook nằm trong grace period. Hook hoàn tất trước khi tín hiệu TERM thông thường được gửi tới container; nó không nhận thêm một ngân sách tách rời bên ngoài `terminationGracePeriodSeconds`. [Quy tắc container lifecycle hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)

Ví dụ tùy chọn trong một image thử nghiệm có `/bin/sh` và `sleep`:

```yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 10"]
```

Khoảng chờ này có thể là một phần chiến lược tạo thời gian cho cập nhật định tuyến. Nó không tự đổi availability trong Spring Boot, không kiểm tra router đã drain xong và không chứng minh mọi request được bảo toàn. Image tối giản cũng có thể không có các executable này.

Không đặt hook gần bằng toàn bộ grace period rồi kỳ vọng ứng dụng vẫn còn đủ thời gian xử lý SIGTERM. Việc tăng `terminationGracePeriodSeconds` phải đi cùng số liệu đo shutdown và mục tiêu rollout, không chỉ để che một hook bị treo.

## 9. Tín hiệu dừng phải đến được JVM

Graceful shutdown cần tiến trình có cơ hội thực thi quá trình đóng. Kiểm tra:

- Runtime gửi tín hiệu dừng phù hợp tới tiến trình ứng dụng.
- Entrypoint hoặc wrapper có chuyển tiếp tín hiệu đúng không.
- Thời gian stop của container đủ cho ngân sách ứng dụng.
- Công cụ chạy local có thực sự yêu cầu dừng có trật tự không.

Một container entrypoint dạng exec giúp giảm việc shell wrapper giữ tín hiệu, chẳng hạn:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/checkout-service.jar"]
```

Nếu dùng script để chuẩn bị rồi chạy JVM, thiết kế script chuyển quyền thực thi hoặc chuyển tiếp tín hiệu đúng. Chỉ thấy container đã dừng không chứng minh shutdown hook của ứng dụng đã chạy.

Trong môi trường thử nghiệm Docker, có thể dùng lệnh dừng container với thời gian chờ phù hợp, thay tên bằng container lab thực tế:

```text
docker stop --time 75 checkout-shutdown-lab
```

Không dùng force kill như phép kiểm tra graceful shutdown thông thường. Force kill là một tình huống khác cần kiểm tra độ bền dữ liệu và khả năng phục hồi.

## 10. Công việc nền không tự hoàn tất theo HTTP drain

Một endpoint trả `202 Accepted` rồi giao việc cho executor đã kết thúc phần HTTP. Việc nền còn chạy không nhất thiết nằm trong danh sách request mà web server đang drain.

Cần có chính sách riêng cho:

| Loại công việc | Câu hỏi khi đóng |
|---|---|
| Task executor | Có ngừng nhận task mới, chờ hàng đợi và giới hạn chờ không? |
| Scheduler | Có phát sinh thêm công việc trong lúc đang drain không? |
| Message consumer | Có dừng lấy message mới, xử lý/ack hoặc trả lại message ra sao? |
| Producer/exporter | Có flush hữu hạn, có thể mất dữ liệu nào? |
| SSE/WebSocket/stream dài | Có tín hiệu đóng, reconnect và điểm tiếp tục không? |

Kiểm tra cấu hình thực tế của bean được dùng. Một thuộc tính auto-configuration cho executor không nhất thiết điều khiển một executor ứng dụng tự tạo bằng `new` hoặc một thư viện khác.

Không chờ vô hạn cho mọi task. Công việc quan trọng và dài nên có cơ chế checkpoint, hàng đợi bền vững hoặc lưu trạng thái để instance khác có thể tiếp tục theo thiết kế.

Với message consumer, thứ tự commit nghiệp vụ và ack ảnh hưởng đến việc mất hoặc lặp xử lý. HTTP graceful shutdown không cung cấp đảm bảo giao nhận cho luồng message.

## 11. Giữ tài nguyên cần thiết tới khi công việc kết thúc

Một request đang chạy có thể vẫn cần connection pool, HTTP client, cache hoặc executor. Nếu một listener đóng chúng sớm, request có thể thất bại dù web server vẫn còn ngân sách chờ.

Nguyên tắc phối hợp:

```text
Ngừng nguồn tạo công việc
  → hoàn tất/bàn giao công việc đã nhận
  → đóng tài nguyên mà công việc đó dùng
```

Dùng lifecycle được quản lý và quan hệ phụ thuộc đúng thay vì tự đóng datasource hoặc shared client ngay khi vừa nhận một event “đang shutdown”.

`@PreDestroy` phù hợp cho cleanup theo vòng đời bean, nhưng không thay thế toàn bộ thiết kế drain. Một callback rất dài hoặc thao tác mạng không giới hạn vẫn có thể kéo dài việc kết thúc.

Với thay đổi dữ liệu nghiệp vụ, “client không nhận được response” không có nghĩa transaction chắc chắn chưa commit. Để retry an toàn, cân nhắc idempotency key, ràng buộc dữ liệu và cơ chế xử lý lặp phù hợp. Graceful shutdown làm giảm xác suất cắt ngang, không thay thế tính đúng đắn khi tiến trình có thể chết ở bất kỳ thời điểm nào.

## 12. Tạo endpoint chậm dành riêng cho lab

Ví dụ sau dùng Spring MVC và chỉ hoạt động khi bật profile `shutdown-lab`:

```java
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@Profile("shutdown-lab")
@RestController
public class ShutdownLabController {
    private static final Logger log =
            LoggerFactory.getLogger(ShutdownLabController.class);

    @GetMapping("/lab/slow")
    public Map<String, Object> slow(
            @RequestParam(defaultValue = "10") int seconds) {
        if (seconds < 1 || seconds > 45) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "seconds must be between 1 and 45");
        }

        String requestId = UUID.randomUUID().toString();
        log.info("lab request started id={} seconds={}", requestId, seconds);
        try {
            Thread.sleep(seconds * 1000L);
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            log.info("lab request interrupted id={}", requestId);
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE, "lab request interrupted", ex);
        }
        log.info("lab request completed id={}", requestId);
        return Map.of("requestId", requestId, "seconds", seconds);
    }
}
```

Đây là công cụ lab chặn một servlet thread để mô phỏng request dài, không phải mẫu triển khai xử lý chậm cho production. Với WebFlux, không chép `Thread.sleep` lên event-loop để thử; cần một mô phỏng bất đồng bộ phù hợp.

Request ID trong ví dụ dùng để đối chiếu log, không đưa nó thành tag metrics. Endpoint cũng không mô phỏng transaction hay tác vụ nền; mỗi trường hợp đó cần kiểm tra riêng.

## 13. Kiểm tra hoàn tất và hết hạn bằng hai lần chạy riêng

### 13.1. Request nằm trong ngân sách

1. Chạy ứng dụng lab với graceful shutdown và phase timeout `30 s`.
2. Từ một terminal khác gọi:

```text
curl.exe --max-time 60 "http://localhost:8080/lab/slow?seconds=10"
```

3. Sau khi log xác nhận request bắt đầu, yêu cầu dừng ứng dụng có trật tự ở terminal hoặc runtime tương ứng.
4. Xác nhận request đã nhận trước shutdown có cơ hội hoàn tất, client nhận response và tiến trình thoát sau đó.
5. Thử gửi request mới trong giai đoạn drain và ghi lại hành vi của server/client thực tế.

Đặt timeout client đủ lớn để phép thử không thất bại chỉ vì chính client ngừng đợi trước thời điểm cần quan sát.

### 13.2. Request vượt thời gian chờ

Ở một lần chạy sạch khác, gọi request `45 s`, chờ log bắt đầu rồi dừng khi phần thời gian còn lại lớn hơn phase timeout `30 s`.

Mục tiêu là xác nhận giới hạn chờ có hiệu lực, quan sát log và cách client bị ảnh hưởng. Không yêu cầu mọi server phải trả cùng status code hoặc ngắt request đúng một kiểu ở thời điểm hết hạn.

Thời điểm request bắt đầu và thời điểm dừng rất quan trọng. Nếu đợi gần xong `45 s` mới dừng, request có thể vẫn hoàn tất trong `30 s` còn lại và không còn là phép thử vượt ngân sách.

## 14. Kiểm thử trên đường định tuyến thực tế

Phép thử gọi trực tiếp một instance chỉ chứng minh một phần hành vi. Với cụm có proxy/load balancer:

1. Chạy ít nhất hai instance theo điều kiện lab phù hợp.
2. Tạo lưu lượng có thể phân biệt instance phục vụ qua log hoặc metadata được quản lý.
3. Rút một instance theo quy trình triển khai thật.
4. Đo khoảng thời gian tới request mới cuối cùng vào instance đó.
5. Đối chiếu request đã bắt đầu, request hoàn tất, lỗi client và thời điểm tiến trình thoát.
6. Thử các kết nối persistent và loại request quan trọng của hệ thống.
7. Kiểm tra năng lực còn lại đủ gánh tải trong lúc một instance drain.

Không chỉ đếm response `5xx`. Connection reset, timeout và lỗi kết nối phía client cũng phản ánh tác động của shutdown.

SSE hoặc WebSocket có thể kéo dài vô hạn so với request thông thường. Thiết kế tín hiệu kết thúc, reconnect và khôi phục vị trí nếu nghiệp vụ yêu cầu; không giải quyết bằng việc tăng grace period vô hạn.

## 15. Tín hiệu quan sát và tiêu chí đánh giá

Nên đối chiếu:

- Timestamp yêu cầu termination, readiness thay đổi và bắt đầu đóng server.
- Số request đang xử lý, tốc độ request mới và thời lượng phần còn lại.
- Log hoàn tất hoặc thất bại của những request lab đã xác định.
- Thời gian từng thành phần/phase đóng và thời điểm JVM thoát.
- Lỗi client, lỗi proxy và trạng thái kết thúc container.
- Tình trạng task/message chưa hoàn tất và kết quả phục hồi sau đó.

Metrics có thể không kịp được scrape sau khi server đóng hoặc trước lúc tiến trình thoát. Kết hợp dữ liệu từ client, proxy và log; không coi việc không có điểm metric cuối cùng là bằng chứng đã drain sạch.

Một mã thoát bị cưỡng bức cần được đối chiếu với sự kiện runtime. Không suy ra nguyên nhân duy nhất chỉ từ một con số mà bỏ qua việc hết grace, thiếu bộ nhớ hoặc thao tác vận hành khác.

## 16. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể gặp | Hướng xử lý |
|---|---|---|
| Readiness đã từ chối nhưng vẫn nhận request | Routing chậm cập nhật, client gọi trực tiếp hoặc kết nối cũ | Đo đường mạng thực tế và cơ chế drain |
| Request ngắn vẫn lỗi khi shutdown | Dependency bị đóng sớm hoặc proxy có deadline ngắn | Đối chiếu lifecycle tài nguyên và timeout nhiều lớp |
| Ứng dụng không có log graceful shutdown | JVM không nhận tín hiệu đúng hoặc bị force kill | Kiểm tra entrypoint, runtime và ngân sách stop |
| Tăng phase timeout nhưng vẫn bị kill sớm | Grace bên ngoài ngắn hơn tổng quy trình | Lập lại ngân sách hook, application shutdown và phần dư |
| Pod dùng gần hết grace trước SIGTERM | preStop tiêu tốn thời gian | Giảm/thiết kế lại hook hoặc tăng ngân sách có cơ sở |
| HTTP drain xong nhưng task bị mất | Task nền đã tách khỏi HTTP lifecycle | Quản lý executor/job và cơ chế lưu trạng thái riêng |
| Shutdown chờ tới hết hạn mỗi lần | Một lifecycle callback không báo hoàn tất | Kiểm tra callback, hàng đợi và task còn chạy |
| Retry tạo tác vụ trùng | Response bị cắt sau khi nghiệp vụ đã commit | Thiết kế idempotency và kiểm tra trạng thái kết quả |
| Test local tốt nhưng rollout vẫn lỗi | Chưa kiểm tra proxy, keep-alive và tải còn lại | Thử theo topology triển khai thật |

## 17. Bài thực hành

Thiết kế một quy trình dừng cho ứng dụng có HTTP request và một worker nền:

1. Viết rõ khi nào ngừng nhận việc mới ở mỗi nguồn.
2. Cấu hình graceful shutdown và ghi ngân sách timeout theo từng lớp.
3. Đo request ngắn, request dài hơn ngân sách và task tách khỏi response HTTP.
4. Thử dừng bằng tín hiệu có trật tự rồi so sánh với một lần kết thúc cưỡng bức trong lab.
5. Nếu dùng Kubernetes, tính cả preStop vào termination grace và đối chiếu bằng timestamp thực tế.
6. Kiểm tra việc retry không làm lặp thao tác nghiệp vụ ngoài chính sách.
7. Ghi những loại công việc cần checkpoint/bàn giao thay vì chờ tới khi xong.

Bản ghi kết quả cần có timeline, phản hồi client, thời gian thoát và kết quả công việc. Một dòng cấu hình `server.shutdown: graceful` chưa đủ để chứng minh quy trình đã đạt yêu cầu.

## 18. Tiêu chí hoàn thành

Quy trình đạt mục tiêu khi:

- Có cơ chế ngừng phân phối hoặc nhận việc mới đã được kiểm chứng.
- Request đang xử lý có thời gian hoàn tất phù hợp với deadline hợp lệ.
- Công việc nền và kết nối dài có chính sách lifecycle riêng.
- Tài nguyên không bị đóng trước những công việc còn cần dùng chúng.
- Tổng thời gian hook, drain, cleanup và phần dư phù hợp với grace của nền tảng.
- Hành vi khi hết hạn hoặc bị kết thúc đột ngột được hiểu và có khả năng phục hồi.
- Bằng chứng đến từ cả ứng dụng, client và hạ tầng định tuyến.

Shutdown có trật tự là sự phối hợp giữa nơi giao việc, nơi xử lý và nơi quyết định thời hạn sống của tiến trình. Khi ba phía dùng một ngân sách nhất quán và được kiểm tra cùng nhau, rollout có thể giảm gián đoạn mà vẫn kết thúc trong thời gian kiểm soát được.