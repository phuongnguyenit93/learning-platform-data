# Spring Boot health, readiness và shutdown trong kịch bản thử nghiệm

Trong kiểm thử độ tin cậy, một ứng dụng Spring Boot cần cho hệ thống điều phối biết ba điều khác nhau: tiến trình có còn hoạt động, instance có sẵn sàng nhận traffic và ứng dụng có thể dừng mà không làm hỏng các request đang xử lý hay không. Ba câu hỏi này tương ứng với liveness, readiness và graceful shutdown. Nếu dùng một health check duy nhất cho cả ba mục tiêu, hệ thống có thể restart nhầm khi một phụ thuộc tạm thời lỗi, tiếp tục gửi traffic tới instance chưa khởi tạo xong hoặc cắt ngang giao dịch khi triển khai phiên bản mới.

Spring Boot Actuator cung cấp health endpoint và các health group cho liveness/readiness. Spring Boot cũng có mô hình Application Availability để biểu diễn trạng thái sẵn sàng, cùng cơ chế graceful shutdown cho embedded web server. Các khả năng này cần được kiểm thử trong bối cảnh thực tế: phụ thuộc chậm hoặc mất kết nối, khởi động kéo dài, quá tải, rolling deployment và yêu cầu đang chạy khi nhận tín hiệu dừng.

Bài học này trình bày cách cấu hình và kiểm chứng health endpoint, phân biệt startup/liveness/readiness, kiểm tra hành vi của Kubernetes hoặc bộ cân bằng tải, và xác minh graceful shutdown. Trọng tâm là bằng chứng từ góc nhìn ứng dụng và người dùng: traffic mới có được điều hướng đúng không, request đang chạy có hoàn tất trong thời hạn không, và trạng thái dữ liệu có còn nhất quán sau khi instance dừng hay không.

## 1. Ba câu hỏi vận hành khác nhau

**Liveness** trả lời: tiến trình có còn ở trạng thái có thể tiếp tục chạy không? Nếu liveness thất bại liên tục, nền tảng điều phối thường restart container hoặc process. Liveness nên phản ánh lỗi nội tại nghiêm trọng như ứng dụng bị kẹt hoặc trạng thái runtime không thể phục hồi bằng cách tiếp tục phục vụ.

**Readiness** trả lời: instance này có nên nhận request mới ngay lúc này không? Nếu readiness thất bại, nền tảng điều phối thường ngừng định tuyến traffic mới tới instance. Process vẫn chạy để có thể hoàn tất khởi tạo, phục hồi hoặc xử lý shutdown.

**Graceful shutdown** trả lời: khi instance phải dừng, nó ngừng nhận request mới và xử lý request đang chạy như thế nào? Mục tiêu là rút instance khỏi phục vụ có trật tự, cho phép công việc đang thực hiện hoàn tất trong thời hạn và dừng các tài nguyên nền theo đúng vòng đời.

| Cơ chế | Ý nghĩa | Hành động điều phối thường thấy | Không nên dùng để |
|---|---|---|---|
| Startup probe | Ứng dụng đã khởi động xong chưa? | Chờ startup trước khi áp dụng liveness/readiness | Đánh giá sức khỏe lâu dài |
| Liveness | Process còn có thể tiếp tục chạy không? | Restart sau số lần probe thất bại liên tiếp | Báo mọi lỗi phụ thuộc bên ngoài |
| Readiness | Instance có nhận được traffic an toàn không? | Loại instance khỏi endpoint/service routing | Tự động restart process |
| Graceful shutdown | Instance dừng có trật tự không? | Drain traffic, hoàn tất request đang chạy rồi thoát | Thay thế kiểm tra durability và đối soát dữ liệu |

Một endpoint trả HTTP 200 chỉ cho biết phép kiểm tra đó đạt. Nó không tự chứng minh mọi hành trình nghiệp vụ hoạt động. Cần định nghĩa rõ health indicator đang đo gì và kiểm thử cả endpoint lẫn request thực tế.

## 2. Spring Boot Actuator và health endpoint

Spring Boot Actuator cung cấp endpoint quản trị và quan sát, trong đó health endpoint thường được truy cập qua đường dẫn /actuator/health khi web exposure được cấu hình phù hợp. Health endpoint có thể tổng hợp trạng thái của ứng dụng và các HealthIndicator được đăng ký.

Các trạng thái thường gặp gồm:

- **UP:** thành phần được kiểm tra đang hoạt động theo tiêu chí của indicator.
- **DOWN:** thành phần được kiểm tra không hoạt động.
- **OUT_OF_SERVICE:** thành phần không nên nhận traffic.
- **UNKNOWN:** chưa thể xác định trạng thái.

Health endpoint tổng hợp có thể bao gồm nhiều indicator như database, disk space, broker hoặc custom check. Điều này hữu ích cho dashboard, nhưng không có nghĩa mọi indicator nên tham gia liveness hoặc readiness. Phải cấu hình từng health group theo mục đích.

Một cấu hình cơ bản có thể bật Actuator và chỉ expose các endpoint cần thiết:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
~~~

Ví dụ chỉ minh họa cấu trúc. Trong hệ thống thật, cần áp dụng authentication, network policy và quy tắc hiển thị chi tiết phù hợp. Health endpoint có thể tiết lộ tên phụ thuộc, topology hoặc lỗi cấu hình nếu trả chi tiết cho người không có quyền.

Không nên expose toàn bộ management endpoints chỉ để phục vụ probe. Chỉ bật endpoint cần thiết và xác minh endpoint đó không làm lộ thông tin vận hành nhạy cảm.

## 3. Liveness và nguyên tắc không kéo lỗi phụ thuộc thành restart storm

