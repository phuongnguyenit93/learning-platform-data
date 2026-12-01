# Ghi nhận giới hạn mở rộng và giả định về thứ tự khởi động

Một dịch vụ có thể hoạt động ổn định trong môi trường kiểm thử nhưng suy giảm khi lưu lượng tăng, hoặc không thể phục hồi đúng cách sau khi khởi động lại một cụm. Nguyên nhân thường nằm ở những giới hạn chưa được ghi nhận: database chỉ chịu được một số kết nối nhất định, queue consumer tăng chậm hơn tốc độ sinh thông điệp, nhà cung cấp bên ngoài áp dụng quota, hoặc ứng dụng giả định rằng một dependency đã sẵn sàng ngay khi tiến trình của nó bắt đầu chạy.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Việc ghi nhận giới hạn mở rộng và giả định về thứ tự khởi động giúp đội ngũ hiểu hệ thống có thể phục vụ tải đến đâu, điều gì giới hạn năng lực và những điều kiện nào phải đúng trước khi từng thành phần nhận lưu lượng.

Bài học này hướng dẫn cách lập hồ sơ capacity và scaling, xác định bottleneck và quota, mô tả phụ thuộc khi khởi động, phân biệt trạng thái tiến trình với trạng thái sẵn sàng phục vụ, và kiểm chứng các giả định bằng thử nghiệm. Kết quả là bằng chứng để lập kế hoạch năng lực, thiết kế triển khai/khôi phục và tổ chức Operational Readiness Review (ORR).

## 1. Vì sao cần ghi nhận giới hạn và giả định?

Giới hạn mở rộng (scaling limits) mô tả những ràng buộc khiến hệ thống không thể tăng năng lực vô hạn khi tải tăng. Giả định về thứ tự khởi động (startup-order assumptions) mô tả những điều kiện hoặc trình tự mà thành phần cần có để bắt đầu hoạt động đúng.

Nếu không ghi nhận, đội vận hành có thể:

- Tăng số replica của API nhưng làm database cạn connection pool.
- Tăng worker nhưng khiến payment provider vượt quota hoặc queue bị xử lý lặp.
- Tin rằng autoscaling sẽ giải quyết mọi đỉnh tải, dù thời gian tạo instance dài hơn thời gian chịu tải của hệ thống.
- Khởi động ứng dụng trước khi database, schema migration, secret hoặc dịch vụ định danh sẵn sàng.
- Dùng một khoảng chờ cố định để chờ dependency, nhưng vẫn lỗi khi dependency khởi động chậm hơn dự kiến.
- Khởi động lại toàn bộ hệ thống cùng lúc, tạo startup storm và làm quá tải các dịch vụ nền tảng.
- Chuyển traffic đến instance có process đang chạy nhưng cache, kết nối, dữ liệu hoặc dependency chưa sẵn sàng.

Một hồ sơ tốt phải trả lời được: năng lực tối đa đã được kiểm chứng là bao nhiêu, giới hạn nằm ở đâu, điều kiện nào làm năng lực thay đổi, cần bao nhiêu thời gian để scale, thành phần nào phải sẵn sàng trước, và điều gì xảy ra khi giả định không còn đúng.

## 2. Phân biệt khả năng mở rộng, năng lực và giới hạn

Các thuật ngữ thường được dùng gần nhau nhưng có ý nghĩa khác nhau:

- **Scalability (khả năng mở rộng):** khả năng tăng hoặc giảm năng lực để đáp ứng thay đổi về tải.
- **Capacity (năng lực):** lượng công việc hệ thống có thể xử lý trong điều kiện và cấu hình xác định mà vẫn đáp ứng tiêu chí chất lượng.
- **Capacity limit (giới hạn năng lực):** điểm mà tài nguyên, dependency, quota hoặc thiết kế không thể đáp ứng thêm tải theo tiêu chí đã đặt.
- **Headroom (dư địa năng lực):** phần năng lực còn lại trước khi chạm ngưỡng vận hành hoặc giới hạn đã xác định.
- **Bottleneck (nút thắt):** thành phần hoặc tài nguyên giới hạn throughput hay latency của toàn luồng.
- **Quota/rate limit:** mức sử dụng tối đa do nền tảng hoặc nhà cung cấp áp đặt, có thể theo tài khoản, region, API, thời gian hoặc loại tài nguyên.

Một hệ thống có thể mở rộng ở tầng API nhưng không mở rộng được ở tầng database. Năng lực đầu cuối bị giới hạn bởi mắt xích yếu nhất hoặc bởi một ràng buộc dùng chung. Vì vậy, không thể lấy số lượng pod hay CPU làm đại diện duy nhất cho capacity của dịch vụ.

### Scale up và scale out

