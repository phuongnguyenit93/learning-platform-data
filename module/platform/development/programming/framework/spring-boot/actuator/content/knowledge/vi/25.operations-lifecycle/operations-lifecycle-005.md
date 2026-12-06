# Theo dõi AvailabilityChangeEvent trong chu kỳ sống ứng dụng

Một tiến trình Java còn chạy không có nghĩa nó đã sẵn sàng nhận request. Một ứng dụng có thể đang nạp dữ liệu, đang rút khỏi bộ cân bằng tải hoặc gặp lỗi nội bộ không thể tự phục hồi. Spring Boot biểu diễn các quyết định này bằng trạng thái availability và phát `AvailabilityChangeEvent` khi cập nhật trạng thái.

Theo dõi sự kiện giúp liên hệ những gì diễn ra trong ứng dụng với readiness probe, liveness probe, log triển khai và hành vi định tuyến bên ngoài. Bài học này hướng dẫn đọc đúng hai loại trạng thái, ghi nhận sự kiện nhẹ và kiểm chứng tác động của chúng qua Spring Boot Actuator.

## 1. Phân biệt liveness và readiness

Spring Boot có hai nhóm trạng thái thường dùng:

| Loại trạng thái | Giá trị | Ý nghĩa vận hành |
|---|---|---|
| `LivenessState` | `CORRECT` | Trạng thái nội bộ cho phép ứng dụng hoạt động hoặc tự phục hồi |
| `LivenessState` | `BROKEN` | Có lỗi nội bộ khiến ứng dụng không thể tự phục hồi theo chính sách đã chọn |
| `ReadinessState` | `ACCEPTING_TRAFFIC` | Ứng dụng sẵn lòng nhận lưu lượng |
| `ReadinessState` | `REFUSING_TRAFFIC` | Ứng dụng chưa hoặc không muốn nhận lưu lượng |

Liveness và readiness là hai chiều khác nhau. Một instance có thể `CORRECT` nhưng `REFUSING_TRAFFIC`, chẳng hạn khi context đã khởi tạo nhưng runner còn nạp dữ liệu cần thiết.

Không đánh dấu liveness `BROKEN` chỉ vì một dịch vụ ngoài ứng dụng tạm lỗi. Restart nhiều instance thường không sửa được một database chung đang ngừng hoạt động và còn có thể làm hệ thống khó phục hồi hơn. Chọn readiness, fallback hoặc cơ chế xử lý lỗi theo vai trò thật sự của dependency. [Hướng dẫn application availability](https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html)

Trạng thái availability là thông tin nội bộ của từng instance. Nó không tự khẳng định toàn bộ cluster khỏe, mọi request sẽ thành công hoặc mọi dependency đều hoạt động.

## 2. Vai trò của AvailabilityChangeEvent

`AvailabilityChangeEvent<S>` mang một trạng thái thuộc kiểu `AvailabilityState`. Các thành phần có thể phát sự kiện để cập nhật trạng thái; thành phần khác lắng nghe để ghi nhận hoặc phản ứng. API cung cấp `getState()` và các phương thức `publish(...)`. [API AvailabilityChangeEvent](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/availability/AvailabilityChangeEvent.html)

Luồng phối hợp có thể hình dung:

```mermaid
flowchart LR
    A[Lifecycle hoặc chính sách ứng dụng] --> B[AvailabilityChangeEvent]
    B --> C[ApplicationAvailability]
    B --> D[Listener log hoặc telemetry]
    C --> E[Health indicator availability]
    E --> F[Readiness hoặc liveness probe]
    F --> G[Hạ tầng định tuyến hoặc restart]
```

Sơ đồ mô tả trách nhiệm, không quy định thứ tự gọi giữa mọi listener.

Phát sự kiện không trực tiếp gửi lệnh tới Kubernetes hay load balancer. Hạ tầng phải đọc probe hoặc có cơ chế tích hợp phù hợp rồi mới thực hiện hành động theo cấu hình của nó.

Đây cũng không phải bus sự kiện phân tán. Phát trên context của instance A không tự cập nhật availability trong instance B.

## 3. Theo dõi các mốc khởi động thông thường

Trong một lần khởi động thành công theo lifecycle Spring Boot:

```text
Context được refresh
  → ApplicationStartedEvent
  → AvailabilityChangeEvent: LivenessState.CORRECT
  → ApplicationRunner và CommandLineRunner
  → ApplicationReadyEvent
  → AvailabilityChangeEvent: ReadinessState.ACCEPTING_TRAFFIC
```

Thứ tự trên được Spring Boot mô tả trong danh sách application events. Nó giải thích vì sao `ApplicationStartedEvent` chưa đồng nghĩa các runner đã hoàn tất. [Thứ tự application events](https://docs.spring.io/spring-boot/reference/features/spring-application.html)

Một bảng trạng thái để diễn giải:

| Giai đoạn | Liveness | Readiness | Điều cần hiểu |
|---|---|---|---|
| Đang khởi tạo | Chưa được xem là live | Chưa sẵn sàng | HTTP probe có thể chưa truy cập được |
| Context đã khởi tạo, startup task còn chạy | `CORRECT` | `REFUSING_TRAFFIC` | Tiến trình có thể tiếp tục hoàn tất startup |
| Hoàn tất startup thông thường | `CORRECT` | `ACCEPTING_TRAFFIC` | Sẵn sàng theo lifecycle mặc định |
| Chính sách runtime tạm rút instance | Có thể vẫn `CORRECT` | `REFUSING_TRAFFIC` | Chờ điều kiện phục hồi hoặc điều phối tiếp |

Không mặc định sẽ nhận một event cho mọi trạng thái mặc định ban đầu. Một giá trị mà API trả về trước khi có event cùng loại không phải bằng chứng đã tồn tại một sự kiện tương ứng trong log.

Nếu startup ném lỗi trước giai đoạn ready, không nên kỳ vọng chuỗi thành công hoàn chỉnh. Cần đối chiếu `ApplicationFailedEvent` và log exception, thay vì tìm một readiness event mà lifecycle chưa bao giờ đi tới.

## 4. Viết listener nhẹ để ghi nhận

Ví dụ một bean theo dõi cả liveness và readiness:

```java
package com.example.checkout;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.AvailabilityState;
import org.springframework.boot.availability.LivenessState;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class AvailabilityEventLogger {
    private static final Logger log =
            LoggerFactory.getLogger(AvailabilityEventLogger.class);

    @EventListener
    public void onAvailabilityChange(AvailabilityChangeEvent<?> event) {
        AvailabilityState state = event.getState();

        if (state instanceof LivenessState) {
            log.info("availability type=liveness state={} eventTime={}",
                    state, event.getTimestamp());
        }
        else if (state instanceof ReadinessState) {
            log.info("availability type=readiness state={} eventTime={}",
                    state, event.getTimestamp());
        }
    }
}
```

Listener đọc trực tiếp payload của event. Nó không phải gọi database hoặc HTTP để tìm lại trạng thái vừa được thông báo.

`eventTime` là timestamp của application event, không phải duration. Để tính khoảng thời gian giữa các trạng thái trong cùng tiến trình, cần một cách theo dõi thời gian riêng và xác định rõ điểm bắt đầu/kết thúc.

Không log toàn bộ event source hoặc đối tượng exception nếu chưa biết chúng chứa gì. Log trạng thái, loại và thông tin định danh instance đã được hệ thống logging quản lý thường đủ để đối chiếu lifecycle.

### Listener không phải nơi làm tác vụ dài

Theo cơ chế mặc định, application event listener thường chạy đồng bộ trên thread phát sự kiện. Một listener gọi mạng chậm có thể trì hoãn startup, shutdown hoặc chính thao tác đổi trạng thái. [Lưu ý về application listeners](https://docs.spring.io/spring-boot/reference/features/spring-application.html)

Giữ listener ngắn, tránh ném exception từ thao tác telemetry và không thực hiện retry vô hạn. Nếu chuyển việc xử lý sang nền, cần thiết kế hàng đợi, giới hạn và hành vi khi ứng dụng đóng; không mặc định thứ tự hoàn tất vẫn giống xử lý đồng bộ.

## 5. Khi chỉ quan tâm một loại trạng thái

Có thể khai báo kiểu generic cụ thể:

```java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ReadinessEventListener {
    @EventListener
    public void onReadinessChange(
            AvailabilityChangeEvent<ReadinessState> event) {
        ReadinessState state = event.getState();
        // Ghi nhận nhẹ trạng thái hoặc chuyển tiếp tới telemetry đã thiết kế.
    }
}
```

Ví dụ này là lựa chọn thay cho listener tổng quát khi nhu cầu chỉ liên quan readiness. Không cần cài cả hai để ghi cùng một bản tin hai lần.

Sự kiện mang một trạng thái mới được công bố, nhưng ứng dụng có thể phát lặp lại cùng trạng thái. Vì vậy “số event nhận được” không nhất thiết bằng “số lần chuyển từ ready sang unready”. Nếu cần đếm transition, so sánh với trạng thái trước theo từng loại và định nghĩa rõ cách xử lý lần đầu.

## 6. Đọc trạng thái hiện tại bằng ApplicationAvailability

Listener phù hợp để theo dõi dòng sự kiện. Khi cần kiểm tra trạng thái tại một thời điểm, inject `ApplicationAvailability`:

```java
import org.springframework.boot.availability.ApplicationAvailability;
import org.springframework.boot.availability.LivenessState;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.stereotype.Service;

@Service
public class AvailabilityReader {
    private final ApplicationAvailability availability;

    public AvailabilityReader(ApplicationAvailability availability) {
        this.availability = availability;
    }

    public LivenessState liveness() {
        return availability.getLivenessState();
    }

    public ReadinessState readiness() {
        return availability.getReadinessState();
    }
}
```

Interface này cũng cho phép lấy event gần nhất theo loại bằng `getLastChangeEvent(...)`; kết quả có thể là `null` nếu chưa nhận event tương ứng. Nó không lưu một lịch sử đầy đủ mọi lần thay đổi. [API ApplicationAvailability](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/availability/ApplicationAvailability.html)

Không giả định một listener khác đã cập nhật mọi bộ nhớ trạng thái trước khi listener của mình chạy. Nếu đang xử lý event, payload là thông tin trực tiếp về thông báo đó. Khi cần một snapshot hiện tại ở bên ngoài callback, đọc `ApplicationAvailability` theo vòng đời bình thường.

Đặc biệt, bên trong listener `ApplicationReadyEvent`, readiness có thể vẫn chưa là `ACCEPTING_TRAFFIC`, vì availability event tương ứng được phát sau mốc này. Tránh dùng giả định sai về thứ tự để báo một lỗi readiness không có thật.

## 7. Phát thay đổi readiness theo chính sách ứng dụng

Một thành phần nội bộ có thể công bố trạng thái bằng API hỗ trợ:

```java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Service;

@Service
public class ReadinessPublisher {
    private final ApplicationContext applicationContext;

    public ReadinessPublisher(ApplicationContext applicationContext) {
        this.applicationContext = applicationContext;
    }

    public void refuseTraffic() {
        AvailabilityChangeEvent.publish(
                applicationContext,
                ReadinessState.REFUSING_TRAFFIC);
    }

    public void acceptTraffic() {
        AvailabilityChangeEvent.publish(
                applicationContext,
                ReadinessState.ACCEPTING_TRAFFIC);
    }
}
```

Đoạn mã chỉ minh họa cơ chế phát sự kiện; nó không tự quyết định điều kiện được phép gọi hai phương thức. Không tự công bố các phương thức này thành API quản trị công khai.

Ví dụ chính sách hợp lý: một instance tạm ngừng nhận việc mới để xử lý một trạng thái nội bộ có thể phục hồi, rồi chỉ nhận lại sau khi điều kiện cần đã ổn định. Việc nhận lại phải bảo đảm instance không ở giai đoạn drain/shutdown và các điều kiện bắt buộc khác vẫn đạt.

Publishing readiness không tự hủy request đang chạy và không tự chặn mọi HTTP request tới thẳng instance. Router hoặc orchestrator cần quan sát tín hiệu, cập nhật đích và áp dụng chính sách. Những client bỏ qua lớp định tuyến có thể tiếp tục gọi địa chỉ instance.

## 8. Tránh nhiều thành phần ghi đè quyết định của nhau

Nếu thành phần A phát `REFUSING_TRAFFIC` vì đang bảo trì, còn thành phần B phát `ACCEPTING_TRAFFIC` vì cache vừa phục hồi, B có thể làm mất ý định bảo trì của A.

`ApplicationAvailability` không phải bộ tổng hợp tự hiểu mọi nguyên nhân unready trong ứng dụng. Cần một nơi chịu trách nhiệm điều phối, hoặc dùng các health indicator được kết hợp theo health group nếu đó là mô hình phù hợp.

Một chính sách readiness tổng hợp có thể dựa trên:

```text
Cho phép nhận lưu lượng khi:
  startup đã hoàn tất
  AND không ở chế độ bảo trì
  AND không đang shutdown/drain
  AND các điều kiện phục vụ bắt buộc đã đạt
```

Cần bảo vệ quy tắc này trước các cuộc đua giữa tác vụ phục hồi và shutdown. Không để một callback recovery đến muộn đưa instance đang đóng trở lại trạng thái nhận lưu lượng.

Cũng tránh phát event trong vòng lặp nhanh chỉ vì một tín hiệu dao động. Dùng ngưỡng, khoảng ổn định hoặc cơ chế chống dao động phù hợp ở nơi ra quyết định; listener chỉ nên quan sát kết quả.

## 9. Xử lý công việc khởi tạo bắt buộc đúng mốc

Nếu một dữ liệu bắt buộc phải sẵn sàng trước khi ứng dụng nhận request, `ApplicationRunner` hoặc `CommandLineRunner` thường là nơi rõ ràng để hoàn tất công việc startup đó. Lifecycle mặc định chỉ đi tới mốc ready sau các runner.

Một nhầm lẫn thường gặp:

```text
Listener ApplicationReadyEvent phát REFUSING_TRAFFIC
  → mong ứng dụng giữ unready cho tới khi tác vụ nền hoàn tất
```

Nhưng ngay sau `ApplicationReadyEvent`, Spring Boot còn phát `ACCEPTING_TRAFFIC` theo chuỗi mặc định. Quyết định vừa phát có thể bị ghi đè. Không dựa vào mẫu này để xây một startup gate tin cậy.

Nếu thật sự cần warm-up bất đồng bộ sau mốc ready, thiết kế một điều kiện readiness riêng hoặc một cơ chế điều phối phù hợp với lifecycle. Kiểm tra bằng probe thực tế trong khoảng warm-up, không chỉ bằng log bên trong callback.

Không dùng listener availability để bắt đầu một tác vụ startup dài rồi chờ đồng bộ ngay trong listener; điều đó vừa khó hiểu mốc lifecycle vừa kéo dài đường phát sự kiện.

## 10. Quan sát qua health probes của Actuator

Dự án cần Actuator. Có thể bật health probe groups trong môi trường local để kiểm tra:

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
GET /actuator/health/liveness
GET /actuator/health/readiness
```

Actuator lấy availability để biểu diễn qua các health indicator tương ứng. Nếu dùng mapping mặc định và không có tùy biến khác, readiness chấp nhận thường là `UP`, readiness từ chối là `OUT_OF_SERVICE`; phản hồi HTTP theo mapping health tương ứng. [Health probes và application lifecycle](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Kiểm tra cả status code lẫn nội dung JSON. Authentication, path và management port phải khớp với cấu hình probe của môi trường; một lỗi `401` không phải một trạng thái `REFUSING_TRAFFIC` hợp lệ đã được probe đọc thành công.

Nếu health group đã thêm các indicator khác, group có thể không `UP` dù `ReadinessState` đang chấp nhận. Ngược lại, chỉ nhìn global `/actuator/health` không cho biết chính xác availability event nào vừa diễn ra.

Khi management port riêng, probe thành công trên cổng quản trị không tự chứng minh cổng phục vụ nghiệp vụ nhận kết nối bình thường. Đối chiếu thiết kế probe và đường mạng thực tế của ứng dụng.

## 11. Thời điểm bên ngoài nhìn thấy thay đổi có thể chậm hơn event

Các mốc sau khác nhau:

```text
Ứng dụng phát REFUSING_TRAFFIC
  → probe được gọi ở lần kiểm tra tiếp theo
  → hạ tầng đánh giá số lần thất bại theo cấu hình
  → danh sách đích/đường định tuyến được cập nhật
  → lưu lượng mới giảm hoặc ngừng tới instance
```

Giữa các mốc có độ trễ. Một số kết nối đang tồn tại hoặc request đang chạy vẫn có thể tiếp tục theo hành vi của server, proxy và giao thức.

Khi thử drain, ghi nhận timestamp ở ứng dụng, kết quả probe và lưu lượng tới instance. Không lấy thời điểm ghi log event làm bằng chứng mọi router đã ngừng gửi request ngay lập tức.

Nếu không có orchestrator hoặc load balancer tiêu thụ readiness, sự kiện vẫn cập nhật thông tin nội bộ nhưng không tự tạo ra chính sách định tuyến bên ngoài.

## 12. Theo dõi khi ứng dụng đóng có trật tự

Trong quá trình shutdown được hỗ trợ, readiness có thể chuyển về từ chối nhận lưu lượng trong khi liveness vẫn đúng. Điều này phù hợp với mục tiêu rút instance ra khỏi phục vụ thay vì biểu diễn một lỗi nội bộ cần restart. Probe cũng có thể ngừng truy cập được khi HTTP server đóng. [Availability trong giai đoạn shutdown](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Ví dụ cấu hình graceful shutdown rõ ràng:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

`timeout-per-shutdown-phase` là thời gian cho mỗi shutdown phase tương ứng, không nên diễn giải thành một deadline toàn cục duy nhất cho mọi thành phần. Ngân sách kết thúc tiến trình của môi trường phải phù hợp với toàn bộ quy trình.

Availability event không tự thay thế graceful shutdown. Cần phối hợp chính sách ngừng request mới, chờ request đang chạy và thời gian chấm dứt tiến trình.

Nếu tiến trình bị kill cưỡng bức hoặc máy mất điện, listener có thể không chạy và log cuối có thể không được ghi. Không dùng sự vắng mặt của một shutdown event như bằng chứng ứng dụng vẫn còn sống; theo dõi thêm tín hiệu bên ngoài.

## 13. Biến sự kiện thành dữ liệu vận hành hữu ích

Một bộ quan sát tối thiểu có thể gồm:

- Log chuyển trạng thái theo instance, kèm timestamp và lý do đã được chuẩn hóa ở nơi ra quyết định.
- Thời gian từ khởi động tới sẵn sàng theo một định nghĩa mốc rõ ràng.
- Số lần chuyển sang refusing trong runtime, phân biệt với các mốc triển khai bình thường.
- Thời gian ở trạng thái không nhận lưu lượng.
- Probe status, request đang chạy và tốc độ request của cùng instance.

Nếu thêm nhãn metrics, giữ tập giá trị hữu hạn như loại trạng thái hoặc nhóm lý do được kiểm soát. Không đưa stack trace, exception message hoặc request ID vào nhãn.

Event chỉ phản ánh instance phát nó; aggregation toàn cụm cần định nghĩa riêng. Chẳng hạn “hai instance unready trong lúc rolling deployment” khác với “mọi instance cùng unready vì một dependency chung”.

Không mặc định mọi lần chuyển sang `REFUSING_TRAFFIC` đều cần gửi một thông báo sự cố. Đặt alert theo ảnh hưởng, thời gian kéo dài, số instance sẵn sàng và các tín hiệu dịch vụ liên quan.

## 14. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| Không thấy readiness accepting ngay trong ApplicationReadyEvent | Availability event đến sau mốc ready event | Đọc đúng event hoặc kiểm tra trạng thái sau callback |
| Vừa phát refusing nhưng ứng dụng nhanh chóng accepting | Một publisher khác hoặc lifecycle mặc định ghi đè | Xác định nơi sở hữu readiness và thứ tự cập nhật |
| Readiness đã refusing nhưng vẫn có request trực tiếp | Chưa có consumer định tuyến hoặc đang có độ trễ cập nhật | Kiểm tra probe, router và đường gọi client |
| Database lỗi làm nhiều pod restart | Đưa dependency chung vào quyết định liveness | Đánh giá lại ý nghĩa lỗi và chính sách phục hồi |
| Listener làm startup chậm | I/O hoặc xử lý dài trên thread sự kiện | Giữ callback nhẹ và tổ chức tác vụ ở đúng lifecycle |
| Event log bị lặp | Phát lặp trạng thái hoặc listener chồng nhau | Phân biệt publication với transition; kiểm tra đăng ký |
| Một listener nhận event từ nhiều context | Ứng dụng có context cha–con | Giới hạn phạm vi và đối chiếu nguồn/context phù hợp |
| Không thấy event shutdown cuối | Kết thúc cưỡng bức hoặc hệ thống log đã đóng | Đối chiếu trạng thái tiến trình và telemetry bên ngoài |
| Readiness API accepting nhưng group health không UP | Group còn indicator khác hoặc mapping đã tùy biến | Kiểm tra thành phần group và cấu hình health |
| Tăng bộ đếm event rồi gọi đó là số sự cố | Bao gồm cả startup/shutdown bình thường và event lặp | Định nghĩa transition, giai đoạn và mức ảnh hưởng |

Với một ứng dụng có nhiều context, Spring có thể chuyển event từ context con tới context tổ tiên. Cần hiểu phạm vi listener khi diễn giải các bản tin cùng loại; không mặc định mỗi bản tin đều là một lần thay đổi độc lập của toàn ứng dụng.

## 15. Bài thực hành

Trong môi trường thử nghiệm có Actuator:

1. Thêm một listener nhẹ để log liveness và readiness.
2. Bật probe groups và khởi động ứng dụng.
3. Đối chiếu log `ApplicationStartedEvent`, runner, `ApplicationReadyEvent` và availability events nếu có các listener cho những mốc đó.
4. Thêm một runner thử nghiệm có công việc khởi tạo hữu hạn; quan sát readiness trước và sau khi hoàn tất.
5. Sau khi ứng dụng ready, dùng một lời gọi nội bộ được kiểm soát để phát `REFUSING_TRAFFIC`.
6. Đọc trạng thái hiện tại qua `ApplicationAvailability` và kiểm tra HTTP readiness probe.
7. Chỉ phát `ACCEPTING_TRAFFIC` trở lại khi các điều kiện thử nghiệm đã phục hồi và không đang shutdown.
8. Kiểm tra liveness vẫn đúng trong tình huống readiness tạm từ chối.
9. Thực hiện graceful shutdown, đối chiếu log với khả năng truy cập probe và request đang xử lý.

Không cần tạo endpoint thay đổi readiness để làm bài này. Có thể kích hoạt từ một thành phần thử nghiệm hoặc test harness được quản lý trong môi trường riêng.

Ghi rõ sự khác nhau giữa thời điểm phát event, thời điểm API nội bộ được đọc và thời điểm router thực sự đổi hướng lưu lượng. Nếu thử không có router, nêu rõ phạm vi kết luận chỉ tới trạng thái và probe.

## 16. Tiêu chí hoàn thành

Sau bài học, cần thực hiện được:

- Phân biệt liveness với readiness và chọn đúng ý nghĩa cho từng lỗi.
- Giải thích các mốc availability trong startup và shutdown thông thường.
- Theo dõi event mà không làm callback trở thành tác vụ dài hoặc gây lỗi lifecycle.
- Đọc snapshot hiện tại bằng `ApplicationAvailability` và nhận biết giới hạn lịch sử.
- Phát readiness có chủ đích, tránh nhiều publisher ghi đè nhau hoặc nhận lại lưu lượng khi đang drain.
- Kiểm chứng trạng thái qua probe và hiểu độ trễ của consumer bên ngoài.
- Phân biệt lifecycle bình thường, mất dữ liệu quan sát và sự cố ảnh hưởng dịch vụ.

`AvailabilityChangeEvent` giúp ứng dụng công bố quyết định về khả năng hoạt động và tiếp nhận lưu lượng. Giá trị vận hành xuất hiện khi quyết định đó có chủ sở hữu rõ ràng, được ghi nhận đúng mốc và được kiểm chứng trên đường probe tới hệ thống điều phối.