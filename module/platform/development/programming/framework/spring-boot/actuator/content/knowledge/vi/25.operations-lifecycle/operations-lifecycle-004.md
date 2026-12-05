# Liên hệ dữ liệu startup với bean khởi tạo chậm và phụ thuộc ngoài

Một ứng dụng Spring Boot mất 45 giây để sẵn sàng phục vụ, nhưng log chỉ cho biết tổng thời gian khởi động. Con số đó chưa trả lời bean nào chiếm thời gian, bean có tự xử lý chậm hay đang chờ dependency, và việc chậm nằm trước hay sau khi application context được tạo xong.

Endpoint `startup` của Spring Boot Actuator giúp quan sát những bước khởi động đã được instrumentation ghi nhận. Kết hợp timeline với tên bean, quan hệ cha con, log có thời gian và thông tin dependency ngoài, ta có thể thu hẹp nguyên nhân thay vì sửa timeout hoặc bật lazy initialization theo phỏng đoán.

Bài này sử dụng cấu hình Spring Boot 3.5 làm mốc. Các tên startup step là chi tiết instrumentation có thể thay đổi theo phiên bản; phải đọc dữ liệu thực tế và đối chiếu bộ Spring Boot, Spring Framework đang dùng.

## 1. Xác định “khởi động xong” đang nghĩa là gì

Trong vận hành, có nhiều mốc kết thúc khác nhau:

```text
Bắt đầu tiến trình JVM
        |
        v
Chuẩn bị environment và application context
        |
        v
Tạo bean, cấu hình hạ tầng, refresh context
        |
        v
Chạy ApplicationRunner / CommandLineRunner
        |
        v
Phát tín hiệu sẵn sàng ở ứng dụng
        |
        v
Nền tảng nhận probe thành công và định tuyến traffic
```

Một endpoint đã mở port chưa đủ chứng minh mọi tác vụ startup đã hoàn tất. Thời gian nền tảng đưa instance vào nhận traffic còn có thể chịu ảnh hưởng của lịch probe, discovery và load balancer.

Spring Boot gửi `ApplicationStartedEvent` sau khi refresh context và trước các runner; `ApplicationReadyEvent` đến sau các runner. Đây là cơ sở để phân biệt thời gian tạo context với công việc khởi động tiếp theo. [Spring Boot: Application Events](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-events-and-listeners).

Khi bắt đầu điều tra, hãy đặt một mục tiêu cụ thể, chẳng hạn: “Từ lúc tiến trình chạy đến khi instance được nhận traffic mất 45 giây; phần runner chiếm bao nhiêu?”. Không trộn thời gian kéo image, lịch cấp tài nguyên và thời gian trong JVM thành một số rồi quy toàn bộ cho bean initialization.

## 2. Bật thu thập startup steps đúng thời điểm

### 2.1. Cấu hình BufferingApplicationStartup

Nếu muốn dùng endpoint `startup`, phải đặt `BufferingApplicationStartup` cho `SpringApplication` trước khi gọi `run`:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(OrdersApplication.class);

        application.setApplicationStartup(
                new BufferingApplicationStartup(4096));

        application.run(args);
    }
}
```

`4096` là giới hạn sức chứa các step được buffer, không phải số mili giây hoặc thời gian timeout. Nếu số bước cần ghi lớn hơn khả năng giữ, dữ liệu có thể không đầy đủ. Chọn sức chứa có chủ đích, thay vì mặc định rằng buffer hữu hạn có thể ghi toàn bộ mọi hoạt động.

Spring Boot cung cấp biến thể buffering để giữ startup steps, còn Spring Framework có `FlightRecorderApplicationStartup` để liên hệ sự kiện startup với Java Flight Recorder. Hai cách này phục vụ những góc nhìn khác nhau; ví dụ trong bài chọn buffering để đọc JSON qua Actuator. [Spring Boot: Application Startup](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-startup).

### 2.2. Expose endpoint có kiểm soát

Ứng dụng cần dependency Actuator và cấu hình expose thích hợp:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,startup
```

