# Kiểm tra readiness, dung lượng và khả năng quan sát trước khi bắt đầu

## Mục tiêu bài học

Một bài kiểm thử độ tin cậy chỉ cho kết quả đáng tin khi môi trường đã sẵn sàng, có đủ dung lượng để tạo tải và thu thập được bằng chứng cần thiết. Nếu môi trường chưa ổn định, load generator bị nghẽn, dữ liệu thử không đúng trạng thái hoặc telemetry bị thiếu, kết quả có thể phản ánh lỗi của bài kiểm thử thay vì lỗi của hệ thống.

Trước khi chạy fault injection, soak test, kiểm thử quá tải hoặc failover, nhóm cần thực hiện một bước kiểm tra readiness có tiêu chí rõ ràng. Bước này xác nhận môi trường, dependency, dữ liệu, capacity, cơ chế giám sát và phương án dừng đều đáp ứng điều kiện đã định.

Sau bài học, bạn có thể:

- Phân biệt readiness của môi trường với liveness của tiến trình và khả năng phục vụ của chức năng.
- Xây dựng preflight checklist cho ứng dụng, dependency, mạng, dữ liệu và hạ tầng.
- Ước lượng dung lượng cần thiết cho workload, fault window và recovery window.
- Kiểm tra load generator không trở thành nút thắt của phép đo.
- Xác minh metric, log, trace, dashboard, alert và đồng bộ thời gian trước khi chạy.
- Đặt điều kiện go/no-go, ngưỡng dừng và phương án khôi phục an toàn.

## 1. Readiness có nghĩa là gì?

Readiness là trạng thái mà môi trường và các thành phần cần thiết đã đáp ứng điều kiện để thực hiện một công việc cụ thể. Trong kiểm thử độ tin cậy, câu hỏi không chỉ là “dịch vụ có đang chạy không?” mà là “dịch vụ có đủ điều kiện để bắt đầu đúng bài thử, tạo đúng tải, ghi nhận được kết quả và phục hồi an toàn không?”.

Ba khái niệm thường gặp cần được phân biệt:

- **Liveness:** tiến trình còn sống và có thể tiếp tục chạy hay không. Liveness probe thường giúp phát hiện tiến trình bị treo hoặc cần khởi động lại.
- **Readiness:** instance có sẵn sàng nhận traffic theo vai trò hiện tại hay không. Readiness có thể phụ thuộc vào việc khởi tạo xong, cấu hình hợp lệ hoặc dependency thiết yếu sẵn sàng.
- **Functional availability:** người dùng có thể hoàn thành chức năng nghiệp vụ đầu-cuối theo tiêu chí đã định hay không.

Một process có thể liveness tốt nhưng readiness chưa đạt vì chưa nạp xong dữ liệu hoặc chưa kết nối được dependency bắt buộc. Một instance có thể readiness xanh nhưng chức năng nghiệp vụ vẫn lỗi do logic, quyền truy cập hoặc dữ liệu sai. Vì vậy, preflight cần kết hợp kiểm tra hạ tầng, health endpoint và giao dịch thử đầu-cuối.

### 1.1. Readiness phụ thuộc vào mục tiêu kiểm thử

Điều kiện sẵn sàng khác nhau theo loại bài thử:

| Loại kiểm thử | Điều kiện readiness cần quan tâm |
|---|---|
| Kiểm thử tải/quá tải | Ứng dụng ổn định, capacity và load generator đã đo được, workload đại diện và telemetry đầy đủ |
| Soak test | Tải nền ổn định, lịch tác vụ nền rõ ràng, đủ thời gian và dung lượng lưu log/metric |
| Fault injection | Điểm gây lỗi được xác định, phạm vi được giới hạn, baseline đạt và có cơ chế gỡ fault |
| Failover | Replica/vùng dự phòng khỏe, routing và quyền ghi đúng, dữ liệu đủ đồng bộ, có phép thử đầu-cuối |
| Kiểm thử phục hồi | Backup/snapshot và dữ liệu tham chiếu sẵn sàng, mốc RTO/RPO rõ, công cụ đối soát hoạt động |

Không dùng một health check chung để phê duyệt mọi loại kiểm thử. Hãy định nghĩa readiness gate theo mục tiêu, phạm vi và rủi ro của từng run.

