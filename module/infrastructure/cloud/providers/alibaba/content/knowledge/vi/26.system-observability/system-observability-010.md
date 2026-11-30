# Xây dựng SLI, SLO và cảnh báo theo tác động người dùng

> **Chương:** Quan sát hệ thống  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và hệ thống tích hợp. Các ví dụ tập trung vào Java/Spring Boot trên Container Service for Kubernetes (ACK), cùng Application Real-Time Monitoring Service (ARMS), Simple Log Service (SLS), Managed Service for Prometheus và CloudMonitor.

## 1. Vì sao theo dõi hạ tầng khỏe chưa đủ?

Một hệ thống bán hàng có thể có ba Pod chạy ổn định, CPU ở mức 40%, health check trả HTTP 200 nhưng 6% khách hàng vẫn không đặt hàng được. Nếu dashboard chỉ quan sát máy chủ và container, đội vận hành có thể bỏ sót sự cố đang ảnh hưởng trực tiếp đến người dùng.

**SLI (Service Level Indicator)** là số đo chất lượng dịch vụ thực tế. **SLO (Service Level Objective)** là mục tiêu định lượng của SLI trong một cửa sổ đánh giá. **Error budget** là lượng lỗi được phép xảy ra mà vẫn đáp ứng SLO. **SLA (Service Level Agreement)** là thỏa thuận với khách hàng, có thể kèm cam kết hoặc chế tài; SLA không đồng nghĩa với SLO nội bộ.

Ví dụ: một checkout SLI đo tỷ lệ thao tác đặt hàng hợp lệ thành công. SLO có thể là **99,9% trong 30 ngày trượt**. Mỗi khi khách hàng không hoàn tất được thao tác vì hệ thống, sự kiện xấu này làm tiêu hao error budget.

Bài học giúp bạn:

1. Chọn hành trình quan trọng của người dùng và định nghĩa sự kiện tốt/xấu.
2. Phân biệt SLI request-based, time-based, latency và deadline của tác vụ nền.
3. Tính SLO, error budget, burn rate theo đúng mẫu số.
4. Ghi metric Java/Spring Boot và thu thập trên Alibaba Cloud.
5. Dùng PromQL xây cảnh báo nhiều cửa sổ theo tác động.
6. Điều tra cảnh báo qua ALB, ACK, ARMS, SLS, RDS và CloudMonitor.
7. Đánh giá chất lượng alert, dữ liệu thiếu, low traffic, chi phí và rủi ro triển khai.

## 2. Đi từ hành trình người dùng đến tín hiệu quan sát

### 2.1. Chọn hành trình thay vì chọn máy chủ

| Hành trình | Người dùng mong đợi | Sự kiện tốt | Sự kiện xấu |
|---|---|---|---|
| Đăng nhập | Vào được tài khoản hợp lệ | Auth thành công, phiên sử dụng được | Lỗi hệ thống, timeout, vòng lặp đăng nhập |
| Xem sản phẩm | Nhận được dữ liệu cần thiết | Trang/API trả nội dung đúng và đủ nhanh | 5xx, dữ liệu lỗi, quá chậm |
| Đặt hàng | Đơn được ghi nhận và xác nhận | Giao dịch hoàn tất theo contract | Timeout, rollback, lỗi kho/RDS, quá tải |
| Tải hóa đơn từ OSS | Lấy đúng hóa đơn đã được cấp quyền | Tệp tải được và hợp lệ | Lỗi truy xuất, tệp hỏng, link sai do hệ thống |
| Xử lý sự kiện | Job hoàn tất đúng hạn | Kết quả bền vững trước deadline | Dead-letter queue, quá hạn, xử lý thất bại |

Đặc biệt với Alibaba Cloud, tình trạng ECS/ACK/RDS/OSS khỏe là **tín hiệu để chẩn đoán**, chưa phải bằng chứng hành trình người dùng thành công. Độ tin cậy thực tế phụ thuộc cả mạng, ứng dụng, điều phối, kết nối DB và logic nghiệp vụ.

### 2.2. Kiến trúc tham chiếu

~~~mermaid
flowchart LR
  U["Người dùng"] --> ALB["Alibaba Cloud ALB / Ingress"]
  ALB --> API["ACK checkout-api Spring Boot"]
  API --> INV["ACK inventory-api"]
  API --> DB["ApsaraDB RDS"]
  API --> W["Queue / worker xử lý nền"]
  API --> M["Micrometer metrics"]
  ALB --> L["Access logs / edge metrics"]
  M --> P["Managed Service for Prometheus"]
  L --> SLS["Simple Log Service"]
  API --> ARMS["ARMS tracing"]
  P --> SLO["SLI / SLO / error budget / alerts"]
  SLS --> ON["On-call & runbook"]
  ARMS --> ON
  SLO --> ON
~~~

**Điểm đo từ edge:** ALB/Ingress hoặc synthetic monitoring có thể thấy request hỏng trước khi tới Spring Boot, ví dụ lỗi routing hoặc kết nối. **Điểm đo từ ứng dụng:** checkout-api biết HTTP 200 có thực sự tương ứng với đơn đặt hàng thành công hay không. Để có SLI phản ánh người dùng, phải hiểu phạm vi của cả hai.

## 3. Viết đặc tả SLI trước khi tạo dashboard

### 3.1. SLI tỷ lệ thành công request-based

