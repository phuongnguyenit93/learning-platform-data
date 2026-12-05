# Phân biệt cơ chế kéo dữ liệu với cơ chế đẩy dữ liệu

Spring Boot Actuator giúp ứng dụng bộc lộ thông tin vận hành, còn Micrometer ghi nhận và chuyển metrics tới các hệ thống giám sát. Tuy nhiên, dữ liệu không tự xuất hiện trên dashboard chỉ vì đã có một `MeterRegistry`: cần xác định ai chủ động thu thập, dữ liệu đi qua đâu và cơ chế xuất có hoạt động hay không.

Hai mô hình phổ biến là **pull**, trong đó hệ thống thu thập định kỳ kéo dữ liệu từ ứng dụng, và **push**, trong đó ứng dụng hoặc thành phần trung gian chủ động gửi dữ liệu đi. Sự khác nhau này ảnh hưởng cấu hình mạng, xác thực, vòng đời instance, khả năng quan sát lỗi và chi phí vận hành.

## 1. Phân biệt đo lường với vận chuyển dữ liệu

Trước khi chọn pull hoặc push, cần tách các bước:

```text
Sự kiện trong ứng dụng
        |
        v
Instrumentation ghi vào meter
        |
        v
Registry duy trì / tổng hợp trạng thái đo
        |
        v
Cơ chế xuất dữ liệu
        |
        v
Hệ thống thu thập và backend lưu trữ
        |
        v
Truy vấn, dashboard, cảnh báo
```

Counter vẫn tăng khi sự kiện xảy ra; timer vẫn đo theo ranh giới bắt đầu và kết thúc tác vụ. Pull hoặc push chủ yếu mô tả cách trạng thái đo được chuyển sang thành phần tiếp theo, không định nghĩa thời lượng request.

Ví dụ, request kéo dài 80 ms có thể được timer ghi ngay khi hoàn tất, dù hệ thống scrape mỗi 15 giây hoặc ứng dụng publish mỗi 30 giây. Những khoảng xuất dữ liệu không làm request bị đo thành 15 hay 30 giây.

`/actuator/metrics` là endpoint hữu ích để khám phá và đọc meter trong ứng dụng. Nó không phải giao thức xuất phổ quát cho mọi backend và không thay thế việc cấu hình registry cùng đường vận chuyển thích hợp.

## 2. Cơ chế pull: bên thu thập chủ động hỏi

Trong mô hình pull, ứng dụng cung cấp một điểm đọc metrics. Hệ thống thu thập định kỳ gọi điểm đó và lưu những sample nhận được.

Ví dụ phổ biến:

```text
Ứng dụng Spring Boot
  Micrometer Prometheus registry
  /actuator/prometheus
             ^
             |
       HTTP scrape định kỳ
             |
         Prometheus
             |
             v
      lưu trữ / truy vấn / cảnh báo
```

Prometheus biết danh sách target từ cấu hình hoặc service discovery. Nó quyết định lúc nào scrape, timeout và những label target nào được bổ sung. Ứng dụng không cần tự chạy một vòng lặp gửi HTTP tới Prometheus để phục vụ mô hình này.

### Đặc điểm quan trọng

- Kết nối thu thập được khởi tạo từ Prometheus hoặc collector về phía ứng dụng.
- Ứng dụng cần một endpoint mà bên thu thập có thể truy cập theo chính sách mạng.
- Bên thu thập có thể quan sát lần gọi thành công, timeout, lỗi xác thực hoặc dữ liệu không hợp lệ.
- Danh tính target và service discovery là một phần quan trọng của thiết kế.
- Mỗi lần scrape đọc một snapshot; nó không tự tạo bản ghi riêng cho từng request đã xảy ra.

Pull không đồng nghĩa endpoint phải công khai trên Internet. Trong vận hành, endpoint có thể chỉ truy cập được trong mạng nội bộ, qua một collector gần ứng dụng hoặc qua đường mạng đã kiểm soát.

## 3. Cơ chế push: bên xuất chủ động gửi