| Cách mở rộng | Ý nghĩa | Giới hạn thường gặp |
|---|---|---|
| Scale up (vertical) | Tăng CPU, memory, IOPS hoặc kích thước một instance | Trần phần cứng/instance, chi phí, thời gian resize, giới hạn của một node |
| Scale out (horizontal) | Tăng số instance/replica để chia tải | Khả năng chia nhỏ workload, session/state, database, connection, quota và điều phối |
| Scale down | Giảm tài nguyên khi tải thấp | Thời gian phản ứng, cold start khi tải tăng lại, mất cache hoặc gián đoạn khi co cụm |
| Elastic/automatic scaling | Tự động điều chỉnh theo tín hiệu tải | Độ trễ đo lường, thời gian provision, giới hạn min/max, quota và dao động scaling |

Scale out thường hiệu quả với workload stateless có thể chia tải. Với workload stateful, cần xem xét partitioning, replication, consistency, lock và di chuyển dữ liệu. Scale up có thể đơn giản hơn nhưng vẫn có trần và có thể tạo một điểm lỗi lớn hơn.

## 3. Lập hồ sơ giới hạn mở rộng cho từng thành phần

Hãy bắt đầu từ sơ đồ kiến trúc và luồng xử lý của chức năng quan trọng. Với mỗi thành phần, ghi lại tài nguyên, giới hạn đã biết, cơ chế scale và tác động tới các dependency.

### Những thành phần cần xem xét

- **Ingress/API gateway/load balancer:** số kết nối, request rate, giới hạn payload, TLS handshake, connection timeout và quota.
- **Ứng dụng/API:** CPU, memory, thread/event loop, connection pool, concurrency, session/state và giới hạn replica.
- **Worker/consumer:** số consumer, concurrency, thời gian xử lý, batch size, partition assignment và khả năng xử lý backlog.
- **Database:** connection limit, CPU, memory, IOPS, storage, lock contention, transaction rate, replica lag và giới hạn partition/shard.
- **Cache:** memory, key cardinality, eviction, throughput, connection và hot key.
- **Queue/event stream:** throughput, partition, retention, message size, consumer lag, quota và dead-letter volume.
- **Storage:** dung lượng, IOPS, throughput, object request rate, lifecycle và giới hạn API.
- **Dependency bên ngoài:** request quota, rate limit, concurrency, SLA, thời gian phản hồi và cơ chế tăng hạn mức.
- **Control plane:** giới hạn tạo VM/pod, API quản trị, IP address, load balancer, volume, secret và network.
- **Telemetry pipeline:** log/metric/trace ingest, cardinality, retention, sampling và giới hạn lưu trữ.

Đừng bỏ qua các thành phần không nằm trên đường đi của từng request. Một quota của control plane có thể không ảnh hưởng khi hệ thống đang chạy bình thường nhưng có thể cản trở scale out hoặc khôi phục sau thảm họa.

### Trường thông tin cần ghi

| Trường | Nội dung cần ghi |
|---|---|
| Thành phần | Tên, vai trò, môi trường, region/zone và owner |
| Workload profile | Loại tải, request/message rate, kích thước dữ liệu và thời gian xử lý |
| Tài nguyên | CPU, memory, disk, network, IOPS, connection và concurrency |
| Cấu hình hiện tại | Instance size, replica, pool size, worker count, batch size |
| Min/max | Giá trị tối thiểu/tối đa của autoscaling hoặc giới hạn triển khai |
| Giới hạn kỹ thuật | Trần cấu hình, quota nền tảng, rate limit nhà cung cấp |
| Capacity đã kiểm chứng | Mức tải đạt được trong điều kiện thử nghiệm đã ghi |
| Ngưỡng vận hành | Mức cảnh báo, mức bắt đầu scale và giới hạn an toàn |
| Headroom | Dư địa còn lại ở tải bình thường, đỉnh dự kiến và tình huống lỗi |
| Scaling behavior | Tín hiệu kích hoạt, thời gian scale, cooldown và scale-down policy |
| Bottleneck/dependency | Thành phần kế tiếp có thể trở thành giới hạn |
| Bằng chứng | Load test, benchmark, metric, quota confirmation và ngày xác minh |

Nếu chưa biết giới hạn cứng, hãy ghi unknown hoặc not verified, người chịu trách nhiệm và cách xác minh. Không tự điền một con số ước lượng thành giới hạn đã được xác nhận.

## 4. Xác định capacity và headroom

Capacity phải gắn với tiêu chí chất lượng. Một hệ thống xử lý 10.000 request mỗi giây nhưng p99 latency vượt SLO hoặc tỷ lệ lỗi tăng cao không thể được coi là có capacity phù hợp.

### Định nghĩa workload đại diện

Trước khi đo, hãy xác định:

- Request rate bình thường, đỉnh, burst và tốc độ tăng trưởng.
- Tỷ lệ đọc/ghi, phân bố endpoint và độ phức tạp xử lý.
- Kích thước request/response và dữ liệu cần đọc/ghi.
- Số phiên đồng thời, connection và thời gian giữ tài nguyên.
- Tỷ lệ cache hit/miss, hot key và mẫu truy cập.
- Tốc độ sinh message, kích thước message, thời gian xử lý và backlog.
- Hành vi retry, timeout và traffic từ client tự động.
- Các dependency ngoài và quota tương ứng.