Liveness nên tập trung vào khả năng tiếp tục chạy của chính ứng dụng. Nếu database tạm mất kết nối, điều đó không nhất thiết có nghĩa process cần restart. Nếu tất cả pod cùng đánh dấu liveness DOWN vì database lỗi, Kubernetes có thể restart đồng loạt các pod. Việc restart tạo thêm kết nối, tải khởi động và recovery work lên database đang gặp sự cố, khiến outage nặng hơn.

Một nguyên tắc quan trọng là không đưa các phụ thuộc từ xa như database, message broker, payment provider hoặc API bên ngoài vào liveness theo cách khiến lỗi của chúng restart ứng dụng. Lỗi phụ thuộc nên được xử lý bằng timeout, circuit breaker, retry có giới hạn, fallback, readiness hoặc chế độ suy giảm phù hợp.

Liveness có thể phát hiện các vấn đề nội tại như:
- Application thread hoặc event loop không còn tiến triển.
- Runtime ở trạng thái không thể phục hồi.
- Thành phần cốt lõi trong process bị hỏng và không thể xử lý request.
- Một trạng thái ứng dụng bị kẹt mà restart là hành động phục hồi đã được thiết kế.

Tuy nhiên, một health indicator kiểm tra quá sâu hoặc chờ lock có thể tự bị treo và gây false negative. Liveness check cần nhẹ, nhanh, giới hạn thời gian và không phụ thuộc vào tài nguyên đang bị nghẽn bởi request thông thường.

### Kiểm thử liveness

1. Khởi động ứng dụng và xác nhận liveness UP.
2. Làm database hoặc broker mất kết nối trong môi trường thử nghiệm.
3. Xác nhận liveness vẫn phản ánh trạng thái process, không DOWN chỉ vì phụ thuộc lỗi.
4. Kiểm tra readiness và các hành trình liên quan thay đổi theo chính sách.
5. Khôi phục phụ thuộc và xác nhận ứng dụng không cần restart hàng loạt để tiếp tục phục vụ.
6. Trong một kịch bản riêng, tạo lỗi nội tại có kiểm soát để xác minh liveness thất bại khi process thực sự không còn khả năng chạy.

Điều kiện đạt là lỗi phụ thuộc không gây restart không cần thiết, trong khi lỗi nội tại nghiêm trọng vẫn được phát hiện theo chính sách.

## 4. Readiness và quyết định nhận traffic

Readiness biểu diễn khả năng của một instance tiếp nhận request mới. Một ứng dụng có thể đã mở port nhưng chưa tải xong cấu hình, chưa hoàn tất migration, chưa làm ấm dữ liệu cần thiết hoặc chưa kết nối được tới một phụ thuộc bắt buộc. Trong giai đoạn đó, readiness nên là REFUSING_TRAFFIC.

Khi ứng dụng sẵn sàng, trạng thái có thể chuyển thành ACCEPTING_TRAFFIC. Khi instance chuẩn bị dừng, readiness chuyển về REFUSING_TRAFFIC để hệ thống định tuyến ngừng gửi request mới.

Readiness không nhất thiết phải thất bại khi mọi phụ thuộc tùy chọn gặp lỗi. Nếu ứng dụng vẫn cung cấp được các hành trình cốt lõi qua degraded mode, giữ instance ready có thể hợp lý. Nếu phụ thuộc bắt buộc cho mọi request an toàn đều không khả dụng, readiness có thể chuyển OUT_OF_SERVICE để loại instance khỏi traffic.

Một chính sách readiness cần xác định:
- Những điều kiện khởi tạo bắt buộc trước khi nhận traffic.
- Phụ thuộc nào là thiết yếu cho các request được định tuyến tới instance.
- Phụ thuộc tùy chọn nào có fallback và không làm instance unready.
- Hành vi khi chỉ một phần chức năng không khả dụng.
- Thời điểm chuyển readiness khi bắt đầu drain.
- Điều kiện chuyển lại ACCEPTING_TRAFFIC sau phục hồi.

Không nên dùng readiness như một bản sao của dashboard sức khỏe toàn hệ thống. Nó là quyết định admission cho instance cụ thể. Nếu một dependency chỉ ảnh hưởng một route, có thể cần degraded response ở route đó thay vì loại toàn bộ instance khỏi service.

## 5. ApplicationAvailability và trạng thái sẵn sàng trong Spring Boot

Spring Boot có mô hình Application Availability để biểu diễn trạng thái liveness và readiness. Có thể truy vấn trạng thái qua ApplicationAvailability và phát sự kiện AvailabilityChangeEvent để thay đổi trạng thái khi ứng dụng đi vào hoặc rời khỏi điều kiện nhận traffic.

Hai trạng thái thường dùng:

- **LivenessState.CORRECT** và **LivenessState.BROKEN**.
- **ReadinessState.ACCEPTING_TRAFFIC** và **ReadinessState.REFUSING_TRAFFIC**.

Ví dụ chuyển readiness về trạng thái từ chối traffic trong một tình huống ứng dụng cần drain:

~~~java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;

public final class TrafficDrain {
    private final ApplicationContext context;

    public TrafficDrain(ApplicationContext context) {
        this.context = context;
    }

    public void refuseNewTraffic() {
        AvailabilityChangeEvent.publish(
            context,
            this,
            ReadinessState.REFUSING_TRAFFIC
        );
    }
}
~~~

Đây là ví dụ minh họa cách phát sự kiện; trong ứng dụng thực tế, cần đặt thao tác chuyển trạng thái ở lifecycle hook hoặc orchestration point phù hợp và bảo đảm không có endpoint công khai tùy ý cho phép người dùng chuyển readiness.