Giả sử sản phẩm định nghĩa một thao tác **eligible** là yêu cầu đặt hàng đã qua kiểm tra cơ bản và được chấp nhận xử lý. Một thao tác **good** là đơn đã được ghi nhận bền vững và kết quả thành công được trả đúng contract. Những lỗi hệ thống, timeout, lỗi phụ thuộc và quá tải là **bad**. Validation error do người dùng nhập sai có thể được loại khỏi mẫu số theo đặc tả.

\[
\mathrm{SLI_{success}}=\frac{\mathrm{Good\ events}}{\mathrm{Eligible\ events}}
\]

\[
\mathrm{Error\ ratio}=\frac{\mathrm{Bad\ events}}{\mathrm{Eligible\ events}}
=1-\mathrm{SLI_{success}}
\]

Ví dụ trong 30 ngày có **100.000 eligible attempts**, trong đó 99.870 thành công và 130 thất bại: SLI = 99,87%, error ratio = 0,13%. Nếu SLO là 99,9%, sản phẩm chưa đạt mục tiêu.

Phải quy định rõ:

- Đơn đã được tạo nhưng client timeout có được tính good? Câu trả lời phụ thuộc contract: nếu người dùng không nhận được xác nhận, trải nghiệm vẫn có thể xấu, dù DB đã ghi thành công.
- HTTP 400 do nhập sai khác với HTTP 429 do server từ chối vì quá tải. Không tự động loại tất cả HTTP 4xx khỏi SLI.
- Nếu client retry ba lần cho cùng một idempotency key, SLI **user operation** có thể chỉ tính một lần; SLI **HTTP attempt** có thể tính ba. Không trộn hai cách đếm.
- HTTP 200 với body báo **success=false** có thể vẫn là bad event của SLI nghiệp vụ.
- Các yêu cầu health check, synthetic test và request không liên quan phải được phân loại tách biệt nếu đặc tả SLI không bao gồm.

### 3.2. SLI về độ trễ

Nếu người dùng kỳ vọng thao tác thành công trong tối đa 800 ms:

\[
\mathrm{SLI_{latency}} =
\frac{\mathrm{Eligible\ good\ operations\ completed\ within\ 800ms}}
{\mathrm{All\ eligible\ operations}}
\]

Đây là SLI kết hợp **thành công và đủ nhanh**. Nếu chỉ muốn đo phân phối latency của request thành công, cần ghi rõ loại bỏ các request thất bại từ tử và mẫu. Hai cách đo mang ý nghĩa khác nhau.

P95 latency có thể hữu ích trên dashboard nhưng **P95 < 800 ms** không thay thế định nghĩa tường minh **ít nhất 99% request <= 800 ms**. Khi có histogram bucket 800 ms, tỷ lệ dưới ngưỡng là phép đo trực tiếp cho SLO.

Thống nhất điểm bắt đầu/kết thúc của thời gian: trình duyệt đến kết quả hiển thị, thời gian từ ALB nhận đến trả response, hoặc riêng thời gian Spring Boot xử lý. Các phép đo này không tương đương.

### 3.3. SLI deadline cho tác vụ bất đồng bộ

Một API có thể trả HTTP 202 ngay sau khi đưa công việc vào queue nhưng worker không bao giờ hoàn tất. Với luồng này, SLI phù hợp hơn là:

\[
\mathrm{SLI_{deadline}} =
\frac{\mathrm{Jobs\ completed\ successfully\ within\ 2\ minutes}}
{\mathrm{Jobs\ accepted}}
\]

Khi đánh giá một cohort job mới nhận, phải đợi hết deadline trước khi gắn nhãn bad. Dùng jobId/idempotency key và trạng thái hoàn tất bền vững để tránh đếm nhiều lần do retry. Không coi một HTTP 202 là bằng chứng xử lý nghiệp vụ đã hoàn thành.

### 3.4. Mẫu tài liệu SLI

| Trường | Đặc tả mẫu cho checkout |
|---|---|
| Tên | checkout_success_ratio |
| Tác động | Khách hàng đặt đơn hợp lệ và nhận xác nhận đúng |
| Phạm vi | Checkout web/mobile tại region được chọn |
| Eligible | Thao tác đã qua validation, được chấp nhận xử lý |
| Good | Hoàn tất đúng contract trong giới hạn xử lý |
| Bad | Lỗi server, timeout, lỗi phụ thuộc, throttling gây thất bại |
| Ngoại lệ | Validation do client, health check, synthetic riêng |
| Nguồn chính | Business event/metric + đối chiếu edge logs |
| Phân đoạn cần xem | Region, kênh, loại giao dịch với cardinality có kiểm soát |
| Cửa sổ | 30 ngày trượt |
| Thiếu dữ liệu | Đánh dấu incomplete; alert telemetry riêng |
| Owner | Team checkout và chủ sở hữu sản phẩm |

Nhóm sản phẩm, phát triển và vận hành nên thống nhất định nghĩa này. Nếu thay đổi danh sách eligible hoặc logic good/bad trong kỳ đo, phải ghi nhận mốc thay đổi để tránh so sánh sai.

## 4. Chọn SLO và cửa sổ đánh giá

SLO cần dựa trên kỳ vọng khách hàng, mức độ quan trọng của hành trình, số liệu lịch sử và chi phí nâng độ tin cậy. Không sao chép một ngưỡng "bốn số chín" cho mọi API. Một API ít quan trọng có thể có mục tiêu thấp hơn dịch vụ thanh toán, còn một hệ thống ít traffic có thể thiếu mẫu để diễn giải SLO ngắn hạn.