Danh sách expose không thay thế xác thực, phân quyền, quản lý port hoặc chính sách mạng. Startup data có thể tiết lộ tên bean, lớp hoặc cấu trúc hạ tầng. Chỉ cấp quyền đọc cho nguồn quản trị cần thiết.

Chỉ thêm `startup` vào cấu hình YAML không làm các bước trước đó được ghi ngược lại. Bộ ghi phải được gắn từ lúc khởi tạo `SpringApplication`. Khi ứng dụng chết trước khi endpoint phục vụ được, không thể dựa vào một lời gọi HTTP sau đó để lấy dữ liệu từ tiến trình đã mất.

## 3. Lấy snapshot và giữ bằng chứng của đúng lần chạy

Để lấy dữ liệu hiện có, dùng:

```http
GET /actuator/startup
```

API cũng hỗ trợ `POST` để trả về và drain dữ liệu khỏi buffer. Khi nhiều công cụ cùng đọc, một lời gọi drain có thể làm công cụ đọc sau không còn thấy những bước trước đó. Vì vậy, chọn rõ ai sở hữu việc drain; dùng snapshot khi cần xem lại mà vẫn giữ buffer. [Spring Boot Actuator: Startup API](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/startup.html).

Một bản ghi điều tra nên đi cùng:

- Phiên bản ứng dụng và bộ dependency.
- Profile, đặc điểm cấu hình và cờ lazy initialization có liên quan.
- Instance, thời điểm chạy và môi trường triển khai.
- CPU, memory limit và các ràng buộc tài nguyên đáng chú ý.
- Trạng thái dependency ngoài và điều kiện cache khi chạy.
- Mốc application ready và mốc nền tảng cho nhận traffic.

ID step chỉ có nghĩa trong lần thu thập tương ứng. Không ghép `parentId` của một lần chạy với bảng step từ lần chạy khác, dù tên bean giống nhau.

Dữ liệu startup không tự là kho lịch sử nhiều lần deploy. Nếu cần so sánh qua các lần phát hành, phải có quy trình lưu bằng chứng phù hợp, đồng thời bảo vệ thông tin cấu trúc ứng dụng trong dữ liệu đó.

## 4. Đọc một event trong timeline

Ví dụ dưới đây lược bỏ các field không cần cho phần giải thích; thời gian và tên bean là dữ liệu minh họa:

```json
{
  "timeline": {
    "events": [
      {
        "startTime": "2026-12-01T03:00:10Z",
        "endTime": "2026-12-01T03:00:14.200Z",
        "duration": "PT4.2S",
        "startupStep": {
          "id": 40,
          "parentId": 12,
          "name": "spring.beans.instantiate",
          "tags": [
            { "key": "beanName", "value": "checkoutService" }
          ]
        }
      },
      {
        "startTime": "2026-12-01T03:00:10.100Z",
        "endTime": "2026-12-01T03:00:13.900Z",
        "duration": "PT3.8S",
        "startupStep": {
          "id": 41,
          "parentId": 40,
          "name": "spring.beans.instantiate",
          "tags": [
            { "key": "beanName", "value": "catalogClient" }
          ]
        }
      }
    ]
  }
}
```

Cách đọc:

| Field | Vai trò trong điều tra |
|---|---|
| `name` | Loại bước đã được instrumentation ghi nhận. |
| `id` | Định danh bước trong dữ liệu của lần chạy. |
| `parentId` | Liên hệ với bước cha khi có. |
| `tags` | Ngữ cảnh như tên bean; không phải mọi bước có cùng tập tag. |
| `startTime`, `endTime` | Khoảng thực thi để đặt bước vào timeline. |
| `duration` | Thời lượng dạng ISO-8601, ví dụ `PT3.8S` là 3,8 giây. |

