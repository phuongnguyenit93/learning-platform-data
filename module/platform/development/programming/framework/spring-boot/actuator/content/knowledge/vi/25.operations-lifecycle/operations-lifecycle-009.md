# Kiểm tra hành vi readiness và dữ liệu quan sát khi ứng dụng dừng

Khi một instance Spring Boot dừng, ít nhất bốn việc có thể diễn ra gần nhau: readiness đổi trạng thái, web server ngừng nhận request mới, request đang chạy được drain và đường xuất dữ liệu quan sát bắt đầu đóng. Nếu chỉ kiểm tra một lần `/actuator/health/readiness`, bạn có thể bỏ lỡ chuyển trạng thái hoặc diễn giải sai một lỗi kết nối.

Một phép kiểm tra đáng tin cậy cần kết hợp trạng thái trong ứng dụng, kết quả HTTP probe, hành vi định tuyến và dữ liệu ở client. Spring Boot Actuator cung cấp những điểm quan sát hữu ích, nhưng endpoint cũng chịu vòng đời của server. Nó không phải một kênh luôn còn sống để báo rằng tiến trình đã kết thúc.

Bài này lấy Spring Boot 3.5 và một ứng dụng JAR với embedded web server làm mốc. Các mẫu minh họa phục vụ môi trường phát triển hoặc staging có thể dừng và khởi động lại. Không cần mở shutdown endpoint để thực hiện kiểm tra nếu môi trường đã có cơ chế dừng mềm phù hợp.

## 1. Phân biệt bốn trạng thái thường bị gộp làm một

| Lớp | Câu hỏi cần trả lời | Nguồn quan sát |
|---|---|---|
| Availability của ứng dụng | Ứng dụng có muốn nhận thêm traffic không? | `ApplicationAvailability`, sự kiện availability. |
| HTTP health probe | Có đọc được health group, và response là gì? | `/actuator/health/readiness` hoặc đường bổ sung. |
| Điều phối traffic | Proxy hoặc nền tảng còn chọn instance cho request mới không? | Discovery, EndpointSlice, ingress, load balancer. |
| Công việc thực tế | Request đã nhận có hoàn tất và dữ liệu có được xử lý đúng không? | Client, log, trace và hệ thống nghiệp vụ. |

`ReadinessState` có hai giá trị chính: `ACCEPTING_TRAFFIC` và `REFUSING_TRAFFIC`. Giá trị thứ hai diễn đạt việc ứng dụng không muốn nhận traffic; nền tảng cần phản ứng bằng cơ chế định tuyến của nó. [Spring Boot: ReadinessState](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/ReadinessState.html).

Bản thân một enum không tự rút hết kết nối ở load balancer. Tương tự, một response probe thất bại không chứng minh mọi request đang chạy đã bị hủy.

## 2. Hành vi mong đợi theo vòng đời dừng

Mô hình tổng quát:

```text
Đang phục vụ
  readiness: ACCEPTING_TRAFFIC
  server: nhận request theo cấu hình bình thường
          |
          v
Bắt đầu đóng theo lifecycle
          |
          v
Graceful shutdown
  readiness: REFUSING_TRAFFIC
  server: từ chối request mới theo cơ chế server
  request đã nhận: có cơ hội hoàn tất trong ngân sách
          |
          v
Đóng hoàn tất
  context/server không còn phục vụ
  không còn probe HTTP trực tiếp từ tiến trình đó
```

Tài liệu Spring Boot mô tả readiness là `REFUSING_TRAFFIC` trong graceful shutdown, đồng thời lưu ý HTTP probes cũng có thể ngừng nhận traffic. Vì vậy, trạng thái availability lúc dừng không phải lúc nào cũng đọc được từ bên ngoài qua HTTP. [Spring Boot: Probe Lifecycle](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes.lifecycle).

Bạn có thể quan sát các chuỗi hợp lệ như:

```text
HTTP 200 -> HTTP 503 -> lỗi kết nối
```

hoặc:

```text
HTTP 200 -> lỗi kết nối
```

