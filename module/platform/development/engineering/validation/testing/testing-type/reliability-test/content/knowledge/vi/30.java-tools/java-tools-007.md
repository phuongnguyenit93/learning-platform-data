# Kiểm thử cấu hình chịu lỗi của Resilience4j khi ứng dụng sử dụng

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), các cơ chế như circuit breaker, retry, rate limiter, bulkhead và time limiter giúp ứng dụng Java kiểm soát tác động khi dependency chậm, lỗi hoặc quá tải. Tuy nhiên, chỉ thêm annotation hoặc khai báo YAML không chứng minh ứng dụng đang sử dụng đúng cấu hình. Tên instance có thể không khớp, profile triển khai có thể ghi đè giá trị, annotation có thể không được kích hoạt do cách gọi nội bộ, hoặc fallback có thể che giấu lỗi và trả kết quả thành công không đúng.

Bài học này hướng dẫn cách kiểm thử cấu hình Resilience4j trong ứng dụng Java, từ việc xác định dependency và chính sách chịu lỗi đến xác minh cấu hình thực tế, hành vi khi fault xảy ra, metric và quá trình phục hồi. Trọng tâm là kiểm tra ứng dụng đã áp dụng đúng chính sách theo từng dependency và hành trình, không chỉ kiểm tra file cấu hình có cú pháp hợp lệ.

Sau bài học, bạn có thể:

- Giải thích vai trò và giới hạn của các module Resilience4j thường dùng.
- Ánh xạ dependency và hành trình nghiệp vụ đến instance cấu hình phù hợp.
- Kiểm tra cấu hình YAML, profile, tên instance và cấu hình thực tế khi ứng dụng khởi động.
- Thiết kế kịch bản cho circuit breaker, retry, rate limiter, bulkhead và time limiter.
- Xác minh fallback, thứ tự decorator, exception classification và hành vi khi phục hồi.
- Viết unit test và integration test để chứng minh cấu hình được áp dụng qua Spring proxy hoặc decorator.
- Đánh giá metric, log, trace và SLI/SLO trong điều kiện lỗi phụ thuộc.

## 1. Resilience4j trong kiểm thử độ tin cậy

Resilience4j là thư viện Java cung cấp các cơ chế để giới hạn và kiểm soát tác động của lỗi khi ứng dụng gọi dịch vụ khác hoặc xử lý công việc có nguy cơ quá tải. Các cơ chế phổ biến gồm:

| Cơ chế | Mục đích | Câu hỏi kiểm thử |
|---|---|---|
| CircuitBreaker | Tạm ngừng gọi dependency khi tỷ lệ lỗi hoặc lời gọi chậm vượt ngưỡng | Khi nào breaker mở, từ chối lời gọi và cho phép thử lại? |
| Retry | Thử lại thao tác được xem là có thể phục hồi | Có thử đúng số lần, đúng loại lỗi và đúng khoảng chờ không? |
| RateLimiter | Giới hạn tốc độ cấp quyền thực hiện thao tác | Lưu lượng vượt quota có bị trì hoãn hoặc từ chối theo chính sách không? |
| Bulkhead | Giới hạn số thao tác đồng thời hoặc cô lập worker | Một dependency chậm có chiếm hết tài nguyên của nhóm khác không? |
| TimeLimiter | Giới hạn thời gian chờ kết quả bất đồng bộ | Kết quả timeout có được phản ánh đúng và tác vụ nền được xử lý ra sao? |

Resilience4j cung cấp các thành phần độc lập và có thể kết hợp. Không phải ứng dụng nào cũng cần tất cả. Chính sách cần dựa trên đặc tính của dependency, khả năng idempotent, mức độ quan trọng của hành trình và giới hạn tải.

Ví dụ, một lời gọi đọc danh mục có thể phù hợp với retry giới hạn và circuit breaker. Một thao tác thanh toán cần idempotency và đối soát trước khi thử lại. Một tác vụ báo cáo có thể cần bulkhead riêng để không chiếm thread của request tương tác. Cấu hình dùng chung cho mọi dependency dễ tạo chính sách không phù hợp.

## 2. Xác định dependency và chính sách trước khi cấu hình

Trước khi kiểm tra Resilience4j, lập danh sách lời gọi ra ngoài và phân loại chúng theo rủi ro.

Với mỗi dependency, ghi:

- Tên instance dự kiến dùng trong Resilience4j.
- Hành trình và thao tác nghiệp vụ gọi dependency.
- Thời gian phản hồi thông thường và giới hạn timeout.
- Loại lỗi có thể xảy ra: lỗi tạm thời, lỗi dữ liệu, lỗi xác thực, timeout hoặc giới hạn quota.
- Thao tác có idempotent không; có idempotency key hoặc transaction reference không.
- Khi dependency lỗi, hệ thống có fallback nào được phép sử dụng không.
- Mức lưu lượng, concurrency và giới hạn của nhà cung cấp.
- SLI/SLO đầu cuối và hành vi mong đợi khi suy giảm.

Ví dụ:

| Dependency | Thao tác | Chính sách cần xem xét | Rủi ro cần kiểm thử |
|---|---|---|---|
| Inventory API | Đọc tồn kho | Timeout, retry giới hạn, circuit breaker | Timeout kéo dài làm request tích tụ |
| Payment API | Tạo giao dịch thanh toán | Timeout, idempotency, reconciliation; retry rất thận trọng | Timeout sau khi nhà cung cấp đã xử lý |
| Recommendation API | Lấy gợi ý | Bulkhead, circuit breaker, fallback | Gợi ý chậm chiếm thread của luồng đặt hàng |
| Partner API | Tra cứu theo quota | Rate limiter, timeout | Vượt quota hoặc nhiều client retry đồng thời |
| Reporting worker | Tạo báo cáo nền | Thread-pool bulkhead, queue giới hạn | Batch chiếm hết worker hoặc bộ nhớ |

Cấu hình cần được đặt theo tên dependency có ý nghĩa. Tránh đặt một instance default rồi áp dụng cho tất cả lời gọi nếu chúng có timeout, mức độ quan trọng và khả năng retry khác nhau.

## 3. Kiểm tra cấu hình được nạp vào ứng dụng

Một lỗi phổ biến là file YAML có vẻ đúng nhưng ứng dụng đang chạy với giá trị khác. Nguyên nhân có thể là sai tên instance, sai prefix, profile ghi đè, dependency chưa được thêm, hoặc annotation không được kích hoạt.

### 3.1 Kiểm tra phiên bản và dependency

Với Spring Boot, cần chọn artifact tích hợp phù hợp với dòng phiên bản Spring Boot đang sử dụng, chẳng hạn starter dành cho Spring Boot 2 hoặc Spring Boot 3 theo phiên bản Resilience4j tương ứng. Quản lý phiên bản nhất quán bằng BOM hoặc dependency management của dự án, tránh trộn các module Resilience4j khác phiên bản.

Kiểm tra tối thiểu:

- Module Spring Boot integration có mặt trong runtime classpath.
- Module tính năng được dùng có trong dependency graph.
- Annotation support và AOP được kích hoạt khi dùng annotation.
- Micrometer hoặc hệ thống metric tương ứng được tích hợp nếu cần xuất metric.
- Phiên bản Java, Spring Boot và Resilience4j tương thích.
- Không có dependency cũ bị kéo vào ngoài dự kiến.

Chỉ kiểm tra file build chưa đủ. Xác nhận dependency graph của cấu hình build thực tế và khởi động application context trong profile gần với môi trường triển khai.

### 3.2 Kiểm tra tên instance

Tên trong annotation phải khớp với tên instance cấu hình. Ví dụ, @CircuitBreaker(name = "inventory") phải trỏ đến instance inventory trong cấu hình. Nếu annotation dùng inventoryClient nhưng YAML chỉ khai báo inventory, ứng dụng có thể sử dụng cấu hình mặc định hoặc tạo instance khác tùy cách tích hợp.

Nên thống nhất quy ước tên theo dependency và kiểm tra các điểm sau:

- Tên instance trong annotation hoặc decorator.
- Tên instance trong YAML.
- Tên metric được xuất.
- Tên hiển thị trong log và dashboard.
- Tên được dùng trong test để truy cập registry.

Tên phải nhất quán từ mã nguồn đến quan sát vận hành. Nếu đổi tên instance, cần cập nhật test và dashboard tương ứng.

### 3.3 Ví dụ cấu hình Spring Boot

Đoạn YAML dưới đây minh họa cách khai báo các chính sách riêng. Giá trị chỉ để minh họa; cần điều chỉnh theo latency, quota, tải và cam kết nghiệp vụ thực tế.

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      inventory:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallDurationThreshold: 2s
        slowCallRateThreshold: 60
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
        automaticTransitionFromOpenToHalfOpenEnabled: false
        registerHealthIndicator: true

  retry:
    instances:
      inventory:
        maxAttempts: 3
        waitDuration: 200ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        retryExceptions:
          - java.io.IOException
          - java.util.concurrent.TimeoutException
        ignoreExceptions:
          - com.example.InvalidInventoryRequestException

  ratelimiter:
    instances:
      partnerApi:
        limitForPeriod: 50
        limitRefreshPeriod: 1s
        timeoutDuration: 0

  bulkhead:
    instances:
      recommendations:
        maxConcurrentCalls: 6
        maxWaitDuration: 0

  thread-pool-bulkhead:
    instances:
      reporting:
        coreThreadPoolSize: 2
        maxThreadPoolSize: 4
        queueCapacity: 12
        keepAliveDuration: 20ms

  timelimiter:
    instances:
      inventory:
        timeoutDuration: 2s
        cancelRunningFuture: true
~~~

Khi dùng cấu hình trên, hãy xác minh các điểm sau:

- Circuit breaker có đủ số mẫu trước khi tính tỷ lệ lỗi hay không.
- Cửa sổ đo và ngưỡng lỗi/chậm có phù hợp với lưu lượng thực tế không.
- Retry chỉ áp dụng cho lỗi tạm thời đã chọn và không lặp lỗi nghiệp vụ không thể phục hồi.
- Rate limiter giới hạn theo đúng đơn vị và quota mà nhà cung cấp yêu cầu.
- Bulkhead từ chối hoặc chờ theo giới hạn đã định.
- Thread-pool bulkhead có queue hữu hạn và tổng thread không vượt ngân sách.
- Time limiter được áp dụng cho tác vụ bất đồng bộ phù hợp.
- Các giá trị thực tế sau khi nạp cấu hình trùng với giá trị đã dự định.

Tên property có thể khác theo module hoặc phiên bản tích hợp. Khi nâng cấp Resilience4j, kiểm tra tài liệu đúng phiên bản và xác minh cấu hình trong application context, thay vì giả định mọi phiên bản nhận cùng một schema.

