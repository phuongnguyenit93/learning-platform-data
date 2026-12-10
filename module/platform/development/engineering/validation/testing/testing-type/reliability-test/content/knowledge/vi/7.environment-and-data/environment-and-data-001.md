# Chọn môi trường cục bộ, tích hợp, staging hoặc diễn tập được phép

*Chương: Môi trường và dữ liệu*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy cần xác minh dịch vụ duy trì chất lượng khi tải thay đổi, process hoặc host gặp lỗi, dependency suy giảm, mạng gián đoạn và dữ liệu cần được khôi phục. Kết quả chỉ có giá trị khi môi trường thử nghiệm phù hợp với câu hỏi cần trả lời, có dữ liệu đại diện, có khả năng quan sát và nằm trong phạm vi được phép.

Không phải mọi bài kiểm thử đều cần chạy trên môi trường giống production. Kiểm tra logic xử lý lỗi có thể bắt đầu ở máy cục bộ; kiểm tra tương tác giữa các service cần môi trường tích hợp; đánh giá topology, autoscaling và failover thường cần staging có cấu hình gần production; còn diễn tập có tác động lớn phải được thực hiện trong phạm vi đã được phê duyệt với người vận hành và điều kiện dừng rõ ràng. Chọn môi trường sai có thể tạo kết quả đẹp nhưng không đại diện, hoặc gây ảnh hưởng ngoài dự kiến.

Bài học này trình bày cách chọn môi trường theo mục tiêu kiểm thử, đánh giá mức độ đại diện và cô lập, chuẩn bị dữ liệu, quản lý dependency, xác định quyền thực hiện và lưu bằng chứng để kết quả có thể tái lập.

## 1. Bắt đầu từ câu hỏi kiểm thử

Chọn môi trường sau khi xác định điều cần chứng minh. Tên môi trường như local, integration hay staging không tự cho biết nó phù hợp với mọi bài kiểm thử. Cần mô tả rõ fault, hành vi dịch vụ, phạm vi dữ liệu và bằng chứng cần thu thập.

Ví dụ, nếu mục tiêu là xác minh một hàm xử lý retry không tạo giao dịch trùng khi dependency trả timeout, môi trường local hoặc integration có thể đủ. Nếu mục tiêu là đo thời gian chuyển traffic giữa hai vùng, môi trường cần có topology và cơ chế điều phối tương ứng. Nếu mục tiêu là xác minh restore từ backup có đáp ứng RTO/RPO, cần có bản backup, storage, log và quy trình phục hồi giống đường đi dự kiến.

Trước khi chọn môi trường, trả lời các câu hỏi:

- Fault nào cần tạo hoặc quan sát: process crash, host loss, database failover, network partition, quota exhaustion hay data corruption?
- Hành vi nào cần xác minh: timeout, retry, circuit breaker, backpressure, failover, phục hồi dữ liệu hay tính nhất quán?
- Cần mô phỏng một thành phần hay cần topology nhiều node, nhiều zone hoặc nhiều region?
- Mức tải, kích thước dữ liệu và thời gian quan sát cần đạt là bao nhiêu?
- Dependency nào phải thật, dependency nào có thể mô phỏng?
- Dữ liệu có nhạy cảm hoặc có tác động nghiệp vụ không?
- Bài thử có thể gây gián đoạn hoặc thay đổi dữ liệu ở đâu?
- Ai có quyền cho phép, vận hành, dừng và xác nhận phục hồi?
- Cần loại bằng chứng nào để kết luận: metric, log, trace, transaction inventory, snapshot hay đối soát?

Một câu hỏi kiểm thử tốt có thể viết như sau:

> Trong môi trường staging có hai replica ứng dụng và database primary/standby, khi một replica ứng dụng bị dừng trong lúc tải đạt 80 request/giây, hệ thống có tiếp tục phục vụ luồng tạo đơn trong ngưỡng SLO, không tạo đơn trùng và trở lại capacity bình thường trong thời hạn đã đặt hay không?

Câu hỏi này nêu được môi trường, topology, fault, tải, luồng nghiệp vụ và kết quả cần kiểm chứng. Nếu chỉ viết “kiểm tra failover”, nhóm chưa biết cần chuẩn bị môi trường nào hoặc bằng chứng nào là đủ.

## 2. Các cấp môi trường và phạm vi phù hợp

### 2.1. Môi trường cục bộ (local)

Local là môi trường chạy trên máy của kỹ sư hoặc một sandbox cá nhân, thường dùng để phát triển và kiểm tra thành phần riêng lẻ.

Phù hợp với:

- Kiểm tra logic xử lý lỗi, timeout, retry và idempotency ở cấp thư viện hoặc service đơn.
- Tạo lỗi có thể kiểm soát như exception, process termination, dữ liệu đầu vào sai hoặc dependency giả lập.
- Kiểm tra parser, validator, state machine, logic khôi phục và xử lý message lặp.
- Phát triển script tạo dữ liệu thử nghiệm và công cụ đối soát.
- Kiểm tra nhanh một giả thuyết trước khi chuyển sang môi trường nhiều thành phần.

Giới hạn thường gặp:

- Không phản ánh đầy đủ topology, network path, storage hoặc scheduler của production.
- Tài nguyên máy cá nhân có thể khác xa host triển khai thật.
- Một process database đơn lẻ không đại diện cho replication, quorum hoặc failover.
- Tải cao có thể bị giới hạn bởi CPU, bộ nhớ và network của máy phát.
- Dependency giả lập có thể không phản ánh quota, latency, lỗi giao thức hoặc hành vi nhất quán của dịch vụ thật.

Local rất hữu ích để kiểm tra cơ chế và logic, nhưng không nên dùng kết quả local để tuyên bố đã xác minh failover đa vùng hoặc RTO/RPO của toàn hệ thống.

### 2.2. Môi trường tích hợp (integration)

Integration kết nối nhiều service và dependency để xác minh hợp đồng giao tiếp, luồng dữ liệu và tương tác giữa các thành phần.

Phù hợp với:

- Kiểm tra API giữa các service, database, cache và message broker.
- Xác minh timeout, retry, circuit breaker, fallback và xử lý trạng thái không xác định.
- Kiểm tra message redelivery, idempotency, ordering và dead-letter flow.
- Tạo latency hoặc lỗi tại một dependency trong khi quan sát service gọi nó.
- Đối soát dữ liệu xuyên service và xác minh event flow.
- Kiểm tra các thay đổi schema hoặc contract có ảnh hưởng đến nhiều thành phần.

Giới hạn thường gặp:

- Số node hoặc topology có thể nhỏ hơn production.
- Một số dependency vẫn là stub hoặc sandbox của nhà cung cấp.
- Dữ liệu và lưu lượng thường nhỏ, ít phản ánh cardinality và hot key.
- Không phải lúc nào cũng có quyền mô phỏng host loss, zone failure hoặc quota thật.
- Các service dùng chung có thể bị thay đổi bởi nhóm khác trong cùng môi trường.

Integration phù hợp để kiểm tra lỗi ở ranh giới giao tiếp và tính đúng đắn của luồng liên dịch vụ. Khi môi trường dùng chung, cần có namespace, tenant, queue, database schema hoặc định danh run riêng để tránh va chạm.

### 2.3. Môi trường staging

Staging là môi trường tiền production được cấu hình gần với cách hệ thống sẽ triển khai thực tế. Mức độ tương đồng có thể khác nhau giữa các tổ chức; cần đo và ghi rõ khác biệt thay vì chỉ dựa vào tên gọi.

Phù hợp với:

- Kiểm tra topology nhiều replica, load balancer, autoscaling và rolling deployment.
- Kiểm tra failover giữa node, availability zone hoặc region nếu staging có các failure domain tương ứng.
- Chạy load, stress và soak test ở mức tải đại diện.
- Kiểm tra backup/restore, replication lag và đối soát dữ liệu sau phục hồi.
- Xác minh monitoring, alert, runbook và quy trình điều phối.
- Đánh giá hành vi của ứng dụng với cấu hình, resource limit và dependency gần production.

Các khác biệt cần kiểm tra:

- Loại máy, CPU/memory limit, storage performance và network path.
- Số replica, vị trí triển khai và chính sách autoscaling.
- Database engine, phiên bản, cấu hình replication và connection limit.
- Cache, broker, quota và chính sách retry.
- Dung lượng, phân bố và tuổi dữ liệu.
- Scheduler, backup, cleanup và các tác vụ nền.
- Monitoring, sampling, alert routing và quyền vận hành.

Staging chỉ là đại diện tốt khi những đặc tính liên quan đến giả thuyết được giữ đủ gần production. Nếu staging có một database đơn trong khi production có primary/standby ở hai zone, bài test database failover trên staging không thể chứng minh failover production.

### 2.4. Môi trường diễn tập được phép

Một diễn tập được phép là hoạt động kiểm thử có phạm vi, chủ sở hữu, thời gian, đối tượng tác động và kế hoạch phục hồi được phê duyệt. Diễn tập có thể diễn ra trong staging hoặc một vùng production được kiểm soát tùy chính sách tổ chức. Điểm cốt lõi là quyền và giới hạn tác động được xác định trước.

Phù hợp với:

- Diễn tập quy trình xử lý incident và phối hợp giữa các nhóm.
- Kiểm tra runbook failover, chuyển vùng, restore hoặc chuyển traffic.
- Xác minh alert, paging, quyền truy cập và thứ tự ra quyết định.
- Kiểm tra cơ chế phục hồi có phụ thuộc thao tác của con người.
- Kiểm tra khả năng duy trì dịch vụ khi một failure domain được đưa ra khỏi phục vụ.
- Đánh giá quy trình đối soát và truyền thông sau sự cố.

Một diễn tập có tác động thật cần ghi rõ:

- Phạm vi service, tenant, region, node, dependency và dữ liệu được phép tác động.
- Thời gian bắt đầu/kết thúc và người chịu trách nhiệm.
- Fault nào được phép tạo, cường độ và thời lượng tối đa.
- Mức traffic và mức ảnh hưởng tối đa chấp nhận.
- Điều kiện dừng tự động và người có quyền dừng ngay.
- Cách gỡ fault, khôi phục cấu hình và xác minh dữ liệu.
- Đầu mối liên lạc và quy trình xử lý khi tác động vượt dự kiến.

Không được suy ra rằng có quyền truy cập môi trường đồng nghĩa có quyền inject lỗi. Quyền đọc, quyền triển khai, quyền thay đổi dữ liệu và quyền tạo fault là các quyền khác nhau. Chỉ thực hiện đúng hành động được cho phép trong phạm vi đã xác nhận.