Có thể đọc trạng thái hiện tại bằng ApplicationAvailability:

~~~java
ReadinessState state =
    applicationAvailability.getReadinessState();
~~~

Không nên chỉ kiểm tra biến trạng thái trong unit test. Cần xác minh health group readiness phản ánh trạng thái đó qua HTTP và bộ điều phối thực sự ngừng route traffic tới instance.

## 6. Cấu hình health group liveness và readiness

Khi dùng Spring Boot Actuator, có thể bật probe health group để tạo các endpoint riêng cho liveness và readiness. Ví dụ:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Các thuộc tính và hành vi cụ thể cần đối chiếu với phiên bản Spring Boot đang dùng. Khi probes được bật, các health group thường được cung cấp tại:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

Nếu cấu hình add-additional-paths được hỗ trợ và bật, Spring Boot còn có thể cung cấp các đường dẫn probe ngắn trên cổng ứng dụng chính:

~~~text
/livez
/readyz
~~~

Các đường dẫn trên cổng chính giúp tránh trường hợp management port còn hoạt động trong khi cổng HTTP phục vụ người dùng đã hỏng. Cần kiểm thử đúng đường dẫn được triển khai và cấu hình routing của môi trường; không giả định endpoint xuất hiện chỉ vì đã thêm dependency Actuator.

Trong ví dụ, readiness group có thêm db vì giả sử database là phụ thuộc bắt buộc để instance nhận các request cốt lõi. Nếu ứng dụng có degraded mode đọc từ replica hoặc chỉ tạm ngừng một chức năng, không nên tự động thêm mọi dependency vào readiness. Hãy chọn indicator theo hợp đồng phục vụ của instance.

## 7. HealthIndicator và cách kiểm tra phụ thuộc

Một HealthIndicator tùy chỉnh có thể biểu diễn trạng thái của thành phần nội bộ hoặc phụ thuộc. Với ứng dụng MVC/blocking, có thể triển khai HealthIndicator; với ứng dụng reactive, cân nhắc ReactiveHealthIndicator để không chặn event loop.

Ví dụ tối giản:

~~~java
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component
public class QueueHealthIndicator implements HealthIndicator {
    private final QueueClient queueClient;

    public QueueHealthIndicator(QueueClient queueClient) {
        this.queueClient = queueClient;
    }

    @Override
    public Health health() {
        boolean reachable = queueClient.isReachable();
        if (reachable) {
            return Health.up().build();
        }
        return Health.down().withDetail("reason", "queue_unreachable").build();
    }
}
~~~

Ví dụ này cần được hoàn thiện trong ứng dụng thật: thao tác kiểm tra phải có timeout, không tạo tải đáng kể, không để exception làm lộ secret và không giữ thread lâu. Không nên thực hiện truy vấn nặng hoặc gọi nhiều API bên ngoài trong mỗi lần probe.

Cần phân biệt:
- **Dependency health:** phụ thuộc có đáp ứng phép kiểm tra hay không.
- **Application readiness:** instance có thể nhận traffic theo hợp đồng hay không.
- **Business capability:** một hành trình cụ thể có thể hoàn tất hay không.

Một queue có thể DOWN nhưng ứng dụng vẫn ready nếu chức năng gửi thông báo có thể tạm hoãn an toàn. Một database có thể UP nhưng giao dịch vẫn thất bại vì connection pool cạn hoặc constraint lỗi. Health indicator không thay thế synthetic transaction hoặc test nghiệp vụ.

## 8. Kubernetes startup, liveness và readiness probes

Kubernetes cung cấp ba loại probe thường dùng:

- **Startup probe:** cho phép ứng dụng có thời gian khởi động; liveness và readiness chưa được áp dụng cho đến khi startup probe thành công.
- **Liveness probe:** nếu thất bại đủ số lần theo cấu hình, kubelet restart container.
- **Readiness probe:** nếu thất bại, Pod không được xem là sẵn sàng nhận traffic qua Service endpoints.

Ví dụ manifest minh họa:

~~~yaml
startupProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  failureThreshold: 30

livenessProbe:
  httpGet:
    path: /livez
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 1
~~~

Đây chỉ là ví dụ cấu trúc, không phải cấu hình mặc định phù hợp mọi ứng dụng. Startup probe cần đủ thời gian cho thời gian khởi động thực tế. Liveness cần tránh timeout ngắn đến mức tạo restart do tải tạm thời. Readiness cần phát hiện instance không nhận traffic an toàn nhưng không dao động theo một lỗi ngắn không đáng kể.

Lưu ý quan trọng: nếu dùng cùng readiness endpoint làm startup probe, endpoint đó phải chỉ chuyển UP sau khi startup hoàn tất. Một số ứng dụng cần health group riêng cho startup hoặc điều kiện sẵn sàng khởi tạo khác. Chọn endpoint phản ánh đúng mốc startup.

### Kiểm thử hành vi của Kubernetes

- Xác nhận Pod chưa Ready trong lúc ứng dụng khởi tạo.
- Xác nhận startup probe cho phép startup kéo dài mà không bị liveness restart sớm.
- Làm readiness fail và quan sát Pod bị loại khỏi endpoints.
- Làm liveness fail có kiểm soát và quan sát restart count tăng theo chính sách.
- Khôi phục điều kiện và xác nhận Pod trở lại Ready.
- Kiểm tra rolling update không làm mất toàn bộ capacity khi nhiều Pod lần lượt rời traffic.

Không chỉ kiểm tra HTTP response tại localhost. Hãy quan sát Pod condition, EndpointSlice/Service endpoints, restart count và request thực tế qua Service hoặc ingress.

## 9. Chọn nội dung health group theo kiến trúc