### 3.4 Kiểm tra profile và cấu hình ghi đè

Ứng dụng có thể chạy với profile local, test, staging hoặc production. Các profile có thể thay đổi timeout, số lần retry, quota hoặc số worker. Một test chỉ đọc file YAML mặc định sẽ không chứng minh profile triển khai đang dùng đúng chính sách.

Nên kiểm tra:

- Profile đang hoạt động khi test khởi động.
- Environment variable hoặc command-line property có ghi đè YAML không.
- Config server hoặc secret/config store có cấp giá trị khác không.
- Test dùng cùng prefix và cách bind như ứng dụng triển khai.
- Thay đổi cấu hình được áp dụng lúc khởi động hay có cơ chế refresh.
- Cấu hình production có giới hạn an toàn, không vô tình dùng giá trị test.

Không đưa secret vào cấu hình Resilience4j hoặc log. Những giá trị như timeout và quota thường không phải secret nhưng vẫn cần được quản lý theo môi trường.

## 4. Kiểm thử CircuitBreaker

Circuit breaker ngăn ứng dụng tiếp tục gọi dependency khi các dấu hiệu lỗi vượt ngưỡng. Nó thường có ba trạng thái chính:

- **CLOSED:** lời gọi được phép đi qua; breaker thu thập kết quả.
- **OPEN:** lời gọi bị từ chối nhanh, không gọi dependency.
- **HALF_OPEN:** chỉ một số lượng lời gọi thăm dò được phép để đánh giá dependency đã phục hồi chưa.

Một số trạng thái bổ sung như DISABLED, FORCED_OPEN hoặc METRICS_ONLY có thể xuất hiện tùy cấu hình và phiên bản.

### 4.1 Cấu hình cửa sổ và ngưỡng

Circuit breaker thường dùng cửa sổ theo số lượng lời gọi hoặc theo thời gian. Các tham số cần kiểm tra:

| Tham số | Ý nghĩa | Điều cần xác minh |
|---|---|---|
| slidingWindowType | COUNT_BASED hoặc TIME_BASED | Cách tính phù hợp với lưu lượng |
| slidingWindowSize | Kích thước cửa sổ | Có đủ mẫu đại diện không |
| minimumNumberOfCalls | Số mẫu tối thiểu trước khi đánh giá | Không mở quá sớm vì ít mẫu |
| failureRateThreshold | Tỷ lệ lỗi để mở breaker | Phù hợp mức lỗi có thể chấp nhận |
| slowCallDurationThreshold | Ngưỡng xem lời gọi là chậm | Phù hợp timeout và SLO |
| slowCallRateThreshold | Tỷ lệ lời gọi chậm để mở breaker | Bảo vệ khi dependency chậm nhưng chưa lỗi |
| waitDurationInOpenState | Thời gian ở OPEN | Không thử lại quá sớm |
| permittedNumberOfCallsInHalfOpenState | Số lời gọi thăm dò | Không tạo tải lớn lên dependency mới phục hồi |

Một test cần chứng minh breaker chỉ đánh giá sau khi đạt minimum number of calls. Sau đó tạo đủ lỗi hoặc lời gọi chậm để vượt ngưỡng, xác minh trạng thái OPEN và xác minh lời gọi tiếp theo bị từ chối mà không chạm dependency.

### 4.2 Kiểm tra phân loại exception và kết quả

Không phải mọi exception đều thể hiện dependency đang lỗi. Ví dụ, lỗi dữ liệu đầu vào hoặc lỗi quyền truy cập thường không nên làm breaker mở. Ngược lại, timeout, lỗi kết nối hoặc lỗi máy chủ có thể được tính là failure theo chính sách.

Kiểm tra:

- Exception nào được ghi nhận là failure.
- Exception nào bị ignore.
- Exception không nằm trong danh sách được xử lý như thế nào theo cấu hình.
- Có predicate phân loại kết quả nghiệp vụ không.
- Lỗi do caller hoặc validation có bị tính nhầm thành lỗi dependency không.

Nếu dùng recordExceptions hoặc ignoreExceptions, cần viết test cho cả hai phía của ranh giới. Đừng chỉ test một exception được ghi nhận. Một cấu hình phân loại sai có thể làm breaker mở vì lỗi client hoặc không mở khi dependency thật sự mất kết nối.

### 4.3 Kiểm tra HALF_OPEN và phục hồi

Sau khi hết thời gian OPEN, breaker có thể chuyển sang HALF_OPEN hoặc được chuyển tự động tùy cấu hình. Chỉ số lời gọi thăm dò được giới hạn để tránh tạo tải lớn khi dependency vừa phục hồi.

Kịch bản kiểm thử:

1. Đưa breaker vào CLOSED và xác minh lời gọi bình thường.
2. Làm dependency lỗi đủ số mẫu để vượt ngưỡng.
3. Xác minh breaker chuyển OPEN.
4. Gọi thêm request và xác minh dependency không nhận các request bị breaker chặn.
5. Chờ hoặc điều khiển thời gian theo cơ chế test phù hợp.
6. Xác minh HALF_OPEN chỉ cho phép số lời gọi thăm dò đã cấu hình.
7. Cho dependency trả kết quả tốt và xác minh breaker trở về CLOSED theo điều kiện.
8. Lặp lại với probe tiếp tục thất bại để xác minh breaker trở về OPEN.