## 3. Ma trận chọn môi trường theo mục tiêu

| Mục tiêu kiểm thử | Local | Integration | Staging | Diễn tập được phép |
|---|---|---|---|---|
| Logic retry và idempotency | Rất phù hợp | Phù hợp | Có thể xác nhận end-to-end | Không cần nếu chưa có câu hỏi vận hành |
| Timeout giữa service và dependency | Mô phỏng nhanh | Rất phù hợp | Xác minh với cấu hình gần production | Có thể cần nếu phụ thuộc bên ngoài |
| Message redelivery và ordering | Mô phỏng logic | Rất phù hợp | Xác minh với broker và topology thực tế | Có thể dùng để diễn tập vận hành |
| Process crash/restart | Rất phù hợp | Phù hợp | Xác minh điều phối và traffic | Dùng khi cần kiểm tra runbook thực tế |
| Host/node failure | Hạn chế | Hạn chế | Phù hợp nếu có nhiều node | Cần phạm vi được phép |
| Zone/region failover | Không đại diện | Thường không đủ | Phù hợp nếu topology tương ứng | Thường cần diễn tập có điều phối |
| Load/stress/soak | Chỉ cho thử nhỏ | Có giới hạn | Thường phù hợp nhất | Chỉ khi phạm vi và tải được phép |
| Backup/restore | Kiểm tra công cụ hoặc logic | Kiểm tra tích hợp | Kiểm tra quy trình gần production | Có thể cần diễn tập định kỳ |
| RTO/RPO end-to-end | Không đủ bằng chứng | Có thể kiểm tra một phần | Có thể đo trong topology phù hợp | Cần khi phải xác minh quy trình vận hành thực tế |
| Data corruption/reconciliation | Dữ liệu tổng hợp | Phù hợp cho luồng tích hợp | Phù hợp với bản sao dữ liệu an toàn | Cần kiểm soát chặt nếu tác động hệ thống thật |

Ma trận chỉ là hướng dẫn ban đầu. Chọn môi trường theo failure mode và bằng chứng cần thiết, không chọn chỉ theo độ tiện lợi. Nếu một môi trường không có topology hoặc dữ liệu cần thiết, hãy ghi rõ giới hạn của kết luận.

## 4. Đánh giá mức độ đại diện của môi trường

### 4.1. So sánh các thuộc tính ảnh hưởng kết quả

Một môi trường có thể giống production về phiên bản ứng dụng nhưng khác biệt lớn về database, dữ liệu hoặc network. Hãy lập bảng so sánh cho các thuộc tính liên quan đến bài kiểm thử.

| Thuộc tính | Câu hỏi đánh giá | Tác động nếu khác biệt |
|---|---|---|
| Build/runtime | Có cùng commit, runtime và thư viện không? | Khác hành vi lỗi hoặc hiệu năng |
| Topology | Số replica, zone, region và route có tương đương không? | Không kiểm tra được failover thật |
| Resource limit | CPU, memory, file descriptor, connection pool có gần nhau không? | Điểm saturation khác nhau |
| Storage | Loại volume, IOPS, latency và durability có tương đương không? | Kết quả ghi/restore không đại diện |
| Network | RTT, bandwidth, packet loss và DNS path có gần nhau không? | Không phản ánh timeout hoặc partition thực |
| Dependency | Phiên bản, quota, giới hạn và cấu hình có tương đương không? | Có thể bỏ sót lỗi phụ thuộc |
| Data profile | Dung lượng, cardinality, hot key và độ tuổi dữ liệu có đại diện không? | Query, cache và replication có hành vi khác |
| Traffic | Request mix, concurrency và burst có đại diện không? | SLI và throughput không thể so sánh |
| Operations | Alert, scheduler, backup, runbook có giống không? | Không xác minh được quy trình phục hồi |

Không nhất thiết mọi thuộc tính phải giống production. Hãy chọn những thuộc tính có quan hệ nhân quả với giả thuyết. Ví dụ, khi kiểm tra logic retry ở client, không cần mô phỏng đầy đủ nhiều region. Khi kiểm tra region failover, topology nhiều region là điều kiện cốt yếu.

### 4.2. Xếp hạng mức độ đại diện

Có thể đánh giá từng thuộc tính theo ba mức:

- **Tương đương:** thuộc tính liên quan được giữ cùng giá trị hoặc cùng hành vi với mục tiêu kiểm thử.
- **Đại diện có giới hạn:** khác biệt đã biết, có thể giải thích và không làm mất ý nghĩa của câu hỏi.
- **Không đại diện:** thiếu thành phần hoặc điều kiện cốt yếu để xác minh giả thuyết.

Ví dụ:

| Thuộc tính | Mức đánh giá | Ghi chú |
|---|---|---|
| Build ứng dụng | Tương đương | Cùng commit và runtime |
| Số replica | Đại diện có giới hạn | Staging có 2 replica, production có 6 |
| Database failover | Không đại diện | Staging chỉ có một instance |
| Request mix | Tương đương | Dùng cùng tỷ lệ đọc/ghi |
| Dung lượng dữ liệu | Đại diện có giới hạn | Chỉ có 30% quy mô production |
| Monitoring | Tương đương | Cùng metric và alert rule |