Một ứng dụng có thể có nhiều nhóm phụ thuộc. Không phải tất cả đều cần tham gia readiness. Hãy phân loại:

| Phụ thuộc | Liveness | Readiness | Hành vi khi lỗi |
|---|---|---|---|
| Database chính cho mọi thao tác ghi | Không | Có thể, nếu không còn đường phục vụ cốt lõi an toàn | Read-only hoặc từ chối ghi |
| Recommendation service | Không | Thường không | Tắt gợi ý hoặc dùng kết quả mặc định |
| Payment provider | Không | Tùy phạm vi instance và chức năng đang phục vụ | Pending, fallback tương thích hoặc từ chối thanh toán |
| Message broker cho notification | Không | Thường không nếu có queue bền vững khác | Trì hoãn thông báo |
| Identity provider | Không | Tùy khả năng xác minh quyền cục bộ an toàn | Từ chối chức năng nhạy cảm nếu không xác minh được |
| Local configuration đã tải | Có thể là điều kiện nội tại | Có nếu thiếu cấu hình khiến request không an toàn | Không nhận traffic |
| Thread pool hoặc event loop bị kẹt | Có thể qua cơ chế phát hiện nội tại | Có thể | Restart hoặc loại instance tùy nguyên nhân |

Nếu readiness group chứa database và database lỗi, toàn bộ instance có thể bị loại khỏi traffic dù một số chức năng đọc từ cache vẫn an toàn. Đó có thể là lựa chọn đúng nếu mọi request được định tuyến đều cần database; nếu không, có thể quá nghiêm ngặt. Phải đánh giá theo route và hợp đồng thực tế.

Tránh health check phụ thuộc vòng: readiness gọi một service khác, service đó lại gọi readiness của ứng dụng, hoặc probe đi qua cùng đường đang bị lỗi. Health check nên kiểm tra thành phần ở ranh giới rõ ràng và không tạo dependency cycle.

## 10. Kiểm thử trạng thái readiness trong Spring Boot

Có thể kiểm thử availability state bằng test Spring context và xác minh health endpoint. Ví dụ khung kiểm thử:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.availability.ApplicationAvailability;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReadinessStateTest {

    @Autowired
    ApplicationContext context;

    @Autowired
    ApplicationAvailability availability;

    @Test
    void refusesTrafficWhenReadinessChanges() {
        AvailabilityChangeEvent.publish(
            context,
            this,
            ReadinessState.REFUSING_TRAFFIC
        );

        assertThat(availability.getReadinessState())
            .isEqualTo(ReadinessState.REFUSING_TRAFFIC);
    }
}
~~~

Đây là ví dụ kiểm tra trạng thái trong context. Nên bổ sung HTTP assertion cho readiness health group, xác minh phản hồi không đạt readiness (thường ánh xạ OUT_OF_SERVICE/DOWN sang HTTP 503 theo health status mapping) và kiểm tra lại sau khi chuyển về ACCEPTING_TRAFFIC.

Các ca nên có:
1. Sau startup hoàn tất, readiness chuyển ACCEPTING_TRAFFIC.
2. Trước startup hoàn tất, readiness không nhận traffic.
3. Khi phát REFUSING_TRAFFIC, readiness endpoint phản ánh trạng thái không sẵn sàng.
4. Khi phục hồi và phát ACCEPTING_TRAFFIC, endpoint trở lại UP.
5. Một dependency tùy chọn lỗi không làm readiness fail nếu degraded mode vẫn đáp ứng hợp đồng.
6. Một dependency thiết yếu lỗi làm readiness fail khi instance không còn xử lý an toàn.
7. Probe endpoint phản hồi trong timeout và không bị khóa bởi health indicator chậm.

Nếu test thay đổi availability state dùng chung Spring context, cần reset trạng thái sau test hoặc dùng context riêng để tránh ảnh hưởng test khác.

## 11. Kiểm thử startup chậm và khởi tạo phụ thuộc

Startup có thể chậm vì migration, tải cấu hình, warm cache, kết nối broker hoặc khởi tạo schema. Nếu liveness bắt đầu quá sớm, container có thể bị restart trước khi có cơ hội hoàn tất.

Kịch bản:
- Tạo một startup delay có kiểm soát trong môi trường test.
- Xác nhận process đã chạy nhưng readiness chưa ACCEPTING_TRAFFIC.
- Xác minh startup probe còn trong ngân sách và liveness chưa restart container.
- Cho startup hoàn tất.
- Xác nhận readiness UP và instance được thêm vào endpoints.
- Thử một lần startup vượt quá ngưỡng để xác minh nền tảng xử lý thất bại theo policy.

Cần ghi:
- Thời gian từ process start đến ApplicationReadyEvent.
- Thời gian từ ApplicationReadyEvent đến readiness UP.
- Thời gian từ readiness UP đến khi nhận request đầu tiên qua service.
- Số lần probe thất bại và số lần restart.
- Lỗi khởi tạo nếu startup không hoàn tất.

Không dùng readiness UP chỉ vì Spring context đã được tạo. Một ứng dụng có thể còn cần khởi tạo dữ liệu, tải khóa hoặc xác minh schema trước khi nhận request.

## 12. Kiểm thử phụ thuộc lỗi và degraded readiness

Một tình huống thường gặp là phụ thuộc tùy chọn bị lỗi trong khi ứng dụng vẫn có thể phục vụ các chức năng quan trọng. Hãy kiểm tra rằng health group không làm toàn bộ Pod bị loại khỏi traffic một cách không cần thiết.