Không kết luận phục hồi chỉ vì trạng thái breaker chuyển CLOSED. Cần xác minh tỷ lệ thành công của hành trình và dependency thực sự đáp ứng request.

### 4.4 Ví dụ unit test cho trạng thái OPEN

Ví dụ dưới đây minh họa kiểm tra ngưỡng bằng cấu hình tạo trực tiếp. Test thực tế nên dùng phiên bản thư viện và test framework mà dự án đã khóa.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

import org.junit.jupiter.api.Test;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

class InventoryCircuitBreakerTest {

    @Test
    void opensAfterConfiguredFailureThreshold() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
            .slidingWindowSize(4)
            .minimumNumberOfCalls(4)
            .failureRateThreshold(50)
            .waitDurationInOpenState(Duration.ofSeconds(10))
            .build();

        CircuitBreaker breaker =
            CircuitBreaker.of("inventory-test", config);

        for (int i = 0; i < 4; i++) {
            assertThrows(IllegalStateException.class,
                () -> breaker.executeSupplier(() -> {
                    throw new IllegalStateException("simulated dependency failure");
                }));
        }

        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

        assertThrows(CallNotPermittedException.class,
            () -> breaker.executeSupplier(() -> "should not reach dependency"));
    }
}
~~~

Test này xác minh ngưỡng và trạng thái của instance được tạo trực tiếp. Nó chưa chứng minh YAML hoặc annotation của ứng dụng đã được bind đúng. Cần integration test riêng để kiểm tra wiring thực tế.

## 5. Kiểm thử Retry và nguy cơ khuếch đại tải

Retry có thể giúp vượt qua lỗi tạm thời, nhưng cũng có thể làm tăng lưu lượng khi dependency đang quá tải. Một request logic có thể tạo nhiều lần gọi vật lý.

Các tham số cần kiểm tra:

- maxAttempts: tổng số lần thử, bao gồm lần đầu.
- waitDuration: khoảng chờ giữa các lần thử.
- exponential backoff và multiplier nếu sử dụng.
- randomized wait hoặc jitter nếu cấu hình hỗ trợ.
- exception được retry và exception bị bỏ qua.
- predicate theo kết quả trả về nếu ứng dụng dùng kết quả nghiệp vụ.
- tổng thời gian của toàn bộ chuỗi retry so với timeout hành trình.

Ví dụ, maxAttempts bằng 3 thường có nghĩa tối đa ba lần gọi tổng cộng, không phải một lần đầu cộng ba lần retry. Test phải xác minh số lần gọi thực tế để tránh hiểu nhầm.

### 5.1 Kiểm tra loại lỗi

Dùng dependency giả lập trả về lần lượt:

- lỗi kết nối hoặc timeout tạm thời;
- lỗi máy chủ có thể phục hồi;
- lỗi validation hoặc authorization;
- lỗi nghiệp vụ không thể thử lại;
- kết quả thành công sau một vài lần lỗi.

Xác minh retry chỉ diễn ra với loại lỗi đã chọn. Một lỗi validation không nên bị gửi lại nhiều lần vì nội dung request không thay đổi.

### 5.2 Kiểm tra idempotency

Retry thao tác ghi có thể tạo side effect lặp. Với thanh toán, tạo đơn hoặc chuyển tiền, phải xác minh idempotency key hoặc cơ chế deduplication được truyền qua các lần thử. Nếu dependency không hỗ trợ idempotency, cần quy trình đối soát trước khi gửi lại khi kết quả chưa rõ.

Kịch bản cần mô phỏng trường hợp dependency đã thực hiện thao tác nhưng phản hồi bị mất. Sau retry hoặc reconciliation, xác minh chỉ có một tác động nghiệp vụ.

### 5.3 Kiểm tra retry amplification

Đo số lần gọi vật lý trên mỗi request logic. Nếu 100 request logic tạo 300 request vật lý vì mỗi request thử ba lần, tải dependency tăng gấp ba trong thời điểm lỗi.

Theo dõi:

- retry count theo dependency;
- request logic và request vật lý;
- latency tổng và latency từng lần thử;
- error rate trước và sau retry;
- queue và connection pool;
- tổng thời gian nằm trong deadline của hành trình.

Retry phải có ngân sách và thời hạn tổng. Không để retry kéo dài quá deadline của người dùng hoặc giữ tài nguyên trong thời gian không cần thiết.

## 6. Kiểm thử RateLimiter

RateLimiter giới hạn số quyền thực hiện thao tác trong một khoảng thời gian. Nó hữu ích khi dependency có quota theo giây/phút hoặc cần giới hạn lưu lượng để bảo vệ năng lực.

Các tham số thường cần kiểm tra:

- limitForPeriod: số quyền trong một chu kỳ.
- limitRefreshPeriod: độ dài chu kỳ làm mới quyền.
- timeoutDuration: thời gian tối đa chờ quyền.

Với timeoutDuration bằng không, yêu cầu không lấy được quyền thường bị từ chối ngay. Nếu cho phép chờ, cần kiểm tra thời gian chờ có nằm trong deadline nghiệp vụ không.

Kịch bản kiểm thử:

1. Cấu hình quota nhỏ trong test.
2. Gửi số request trong giới hạn và xác minh chúng được cấp quyền.
3. Gửi vượt quota trong cùng chu kỳ.
4. Xác minh request bị từ chối hoặc chờ đúng chính sách.
5. Chờ chu kỳ làm mới và xác minh quyền được cấp lại.
6. Kiểm tra nhiều thread đồng thời để phát hiện cấp quyền vượt giới hạn.
7. Kiểm tra quota theo từng instance và tổng quota nếu ứng dụng chạy nhiều replica.