## 2. Xác định phạm vi môi trường và quyền kiểm soát

Trước khi kiểm tra tài nguyên, cần xác nhận đúng môi trường và phạm vi được phép thử. Một bài test nhầm cluster, tenant hoặc endpoint có thể làm sai kết quả và ảnh hưởng workload ngoài dự kiến.

### 2.1. Xác minh môi trường

Ghi nhận tối thiểu:

- Tên môi trường, cluster, region/zone và namespace hoặc project.
- Phiên bản ứng dụng, image digest, cấu hình và schema.
- Số replica, node pool, giới hạn CPU/bộ nhớ và chính sách autoscaling.
- Các endpoint và dependency mà kịch bản sẽ gọi.
- Dataset hoặc snapshot được phép sử dụng.
- Chủ sở hữu môi trường và người phụ trách dừng khẩn cấp.

Đối chiếu các thông tin này với kế hoạch đã chốt. Nếu phiên bản, phạm vi hoặc cấu hình thực tế khác kế hoạch, ghi deviation và quyết định tiếp tục hay dừng trước khi tạo fault.

### 2.2. Kiểm tra cô lập và blast radius

Xác minh request, dữ liệu và fault injection chỉ tác động đến phạm vi đã chọn. Có thể dùng tenant thử nghiệm, namespace riêng, account giả lập, topic riêng hoặc dataset có thể khôi phục.

Kiểm tra cả các kết nối gián tiếp: gateway, DNS, identity provider, broker, database, storage và dịch vụ dùng chung. Một môi trường mang nhãn “test” vẫn có thể dùng chung dependency hoặc quota với môi trường khác.

Trước khi bắt đầu, cần trả lời:

- Fault có thể lan sang môi trường hoặc tenant khác không?
- Dữ liệu thử có thể bị nhầm với dữ liệu thật không?
- Load generator có thể gửi request đến endpoint production do cấu hình sai không?
- Có giới hạn tốc độ, allowlist hoặc cơ chế chặn ngoài phạm vi không?
- Có cách dừng workload và gỡ fault độc lập với thành phần đang thử không?

Nếu không thể chứng minh phạm vi được cô lập, chưa nên chuyển readiness gate sang trạng thái đạt.

### 2.3. Kiểm tra quyền truy cập

Đảm bảo tài khoản chạy test có quyền tối thiểu cần thiết để thực hiện kịch bản, đọc telemetry và khôi phục dữ liệu thử. Kiểm tra quyền áp dụng fault, dừng workload, đọc log/trace và chạy phép đối soát.

Không đưa secret vào command line, báo cáo hoặc artifact công khai. Dùng secret manager hoặc cơ chế cấp credential của môi trường; ghi lại tham chiếu/version ID cần thiết mà không tiết lộ giá trị bí mật.

## 3. Kiểm tra trạng thái ứng dụng và dependency

### 3.1. Kiểm tra khởi tạo và readiness probe

Xác minh instance đã hoàn tất các bước khởi tạo: nạp cấu hình, kết nối database, đăng ký service discovery, khởi tạo worker và nạp schema/cache cần thiết. Đọc trạng thái từng replica thay vì chỉ xem một endpoint tổng hợp.

Readiness probe nên phản ánh khả năng nhận traffic theo thiết kế. Không nên đưa mọi dependency tùy chọn vào readiness nếu việc đó khiến toàn bộ service bị loại khỏi routing khi một chức năng không thiết yếu gặp lỗi. Ngược lại, dependency bắt buộc của luồng đang thử cần được kiểm tra bằng phép thử phù hợp.

### 3.2. Kiểm tra dependency trực tiếp và gián tiếp

Lập danh sách dependency trên critical path và xác minh:

- Kết nối và xác thực hoạt động.
- Timeout, deadline, retry và connection pool đúng cấu hình.
- Database có thể đọc/ghi trong phạm vi dữ liệu thử.
- Broker có thể publish/consume và ack theo hợp đồng.
- Replica hoặc vùng dự phòng có trạng thái đồng bộ phù hợp.
- Dịch vụ bên ngoài có quota và rate limit đủ cho workload dự kiến.

Một lệnh ping hoặc TCP connect chỉ chứng minh một phần đường kết nối. Với chức năng quan trọng, chạy transaction/probe đầu-cuối bằng dữ liệu thử để xác nhận toàn bộ luồng hoạt động.