Ví dụ:
- Recommendation service lỗi: endpoint liveness vẫn UP; readiness vẫn UP nếu trang sản phẩm có thể bỏ gợi ý; route gợi ý trả fallback.
- Payment provider lỗi: readiness phụ thuộc vào thiết kế. Nếu instance vẫn phục vụ đọc và tạo yêu cầu pending an toàn, có thể giữ ready; nếu mọi request được route tới instance đều cần thanh toán trực tiếp, readiness có thể fail cho instance hoặc cần định tuyến riêng.
- Database ghi lỗi: readiness có thể fail cho instance nếu không còn hành trình cốt lõi nào xử lý an toàn; nếu read-only mode được hỗ trợ, cần xác định readiness có nghĩa là nhận traffic đọc hay nhận mọi loại request.

Điểm quan trọng là readiness của Pod thường là tín hiệu nhị phân cho routing tổng thể. Nó không thể mô tả đầy đủ mọi chức năng của một ứng dụng đa route. Với degraded service, cần kết hợp readiness với response semantics và SLI theo hành trình.

## 13. Graceful shutdown trong Spring Boot

Graceful shutdown giúp embedded web server ngừng nhận kết nối hoặc request mới và cho các request đang xử lý cơ hội hoàn tất trong một khoảng thời gian. Spring Boot hỗ trợ graceful shutdown cho các embedded server phổ biến khi được cấu hình.

Cấu hình thường dùng:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
~~~

Khi ApplicationContext đóng, Spring quản lý vòng đời các thành phần và web server thực hiện shutdown theo cơ chế graceful. Thời gian timeout-per-shutdown-phase giới hạn thời gian chờ của từng lifecycle phase; cần đọc tài liệu của phiên bản Spring Boot đang dùng và tính cả các phase khác trong ngân sách shutdown.

Graceful shutdown không có nghĩa mọi công việc nền tự động hoàn tất. Các executor, scheduled job, message listener, consumer và tác vụ async cần có chính sách dừng riêng: ngừng nhận công việc mới, hoàn tất hoặc trả lại message đang xử lý, commit/ack đúng thời điểm và đóng tài nguyên.

### Điều kiện cần kiểm tra

- Request mới không được đưa vào instance đang drain.
- Request đang xử lý có thời gian hoàn tất trong giới hạn.
- Request vượt quá shutdown deadline được xử lý theo policy rõ.
- Transaction và message không bị xác nhận trước khi commit.
- Connection pool, executor và listener dừng theo thứ tự phù hợp.
- Instance thoát trước khi nền tảng gửi tín hiệu kill cưỡng bức.
- Sau restart, công việc chưa hoàn tất có thể được retry an toàn.

## 14. Readiness trước shutdown và traffic draining

Khi bắt đầu drain, readiness nên chuyển sang REFUSING_TRAFFIC để báo cho hệ thống định tuyến ngừng gửi request mới. Sau đó, ứng dụng chờ các đường routing cập nhật và để các request đang chạy hoàn tất.

Trong Kubernetes, khi Pod bị terminating, readiness và EndpointSlice thay đổi theo quá trình termination. Việc cập nhật routing không phải lúc nào cũng tức thời. Có thể cần một giai đoạn drain được thiết kế rõ, phối hợp readiness, load balancer, preStop hook và terminationGracePeriodSeconds.

Một thứ tự khái niệm:

~~~text
Deployment / operator requests termination
        |
        v
Application enters REFUSING_TRAFFIC
        |
        v
Readiness probe fails
        |
        v
Service / ingress stops routing new traffic
        |
        v
In-flight requests drain
        |
        v
Spring Boot graceful web-server shutdown
        |
        v
Executors / listeners / resources stop
        |
        v
Process exits before termination deadline
~~~

Thời gian drain phải nằm trong termination grace period của nền tảng. Nếu có preStop hook, thời gian hook thường cũng tiêu thụ ngân sách termination. Cần chừa thời gian cho propagation, request dài nhất được phép, shutdown lifecycle và khoảng dự phòng.

Không nên chỉ chèn một sleep cố định rồi giả định traffic đã ngừng. Hãy xác minh từ load balancer hoặc Service endpoints rằng instance không còn nhận request mới. Nếu hệ thống có keep-alive connection hoặc HTTP/2 streams, kiểm tra cách server và proxy xử lý connection đang mở theo cấu hình thực tế.

## 15. Cấu hình Kubernetes termination và giới hạn thời gian

Một Pod có thể đặt thời gian chờ kết thúc:

~~~yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: application
      ports:
        - containerPort: 8080
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
~~~

Đây chỉ là ví dụ minh họa để nhấn mạnh ngân sách thời gian; một sleep hook không tự chứng minh traffic đã drain. Trong hệ thống thật, preStop có thể gọi một endpoint drain có xác thực hoặc thực hiện hành động phù hợp với môi trường. Cần bảo đảm hook không tạo thêm thời gian chờ ngoài ngân sách đã tính.

Ví dụ cấu hình ứng dụng dùng timeout 25 giây và termination grace period 40 giây chỉ có ý nghĩa khi phần thời gian còn lại đủ cho preStop, propagation và các lifecycle phase. Hãy đo thực tế thay vì chỉ cộng các giá trị cấu hình.

Kubernetes có thể gửi SIGTERM khi bắt đầu dừng container và SIGKILL sau khi hết grace period. Nếu ứng dụng chưa hoàn tất khi bị SIGKILL, request hoặc transaction có thể bị cắt. Vì vậy, kiểm thử phải xác minh thời gian shutdown thực tế nằm trong giới hạn và không phụ thuộc vào một khoảng grace quá ngắn.

## 16. Kiểm thử request đang chạy trong lúc shutdown

Một bài test graceful shutdown cần có ít nhất một request đang chạy khi tín hiệu dừng được gửi. Nếu chỉ dừng một ứng dụng không có traffic, test chưa chứng minh được khả năng drain.