Trong mô hình push, ứng dụng hoặc agent/collector chủ động gửi dữ liệu tới nơi nhận. Registry thường có lịch publish, hoặc một pipeline riêng chịu trách nhiệm gom và gửi dữ liệu.

Một luồng minh họa:

```text
Ứng dụng Spring Boot
  Micrometer registry có cơ chế push
             |
             | gửi định kỳ
             v
        Collector / API nhận metrics
             |
             v
       Backend lưu trữ và truy vấn
```

Ví dụ khác:

```text
Ứng dụng -> agent cục bộ -> collector trung tâm -> backend
```

Ứng dụng không nhất thiết phải cung cấp một endpoint metrics để backend gọi trực tiếp. Tuy nhiên, kết nối outbound, địa chỉ đích, credentials và hợp đồng dữ liệu phải được cấu hình đúng.

### Đặc điểm quan trọng

- Bên xuất chủ động khởi tạo việc gửi.
- Lịch publish thường nằm ở registry, agent hoặc collector.
- Dữ liệu có thể được gửi theo lô hoặc theo những khoảng tổng hợp.
- Lỗi gửi có thể cần được quan sát qua log, metric nội bộ của exporter hoặc collector và tình trạng nhận dữ liệu ở backend.
- Cơ chế retry, queue, drop và shutdown phụ thuộc implementation; không được giả định luôn có bộ đệm bền vững.

Push không tự có nghĩa là thời gian thực, không mất dữ liệu hoặc có xác nhận lưu bền từng sự kiện. Những đặc tính đó phải được xác định ở từng chặng của pipeline.

## 4. Bảng so sánh theo góc nhìn vận hành

| Khía cạnh | Pull | Push |
|---|---|---|
| Ai chủ động truyền ở chặng đang xét? | Bên thu thập gọi điểm đọc của ứng dụng. | Bên xuất gửi tới nơi nhận. |
| Kết nối mạng điển hình | Collector cần truy cập ứng dụng. | Ứng dụng hoặc agent cần truy cập receiver. |
| Lịch thu thập hoặc xuất | Scrape interval của collector. | Publish interval hoặc lịch của exporter. |
| Nhận biết target không phản hồi | Bên scrape có thể ghi nhận trực tiếp lần thất bại. | Cần heartbeat, độ mới dữ liệu hoặc giám sát exporter/receiver. |
| Discovery của instance | Collector cần tìm được target. | Bên xuất cần biết nơi nhận và gắn danh tính phù hợp. |
| Xác thực phổ biến | Collector cung cấp credentials khi đọc endpoint. | Exporter cung cấp credentials khi ghi tới receiver. |
| Ứng dụng ngắn hạn | Có thể kết thúc trước lần scrape. | Có thể gửi trước khi kết thúc nếu pipeline hỗ trợ đúng. |
| Thành phần gặp lỗi | Endpoint hoặc đường scrape có thể không phản hồi. | Exporter, receiver hoặc đường gửi có thể lỗi. |
| Bảo đảm lưu trữ | Không tự có bảo đảm lưu bền phần chưa scrape. | Không tự có bảo đảm lưu bền phần chưa gửi hoặc chưa xác nhận. |

Đây là các hướng suy nghĩ, không phải quy tắc chọn một mô hình cho mọi hệ thống. Một kiến trúc có thể dùng cả hai ở những chặng khác nhau.

## 5. Ví dụ pull với Spring Boot Actuator và Prometheus

### 5.1. Dependency

Ứng dụng sử dụng dependency management của Spring Boot có thể thêm:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Dùng bộ phiên bản tương thích do Spring Boot quản lý thay vì tự ghép một phiên bản Micrometer bất kỳ. Chỉ có Actuator chưa đồng nghĩa đã có Prometheus registry.