### 3.3. Kiểm tra trạng thái ổn định

Trước khi bắt đầu, theo dõi một khoảng baseline để xác nhận error rate, latency, throughput, CPU, bộ nhớ, queue và connection pool không đang trôi bất thường. Đợi các tác vụ triển khai, autoscaling, warm-up hoặc migration hoàn tất.

Nếu hệ thống đang có cảnh báo chưa giải thích, backlog cũ hoặc replication lag cao, cần xác định ảnh hưởng trước khi chạy. Một bài test mới trong lúc môi trường đã suy giảm sẽ khó phân biệt tác động ban đầu và tác động do fault được đưa vào.

## 4. Đánh giá capacity của hệ thống

Capacity là khả năng tiếp nhận và hoàn tất công việc trong giới hạn tài nguyên và SLO đã định. Không chỉ kiểm tra CPU hoặc số replica; cần đánh giá các tài nguyên có thể trở thành nút thắt ở từng tầng.

### 4.1. Các giới hạn cần kiểm tra

| Tài nguyên | Câu hỏi readiness | Dấu hiệu thiếu dung lượng |
|---|---|---|
| CPU | Có đủ headroom cho tải nền và fault không? | CPU throttling, run queue tăng, latency tăng |
| Memory | Có đủ bộ nhớ cho heap, cache và buffer không? | GC kéo dài, paging, OOM hoặc restart |
| Connection | Pool và giới hạn kết nối có đủ cho concurrency dự kiến không? | Chờ lấy connection, connection refused, pool cạn |
| Worker/thread | Có đủ worker cho thời gian xử lý và mức đồng thời không? | Queue chờ worker, task starvation |
| Disk/storage | IOPS, throughput, dung lượng và latency có đáp ứng không? | I/O wait, write latency, volume gần đầy |
| Network | Băng thông, packet rate và giới hạn kết nối có đủ không? | Packet drop, retransmit, saturation |
| Queue/broker | Dung lượng, partition và tốc độ consumer có đủ không? | Backlog tăng, message age cao, quota bị chạm |
| Database | Connection, CPU, IOPS, lock và replication có headroom không? | Slow query, lock wait, replication lag |
| Quota/API provider | Request quota và burst limit có đủ không? | 429, throttling, quota exhausted |

### 4.2. Ước lượng tải và concurrency

Có thể dùng định luật Little để ước lượng số request đồng thời trung bình ở trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó `L` là số request trung bình đang ở trong hệ thống, `λ` là tốc độ request đến và `W` là thời gian trung bình một request ở trong hệ thống.

Ví dụ, với 250 request/giây và thời gian xử lý trung bình 0,4 giây, số request đồng thời trung bình xấp xỉ 100. Khi latency tăng lên 1,2 giây mà tốc độ đến không đổi, số request đồng thời có thể tăng lên khoảng 300. Pool và worker phải được đánh giá theo tình huống suy giảm, không chỉ baseline.

Đây là ước lượng ở trạng thái ổn định. Nếu tốc độ đến vượt tốc độ hoàn tất, backlog tiếp tục tăng và công thức không mô tả đầy đủ quá trình quá tải. Cần đo queue depth và tốc độ drain trong thực tế.

### 4.3. Capacity headroom

Headroom là phần năng lực còn lại sau khi đáp ứng tải hiện tại. Một môi trường vừa đủ chạy workload bình thường có thể không còn năng lực khi một replica bị dừng hoặc dependency phản hồi chậm.

Khi đánh giá headroom, hãy tính đến:

- Tải dự kiến trong fault window.
- Năng lực còn lại khi mất một node, replica hoặc zone.
- Overhead do retry, reconnect, replication và failover.
- Tài nguyên cần để xử lý backlog sau khi fault được gỡ.
- Tải của telemetry agent, log shipper và load generator.
- Giới hạn quota hoặc burst của dependency bên ngoài.

Không có một tỷ lệ headroom chung phù hợp cho mọi hệ thống. Ngưỡng cần dựa trên SLO, mô hình tải, thời gian mở rộng capacity và kịch bản mất thành phần đã chọn.

### 4.4. Kiểm tra autoscaling