Có thể tạo test-only endpoint mô phỏng công việc dài:

~~~java
@RestController
class ShutdownTestController {

    private final CountDownLatch entered;
    private final CountDownLatch release;

    ShutdownTestController(
        CountDownLatch entered,
        CountDownLatch release
    ) {
        this.entered = entered;
        this.release = release;
    }

    @GetMapping("/test/slow")
    String slowRequest() throws InterruptedException {
        entered.countDown();
        release.await();
        return "completed";
    }
}
~~~

Đây là fixture dành riêng cho kiểm thử. Không expose endpoint điều khiển barrier trong production.

Quy trình kiểm thử:
1. Khởi động ứng dụng trên cổng ngẫu nhiên.
2. Gửi request tới endpoint chậm và chờ tín hiệu xác nhận request đã vào handler.
3. Gửi tín hiệu đóng ApplicationContext hoặc SIGTERM trong một thread điều phối khác.
4. Xác minh readiness chuyển REFUSING_TRAFFIC và routing ngừng đưa request mới vào.
5. Giải phóng request đang chạy trước shutdown deadline.
6. Xác minh request nhận response hoàn tất.
7. Xác minh process thoát trong thời hạn.
8. Gửi một request mới qua routing và xác nhận nó được chuyển tới instance còn khỏe hoặc bị từ chối theo policy.

Cần dùng client và server thật trong integration test nếu muốn kiểm chứng network behavior. MockMvc có thể kiểm tra controller và health endpoint trong context, nhưng không chứng minh embedded server drain kết nối thực tế.

## 17. Kiểm thử timeout shutdown và request không thể hoàn tất

Không phải request nào cũng hoàn tất trước shutdown deadline. Cần kiểm tra tình huống request bị treo, phụ thuộc không phản hồi hoặc xử lý nền vượt thời gian cho phép.

Kịch bản:
- Khởi chạy một request dài hơn timeout shutdown.
- Bắt đầu shutdown.
- Xác minh server chờ đến giới hạn cấu hình.
- Kiểm tra request bị kết thúc hoặc connection đóng theo hành vi server.
- Xác minh transaction không commit một phần hoặc xác nhận message trước khi xử lý xong.
- Khởi động instance mới và kiểm tra thao tác retry/đối soát không tạo duplicate.

Không nên kéo dài timeout vô hạn để giữ mọi request. Một request không giới hạn có thể ngăn deployment hoàn tất. Cần deadline cho request, cancellation và cơ chế xử lý công việc chưa hoàn tất.

Với HTTP request ghi dữ liệu, client có thể không biết thao tác đã commit hay chưa nếu kết nối bị đóng trước khi nhận response. Hãy kiểm thử idempotency key hoặc trạng thái truy vấn để client có thể xác định kết quả thay vì gửi một giao dịch mới.

## 18. Shutdown của message listener và executor

Spring Boot graceful web server shutdown tập trung vào request nhận qua embedded server. Message listener và executor có lifecycle riêng.

Với message consumer:
- Ngừng nhận message mới khi shutdown bắt đầu.
- Chờ message đang xử lý hoàn tất trong thời hạn.
- Chỉ ACK/commit offset sau khi xử lý bền vững.
- Nếu không hoàn tất, để broker giao lại theo semantics đã cấu hình.
- Xác minh retry không tạo tác động nghiệp vụ trùng.

Với executor:
- Ngừng nhận task mới.
- Chờ task đang chạy trong thời hạn.
- Hủy task chưa bắt đầu nếu policy yêu cầu.
- Đảm bảo task bị hủy không để lại trạng thái dở dang.
- Đóng connection, thread pool và tài nguyên theo thứ tự.

Với scheduled job:
- Ngăn lịch mới bắt đầu trong khi shutdown.
- Xác định job đang chạy có được hoàn tất hay checkpoint.
- Tránh hai instance cùng thực hiện một job sau rolling deployment nếu không có lock hoặc idempotency.

Kiểm thử cần ghi số task/message đang chạy, số hoàn tất, số retry, số bị trả lại và trạng thái cuối. Không suy ra tất cả công việc đã drain chỉ từ log “ApplicationContext closed”.

## 19. Kiểm thử rolling deployment và capacity

Trong rolling deployment, các instance lần lượt rời khỏi routing và được thay thế. Một cấu hình health/shutdown đúng ở một Pod chưa chắc bảo đảm toàn hệ thống không outage nếu nhiều Pod cùng rời traffic hoặc capacity còn lại không đủ.

Cần kiểm tra:
- Readiness của phiên bản mới chỉ UP sau khi khởi tạo xong.
- Pod cũ chuyển REFUSING_TRAFFIC trước khi dừng nhận request.
- MaxUnavailable và MaxSurge phù hợp với năng lực còn lại.
- PodDisruptionBudget phản ánh mức dự phòng mong muốn.
- Load balancer cập nhật endpoint trong thời gian dự kiến.
- Request đang chạy trên Pod cũ hoàn tất hoặc được retry an toàn.
- Phiên bản mới tương thích schema trong giai đoạn rolling.
- Không có khoảng thời gian toàn bộ Pod đều unready.

Đo availability ở góc nhìn client trong suốt deployment. Ghi số Pod Ready, endpoint đang phục vụ, request success/error, latency và thời gian mỗi Pod drain. Kiểm tra cả tải cao vì capacity còn lại có thể quá tải khi một phần instance rời cụm.

## 20. Kiểm thử các trường hợp lỗi phổ biến