### 5.2. Expose endpoint cần dùng

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${DEPLOY_ENV:local}
```

Cấu hình này minh họa việc đưa endpoint Prometheus vào danh sách expose. Truy cập thực tế còn phụ thuộc port, base path, network policy, Spring Security và các lớp proxy của môi trường.

Nếu có cấu hình management port hoặc base path riêng, đường target của Prometheus phải phản ánh đúng cấu hình đó. Expose endpoint không đồng nghĩa cấp quyền đọc cho mọi nguồn.

### 5.3. Cấu hình bên Prometheus

```yaml
scrape_configs:
  - job_name: orders-api
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-a.internal:8080
          - orders-b.internal:8080
```

Trong ví dụ:

- Prometheus khởi tạo hai đường scrape tới hai instance.
- Ứng dụng không phải biết địa chỉ Prometheus để phục vụ endpoint.
- Mỗi target có danh tính riêng, giúp xử lý counter reset và chẩn đoán từng replica.

Cấu hình static chỉ để minh họa. Trong môi trường instance thường xuyên thay đổi, cần cơ chế discovery tương ứng. Tránh đặt một load balancer phân phối ngẫu nhiên giữa nhiều tiến trình làm target duy nhất cho các counter của cả dịch vụ, vì mỗi scrape có thể đọc một trạng thái khác dưới cùng danh tính target.

### 5.4. Xác nhận đường đi dữ liệu

Kiểm tra theo từng chặng:

1. Ứng dụng có registry phù hợp và endpoint trả dữ liệu metrics theo định dạng được chấp nhận.
2. Từ vị trí của Prometheus, DNS, port, TLS và quyền truy cập đều đúng.
3. Target xuất hiện trong discovery hoặc cấu hình scrape.
4. Lần scrape thành công, số sample và thời gian scrape ở mức dự kiến.
5. Series có đúng tên, label và đơn vị trên backend.
6. Truy vấn hoặc dashboard chọn đúng target và phạm vi service.

Đọc endpoint thành công trên máy của lập trình viên chưa chứng minh Prometheus có thể truy cập từ mạng của nó.

## 6. Ví dụ push qua Micrometer OTLP registry

Một phương án push là dùng Micrometer OTLP registry để gửi metrics tới receiver hỗ trợ OTLP. Với ứng dụng Spring Boot có dependency management phù hợp, dependency registry có thể là:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-otlp</artifactId>
</dependency>
```

Actuator vẫn cung cấp tích hợp metrics của ứng dụng. Registry OTLP quyết định đường xuất metrics, không phải việc expose `/actuator/prometheus`.

Ví dụ thuộc tính cho dòng Spring Boot hỗ trợ namespace cấu hình này:

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${DEPLOY_ENV:local}
  otlp:
    metrics:
      export:
        enabled: true
        url: http://otel-collector.internal:4318/v1/metrics
        step: 30s