Nếu autoscaling tham gia bài thử, ghi min/max replica, metric kích hoạt, thời gian scale-up/scale-down, cooldown và quota node. Xác minh hệ thống có đủ capacity trong khoảng autoscaler phản ứng.

Không mặc định autoscaling sẽ giải quyết quá tải tức thì. Nếu dependency chậm hoặc quota hạ tầng đã cạn, tăng replica có thể làm tăng số request dồn vào dependency yếu. Cần kiểm tra scaling policy cùng circuit breaker, backpressure và giới hạn concurrency.

## 5. Xác minh load generator và đường đo

Load generator là một phần của hệ thống thí nghiệm. Nếu generator không đủ CPU, network, socket hoặc worker, nó có thể không phát được tải yêu cầu và khiến kết quả đánh giá sai năng lực ứng dụng.

### 5.1. Kiểm tra generator

Trước khi chạy chính thức:

- Xác nhận generator chạy ở môi trường và mạng đúng.
- Kiểm tra CPU, bộ nhớ, network throughput, socket và giới hạn file descriptor.
- Xác minh số worker, thread, connection và concurrency có thể đạt mục tiêu.
- Kiểm tra generator có thể giữ request rate ổn định khi response chậm.
- Đồng bộ đồng hồ và xác nhận timestamp được ghi chính xác.
- Xác minh generator ghi được request sent, completed, failed, timeout và latency.

Chạy một phép thử hiệu chuẩn không fault để đo tải tối đa generator có thể phát ổn định. Tải generator cần có headroom so với mức cần dùng; nếu generator bão hòa trước ứng dụng, kết quả không thể đại diện cho capacity của ứng dụng.

### 5.2. Open-loop và closed-loop workload

Với closed-loop workload, generator gửi request tiếp theo sau khi request trước hoàn tất. Khi server chậm, tốc độ gửi tự giảm, có thể che giấu quá tải và coordinated omission.

Với open-loop workload, generator cố gắng duy trì tốc độ đến đã định, độc lập với thời gian phản hồi. Cách này phù hợp để quan sát hệ thống khi arrival rate không giảm theo latency, nhưng generator phải có khả năng xếp lịch và ghi nhận request bị trễ hoặc bỏ lỡ.

Hãy chọn mô hình workload theo hành vi thực tế cần mô phỏng và ghi rõ trong kế hoạch. Nếu dùng công cụ có cơ chế hiệu chỉnh coordinated omission, ghi cấu hình và cách diễn giải histogram latency.

### 5.3. Kiểm tra network path

Đảm bảo đường từ generator đến hệ thống không bị giới hạn ngoài ý muốn bởi VPN, proxy, NAT, firewall hoặc băng thông dùng chung. Nếu mục tiêu là đo latency phía người dùng, đặt generator ở vị trí mạng đại diện. Nếu mục tiêu là đo capacity nội bộ, cần tách ảnh hưởng của network path khỏi thời gian xử lý ứng dụng.

Không bỏ qua giới hạn connection reuse, TLS handshake và DNS lookup. Các yếu tố này có thể làm thay đổi latency và tải nếu generator tạo kết nối mới cho từng request.

## 6. Readiness của dữ liệu thử nghiệm

Dữ liệu là một phần của điều kiện môi trường. Dataset quá nhỏ, phân bố không đại diện hoặc trạng thái ban đầu không được kiểm soát có thể làm thay đổi cache hit rate, query plan, lock contention và kết quả kiểm thử.

### 6.1. Xác minh dataset

Ghi nhận:

- Dataset ID hoặc snapshot ID và phiên bản schema.
- Số lượng bản ghi, kích thước dữ liệu và phân bố các giá trị quan trọng.
- Seed hoặc quy trình sinh dữ liệu nếu dùng dữ liệu tổng hợp.
- Trạng thái ban đầu của giao dịch, queue, cache và replica.
- Các khóa hoặc operation ID dùng để đối soát.
- Quyền sở hữu và giới hạn sử dụng dữ liệu.

Dataset cần đủ lớn để thể hiện hành vi truy vấn và lưu trữ có ý nghĩa. Dữ liệu thử nên dùng định danh giả lập; không sao chép dữ liệu cá nhân hoặc bí mật vào môi trường thử nếu chưa có quy trình bảo vệ phù hợp.

