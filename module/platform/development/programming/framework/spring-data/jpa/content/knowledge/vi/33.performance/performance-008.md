# Cấu hình connection pool theo tải và thời gian giữ kết nối

Connection pool giới hạn số kết nối JDBC mà một tiến trình ứng dụng có thể sử dụng đồng thời. Trong Spring Data JPA, pool không chỉ phục vụ từng câu SQL: một transaction có thể mượn kết nối rồi giữ nó trong lúc xử lý nhiều truy vấn, chờ khóa hoặc thực hiện công việc khác. Vì vậy, chọn kích thước pool chỉ dựa trên số người dùng hay số thread HTTP thường dẫn tới cấu hình sai.

Bài học thuộc chương **Hiệu năng** của Spring Data JPA, gắn việc cấu hình pool với repository, ranh giới transaction, fetch dữ liệu và cách đo khi vận hành. Ví dụ dùng Spring Boot 3.x, Hibernate 6.x và HikariCP. Các số liệu tải trong bài là giả định để minh họa cách tính, không phải kết quả benchmark hay cấu hình chuẩn cho mọi hệ thống.

## 1. Pool giải quyết bài toán nào?

Tạo một kết nối vật lý đến database có chi phí thiết lập mạng, xác thực và khởi tạo session. Pool giữ các kết nối để tái sử dụng, đồng thời đặt một giới hạn đồng thời nhằm tránh đẩy vô hạn công việc xuống database.

```mermaid
flowchart LR
    R[Request và job] --> E[Giới hạn đồng thời của ứng dụng]
    E --> Q[Chờ mượn kết nối]
    Q --> P[HikariCP có kích thước hữu hạn]
    P --> T[Transaction và câu SQL]
    T --> D[Database có năng lực hữu hạn]
    T --> B[Hoàn tất và trả kết nối]
    B --> P
```