Với môi trường trong ví dụ, có thể kết luận về retry và hành vi hai replica dưới tải đã thử, nhưng không thể kết luận về database failover. Kết luận phải gắn với phần đã được xác minh.

### 4.3. Không suy rộng từ kết quả không tương đương

Nếu staging không có cùng số zone, không có quota thật hoặc dữ liệu nhỏ hơn nhiều, báo cáo cần ghi rõ. Không chuyển một kết quả “pass” thành tuyên bố toàn hệ thống đáp ứng SLO production nếu chưa có bằng chứng cho các failure domain quan trọng.

Khi không thể tạo môi trường đầy đủ, có thể chia giả thuyết thành các phần:

- Kiểm tra logic và xử lý lỗi ở local.
- Kiểm tra hợp đồng và luồng dữ liệu ở integration.
- Kiểm tra topology và capacity ở staging.
- Diễn tập failover hoặc restore có phạm vi được phép.
- Kết hợp bằng chứng từ các phần nhưng giữ rõ giới hạn của từng phần.

Cách chia này giúp tiến triển kiểm thử mà không đánh đồng các cấp bằng chứng.

## 5. Cô lập môi trường và giới hạn phạm vi tác động

### 5.1. Cô lập tài nguyên

Môi trường cần được cô lập đủ để một bài thử không ảnh hưởng workload ngoài phạm vi. Các biện pháp có thể gồm:

- Cluster, namespace hoặc project riêng.
- Tenant và tài khoản kiểm thử riêng.
- Database/schema, bucket, topic và queue riêng.
- Network policy hoặc security group giới hạn kết nối.
- Quota CPU, memory, storage, request và connection.
- Tên tài nguyên gắn run ID để dễ nhận diện và dọn dẹp.
- Giới hạn vùng triển khai và danh sách endpoint được phép tác động.

Cô lập không chỉ là tạo namespace. Nếu hai namespace vẫn dùng chung database, broker, node hoặc quota, fault injection có thể gây ảnh hưởng xuyên phạm vi. Hãy xác định các dependency dùng chung và cách giới hạn tải hoặc quyền truy cập đến chúng.

### 5.2. Cô lập dữ liệu

Dữ liệu thử nghiệm nên có định danh rõ, có thể tái tạo và có cách dọn dẹp. Dùng dữ liệu tổng hợp hoặc dữ liệu đã được xử lý phù hợp với chính sách bảo mật. Không sao chép dữ liệu nhạy cảm sang môi trường ít kiểm soát hơn chỉ để làm bộ dữ liệu giống production.

Một tập dữ liệu thử nghiệm nên ghi:

- Nguồn tạo dữ liệu và người chịu trách nhiệm.
- Schema và phiên bản.
- Dung lượng, số bản ghi và phân bố.
- Quy tắc ẩn danh hoặc tổng hợp.
- Snapshot, seed hoặc mã phiên tạo dữ liệu.
- Quyền đọc/ghi và thời hạn lưu giữ.
- Cách reset, xóa hoặc hủy dữ liệu sau thử nghiệm.

Nếu dùng dữ liệu đã ẩn danh, xác minh rằng các trường liên kết, phân bố và ràng buộc nghiệp vụ vẫn đủ để thử. Dữ liệu bị ẩn danh quá mức có thể làm mất quan hệ khóa, tính duy nhất hoặc phân bố hot key cần thiết cho bài kiểm thử.

### 5.3. Giới hạn blast radius

Blast radius là phạm vi hệ thống, người dùng hoặc dữ liệu có thể bị ảnh hưởng nếu fault lan rộng. Trước khi chạy, xác định:

- Thành phần được phép inject lỗi.
- Thành phần dùng chung có thể bị tác động gián tiếp.
- Số request, tenant hoặc node tối đa có thể chịu ảnh hưởng.
- Tốc độ tải tối đa và thời lượng tối đa.
- Ngưỡng kích hoạt dừng.
- Cách rollback hoặc gỡ injector.
- Người có quyền dừng và kênh liên lạc.

Bài kiểm thử độ tin cậy cần giới hạn fault theo một chiều tại một thời điểm nếu mục tiêu là hiểu nguyên nhân. Sau khi đã xác minh từng fault đơn, nhóm có thể thiết kế tình huống kết hợp có căn cứ và đánh giá blast radius trước.

## 6. Chọn dữ liệu phù hợp với môi trường

Dữ liệu quyết định nhiều hành vi về hiệu năng và độ tin cậy: query plan, cache hit rate, replication lag, queue backlog, transaction duration và khả năng đối soát.

### 6.1. Các lựa chọn dữ liệu

| Loại dữ liệu | Đặc điểm | Khi phù hợp | Giới hạn |
|---|---|---|---|
| Dữ liệu tổng hợp | Tạo từ quy tắc hoặc generator | Kiểm tra schema, tải, volume và tình huống biên | Có thể thiếu phân bố thực tế |
| Dữ liệu đã ẩn danh | Dựa trên cấu trúc dữ liệu thật, đã loại hoặc biến đổi trường nhạy cảm | Kiểm tra query, cardinality và luồng nghiệp vụ | Cần xác minh nguy cơ tái nhận diện và quan hệ dữ liệu |
| Snapshot staging | Trạng thái dữ liệu được tạo cho môi trường thử | Tái lập các lần chạy và restore | Có thể khác dữ liệu production |
| Fixture nhỏ | Tập bản ghi tối thiểu, có chủ đích | Kiểm tra logic, lỗi biên và invariant | Không đại diện cho tải hoặc quy mô lớn |
| Synthetic workload data | Sinh theo phân bố và hành vi mô phỏng | Load, stress, soak và fault injection | Chất lượng phụ thuộc mô hình sinh |