### 6.2. Kiểm tra tính toàn vẹn trước khi chạy

Chạy các phép kiểm tra nền:

- Khóa chính và khóa duy nhất không bị trùng ngoài dự kiến.
- Quan hệ tham chiếu hợp lệ.
- Số lượng bản ghi và tổng hợp tham chiếu khớp snapshot.
- Không có message tồn đọng từ run cũ nếu bài thử yêu cầu queue rỗng.
- Không có giao dịch dở dang hoặc lock tồn tại ngoài kế hoạch.
- Replica và read model có trạng thái đồng bộ phù hợp.

Với bài kiểm thử phục hồi, lưu checkpoint hoặc checksum trước fault để so sánh sau khi khôi phục.

### 6.3. Cache và trạng thái warm/cold

Cache warm và cache cold có thể tạo ra latency rất khác nhau. Xác định rõ bài thử cần trạng thái nào, cách chuẩn bị và cách xác nhận. Không xóa cache hoặc warm cache tùy tiện giữa các lần chạy vì điều đó làm thay đổi điều kiện thử.

Nếu kiểm tra khả năng chịu lỗi cache, xác định fallback khi cache mất, nguồn dữ liệu chuẩn và giới hạn độ cũ của dữ liệu. Sau bài thử, kiểm tra cache được tái tạo hoặc invalidation đúng cách.

### 6.4. Kế hoạch reset và cleanup

Trước khi chạy, xác định dữ liệu nào sẽ được tạo, cập nhật hoặc xóa. Có cách reset hoặc tạo snapshot mới để mỗi run bắt đầu từ trạng thái tương đương. Cleanup phải tránh xóa dữ liệu ngoài phạm vi và cần có log xác nhận.

Không reset dữ liệu ngay khi fault vừa kết thúc nếu chưa thu thập bằng chứng phục hồi. Trước tiên cần đối soát, lưu artifact và xác nhận trạng thái cuối cùng; sau đó mới thực hiện cleanup theo kế hoạch.

## 7. Readiness của khả năng quan sát

Một bài test không thể được đánh giá đầy đủ nếu hệ thống không ghi lại được điều gì đã xảy ra. Observability readiness cần xác nhận metric, log, trace, dashboard, alert và timestamp đều sẵn sàng trước khi fault bắt đầu.

### 7.1. Metrics

Tối thiểu cần có metric cho:

- Availability theo thời gian hoặc theo request.
- Request rate, throughput hoàn tất và số request đang xử lý.
- p50, p95, p99 latency và timeout/error rate.
- CPU, memory, disk, network và throttling.
- Connection/worker pool utilization và thời gian chờ tài nguyên.
- Queue depth, message age, consumer lag và dead-letter count.
- Retry rate, circuit breaker state và replication lag.
- Số thao tác thiếu/trùng và kết quả đối soát khi có thể đo tự động.

Xác minh metric có cập nhật trong khoảng thời gian mong đợi, có nhãn phân đoạn phù hợp và không bị thiếu dữ liệu. Nếu metric chỉ được lấy mẫu theo chu kỳ dài, nó có thể bỏ qua fault ngắn.

### 7.2. Logs

Log cần có timestamp, service, environment, severity, trace/correlation ID và operation ID phù hợp. Với fault injection, ghi target, cường độ, trigger, thời điểm có hiệu lực và thời điểm gỡ.

Kiểm tra log shipper, retention, quota và khả năng truy vấn. Nếu log bị sampling hoặc filtering, ghi rõ chính sách để người đọc hiểu giới hạn bằng chứng. Không ghi secret, token hoặc payload nhạy cảm vào log.

### 7.3. Distributed tracing

Trace giúp theo dõi request qua các dependency và tìm span chậm hoặc lỗi. Trước khi chạy, kiểm tra propagation của trace context qua HTTP/gRPC, message header và worker bất đồng bộ.

Xác minh sampling rate đủ để quan sát kịch bản, đặc biệt với request lỗi hoặc chậm. Nếu chỉ lấy mẫu ngẫu nhiên theo tỷ lệ thấp, một run ngắn có thể không giữ lại trace quan trọng. Có thể cấu hình tail-based sampling hoặc giữ trace lỗi theo chính sách của nền tảng.

### 7.4. Dashboard và alert