Lưu ý rằng RateLimiter trong bộ nhớ của mỗi instance thường giới hạn cục bộ. Nếu có nhiều replica, tổng lưu lượng có thể lớn hơn quota của một instance. Nếu nhà cung cấp áp quota toàn tài khoản, cần cơ chế phân phối quota hoặc giới hạn ở gateway/dịch vụ dùng chung.

Không nên coi RateLimiter là hàng đợi vô hạn. Nếu chờ quá lâu, request có thể hết hạn và giữ thread. Hãy chọn timeout phù hợp hoặc từ chối nhanh kèm hướng dẫn retry sau.

## 7. Kiểm thử Bulkhead

Bulkhead giới hạn số lời gọi đồng thời hoặc tách worker để một dependency chậm không chiếm toàn bộ tài nguyên.

Resilience4j có hai kiểu thường dùng:

- **Semaphore bulkhead:** giới hạn số thao tác đồng thời bằng permit. Phù hợp khi caller tự quản lý thread.
- **Thread-pool bulkhead:** chạy công việc trong pool riêng với giới hạn thread và queue. Phù hợp với tác vụ bất đồng bộ cần executor riêng.

### 7.1 Semaphore bulkhead

Các tham số quan trọng gồm maxConcurrentCalls và maxWaitDuration.

Kịch bản:

1. Đặt giới hạn đồng thời nhỏ.
2. Dùng latch giữ các lời gọi đầu tiên chưa hoàn tất.
3. Gửi thêm lời gọi vượt giới hạn.
4. Xác minh lời gọi vượt giới hạn bị từ chối hoặc chờ theo cấu hình.
5. Giải phóng latch và xác minh permit được trả lại.
6. Lặp lại khi lời gọi ném exception hoặc bị cancel để kiểm tra không rò rỉ permit.

Một lỗi thường gặp là permit không được giải phóng trong nhánh exception hoặc cancellation. Khi đó, bulkhead có thể từ chối mọi request dù dependency đã khỏe.

### 7.2 Thread-pool bulkhead

Kiểm tra:

- core và max thread;
- queue capacity;
- chính sách từ chối khi queue đầy;
- thời gian giữ thread;
- số tác vụ đang chạy và đang chờ;
- hành vi khi tác vụ ném exception hoặc bị cancel;
- tổng số thread trên tất cả instance.

Queue không giới hạn có thể biến quá tải thành độ trễ và tiêu thụ bộ nhớ tăng dần. Queue capacity phải hữu hạn và oldest task age cần được quan sát.

### 7.3 Kiểm tra isolation

Tạo tải chậm cho một dependency và xác minh nhóm tác vụ khác vẫn có năng lực. Không chỉ nhìn số thread của bulkhead bị tác động; hãy đo SLI của hành trình đối chứng. Một bulkhead riêng ở ứng dụng không bảo vệ được database hoặc CPU nếu hai nhóm vẫn dùng chung tài nguyên hạ tầng.

## 8. Kiểm thử TimeLimiter và timeout

TimeLimiter giới hạn thời gian chờ kết quả của một tác vụ bất đồng bộ, thường thông qua Future hoặc CompletionStage tùy cách tích hợp.

Cần phân biệt ba thời hạn:

- timeout của lời gọi mạng hoặc client;
- timeout của TimeLimiter;
- deadline tổng của hành trình người dùng.

Các giá trị phải phối hợp. Nếu retry tạo nhiều lần gọi, tổng thời gian có thể vượt deadline dù từng lần gọi nằm trong timeout.

cancelRunningFuture điều khiển việc yêu cầu hủy future khi timeout. Hủy future không bảo đảm mọi thao tác I/O hoặc xử lý phía remote lập tức dừng. Tác vụ bên dưới phải hỗ trợ cancellation hoặc có timeout riêng. Nếu không, công việc có thể tiếp tục chiếm tài nguyên sau khi caller đã nhận timeout.

Kịch bản kiểm thử:

1. Tạo tác vụ bất đồng bộ hoàn tất trước timeout và xác minh kết quả thành công.
2. Tạo tác vụ hoàn tất sau timeout và xác minh caller nhận timeout theo chính sách.
3. Kiểm tra future có được yêu cầu cancel hay không.
4. Xác minh tác vụ nền có dừng thực tế hoặc được giới hạn tài nguyên.
5. Kiểm tra trạng thái nghiệp vụ không bị báo thất bại chắc chắn nếu tác động ở dependency có thể đã xảy ra.
6. Đo latency và số tác vụ vẫn chạy sau timeout.

## 9. Kiểm tra cách kết hợp các decorator

Trong ứng dụng, nhiều cơ chế có thể bao quanh cùng một lời gọi. Thứ tự áp dụng có thể làm thay đổi hành vi.

Ví dụ, Retry(CircuitBreaker(call)) có thể tạo nhiều lần đi qua circuit breaker, khiến breaker ghi nhận từng lần thử. CircuitBreaker(Retry(call)) có thể xem toàn bộ chuỗi retry như một lần gọi ở lớp ngoài. Điều này ảnh hưởng đến số mẫu, tỷ lệ lỗi và thời điểm breaker mở.