```

Ví dụ giả định receiver cho phép OTLP metrics qua HTTP tại URL đã nêu. Cổng hoặc địa chỉ receiver phải khớp cấu hình triển khai thực tế; một endpoint chỉ nhận gRPC không tự trở thành endpoint HTTP chỉ vì đổi tên host.

Đây là cấu hình minh họa, chưa bao gồm TLS, xác thực, giới hạn payload hoặc toàn bộ cấu hình collector. Trước khi áp dụng, đối chiếu thuộc tính của phiên bản Spring Boot và Micrometer đang dùng; không sao chép namespace từ một dòng phiên bản khác mà không xác nhận.

Những điểm cần phân biệt:

- Không expose Prometheus vẫn có thể push metrics nếu registry push đang hoạt động.
- Expose health không tự xác nhận collector đã nhận dữ liệu.
- `step: 30s` điều chỉnh nhịp xuất hoặc tổng hợp theo cơ chế registry, không làm mỗi request được đo thành 30 giây.
- Registry metrics không tự cấu hình việc xuất trace hay log; chúng có pipeline và cấu hình riêng.
- Collector nhận được request chưa đủ chứng minh backend cuối cùng đã lưu thành công; cần quan sát các chặng tiếp theo.

Một ứng dụng có thể dùng nhiều registry, nhưng chỉ nên bật những đường xuất có mục đích rõ ràng. Việc giữ đồng thời hai pipeline sau một lần chuyển đổi có thể làm tăng chi phí hoặc đếm trùng ở nơi dữ liệu hội tụ.

## 7. Pull hay push là đặc điểm của từng chặng

Một lỗi diễn giải phổ biến là gọi cả kiến trúc chỉ bằng một từ trong khi luồng dữ liệu có nhiều chặng.

Ví dụ:

```text
Spring Boot <-- scrape -- Collector -- OTLP push --> Backend
```

- Chặng ứng dụng tới collector vận hành theo pull: collector chủ động đọc endpoint.
- Chặng collector tới backend vận hành theo push: collector gửi dữ liệu đi.

Ví dụ khác:

```text
Spring Boot <-- scrape -- Prometheus -- remote write --> Backend từ xa
```

Prometheus remote write là cơ chế gửi dữ liệu đã thu thập tới hệ thống tiếp theo. Nó không biến việc đọc `/actuator/prometheus` từ ứng dụng thành push.

Tương tự, một agent chạy cùng máy với ứng dụng có thể kéo dữ liệu cục bộ rồi đẩy ra ngoài. Điều này có thể đáp ứng yêu cầu chỉ cho phép kết nối outbound từ môi trường triển khai, trong khi mã ứng dụng vẫn dùng registry xuất endpoint dạng pull.

Khi đánh giá mạng và bảo mật, hãy vẽ rõ từng mũi tên, ai khởi tạo kết nối và ai giữ credentials. Một nhãn chung cho toàn hệ thống thường không đủ để cấu hình đúng.

## 8. Không nhầm hướng truyền với ngữ nghĩa số liệu

Pull và push không tự quyết định counter là cumulative hay delta.

- **Cumulative:** giá trị mô tả lượng tích lũy từ một mốc bắt đầu.
- **Delta:** giá trị mô tả phần thay đổi trong một khoảng báo cáo.
- **Step aggregation:** registry tổ chức dữ liệu theo những khoảng tổng hợp; các thành phần có thể có cách biểu diễn riêng.

Prometheus thường làm việc với counter tích lũy được scrape định kỳ. Một số registry push xuất dữ liệu theo step hoặc temporality khác. Tuy nhiên, vẫn có pipeline push mang dữ liệu cumulative.

Vì vậy, không áp dụng máy móc công thức `rate()` trên mọi số nhận qua push. Cần xem hợp đồng của kiểu dữ liệu và backend. Một rate đã được tính sẵn không cần được tính rate thêm lần nữa; một delta đã đại diện cho khoảng báo cáo không có cùng nghĩa với counter tích lũy.

Histogram, percentile và max cũng có khác biệt giữa các registry. Chọn push không tự làm percentile cục bộ gộp được giữa nhiều instance, và chọn pull không tự bảo đảm histogram có bucket phù hợp với SLO.

## 9. Mất kết nối: dữ liệu nào có thể còn, dữ liệu nào có thể mất?

### 9.1. Khi một lần pull thất bại

Nếu tiến trình vẫn chạy và giữ counter tích lũy, lần scrape sau có thể nhìn thấy tổng mới bao gồm sự kiện từ khoảng bị gián đoạn. Tuy nhiên, backend không khôi phục được mọi mốc thời gian chi tiết đã bỏ lỡ.

Ví dụ:

```text
Scrape A: counter = 100
Scrape B: thất bại
Scrape C: counter = 150
```

Backend có thể nhận biết mức tăng tổng giữa các sample còn có, nhưng không biết chính xác 50 sự kiện phân bố ra sao trong khoảng mất dữ liệu chỉ từ counter này.

Một gauge tăng rồi giảm hoàn toàn trong khoảng mất scrape có thể không để lại dấu vết. Một max theo cửa sổ cũng có thể hết hiệu lực trước lần thu thập thành công kế tiếp.

Nếu ứng dụng restart trước khi dữ liệu được scrape, phần trạng thái chỉ tồn tại trong bộ nhớ cũ có thể mất.

### 9.2. Khi một lần push thất bại

Kết quả phụ thuộc registry và pipeline:

- Có thể có retry có giới hạn.
- Có thể dữ liệu được giữ trong queue hoặc bộ đệm tạm.
- Có thể một khoảng tổng hợp bị bỏ qua.
- Dữ liệu cumulative ở lần gửi sau có thể vẫn giữ một phần tổng lượng sự kiện.
- Khi đầy queue, exporter có thể drop hoặc áp dụng cơ chế hạn chế khác.

Không giả định ứng dụng sẽ chặn request nghiệp vụ cho đến khi metrics được lưu, cũng không giả định mọi registry đều có queue trên đĩa. Các tính chất này phải được xác nhận từ implementation và cấu hình.

Collector có queue bền vững cũng chỉ bảo vệ dữ liệu đã tới collector theo điều kiện của nó. Nó không thể cứu trạng thái chưa từng rời khỏi ứng dụng đã crash.

### 9.3. Metrics không thay thế sổ cái nghiệp vụ

Dù dùng pull hay push, không dùng một counter quan sát để đối soát chính xác số giao dịch tài chính hoặc chứng minh từng sự kiện đã được xử lý. Các phép đo có thể bị reset, mất trước thu thập, ngoại suy theo cửa sổ hoặc chịu ảnh hưởng của lỗi pipeline.

Dữ liệu nghiệp vụ cần được quản lý bằng cơ chế lưu trữ và bảo đảm phù hợp. Metrics phục vụ theo dõi xu hướng, tình trạng, tỷ lệ và phân phối vận hành.

## 10. Vòng đời ứng dụng và bài toán tác vụ ngắn hạn

### 10.1. Dịch vụ sống lâu

Dịch vụ HTTP chạy lâu với discovery ổn định thường phù hợp với scrape. Bên thu thập có thể quan sát từng instance, xử lý lịch thu thập tập trung và phát hiện target không phản hồi.

Push cũng có thể dùng cho dịch vụ sống lâu nếu hạ tầng, backend hoặc chính sách mạng phù hợp. Không chọn chỉ vì một mô hình có vẻ hiện đại hơn; hãy xem mạng, vận hành và hợp đồng metrics.

### 10.2. Tác vụ kết thúc trước lần scrape

Một batch job chạy trong hai giây có thể hoàn tất giữa hai lần scrape cách nhau 15 giây. Nếu không có target để đọc sau khi nó kết thúc, Prometheus có thể không thu thập được metrics của lần chạy.

Những phương án cần cân nhắc gồm:

- Cơ chế xuất phù hợp vòng đời job và có xử lý khi shutdown.
- Một collector hoặc thành phần nhận dữ liệu tồn tại lâu hơn job.
- Dữ liệu trạng thái job được phát ra từ thành phần điều phối có vòng đời phù hợp.
- Pushgateway trong những tình huống batch phù hợp với mô hình đó.

Không giả định gọi push ngay trước `exit` luôn đủ. Lời gọi có thể bất đồng bộ, chưa flush hoặc thất bại. Cần xác nhận hành vi đóng registry, deadline shutdown và quyền gửi dữ liệu trong môi trường chạy job.

### 10.3. Pushgateway không phải thay thế mặc định cho scrape

Với Pushgateway, job gửi metrics vào gateway, rồi Prometheus scrape gateway:

```text
Batch job -- push --> Pushgateway <-- scrape -- Prometheus
```

Như vậy có cả hai cơ chế ở hai chặng. Gateway giữ nhóm dữ liệu theo vòng đời riêng và không tự biết rằng job đã không còn tồn tại theo cách discovery biết một target biến mất. Cần chính sách quản lý grouping key, cập nhật và xóa dữ liệu cũ.

Không đẩy metrics của mọi request hoặc mọi pod ngắn hạn vào gateway theo một khóa mới không bao giờ được dọn. Điều đó có thể tạo dữ liệu cũ tồn tại kéo dài, cardinality cao và cảnh báo khó diễn giải. Lựa chọn gateway phải đi cùng một thiết kế vòng đời rõ ràng.

## 11. Quan sát chính pipeline xuất metrics

Một dashboard không có dữ liệu có thể do ứng dụng không có lưu lượng hoặc do đường xuất đã hỏng. Phải có cách phân biệt hai tình huống này.

### Với pull

Theo dõi các thông tin như:

- Target có xuất hiện trong discovery không.
- Scrape có thành công không.
- Thời gian scrape và số sample có thay đổi bất thường không.
- Endpoint trả HTTP status và nội dung gì khi lỗi.
- Các label cuối cùng có còn khớp bộ lọc dashboard không.

`up` của Prometheus nói về lần scrape, không phải xác nhận readiness hoặc mọi dependency nghiệp vụ đều khỏe.

### Với push

Theo dõi những thông tin mà exporter và collector cung cấp:

- Thời điểm hoặc độ mới của lần nhận thành công gần nhất.
- Lỗi gửi, lỗi xác thực hoặc payload bị từ chối.
- Retry, queue, drop và mức sử dụng bộ đệm nếu có.
- Receiver đã nhận nhưng exporter tiếp theo có gửi được không.
- Backend có thực sự lưu series với label mong muốn không.

Không có lỗi trong log của ứng dụng chưa chắc đồng nghĩa dữ liệu đã đến backend cuối cùng. Ngược lại, một lỗi gửi ngắn hạn chưa chắc làm mất toàn bộ counter nếu pipeline có cơ chế giữ trạng thái phù hợp.

Việc metrics backend gặp sự cố cũng không tự có nghĩa ứng dụng nghiệp vụ phải bị loại khỏi readiness. Chính sách health cần phản ánh khả năng phục vụ và tránh biến sự cố hệ thống quan sát thành nguyên nhân gây gián đoạn rộng hơn.

## 12. Mạng, xác thực và thông tin nhạy cảm

### Pull

Bên thu thập cần được phép truy cập endpoint. Cần xác định:

- Port và đường dẫn quản trị nào được mở.
- Nguồn mạng nào được phép đọc.
- Cách xác thực và TLS nếu áp dụng.
- Cơ chế discovery có đưa nhầm target vào danh sách không.

### Push

Bên xuất cần được phép gửi tới receiver. Cần xác định:

- Địa chỉ receiver và các giới hạn egress.
- Quyền ghi vào đúng tenant hoặc project.
- Cách cấp, lưu và xoay credentials.
- Giới hạn tốc độ, kích thước payload và phản ứng khi bị từ chối.

Ở cả hai mô hình, tránh đưa secret, token, email, dữ liệu người dùng hoặc URL chứa dữ liệu riêng tư vào label. Metrics có thể được nhiều người xem và có thời hạn lưu trữ dài. Kiểm soát nguồn dữ liệu quan trọng như kiểm soát đường truyền.

Không hard-code credentials trong mã nguồn hoặc ví dụ cấu hình dùng chung. Dùng cơ chế secret của môi trường triển khai và cấp quyền tối thiểu cho bên đọc hoặc bên ghi phù hợp.

## 13. Chọn cơ chế theo điều kiện triển khai

| Điều kiện | Hướng cân nhắc |
|---|---|
| Có Prometheus và discovery cho các service sống lâu | Pull trực tiếp hoặc qua collector thường là lựa chọn tự nhiên. |
| Ứng dụng không cho phép inbound từ vùng trung tâm | Agent hoặc collector gần ứng dụng, hoặc registry push nếu phù hợp. |
| Backend yêu cầu một API ingest cụ thể | Registry hoặc collector hỗ trợ API đó. |
| Batch job sống rất ngắn | Thiết kế xuất và lưu trạng thái theo vòng đời job; không chỉ dựa vào scrape định kỳ. |
| Cần quản lý credentials tập trung | Collector có thể giúp tách credentials backend khỏi từng ứng dụng, tùy kiến trúc. |
| Cần nhìn rõ từng target không phản hồi | Pull có tín hiệu scrape trực tiếp; push cần cơ chế độ mới dữ liệu tương ứng. |
| Pipeline có nhiều backend | Đánh giá routing qua collector hoặc nhiều registry, kiểm soát chi phí và trùng dữ liệu. |

Ngoài bảng, cần xác định khả năng vận hành: đội nào sở hữu collector, ai xử lý queue đầy, ai cập nhật discovery, và ai chịu trách nhiệm khi dữ liệu biến mất. Một kiến trúc chỉ tốt khi có đường chẩn đoán rõ ràng.

## 14. Chuyển từ một cơ chế sang cơ chế khác

Khi chuyển đường xuất, không chỉ đổi dependency hoặc URL. Hãy xác nhận các hợp đồng sau:

1. **Tên metric:** registry có thể chuẩn hóa tên và hậu tố khác nhau.
2. **Đơn vị:** timer hoặc gauge phải được dashboard diễn giải đúng.
3. **Label:** service, instance, môi trường và cluster còn đầy đủ không.
4. **Ngữ nghĩa thời gian:** cumulative, delta, step và các cửa sổ phân phối có thay đổi không.
5. **Histogram:** bucket, quantile và khả năng tổng hợp có tương thích với truy vấn mới không.
6. **Vòng đời:** shutdown, restart và target biến mất được xử lý thế nào.
7. **Giám sát pipeline:** có thể phân biệt không có lưu lượng với không có dữ liệu không.

Có thể chạy song song trong một giai đoạn chuyển đổi có giới hạn để đối chiếu. Nếu hai đường hội tụ về cùng backend, phải ngăn đếm trùng hoặc tách rõ nguồn. Sau khi xác nhận đường mới, loại bỏ đường không còn cần theo kế hoạch vận hành.

Không so sánh hai dashboard ở các cửa sổ hoặc phép tổng hợp khác nhau rồi kết luận exporter sai. Đối chiếu cùng tập phép đo, phạm vi, đơn vị và thời gian.

## 15. Tự kiểm tra cách hiểu

**Có `/actuator/prometheus` và đọc được bằng trình duyệt thì metrics đã đến Prometheus chưa?**

Chưa chắc. Còn cần cấu hình target, đường mạng, quyền truy cập và một lần scrape thành công từ vị trí của Prometheus.

**Không expose Prometheus thì ứng dụng không thể xuất metrics ra ngoài đúng không?**

Không. Registry push có thể gửi metrics tới receiver mà không cần endpoint Prometheus. Đường xuất và endpoint chẩn đoán là các cấu hình khác nhau.

**Prometheus scrape ứng dụng rồi remote write tới backend khác. Ứng dụng đang dùng pull hay push?**

Chặng ứng dụng tới Prometheus là pull. Chặng Prometheus tới backend là push. Cần nói rõ chặng đang xét.

**Push có bảo đảm không mất một metrics batch khi mạng lỗi không?**

Không tự có bảo đảm đó. Cần xem retry, queue, lưu bền, temporality và hành vi khi shutdown của pipeline cụ thể.

**Vì sao job ngắn hạn cần thiết kế riêng?**

Nó có thể kết thúc trước lần scrape hoặc trước khi một lần gửi bất đồng bộ hoàn tất. Cần nơi nhận, vòng đời dữ liệu và cơ chế hoàn tất xuất phù hợp.

**Đổi từ pull sang push có làm p95 cục bộ cộng được giữa các instance không?**

Không. Khả năng tổng hợp phụ thuộc cấu trúc dữ liệu phân phối, không phụ thuộc ai khởi tạo kết nối truyền dữ liệu.

Khi thiết kế xuất metrics cho Spring Boot Actuator, hãy xác định từng chặng truyền, danh tính dữ liệu và cách phát hiện lỗi của chặng đó. Pull và push đều có thể phục vụ một hệ thống quan sát tốt khi hợp đồng phép đo, vòng đời và trách nhiệm vận hành được làm rõ.