Dashboard nên có góc nhìn tổng thể và phân đoạn theo service, endpoint, vùng, tenant hoặc dependency quan trọng. Trước khi test, mở dashboard và xác nhận dữ liệu đang cập nhật.

Kiểm tra alert bằng cách xác minh rule, ngưỡng, routing và người nhận trong môi trường thử nghiệm. Nếu cần tạo tín hiệu kiểm tra, dùng một sự kiện an toàn được thiết kế trước; không tự tạo tải hoặc lỗi ngoài phạm vi chỉ để thử cảnh báo.

Một alert chỉ có giá trị khi nó đến đúng kênh trong thời gian chấp nhận được. Ghi thời gian từ lúc metric vượt ngưỡng đến lúc alert được phát và được nhìn thấy.

### 7.5. Đồng bộ thời gian

Các thành phần cần dùng nguồn thời gian đồng bộ để đối chiếu thứ tự sự kiện. Kiểm tra NTP hoặc cơ chế đồng bộ tương ứng, ghi timezone thống nhất và xác định độ lệch đồng hồ nếu có.

Để đo duration chính xác trong một tiến trình, dùng monotonic clock; để liên kết log giữa máy, dùng timestamp wall-clock đã đồng bộ. Nếu đồng hồ lệch, tính RTO hoặc thứ tự fault/alert có thể sai.

## 8. Kiểm tra phương án dừng và phục hồi trước khi bắt đầu

Một bài thử có fault chỉ sẵn sàng khi nhóm biết cách dừng nó và khôi phục môi trường. Không đợi đến lúc hệ thống suy giảm mới tìm lệnh dừng hoặc người có quyền rollback.

### 8.1. Stop conditions

Định nghĩa trước ngưỡng dừng, ví dụ:

- Error rate hoặc latency vượt giới hạn an toàn.
- Queue depth, message age hoặc pool utilization tăng đến mức có nguy cơ gây sự cố kéo dài.
- CPU, bộ nhớ, disk hoặc network chạm ngưỡng vận hành.
- Fault lan ra ngoài blast radius đã phê duyệt.
- Có dấu hiệu mất dữ liệu, ghi trùng hoặc split brain.
- Telemetry thiết yếu mất khiến không thể kiểm soát bài thử.
- Thời lượng tối đa hoặc RTO giới hạn đã đạt.

Các ngưỡng phải được định nghĩa theo môi trường và SLO, không sao chép máy móc từ ví dụ. Ghi rõ ai có quyền kích hoạt dừng và cơ chế dừng có hoạt động độc lập với thành phần đang thử hay không.

### 8.2. Kiểm tra rollback và recovery path

Trước khi bắt đầu, xác minh:

- Có thể gỡ fault hoặc khôi phục cấu hình ban đầu.
- Có quyền điều khiển routing hoặc failover khi cần.
- Có backup/snapshot hoặc dữ liệu thử có thể tái tạo.
- Có thể dừng load generator mà không phụ thuộc vào API đang lỗi.
- Có quy trình xử lý backlog, replay và dead-letter.
- Có phép đối soát dữ liệu sau phục hồi.
- Có người phụ trách và kênh liên lạc khi cần can thiệp.

Thực hiện kiểm tra dry-run cho lệnh dừng hoặc quy trình khôi phục nếu có thể, nhưng không gây lỗi thật ngoài phạm vi. Một kế hoạch chỉ tồn tại trên giấy chưa chứng minh được quyền truy cập và công cụ cần thiết đang hoạt động.

### 8.3. Xác định tiêu chí phục hồi ổn định

Phục hồi không chỉ là tiến trình chạy lại. Cần định nghĩa trạng thái ổn định: probe đầu-cuối thành công liên tục, error rate trở về ngưỡng, latency ổn định, backlog được xử lý, replica đồng bộ và dữ liệu đối soát đạt.

Đặt RTO/RPO mục tiêu trước khi chạy. Ghi mốc bắt đầu sự cố, thời điểm chức năng phục hồi ổn định và điểm dữ liệu khôi phục hợp lệ để tính kết quả thực tế.

## 9. Readiness gate: go/no-go

Một readiness gate tổng hợp giúp người phụ trách quyết định có bắt đầu run hay không. Mỗi mục nên có kết quả, nguồn bằng chứng, owner và ghi chú deviation.