Chọn dữ liệu theo giả thuyết. Kiểm tra idempotency cần ID duy nhất và trường hợp lặp. Kiểm tra replication lag cần chuỗi cập nhật có thể xác định thứ tự. Kiểm tra data corruption cần checksum hoặc invariant để phát hiện sai lệch. Kiểm tra capacity cần volume và phân bố đủ đại diện.

### 6.2. Giữ phân bố dữ liệu đại diện

Không chỉ sao chép tổng số dòng. Hãy xem:

- Cardinality của khóa và tỷ lệ khóa nóng.
- Phân bố bản ghi theo tenant, vùng hoặc thời gian.
- Tỷ lệ đọc/ghi và kích thước payload.
- Tỷ lệ bản ghi mới/cũ và mức độ cập nhật.
- Độ sâu quan hệ giữa bảng hoặc đối tượng.
- Kích thước index và tỷ lệ cache hit.
- Số lượng message, partition và phân bố key.
- Các trường hợp dữ liệu hiếm nhưng quan trọng.

Một bảng thử có một triệu dòng phân bố đều có thể hoạt động khác bảng production cùng số dòng nhưng có một vài tenant chiếm phần lớn traffic. Dữ liệu cần đại diện cho hình dạng truy cập và quan hệ, không chỉ quy mô tổng.

### 6.3. Chuẩn hóa trạng thái trước mỗi lần chạy

Để so sánh control và treatment, hãy khôi phục cùng snapshot hoặc chạy cùng quy trình seed. Chuẩn hóa:

- Cache warm/cold.
- Queue depth và consumer offset.
- Replica lag ban đầu.
- Connection pool và trạng thái process.
- Scheduler và tác vụ nền.
- Database statistics hoặc trạng thái index khi có liên quan.
- Các transaction đang pending.
- Tập dữ liệu đối soát và mốc sequence ban đầu.

Nếu không thể reset trạng thái, ghi rõ khác biệt và đánh giá liệu nó có ảnh hưởng đến giả thuyết. Không âm thầm bỏ qua queue backlog hoặc cache state trước khi chạy.

## 7. Quản lý dependency thật, sandbox và stub

Một môi trường thử có thể kết hợp dependency thật, sandbox của nhà cung cấp, emulator hoặc stub. Mỗi lựa chọn cung cấp mức bằng chứng khác nhau.

### 7.1. Khi nào nên dùng dependency thật?

Dùng dependency thật trong môi trường thử nghiệm khi câu hỏi cần xác minh hành vi thực như:

- Replication, failover hoặc consistency.
- Connection limit và quota.
- Transaction commit, durability và lock behavior.
- Broker acknowledgement, redelivery và ordering.
- Latency, throughput hoặc giới hạn tài nguyên của dependency.

Cần đảm bảo dependency thật là instance hoặc tenant được phép thử, có dữ liệu riêng và có giới hạn tải. Một API production hoặc database dùng chung không tự động trở thành dependency thử nghiệm hợp lệ.

### 7.2. Khi nào dùng sandbox hoặc emulator?

Sandbox phù hợp khi nhà cung cấp có môi trường thử với contract tương tự nhưng dữ liệu và tác động được cô lập. Emulator có thể mô phỏng giao thức, trạng thái hoặc một số giới hạn để tạo điều kiện lặp lại.

Trước khi dùng, kiểm tra:

- Hành vi API và schema có tương thích không?
- Mã lỗi và retry semantics có giống không?
- Quota, latency và giới hạn kết nối có đại diện không?
- Cơ chế authentication, TLS và token expiry có được mô phỏng không?
- Sandbox có hỗ trợ trạng thái lỗi hoặc failover cần thiết không?

Sandbox thường không chứng minh được capacity, durability hoặc SLA của nhà cung cấp production. Báo cáo cần ghi rõ phần nào được mô phỏng.

### 7.3. Khi nào dùng stub?

Stub hoặc fake dependency hữu ích để kiểm tra logic của service gọi dependency, chẳng hạn trả timeout, lỗi 5xx, response sai schema hoặc latency theo kịch bản. Nó giúp tạo lỗi có thể tái lập và kiểm tra nhanh.

Tuy nhiên, stub thường không mô phỏng đầy đủ:

- Connection pool và hành vi socket thật.
- DNS, TLS, routing và network partition.
- Transaction commit không rõ trạng thái.
- Replication lag hoặc consistency.
- Quota, throttling và capacity.
- Failure mode nội bộ của dependency.

Do đó, stub phù hợp để kiểm tra logic phản ứng, còn integration/staging cần xác minh tương tác thực khi giả thuyết phụ thuộc vào giao thức hoặc hạ tầng.

### 7.4. Bảng lựa chọn dependency