Workload test cần phản ánh hành vi thực tế đủ gần để kết quả có ý nghĩa. Chỉ tăng request rate bằng một endpoint đơn giản có thể bỏ qua truy vấn database nặng, lock, cache miss hoặc dependency bên ngoài.

### Ước tính năng lực và nút thắt

Một mô hình sơ bộ cho service stateless có thể dùng:

**C_service ≈ N × C_instance**

Trong đó N là số instance hoạt động và C_instance là năng lực xử lý mỗi instance trong workload và tiêu chí chất lượng đã định nghĩa. Đây chỉ là ước lượng ban đầu; scale không phải lúc nào cũng tuyến tính vì contention, network, shared dependency và điều phối.

Năng lực đầu cuối bị giới hạn bởi các thành phần trên đường đi:

**C_end-to-end ≤ min(C_1, C_2, ..., C_n)**

Mô hình này hữu ích khi các năng lực được biểu diễn cùng đơn vị công việc. Nếu các thành phần có đơn vị khác nhau, cần quy đổi theo tỷ lệ công việc hoặc đo trực tiếp throughput của luồng đầu cuối.

Ví dụ, API có thể xử lý 2.000 request/s nhưng database chỉ chịu được lượng truy vấn tương đương 700 request/s và payment provider giới hạn 500 request/s. Trong luồng thanh toán, tăng API replica không làm năng lực giao dịch vượt qua giới hạn của payment provider.

### Headroom và failure capacity

Headroom cần được đánh giá trong nhiều kịch bản:

- Tải bình thường và tải đỉnh dự kiến.
- Burst trong thời gian ngắn.
- Một zone mất khả năng phục vụ và tải chuyển sang zone còn lại.
- Một instance hoặc worker bị loại bỏ.
- Dependency chậm làm tăng thời gian giữ connection.
- Queue backlog cần được xử lý sau khi phục hồi.
- Scale out bị trì hoãn do quota hoặc thiếu tài nguyên.

Ví dụ, hai zone mỗi zone đang chạy 50% tải tổng thể có vẻ còn nhiều dư địa. Nhưng nếu một zone mất, zone còn lại có thể phải nhận toàn bộ tải; nếu không đủ capacity, thiết kế multi-zone chỉ đảm bảo phân bố bình thường mà chưa bảo đảm chịu lỗi.

Nên ghi headroom theo tải có thể xử lý trong khi vẫn đáp ứng SLO, không chỉ theo phần trăm CPU còn trống.

## 5. Ghi nhận autoscaling và độ trễ mở rộng

Autoscaling có thể điều chỉnh năng lực tự động, nhưng nó không phản ứng tức thì. Một đợt tăng tải có thể làm SLO bị vi phạm trước khi instance mới sẵn sàng.

Với mỗi policy autoscaling, ghi:

- Tín hiệu: CPU, memory, request rate, queue lag, concurrency hoặc custom metric.
- Ngưỡng kích hoạt, cửa sổ đo và thời gian duy trì.
- Minimum/maximum replicas hoặc giới hạn tương ứng.
- Tốc độ tăng/giảm và bước scale.
- Thời gian provision, scheduling, image pull, startup và readiness.
- Cooldown/stabilization window.
- Chính sách scale-down và bảo vệ workload đang xử lý.
- Quota nền tảng và giới hạn IP, network, storage hoặc database connection.
- Hành vi khi autoscaler hoặc metrics backend không khả dụng.

### Phân biệt các mốc thời gian

Một lần scale out có thể gồm nhiều giai đoạn:

1. Phát hiện tải vượt ngưỡng.
2. Autoscaler quyết định tăng replica.
3. Scheduler tìm tài nguyên phù hợp.
4. Node hoặc container runtime được cấp phát.
5. Image và cấu hình được tải.
6. Process khởi động và khởi tạo dependency.
7. Readiness check thành công.
8. Load balancer bắt đầu gửi traffic.

Tổng thời gian từ khi tải tăng đến khi instance thực sự nhận được traffic là scaling latency. Cần đo bằng thử nghiệm, vì chỉ nhìn thời gian autoscaler ra quyết định sẽ đánh giá thấp độ trễ thực tế.

Nếu tải có thể tăng nhanh hơn scaling latency, cần headroom sẵn có, pre-scaling trước sự kiện, queue buffering, rate limiting hoặc load shedding. Không nên dựa hoàn toàn vào autoscaling để bảo vệ một luồng có burst đột ngột.

### Tránh scaling gây khuếch đại tải

Scale một tầng có thể tăng áp lực lên tầng khác. Ví dụ, tăng API replicas làm số connection tới database tăng; tăng worker concurrency làm payment provider nhận nhiều request đồng thời hơn; scale consumer quá nhanh có thể tạo nhiều lần retry.