Tương tự, nếu bulkhead nằm ngoài retry, một request logic có thể giữ permit trong suốt các lần thử và khoảng chờ. Nếu retry nằm ngoài bulkhead, mỗi lần thử có thể lấy permit riêng. Không có một thứ tự duy nhất phù hợp mọi ứng dụng; cần chọn theo mục tiêu bảo vệ và kiểm tra bằng test.

Khi dùng annotation Spring, các aspect có thứ tự thực thi và có thể được cấu hình. Khi dùng functional decorators, thứ tự lồng nhau thể hiện trực tiếp trong mã. Với luồng quan trọng, nên làm rõ thứ tự trong thiết kế và viết integration test chứng minh hành vi thực tế.

Một ma trận kiểm thử có thể gồm:

| Kết hợp | Điều cần xác minh |
|---|---|
| Retry + CircuitBreaker | Breaker đếm từng attempt hay cả operation; retry dừng khi breaker OPEN |
| Retry + TimeLimiter | Tổng thời gian retry không vượt deadline; timeout có được retry không |
| Bulkhead + Retry | Permit được giữ hay cấp lại theo từng attempt; không rò rỉ permit |
| RateLimiter + Retry | Retry có tiêu thụ quota mới không; có tạo burst sau khi quota làm mới không |
| CircuitBreaker + Fallback | Fallback được gọi khi OPEN và không che giấu trạng thái nghiệp vụ |
| TimeLimiter + Bulkhead | Tác vụ timeout có giải phóng năng lực bulkhead thực tế không |

Không chỉ kiểm tra kết quả trả về. Đếm số lần gọi dependency, số permit, số retry, trạng thái breaker và thời gian hoàn tất để xác nhận decorator hoạt động theo thiết kế.

## 10. Kiểm thử fallback và thông báo suy giảm

Fallback có thể giữ ứng dụng phản hồi khi dependency lỗi, nhưng fallback không được làm sai kết quả nghiệp vụ.

Ví dụ, dịch vụ gợi ý có thể trả danh sách rỗng hoặc nội dung mặc định khi dependency không khả dụng. Đây có thể là fallback hợp lệ nếu giao diện thể hiện gợi ý tạm thời không khả dụng. Với thanh toán, fallback trả “đã thanh toán” khi chưa có xác nhận là không hợp lệ.

Khi dùng fallbackMethod trong Spring:

- Phương thức fallback cần có kiểu trả về tương thích.
- Tham số nghiệp vụ cần khớp phương thức gốc; có thể nhận thêm exception phù hợp theo hợp đồng fallback.
- Kiểm tra fallback được gọi cho đúng lỗi và không bị gọi cho lỗi không thuộc chính sách.
- Không để fallback nuốt mọi exception rồi trả dữ liệu thành công mặc định.
- Ghi nhận trạng thái suy giảm và nguyên nhân có thể phân loại.
- Không đưa stack trace hoặc thông tin nhạy cảm vào phản hồi cho người dùng.

Ví dụ minh họa:

~~~java
@CircuitBreaker(name = "recommendations", fallbackMethod = "fallback")
public RecommendationResult getRecommendations(String customerId) {
    return recommendationClient.fetch(customerId);
}

public RecommendationResult fallback(
        String customerId,
        Throwable cause) {
    return RecommendationResult.unavailable(
        "Recommendations are temporarily unavailable"
    );
}
~~~

Kết quả fallback phải thể hiện rõ trạng thái unavailable hoặc degraded trong mô hình dữ liệu. Không trả một object rỗng có vẻ giống kết quả hợp lệ nếu client không thể phân biệt dữ liệu thật và dữ liệu thay thế.

## 11. Kiểm thử annotation và Spring proxy

Khi dùng annotation Resilience4j trong Spring, hành vi thường được áp dụng qua AOP proxy. Vì vậy, kiểm tra phương thức được gọi qua Spring bean proxy là cần thiết.

Một lỗi phổ biến là self-invocation: một phương thức trong cùng class gọi trực tiếp phương thức khác có annotation. Lời gọi nội bộ này có thể không đi qua proxy nên annotation không được áp dụng như mong đợi.

Ví dụ:

~~~java
@Service
public class InventoryService {

    public InventoryResult load(String sku) {
        return loadRemote(sku); // lời gọi nội bộ
    }

    @CircuitBreaker(name = "inventory", fallbackMethod = "fallback")
    public InventoryResult loadRemote(String sku) {
        return inventoryClient.fetch(sku);
    }

    public InventoryResult fallback(String sku, Throwable cause) {
        return InventoryResult.unavailable();
    }
}
~~~

Nếu loadRemote được gọi trực tiếp từ load trong cùng bean, test cần xác minh proxy có thực sự áp dụng hay không. Một cách thiết kế thường rõ ràng hơn là chuyển lời gọi được bảo vệ sang một bean riêng và gọi qua bean đó.

Integration test nên:

1. Khởi động application context với cấu hình test.
2. Inject service từ Spring container.
3. Gọi phương thức qua bean được inject, không tự tạo instance bằng new.
4. Dùng dependency giả lập để tạo lỗi hoặc độ trễ.
5. Xác minh số lần gọi, trạng thái breaker, fallback và kết quả nghiệp vụ.
6. Kiểm tra metric hoặc event nếu chúng là một phần yêu cầu.

Unit test tạo trực tiếp đối tượng Java hữu ích cho logic riêng, nhưng không chứng minh Spring AOP, property binding hoặc profile hoạt động đúng.