| Dependency | Stub/fake | Sandbox/emulator | Instance thật trong môi trường thử |
|---|---|---|---|
| Database | Kiểm tra lỗi gọi và response | Kiểm tra một phần protocol | Transaction, replication, failover và restore |
| Cache | Miss, timeout, stale response | Một số hành vi cache | Eviction, capacity và persistence nếu có |
| Message broker | Publish/consume error logic | Protocol và một phần redelivery | Ordering, partition, acknowledgement và backlog |
| API ngoài | Timeout, 429, 5xx, schema | Contract và quota sandbox | Hành vi thật chỉ khi được phép và cần thiết |
| DNS/network | Không đủ để mô phỏng đường mạng | Mô phỏng một số lỗi | Kiểm tra routing, partition và TLS trong topology thực |

## 8. Chọn môi trường theo từng mục tiêu reliability test

### 8.1. Kiểm thử process crash và restart

Local phù hợp để xác minh ứng dụng xử lý shutdown, restart và request dang dở. Integration phù hợp để kiểm tra message redelivery hoặc request qua gateway. Staging phù hợp để xác minh readiness, load balancer, scheduler và rolling restart.

Bằng chứng cần có:

- Thời điểm process dừng và process mới sẵn sàng.
- Request/message đang xử lý có bị mất hoặc xử lý trùng không.
- Health và readiness thay đổi đúng.
- Traffic được chuyển khỏi instance lỗi.
- Luồng nghiệp vụ hoạt động lại và dữ liệu đúng.

### 8.2. Kiểm thử lỗi dependency

Integration thường là lựa chọn đầu tiên vì cần service và dependency giao tiếp thật hoặc qua sandbox. Staging phù hợp khi cần đánh giá pool, quota, autoscaling và circuit breaker gần production.

Bằng chứng cần có:

- Dependency latency/error và số lần retry.
- Pool wait, queue và saturation ở service gọi.
- Circuit breaker, fallback hoặc backpressure hoạt động đúng.
- Không có giao dịch mất/trùng.
- Luồng độc lập không bị ảnh hưởng ngoài ngưỡng.

### 8.3. Kiểm thử network fault

Local có thể dùng để kiểm tra client timeout logic. Integration có thể tạo latency hoặc packet loss trong network segment thử. Staging phù hợp để kiểm tra routing, DNS, TLS, nhiều node và partition.

Bằng chứng cần có:

- RTT, packet loss, retransmission và DNS/TLS error.
- Deadline và retry behavior.
- Quorum, leader state và split-brain prevention nếu có.
- Kết quả nghiệp vụ trong thời gian partition.
- Thời gian đồng bộ và phục hồi sau khi kết nối trở lại.

### 8.4. Load, stress và soak test

Staging thường phù hợp hơn vì cần resource limit, topology và dependency gần production. Local chỉ phù hợp cho kiểm tra nhanh hoặc benchmark thành phần nhỏ; kết quả không đại diện năng lực toàn dịch vụ.

Bằng chứng cần có:

- Load profile dự kiến và thực tế.
- Request sent/received/completed.
- p50/p95/p99, error rate và throughput.
- CPU, memory, I/O, connection pool và queue.
- Xu hướng tài nguyên qua nhiều cửa sổ soak.
- Trạng thái backlog và tài nguyên sau khi giảm tải.

### 8.5. Failover và khôi phục dữ liệu

Staging cần có topology dự phòng, backup và log phù hợp để thử quy trình. Diễn tập được phép có thể cần thiết khi xác minh phối hợp vận hành hoặc khả năng chuyển vùng thực tế.

Bằng chứng cần có:

- Timeline fault, detection, decision, failover/restore và service restored.
- Replica state, transaction sequence hoặc log position.
- RTO/RPO quan sát.
- Giao dịch đã xác nhận bị mất, trùng hoặc pending.
- Invariant, checksum và đối soát sau khôi phục.
- Backlog clearance và trạng thái fully recovered.

## 9. Quyền thực hiện và quy trình phê duyệt

Mức tác động càng lớn, yêu cầu về phạm vi và điều phối càng chặt. Trước khi chạy, cần xác định quyền theo từng loại hành động.

| Hành động | Câu hỏi quyền cần xác nhận |
|---|---|
| Đọc metric/log/trace | Người thực hiện có quyền xem dữ liệu và phạm vi đó không? |
| Tạo dữ liệu thử | Dataset, tenant và dung lượng có được phép không? |
| Tăng tải | Có giới hạn request, thời lượng và tài nguyên được duyệt không? |
| Dừng process/node | Có quyền tác động đúng instance hoặc failure domain không? |
| Inject network fault | Network scope, route và endpoint có được cho phép không? |
| Thay đổi dependency | Instance/quota nào được phép thay đổi và ai chịu trách nhiệm? |
| Restore/rollback | Có backup, runbook, người xác nhận và kế hoạch khôi phục không? |
| Diễn tập có ảnh hưởng thật | Có phê duyệt, cửa sổ thời gian, thông báo và stop authority không? |

Phê duyệt nên nêu rõ đối tượng, hành động, thời gian, giới hạn và người chịu trách nhiệm. Một quyền chung như “được dùng staging” không đồng nghĩa được phép dừng mọi node hoặc làm cạn mọi dependency trong staging.

Nếu cần diễn tập production hoặc hệ thống dùng chung, phải tuân theo quy trình phê duyệt của tổ chức. Chỉ thực hiện khi phạm vi, người điều phối, điều kiện dừng và kế hoạch phục hồi đã được xác nhận. Nếu thiếu một trong các điều kiện thiết yếu, chuyển kịch bản sang môi trường an toàn hơn hoặc thu hẹp mục tiêu kiểm thử.