| Hành trình | SLI | SLO minh họa | Cửa sổ |
|---|---|---:|---|
| Đăng nhập | Tỷ lệ đăng nhập hợp lệ thành công | 99,95% | 30 ngày trượt |
| Đặt hàng | Tỷ lệ đặt hàng hợp lệ thành công | 99,9% | 30 ngày trượt |
| Đặt hàng | Tỷ lệ thao tác thành công trong 800 ms | 99% | 30 ngày trượt |
| Tải hóa đơn | Tỷ lệ tải đúng tệp trong ngưỡng thời gian | 99,5% | 30 ngày trượt |
| Job xử lý sự kiện | Tỷ lệ hoàn tất trước deadline | 99% | 7 ngày trượt |

**Tất cả con số trên là giả định phục vụ học tập.** SLO ứng dụng không suy ra trực tiếp từ SLA nhà cung cấp ECS, ACK, RDS hay OSS. Một request có thể đi qua nhiều phụ thuộc và có logic retry, fallback hoặc quorum riêng.

**Rolling window** (ví dụ 30 ngày gần nhất) phù hợp giám sát liên tục. **Calendar window** (một tháng lịch) tiện cho báo cáo/hợp đồng nhưng có thể đột ngột reset mẫu số vào đầu kỳ. Cửa sổ 7 ngày nhạy với thay đổi ngắn hạn hơn 30 ngày.

### 4.1. Tổng hợp theo region

Nếu region A có 100.000 request với SLI 99,99% và region B có 1.000 request với SLI 98%, lấy trung bình hai tỷ lệ bằng nhau sẽ cho 98,995%, **sai** đối với toàn bộ lưu lượng. Phải cộng số event:

\[
\mathrm{SLI_{global}}=
\frac{\sum_r \mathrm{Good}_r}{\sum_r \mathrm{Eligible}_r}
\]

Đồng thời duy trì biểu đồ riêng cho region B để nhóm ít traffic không bị mức tổng che khuất. Với từng nhóm khách hàng/plan/channel quan trọng cũng vậy.

## 5. Error budget: số lỗi còn được phép

### 5.1. Request-based error budget

Với SLO thành công \(S\) và \(N\) eligible attempts:

\[
\mathrm{AllowedBad} = N(1-S)
\]

Ví dụ SLO **99,9%** và **2.000.000** thao tác trong 30 ngày:

\[
2.000.000\times0{,}001=2.000
\]

Ngân sách là **2.000 bad events**. Nếu đã xảy ra 1.300 bad events, đã dùng **65% ngân sách**; còn 700 events nếu giả định mẫu số không thay đổi.

Với rolling 30 ngày, mẫu số và tổng lỗi thay đổi liên tục khi ngày cũ ra khỏi cửa sổ và request mới vào. Dự báo budget theo traffic dự kiến không phải số chính thức; để báo cáo, dùng eligible attempts quan sát được.

### 5.2. Time-based error budget

Với SLI tỷ lệ thời gian hoạt động và cửa sổ 30 ngày = 43.200 phút, SLO 99,9% cho phép:

\[
43.200\times0{,}001=43{,}2\text{ phút}
\]

Đó là **43,2 phút không đạt điều kiện** theo mô hình time-based. Không quy đổi trực tiếp 2.000 request lỗi thành 43,2 phút downtime: nếu traffic biến động, số người bị ảnh hưởng khác nhau rất lớn.

### 5.3. Burn rate

Burn rate cho biết tốc độ phát sinh lỗi so với mức lỗi SLO cho phép:

\[
\mathrm{BurnRate}=
\frac{\mathrm{ObservedErrorRatio}}{1-\mathrm{SLO}}
\]

Với SLO 99,9%, tỷ lệ lỗi mục tiêu là 0,1%.

| Tỷ lệ lỗi quan sát | Burn rate | Diễn giải |
|---:|---:|---|
| 0,05% | 0,5× | Chậm hơn mức ngân sách |
| 0,10% | 1× | Đúng mức ngân sách |
| 0,60% | 6× | Tiêu hao nhanh |
| 1,00% | 10× | Nhanh gấp mười lần mục tiêu |
| 1,44% | 14,4× | Tác động mạnh nếu lưu lượng đáng kể |
| 5,00% | 50× | Nguy cấp khi traffic đủ lớn |

Burn rate cho phép cảnh báo **trước khi** SLO tổng 30 ngày đã thất bại. Với request-based SLO, phần ngân sách bị đốt trong một giờ còn phụ thuộc lưu lượng thực tế của giờ đó; phép tính theo thời gian chỉ gần đúng khi traffic tương đối ổn định.

## 6. Instrumentation trong Java/Spring Boot

### 6.1. Metrics ở hai tầng

HTTP metrics có sẵn từ Spring Boot Actuator giúp đo requests, status, latency. Nhưng để biết người dùng đặt hàng thành công thật sự, nên có **metric nghiệp vụ** riêng. Ví dụ hai chuỗi counter:

~~~text
checkout_sli_attempts_total{result="good"}
checkout_sli_attempts_total{result="bad"}
~~~

Không dùng userId, orderId, sessionId, traceId, correlationId, raw exception hay raw URL làm label, vì số tổ hợp nhãn có thể tăng không kiểm soát và khiến hệ thống Prometheus tốn bộ nhớ, thời gian và chi phí.

### 6.2. Dependency và cấu hình

Ví dụ Java 17, Spring Boot 3.x, Maven sử dụng dependency management của Spring Boot:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
</dependencies>
~~~

Cấu hình application.yml mẫu:

~~~yaml
spring:
  application:
    name: checkout-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 300ms,500ms,800ms,1s,3s
~~~