Với Spring Framework, `spring.beans.instantiate` bao gồm việc tạo bean và các dependency cần thiết của nó. Danh sách step và tag không phải hợp đồng bất biến giữa các phiên bản. [Spring Framework: Application Startup Steps](https://docs.spring.io/spring-framework/reference/core/appendix/application-startup-steps.html).

Do đó, tên `checkoutService` đứng cạnh 4,2 giây chưa đủ để kết luận constructor riêng của lớp này tiêu thụ 4,2 giây CPU.

## 5. Thời lượng cha con và lỗi cộng trùng

Trong ví dụ:

```text
checkoutService: 4,2 giây
    |
    +--> catalogClient: 3,8 giây
```

Nếu cộng 4,2 và 3,8, ta được 8 giây, trong khi cả khoảng cha chỉ kéo dài 4,2 giây. Thời gian con đã nằm trong thời gian cha.

Bảng xếp hạng theo duration hữu ích để tìm vùng đáng điều tra, nhưng không phải bảng các khoảng độc lập có thể cộng lại thành tổng startup. Cũng không thể coi mọi bước có cùng tên là diễn ra nối tiếp.

Có thể ước lượng phần thời gian trực tiếp của một bước bằng cách lấy khoảng cha trừ hợp của các khoảng con được ghi đầy đủ trong khoảng đó. Tuy nhiên:

- Không trừ tổng các khoảng con nếu chúng có thể chồng lấn.
- Không coi phần còn lại là CPU time.
- Không coi phần còn lại chỉ thuộc constructor; có thể có callback, lock, I/O hoặc công việc chưa được instrumentation.
- Không khẳng định cây step là toàn bộ đồ thị dependency của bean.

Một `parentId` thể hiện quan hệ lồng của bước đã ghi. Dependency đã được tạo trước đó có thể không xuất hiện thành một bước con mới mỗi lần bean khác dùng nó.

Đối với startup có công việc song song, cần xem cả thời điểm bắt đầu/kết thúc và đường phụ thuộc trước khi ước lượng phần ảnh hưởng tới tổng thời gian. Bước dài nhất theo danh sách chưa chắc là phần duy nhất quyết định thời điểm ready.

## 6. Liên hệ bean chậm với phụ thuộc ngoài

Một bean mất nhiều giây để tạo có thể do nhiều loại công việc:

| Nguồn thời gian | Ví dụ | Bằng chứng bổ sung cần tìm |
|---|---|---|
| Xử lý trong JVM | Đọc và parse dữ liệu lớn, scan lớp, tạo proxy | Profile CPU, class loading, allocation. |
| Tài nguyên cục bộ | Đọc file, giải nén, chờ lock | File I/O, stack, log theo pha. |
| Database | Tạo kết nối đầu tiên, xác thực, migration | Log pool/driver, log migration, thời gian phía DB. |
| HTTP hoặc RPC | Tải cấu hình, lấy reference data | Client timing, trace, status, retry. |
| DNS hoặc TLS | Phân giải tên, handshake, chứng chỉ | Client/network diagnostics tương ứng. |
| Retry và backoff | Dependency chưa sẵn sàng | Số lần thử, khoảng chờ và ngân sách thời gian. |
| Tài nguyên nền tảng | CPU bị giới hạn, thiếu bộ nhớ | Throttling, GC, giới hạn container. |

Startup step là điểm khoanh vùng, không tự là một network trace. Một bước tên `catalogClient` kéo dài 3,8 giây chưa chứng minh 3,8 giây đó là thời gian server catalog xử lý.

Hãy đặt các mốc lên cùng một timeline:

```text
10,100 s  bắt đầu tạo catalogClient
10,150 s  bắt đầu mở kết nối
10,900 s  kết nối hoặc xác thực hoàn tất
11,000 s  bắt đầu tải danh mục
13,700 s  tải xong
13,900 s  hoàn tất tạo catalogClient
```

Nếu các mốc đến từ nhiều máy, cần cân nhắc đồng bộ clock. Thời lượng đo trong cùng tiến trình thường hữu ích hơn việc trừ hai timestamp từ hai host chưa được xác nhận đồng hồ.

Không bật log toàn bộ request/response chỉ để điều tra startup. Ghi những mốc, trạng thái và tên dependency có kiểm soát; tránh token, mật khẩu, chuỗi kết nối có credentials và dữ liệu nghiệp vụ nhạy cảm.

## 7. Tìm đúng vị trí gọi dependency trong vòng đời

Một thao tác ngoài có thể nằm ở:

- Constructor của bean hoặc phương thức `@Bean`.
- Callback `@PostConstruct` hoặc một phương thức init.
- Giai đoạn khởi tạo hạ tầng được thư viện cung cấp.
- `ApplicationRunner` hoặc `CommandLineRunner`.
- Event listener.
- Tác vụ nền được khởi động rồi trả quyền điều khiển sớm.
- Lần sử dụng bean lazy đầu tiên sau khi ứng dụng báo ready.

Các vị trí này không có cùng tác động tới mốc lifecycle. Chuyển một cuộc gọi từ constructor sang runner có thể làm giai đoạn tạo bean ngắn hơn nhưng vẫn giữ tổng thời gian đến ready gần như cũ nếu runner tiếp tục chờ đồng bộ.

Chuyển tiếp sang tác vụ nền có thể làm mốc ready đến sớm, nhưng công việc cần thiết chưa chắc đã hoàn tất. Nếu ứng dụng chưa có dữ liệu bắt buộc để phục vụ mà readiness đã cho nhận traffic, người dùng có thể gặp lỗi đầu tiên ngay sau deploy.

Cần trả lời rõ: dependency này có bắt buộc để phục vụ mọi request, chỉ cần cho một tính năng, hay chỉ là tối ưu cache? Vị trí trong lifecycle nên dựa trên câu trả lời đó.

## 8. Thêm một startup step cho pha nghiệp vụ cần phân biệt

Nếu một runner thực hiện nhiều việc ngoài nhưng timeline không đủ chi tiết, có thể ghi step riêng bằng `ApplicationStartup`. Ví dụ helper sau bao một thao tác đồng bộ:

```java
import org.springframework.core.metrics.ApplicationStartup;
import org.springframework.core.metrics.StartupStep;

public final class StartupWork {

    private final ApplicationStartup applicationStartup;

    public StartupWork(ApplicationStartup applicationStartup) {
        this.applicationStartup = applicationStartup;
    }

    public void loadCatalog(Runnable loader) {
        StartupStep step = applicationStartup
                .start("app.catalog.initial-load")
                .tag("dependency", "catalog-api");

        try {
            loader.run();
        } finally {
            step.end();
        }
    }
}
```

Helper cần nhận cùng `ApplicationStartup` mà ứng dụng đang dùng; không tạo một buffer riêng trong helper rồi kỳ vọng endpoint của ứng dụng tự đọc được nó. Gọi helper ở pha startup mà bạn thực sự muốn đo, không áp dụng quanh mọi request rồi coi endpoint startup là kho trace.

`finally` giúp kết thúc step cả khi thao tác ném exception. Step này ghi thời lượng của phạm vi bao quanh, không tự chứa nguyên nhân lỗi, số retry hoặc phân rã DNS/TLS/HTTP. Những thông tin đó cần instrumentation phù hợp khác.

Nếu `loader.run()` chỉ gửi một công việc bất đồng bộ rồi trả về, duration ở đây chỉ đo thời gian gửi. Muốn đo đến khi hoàn tất, phải đặt `end()` ở đúng ranh giới completion với thiết kế context và lifecycle rõ ràng. Không giữ một step mở vô thời hạn vì không biết callback kết thúc ở đâu.

Đặt tên step và tag hữu hạn, không nhúng URL đầy đủ có query, secret hoặc ID từng lần gọi. Mục tiêu là phân biệt một số pha quan trọng trong startup.

## 9. Readiness, dependency và ngân sách khởi động

Một dependency bắt buộc có thể khiến ứng dụng cần chờ để phục vụ đúng. Dependency tùy chọn có thể cho phép chế độ suy giảm. Quyết định này cần dựa trên hợp đồng phục vụ, không chỉ mục tiêu giảm con số startup.

Với một pha gọi ngoài, nên mô tả ngân sách:

```text
Ngân sách pha startup
  gồm thời gian kết nối và trao đổi
  + các lần thử lại được phép
  + backoff giữa các lần thử
  + công việc cục bộ liên quan
```

Không suy ngân sách tổng bằng cách chỉ nhìn một timeout đơn lẻ. Một cấu hình connect timeout có thể không giới hạn toàn bộ thời gian đọc, tổng retry hoặc thời gian chờ tài nguyên.

Khi ứng dụng chạy trên nền tảng có probe, phải phối hợp thời gian startup hợp lệ với chính sách kiểm tra. Nếu nền tảng dừng tiến trình trước khi pha được phép hoàn tất, có thể tạo vòng restart; nếu trì hoãn quá lâu mà không có tín hiệu tiến độ, lỗi thật cũng có thể bị che.

Readiness nên phản ánh khả năng nhận traffic ở thời điểm hiện tại. Liveness không nên tùy tiện phụ thuộc một dịch vụ dùng chung bên ngoài, vì một sự cố bên ngoài có thể làm nhiều instance bị restart cùng lúc. Spring Boot phân biệt các trạng thái availability và health group cho các mục đích này. [Spring Boot: Availability Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Timeline cho biết thời gian khởi tạo đã xảy ra; health và readiness cho biết một phần tình trạng hiện tại. Một startup nhanh hôm qua không bảo đảm dependency hiện đang khỏe, và health xanh hiện tại không giải thích vì sao startup trước đó chậm.

## 10. Đánh giá những hướng sửa thường gặp

### Giảm công việc thực sự cần làm

Nếu cùng một file được đọc và parse lặp lại khi tạo nhiều bean, tìm cách dùng chung kết quả có vòng đời phù hợp. Nếu kết nối ngoài được mở nhiều lần vì thiết kế client rời rạc, xem lại cơ chế tái sử dụng mà không làm hỏng thread safety hoặc hợp đồng thư viện.

Một thay đổi tốt cần giảm công việc hoặc giảm thời gian chờ thực, thay vì chỉ chuyển nhãn bean chiếm thời gian.

### Điều chỉnh cuộc gọi ngoài

Nếu bằng chứng cho thấy retry hoặc backoff chiếm phần lớn, kiểm tra nguyên nhân retry và ngân sách. Nếu database migration đang chờ lock, sửa timeout client HTTP không liên quan. Nếu DNS hoặc TLS là vùng chậm, tối ưu một vòng lặp xử lý trong bean có thể không tạo tác động đáng kể.

Giữ timeout và retry hữu hạn, phù hợp mục tiêu phục vụ. Không giảm mọi timeout đến mức ứng dụng thất bại khi hệ thống có dao động bình thường.

### Dời công việc theo mức độ bắt buộc

Warm-up cache tùy chọn có thể thực hiện sau khi khởi tạo nếu đường cache miss vẫn phục vụ được trong giới hạn chấp nhận. Ngược lại, dữ liệu cấu hình bắt buộc phải có chính sách readiness hoặc fail rõ ràng trước khi nhận traffic.

Một tác vụ nền cần có giới hạn, quan sát lỗi và cách quản lý shutdown. Việc bỏ chờ không làm công việc đó tự thành công.

### Cân nhắc lazy initialization

Lazy initialization có thể dời việc tạo bean tới lần sử dụng đầu tiên và làm thời gian startup giảm. Nó cũng có thể dời lỗi cấu hình và chi phí khởi tạo sang request đầu tiên. Spring Boot không bật cơ chế này mặc định. [Spring Boot: Lazy Initialization](https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.lazy-initialization).

Vì vậy, sau khi bật lazy, phải đánh giá cả lần truy cập đầu, bộ nhớ sau khi tính năng được sử dụng và lỗi bị phát hiện muộn. Một timeline startup ngắn hơn chưa đủ chứng minh trải nghiệm vận hành tốt hơn.

### Cân nhắc song song có giới hạn

Chỉ song song hóa những công việc thật sự độc lập và khi framework, thư viện cùng vòng đời tài nguyên cho phép. Hai thao tác gọi cùng dependency có thể tranh connection pool hoặc làm tải đồng loạt tăng. Không biến một chuỗi chờ dễ giải thích thành nhiều tác vụ nền thiếu điểm hoàn tất.

## 11. Một quy trình điều tra có thể lặp lại

1. **Chốt mốc cần tối ưu:** từ lúc JVM chạy tới ready, tới runner hoàn tất hay tới traffic đầu tiên.
2. **Thu dữ liệu đúng lần chạy:** startup snapshot, log theo thời gian, cấu hình và thông tin tài nguyên cần thiết.
3. **Xác định vùng lớn:** context refresh, tạo bean, runner hoặc khoảng ngoài phạm vi đã ghi.
4. **Đi từ cha xuống con:** tìm bean hoặc step sâu hơn thay vì đổ toàn bộ thời gian cho bean ở trên.
5. **Đặt giả thuyết:** ví dụ catalog client chờ tải reference data, hoặc pool đang mở kết nối đầu.
6. **Bổ sung bằng chứng:** timing client, log migration, thread dump khi đang chờ, JFR hoặc thông tin backend phù hợp.
7. **Thay một nhóm yếu tố có liên quan:** tránh đổi đồng thời lazy, timeout, pool và tài nguyên khiến không còn biết nguyên nhân cải thiện.
8. **So sánh nhiều lần:** cùng điều kiện triển khai và với các trạng thái cache đã biết.
9. **Kiểm tra hệ quả phục vụ:** readiness, request đầu, lỗi, tải dependency và shutdown.

Đây là quy trình vận hành đề xuất, không phải cam kết endpoint startup tự cung cấp mọi bằng chứng ở từng bước.

Một bản kết luận nên phân biệt rõ:

```text
Quan sát: bước catalogClient kéo dài khoảng 3,8 giây.
Bằng chứng bổ sung: pha tải reference data chiếm khoảng 2,7 giây.
Suy luận: cuộc gọi tải dữ liệu đóng góp lớn cho bước bean này.
Còn cần xác nhận: thời gian server xử lý và ảnh hưởng của cache.
```

Không viết “network chậm 3,8 giây” chỉ vì tên bean chứa từ client.

## 12. Ví dụ diễn giải trước và sau thay đổi

Giả sử một lần chạy có kết quả minh họa:

| Vùng thời gian | Trước thay đổi | Sau thay đổi |
|---|---:|---:|
| Từ JVM tới application ready | 18,0 giây | 13,1 giây |
| Bean `checkoutService` | 7,0 giây | 2,2 giây |
| Bước con `catalogClient` | 6,5 giây | 1,8 giây |
| Pha tải dữ liệu riêng | 5,2 giây | 0,6 giây |

Phân tích log cho thấy trước đây ứng dụng tải cùng một bộ danh mục nhiều lần. Thay đổi loại bỏ tải lặp trong pha khởi tạo, vẫn bảo đảm dữ liệu bắt buộc có trước khi ready.

Cách diễn giải có căn cứ là: “Trong điều kiện đo này, việc giảm tải dữ liệu lặp đi cùng giảm thời gian của pha tải và tổng thời gian tới ready”. Không cộng ba mức giảm của bean cha, bean con và pha nghiệp vụ vì chúng có thể là các phạm vi lồng nhau.

Cũng chưa nên cam kết mọi lần deploy sẽ nhanh hơn đúng 4,9 giây. Cần thêm các lần đo, bao gồm cache lạnh, dependency có độ trễ khác nhau và điều kiện tài nguyên sản xuất phù hợp.

Nếu sau thay đổi tổng tới ready giảm nhưng request đầu tăng thêm năm giây, có thể chi phí đã bị dời chỗ thay vì được loại bỏ. Cần mô tả cả hai kết quả.

## 13. Khi dữ liệu startup không đủ

| Tình huống | Hướng quan sát tiếp theo |
|---|---|
| Không có timeline như mong muốn | Xác nhận buffering được đặt trước `run`, endpoint, quyền truy cập và đúng tiến trình. |
| Số step ít bất thường | Sức chứa, bộ lọc, đã drain hay chưa và thời điểm lấy snapshot. |
| Tổng thời gian vận hành lớn hơn vùng trong timeline | Mốc trước JVM, phần chưa instrument, runner/tác vụ nền hoặc thời gian nền tảng định tuyến. |
| Bean kéo dài nhưng chưa biết chờ ở đâu | Thread dump trong lúc đang chậm, JFR và timing dependency. |
| Ứng dụng chết trước khi mở endpoint | Log startup và công cụ thu thập ngoài HTTP; endpoint không thể đọc tiến trình đã mất. |
| Cùng bản build có lần nhanh, lần chậm | Cache, DNS, TLS, backend, retry, CPU throttling và tài nguyên dùng chung. |
| Startup nhanh nhưng request đầu chậm | Lazy bean, connection đầu tiên, cache hoặc công việc dời ra sau ready. |

Đối với một sự cố đang diễn ra, thread dump cho thấy stack chờ hiện tại có thể hữu ích hơn snapshot chỉ có những step đã kết thúc. Startup data và công cụ chẩn đoán runtime bổ sung cho nhau.

## 14. Tự kiểm tra cách hiểu

**Bean A mất 5 giây và bước con B mất 4 giây. Có thể kết luận chúng làm startup chậm 9 giây không?**

Không. Thời gian B có thể đã nằm trong A. Cần xem khoảng thời gian và quan hệ lồng, không cộng duration theo hàng.

**Tên step có `catalogClient` và duration lớn có chứng minh server catalog chậm không?**

Chưa. Có thể thời gian nằm ở DNS, TLS, retry, dữ liệu cục bộ hoặc tạo dependency khác. Cần timing và bằng chứng bổ sung.

**Chuyển warm-up sang ApplicationRunner có làm tổng thời gian tới ready giảm không?**

Không tự động. Runner đồng bộ vẫn được thực hiện trước `ApplicationReadyEvent`; công việc có thể chỉ đổi pha.

**Bật lazy khiến startup nhanh hơn, vậy có thể kết luận đã tối ưu xong không?**

Chưa. Phải kiểm tra request đầu, lỗi bị phát hiện muộn và bộ nhớ khi các bean lazy thực sự được tạo.

**Gọi POST startup rồi GET lại ít dữ liệu hơn có nhất thiết là lỗi ghi nhận không?**

Không. POST có thể đã drain buffer. Cần xác định lịch và quyền sở hữu của các công cụ thu thập.

**Startup data có thay thế readiness không?**

Không. Timeline giải thích một phần quá trình khởi tạo; readiness phản ánh khả năng nhận traffic theo hợp đồng hiện tại. Hai nguồn có vai trò khác nhau trong vận hành.

Việc liên hệ startup data với bean và dependency ngoài cần một chuỗi bằng chứng: xác định mốc, đọc đúng cây step, tìm phạm vi con và đối chiếu thời gian chờ thực tế. Khi giữ chuỗi này rõ ràng, thay đổi startup có thể được đánh giá bằng tác động tới khả năng phục vụ thay vì chỉ bằng một con số khởi động ngắn hơn.