| Nhóm | Điều kiện GO | Bằng chứng |
|---|---|---|
| Phạm vi | Đúng môi trường, tenant, endpoint và blast radius | Environment ID, allowlist, kế hoạch fault |
| Phiên bản | Ứng dụng và cấu hình khớp kế hoạch | Commit/image digest, config snapshot |
| Ứng dụng | Instance readiness đạt và giao dịch thử đầu-cuối thành công | Probe, smoke transaction |
| Dependency | Dependency bắt buộc và đường kết nối đúng trạng thái | Health/functional check, connection test |
| Capacity | Headroom đủ cho tải, fault và recovery; generator không bão hòa | Capacity snapshot, calibration result |
| Workload | Mix, rate, concurrency và thời lượng đã xác minh | Workload config và actual rate test |
| Dữ liệu | Dataset/snapshot đúng, toàn vẹn và có cách reset/đối soát | Dataset ID, checksum, reconciliation baseline |
| Observability | Metric/log/trace/dashboard/alert hoạt động | Telemetry sample, dashboard, alert test |
| Thời gian | Timestamp và trace context có thể liên kết | Clock offset check, sample trace |
| An toàn | Stop condition, rollback, owner và quyền dừng sẵn sàng | Runbook, access check, dry-run evidence |
| Phục hồi | RTO/RPO, backlog drain và tiêu chí ổn định đã định nghĩa | Recovery plan và data-check procedure |

Quyết định **GO** chỉ khi tất cả mục bắt buộc đạt và các deviation đã được đánh giá. Nếu thiếu telemetry thiết yếu, phạm vi chưa rõ hoặc không có cách dừng an toàn, chọn **NO-GO**, khắc phục rồi chạy lại preflight.

## 10. Ví dụ: readiness trước bài kiểm thử failover của Order Service

Giả sử nhóm muốn dừng một replica Order Service để kiểm tra routing sang replica còn lại và xác minh dữ liệu đơn hàng.

### 10.1. Chuẩn bị

1. Xác nhận cluster, namespace và tenant thử nghiệm.
2. Ghi image digest, cấu hình, replica count và vị trí node/zone.
3. Kiểm tra replica dự phòng readiness và đủ capacity nhận tải chuyển sang.
4. Xác nhận database và broker khỏe, replication lag trong giới hạn.
5. Nạp dataset thử, tạo operation ID và lưu số lượng đơn tham chiếu.
6. Hiệu chuẩn load generator ở request rate mục tiêu.
7. Kiểm tra dashboard availability, p95/p99, error rate, pool, queue và replica state.
8. Xác nhận trace context đi từ Gateway đến Order Service và database/broker.
9. Kiểm tra quyền dừng workload, gỡ fault và routing rollback.
10. Chạy giao dịch đầu-cuối baseline và lưu kết quả đối soát.

### 10.2. Quyết định bắt đầu

Chỉ bắt đầu khi replica dự phòng đã sẵn sàng, capacity còn đủ sau khi mất một replica, telemetry đang cập nhật và nhóm có thể dừng fault. Nếu generator chỉ phát được 60% request rate mục tiêu, run chưa đủ điều kiện để đánh giá failover dưới tải dự kiến.

### 10.3. Bằng chứng sau bài thử

Ghi thời điểm fault, phát hiện, routing chuyển, giao dịch đầu-cuối thành công ổn định và backlog được xử lý. Đối soát operation ID để tìm đơn thiếu/trùng; xác minh dữ liệu đã commit và message downstream. Tính RTO/RPO theo định nghĩa trong kế hoạch.

## 11. Mẫu preflight checklist có thể lưu cùng run

```yaml
readiness:
  environment:
    correct_target: true
    blast_radius_limited: true
    application_revision_verified: true
    config_snapshot_saved: true
  application:
    instances_ready: true
    end_to_end_smoke_passed: true
    baseline_stable: true
  dependencies:
    required_dependencies_checked: true
    database_read_write_verified: true
    broker_publish_consume_verified: true
    replica_lag_within_limit: true
  capacity:
    target_load: 200rps
    load_generator_calibrated: true
    resource_headroom_verified: true
    queue_and_pool_limits_recorded: true
  data:
    dataset_id: DATASET-REL-TEST-01
    integrity_check_passed: true
    baseline_reconciliation_saved: true
    cleanup_plan_ready: true
  observability:
    metrics_visible: true
    logs_queryable: true
    traces_correlated: true
    dashboards_current: true
    alerts_verified: true
    clock_sync_checked: true
  safety:
    stop_conditions_defined: true
    fault_rollback_verified: true
    load_generator_stop_available: true
    owner_and_escalation_known: true
  recovery:
    rto_target_defined: true
    rpo_target_defined: true
    backlog_reconciliation_ready: true
  decision: GO
```