Thử từ môi trường được phép:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Chỉ cho scraper/collector nội bộ truy cập /actuator/prometheus; không mở endpoint metrics công khai trên Internet. Tên series, labels, path và bucket thực tế phụ thuộc version/configuration; kiểm tra output trước khi viết truy vấn.

### 6.3. Counter nghiệp vụ

~~~java
package com.example.checkout;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public final class CheckoutSliRecorder {

    private final Counter good;
    private final Counter bad;

    public CheckoutSliRecorder(MeterRegistry registry) {
        this.good = Counter.builder("checkout.sli.attempts")
                .description("Eligible checkout attempts by result")
                .tag("result", "good")
                .register(registry);

        this.bad = Counter.builder("checkout.sli.attempts")
                .description("Eligible checkout attempts by result")
                .tag("result", "bad")
                .register(registry);
    }

    public void recordSuccessfulAttempt() {
        good.increment();
    }

    public void recordFailedAttempt() {
        bad.increment();
    }
}
~~~

Counter thường được Prometheus exporter đặt tên **checkout_sli_attempts_total**; xác nhận từ endpoint scrape. Chỉ ghi một lần mỗi **eligible operation** khi biết kết quả cuối cùng. Đừng đếm validation error do client nếu đặc tả đã loại. Cẩn trọng khi transaction rollback, retry, task async hoặc client timeout: gọi counter trước DB commit có thể tạo "good" sai; chỉ dựa vào request ở app có thể bỏ sót edge failure. Với nghiệp vụ yêu cầu đối soát chính xác, lưu event bền vững và đối chiếu với metric.

Pseudocode cho vị trí ghi:

~~~text
nhận thao tác từ client
kiểm tra quyền và dữ liệu
nếu validation error do client: trả lỗi; không tăng eligible counter
chạy nghiệp vụ với idempotency key
khi đã biết kết quả cuối cùng:
    thành công: recordSuccessfulAttempt() một lần
    lỗi hệ thống hoặc timeout: recordFailedAttempt() một lần
trả kết quả theo API contract
~~~

Đây là mô hình logic, chưa phải một giao dịch Java đầy đủ.

### 6.4. Histogram cho latency

Nếu metric http_server_requests_seconds_bucket tồn tại và đã có bucket **0.8** giây, tỷ lệ HTTP requests dưới 800 ms cho route minh họa:

~~~promql
sum(rate(http_server_requests_seconds_bucket{
  uri="/api/checkout",le="0.8"}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    uri="/api/checkout"}[5m])),
  0.000001
)
~~~

Ví dụ **chưa lọc kết quả nghiệp vụ**. Để định nghĩa "thành công và đủ nhanh", phải lọc/gắn kết quả phù hợp trong tử số hoặc thiết kế business histogram/counter, tránh tính một request lỗi nhanh là good. Nếu route template được gắn label khác **uri**, hoặc bucket **0.8** không được xuất, cần điều chỉnh.

## 7. PromQL cho SLI, budget và burn rate

Giả sử metric nghiệp vụ có hai giá trị result cố định **good/bad**. Trước khi triển khai trên Managed Service for Prometheus, kiểm tra xem dữ liệu từ mỗi Pod đang được scrape, có label thêm nào từ collector, và có trùng nguồn hay không.

### 7.1. Error ratio 5 phút

~~~promql
sum(rate(checkout_sli_attempts_total{result="bad"}[5m]))
/
clamp_min(
  sum(rate(checkout_sli_attempts_total[5m])),
  0.000001
)
~~~

Đây là một tỷ lệ từ 0 đến 1 khi có đủ dữ liệu. rate() phù hợp counter bị reset. **Không có traffic hoặc không có dữ liệu** cần được xem là trạng thái riêng; clamp_min tránh chia cho 0 nhưng không có nghĩa 0 request là thành công.

### 7.2. SLI 30 ngày trượt

~~~promql
1 -
(
  sum(increase(checkout_sli_attempts_total{result="bad"}[30d]))
  /
  clamp_min(
    sum(increase(checkout_sli_attempts_total[30d])),
    1
  )
)
~~~

Truy vấn yêu cầu hệ thống lưu trữ đủ 30 ngày dữ liệu. Counter không phải sổ cái giao dịch: increase() có nội suy dựa vào samples, nên với ít request, mất scrape hoặc đứt chuỗi, kết quả có thể không chính xác tuyệt đối từng event. Khi cần báo cáo tài chính hoặc kiểm toán, đối soát với business events/DB.

### 7.3. Error budget còn lại

Với SLO 99,9%:

~~~promql
(
  sum(increase(checkout_sli_attempts_total[30d])) * 0.001
)
-
sum(increase(checkout_sli_attempts_total{result="bad"}[30d]))
~~~

Kết quả âm nghĩa là đã vượt ngân sách theo dữ liệu quan sát. Hiển thị kèm tổng eligible, số bad, completeness và traffic để không gây hiểu lầm.

### 7.4. Burn rate trong 1 giờ

~~~promql
(
  sum(rate(checkout_sli_attempts_total{result="bad"}[1h]))
  /
  clamp_min(
    sum(rate(checkout_sli_attempts_total[1h])),
    0.000001
  )
) / 0.001
~~~

Số **0.001** là mức lỗi mục tiêu của SLO 99,9%. Nếu SLO đổi thì mẫu số burn rate phải đổi theo.

## 8. Thiết kế alert có ý nghĩa với người dùng

### 8.1. Vì sao threshold đơn lẻ dễ sai?