## 10. Điều kiện dừng và kế hoạch phục hồi

Mỗi bài kiểm thử cần có điều kiện dừng trước khi inject lỗi hoặc tăng tải. Điều kiện phải quan sát được và gắn với hành động cụ thể.

Ví dụ:

- Error rate vượt ngưỡng an toàn đã thống nhất.
- Latency của luồng quan trọng vượt giới hạn trong cửa sổ xác định.
- Tài nguyên tiến gần giới hạn có thể làm ảnh hưởng workload khác.
- Queue hoặc backlog tăng vượt ngưỡng và không có dấu hiệu ổn định.
- Dữ liệu thử nghiệm xuất hiện mất, trùng hoặc sai lệch ngoài phạm vi dự kiến.
- Telemetry mất khiến người vận hành không thể quan sát tác động.
- Fault lan sang dependency hoặc tenant không thuộc phạm vi.
- Injector hoặc công cụ điều phối không còn khả năng dừng có kiểm soát.

Kế hoạch phục hồi cần chỉ rõ:

1. Cách tắt hoặc gỡ fault injector.
2. Cách đưa cấu hình và route về trạng thái ban đầu.
3. Cách khởi động hoặc failback component nếu được phép.
4. Cách kiểm tra queue, replica và connection pool.
5. Cách đối soát dữ liệu và xử lý giao dịch pending.
6. Cách xác nhận service restored và fully recovered.
7. Người xác nhận hoàn tất và cách lưu timeline.

Không bắt đầu bài thử nếu chưa biết cách dừng hoặc chưa có bằng chứng rằng có thể phục hồi trạng thái ban đầu trong phạm vi được phép.

## 11. Hồ sơ môi trường và bằng chứng cần lưu

Mỗi lần chạy nên có một hồ sơ mô tả đủ để người khác hiểu kết quả được tạo ra trong điều kiện nào.

### 11.1. Metadata môi trường

- Environment ID và run ID.
- Build, commit, runtime và schema version.
- Cấu hình ứng dụng, feature flag và resource limit.
- Topology, số replica, zone/region và dependency.
- Dataset, snapshot/seed, dung lượng và phân bố.
- Load profile, request mix và thời gian chạy.
- Công cụ tạo tải, injector và phiên bản.
- Người vận hành, người phê duyệt và phạm vi được phép.
- Thời điểm bắt đầu/kết thúc, điều kiện dừng và sự kiện ngoài dự kiến.

### 11.2. Bằng chứng kỹ thuật

| Bằng chứng | Nội dung |
|---|---|
| Metrics | SLI, latency percentile, error rate, throughput, resource utilization |
| Logs | Process event, dependency error, restart, failover và operator action |
| Traces | Đường đi request qua service và dependency |
| Infrastructure events | Node condition, scheduling, network, storage và autoscaling |
| Data evidence | Transaction ID, checksum, invariant, replication position và reconciliation |
| Experiment artifacts | Run ID, load profile, fault parameters, config snapshot và kết quả |

Nên lưu dữ liệu thô hoặc truy vấn có thể tái lập cùng với ảnh chụp dashboard. Một ảnh dashboard đơn lẻ thường không đủ để tính lại percentile, xác minh mẫu số hoặc đối soát giao dịch.

## 12. Mẫu quyết định chọn môi trường

Mẫu sau giúp ghi rõ vì sao một môi trường được chọn và giới hạn kết luận:

~~~yaml
experiment:
  id: "<experiment-id>"
  service: "<service-name>"
  objective: "<reliability question>"
  failure_scenario: "<fault or recovery scenario>"

environment_decision:
  selected_type: "local | integration | staging | permitted_exercise"
  environment_id: "<environment-id>"
  rationale: "<why this environment is suitable>"
  approval_reference: "<approval or policy reference>"
  owner: "<responsible team/person>"
  allowed_scope:
    services: ["<service>"]
    nodes_or_zones: ["<node or zone>"]
    tenants_or_datasets: ["<test tenant or dataset>"]
  prohibited_scope: ["<shared or out-of-scope resource>"]

representativeness:
  build_runtime: "<equivalent or difference>"
  topology: "<equivalent or difference>"
  resource_limits: "<equivalent or difference>"
  dependencies: "<real, sandbox, emulator or stub>"
  data_profile: "<snapshot, synthetic profile or fixture>"
  workload: "<rate, concurrency and request mix>"
  known_gaps: ["<gap and effect on conclusion>"]

data_controls:
  source: "<synthetic, anonymized or approved snapshot>"
  schema_version: "<version>"
  seed_or_snapshot: "<identifier>"
  initial_state: "<cache, queue, replica and pending work>"
  cleanup_method: "<approved cleanup procedure>"

safety:
  max_load: "<limit>"
  max_fault_duration: "<limit>"
  stop_conditions: ["<observable condition>"]
  stop_authority: "<person or role>"
  recovery_runbook: "<reference>"
  data_reconciliation: "<method>"

evidence:
  run_id: "<unique-run-id>"
  metrics: ["<metric references>"]
  logs_traces: ["<log or trace references>"]
  infrastructure_events: ["<event references>"]
  result_limitations: ["<what this environment cannot prove>"]
~~~

Mọi placeholder cần được thay bằng thông tin thực tế. Nếu không có phê duyệt hoặc không có quyền tác động, không ghi giả định rằng hành động đã được cho phép.