Hãy xác định giới hạn tổng thể, chẳng hạn:

- Tổng connection tối đa từ mọi replica tới database.
- Tổng concurrency được phép tới dependency ngoài.
- Queue consumer throughput so với producer rate.
- Giới hạn partition và số consumer hữu ích.
- Số instance tối đa được phép trong quota cloud.
- Tốc độ tạo resource mà control plane chịu được.

Autoscaling cần phối hợp với connection pool, concurrency limit, rate limit và quota. Khi không thể tăng capacity của dependency, hệ thống cần giới hạn tải hoặc suy giảm chức năng một cách có kiểm soát.

## 6. Quản lý quota và giới hạn của dependency

Quota có thể là giới hạn theo tài khoản, region, API, loại tài nguyên, thời gian hoặc hợp đồng. Quota thường khác capacity đo được trong load test: một ứng dụng có thể đủ CPU và memory nhưng vẫn bị từ chối request vì vượt rate limit.

Với mỗi dependency quan trọng, ghi:

- Tên nhà cung cấp/dịch vụ và API hoặc tài nguyên được sử dụng.
- Loại quota: request/s, request/phút, concurrent request, storage, connection hoặc số resource.
- Hạn mức hiện tại, cách xác minh và thời điểm kiểm tra.
- Mức sử dụng bình thường, đỉnh và dự báo tăng trưởng.
- Cách nhà cung cấp phản hồi khi vượt quota.
- Có cơ chế xin tăng hạn mức, thời gian xử lý và owner hay không.
- Hành vi retry/backoff và cách tránh retry storm.
- Fallback hoặc phương án vận hành khi quota bị giảm hoặc nhà cung cấp không đáp ứng.

Không nên coi hạn mức trong tài liệu chung của nhà cung cấp là quota thực tế của tài khoản. Quota có thể phụ thuộc region, gói dịch vụ, lịch sử sử dụng hoặc phê duyệt riêng. Cần xác minh trong account/project cụ thể hoặc với đầu mối hỗ trợ.

### Ví dụ bảng quota

| Dependency | Giới hạn cần theo dõi | Rủi ro khi chạm ngưỡng | Bằng chứng/owner |
|---|---|---|---|
| Payment API | Request rate, concurrency, daily transaction cap | Thanh toán bị từ chối hoặc chậm | Portal/hợp đồng nhà cung cấp, payment owner |
| Database | Connection, IOPS, storage, transaction rate | Timeout, lock, write failure | Metric database, DBA/platform owner |
| Message broker | Throughput, partition, retention, message size | Backlog hoặc publish failure | Broker metrics, messaging owner |
| Cloud control plane | VM/pod, IP, volume, load balancer quota | Không scale hoặc không tạo được tài nguyên DR | Quota console/API, platform owner |
| Telemetry backend | Ingest rate, cardinality, retention | Mất metric/log hoặc tăng chi phí | Ingest dashboard, observability owner |

## 7. Ghi nhận giả định về thứ tự khởi động

Khi một hệ thống khởi động, các thành phần có thể cần những điều kiện khác nhau. Ứng dụng có thể cần cấu hình và secret trước khi process bắt đầu; worker cần kết nối queue; API cần database; migration cần được thực hiện trước phiên bản ứng dụng sử dụng schema mới.

Tuy nhiên, **thứ tự process bắt đầu không đồng nghĩa với dependency đã sẵn sàng**. Database process đang chạy chưa chắc đã nhận kết nối; endpoint trả TCP connect chưa chắc schema đã được migrate; pod đã được tạo chưa chắc ứng dụng có thể phục vụ request hợp lệ.

### Phân biệt startup, readiness và liveness

| Trạng thái/khái niệm | Ý nghĩa | Cách dùng |
|---|---|---|
| Process started | Tiến trình đã được tạo và bắt đầu chạy | Chỉ cho biết tiến trình tồn tại |
| Startup complete | Ứng dụng hoàn tất các bước khởi tạo cần thiết của chính nó | Cho biết quá trình boot nội bộ đã qua |
| Readiness | Instance có thể nhận và xử lý loại traffic được phép | Điều khiển đưa instance vào/ra khỏi load balancing |
| Liveness | Tiến trình còn sống và có thể tiếp tục hoạt động | Phát hiện tình trạng cần restart theo chính sách |
| Dependency ready | Dependency đáp ứng điều kiện cần cho thao tác cụ thể | Kiểm tra bằng health/readiness hoặc thao tác phù hợp |

Readiness check nên phản ánh khả năng phục vụ chức năng cần thiết. Liveness check không nên thất bại chỉ vì một dependency ngoài tạm thời lỗi nếu restart ứng dụng không thể khắc phục vấn đề; restart hàng loạt trong tình huống đó có thể làm sự cố nặng hơn.