| Tình huống | Hành vi mong đợi | Bằng chứng cần thu |
|---|---|---|
| Startup kéo dài | Startup probe cho đủ thời gian; readiness chưa UP | Startup duration, probe events, restart count |
| Database tạm lỗi | Liveness không restart hàng loạt; readiness theo policy | Liveness/readiness, dependency errors, traffic |
| Dependency tùy chọn lỗi | Instance vẫn ready nếu hành trình cốt lõi còn đáp ứng | Fallback, SLI theo route, Pod endpoints |
| Process bị kẹt | Liveness phát hiện và điều phối restart | Probe failure, restart event, recovery time |
| Readiness chuyển REFUSING_TRAFFIC | Instance bị loại khỏi routing | Availability state, EndpointSlice, request routing |
| Shutdown có request đang chạy | Request hoàn tất trong giới hạn hoặc được xử lý an toàn | Request timeline, response, transaction state |
| Shutdown vượt deadline | Process bị kết thúc theo policy; thao tác có thể retry an toàn | Shutdown duration, termination event, idempotency |
| Message listener đang xử lý | ACK sau commit hoặc message được giao lại | Delivery count, ack/offset, business record |
| Management port còn sống nhưng app port lỗi | Probe trên main port phát hiện nếu cấu hình dùng additional path | Probe endpoint, app connector và management connector |
| Nhiều Pod drain đồng thời | Capacity còn lại vẫn giữ SLO | Ready replicas, ingress, latency, error rate |

Mỗi ca cần có workload, điều kiện fault, ngưỡng dừng và tiêu chí phục hồi cụ thể. Không dùng một lần gọi health endpoint thành công làm bằng chứng duy nhất.

## 21. Quan sát và bằng chứng cần thu thập

Để phân tích đúng, cần liên kết sự kiện Spring Boot, Kubernetes và traffic thực tế bằng cùng mốc thời gian.

### Tín hiệu ứng dụng

- LivenessState và ReadinessState.
- AvailabilityChangeEvent cùng thời điểm chuyển trạng thái.
- Health group status và thời gian phản hồi.
- ApplicationReadyEvent và thời điểm startup hoàn tất.
- Bắt đầu shutdown, đóng web server và đóng ApplicationContext.
- Số request đang chạy, executor task và message listener đang hoạt động.
- Exception, timeout và lỗi dependency trong giai đoạn drain.

### Tín hiệu nền tảng

- Pod phase và Pod conditions.
- Startup/liveness/readiness probe result.
- Restart count và termination reason.
- EndpointSlice hoặc Service endpoint membership.
- SIGTERM, preStop và thời gian termination.
- Số replica Ready và capacity còn lại.

### Tín hiệu người dùng và nghiệp vụ

- Request mới được route tới instance nào.
- Tỷ lệ request thành công, timeout và connection reset.
- Latency p50/p95/p99.
- Giao dịch đã commit, pending, failed hoặc unknown.
- Message được ACK, retry hoặc trả lại.
- Thời gian drain và thời gian đạt lại SLO sau deployment.

Dùng run ID, pod name, instance ID, request ID và transaction ID để nối bằng chứng. Tránh dùng các định danh có cardinality cao làm nhãn metric; giữ chi tiết trong log/trace có kiểm soát truy cập.

## 22. Ví dụ cấu hình tổng hợp cho một dịch vụ Spring Boot

Đoạn dưới đây kết hợp probe endpoint và graceful shutdown. Cần điều chỉnh theo phiên bản Spring Boot, embedded server, môi trường và hợp đồng readiness thực tế.

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db
~~~

Kubernetes có thể cấu hình startup, liveness, readiness và termination grace period tương ứng:

~~~yaml
spec:
  terminationGracePeriodSeconds: 40
  containers:
    - name: service
      ports:
        - containerPort: 8080
      startupProbe:
        httpGet:
          path: /readyz
          port: 8080
        periodSeconds: 5
        failureThreshold: 30
      livenessProbe:
        httpGet:
          path: /livez
          port: 8080
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      readinessProbe:
        httpGet:
          path: /readyz
          port: 8080
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
~~~

Trong ví dụ, readiness bao gồm db vì giả định database là phụ thuộc bắt buộc. Nếu service có khả năng phục vụ degraded mode khi database lỗi, cần xem lại việc đưa db vào readiness group. Thời gian shutdown 25 giây cũng cần được đối chiếu với termination grace period 40 giây, preStop hook và thời gian drain thực tế.

Không sao chép cấu hình ví dụ vào production mà chưa kiểm tra:
- Phiên bản Spring Boot có hỗ trợ các property đang dùng.
- Endpoint được expose trên đúng cổng.
- Probe path khớp với cấu hình ứng dụng.
- Readiness phản ánh hợp đồng phục vụ, không phải mọi dependency.
- Shutdown timeout đủ cho request và lifecycle phase nhưng vẫn nhỏ hơn termination deadline.
- Security policy bảo vệ management endpoint.

## 23. Quy trình kiểm thử đầu cuối

Một chu kỳ kiểm thử có thể chia thành các giai đoạn:

### Baseline
1. Khởi động ứng dụng.
2. Ghi thời điểm process start, ApplicationReadyEvent và readiness UP.
3. Gửi synthetic transaction qua Service/ingress.
4. Xác nhận liveness, readiness và các hành trình cốt lõi đạt.

### Dependency failure
1. Tiêm lỗi vào một phụ thuộc tùy chọn.
2. Xác minh liveness vẫn UP.
3. Xác minh readiness và fallback theo chính sách.
4. Đo SLI theo từng hành trình.
5. Khôi phục phụ thuộc và xác nhận trạng thái hội tụ.