Các giá trị `true`, ID dataset và tải trong ví dụ chỉ minh họa cấu trúc. Trong run thực tế, chỉ đánh dấu `true` khi có bằng chứng kiểm tra; nếu chưa kiểm tra hoặc không áp dụng, ghi trạng thái riêng như `NOT_CHECKED` hoặc `NOT_APPLICABLE` kèm lý do. Không đặt `decision: GO` mặc định trước khi hoàn thành gate.

## 12. Những sai lầm thường gặp

- **Chỉ kiểm tra liveness:** tiến trình sống nhưng chức năng và dependency chưa sẵn sàng.
- **Chỉ ping endpoint:** không chứng minh giao dịch đầu-cuối có thể hoàn tất.
- **Không xác minh đúng môi trường:** load generator có thể gửi tải nhầm endpoint hoặc tenant.
- **Bỏ qua dependency dùng chung:** môi trường test vẫn có thể ảnh hưởng quota hoặc tài nguyên của môi trường khác.
- **Chỉ xem CPU:** bỏ sót connection pool, worker, disk I/O, queue, quota và network saturation.
- **Không hiệu chuẩn load generator:** generator trở thành nút thắt và phát thiếu tải.
- **Dùng closed-loop mà không hiểu hệ quả:** tốc độ gửi giảm khi server chậm, làm nhẹ đi biểu hiện quá tải.
- **Dùng dataset quá nhỏ hoặc không nhất quán:** cache và query plan không đại diện cho vận hành.
- **Không lưu baseline dữ liệu:** khó phát hiện bản ghi thiếu/trùng sau failover.
- **Không kiểm tra telemetry trước fault:** đến lúc sự cố xảy ra mới phát hiện metric hoặc trace không hoạt động.
- **Không đồng bộ thời gian:** khó xác định thứ tự sự kiện và tính RTO.
- **Không kiểm tra đường dừng:** fault có thể tiếp tục dù bài test đã mất kiểm soát.
- **Đánh dấu phục hồi khi process vừa chạy lại:** bỏ qua backlog, consistency và giao dịch đầu-cuối.

## 13. Checklist hoàn thành

- [ ] Đã xác nhận đúng môi trường, phạm vi, tenant và blast radius.
- [ ] Đã kiểm tra phiên bản, cấu hình và trạng thái readiness của các instance.
- [ ] Đã chạy phép thử chức năng đầu-cuối trên đường đi quan trọng.
- [ ] Đã xác minh dependency bắt buộc, database, broker và replica.
- [ ] Đã đánh giá CPU, memory, connection, worker, storage, network, queue và quota.
- [ ] Đã kiểm tra headroom cho tải nền, fault và recovery.
- [ ] Đã hiệu chuẩn load generator và xác nhận mô hình workload phù hợp.
- [ ] Đã xác minh dataset, snapshot, tính toàn vẹn và kế hoạch reset/cleanup.
- [ ] Đã kiểm tra metric, log, trace, dashboard, alert và đồng bộ thời gian.
- [ ] Đã xác định stop condition, quyền dừng, rollback và owner.
- [ ] Đã định nghĩa tiêu chí phục hồi, backlog drain, RTO và RPO.
- [ ] Đã lưu kết quả readiness gate và chỉ bắt đầu khi các mục bắt buộc đạt.

Readiness là điều kiện để một bài kiểm thử bắt đầu với môi trường, tải, dữ liệu và khả năng quan sát đã được xác minh. Khi nhóm kiểm tra cả capacity của hệ thống lẫn load generator, xác nhận dữ liệu và telemetry, đồng thời chuẩn bị sẵn cách dừng và phục hồi, kết quả reliability testing sẽ có thể giải thích và tin cậy hơn.