### Liệt kê dependency theo giai đoạn khởi động

Với mỗi workload, ghi:

- Cấu hình và secret phải có trước khi process bắt đầu.
- DNS, network route, certificate hoặc identity cần thiết.
- Database/schema cần đạt trạng thái nào.
- Cache, queue, broker hoặc storage cần sẵn sàng đến mức nào.
- Dependency nào bắt buộc để phục vụ request và dependency nào có thể khởi tạo muộn.
- Điều kiện để readiness chuyển sang healthy.
- Hành vi nếu dependency chậm, không khả dụng hoặc trả cấu hình sai.
- Thứ tự shutdown và xử lý công việc đang chạy.

Không nên tạo một chuỗi khởi động cứng nếu các thành phần có thể khởi động độc lập. Chỉ ràng buộc những điều kiện thật sự cần thiết; các dependency tùy chọn nên hỗ trợ degraded mode nếu nghiệp vụ cho phép.

## 8. Mô tả dependency graph và startup sequence

Một dependency graph biểu diễn quan hệ “A cần B” để hoạt động. Có thể dùng đồ thị có hướng không chu trình (DAG) cho những phụ thuộc khởi động có thứ tự. Nếu xuất hiện vòng phụ thuộc, cần xem lại thiết kế hoặc xác định rõ một cơ chế bootstrap để phá vòng.

### Ví dụ dependency graph

~~~mermaid
flowchart TD
    CFG[Configuration và Secrets] --> API[Order API]
    NET[Network và DNS] --> DB[(Order Database)]
    NET --> IDP[Identity Provider]
    DB --> MIG[Schema Migration]
    MIG --> API
    IDP --> API
    Q[Message Broker] --> WORKER[Order Worker]
    CFG --> WORKER
    API --> LB[Load Balancer]
    API --> OBS[Observability]
    WORKER --> OBS
~~~

Đồ thị này là ví dụ logic. Trên thực tế, API có thể khởi động process trước khi database sẵn sàng nhưng không được nhận traffic tạo đơn cho tới khi điều kiện cần đạt. Load balancer cần kiểm tra readiness, không chỉ kiểm tra process có mở port.

### Ghi startup contract

Một startup contract nên mô tả:

1. Điều kiện tiên quyết.
2. Thành phần chịu trách nhiệm kiểm tra.
3. Cách kiểm tra readiness.
4. Timeout và retry/backoff.
5. Trạng thái ứng dụng khi dependency không sẵn sàng.
6. Điều kiện chuyển sang phục vụ traffic.
7. Cách xử lý khi dependency mất sau khi startup thành công.
8. Thứ tự shutdown hoặc drain khi triển khai/scale down.

Ví dụ:

| Workload | Điều kiện trước khi phục vụ | Readiness criteria | Khi dependency chưa sẵn sàng |
|---|---|---|---|
| Order API | Config/secret hợp lệ; network hoạt động; database schema tương thích | Có thể thực hiện thao tác đọc/ghi cần thiết hoặc kiểm tra readiness đã định nghĩa | Không nhận traffic tạo đơn; retry có giới hạn; phát cảnh báo nếu kéo dài |
| Order Worker | Queue reachable; schema tương thích; quyền consumer hợp lệ | Consumer có thể nhận message và xử lý an toàn | Không claim message; backoff và giữ trạng thái chưa ready |
| Scheduler | Config và store điều phối sẵn sàng | Có thể lấy lease/lock để tránh chạy trùng | Chưa kích hoạt job; cảnh báo nếu không lấy được lease |
| Notification Worker | Queue và provider config hợp lệ | Có thể nhận công việc và quản lý retry | Có thể tiếp tục nhận vào queue nếu queue đủ năng lực; không báo hoàn tất gửi |

### Tránh phụ thuộc vào thời gian chờ cố định

Một cách triển khai đơn giản là chờ một khoảng thời gian rồi giả định dependency đã sẵn sàng. Cách này mong manh vì thời gian khởi động thay đổi theo tải, I/O, phục hồi, migration và điều kiện nền tảng.

Ưu tiên:

- Health/readiness endpoint có ngữ nghĩa rõ ràng.
- Retry có backoff và jitter.
- Timeout hữu hạn và deadline tổng.
- Kiểm tra schema/version compatibility trước khi nhận traffic.
- State machine hoặc cơ chế điều phối khi cần nhiều bước.
- Alert khi điều kiện sẵn sàng không đạt trong thời gian cho phép.

Nếu phải dùng delay, cần ghi rõ lý do, nguồn xác định khoảng chờ, giới hạn và cách phát hiện khi delay không đủ. Delay không thay thế kiểm tra readiness.

## 9. Migration, rollout và shutdown

Startup order thường bị ảnh hưởng bởi thay đổi schema và phiên bản ứng dụng. Nếu ứng dụng mới cần cột dữ liệu chưa tồn tại, việc rollout có thể thất bại dù database đã sẵn sàng về kết nối.