## 12. Kiểm tra metric và khả năng quan sát

Resilience4j có thể tích hợp với Micrometer để xuất metric. Tên metric và tag cụ thể phụ thuộc module, phiên bản và cấu hình tích hợp; cần xác minh trên registry thực tế của ứng dụng.

Các nhóm tín hiệu cần quan sát:

| Cơ chế | Tín hiệu cần theo dõi |
|---|---|
| CircuitBreaker | Số lời gọi theo kết quả, trạng thái breaker, số lời gọi bị từ chối, số lời gọi chậm |
| Retry | Số lần thử, kết quả thành công sau retry, retry thất bại |
| RateLimiter | Quyền còn lại, số lần được cấp quyền, số lần bị từ chối hoặc chờ |
| Bulkhead | Số lời gọi đồng thời, số permit còn lại, queue và số lần bị từ chối |
| TimeLimiter | Số tác vụ timeout, thời gian hoàn tất và cancellation |
| Hành trình nghiệp vụ | Tỷ lệ hoàn tất, p95/p99, UNKNOWN outcome, fallback và giao dịch cần đối soát |

Không chỉ nhìn metric của Resilience4j. Một breaker mở có thể là hành vi đúng, nhưng nếu hành trình thiết yếu không có fallback hoặc trạng thái chưa xác định không được đối soát, hệ thống vẫn có thể vi phạm yêu cầu nghiệp vụ.

Log và trace nên có tên instance, operation ID hoặc trace ID, dependency, kết quả và thời điểm. Tránh gắn ID có độ đa dạng cao làm label metric vì có thể tạo quá nhiều time series.

## 13. Quy trình kiểm thử cấu hình Resilience4j trong ứng dụng

Có thể áp dụng quy trình sau cho mỗi dependency:

1. **Xác định chính sách:** ghi rõ timeout, retry, breaker, quota, concurrency, fallback và điều kiện hoàn tất nghiệp vụ.
2. **Kiểm tra dependency graph:** xác nhận module Resilience4j, Spring integration và AOP phù hợp phiên bản.
3. **Kiểm tra cấu hình:** xác minh prefix, instance name, profile và giá trị ghi đè.
4. **Xác minh cấu hình runtime:** kiểm tra registry hoặc bean để biết instance nào thực sự được tạo và giá trị nào đang có hiệu lực.
5. **Kiểm thử từng cơ chế:** tạo lỗi có kiểm soát, đếm lần gọi, đo thời gian và kiểm tra trạng thái.
6. **Kiểm thử kết hợp:** xác minh thứ tự decorator, deadline, retry budget và tài nguyên.
7. **Kiểm thử fallback:** xác minh nội dung trả về phản ánh đúng trạng thái degraded, partial hoặc unknown.
8. **Kiểm thử phục hồi:** dependency khỏe trở lại, breaker half-open/closed, queue drain và SLI trở về mục tiêu.
9. **Kiểm tra quan sát:** metric, log, trace và dashboard cho thấy được hành vi đã xảy ra.
10. **Lưu bằng chứng:** cấu hình runtime, test report, số lần gọi, timeline fault, metric và kết quả nghiệp vụ.

### 13.1 Ma trận test tối thiểu

| Nhóm | Trường hợp bình thường | Trường hợp lỗi | Trường hợp phục hồi |
|---|---|---|---|
| CircuitBreaker | Dependency khỏe, breaker CLOSED | Lỗi/chậm vượt ngưỡng, OPEN | HALF_OPEN probe đạt hoặc thất bại |
| Retry | Lần đầu thành công | Lỗi tạm thời, lỗi không retry, hết attempts | Thành công sau retry |
| RateLimiter | Trong quota | Vượt quota | Quyền được cấp lại sau chu kỳ |
| Bulkhead | Concurrency trong giới hạn | Pool/queue đầy | Permit/worker được giải phóng |
| TimeLimiter | Hoàn tất trước timeout | Quá thời hạn | Tác vụ và tài nguyên được dọn đúng |
| Fallback | Không cần fallback | Dependency lỗi hoặc breaker OPEN | Trở lại kết quả nguồn chính |
| Kết hợp | Tải bình thường | Fault và quá tải có kiểm soát | SLI và tài nguyên phục hồi |

## 14. Ví dụ tổng hợp: kiểm thử Inventory API

Giả sử ứng dụng Java gọi Inventory API để kiểm tra tồn kho trước khi xác nhận đơn hàng. Chính sách dự kiến:

- Timeout lời gọi ngắn hơn deadline của hành trình.
- Retry tối đa một số lần với lỗi kết nối tạm thời.
- Circuit breaker mở khi tỷ lệ lỗi hoặc lời gọi chậm vượt ngưỡng.
- Bulkhead giới hạn số lời gọi đồng thời đến Inventory API.
- Khi inventory không khả dụng, ứng dụng không tự khẳng định tồn kho còn đủ; đơn được giữ ở trạng thái chờ xác minh nếu nghiệp vụ cho phép.

**Thiết kế test:**