- CPU cao có thể chỉ là hệ thống đang sử dụng tài nguyên hiệu quả, trong khi SLI vẫn ổn.
- Một request lỗi trên 10 request tạo tỷ lệ 10% nhưng mẫu quá nhỏ để page theo tỷ lệ.
- 0,8% lỗi kéo dài hàng giờ có thể tiêu hao budget đáng kể, dù nằm dưới một rule thô "error rate > 1%".
- Một lỗi ở ALB có thể không xuất hiện trong HTTP counters của Spring Boot.
- Service không còn nhận traffic có thể cho ra dashboard trống; không được coi đó là thành công 100%.

Alert SLO nên dựa trên **burn rate, hai cửa sổ, lượng traffic, mức quan trọng của hành trình và chính sách no-data**. Các infrastructure alerts hỗ trợ chẩn đoán và xử lý nguy cơ, nhưng paging chính nên phản ánh tác động.

### 8.2. Cảnh báo multi-window, multi-burn-rate

**Cửa sổ dài** giúp tránh spike ngắn. **Cửa sổ ngắn** xác nhận lỗi vẫn đang xảy ra. Một chính sách tham khảo cho SLO 99,9% / 30 ngày:

| Mức | Cửa sổ dài | Cửa sổ ngắn | Burn rate ở cả hai | Phản ứng |
|---|---:|---:|---:|---|
| Page nhanh | 1 giờ | 5 phút | 14,4× | Đánh thức on-call khi đủ tác động |
| Page chậm | 6 giờ | 30 phút | 6× | Điều tra suy giảm kéo dài |
| Ticket | 1 ngày | 2 giờ | 3× | Xử lý theo ưu tiên trong giờ làm |

Ngưỡng lỗi tương ứng:

~~~text
SLO 99,9% → error budget ratio = 1 - 0,999 = 0,001
14,4 × 0,001 = 0,0144 = 1,44% error
 6,0 × 0,001 = 0,0060 = 0,60% error
 3,0 × 0,001 = 0,0030 = 0,30% error
~~~

Trong mô hình time-based hoặc khi request rate tương đối đều, burn 14,4× trong 1 giờ tương ứng xấp xỉ **2% budget 30 ngày**; burn 6× trong 6 giờ tương ứng xấp xỉ **5% budget**. Với request-based SLO có tải biến động, lượng bad events tuyệt đối mới phản ánh chính xác phần budget đã tiêu thụ.

Nếu SLO là 99,95%, error budget ratio = 0,0005; cùng burn 14,4× có threshold lỗi 0,72%. Không dùng lại mức 1,44% từ SLO khác.

### 8.3. Minimum traffic và low-traffic SLO

Giới hạn một số lượng eligible tối thiểu giúp tránh page chỉ vì một lỗi hiếm, nhưng có thể bỏ lỡ lỗi nghiêm trọng ở API ít traffic. Với low-traffic service, cân nhắc:

- Synthetic user journey có kiểm soát, không tạo đơn hay giao dịch thực.
- Số lượng bad events tuyệt đối và loại lỗi.
- Cửa sổ quan sát dài hơn và đánh giá theo cohort.
- Cảnh báo **traffic bất thường giảm về 0** khi dự kiến có lưu lượng.
- No-data/scrape alerts độc lập với tỷ lệ lỗi.

Không có một ngưỡng minimum traffic phù hợp mọi dịch vụ. Nên kiểm tra bằng incident lịch sử và dữ liệu thật trước khi áp dụng.

## 9. Ví dụ PrometheusRule trên ACK

Mẫu dưới đây chỉ hoạt động khi môi trường ACK đã có **Prometheus Operator/CRD PrometheusRule** và được cấu hình xử lý rule. Nếu bạn dùng giao diện rules/alerts của **Alibaba Cloud Managed Service for Prometheus**, hãy dùng cùng logic PromQL trong cơ chế cấu hình của dịch vụ; không mặc định mọi cluster đều tự đọc manifest sau.

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-slo
  namespace: monitoring
spec:
  groups:
    - name: checkout-slo-recording
      rules:
        - record: checkout:sli_error_ratio:5m
          expr: |
            sum(rate(checkout_sli_attempts_total{result="bad"}[5m]))
            /
            clamp_min(sum(rate(checkout_sli_attempts_total[5m])), 0.000001)
        - record: checkout:sli_error_ratio:1h
          expr: |
            sum(rate(checkout_sli_attempts_total{result="bad"}[1h]))
            /
            clamp_min(sum(rate(checkout_sli_attempts_total[1h])), 0.000001)
        - record: checkout:sli_error_ratio:30m
          expr: |
            sum(rate(checkout_sli_attempts_total{result="bad"}[30m]))
            /
            clamp_min(sum(rate(checkout_sli_attempts_total[30m])), 0.000001)
        - record: checkout:sli_error_ratio:6h
          expr: |
            sum(rate(checkout_sli_attempts_total{result="bad"}[6h]))
            /
            clamp_min(sum(rate(checkout_sli_attempts_total[6h])), 0.000001)

    - name: checkout-slo-alerts
      rules:
        - alert: CheckoutSloFastBurn
          expr: |
            (checkout:sli_error_ratio:1h > 0.0144)
            and
            (checkout:sli_error_ratio:5m > 0.0144)
            and
            (sum(increase(checkout_sli_attempts_total[1h])) > 100)
          for: 2m
          labels:
            severity: critical
            service: checkout-api
          annotations:
            summary: "Checkout đang tiêu hao nhanh error budget"
            description: "Burn rate >14.4x trong 1h và 5m; xác minh tác động người dùng."
            runbook_url: "https://runbooks.example.com/checkout-slo"

        - alert: CheckoutSloSlowBurn
          expr: |
            (checkout:sli_error_ratio:6h > 0.006)
            and
            (checkout:sli_error_ratio:30m > 0.006)
            and
            (sum(increase(checkout_sli_attempts_total[6h])) > 300)
          for: 5m
          labels:
            severity: warning
            service: checkout-api
          annotations:
            summary: "Checkout suy giảm chất lượng kéo dài"
            description: "Burn rate >6x trong 6h và 30m."
            runbook_url: "https://runbooks.example.com/checkout-slo"