### Quản lý schema migration

Với migration có ảnh hưởng đến production, cần ghi:

- Phiên bản schema hiện tại và phiên bản schema mục tiêu.
- Migration có tương thích ngược với ứng dụng cũ không.
- Migration chạy trước, trong hay sau khi rollout.
- Thời gian khóa bảng, lượng dữ liệu cần chuyển đổi và ảnh hưởng tới latency.
- Có thể chạy lại an toàn không (idempotency) và cách xử lý migration dở dang.
- Điều kiện rollback; một số migration dữ liệu không thể đảo ngược đơn giản.
- Cách kiểm tra schema trước khi instance nhận traffic.

Một chiến lược thường dùng là expand-and-contract: thêm cấu trúc tương thích với phiên bản cũ, triển khai ứng dụng có thể đọc/ghi theo cả hai dạng trong giai đoạn chuyển tiếp, di chuyển dữ liệu, rồi mới loại bỏ cấu trúc cũ sau khi mọi instance đã cập nhật. Cách làm cụ thể phải phù hợp với database và workload.

### Rollout và startup storm

Khi nhiều instance khởi động cùng lúc, chúng có thể đồng thời tải secret, mở connection, làm nóng cache, chạy migration hoặc gọi dependency. Điều này tạo startup storm và làm hệ thống vốn đang suy giảm càng quá tải.

Biện pháp kiểm soát có thể gồm:

- Rolling deployment với giới hạn số instance khởi động đồng thời.
- Jitter hoặc phân tán thời điểm retry.
- Giới hạn connection/concurrency khi warm-up.
- Chỉ một tiến trình chịu trách nhiệm migration hoặc dùng migration lock phù hợp.
- Pre-warm cache có kiểm soát.
- Readiness gate trước khi tăng tỷ lệ traffic.
- Canary hoặc gradual traffic shifting.

### Shutdown và scale down

Startup chỉ là một nửa vòng đời. Khi scale down hoặc triển khai phiên bản mới, cần:

1. Ngừng nhận công việc mới.
2. Đánh dấu instance không còn ready cho traffic mới.
3. Drain request và hoàn tất hoặc bàn giao công việc đang xử lý.
4. Commit/ack message sau khi xử lý an toàn.
5. Đóng connection và giải phóng tài nguyên.
6. Thực hiện shutdown trong grace period đã xác định.

Nếu worker bị kill trước khi commit hoặc ack đúng cách, message có thể bị xử lý lại. Nếu API bị tắt ngay khi đang xử lý request, người dùng có thể gặp lỗi hoặc không rõ kết quả. Cần kiểm tra hành vi thực tế thay vì chỉ dựa vào cấu hình termination grace period.

## 10. Kiểm chứng giới hạn và giả định bằng thử nghiệm

Một con số capacity hoặc startup dependency chỉ có giá trị khi có bằng chứng về điều kiện đo. Nên kết hợp thử nghiệm tải, thử nghiệm giới hạn, diễn tập lỗi và kiểm tra khởi động.

### Kiểm thử capacity

- Load test với workload đại diện và tăng tải theo từng bước.
- Stress test để tìm điểm hệ thống bắt đầu vi phạm SLO hoặc mất ổn định.
- Spike test để đo phản ứng trước burst đột ngột.
- Soak test để phát hiện rò rỉ bộ nhớ, connection leak hoặc suy giảm dài hạn.
- Failover/capacity test khi mất một zone hoặc một phần instance.
- Queue backlog test để đo thời gian xử lý hết backlog sau khi phục hồi.
- Dependency quota test trong giới hạn được nhà cung cấp cho phép.

Không thử vượt quota hoặc tạo tải trên dịch vụ bên ngoài nếu chưa có sự cho phép và kế hoạch kiểm soát. Có thể dùng sandbox, mock, contract test hoặc quota test đã được phối hợp.

Mỗi kết quả cần ghi cấu hình, phiên bản, dữ liệu thử, profile tải, thời gian, metric, giới hạn quan sát được và sai lệch so với SLO.

### Kiểm thử startup và recovery

- Khởi động khi dependency đã sẵn sàng.
- Khởi động khi database hoặc broker chậm.
- Khởi động khi dependency tạm thời không khả dụng.
- Khởi động nhiều replica đồng thời.
- Restart một instance khi đang có traffic.
- Restart toàn bộ worker khi queue có backlog.
- Khởi động với schema trước/sau migration.
- Scale down trong lúc xử lý request/message.
- Phục hồi sau khi secret, certificate hoặc credential được xoay vòng.

Quan sát thời gian từ process start đến readiness, số lần retry, số kết nối, lỗi khởi tạo, thời gian warm-up và ảnh hưởng đến SLI. Thử nghiệm cần có điều kiện dừng và phương án khôi phục phù hợp với môi trường.

### Ghi bằng chứng