Khi dùng `spring-boot-starter-data-jpa` với auto-configuration thông thường, Spring Boot đưa HikariCP vào dependency và ưu tiên nó nếu có trên classpath. Các thiết lập riêng của pool nằm dưới `spring.datasource.hikari.*`. Nếu ứng dụng tự khai báo `DataSource`, dùng JNDI hoặc một pool khác, cần xác minh cấu hình thực tế thay vì giả định mọi thuộc tính Hikari đều có hiệu lực. [Spring Boot: SQL Databases](https://docs.spring.io/spring-boot/3.5/reference/data/sql.html)

Pool không làm database có thêm CPU, IOPS hay khả năng xử lý khóa. Một pool lớn hơn cho phép nhiều kết nối cùng hoạt động hơn, nhưng nếu database đã bão hòa, điều đó có thể làm thời gian phục vụ tăng và khiến mọi request chậm hơn. Hướng dẫn sizing của HikariCP nhấn mạnh việc kiểm soát mức đồng thời thay vì cấp một kết nối cho mỗi người dùng. [HikariCP: About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)

## 2. Phân biệt bốn khoảng thời gian

| Đại lượng | Đo từ đâu đến đâu? | Ý nghĩa khi tuning |
| --- | --- | --- |
| Thời gian request | Từ lúc ứng dụng nhận công việc đến lúc trả kết quả | Trải nghiệm đầu cuối, gồm cả thời gian ngoài database |
| Thời gian chờ pool | Từ lúc xin kết nối đến khi mượn được hoặc thất bại | Mức cạnh tranh kết nối và khả năng tạo/khôi phục kết nối |
| Thời gian giữ kết nối | Từ lúc mượn được đến khi trả lại pool | Thời gian một slot của pool bị chiếm |
| Thời gian SQL | Thời gian thực thi câu lệnh ở lớp được đo | Chỉ là một phần có thể có trong thời gian giữ kết nối |

Ví dụ một request có:

```text
Chờ pool                       12 ms
SELECT thứ nhất                10 ms
Xử lý Java trong transaction    15 ms
SELECT thứ hai                 20 ms
Chờ khóa rồi UPDATE             40 ms
Commit và trả kết nối            5 ms
Gọi dịch vụ khác ngoài DB        80 ms
```

Nếu hai SELECT và UPDATE dùng cùng một lần mượn, thời gian giữ kết nối xấp xỉ `10 + 15 + 20 + 40 + 5 = 90 ms`. Thời gian chờ pool `12 ms` không thuộc thời gian đã chiếm slot. Thời gian HTTP tổng thể còn có các phần khác, nên không dùng nó thay cho thời gian giữ kết nối.

Ngược lại, một SQL chạy rất nhanh không chứng minh kết nối được trả nhanh. Nếu transaction thực hiện SELECT rồi chờ một API ngoài trong 800 ms, kết nối đã mượn có thể tiếp tục bị giữ trong khoảng chờ đó.

### 2.1. Một transaction không luôn mượn ngay ở dòng đầu tiên

Thời điểm lấy và trả kết nối vật lý phụ thuộc transaction manager, chế độ xử lý connection của Hibernate, loại transaction và cấu hình driver/provider. Có thể có cơ chế lấy muộn; cũng có trường hợp cần kết nối sớm để chuẩn bị transaction. Không đồng nhất thời gian tồn tại một `EntityManager` với thời gian giữ một kết nối vật lý. [Hibernate ORM: Connection handling](https://docs.hibernate.org/orm/6.6/userguide/html_single/#transactions-connection-handling)

Do đó, số liệu pool về thời gian sử dụng kết nối là đầu vào trực tiếp hơn việc chỉ đo thời gian của phương thức `@Transactional`. Đo cả hai giúp tìm phần chênh lệch, nhưng không giả định chúng luôn bằng nhau.

### 2.2. Số câu SQL không phải số lượt mượn

Một request chạy sáu câu SQL trong cùng transaction có thể chỉ mượn một kết nối. Một request mở ba transaction tuần tự có thể mượn ba lượt. Một luồng dùng transaction lồng độc lập hoặc nhiều data source có thể đồng thời giữ nhiều kết nối.

Khi tính nhu cầu, phải dùng số **lượt mượn kết nối**, không nhân RPS với số SQL một cách máy móc. Đồng thời, nếu một lượt mượn chứa nhiều SQL, tổng thời gian của chúng và các khoảng chờ trong lượt đó vẫn ảnh hưởng trực tiếp đến pool.

## 3. Ước lượng bằng tải và thời gian giữ kết nối

Trong một khoảng hoạt động ổn định, có thể áp dụng quan hệ trung bình của Little:

```text
L = λ × W
```

Trong đó:

- `L`: số kết nối trung bình đang được mượn.
- `λ`: số lượt mượn hoàn tất mỗi giây trong chế độ ổn định.
- `W`: thời gian giữ kết nối trung bình, tính bằng giây.

Ví dụ `λ = 160 lượt/giây`, `W = 0,040 giây`, ta có:

```text
L = 160 × 0,040 = 6,4 kết nối đang được mượn trung bình
```

Đây là nhu cầu **trung bình**, không phải kết luận pool chỉ cần 7 connection là bảo đảm mọi request không chờ. Tải có burst, thời gian giữ có phân phối dài đuôi, job có thể chạy đồng thời và database có thể chậm hơn khi tăng mức đồng thời.

### 3.1. Đi từ RPS của ứng dụng đến lượt mượn

Giả sử một replica nhận 200 request/giây:

- 70% request truy cập database.
- Mỗi request có truy cập database dùng trung bình 1,2 lượt mượn.
- Mỗi lượt giữ kết nối trung bình 35 ms.

Khi đó:

```text
λ = 200 × 0,70 × 1,2 = 168 lượt mượn/giây
L = 168 × 0,035 = 5,88 kết nối
```

Có thể dùng một mức sử dụng trung bình mục tiêu để chọn ứng viên ban đầu. Chẳng hạn với giả định muốn để khoảng trống cho dao động và chọn `u = 0,75`:

```text
P_ứng_viên = ceil(L / u)
           = ceil(5,88 / 0,75)
           = 8
```

`u = 0,75` là giả định của ví dụ, không phải ngưỡng chuẩn hay bảo đảm về p99. Pool 8 chỉ là ứng viên cần kiểm tra dưới tải đại diện và đối chiếu ngân sách database.

### 3.2. Thời gian giữ tăng có thể phá vỡ toàn bộ giả định

Nếu cùng tải đó nhưng `W` tăng từ 35 ms lên 150 ms:

```text
L = 168 × 0,150 = 25,2 kết nối
```

Pool 8 sẽ xuất hiện hàng đợi đáng kể nếu tình trạng kéo dài. Tuy nhiên, tăng pool lên 26 hoặc 34 chưa chắc giải quyết được: nguyên nhân có thể là lock, truy vấn thiếu index hoặc một API ngoài được gọi trong transaction. Thêm đồng thời có thể làm `W` tăng tiếp.

Ngược lại, nếu rút `W` còn 20 ms bằng cách sửa N+1 và thu hẹp transaction:

```text
L = 168 × 0,020 = 3,36 kết nối
```

Năng lực phục vụ có thể cải thiện mà không cần cấp thêm connection.

### 3.3. Các điều không được suy ra từ công thức

Không thay `W` trung bình bằng p99 rồi gọi kết quả là nhu cầu trung bình theo Little. Percentile và trung bình có ý nghĩa khác nhau; p95/p99 vẫn rất cần để đánh giá đuôi chậm và khả năng chờ, nhưng không được trộn tùy ý vào công thức.

Nếu hệ thống đang quá tải, số lượt hoàn tất thấp hơn tải được gửi vào và hàng đợi tăng liên tục, phép tính từ throughput hoàn tất có thể che phần nhu cầu chưa được phục vụ. Hãy đo cả tải đưa vào, tải hoàn tất, số request lỗi và backlog.

Với nhiều nhóm công việc, có thể ước lượng tổng bằng:

```text
L_tổng = λ_web × W_web + λ_job × W_job + λ_khác × W_khác
```

Một job chỉ chạy vài lượt mỗi giây nhưng giữ connection nhiều giây vẫn có thể chiếm phần lớn pool. Trung bình toàn ứng dụng dễ che việc request tương tác bị job dài chặn.

## 4. Ngân sách phải tính trên toàn bộ triển khai

`maximumPoolSize` là giới hạn của một pool trong một tiến trình. Database nhìn thấy tổng của nhiều replica, nhiều service, batch job, công cụ quản trị và các kết nối khác.

Một ràng buộc đơn giản là:

```text
Σ (số_instance_cực_đại_i × pool_tối_đa_i)
+ kết_nối_của_job_và_công_cụ
+ phần_dự_phòng
≤ giới_hạn_kết_nối_được_phân_bổ
```

Ví dụ giả định:

| Khoản | Số kết nối |
| --- | ---: |
| Ngân sách tổng đã thống nhất của database | 180 |
| Dự phòng quản trị, vận hành | 20 |
| Các service khác | 60 |
| Còn lại cho service học trực tuyến | 100 |

Service học trực tuyến có thể đạt 8 replica; khi rolling deployment, tối đa có thêm 2 replica cũ/mới cùng tồn tại. Một pool dành cho job dùng tối đa 12 connection. Nếu chọn pool web là 8:

```text
10 replica × 8 + 12 cho job = 92
```

Con số nằm trong ngân sách 100 của service và còn 8 connection dự phòng trong phần phân bổ đó. Nếu chỉ tính 3 replica ở tải thường ngày, cấu hình có thể trông rất an toàn nhưng thất bại ngay khi autoscale hoặc rollout.

Giới hạn database chấp nhận kết nối và mức đồng thời SQL đạt hiệu năng tốt là hai thứ khác nhau. Ngân sách 180 không có nghĩa 180 truy vấn nặng chạy cùng lúc là tối ưu. Vẫn phải kiểm tra CPU, I/O, memory, lock và latency trên database khi các pool cùng hoạt động.

Read replica có ngân sách riêng; mỗi data source đi đến đích nào phải được tính cho đúng đích đó. Nếu có proxy hoặc tầng pooling ở phía database, số connection từ ứng dụng đến proxy và số backend connection từ proxy đến database cũng cần được phân biệt. Không cộng hoặc bỏ qua các tầng dựa trên tên gọi chung là connection.

## 5. Cấu hình HikariCP theo ý nghĩa từng tham số

Các thuộc tính HikariCP trong ví dụ dùng đơn vị millisecond đối với những giá trị thời gian dạng số. Đừng nhầm `1000` với 1000 giây, và đừng giả định mọi pool khác có cùng tên thuộc tính hay cùng đơn vị.

| Thuộc tính Spring Boot | Vai trò |
| --- | --- |
| `maximum-pool-size` | Giới hạn tổng connection trong pool, gồm đang mượn và nhàn rỗi |
| `minimum-idle` | Mức connection nhàn rỗi mà pool cố duy trì trong giới hạn tổng |
| `connection-timeout` | Thời gian bên gọi chờ mượn connection trước khi thất bại |
| `validation-timeout` | Giới hạn thời gian kiểm tra connection còn hợp lệ; phải nhỏ hơn `connection-timeout` |
| `idle-timeout` | Chính sách thu hồi connection nhàn rỗi dư khi `minimum-idle` nhỏ hơn pool tối đa |
| `max-lifetime` | Chính sách tuổi thọ connection để thay thế theo vòng đời pool |
| `keepalive-time` | Chu kỳ kiểm tra giữ sống connection nhàn rỗi, nhỏ hơn `max-lifetime` |
| `leak-detection-threshold` | Ngưỡng ghi log khi một connection bị giữ lâu, phục vụ chẩn đoán |

Đây là các chức năng được HikariCP mô tả trong tài liệu cấu hình. Chúng phục vụ các mục đích khác nhau; đổi một timeout không thay thế việc chọn đúng kích thước pool. [HikariCP: Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby)

### 5.1. Cấu hình khởi đầu cho tình huống minh họa

Giả sử đã kiểm tra:

- Pool web 8 phù hợp với phép ước lượng tải và giới hạn toàn triển khai ở trên.
- Hạ tầng áp đặt tuổi kết nối 30 phút; chính sách kết nối nhàn rỗi đã được xác minh để chu kỳ giữ sống 2 phút phù hợp.
- Deadline xử lý request là 4 giây; chờ pool tối đa 1 giây là một phần ngân sách chờ đã được chấp nhận.

Một cấu hình ứng viên là:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: learning-jpa
      maximum-pool-size: 8
      minimum-idle: 8
      connection-timeout: 1000
      validation-timeout: 500
      max-lifetime: 1500000
      keepalive-time: 120000
  jpa:
    open-in-view: false
```

`1500000 ms` tương đương 25 phút, thấp hơn giới hạn 30 phút giả định. Các giá trị là cấu hình được chọn cho tình huống cụ thể, không phải tuyên bố về mặc định của mọi phiên bản HikariCP. Hãy kiểm tra phiên bản do Spring Boot quản lý và cấu hình có hiệu lực trong môi trường triển khai.

`open-in-view: false` giúp buộc tầng service lấy đủ dữ liệu cần thiết trước khi trả DTO, thay vì để lazy loading phát sinh bất ngờ trong quá trình tạo response. Việc tắt nó có thể làm lộ những đường truy cập lazy ngoài transaction; cần thiết kế fetch/projection tương ứng, không chỉ đổi cờ rồi bỏ qua lỗi.

### 5.2. Pool cố định và pool co giãn

Ví dụ đặt `minimum-idle` bằng `maximum-pool-size`, thể hiện lựa chọn duy trì pool theo kích thước cố định. HikariCP vẫn cần thời gian tạo hoặc thay thế connection; điều này không bảo đảm luôn có sẵn ngay 8 kết nối hợp lệ khi database không truy cập được.

Khi có tải, `idle` có thể về 0 dù `minimum-idle = 8`, vì các connection đang được mượn và tổng đã đạt giới hạn 8. `minimum-idle` không yêu cầu pool tạo thêm 8 connection nhàn rỗi ngoài số đang dùng.

Nếu có lý do muốn co về một mức thấp hơn khi ít tải, có thể thử một phương án khác:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 8
      minimum-idle: 2
      idle-timeout: 600000
```

Đây là phương án thay cho lựa chọn cố định, không phải phần cần chép chồng lên cấu hình trước mà không đánh giá. Nó có thể tiết kiệm connection nhàn rỗi nhưng cần kiểm tra độ trễ tạo thêm connection khi burst đến. Startup đồng loạt hoặc autoscale nhiều replica cũng có thể tạo một đợt kết nối mới lớn.

Trong pool cố định với minimum bằng maximum, đừng điều chỉnh `idle-timeout` rồi kỳ vọng nó sẽ thu pool về 0. Phải hiểu điều kiện mà chính sách này áp dụng.

### 5.3. Tuổi connection không phải giới hạn thời gian transaction

`max-lifetime` giúp thay connection cũ theo chính sách pool. Nó không phải bộ hẹn giờ cưỡng bức cắt một connection đang được ứng dụng sử dụng. Một transaction giữ connection quá lâu vẫn cần được chẩn đoán ở lớp transaction, query hoặc ứng dụng.

`keepalive-time` chủ yếu tác động tới connection đang nhàn rỗi. Nó không cứu một truy vấn bị kẹt, không thay query timeout và không thay các chính sách TCP/driver cần thiết khi mạng có sự cố. Cấu hình tuổi và giữ sống cần phù hợp với cả database lẫn tầng mạng, không suy ra chỉ từ một con số RPS.

Không tự thêm `connection-test-query: SELECT 1` cho mọi driver hiện đại. Với driver hỗ trợ kiểm tra hợp lệ qua JDBC, thường có thể dùng cơ chế chuẩn của driver theo hướng dẫn HikariCP. Mỗi câu kiểm tra bổ sung cũng có chi phí và phải được giải thích.

## 6. Đặt timeout theo ngân sách đầu cuối

Các timeout khác nhau không thay thế nhau:

| Timeout hoặc giới hạn | Phần việc liên quan |
| --- | --- |
| Hikari `connection-timeout` | Chờ lấy connection từ pool |
| Driver connect timeout | Thiết lập một kết nối vật lý mới |
| Driver socket/read timeout | Hoạt động mạng theo ngữ nghĩa của driver |
| Query/statement timeout | Thực thi câu lệnh theo cơ chế JPA/JDBC/database được dùng |
| Lock timeout | Chờ khóa ở database |
| Transaction timeout | Phạm vi giao dịch theo cơ chế transaction manager và tài nguyên hỗ trợ |
| Deadline request | Tổng thời gian nghiệp vụ được phép tồn tại từ góc nhìn bên gọi |

Ví dụ deadline 4 giây có thể được phân bổ sơ bộ:

```text
Chờ pool tối đa                 1,0 giây
Ngân sách thao tác database     2,0 giây
Xử lý và tạo response           0,5 giây
Khoảng dự phòng                 0,5 giây
```

Đây là ngân sách thiết kế, không phải bảo đảm rằng chỉ đặt một thuộc tính sẽ thực thi được toàn bộ giới hạn. Độ chính xác, việc hủy query và khả năng áp dụng timeout phụ thuộc driver, database và transaction manager. Cần thử các tình huống lỗi thật trong môi trường kiểm thử.

Tăng `connection-timeout` không tạo thêm năng lực xử lý. Nó thường chỉ cho phép request chờ lâu hơn. Nếu bên gọi đã bỏ cuộc sau 4 giây nhưng ứng dụng vẫn cho thread chờ pool 30 giây, hệ thống có thể tiếp tục tích lũy công việc không còn giá trị.

Ngược lại, timeout quá thấp so với dao động bình thường có thể làm tăng lỗi và retry. Retry tức thời không giới hạn lại đưa thêm tải vào pool đang bão hòa. Chỉ retry ở ranh giới thích hợp, có giới hạn và phù hợp tính lặp an toàn của nghiệp vụ; không lặp lại một transaction lỗi vô hạn trong cùng lần xử lý.

## 7. Đo đúng các tín hiệu của pool

Với Spring Boot Actuator và Micrometer được cấu hình, data source có các gauge `jdbc.connections.*`; HikariCP còn cung cấp các meter riêng với tiền tố `hikaricp`. Tên tag và meter cần được xác nhận trên phiên bản đang chạy. [Spring Boot: DataSource Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.supported.jdbc)

| Meter Hikari thường gặp | Cách đọc |
| --- | --- |
| `hikaricp.connections.active` | Số connection đang được mượn |
| `hikaricp.connections.idle` | Số connection sẵn có, chưa được mượn |
| `hikaricp.connections.pending` | Số thread đang chờ connection |
| `hikaricp.connections.max` | Giới hạn kích thước pool |
| `hikaricp.connections.acquire` | Timer thời gian lấy connection |
| `hikaricp.connections.usage` | Timer thời gian giữ connection |
| `hikaricp.connections.creation` | Timer thời gian tạo connection mới |
| `hikaricp.connections.timeout` | Counter những lần chờ connection bị timeout |

Các tên timer và gauge trên được HikariCP đăng ký với tag `pool`. Meter về usage đo thời gian sử dụng connection; nó không phải số đo riêng thời gian SQL. [HikariCP: MicrometerMetricsTracker](https://raw.githubusercontent.com/brettwooldridge/HikariCP/HikariCP-5.1.0/src/main/java/com/zaxxer/hikari/metrics/micrometer/MicrometerMetricsTracker.java)

### 7.1. Xem meter qua Actuator

Trong môi trường được kiểm soát, có thể expose endpoint cần thiết trên cổng quản trị đã được bảo vệ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics
```

Các request minh họa:

```http
GET /actuator/metrics
GET /actuator/metrics/hikaricp.connections.active?tag=pool:learning-jpa
GET /actuator/metrics/hikaricp.connections.pending?tag=pool:learning-jpa
GET /actuator/metrics/hikaricp.connections.usage?tag=pool:learning-jpa
GET /actuator/metrics/hikaricp.connections.acquire?tag=pool:learning-jpa
```

Cần kiểm tra danh sách `availableTags` nếu pool có tên khác. Khi có nhiều data source, không trộn meter của pool đọc, pool ghi và pool job thành một con số rồi dùng để chọn cấu hình cho từng pool.

### 7.2. Tính thời gian giữ trung bình trong một cửa sổ

Nếu timer báo tổng thời gian và tổng số lần đo, dùng chênh lệch giữa hai lần lấy số liệu:

```text
W_trung_bình = ΔTOTAL_TIME / ΔCOUNT
λ_hoàn_tất   = ΔCOUNT / Δthời_gian_quan_sát
```

Ví dụ trong 60 giây, usage timer tăng 10.080 lượt và tăng tổng cộng 352,8 giây sử dụng:

```text
λ = 10.080 / 60 = 168 lượt/giây
W = 352,8 / 10.080 = 0,035 giây = 35 ms
```

Đọc `baseUnit` của meter và chuẩn hóa đơn vị trước khi tính. Nếu tiến trình restart hoặc counter bị reset trong cửa sổ, phải xử lý lại chuỗi số liệu; không lấy một chênh lệch âm làm kết quả hợp lệ.

Khi tổng hợp nhiều replica, trung bình theo trọng số là `tổng thời gian / tổng số lượt`. Không lấy trung bình cộng các số trung bình của replica có lượng traffic rất khác nhau. Cũng không lấy trung bình các p99 rồi gọi đó là p99 toàn hệ thống; muốn tổng hợp phân phối cần cơ chế histogram và registry phù hợp.

### 7.3. Timer không thay thế việc quan sát connection đang mắc kẹt

Một lượt giữ chưa trả connection chưa có thời gian hoàn tất để đưa vào timer usage theo cách thông thường. Vì vậy, khi có connection bị giữ rất lâu, số trung bình của các lượt vừa hoàn tất vẫn có thể trông đẹp.

Cần ghép ít nhất các tín hiệu sau:

- Active, idle, pending và timeout của pool.
- Phân phối acquire/usage và tốc độ hoàn tất công việc.
- Thời gian transaction và câu SQL chậm.
- Hoạt động CPU, I/O, wait và lock ở database.
- Thread dump hoặc trace của ứng dụng khi có dấu hiệu giữ connection bất thường.

`active` của Hikari nghĩa là đang được ứng dụng mượn, không đồng nghĩa database đang chạy SQL bằng CPU. Một connection vẫn active ở pool trong khi backend database đang chờ thao tác tiếp theo từ ứng dụng.

## 8. Rút ngắn thời gian giữ trước khi tăng kích thước pool

Một đường đọc dữ liệu dễ giữ connection lâu là lấy entity, gọi HTTP rồi tạo response trong cùng transaction:

```java
@Transactional(readOnly = true)
public CoursePage view(Long id) {
    CourseSnapshot course = courses.findSnapshot(id).orElseThrow();
    CatalogDetails details = catalogClient.fetch(course.catalogKey());
    return new CoursePage(course, details);
}
```

Sau khi truy vấn đầu tiên đã mượn connection, lời gọi HTTP có thể kéo dài phần giữ tài nguyên của transaction. `readOnly = true` không có nghĩa connection được trả ngay sau mỗi SELECT, và không làm lời gọi HTTP ngừng thuộc phạm vi phương thức giao dịch.

Với một màn hình chỉ cần dữ liệu đã đọc và thông tin bổ sung từ catalog, có thể materialize DTO trong transaction ngắn, kết thúc nó rồi mới gọi HTTP. Giả sử entity `Course` đã ánh xạ ba thuộc tính `id`, `title`, `catalogKey`. Các record dùng trong ví dụ được đặt trong package `com.example.learning`, mỗi public record ở file tương ứng:

```java
package com.example.learning;

public record CourseSnapshot(Long id, String title, String catalogKey) {
}
```

```java
package com.example.learning;

public record CatalogDetails(String label) {
}
```

```java
package com.example.learning;

public record CoursePage(CourseSnapshot course, CatalogDetails details) {
}
```

Repository trả DTO trực tiếp thay vì để facade điều hướng các quan hệ lazy:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface CourseRepository extends JpaRepository<Course, Long> {
    @Query("""
        select new com.example.learning.CourseSnapshot(
            c.id, c.title, c.catalogKey
        )
        from Course c
        where c.id = :id
        """)
    Optional<CourseSnapshot> findSnapshot(@Param("id") Long id);
}
```

Các lớp sau nằm cùng package của DTO và entity; import framework được nêu để làm rõ ranh giới:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseSnapshotReader {
    private final CourseRepository courses;

    public CourseSnapshotReader(CourseRepository courses) {
        this.courses = courses;
    }

    @Transactional(readOnly = true)
    public CourseSnapshot load(Long id) {
        return courses.findSnapshot(id).orElseThrow();
    }
}
```

Client catalog là một bean có implementation gọi dịch vụ bên ngoài theo timeout riêng:

```java
public interface CatalogClient {
    CatalogDetails fetch(String catalogKey);
}
```

Facade đọc màn hình không chấp nhận một transaction đang bao ngoài:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CoursePageService {
    private final CourseSnapshotReader reader;
    private final CatalogClient catalogClient;

    public CoursePageService(CourseSnapshotReader reader,
                             CatalogClient catalogClient) {
        this.reader = reader;
        this.catalogClient = catalogClient;
    }

    @Transactional(propagation = Propagation.NEVER)
    public CoursePage view(Long id) {
        CourseSnapshot course = reader.load(id);
        CatalogDetails details = catalogClient.fetch(course.catalogKey());
        return new CoursePage(course, details);
    }
}
```

`NEVER` ở facade là lựa chọn tường minh của ví dụ: nếu ai đó gọi nó trong một transaction đang hoạt động qua proxy Spring, lời gọi bị từ chối. Reader là bean khác, nên nó có thể mở transaction đọc riêng khi được facade gọi, hoàn tất transaction rồi trả DTO trước khi HTTP bắt đầu.

Nếu chỉ bỏ annotation ở facade nhưng bên gọi đã có transaction ngoài, reader với propagation mặc định vẫn có thể tham gia transaction đó. Khi ấy phần HTTP vẫn nằm trong phạm vi transaction ngoài và mục tiêu rút ngắn thời gian giữ chưa đạt được. Tách thành hai phương thức gọi nội bộ cùng đối tượng cũng không tự tạo ranh giới proxy đúng.

Không cần áp dụng `NEVER` cho mọi service. Đây là hợp đồng của một đường đọc màn hình đã xác định. Với nghiệp vụ ghi cần tính nguyên tử giữa nhiều thao tác database, phải giữ ranh giới đúng theo nghiệp vụ. Việc tách một transaction để giảm thời gian giữ có thể thay đổi tính nhất quán; phải quyết định độ mới của snapshot và cách xác minh lại dữ liệu nếu có bước ghi sau đó.

Nếu SQL mất khoảng 20 ms còn catalog mất 800 ms, việc đưa HTTP ra ngoài có thể giảm đáng kể thời gian giữ connection của đường đọc. Tuy vậy, chỉ số xác nhận vẫn là usage timer và hành vi thực tế, không phải lấy hai con số minh họa này làm kết quả đã đo.

### 8.1. Những phần khác cần tìm trong thời gian giữ

- N+1 khiến một lượt mượn chứa nhiều round trip nối tiếp; sửa fetch plan hoặc projection theo dữ liệu thực sự cần.
- Chờ khóa do truy cập bản ghi nóng; thêm connection không giải quyết được xung đột trên cùng tài nguyên.
- Xử lý CPU dài hoặc sleep trong transaction sau khi đã truy cập database.
- Đọc stream từ repository rồi xử lý chậm; stream và transaction có thể giữ tài nguyên cho đến khi đóng hoặc hoàn tất.
- Trả response lớn hoặc xuất file theo client chậm trong khi transaction vẫn mở.
- Transaction batch quá lớn, flush/commit kéo dài hoặc giữ khóa lâu.

`flush()` đẩy thay đổi xuống database; `clear()` tách entity khỏi persistence context. Chúng không đồng nghĩa với commit và không phải cách thông thường để trả connection của transaction hiện tại. Không tự unwrap rồi đóng connection do JPA/transaction manager đang quản lý để làm số active giảm.

Khi dùng stream, phải đóng tài nguyên và giữ ranh giới đọc phù hợp; nếu cần xử lý lâu, cân nhắc đọc từng nhóm dữ liệu hữu hạn rồi kết thúc transaction giữa các nhóm. Cách đó cần đánh giá lại tính nhất quán và khả năng tiếp tục khi lỗi, đồng thời tránh tải toàn bộ dữ liệu vào heap chỉ để trả connection sớm.

### 8.2. `REQUIRES_NEW` có thể cần thêm connection

Giả sử 8 thread đều đã giữ connection của transaction ngoài trong pool 8. Mỗi thread tiếp tục gọi một thao tác `REQUIRES_NEW` cần connection khác. Tất cả có thể chờ dù mỗi transaction riêng lẻ không chạy SQL nặng.

Spring mô tả rằng transaction ngoài giữ tài nguyên trong khi transaction độc lập bên trong lấy tài nguyên riêng; điều này có thể gây cạn pool và chờ vòng ở mức cấp phát tài nguyên. [Spring Framework: Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)

Ưu tiên xem lại lý do cần transaction độc lập, mức đồng thời của luồng gọi và phạm vi giữ tài nguyên. Tăng pool có thể giúp một số tình huống tiến triển, nhưng không phải công thức tối ưu hiệu năng và không xử lý mọi dạng deadlock khóa ở database. Đừng mặc định một thread luôn tương ứng tối đa một connection.

## 9. Kiểm chứng bằng bài đo tải có thể so sánh

Một bài đo chỉ gọi một repository method vài lần trên H2 không đại diện cho hành vi của pool khi nhiều transaction cạnh tranh trên database vận hành. Mục tiêu là tìm vùng cấu hình đạt throughput và độ trễ yêu cầu mà không vượt ngân sách tài nguyên.

### 9.1. Chuẩn bị workload đại diện

Giữ cố định phiên bản ứng dụng, schema, index, kích thước dữ liệu và tài nguyên khi so sánh kích thước pool. Workload cần phản ánh:

- Tỷ lệ đọc/ghi, tỷ lệ request có truy cập database và số lượt mượn mỗi request.
- Các khóa học hoặc bản ghi được truy cập nhiều, thay vì phân phối đều một cách không thực tế.
- Query plan, số SQL mỗi nghiệp vụ, cache và kích thước trang thực tế.
- Job nền, batch và các service dùng chung database.
- Mô hình replica, rollout và khả năng mất một replica.

Warm up đến khi các chỉ số cần đo tương đối ổn định, rồi chạy đủ lâu để quan sát GC, vòng đời connection và các đợt tải liên quan. Không so một lần chạy cache lạnh với một lần chạy cache nóng rồi gán mọi chênh lệch cho pool.

### 9.2. Thay đổi từng ứng viên trong giới hạn đã tính

Với ví dụ cần trung bình 5,88 connection và ngân sách cho phép tối đa 8 mỗi replica, có thể thử các ứng viên 4, 6 và 8. Pool 4 có thể thiếu cho tải mục tiêu; pool 6 gần mức sử dụng trung bình rất cao; pool 8 có khoảng trống lớn hơn. Đó là giả thuyết cần kiểm chứng, không phải kết quả benchmark đã có.

Không đưa pool 12 lên toàn bộ triển khai nếu `10 × 12 + 12 = 132` đã vượt ngân sách 100 của service. Có thể nghiên cứu khả năng database trong môi trường được phân bổ riêng, nhưng kết quả không tự cấp quyền vượt giới hạn của môi trường triển khai thật.

Thu thập cùng lúc:

| Nhóm | Chỉ số cần đối chiếu |
| --- | --- |
| Kết quả nghiệp vụ | Throughput thành công, lỗi, p95/p99 theo endpoint |
| Pool | Active, pending, acquire/usage, timeout, creation |
| Transaction/query | Thời gian giữ, số SQL, query chậm, rollback, lock wait |
| Database | CPU, I/O, memory, số session, wait và giới hạn kết nối |
| Ứng dụng | CPU, heap/GC, thread/executor queue, request đang xử lý |

Nếu tăng pool làm acquire giảm nhưng SQL chậm hơn, p99 tăng và throughput không tăng, kết quả tổng thể không tốt hơn. Ngược lại, active thỉnh thoảng đạt maximum chưa đủ để kết luận cấu hình sai nếu hàng đợi ngắn và SLO vẫn đạt.

### 9.3. Thử cả tình huống xấu và khả năng hồi phục

Bên cạnh tải ổn định, thử burst, query/lock chậm, job bắt đầu cùng lúc, database tạm không tạo được connection mới và đợt autoscale/rolling deployment. Quan sát cả lúc lỗi lẫn lúc phục hồi: hàng đợi có rút xuống, kết nối có được tạo lại và retry có gây một đợt tải mới hay không.

Bộ phát tải cũng cần ghi nhận đầy đủ thời gian chờ. Nếu nó tự giảm tốc khi hệ thống chậm, RPS gửi vào có thể giảm mà báo cáo không thể hiện nhu cầu bị bỏ lỡ. Luôn đối chiếu tải yêu cầu với tải thực tế đã đưa vào và số công việc hoàn tất.

Sau khi chọn ứng viên, triển khai có kiểm soát và theo dõi cùng bộ chỉ số. Không tự động tăng pool vô hạn chỉ vì pending tăng; đây có thể là phản hồi dương làm database chậm hơn, thời gian giữ dài hơn rồi pending tiếp tục tăng.

## 10. Đọc triệu chứng trước khi sửa cấu hình

| Triệu chứng | Khả năng cần kiểm tra | Quyết định tiếp theo |
| --- | --- | --- |
| Active gần max, pending kéo dài, database còn dư năng lực | Pool có thể nhỏ hoặc một nhóm công việc chiếm phần lớn slot | Đo usage theo luồng, kiểm tra ngân sách rồi mới thử tăng |
| Active gần max, database CPU/I/O hoặc lock đã bão hòa | Nút thắt nằm ở khả năng phục vụ hoặc cạnh tranh dữ liệu | Sửa query/index/transaction, giới hạn tải; không chỉ thêm connection |
| Active cao nhưng database ít thực thi SQL | Ứng dụng giữ connection trong lúc làm việc khác | Trace transaction, outbound call, stream và thread đang giữ tài nguyên |
| Pending cao nhưng tổng connection chưa đạt max | Tạo/kiểm tra connection đang chậm hoặc thất bại | Kiểm tra mạng, driver, xác thực, giới hạn database và creation timer |
| Lỗi xuất hiện khi rollout hoặc autoscale | Tổng pool vượt ngân sách hoặc tạo kết nối đồng loạt | Tính cả replica chồng lấn, giới hạn surge và tốc độ khởi động |
| Timeout pool sau khi job chạy | Job và request tranh cùng tài nguyên | Giới hạn concurrency của job hoặc phân chia pool có ngân sách rõ |
| Sau nhiều phút mới hỏng kết nối | Chính sách tuổi/idle của mạng và database không khớp | Đối chiếu max lifetime, keepalive, driver và thiết lập mạng |
| p99 xấu dù thời gian giữ trung bình thấp | Burst, lượt giữ rất dài hoặc khóa dữ liệu nóng | Xem phân phối và trace, không chỉ trung bình |

### 10.1. Log nghi ngờ leak không phải lệnh thu hồi

Có thể bật tạm `leak-detection-threshold`, chẳng hạn 5000 ms, trong giai đoạn chẩn đoán khi ngưỡng đó phù hợp workload. Log chỉ cho biết connection đã bị giữ lâu và cung cấp ngữ cảnh hỗ trợ truy tìm; nó không tự sửa leak hay cưỡng bức đóng transaction.

Một job hợp lệ kéo dài hơn ngưỡng cũng có thể sinh log. Vì vậy, cần phân biệt giữ lâu có chủ ý, query bị treo và tài nguyên thật sự không được đóng. Không tăng ngưỡng chỉ để hết log trước khi hiểu nguyên nhân, cũng không kết luận mọi log là rò rỉ thật.

### 10.2. Pool và giới hạn đồng thời phải phối hợp

Nếu ứng dụng nhận hàng nghìn công việc cùng lúc nhưng pool chỉ xử lý một số nhỏ, phần còn lại vẫn tiêu tốn tài nguyên khi chờ. Pool không thay thế giới hạn request đang xử lý, executor queue hữu hạn hoặc cơ chế từ chối tải phù hợp.

Virtual thread có thể giảm chi phí chờ của thread, nhưng không tạo thêm năng lực database. Tương tự, tách pool web và pool job giúp cô lập phần nào mức tranh chấp ở ứng dụng, song tổng connection và tổng công việc vẫn đi đến cùng database nếu hai pool dùng chung đích.

Giới hạn job theo nhu cầu connection thực tế của từng công việc. Nếu job có transaction độc lập lồng nhau hoặc truy cập nhiều data source, số worker an toàn không chỉ là số connection được phân bổ chia cho một.

## 11. Quy trình chọn cấu hình cho một dịch vụ

1. Xác định workload và yêu cầu latency/throughput; tách web, batch và các đường ghi/đọc khác nhau.
2. Đo lượt mượn và thời gian giữ, đồng thời tìm SQL chậm, N+1 và phần công việc không cần nằm trong transaction.
3. Ước lượng nhu cầu trung bình, dùng nó để chọn ứng viên có khả năng hấp thụ dao động.
4. Áp giới hạn tổng trên số replica cực đại, rollout, job và các service cùng database.
5. Chọn timeout, tuổi và chính sách giữ sống theo deadline và giới hạn hạ tầng đã biết.
6. Đo dưới tải đại diện, theo dõi cả ứng dụng lẫn database rồi chọn vùng cấu hình đạt yêu cầu.
7. Lặp lại khi workload, query, số replica, loại database hoặc đặc tính hạ tầng thay đổi.

## 12. Bài tập áp dụng

1. Một replica nhận 300 request/giây, 80% truy cập database, mỗi request loại này mượn trung bình 1 lượt trong 25 ms. Tính số connection trung bình đang được mượn và giải thích vì sao kết quả chưa phải maximum pool size cuối cùng.
2. Cùng workload đó nhưng thời gian giữ tăng lên 100 ms sau khi thêm lời gọi HTTP trong transaction. So sánh nhu cầu trước và sau, rồi đề xuất thay đổi ở ranh giới giao dịch.
3. Database phân bổ 90 connection cho service; service có tối đa 6 replica và 2 replica surge, job dùng 10. Tính trần pool mỗi replica khi chưa trừ phần dự phòng bổ sung.
4. Active đạt maximum trong 2 giây khi burst đến nhưng pending nhanh chóng về 0 và SLO vẫn đạt. Nêu những dữ liệu cần có trước khi quyết định tăng pool.
5. Usage trung bình vẫn thấp trong khi active không giảm và pending tăng. Giải thích vì sao timer của những lượt đã hoàn tất có thể bỏ sót vấn đề đang diễn ra.

Khi trình bày cấu hình, hãy nêu được tải dùng để ước lượng, thời gian giữ đã đo, tổng ngân sách connection của triển khai và cách kiểm chứng latency dưới tải. Một con số `maximum-pool-size` chỉ có ý nghĩa khi đi cùng những điều kiện đó.