Chuỗi thứ hai chưa đủ để kết luận readiness không chuyển. Connector có thể đã đóng trước lần probe tiếp theo. Điều cần làm là đối chiếu với bằng chứng khác trong ứng dụng và nền tảng.

Mốc nhận yêu cầu dừng, mốc đổi availability, mốc probe đọc được và mốc routing cập nhật không phải một timestamp duy nhất. Không đặt yêu cầu tất cả phải thay đổi trong cùng một mili giây.

## 3. Chuẩn bị endpoint và đường kiểm tra

Một cấu hình minh họa:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

Với cấu hình đường mặc định, kiểm tra hai vị trí:

| Đường | Điều nó giúp quan sát |
|---|---|
| `http://instance:9090/actuator/health/readiness` | Readiness qua management server. |
| `http://instance:8080/readyz` | Readiness group qua cổng server chính. |

Spring Boot cho phép bật probes ngoài Kubernetes và thêm `/readyz`, `/livez` trên cổng chính. Điều này hữu ích vì management context riêng không dùng toàn bộ hạ tầng web giống cổng ứng dụng. [Spring Boot: Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Các đường dẫn trên phải được điều chỉnh nếu có base path hoặc path tùy biến. Chính sách mạng và bảo mật phải cho phép nguồn kiểm tra truy cập đúng phạm vi; không cần công khai toàn bộ endpoint quản trị.

Phép kiểm tra cũng cần một request nghiệp vụ đi qua đường người dùng thật, chẳng hạn ingress hoặc service. Đọc probe trực tiếp của instance không xác nhận mọi proxy bên ngoài đã cập nhật định tuyến.

## 4. Ghi nhận availability từ bên trong ứng dụng

Có thể dùng một listener nhẹ để tạo mốc bổ sung:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ReadinessLifecycleLog {

    private static final Logger log =
            LoggerFactory.getLogger(ReadinessLifecycleLog.class);

    @EventListener
    public void onReadinessChange(
            AvailabilityChangeEvent<ReadinessState> event) {
        log.info("readiness_changed state={}", event.getState());
    }
}
```

Spring Boot hỗ trợ đọc trạng thái bằng `ApplicationAvailability` và lắng nghe thay đổi bằng `AvailabilityChangeEvent`. Listener giúp biết sự kiện đã được phát trong tiến trình, bổ sung cho probe bên ngoài. [Spring Boot: Managing Availability](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-availability.managing).

Giữ listener nhanh. Không gọi một API ngoài hoặc thực hiện thao tác chờ dài chỉ để ghi nhận sự kiện dừng. Event listener và logging cũng có vòng đời; không tự tạo một dependency mạng mới làm shutdown kéo dài.

Log nên được gắn với instance, phiên bản triển khai và timestamp theo quy ước hạ tầng. Nếu có nhiều application context, cần hiểu nguồn sự kiện và tránh diễn giải sự kiện lặp như nhiều lần dừng độc lập.

Một dòng log chứng minh sự kiện đã được xử lý tới điểm ghi log đó. Nó chưa chứng minh load balancer đã rút instance, request cuối đã hoàn tất hoặc log đã được lưu bền ở nơi tập trung.

## 5. Tách thử nghiệm readiness khỏi thử nghiệm đóng context

Một thử nghiệm hữu ích là đổi readiness trong lúc server vẫn chạy, để kiểm tra riêng đường probe và phản ứng định tuyến. Có thể có một thành phần nội bộ như:

```java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;

public final class ReadinessControl {

    private final ApplicationContext applicationContext;

    public ReadinessControl(ApplicationContext applicationContext) {
        this.applicationContext = applicationContext;
    }

    public void refuseNewTraffic() {
        AvailabilityChangeEvent.publish(
                applicationContext,
                ReadinessState.REFUSING_TRAFFIC);
    }
}
```

Đây là helper minh họa, không tự tạo một endpoint quản trị công khai. Nếu có đường gọi trong môi trường kiểm tra, đường đó cần được quản lý và cấp quyền rõ ràng. API cập nhật availability thông qua event được mô tả trong `ApplicationAvailability`. [Spring Boot: ApplicationAvailability](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/ApplicationAvailability.html).

Thao tác trên không gọi `close()` và không tự đóng web server. Bạn có thể kiểm tra:

- Probe có chuyển sang không sẵn sàng không?
- Nền tảng mất bao lâu để phản ứng?
- Traffic qua service có còn được gửi tới instance không?
- Request gọi trực tiếp tới instance có vẫn được xử lý không?

Điểm cuối rất quan trọng: từ chối traffic ở availability là hợp đồng với hệ thống định tuyến. Nó không tự trở thành bộ lọc chặn mọi request trực tiếp trong ứng dụng.

Khi kết thúc thử nghiệm, việc khôi phục readiness chỉ được thực hiện nếu instance thực sự đủ điều kiện phục vụ và chưa bước vào đóng context. Không tạo tác vụ tự động bật lại `ACCEPTING_TRAFFIC` sau một khoảng cố định trong khi shutdown đã bắt đầu.

## 6. Đọc kết quả probe mà không đánh đồng lỗi

Trong cấu hình health mapping thông thường, readiness không sẵn sàng có thể biểu diễn bằng trạng thái health không phục vụ, chẳng hạn `OUT_OF_SERVICE`, với HTTP 503. Nếu đã tùy biến health group hoặc ánh xạ HTTP status, phải dùng hợp đồng thực tế.

Phân loại các quan sát:

| Kết quả | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| HTTP 200, trạng thái UP | Probe được gọi thành công và group đang báo khỏe tại mốc đó. | Mọi API nghiệp vụ đều thành công. |
| HTTP 503 với health không sẵn sàng | Endpoint đã trả kết quả không sẵn sàng theo mapping. | Instance đã bị gỡ khỏi mọi đường traffic. |
| Connection refused hoặc reset | Đường kết nối không phục vụ theo kỳ vọng lúc kiểm tra. | Readiness event có hoặc không được phát. |
| Timeout | Chưa nhận được kết quả trong deadline kiểm tra. | Nguyên nhân chỉ có thể là shutdown. |
| HTTP 401 hoặc 403 | Có vấn đề hoặc chính sách ở lớp quyền truy cập. | Ứng dụng đang unready theo nghĩa nghiệp vụ. |
| HTTP 404 | Đường hoặc endpoint không tồn tại/không khả dụng theo cấu hình. | Probe đã phản ánh đúng vòng đời readiness. |

Không dùng root `/actuator/health` thay cho readiness mà không xem thành phần group. Root health có thể gồm database, disk hoặc indicator khác; readiness group có phạm vi riêng. Ngược lại, readiness group có custom check có thể không khỏe dù enum readiness đang accepting.

Trong log kiểm tra, giữ cả timestamp, địa chỉ instance, path, HTTP status, thời gian phản hồi và loại lỗi kết nối. Nếu chỉ ghi “probe failed”, bằng chứng sẽ không đủ để phân biệt quyền truy cập với server đã dừng.

## 7. Quan sát traffic ở hai đường khác nhau

Nên có hai luồng kiểm tra song song:

```text
Luồng A: probe trực tiếp vào đúng instance
         -> thấy trạng thái và khả năng truy cập của instance

Luồng B: request nghiệp vụ qua ingress/service/load balancer
         -> thấy trải nghiệm qua đường định tuyến thật
```

Nếu chỉ gọi một service nhiều replica, probe có thể được chuyển tới instance khác vẫn khỏe. Nếu chỉ gọi trực tiếp pod đang dừng, bạn bỏ qua phản ứng của hệ thống định tuyến.

Cần nhận diện instance xử lý request bằng phương tiện phù hợp cho môi trường kiểm tra: log có correlation ID, trace hoặc metadata phản hồi đã được thiết kế. Không thêm một label metrics mới cho từng request chỉ để làm việc này.

Client hoặc proxy có thể tự retry. Một request cuối cùng thành công có thể đã trải qua một lần lỗi ở replica đang dừng rồi được thử lại ở replica khác. Hãy ghi số attempt hoặc kiểm soát retry trong phép kiểm tra để không che mất hành vi cần quan sát.

Cũng cần phân biệt request đã nhận trước lúc drain với request mới. Một kết nối keep-alive đã tồn tại không đồng nghĩa mọi request mới trên kết nối đó thuộc nhóm công việc đã được nhận trước thời điểm dừng.

## 8. Phối hợp với trạng thái nền tảng

Trong Kubernetes, điều kiện EndpointSlice như `ready`, `serving` và `terminating` giúp quan sát endpoint của pod đang dừng. Các điều kiện này không phải cùng một đối tượng với enum `ReadinessState` trong JVM. [Kubernetes: Endpoint Termination Flow](https://kubernetes.io/docs/tutorials/services/pods-and-endpoint-termination-flow/).

Một phép điều tra có thể đặt cạnh nhau:

```text
Availability event trong JVM
HTTP readiness probe
Pod Ready / trạng thái đang terminating
EndpointSlice của service
Log ingress / load balancer
Kết quả client
```

Không yêu cầu mọi lớp đổi trạng thái ngay lập tức và đồng thời. Nền tảng có chu kỳ probe, ngưỡng thất bại, cập nhật discovery và nhiều lớp proxy.

Các giả định định tuyến cũng có ngoại lệ theo cấu hình. Chẳng hạn, một service có thể chủ động publish địa chỉ chưa ready hoặc có client không đi qua cơ chế định tuyến thông thường. Khi thấy request mới vẫn đến, kiểm tra đường đi thật và cấu hình thay vì chỉ tăng một khoảng sleep.

Thời hạn dừng ở nền tảng phải đủ cho các bước điều phối và cleanup thực tế. Khi quá deadline, tiến trình có thể bị cưỡng bức kết thúc, khiến cả công việc và dữ liệu quan sát chưa xuất bị mất. [Kubernetes: Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

## 9. Metrics ở đoạn cuối có những giới hạn nào?

### Counter và timer chưa được thu thập

Một request có thể hoàn tất sau lần scrape cuối cùng, làm timer count và tổng thời gian trong JVM tăng thêm. Nếu endpoint ngừng phục vụ trước lần scrape kế tiếp, backend có thể không bao giờ nhìn thấy phần tăng đó.

Tình huống minh họa:

```text
t = 0 s   Prometheus scrape thành công
 t = 2 s  Bắt đầu dừng
 t = 7 s  Request cuối hoàn tất, meter được cập nhật
 t = 8 s  Server không còn phục vụ metrics
 t = 15 s Lần scrape tiếp theo thất bại hoặc target không còn
```

Từ dữ liệu metrics riêng, không được kết luận không có request hoàn tất tại giây thứ 7 chỉ vì count lưu trên backend không tăng.

### Gauge cuối không bằng trạng thái cuối

Gauge active requests ở sample cuối có thể bằng 3. Sau đó cả ba request hoàn tất nhưng không còn lần scrape thành công. Backend giữ lịch sử sample 3, không có bằng chứng rằng giá trị cuối trong JVM cũng là 3.

Ngược lại, series biến mất không phải một sample bằng 0. Trong Prometheus, series có thể được đánh dấu stale khi không còn được trả về và không xuất hiện trong các truy vấn hiện tại theo quy tắc tương ứng. [Prometheus: Staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness).

### Up và target discovery

`up=0` phản ánh scrape thất bại của target còn được thu thập. Nếu target đã được loại khỏi discovery, không nên mặc định sẽ luôn có một chuỗi `up=0` hiện tại tồn tại mãi để đếm instance đã dừng.

Một đường rate hoặc percentile còn hiển thị sau lúc instance dừng cũng có thể đến từ cửa sổ lịch sử của truy vấn. Nó không tự chứng minh instance vẫn nhận request mới.

### Registry push

Với exporter push, lifecycle có thể có hành vi đóng hoặc gửi lần cuối, nhưng phải xác nhận theo registry và pipeline đang dùng. Không giả định mọi exporter flush bền vững hoặc mọi batch đều được backend nhận trước khi tiến trình kết thúc.

Tăng thời gian chờ bên ngoài có thể tạo thêm cơ hội xuất, nhưng không thay thế việc quản lý queue, lỗi gửi hoặc deadline exporter. Đừng làm readiness khỏe lại chỉ để giữ endpoint metrics hoạt động lâu hơn.

## 10. Kết hợp log, trace và dữ liệu client

Metrics phù hợp với xu hướng và phân phối, nhưng đoạn cuối vòng đời thường cần những bằng chứng khác:

| Nguồn | Giá trị điều tra | Giới hạn cần nhớ |
|---|---|---|
| Log availability | Biết sự kiện được ghi trong JVM. | Log có thể còn trong buffer hoặc pipeline thu thập. |
| Log lifecycle của server | Biết bắt đầu, hoàn tất hoặc hết hạn drain. | Không tự chứng minh kết quả nghiệp vụ của mọi request. |
| Log request có correlation | Liên hệ request bắt đầu, kết thúc và instance. | Cần tránh thông tin nhạy cảm và bảo đảm phạm vi log đủ. |
| Trace | Phân rã các thao tác và dependency. | Sampling hoặc exporter shutdown có thể làm thiếu span cuối. |
| Client hoặc proxy | Biết response/error mà người gọi quan sát. | Retry có thể che lỗi ở attempt trước. |
| Nền tảng | Biết tín hiệu, trạng thái pod và kết quả exit. | Không tự biết giao dịch đã commit hay rollback. |
| Hệ thống nghiệp vụ | Xác nhận trạng thái xử lý cuối. | Cần định danh và hợp đồng nghiệp vụ phù hợp. |

Một câu mô tả tốt là: “Request A bắt đầu trước drain, log server ghi hoàn tất, client nhận 200, trong khi metrics cuối chưa có phần tăng vì không có scrape sau đó”. Những nguồn này có thể thống nhất dù các con số snapshot không khớp tuyệt đối.

Nếu client bị reset nhưng giao dịch đã commit, không dùng readiness hoặc count HTTP để suy ra phải thực hiện lại nghiệp vụ. Cần cơ chế kiểm tra trạng thái và idempotency của use case.

## 11. Ma trận kiểm tra đề xuất

| Kịch bản | Điều cần quan sát |
|---|---|
| Đổi readiness khi server vẫn chạy | Event, health group, phản ứng định tuyến; request trực tiếp có thể vẫn được xử lý. |
| Dừng mềm khi không có request | Chuyển trạng thái và thời gian đóng; không chờ hết timeout nếu không có việc cần chờ. |
| Dừng mềm với request ngắn hơn ngân sách | Request đã nhận có hoàn tất, request mới được xử lý ở đâu. |
| Dừng với request vượt ngân sách | Hành vi timeout, trạng thái công việc và kết quả client. |
| Management port tách riêng | So sánh probe management, probe cổng chính và đường nghiệp vụ. |
| Scrape interval dài hơn phần drain | Khả năng thiếu cập nhật cuối; không đồng nhất mất series với 0. |
| Exporter hoặc collector chậm | Dữ liệu cuối có còn trong queue, bị drop hoặc hết deadline không. |
| Nền tảng cưỡng bức dừng | Giới hạn cleanup và bằng chứng về công việc chưa hoàn tất. |

Các phép thử cần có tải và deadline giới hạn trong môi trường phù hợp. Không cần chạy toàn bộ kịch bản trên production để hiểu hành vi cơ bản.

Với mỗi lần chạy, giữ cùng phiên bản, cấu hình và danh tính instance. Nếu sửa đồng thời probe interval, timeout, server và retry client, kết quả sẽ khó so sánh.

## 12. Một trình tự thực hành cụ thể

1. Chuẩn bị một route thử có thời gian xử lý đã biết, chẳng hạn vài giây, và một luồng request bình thường qua đường định tuyến.
2. Xác nhận readiness ban đầu là accepting, các probe có thể truy cập và client ghi được instance xử lý.
3. Bắt đầu thu log availability, log lifecycle, thông tin routing, kết quả probe và request client.
4. Tạo một request dài vừa phải để có công việc đang chạy khi dừng.
5. Gửi yêu cầu dừng mềm đúng instance bằng cơ chế của môi trường.
6. Theo dõi probe cho đến lúc không còn kết nối; giữ loại lỗi thay vì thay mọi lỗi thành mã 0 không giải thích.
7. Theo dõi request đã nhận, các request mới và những attempt retry ở client/proxy.
8. Đối chiếu sample metrics cuối với mốc request cuối, rồi ghi rõ khoảng dữ liệu chưa được thu thập.
9. Xác nhận tiến trình đã kết thúc và nền tảng có restart hoặc tạo replica thay thế theo chính sách hay không.
10. Phân tích theo timeline, tách phần quan sát trực tiếp khỏi phần suy luận.

Không gán một “khoảng propagation chuẩn” từ một lần thử cho mọi môi trường. Hãy đo nhiều lần với cấu hình hạ tầng đại diện, sau đó đặt tiêu chí phù hợp hợp đồng rollout của hệ thống.

## 13. Tiêu chí đánh giá kết quả

Một lần kiểm tra đạt mục tiêu khi có đủ bằng chứng cho những điều đã cam kết, chẳng hạn:

- Availability đi vào trạng thái phù hợp khi dừng theo lifecycle đã chọn.
- Probe và quyền truy cập hoạt động đúng trước lúc dừng; lỗi sau đó được phân loại.
- Nền tảng ngừng gửi traffic mới theo cơ chế và khoảng phản ứng đã được đánh giá.
- Request được nhận trước drain được xử lý theo ngân sách và hợp đồng ứng dụng.
- Công việc nền có cơ chế dừng riêng, không bị coi là đã an toàn chỉ nhờ HTTP drain.
- Thời gian đóng nằm trong deadline bên ngoài với khoảng dự phòng hợp lý.
- Những giới hạn của log, metrics và trace cuối được mô tả, không bị ngụy tạo thành giá trị 0.

Không bắt buộc mọi phép thử phải nhìn thấy HTTP 503 nếu connector ngừng phục vụ quá nhanh để probe đọc trạng thái. Trong trường hợp đó, cần bằng chứng sự kiện và hành vi traffic để kết luận đúng mức.

Ngược lại, đã nhìn thấy 503 vẫn chưa đủ nếu load balancer tiếp tục gửi request mới hoặc nền tảng kill request đang xử lý trước deadline đã cam kết.

## 14. Tự kiểm tra cách hiểu

**Probe chuyển thẳng từ 200 sang connection refused. Có chắc ứng dụng chưa phát REFUSING_TRAFFIC không?**

Không. Có thể readiness đã đổi nhưng connector đóng trước lần đọc tiếp theo. Cần xem event, log và dữ liệu định tuyến.

**Đổi readiness sang refusing có tự đóng server không?**

Không. Availability state và đóng context là hai cơ chế khác nhau. Readiness giúp nền tảng quyết định định tuyến; request trực tiếp vẫn cần được kiểm tra theo đường thực tế.

**Management health vẫn trả UP thì có chắc cổng nghiệp vụ đang nhận kết nối tốt không?**

Không. Management context có hạ tầng riêng. Cần probe qua cổng chính và request nghiệp vụ để kiểm tra phần đang phục vụ người dùng.

**Gauge active requests cuối bằng 2, sau đó series biến mất. Có thể kết luận hai request bị mất không?**

Chưa thể. Có thể chúng đã hoàn tất sau scrape cuối. Cần log, trace, client và trạng thái nghiệp vụ để xác nhận.

**Rate còn khác 0 trong ít phút sau shutdown có nghĩa instance vẫn nhận traffic không?**

Không nhất thiết. Truy vấn có thể đang dùng dữ liệu lịch sử trong cửa sổ. Phải kiểm tra timestamp và nguồn sample.

**Dữ liệu trace cuối thiếu có phủ định log client đã nhận response không?**

Không. Sampling và xuất dữ liệu có thể làm thiếu trace. Mỗi nguồn là bằng chứng của một phần pipeline, cần được đối chiếu theo đúng phạm vi.

Khi kiểm tra ứng dụng dừng, hãy giữ riêng trạng thái readiness, khả năng truy cập probe, hành vi routing và kết quả công việc. Dữ liệu quan sát chỉ có giá trị khi biết nó được ghi ở đâu, vào thời điểm nào và phần nào có thể đã mất trước khi tiến trình kết thúc.