| Bằng chứng | Nội dung cần lưu |
|---|---|
| Load/stress test report | Workload, cấu hình, throughput, latency, error rate và giới hạn |
| Scaling event | Trigger, thời gian quyết định, provision, readiness và traffic shift |
| Quota confirmation | Hạn mức tài khoản/region/API, nguồn và ngày xác minh |
| Dependency map | Quan hệ khởi động, dependency bắt buộc/tùy chọn và owner |
| Startup test | Kết quả khi dependency nhanh, chậm, lỗi hoặc khởi động đồng thời |
| Shutdown/drain test | Request/message đang chạy được hoàn tất hoặc bàn giao thế nào |
| Alert/dashboard | Ngưỡng capacity, queue lag, readiness và startup failure |
| Runbook | Hành động khi chạm limit, scale thất bại hoặc dependency không sẵn sàng |

## 11. Đưa giới hạn và giả định vào hồ sơ dịch vụ

Nên lưu thông tin ở nơi đội vận hành có thể tìm và cập nhật. Một bản ghi cần có owner, môi trường, ngày xác minh và liên kết tới bằng chứng.

### Mẫu capacity record

~~~yaml
component: "<component-name>"
environment: "production"
owner: "<team>"
workload:
  unit: "requests_per_second"
  normal: "<measured-value>"
  peak: "<measured-value>"
capacity:
  verified_max: "<tested-value-under-defined-slo>"
  safe_operating_limit: "<approved-threshold>"
  headroom_scenario: "<failure-or-growth-scenario>"
scaling:
  mode: "horizontal"
  min_replicas: "<value>"
  max_replicas: "<value>"
  trigger: "<metric-and-threshold-reference>"
  observed_scale_latency: "<measured-duration>"
constraints:
  - type: "database-connection"
    limit: "<verified-limit>"
    owner: "<dependency-owner>"
evidence:
  load_test: "<report-reference>"
  quota: "<quota-reference>"
  verified_at: "<YYYY-MM-DD>"
~~~

### Mẫu startup dependency record

~~~yaml
workload: "<workload-name>"
startup_contract:
  prerequisites:
    - dependency: "<database-or-broker>"
      required_state: "<schema-ready-or-consumer-ready>"
      check: "<health-or-readiness-check>"
      timeout: "<duration>"
      retry_policy: "<bounded-backoff-reference>"
  readiness:
    criteria: "<condition-before-serving-traffic>"
    failure_behavior: "<remain-unready-or-degraded-mode>"
  shutdown:
    drain: "<stop-new-work-and-drain>"
    grace_period: "<approved-duration>"
  owner: "<team>"
  evidence:
    startup_test: "<test-reference>"
    recovery_test: "<test-reference>"
  verified_at: "<YYYY-MM-DD>"
~~~

Các trường trong mẫu là gợi ý. Không dùng placeholder như một giá trị đã được phê duyệt. Nếu chưa có bằng chứng, đánh dấu chưa xác minh và giao owner cùng kế hoạch hoàn thiện.

## 12. Sử dụng trong Operational Readiness Review

ORR cần kiểm tra liệu giới hạn và giả định có phản ánh workload thực tế và khả năng vận hành hay không.

### Câu hỏi về capacity

- Workload đại diện đã được xác định và có nguồn dữ liệu không?
- Capacity đã được đo dưới các tiêu chí SLI/SLO chưa?
- Bottleneck nằm ở ứng dụng, database, queue, network hay dependency nào?
- Headroom có đủ trong kịch bản đỉnh tải và mất một miền lỗi không?
- Autoscaling latency có ngắn hơn khoảng thời gian hệ thống có thể chịu burst không?
- Min/max replicas, quota và connection/concurrency limit có được xác minh không?
- Có cơ chế load shedding, rate limiting hoặc suy giảm chức năng khi chạm giới hạn không?

### Câu hỏi về startup và shutdown

- Các dependency bắt buộc trước khi phục vụ đã được liệt kê chưa?
- Readiness check xác nhận khả năng phục vụ thật hay chỉ xác nhận process đang chạy?
- Có phụ thuộc vòng hoặc startup order cứng không cần thiết không?
- Timeout/retry có giới hạn, backoff và jitter không?
- Schema migration có tương thích với phiên bản cũ trong rollout không?
- Startup storm, restart đồng loạt và queue backlog đã được thử nghiệm chưa?
- Shutdown/drain có bảo vệ request và message đang xử lý không?

### Câu hỏi về vận hành

- Ai nhận cảnh báo khi capacity headroom giảm hoặc scaling thất bại?
- Runbook có hướng dẫn khi chạm quota, database connection limit hoặc provider rate limit không?
- Người trực có biết dependency nào có thể được scale và dependency nào cần xin quota?
- Các giả định chưa kiểm chứng có owner và hạn hoàn thành không?
- Có bằng chứng thử nghiệm gần với phiên bản và cấu hình sắp đưa vào production không?