1. Khởi động ứng dụng bằng profile test và xác minh instance inventory đã được tạo.
2. Kiểm tra giá trị cửa sổ, ngưỡng, timeout, retry attempts và concurrency từ cấu hình runtime.
3. Dùng server giả lập trả lời thành công để xác minh đường bình thường.
4. Cho server trả lỗi kết nối một lần rồi thành công; xác minh retry count và kết quả.
5. Cho server tiếp tục timeout; xác minh tổng thời gian, breaker và số request bị từ chối.
6. Giữ các lời gọi đang chạy để làm đầy bulkhead; xác minh lời gọi vượt giới hạn bị từ chối theo chính sách.
7. Xác minh fallback không trả số lượng tồn kho giả định là hợp lệ.
8. Khôi phục server; kiểm tra HALF_OPEN probe, breaker CLOSED và hành trình kiểm tra tồn kho thành công.
9. Đối soát các đơn ở trạng thái chờ, bảo đảm không có đơn được xác nhận khi tồn kho chưa được xác minh.

**Bằng chứng cần lưu:**

- profile và cấu hình runtime;
- tên instance và registry;
- số lần gọi đến server giả lập;
- thời gian từng request và tổng thời gian;
- breaker state transition;
- retry, bulkhead rejection và timeout metrics;
- phản hồi API và trạng thái đơn;
- thời điểm dependency phục hồi và thời điểm SLI trở lại.

## 15. Sai lầm thường gặp

- **Chỉ kiểm tra YAML parse được:** không chứng minh instance runtime dùng đúng giá trị. Kiểm tra registry và hành vi thực tế.
- **Tên annotation không khớp tên cấu hình:** có thể sử dụng cấu hình mặc định hoặc instance khác. Chuẩn hóa và kiểm tra tên.
- **Chỉ test object tạo trực tiếp:** bỏ qua Spring property binding và AOP proxy. Bổ sung integration test qua bean được inject.
- **Bỏ qua self-invocation:** annotation có thể không được áp dụng cho lời gọi nội bộ. Kiểm tra đường gọi qua proxy.
- **Retry mọi exception:** lỗi validation hoặc nghiệp vụ bị lặp vô ích. Phân loại exception và test cả trường hợp bị ignore.
- **Retry thao tác không idempotent:** có thể tạo thanh toán hoặc giao dịch trùng. Dùng idempotency và reconciliation.
- **Không xét decorator order:** breaker có thể đếm số mẫu khác dự kiến hoặc retry giữ permit quá lâu. Test thứ tự kết hợp.
- **Queue hoặc concurrency quá lớn:** bảo vệ cục bộ có thể làm cạn tài nguyên toàn cụm. Tính tổng giới hạn trên mọi replica.
- **Coi timeout là hủy được tác vụ:** Future bị cancel không bảo đảm I/O hoặc remote operation đã dừng. Kiểm tra cancellation thực tế và timeout ở client.
- **Fallback trả dữ liệu giả như thành công:** che giấu lỗi và làm sai SLI. Biểu diễn rõ degraded, unavailable hoặc unknown.
- **Chỉ test trạng thái OPEN:** không kiểm tra HALF_OPEN và phục hồi. Test toàn bộ vòng đời.
- **Không kiểm tra profile triển khai:** giá trị staging hoặc production có thể khác test. Chạy kiểm tra với profile và cách cấp cấu hình tương ứng.
- **Chỉ xem metric thư viện:** bỏ qua outcome nghiệp vụ. Kết hợp metric Resilience4j với SLI hành trình và dữ liệu đối soát.

## 16. Checklist hoàn tất

Trước khi kết luận cấu hình Resilience4j hoạt động đúng, hãy xác nhận:

- [ ] Dependency và hành trình đã được ánh xạ tới instance có tên rõ ràng.
- [ ] Phiên bản Java, Spring Boot và Resilience4j tương thích.
- [ ] Dependency graph có module tích hợp và AOP cần thiết.
- [ ] Cấu hình YAML, profile và giá trị ghi đè đã được kiểm tra.
- [ ] Giá trị runtime được xác minh qua registry hoặc bean thực tế.
- [ ] Circuit breaker được kiểm tra CLOSED, OPEN và HALF_OPEN.
- [ ] Exception classification và ngưỡng failure/slow call có test.
- [ ] Retry có giới hạn, phân loại lỗi và idempotency phù hợp.
- [ ] Rate limiter được kiểm tra theo quota và số replica.
- [ ] Bulkhead được kiểm tra khi pool/queue đầy và sau khi giải phóng tài nguyên.
- [ ] TimeLimiter được kiểm tra cả timeout và cancellation thực tế.
- [ ] Thứ tự decorator và fallback được kiểm chứng trong ứng dụng.
- [ ] Annotation được gọi qua Spring proxy; self-invocation đã được xem xét.
- [ ] Metric, log, trace và SLI phản ánh đúng hành vi và kết quả nghiệp vụ.
- [ ] Dependency phục hồi, breaker đóng lại và các tác vụ tồn được xử lý đúng.
- [ ] Báo cáo có cấu hình runtime, timeline, test result và giới hạn còn lại.

## Kết luận

Kiểm thử cấu hình Resilience4j cần chứng minh cả cấu hình runtime lẫn hành vi thực tế của ứng dụng. Mỗi cơ chế có một mục tiêu riêng: circuit breaker ngăn gọi dependency đang lỗi, retry xử lý lỗi tạm thời, rate limiter giới hạn tốc độ, bulkhead cô lập tài nguyên và time limiter giới hạn thời gian chờ. Khi kiểm tra đúng instance, profile, exception classification, decorator order, Spring proxy, fallback và quá trình phục hồi, nhóm có thể xác nhận ứng dụng suy giảm có kiểm soát và giữ được SLI/SLO của các hành trình thiết yếu.