~~~

**Giới hạn của manifest mẫu:**

1. URL runbook là placeholder, phải thay bằng trang nội bộ có thực.
2. Đảm bảo các recording rules được đánh giá trước alert rules và có khoảng quan sát đủ dài.
3. Mẫu tính trên một phạm vi service tổng; nếu nhiều region hoặc tier, ghi recording rules và alerts theo nhãn tương ứng để tránh che khuất.
4. Ngưỡng 100/300 attempts minh họa chính sách minimum traffic; cần hiệu chỉnh để tránh bỏ sót tác động có ý nghĩa ở hệ thống ít request.
5. Các Prometheus alerts cần route qua Alertmanager hoặc cơ chế thông báo được nền tảng hỗ trợ; trạng thái **firing** không tự đảm bảo người trực đã nhận thông báo.
6. Tạo alert riêng cho scrape failure, mất collector, absence of traffic và ingestion delay. Nếu không có metrics, biểu thức SLO có thể **không trả kết quả**, không tự phát cảnh báo.
7. Nếu chạy nhiều replica HA của Prometheus hoặc nhiều pipeline scrape, xác minh metric không bị đếm trùng.

### 9.1. Ma trận kiểm thử cảnh báo

| Kịch bản | Kỳ vọng |
|---|---|
| Spike lỗi 30 giây rồi hết | Không page chỉ dựa vào một spike |
| Error ratio 2% liên tục, traffic cao | Fast-burn có thể firing |
| Error ratio 0,8% kéo dài nhiều giờ | Slow-burn có thể firing |
| 1 lỗi trong 10 request | Không page tùy chính sách low traffic; vẫn điều tra nếu lỗi nghiêm trọng |
| App không được scrape | No-data/telemetry alert, không coi là 0% lỗi |
| Traffic về 0 bất thường | Alert về traffic hoặc synthetic journey |
| Hệ thống đã phục hồi | Alert resolved sau khi cửa sổ ngắn/dài trở lại bình thường |

Không tạo lỗi thực trên môi trường khách hàng. Kiểm thử bằng staging, dữ liệu giả lập có kiểm soát hoặc công cụ unit test rules của Prometheus.

## 10. Dashboard theo người dùng và error budget

Một dashboard SLO nên giúp người trực trả lời trong vài phút: **cái gì hỏng, bao nhiêu người bị ảnh hưởng, kéo dài bao lâu, còn đang hỏng không?**

| Thành phần | Dữ liệu | Ý nghĩa |
|---|---|---|
| SLI 30d | % thành công + mục tiêu | Đạt/chưa đạt SLO |
| Error budget | Allowed, consumed, remaining | Dư địa thay đổi/rủi ro |
| Error ratio | 5m, 1h, 6h | Tình hình ngắn và dài |
| Burn rate | 5m, 1h, 30m, 6h | Mức ưu tiên xử lý |
| Traffic | Eligible attempts/s, tổng event | Quy mô tác động, mất traffic |
| Bad count | Số request lỗi theo loại | Tác động tuyệt đối |
| Latency | P95/P99 và % dưới ngưỡng | Trải nghiệm chậm |
| Region/channel | Split theo nhóm quan trọng | Tìm nhóm bị che khuất |
| Data freshness | Scrape, ingestion lag, gaps | Độ tin cậy của số đo |
| Change markers | Rollout/config/failover | Đối chiếu sự kiện thay đổi |

Không hiển thị “healthy 100%” nếu không có mẫu số. Ba trạng thái cần tách: **Healthy**, **No Traffic**, **No Data**.

**Báo cáo SLO theo kỳ** nên ghi định nghĩa, total eligible, good/bad, SLI thực đo, error budget còn lại, incident timeline, phân đoạn bị ảnh hưởng, phần dữ liệu thiếu và hành động phòng ngừa có owner.

## 11. Dùng các dịch vụ Alibaba Cloud để điều tra

| Thành phần | Tín hiệu chính | Vai trò |
|---|---|---|
| Managed Service for Prometheus | Metrics, PromQL, rules | Tính SLI, budget, burn rate, alert |
| ARMS Application Monitoring | Service latency, errors, distributed traces | Xác định điểm gây chậm/lỗi |
| Simple Log Service (SLS) | Logs ứng dụng, ALB/Ingress theo cấu hình | Tìm mã lỗi và request cụ thể |
| CloudMonitor | ECS, RDS, network và cloud resource metrics | Chẩn đoán phụ thuộc/tài nguyên |
| ACK/Kubernetes | Pod events, restarts, readiness, throttling | Điều tra lỗi rollout và container |
| ALB/Ingress | Status, routing, target health, latency tại edge | Phát hiện lỗi trước ứng dụng |

Tính năng cụ thể phụ thuộc quyền, region, phiên bản agent/collector và cấu hình từng dịch vụ. Không giả định mọi loại metric/log/trace đều có sẵn mà không cần bật thu thập.

Ví dụ alert **CheckoutSloFastBurn** firing:

1. **Xác nhận SLI:** lấy số bad/eligible, traffic và vùng/kênh bị ảnh hưởng. Đảm bảo không phải lỗi dữ liệu.
2. **Đối chiếu edge:** so tỷ lệ lỗi ALB với business SLI; nếu ALB có 5xx nhưng app không có request, xem network/Ingress/target health.
3. **Xem thời điểm deploy:** kiểm tra revision ACK, thay đổi cấu hình, feature flags.
4. **Mở trace ARMS:** xác định span bị chậm giữa checkout-api, inventory-api, RDS.
5. **Truy tìm SLS logs:** dùng correlationId/traceId/errorCode thay vì in toàn bộ dữ liệu đơn hàng.
6. **Kiểm tra CloudMonitor/ACK:** CPU throttling, OOMKilled, pool connection, sự cố phụ thuộc.
7. **Giảm tác động:** rollback, failover, throttle, tắt tính năng mới hoặc fallback theo runbook.
8. **Đo phục hồi:** quan sát error ratio 5m/1h, lưu lượng, latency và bad count; ghi lại ngân sách lỗi bị tiêu hao.

~~~mermaid
flowchart TD
  A["SLO burn-rate alert"] --> B{"Có đủ dữ liệu và traffic?"}
  B -- "Không" --> N["Điều tra mất telemetry hoặc traffic"]
  B -- "Có" --> C["Xác nhận bad events và tác động"]
  C --> D{"Edge hay ứng dụng?"}
  D -- "Edge" --> E["ALB/Ingress/network/target health"]
  D -- "Ứng dụng" --> F["ARMS traces + SLS logs + RDS/ACK metrics"]
  E --> G["Khắc phục theo bằng chứng"]
  F --> G
  G --> H["Đo lại SLI và burn rate"]
  H --> I["Ghi incident, budget, bài học"]
~~~

## 12. Những sai lệch đo lường thường gặp

### 12.1. Request bị retry

Một thao tác người dùng có thể dẫn tới nhiều HTTP attempts. Nếu đo từng request trong khi SLO định nghĩa một user operation, tỷ lệ lỗi sẽ bị lệch. Cần idempotency key, cách xác định kết quả cuối cùng và mô tả rõ ranh giới đo.

### 12.2. HTTP 200 nhưng hành trình thất bại

Ví dụ response HTTP 200 chứa:

~~~json
{
  "success": false,
  "errorCode": "INVENTORY_UNAVAILABLE",
  "message": "Không thể hoàn tất đơn hàng"
}
~~~

SLI nghiệp vụ phải tính bad nếu người dùng không thể hoàn tất đơn. Chỉ nhìn HTTP 2xx sẽ báo sai. Đồng thời cân nhắc sửa API contract để status code phản ánh kết quả khi phù hợp.

### 12.3. Lưu lượng thấp

Nếu API chỉ có vài request mỗi ngày, SLO 99,9%/30d có tính biến động thống kê rất lớn. Bổ sung synthetic checks, số lỗi tuyệt đối, thời hạn xử lý hoặc cửa sổ dài hơn. Đừng dùng nhiều chữ số thập phân tạo cảm giác chính xác giả.

### 12.4. Edge lỗi nhưng application metrics im lặng

ALB/DNS/TLS/Ingress có thể làm request không đến checkout-api. App counter khi đó không đo lỗi. Cần đối chiếu edge telemetry hoặc test từ phía client, và định nghĩa SLO theo ranh giới mong muốn.

### 12.5. Tác vụ nền báo 202 quá sớm

Một API nhận job không nên coi HTTP 202 là thành công cuối cùng nếu người dùng yêu cầu kết quả sau đó. Đo cohort job hoàn tất trước deadline, kèm cơ chế phát hiện job treo hoặc hết hạn.

### 12.6. Dữ liệu thiếu và counter reset

Nếu Prometheus không scrape hoặc retention thiếu, queries có thể trả thiếu/không có kết quả. rate/increase có thể xử lý reset nhưng không bù cho toàn bộ khoảng mất telemetry. Cần alert riêng, báo cáo completeness và đối soát business events.

### 12.7. Region nhỏ bị che

SLI gộp có thể đạt mục tiêu trong khi một region ít traffic gặp sự cố nặng. Duy trì phân đoạn quan trọng; khi tổng hợp toàn hệ thống, cộng events trước rồi mới chia, không lấy trung bình tỷ lệ không trọng số.

### 12.8. Sự cố từ phụ thuộc chung

RDS, OSS hoặc queue có thể ảnh hưởng nhiều API. Gộp/deduplicate cảnh báo để tránh alert storm, nhưng vẫn hiển thị các hành trình người dùng bị tác động. Không vì có hạ tầng báo lỗi mà xóa mọi signal ở product layer.

## 13. Runbook và chính sách phản ứng

Một alert tốt phải có hành động rõ ràng. Runbook nên chứa:

1. Tên SLO, ý nghĩa đối với người dùng và định nghĩa eligible/good/bad.
2. Link dashboard, công thức burn rate, truy vấn traffic và lỗi.
3. Các nhóm region/tier/channel quan trọng cần kiểm tra.
4. Cách tìm edge logs, ARMS traces, SLS logs và ACK/RDS metrics.
5. Quyền và cách rollback/failover/giảm tải đã được phê duyệt trong quy trình vận hành.
6. Điều kiện xác nhận phục hồi, cập nhật incident và ghi budget sau sự cố.
7. Owner, người thay thế, kênh thông báo và lịch review rule.