### Process failure
1. Tạo lỗi nội tại có kiểm soát trong môi trường test.
2. Xác minh liveness thất bại theo ngưỡng.
3. Quan sát restart và startup probe.
4. Xác minh instance chỉ nhận traffic sau khi readiness UP.

### Graceful shutdown
1. Duy trì workload có request ngắn và request dài.
2. Bắt đầu drain và chuyển readiness sang REFUSING_TRAFFIC.
3. Xác nhận routing ngừng gửi request mới tới instance.
4. Gửi SIGTERM hoặc đóng context để kích hoạt graceful shutdown.
5. Theo dõi request, executor và listener đang chạy.
6. Xác minh process thoát trong termination grace period.
7. Đối soát giao dịch và message chưa hoàn tất.
8. Kiểm tra service vẫn giữ SLO khi instance khác tiếp nhận tải.

### Rolling deployment
1. Triển khai phiên bản mới với readiness ban đầu chưa đạt.
2. Xác nhận phiên bản mới chỉ nhận traffic sau startup.
3. Drain từng Pod cũ.
4. Đo availability và latency toàn cụm.
5. Xác minh không có request hoặc message bị mất/trùng ngoài semantics.
6. Xác nhận mọi instance và chức năng trở lại trạng thái ổn định.

## 24. Tiêu chí đạt và các lỗi cấu hình thường gặp

Một bài kiểm thử đạt khi:
- Startup probe phân biệt được khởi tạo chậm với process hỏng.
- Liveness chỉ phản ánh lỗi nội tại cần restart.
- Readiness chỉ nhận traffic khi instance đáp ứng hợp đồng tối thiểu.
- Lỗi phụ thuộc tùy chọn không loại toàn bộ instance khỏi traffic nếu degraded mode vẫn an toàn.
- Phụ thuộc thiết yếu lỗi dẫn tới hành vi readiness hoặc rejection đã định.
- Khi drain, readiness từ chối traffic mới trước khi instance dừng.
- Request đang chạy được hoàn tất trong deadline hoặc được xử lý theo cơ chế retry/đối soát an toàn.
- Executor và listener dừng có trật tự.
- Process thoát trước termination deadline.
- Rolling deployment giữ availability và capacity trong ngưỡng.
- Bằng chứng ứng dụng, nền tảng và nghiệp vụ có thể đối chiếu.

Các lỗi thường gặp:

| Lỗi | Hậu quả | Cách phát hiện |
|---|---|---|
| Đưa database vào liveness | Restart storm khi database lỗi | Tiêm database outage và theo dõi restart count |
| Dùng health tổng hợp cho readiness | Dependency tùy chọn làm Pod unready | Làm lỗi từng dependency và quan sát endpoints |
| Không có startup probe | Restart ứng dụng khởi động chậm | Mô phỏng cold start và quan sát liveness |
| Probe trên management port riêng | Probe xanh dù app port không nhận traffic | Làm hỏng app connector nhưng giữ management port |
| Readiness không chuyển khi drain | Traffic mới tiếp tục tới Pod sắp dừng | Quan sát request routing sau REFUSING_TRAFFIC |
| Shutdown timeout lớn hơn grace period | Container bị SIGKILL khi chưa drain xong | Đo shutdown duration và termination reason |
| Chỉ test không có request đang chạy | Không chứng minh graceful handling | Dùng request có barrier/latch |
| ACK message trước khi commit | Mất message khi shutdown | Dừng consumer giữa xử lý và xác minh ledger |
| Không có idempotency | Retry sau connection close tạo giao dịch trùng | Đối chiếu transaction ID |
| Không kiểm tra capacity rolling | Outage khi nhiều Pod cùng drain | Chạy workload gần peak trong deployment |

## 25. Checklist hoàn tất

- [ ] Đã phân biệt startup, liveness, readiness và graceful shutdown.
- [ ] Đã bật và expose đúng Actuator health endpoint cần thiết.
- [ ] Đã cấu hình liveness không phụ thuộc các dịch vụ bên ngoài.
- [ ] Đã chọn dependency readiness theo hợp đồng phục vụ của instance.
- [ ] Đã kiểm tra ApplicationAvailability và các trạng thái ACCEPTING_TRAFFIC/REFUSING_TRAFFIC.
- [ ] Đã xác minh health group trả đúng trạng thái và HTTP status.
- [ ] Đã kiểm tra probe trên cổng ứng dụng chính nếu kiến trúc yêu cầu.
- [ ] Đã thử startup chậm, dependency failure và process failure riêng biệt.
- [ ] Đã kiểm tra readiness thay đổi trong quá trình drain.
- [ ] Đã kiểm thử request đang chạy khi shutdown bắt đầu.
- [ ] Đã kiểm tra timeout shutdown và request có kết quả chưa rõ.
- [ ] Đã kiểm tra message listener, executor và scheduled job.
- [ ] Đã căn chỉnh Spring lifecycle timeout với Kubernetes termination grace period.
- [ ] Đã kiểm tra rolling deployment dưới tải đại diện.
- [ ] Đã đối chiếu request, transaction, message và trạng thái cuối.
- [ ] Đã lưu metric, event, log, probe result và timeline đủ để tái dựng.

Spring Boot health và shutdown là các tín hiệu điều khiển vòng đời instance. Liveness bảo vệ khỏi process không thể tiếp tục chạy; readiness kiểm soát instance có được nhận traffic; graceful shutdown cho phép rút instance khỏi phục vụ có trật tự. Khi ba cơ chế được cấu hình theo đúng hợp đồng nghiệp vụ và kiểm thử dưới dependency failure, startup delay, request đang chạy và rolling deployment, hệ thống có thể phục hồi và triển khai mà không tạo outage không cần thiết hoặc làm sai trạng thái giao dịch.