## 13. Ví dụ chọn môi trường cho một kịch bản

Giả sử nhóm muốn xác minh dịch vụ đơn hàng xử lý được database latency mà không tạo đơn trùng và không làm ảnh hưởng luồng đọc sản phẩm.

Có thể chia công việc thành các lần kiểm thử:

| Giai đoạn | Môi trường | Câu hỏi | Bằng chứng |
|---|---|---|---|
| Logic ban đầu | Local | Retry có giới hạn và idempotency có hoạt động không? | Unit/integration test, trạng thái giao dịch |
| Tương tác dependency | Integration | Timeout, pool wait và circuit breaker có phản ứng đúng không? | Trace, metric dependency, duplicate check |
| Tải và capacity | Staging | Ở tải đại diện, latency có lan sang luồng đọc không? | p95/p99, throughput, pool, resource |
| Diễn tập phục hồi | Staging hoặc diễn tập được phép | Khi database chuyển đổi, RTO/RPO và đối soát có đạt không? | Timeline, LSN, probe, transaction reconciliation |

Trong ví dụ này, local giúp phát hiện lỗi logic nhanh; integration xác minh hợp đồng thực; staging xác minh tải và topology; diễn tập xác minh runbook và phục hồi. Không dùng kết quả local để tuyên bố database failover đạt RTO/RPO.

## 14. Những sai lầm thường gặp

- **Chọn môi trường theo tên:** mặc định staging luôn giống production. Hãy so sánh topology, tài nguyên, dependency và dữ liệu liên quan.
- **Dùng local để kết luận failover đa vùng:** local không có failure domain cần thiết. Hãy chuyển bài thử sang môi trường có topology tương ứng.
- **Dùng dependency stub để chứng minh durability:** stub chỉ kiểm tra logic phản ứng. Hãy dùng dependency thật trong môi trường thử khi cần kiểm tra commit, replication hoặc restore.
- **Dùng dữ liệu nhỏ và đơn giản cho load test:** bỏ qua hot key, cardinality và quan hệ dữ liệu. Hãy tạo profile gần với hành vi thực.
- **Đưa dữ liệu nhạy cảm sang môi trường ít kiểm soát:** tăng rủi ro lộ dữ liệu. Dùng dữ liệu tổng hợp hoặc đã xử lý theo chính sách.
- **Coi quyền truy cập là quyền inject fault:** quyền đọc hoặc deploy không tự cấp quyền dừng node, thay route hay tạo tải lớn. Xác nhận đúng quyền cho từng hành động.
- **Không cô lập dependency dùng chung:** lỗi ở test có thể làm ảnh hưởng nhóm khác. Xác định blast radius và giới hạn tài nguyên.
- **Không chuẩn hóa trạng thái ban đầu:** cache, queue hoặc replica lag khác nhau làm sai lệch kết quả. Ghi và tái tạo snapshot/state.
- **Không có đường dừng và phục hồi:** fault tiếp tục sau khi người vận hành mất kiểm soát. Kiểm tra injector và runbook trước khi chạy.
- **Suy rộng kết quả vượt bằng chứng:** một test pass ở staging không chứng minh toàn bộ production. Ghi rõ điều kiện và khoảng trống của môi trường.
- **Không lưu metadata và run ID:** không thể tái lập kết quả. Lưu cấu hình, dataset, tải, fault và artifact cùng phiên chạy.

## 15. Checklist trước khi bắt đầu

- [ ] Câu hỏi kiểm thử, fault và failure cần xác minh đã được mô tả.
- [ ] Môi trường được chọn có topology và dependency phù hợp với giả thuyết.
- [ ] Khác biệt với production đã được ghi và đánh giá ảnh hưởng.
- [ ] Phạm vi, tenant, node, dependency và dữ liệu được phép đã xác định.
- [ ] Quyền đọc, ghi, triển khai và inject fault được xác nhận riêng.
- [ ] Dữ liệu tổng hợp, ẩn danh hoặc snapshot có nguồn và phiên bản rõ.
- [ ] Cache, queue, replica và trạng thái ban đầu có thể tái lập.
- [ ] Load profile và năng lực máy phát tải đã được xác minh.
- [ ] Metrics, logs, traces và đồng bộ thời gian sẵn sàng.
- [ ] Blast radius, ngưỡng dừng và người có quyền dừng đã được xác định.
- [ ] Runbook gỡ fault, rollback và phục hồi đã được kiểm tra.
- [ ] Có phương pháp đối soát dữ liệu sau thử nghiệm.
- [ ] Run ID và metadata được lưu cùng bằng chứng.
- [ ] Giới hạn kết luận theo môi trường đã được ghi rõ.

Chọn đúng môi trường giúp kiểm thử độ tin cậy tạo ra bằng chứng có thể tin cậy và không vượt quá phạm vi được phép. Local phù hợp để xác minh logic, integration để kiểm tra tương tác, staging để đánh giá topology và tải gần production, còn diễn tập được phép để xác minh quy trình vận hành có tác động thực tế. Khi kết hợp lựa chọn môi trường với dữ liệu đại diện, cô lập, quyền thực hiện, điều kiện dừng và đối soát sau phục hồi, nhóm có thể đưa ra kết luận rõ ràng về những gì đã được kiểm chứng và những gì vẫn cần thử thêm.