Error budget không phải lệnh tự động ngừng mọi release. Khi budget gần cạn hoặc burn rate đang cao, đội có thể tăng kiểm thử, hạn chế rollout rủi ro, ưu tiên khắc phục và hoãn tính năng ít cấp thiết. Chính sách này cần được thống nhất theo giá trị sản phẩm, mức rủi ro và yêu cầu hợp đồng.

**Quản trị dữ liệu:** logs/traces phục vụ điều tra có thể chứa thông tin khách hàng. Không đưa API Key, token, số thẻ, email hay request body vào alert. Không đưa userId/orderId vào metric label. Dùng RAM permissions, retention và region phù hợp khi thu thập về Alibaba Cloud.

## 14. Bài thực hành: SLO checkout trên ACK

**Giả định:** có Spring Boot checkout-api chạy trên ACK và inventory-api giả lập. Môi trường có quyền cấu hình Managed Service for Prometheus hoặc hệ thống Prometheus tương thích; ARMS/SLS/CloudMonitor có thể dùng để phân tích. Không cần phát sinh giao dịch thật.

**Bước 1 — Đặc tả:** viết bảng eligible/good/bad cho checkout success và checkout latency. Quy định rõ validation error, HTTP 429, client retry và HTTP 200 mang business error.

**Bước 2 — Instrument:** thêm Micrometer Actuator và CheckoutSliRecorder. Test ba loại thao tác trên staging: success, bad do lỗi phụ thuộc, invalid input. Kiểm tra counter chỉ tăng với eligible.

**Bước 3 — Bảng kiểm toán:** chạy 100 eligible attempts gồm 96 good và 4 bad; thêm 20 validation rejects bị loại. Kỳ vọng tỷ lệ lỗi 4/100 = **4%**, không phải 4/120.

**Bước 4 — Budget:** giả định SLO 99,9%/30d và 500.000 eligible operations. Allowed bad = 500; nếu đã có 375 bad events thì đã dùng 75% ngân sách, còn 125 với mẫu số giả định không đổi.

**Bước 5 — Burn rate:** nếu lỗi quan sát ở cửa sổ 5 phút là 0,8%, burn = 0,8% / 0,1% = **8×**. Giải thích vì sao burn 8× trong vài phút không có nghĩa tự động trượt cả SLO 30 ngày.

**Bước 6 — Rules:** cấu hình 5m/1h/30m/6h recording rules và fast/slow burn alerts. Kiểm tra bằng spike ngắn, lỗi kéo dài, no traffic, no data.

**Bước 7 — Alibaba Cloud:** gửi request qua ALB/Ingress, dùng ARMS trace và SLS logs khoanh vùng inventory timeout, đối chiếu ACK events và CloudMonitor. Đảm bảo data source ghi đầy đủ và các trường nhạy cảm được lọc.

**Bước 8 — Nghiệm thu:** xây dashboard SLI, budget, burn rate và traffic; runbook một trang; kiểm tra alert đến đúng người; báo cáo dữ liệu thiếu và thời gian phản ứng; ghi lại thay đổi quy tắc theo phiên bản.

Các tiêu chí đạt:

- Phân biệt được **user operation** với HTTP request và kết quả nghiệp vụ với status code.
- Công thức SLI, budget, burn rate đúng; không trộn time-based với request-based.
- PromQL hoạt động với metric thật và không có label cardinality cao.
- Alert có hai cửa sổ, minimum traffic được giải thích và no-data rule riêng.
- Truy vết được một yêu cầu lỗi từ SLI tới nguồn nguyên nhân.
- Dashboard cho biết tác động lên người dùng, không chỉ tình trạng hạ tầng.

## 15. Câu hỏi tự kiểm tra

1. Vì sao Pod Ready hoặc CPU thấp không chứng minh người dùng đặt hàng thành công?
2. Nếu 1.000.000 eligible operations có SLO 99,95%, error budget là bao nhiêu bad events?
3. Với SLO 99,9%, tỷ lệ lỗi 0,6% tương đương burn rate bao nhiêu?
4. Vì sao lấy trung bình không trọng số giữa hai region có traffic khác nhau sẽ cho SLI toàn hệ thống sai?
5. Trong trường hợp HTTP 200 nhưng body báo thất bại, SLI nghiệp vụ nên làm gì?
6. Khi client retry ba lần cho một đơn, cần định nghĩa sự kiện eligible như thế nào để tránh đếm trùng?
7. Vì sao fast-burn alert cần cả cửa sổ dài và ngắn?
8. Điều gì xảy ra với app SLI khi ALB làm rơi toàn bộ request trước khi chúng tới Spring Boot?
9. Một dịch vụ ít traffic cần điều chỉnh chiến lược cảnh báo ra sao?
10. Khi metric ngừng scrape, vì sao không được coi đó là 0 lỗi?
11. Vì sao không thể quy 2.000 request lỗi thành chính xác 43,2 phút downtime?
12. Khi error budget còn 0, nên dùng thêm yếu tố nào để quyết định về rollout và ưu tiên sửa lỗi?

## Tài liệu tham khảo

- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): cách xác định SLI, SLO và error budget.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): burn rate và cảnh báo nhiều cửa sổ.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_quantile, clamp_min.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): quy tắc cảnh báo.
- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer và Prometheus.
- [Alibaba Cloud Managed Service for Prometheus](https://www.alibabacloud.com/help/en/prometheus/): thu thập và cảnh báo metrics.
- [Alibaba Cloud ARMS](https://www.alibabacloud.com/help/en/arms/): ứng dụng, tracing và observability.
- [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): logs và điều tra sự cố.
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cms/): monitoring tài nguyên Alibaba Cloud.
- [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/): quan sát hạ tầng, giới hạn của metrics tài nguyên.