Nếu không thể chứng minh giới hạn, startup contract hoặc phương án xử lý khi vượt giới hạn, ORR cần ghi nhận khoảng trống và quyết định mức triển khai phù hợp.

## 13. Ví dụ: giới hạn mở rộng và startup của dịch vụ đặt hàng

Giả sử dịch vụ đặt hàng có API stateless, database giao dịch, queue và worker thanh toán. Trong load test, API có thể xử lý 1.500 request/s ở mức latency đạt yêu cầu khi chạy 10 replica. Tuy nhiên, database bắt đầu tăng latency khi tổng số connection vượt 600 và payment provider chỉ cho phép 200 request đồng thời.

Nếu mỗi API replica mở tối đa 80 connection, 10 replica có thể tạo tối đa 800 connection; tăng lên 15 replica làm rủi ro vượt giới hạn database lớn hơn. Tăng worker concurrency cũng có thể vượt giới hạn của payment provider. Vì vậy, capacity không thể được suy ra chỉ từ năng lực API.

Nhóm ghi nhận:

- API: min 4, max 15 replica; mỗi replica có connection pool được giới hạn và tổng pool phải nằm trong ngân sách database.
- Database: giới hạn connection đã xác minh; có ngưỡng cảnh báo, headroom và owner xử lý.
- Worker: concurrency tổng được kiểm soát theo quota payment provider; retry có backoff và idempotency.
- Queue: theo dõi lag và tuổi message cũ nhất; có DLQ và quy trình replay.
- Autoscaling: đo thời gian từ trigger đến readiness; duy trì headroom cho burst trong thời gian đó.

Về startup, API chỉ nhận traffic tạo đơn khi config/secret hợp lệ, database schema tương thích và các kiểm tra readiness đạt. Worker chỉ consume khi broker reachable, quyền truy cập hợp lệ và cơ chế idempotency sẵn sàng. Migration được chạy theo một bước được kiểm soát, tránh mỗi replica tự chạy migration đồng thời.

Khi database restart, API process có thể vẫn chạy nhưng readiness cần phản ánh khả năng phục vụ thao tác thiết yếu. Worker tạm dừng nhận message hoặc dùng retry có giới hạn khi database không sẵn sàng. Khi khôi phục, nhóm kiểm tra queue backlog và trạng thái giao dịch thanh toán chưa rõ trước khi tăng concurrency.

Các giới hạn và giả định này được kiểm chứng bằng load test, restart test, queue backlog test và thử nghiệm dependency outage trong môi trường phù hợp. ORR dùng kết quả để xác nhận capacity headroom, cảnh báo, runbook và owner trước khi go-live.

## 14. Checklist trước khi bàn giao

Trước khi xác nhận hồ sơ sẵn sàng, hãy kiểm tra:

- [ ] Các thành phần quan trọng có capacity record và owner.
- [ ] Workload bình thường, peak, burst và tăng trưởng được mô tả bằng dữ liệu.
- [ ] Capacity đã được kiểm chứng theo SLI/SLO và điều kiện tải rõ ràng.
- [ ] Bottleneck, quota và giới hạn connection/concurrency/storage được ghi nhận.
- [ ] Headroom được đánh giá cho tải đỉnh và kịch bản mất zone/instance.
- [ ] Autoscaling có trigger, min/max, latency đo được, cooldown và quota.
- [ ] Có biện pháp khi scale không kịp hoặc dependency chạm giới hạn.
- [ ] Startup dependency và startup contract được ghi cho workload quan trọng.
- [ ] Readiness, liveness và startup check có ngữ nghĩa đúng.
- [ ] Migration, rollout, startup storm và shutdown/drain đã được xem xét.
- [ ] Timeout, retry, backoff, jitter và idempotency phù hợp.
- [ ] Các giả định chưa xác minh có owner, deadline và kế hoạch kiểm thử.
- [ ] Dashboard, alert và runbook hỗ trợ người trực khi chạm giới hạn hoặc khởi động lỗi.
- [ ] Bằng chứng thử nghiệm phản ánh phiên bản và cấu hình sẽ triển khai.

## Kết luận

Giới hạn mở rộng cho biết dịch vụ có thể đáp ứng tải đến đâu, nút thắt và quota nằm ở đâu, còn dư địa bao nhiêu và mất bao lâu để tăng năng lực. Giả định về thứ tự khởi động cho biết thành phần cần điều kiện nào trước khi phục vụ, cách xác nhận readiness và hành vi khi dependency chậm hoặc lỗi.

Khi các thông tin này được ghi cùng owner, ngưỡng, nguồn bằng chứng và kết quả kiểm thử, đội ngũ có thể dự báo rủi ro capacity, tránh scaling làm quá tải dependency, khởi động và khôi phục có kiểm soát, đồng thời chứng minh mức sẵn sàng vận hành trong ORR. Hồ sơ cần được cập nhật khi workload, kiến trúc, quota hoặc dependency thay đổi.
