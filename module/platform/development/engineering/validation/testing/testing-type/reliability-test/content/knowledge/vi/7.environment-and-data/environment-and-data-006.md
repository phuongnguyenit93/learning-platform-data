# Ghi giới hạn của môi trường thu nhỏ so với hệ thống mục tiêu

## Mục tiêu

Kiểm thử độ tin cậy thường được thực hiện trong môi trường nhỏ hơn hệ thống mục tiêu để giảm chi phí, kiểm soát rủi ro và cho phép lặp lại thí nghiệm. Môi trường thu nhỏ có thể chỉ gồm một phần số instance, dung lượng dữ liệu, lưu lượng, vùng triển khai hoặc dependency. Điều đó hữu ích cho việc kiểm tra logic và một số hành vi lỗi, nhưng kết quả không tự động đại diện cho hệ thống sản xuất.

Một bài kiểm thử có thể đạt trong staging nhưng vẫn thất bại khi triển khai thực tế vì số kết nối đồng thời lớn hơn, phân bố dữ liệu khác, network latency cao hơn, replica lag tăng, queue partition bị lệch hoặc một failure domain chung bị ảnh hưởng. Nếu báo cáo không ghi rõ các khác biệt này, người đọc có thể suy rộng kết quả vượt quá bằng chứng.

Bài học này thuộc chương **Môi trường và dữ liệu** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách:

- So sánh môi trường thu nhỏ với hệ thống mục tiêu theo các chiều kiến trúc, tài nguyên, dữ liệu, tải và vận hành.
- Ghi lại khác biệt, giả định và giới hạn của từng phép thử.
- Xác định điều gì có thể kết luận, điều gì chỉ là tín hiệu tham khảo và điều gì chưa được kiểm chứng.
- Tránh ngoại suy tuyến tính sai từ môi trường nhỏ sang hệ thống lớn.
- Thiết kế thử nghiệm bổ sung hoặc bằng chứng thay thế cho những giới hạn không thể tái tạo.
- Liên kết giới hạn môi trường với SLI/SLO, fault injection, failover, RTO/RPO và rủi ro còn lại.

## 1. Vì sao môi trường thu nhỏ không đại diện hoàn toàn cho hệ thống mục tiêu

Môi trường thu nhỏ thường giữ lại một phần kiến trúc hoặc chức năng của hệ thống mục tiêu, nhưng giảm quy mô để phù hợp với năng lực thử nghiệm. Ví dụ:

- Hệ thống mục tiêu chạy 30 application instance, môi trường thử chỉ có 3.
- Production triển khai ở 3 availability zone, staging chỉ có 1 zone.
- Database mục tiêu chứa hàng terabyte dữ liệu, dataset thử chỉ có vài chục gigabyte.
- Hệ thống mục tiêu có hàng nghìn kết nối đồng thời, môi trường thử chỉ tạo vài trăm.
- Production dùng dịch vụ ngoài thật, staging thay bằng mock.
- Hệ thống mục tiêu có nhiều tenant và phân bố tải không đồng đều, môi trường thử chỉ dùng một tenant tổng hợp.

Những thay đổi này có thể ảnh hưởng đến kết quả theo cách phi tuyến. Tăng số instance không nhất thiết làm throughput tăng cùng tỷ lệ vì có thể xuất hiện contention ở database, lock, network hoặc một dependency dùng chung. Giảm số partition có thể làm thay đổi phân bố message và hành vi rebalance. Dataset nhỏ có thể nằm hoàn toàn trong cache, trong khi production thường xuyên đọc dữ liệu lạnh từ storage.

Cần phân biệt ba loại đại diện:

- **Đại diện chức năng:** các thành phần và luồng nghiệp vụ cần kiểm tra có tồn tại và hoạt động tương tự.
- **Đại diện cấu hình:** phiên bản, tham số, giới hạn và cơ chế điều phối tương đương hệ thống mục tiêu.
- **Đại diện quy mô và hành vi:** tải, dữ liệu, concurrency, topology và failure domain đủ gần để kết quả có thể áp dụng cho câu hỏi đang xét.

Một môi trường có thể đại diện chức năng tốt nhưng đại diện quy mô kém. Ví dụ, staging có đủ API, database và queue để kiểm tra idempotency, nhưng không đủ số partition hoặc volume để kết luận về throughput tối đa của production.

Vì vậy, không nên gắn nhãn chung chung “staging giống production”. Hãy nêu rõ giống ở chiều nào, khác ở chiều nào và khác biệt đó giới hạn kết luận ra sao.

## 2. Lập bảng so sánh môi trường thử và hệ thống mục tiêu

Trước khi thiết kế bài kiểm thử, lập bảng so sánh các thuộc tính có thể ảnh hưởng đến kết quả. Dùng số liệu hoặc cấu hình thực tế nếu có; nếu chưa biết, ghi rõ là chưa xác minh.

| Chiều so sánh | Hệ thống mục tiêu | Môi trường thu nhỏ | Ảnh hưởng cần đánh giá |
|---|---|---|---|
| Số instance | Ví dụ 30 | Ví dụ 3 | Capacity, load balancing, mất node |
| Failure domain | 3 zone, nhiều rack | 1 zone | Không thể chứng minh chịu lỗi zone |
| CPU và bộ nhớ | Instance lớn, giới hạn riêng | Instance nhỏ hơn | Throughput, GC, saturation |
| Database | Nhiều node, dữ liệu lớn | Một primary và một replica nhỏ | Lock, I/O, replication lag |
| Queue/broker | Nhiều broker và partition | Ít broker/partition | Fan-out, rebalance, throughput |
| Network | Nhiều vùng, nhiều hop | Cùng một mạng nội bộ | RTT, packet loss, DNS và routing |
| Dataset | Dữ liệu lớn, skew thực tế | Dataset tổng hợp nhỏ | Cache hit, index, query plan |
| Workload | Nhiều tenant, burst và giờ cao điểm | Tải cố định | Concurrency, fairness, autoscaling |
| Dependency ngoài | Nhà cung cấp thật | Mock hoặc sandbox | Latency, rate limit, semantics lỗi |
| Quan sát | Pipeline telemetry production | Pipeline thử nghiệm | Sampling, retention và độ đầy đủ |
| Vận hành | On-call, runbook, automation | Thao tác thủ công | Detection, response và recovery time |

Bảng so sánh cần đi cùng nguồn bằng chứng: manifest triển khai, cấu hình runtime, thống kê workload đã tổng hợp, mô tả topology, metric vận hành hoặc kết quả diễn tập. Không nên điền số ước lượng như thể đó là cấu hình đã xác nhận.

### Phân loại khác biệt

Có thể phân loại khác biệt theo mức ảnh hưởng:

- **Không ảnh hưởng tới câu hỏi đang thử:** khác biệt tồn tại nhưng không tác động đến hành vi được đo. Cần nêu lý do.
- **Có thể kiểm soát:** khác biệt có thể được bù bằng cấu hình, workload hoặc phép thử riêng.
- **Giới hạn kết luận:** khác biệt khiến kết quả chỉ áp dụng trong môi trường thu nhỏ.
- **Chặn phép thử:** thiếu thành phần hoặc điều kiện thiết yếu khiến phép thử không trả lời được câu hỏi.

Ví dụ, một bài test kiểm tra cách API phân loại response sai schema có thể không cần đủ 30 instance. Nhưng bài test xác minh khả năng chịu mất một availability zone không thể kết luận từ môi trường chỉ có một zone.

## 3. So sánh kiến trúc và topology

Topology ảnh hưởng trực tiếp đến đường đi của request, phạm vi lỗi và cơ chế dự phòng. Cần ghi rõ những khác biệt sau:

- Số instance và cách phân bố instance.
- Số zone, region, rack hoặc failure domain.
- Số database node, replica và cách bầu chọn primary.
- Số broker, partition, consumer group và worker.
- Load balancer, ingress, service mesh và DNS.
- Đường mạng giữa các thành phần và dependency ngoài.
- Cách lưu session, cache và trạng thái dùng chung.
- Cơ chế autoscaling và điều kiện scale-in/scale-out.

### Tác động của việc giảm số node

Khi production có nhiều node nhưng môi trường thử chỉ có một hoặc hai node, một số hành vi không thể tái hiện đầy đủ:

- Mất một node có thể làm mất toàn bộ capacity thay vì chỉ giảm một phần.
- Không có đủ node để kiểm tra quorum hoặc bầu chọn leader như production.
- Rebalance partition có thể không xảy ra hoặc xảy ra theo cách khác.
- Load balancer có ít lựa chọn và phân phối traffic khác.
- Các node có thể cùng nằm trên một host hoặc zone, tạo lỗi chung.
- Một node còn lại có thể không đủ năng lực chịu tải sau failover.

Ví dụ, production có 6 worker và mỗi worker xử lý 100 task/giây. Staging có 2 worker và mỗi worker xử lý 100 task/giây. Dừng một worker ở staging làm mất 50% capacity, trong khi dừng một worker trong production chỉ làm mất khoảng 16,7% capacity nếu tải phân bố đều và các worker còn lại có đủ headroom. Hai phép thử không thể được diễn giải giống nhau.

### Tác động của failure domain

Nếu production phân bố qua ba zone nhưng staging chỉ chạy trong một zone, staging có thể kiểm tra process failure hoặc instance failure nhưng không thể chứng minh khả năng chịu mất zone. Mô phỏng tắt một pod không tương đương mất toàn bộ network, storage và control plane của zone đó.

Báo cáo cần ghi chính xác fault được tạo ở lớp nào:

- Dừng process.
- Dừng container hoặc virtual machine.
- Mất kết nối một subnet.
- Mất một zone.
- Mất một region.
- Mất control plane hoặc dịch vụ dùng chung.

Không được dùng kết quả của fault ở lớp thấp để tuyên bố đã kiểm chứng fault ở lớp cao hơn.

## 4. So sánh tài nguyên và năng lực xử lý

Môi trường nhỏ thường dùng CPU, bộ nhớ, storage và network thấp hơn. Điều này ảnh hưởng không chỉ throughput mà còn cách hệ thống bộc lộ lỗi.

### CPU và bộ nhớ

CPU quota nhỏ có thể tạo throttling khác với production. Số core ít làm thay đổi mức song song, scheduling và garbage collection. Heap nhỏ có thể làm GC xảy ra thường xuyên hơn; heap lớn có thể giữ nhiều dữ liệu và làm tăng thời gian pause khi thu gom.

Khi so sánh, ghi:

- Số core và CPU quota thực tế.
- CPU request/limit và mức throttling.
- Dung lượng RAM, heap, native memory và container limit.
- Runtime, phiên bản JVM hoặc runtime khác và cấu hình GC.
- Số thread, worker và connection pool.
- Mức sử dụng CPU/memory trước, trong và sau workload.

Không nên chỉ so sánh phần trăm CPU. 70% của 2 vCPU khác 70% của 32 vCPU về năng lực tuyệt đối. Đồng thời, tăng CPU không luôn giải quyết bottleneck nếu hệ thống đang chờ I/O hoặc lock.

### Storage và I/O

Storage nhỏ có thể có loại thiết bị, IOPS, throughput và latency khác production. Dataset nhỏ có thể nằm trong cache hệ điều hành, trong khi production phải đọc từ đĩa. Database trên môi trường thử có thể không gặp contention hoặc checkpoint pressure như hệ thống lớn.

Cần ghi:

- Loại storage và giới hạn IOPS/throughput.
- Dung lượng và mức sử dụng.
- Latency đọc/ghi và queue depth.
- Kích thước dataset, index và transaction log.
- Backup, compaction, vacuum hoặc checkpoint behavior.
- Cách storage được chia sẻ giữa các instance.

### Network

Network latency và bandwidth ảnh hưởng đến request fan-out, replication, quorum và timeout. Một môi trường cùng host có thể có RTT rất thấp, không thể đại diện cho các lời gọi liên vùng.

Ghi nhận:

- RTT giữa các thành phần.
- Bandwidth và giới hạn egress/ingress.
- Packet loss, retransmission và connection reset.
- DNS lookup và thời gian thiết lập kết nối.
- Network policy, proxy, service mesh và TLS overhead.
- Cách mô phỏng latency hoặc packet loss nếu không có topology thật.

Nếu không tái tạo được network path, có thể thêm độ trễ có kiểm soát để kiểm tra một giả thuyết cụ thể. Tuy nhiên, latency injection không mô phỏng đầy đủ mọi đặc tính của một mạng liên vùng, như routing convergence, DNS failover, congestion hoặc lỗi control plane.

## 5. Ghi giới hạn của workload và concurrency

Tải trong môi trường thu nhỏ thường bị giới hạn bởi generator, số client, network hoặc năng lực hạ tầng. Cần ghi cả tải dự kiến và tải thực sự đạt được.

Các thuộc tính quan trọng:

- Request/giây và task/giây.
- Số phiên và số kết nối đồng thời.
- Tỷ lệ đọc/ghi và phân bố endpoint.
- Payload size và phân bố dữ liệu.
- Burst, spike, ramp-up và ramp-down.
- Think time hoặc thời gian giữa các thao tác người dùng.
- Số tenant, mức skew giữa tenant và partition.
- Retry do client hoặc service tạo ra.
- Tải nền từ backup, batch và tác vụ định kỳ.

### Vì sao giảm concurrency có thể làm thay đổi hành vi

Concurrency ảnh hưởng đến contention, lock, connection pool, queue và scheduler. Một bài test có throughput giống production nhưng concurrency thấp có thể không tạo ra cùng mức tranh chấp tài nguyên.

Ví dụ, 1.000 request/giây có thể được tạo từ 100 client liên tục hoặc từ 10.000 người dùng với thời gian suy nghĩ khác nhau. Hai workload có cùng throughput nhưng khác số kết nối mở, burst, thời gian chờ và áp lực lên connection pool.

### Generator cũng là một giới hạn

Nếu load generator không đủ CPU hoặc network, nó có thể trở thành bottleneck. Khi đó, throughput quan sát được phản ánh năng lực generator chứ không phải hệ thống mục tiêu.

Cần đo:

- CPU, memory và network của generator.
- Số request đã lên lịch, đã gửi và nhận phản hồi.
- Queue chờ phía generator.
- Connection reuse và giới hạn socket.
- Error do generator phát sinh.
- Độ lệch giữa tải dự kiến và tải thực tế.

Nếu generator không đạt mức tải đã định, bài test không thể kết luận hệ thống chịu được mức tải đó. Báo cáo cần ghi mức tải thực sự đạt và lý do chênh lệch.

## 6. So sánh dữ liệu thử với dữ liệu mục tiêu

Kích thước dữ liệu không phải yếu tố duy nhất. Phân bố, độ skew, tính mới, mức độ truy cập và quan hệ giữa các bảng có thể thay đổi query plan, cache hit ratio, lock và replication.

### Các thuộc tính dữ liệu cần ghi

| Thuộc tính | Ví dụ cần ghi | Tác động có thể có |
|---|---|---|
| Tổng dung lượng | GB/TB, số bản ghi | Index, storage và scan |
| Phân bố kích thước | Bản ghi nhỏ/lớn, payload dài | Memory, network và serialization |
| Skew | Một tenant hoặc partition chiếm phần lớn traffic | Hot key, lock và hotspot |
| Cardinality | Số giá trị khác nhau của trường | Index và query selectivity |
| Quan hệ | Số bản ghi con trên mỗi bản ghi cha | Join và cascade |
| Tuổi dữ liệu | Mới, cũ, lịch sử | Cache, partition và retention |
| Tỷ lệ đọc/ghi | Đọc, insert, update, delete | Lock, log và replication |
| Tính nhất quán | Trạng thái giữa nguồn và replica | Đọc cũ và reconciliation |
| Mẫu truy cập | Hot set, cold set, truy cập tuần tự/ngẫu nhiên | Cache hit và I/O |

Dataset nhỏ có thể khiến toàn bộ dữ liệu nằm trong RAM. Điều này làm latency thấp và throughput cao hơn đáng kể so với production. Ngược lại, một dataset tổng hợp có phân bố không thực tế có thể tạo nhiều hotspot hơn production.

### Dữ liệu tổng hợp và dữ liệu đã ẩn danh

Khi không thể dùng dữ liệu production, có thể tạo dữ liệu tổng hợp hoặc dùng dữ liệu đã được ẩn danh theo chính sách. Cần giữ các đặc tính quan trọng cho câu hỏi kiểm thử:

- Phân bố kích thước bản ghi.
- Skew giữa tenant hoặc key.
- Tương quan giữa các trường.
- Tỷ lệ trạng thái và lịch sử giao dịch.
- Số lượng bản ghi liên quan.
- Tần suất cập nhật và mức độ truy cập.
- Tính hợp lệ của bất biến nghiệp vụ.

Không sao chép dữ liệu nhạy cảm vào môi trường thử chỉ để làm cho dataset lớn hơn. Nếu dữ liệu tổng hợp không giữ được một đặc tính cần thiết, ghi rõ giới hạn và thiết kế kiểm thử chuyên biệt.

### Kiểm tra hiệu ứng cache

Một bài test chạy lặp lại trên cùng dataset có thể làm cache nóng dần. Nếu không phân biệt cold-cache và warm-cache, kết quả giữa các lần chạy không thể so sánh trực tiếp.

Có thể thiết kế riêng:

- Cold start: bắt đầu với cache trống hoặc trạng thái cache đã xác định.
- Warm steady state: workload đủ lâu để cache đạt mức đại diện.
- Cache eviction: tạo áp lực làm thay đổi tập dữ liệu nóng.
- Cache dependency failure: kiểm tra fallback và tải chuyển sang database.

Ghi rõ cache được giữ, xóa hoặc làm nóng như thế nào trước mỗi lần chạy.

## 7. Ghi giới hạn của dependency và dịch vụ ngoài

Một môi trường thử có thể thay thế dependency thật bằng mock, stub hoặc sandbox. Việc này giúp kiểm soát lỗi và tái lập thí nghiệm, nhưng chỉ kiểm chứng hành vi mà mô hình thay thế đã mô phỏng.

### Mock, stub và sandbox

- **Stub:** trả về phản hồi định sẵn để hỗ trợ một luồng cụ thể.
- **Mock:** mô phỏng hành vi và có thể xác minh tương tác dự kiến.
- **Sandbox:** môi trường thử do nhà cung cấp cung cấp, có semantics gần dịch vụ thật hơn nhưng vẫn có thể khác về capacity, dữ liệu và vận hành.
- **Dịch vụ thật:** dependency đang được sử dụng trong môi trường mục tiêu, có thể chịu rate limit, sự cố và thay đổi từ nhà cung cấp.

Nếu mock chỉ trả response ngay lập tức, nó không kiểm tra được latency, connection timeout, retry, rate limit hoặc trạng thái giao dịch chưa rõ. Nếu sandbox dùng dữ liệu nhỏ và không có tải cao, nó cũng không chứng minh năng lực của nhà cung cấp thật.

### Ma trận dependency

| Dependency | Cách dùng trong môi trường thử | Khác biệt cần ghi | Bằng chứng bổ sung |
|---|---|---|---|
| Payment provider | Mock | Không phản ánh rate limit và xử lý giao dịch thật | Diễn tập sandbox hoặc xác minh hợp đồng API |
| Email/SMS | Stub | Không đo thời gian giao nhận cuối | Metric/receipt từ nhà cung cấp ở bài thử riêng |
| Identity provider | Sandbox | Tenant và tải khác production | Kiểm tra token expiry, rate limit và failover |
| Database | Bản nhỏ hơn | Dung lượng, IOPS và replica khác | Benchmark query và kiểm tra replication |
| Message broker | Ít broker/partition | Rebalance và quorum khác | Kiểm thử topology mục tiêu hoặc diễn tập riêng |

Khi dependency ngoài nằm trong SLI của hành trình, không được loại lỗi của nó khỏi kết quả chỉ vì môi trường thử dùng mock. Hãy ghi rằng dependency thật chưa được kiểm chứng và không đưa ra kết luận vượt quá mô hình đã thử.

## 8. Giới hạn khi kiểm thử failover và khả năng chịu lỗi

Failover phụ thuộc vào topology, failure domain, cơ chế phát hiện lỗi, quyền ghi, dữ liệu replica và capacity còn lại. Môi trường thu nhỏ thường không tái tạo đầy đủ các yếu tố này.

### Những điều có thể bị thiếu

- Không đủ node để thử quorum hoặc election.
- Không có nhiều zone hoặc region độc lập.
- Standby không chạy dưới tải thật.
- Replica lag khác production do lượng ghi nhỏ.
- Không có network partition thực tế.
- Control plane và DNS không cùng đặc tính.
- Không có traffic đủ lớn để kiểm tra phân phối sau failover.
- Không có dữ liệu đang ghi đồng thời hoặc giao dịch kéo dài.
- Không thử failback hoặc đồng bộ ngược.

Ví dụ, nếu staging có một primary và một replica nhỏ trong cùng zone, việc promote replica có thể chứng minh một thao tác chuyển vai trò trong môi trường đó. Nó không chứng minh hệ thống chịu được mất zone hoặc mất region.

### Ghi rõ phạm vi fault

Báo cáo cần phân biệt:

- Process crash.
- Instance/VM failure.
- Host failure.
- Zone outage.
- Region outage.
- Network partition.
- Dependency ngoài không khả dụng.
- Control plane failure.

Mỗi cấp có blast radius và cơ chế phục hồi khác nhau. Không được gọi mọi bài dừng một pod là “disaster recovery test”.

### Giới hạn về RTO/RPO

RTO đo thời gian khôi phục chức năng đã định; RPO đo lượng dữ liệu tối đa có thể mất. Kết quả ở môi trường thu nhỏ chỉ áp dụng cho cấu hình, tải và dữ liệu đã thử.

Nếu staging có ít dữ liệu hơn, replication lag thấp hơn hoặc ít giao dịch đang chạy, RPO quan sát được có thể tốt hơn production. Nếu chỉ có một người dùng kiểm tra sau failover, RTO có thể không phản ánh thời gian khôi phục khi traffic thật quay lại.

Cần ghi:

- Điểm bắt đầu và kết thúc đo RTO.
- Chức năng nghiệp vụ được dùng để xác minh.
- Tải và concurrency tại thời điểm failover.
- Dung lượng và tốc độ ghi dữ liệu.
- Replica lag trước sự cố.
- Số giao dịch đã xác nhận và kết quả đối soát.
- Phần nào được mô phỏng hoặc chưa được thử.

## 9. Ngoại suy kết quả: điều gì có thể và không thể suy ra

Ngoại suy (extrapolation) là dùng kết quả ở một quy mô hoặc điều kiện để ước lượng hành vi ở quy mô khác. Đây là việc cần thận trọng vì nhiều thuộc tính hệ thống không tăng tuyến tính.

### Trường hợp có thể dùng ước lượng đơn giản

Nếu một thành phần độc lập, không có contention và không có dependency dùng chung, throughput có thể tăng gần tỷ lệ số instance trong một dải tải nhất định. Nhưng giả định này phải được kiểm chứng; không được coi là quy luật chung.

Ví dụ, 2 instance xử lý 200 request/giây không đủ để kết luận 20 instance xử lý 2.000 request/giây. Khi tăng quy mô, database, network, cache, lock, queue hoặc load balancer có thể trở thành bottleneck.

### Những lý do làm ngoại suy sai

- Contention tăng khi nhiều worker cùng cập nhật dữ liệu.
- Connection pool hoặc database không tăng theo số instance.
- Hot key hoặc tenant skew tập trung tải.
- Network hop và cross-zone traffic tăng.
- Cache hit ratio thay đổi theo working set.
- Queue partition không đủ để phân phối consumer.
- Autoscaling có thời gian phát hiện và khởi tạo.
- Rate limit của dependency ngoài.
- Failure domain và lỗi chung thay đổi theo topology.

### Cách báo cáo ngoại suy

Nếu có ước lượng, ghi rõ:

1. Dữ liệu đo ban đầu và quy mô thử.
2. Giả định về scaling và độc lập.
3. Mô hình hoặc công thức sử dụng.
4. Các bottleneck chưa được xác minh.
5. Khoảng bất định hoặc giới hạn áp dụng.
6. Phép thử bổ sung cần có để xác nhận.

Nên trình bày kết quả như một giả thuyết hoặc ước lượng có điều kiện, không ghi như kết quả đo trực tiếp. Nếu không có cơ sở cho ngoại suy, hãy nói rõ chưa thể kết luận.

## 10. Thiết kế bộ bằng chứng bù cho giới hạn môi trường

Không phải mọi khác biệt đều có thể tái tạo trong staging. Có thể kết hợp nhiều nguồn bằng chứng để giảm khoảng trống, nhưng phải giữ ranh giới giữa đo trực tiếp và bằng chứng gián tiếp.

### Các nguồn bằng chứng bổ sung

- **Production telemetry đã tổng hợp:** workload, latency, error ratio, queue age, saturation và phân bố dữ liệu.
- **Benchmark thành phần:** đo database, storage, network hoặc runtime ở quy mô lớn hơn.
- **Contract test:** xác minh request/response và semantics với dependency.
- **Sandbox test:** xác minh tích hợp với nhà cung cấp trong giới hạn sandbox.
- **Diễn tập vận hành:** kiểm tra runbook, quyền truy cập, cảnh báo và quy trình chuyển đổi.
- **Mô phỏng fault:** thêm latency, packet loss, timeout hoặc response lỗi có kiểm soát.
- **Phân tích kiến trúc:** đánh giá failure domain, capacity, quorum và common-mode failure.
- **Canary hoặc rollout theo đợt:** thu thập bằng chứng ở phạm vi nhỏ khi triển khai có kiểm soát và được phê duyệt.

Bằng chứng bổ sung không tự động thay thế bài thử thiếu. Ví dụ, production telemetry cho biết hệ thống từng đạt một mức tải, nhưng không chứng minh hành vi khi mất region. Một benchmark database không chứng minh toàn bộ hành trình đặt hàng đáp ứng SLO.

### Ma trận giới hạn và bằng chứng bù

| Giới hạn môi trường | Điều chưa thể kết luận | Bằng chứng hoặc phép thử bổ sung |
|---|---|---|
| Chỉ một zone | Chịu lỗi zone | Diễn tập đa zone trong môi trường phù hợp |
| Dataset nhỏ | Query và I/O ở quy mô production | Benchmark với dataset đại diện và thống kê workload |
| Ít broker/partition | Rebalance và throughput ở topology mục tiêu | Test topology mở rộng hoặc benchmark broker |
| Mock dependency | Latency, rate limit và semantics thật | Sandbox/contract test và xác minh với nhà cung cấp |
| Generator yếu | Capacity tối đa của dịch vụ | Generator phân tán hoặc bài chạy ở hạ tầng đủ năng lực |
| Không có tải ghi đồng thời | Conflict và replication dưới tải | Test concurrent write và failover khi đang ghi |
| Không có failback | An toàn khi quay về primary | Diễn tập failback có đối soát |

Mỗi bằng chứng cần có nguồn, ngày thực hiện, phiên bản và phạm vi. Không trộn dữ liệu production cũ với staging hiện tại mà không ghi khác biệt về phiên bản hoặc cấu hình.

## 11. Gắn giới hạn môi trường với SLI/SLO

SLI đo một thuộc tính dịch vụ; SLO đặt mục tiêu cho chỉ số trong một phạm vi và cửa sổ xác định. Khi môi trường thu nhỏ, cần xem xét liệu phép đo có giữ được ý nghĩa của SLI hay không.

Ví dụ:

- Success ratio có thể vẫn hữu ích nếu định nghĩa request và logic nghiệp vụ tương đương.
- p95 latency có thể không đại diện nếu network, CPU hoặc dataset khác đáng kể.
- Throughput tối đa không thể suy rộng nếu generator hoặc dependency là bottleneck.
- Queue age có thể có ý nghĩa nếu tốc độ enqueue và completion được mô phỏng phù hợp.
- RTO/RPO không thể khái quát nếu topology, dữ liệu và tải ghi khác hệ thống mục tiêu.

### Bảng đánh giá khả năng áp dụng SLI

| SLI | Điều kiện để có ý nghĩa | Giới hạn cần ghi |
|---|---|---|
| Request success ratio | Cùng hợp đồng, logic và quy tắc phân loại | Workload và dependency khác |
| p95/p99 latency | Đường mạng, tài nguyên và dữ liệu tương đương hoặc được hiệu chỉnh | Môi trường nhỏ có thể latency thấp giả tạo |
| Throughput | Generator, downstream và tài nguyên không là bottleneck giả | Không ngoại suy nếu chưa kiểm tra scaling |
| Task completion | Queue, worker và deadline tương đương | Ít partition có thể thay đổi scheduling |
| Data consistency | Cùng semantics ghi/đọc và replication | Dataset nhỏ không phản ánh lag dưới tải |
| Failover duration | Topology và failure domain tương đương | Chỉ thử process failure không chứng minh zone failure |
| RTO/RPO | Cùng phạm vi dữ liệu, tải và mốc đo | Ít giao dịch và replica lag thấp làm kết quả lạc quan |

Kết luận SLO cần phân biệt:
- Đã đo và đạt trong môi trường thu nhỏ.
- Đã đo nhưng không đạt.
- Chưa đo vì thiếu điều kiện.
- Có bằng chứng gián tiếp nhưng chưa được xác minh trực tiếp.
- Chỉ có thể kết luận trong một phạm vi cụ thể.

Không nên ghi “SLO production đạt” nếu chỉ có kết quả staging mà chưa chứng minh tính đại diện.

## 12. Quản lý giả định, rủi ro còn lại và quyết định phát hành

Giới hạn môi trường tạo ra rủi ro còn lại. Mỗi giới hạn quan trọng cần được chuyển thành một mục có owner và hành động.

Ví dụ:

| ID | Giới hạn/rủi ro | Tác động tới kết luận | Hành động |
|---|---|---|---|
| ENV-01 | Staging chỉ có một zone | Chưa chứng minh khả năng chịu mất zone | Lập diễn tập đa zone |
| ENV-02 | Dataset nhỏ hơn nhiều so với production | Chưa xác minh query plan và storage I/O ở quy mô lớn | Tạo dataset đại diện hoặc benchmark riêng |
| ENV-03 | Payment dùng mock | Chưa xác minh timeout, rate limit và trạng thái giao dịch thật | Chạy contract/sandbox test |
| ENV-04 | Load generator đạt thấp hơn tải mục tiêu | Không thể kết luận capacity ở mức tải yêu cầu | Tăng năng lực generator và chạy lại |
| ENV-05 | Không có failback trong bài thử | Chưa chứng minh quay về primary an toàn | Thiết kế diễn tập failback |

Mỗi mục nên ghi:

- Điều kiện khác biệt và bằng chứng.
- Yêu cầu hoặc SLI bị ảnh hưởng.
- Khả năng xảy ra và tác động.
- Mức độ tin cậy của kết luận hiện tại.
- Chủ sở hữu xử lý.
- Hành động tiếp theo và hạn hoàn thành.
- Điều kiện để đóng rủi ro hoặc chấp nhận có thẩm quyền.

### Quyết định phát hành

Kết quả môi trường thu nhỏ có thể hỗ trợ quyết định phát hành nếu phạm vi đã được hiểu và các rủi ro còn lại nằm trong giới hạn được chủ sở hữu chấp nhận. Tuy nhiên, người quyết định cần biết phần nào đã được kiểm chứng trực tiếp, phần nào dựa trên bằng chứng khác và phần nào chưa có bằng chứng.

Không nên dùng một điểm PASS duy nhất để che giấu khác biệt về topology, dữ liệu hoặc workload. Báo cáo nên có kết luận theo từng yêu cầu và từng giới hạn.

## 13. Ví dụ thực hành: staging nhỏ hơn production

Giả sử hệ thống mục tiêu có:

- 24 application instance phân bố qua 3 zone.
- Database primary và 3 replica.
- 12 broker node với nhiều partition.
- Dataset 2 TB.
- Workload giờ cao điểm 2.000 request/giây.
- Nhiều tenant với mức truy cập không đồng đều.
- Payment provider thật và notification provider ngoài.

Môi trường staging có:

- 4 application instance trong một zone.
- Một database primary và một replica nhỏ.
- 3 broker node với ít partition hơn.
- Dataset 80 GB được tạo tổng hợp.
- Load generator đạt tối đa 500 request/giây.
- Payment và notification dùng mock.

### Kết quả thử nghiệm

Giả sử bài test staging đạt:

- Success ratio 99,95% ở 500 request/giây.
- p95 latency 350 ms.
- Dừng một application instance, hệ thống vẫn phục vụ request.
- Queue backlog được xử lý hết sau khi fault được gỡ.
- Không phát hiện giao dịch trùng trong tập dữ liệu thử.

### Kết luận có thể đưa ra

- Logic xử lý và một phần hành vi chuyển traffic khi mất một application instance đã được kiểm tra ở staging.
- Với workload 500 request/giây và dataset đã dùng, các SLI đo được đạt ngưỡng của bài thử.
- Trong kịch bản queue và worker đã thực hiện, backlog được xử lý lại sau fault.
- Cơ chế idempotency đã được kiểm tra trong các trường hợp retry và redelivery đã mô phỏng.

### Kết luận chưa thể đưa ra

- Chưa chứng minh capacity ở 2.000 request/giây vì generator chỉ đạt 500.
- Chưa chứng minh chịu mất zone vì staging chỉ có một zone.
- Chưa xác minh replication và failover ở topology database production.
- Chưa xác minh rebalance và quorum của broker ở số node/partition mục tiêu.
- Chưa đánh giá query và I/O trên dataset 2 TB.
- Chưa chứng minh hành vi rate limit, latency và giao dịch không rõ kết quả của payment provider thật.
- Chưa chứng minh RTO/RPO production từ kết quả failover ở staging.

Cách báo cáo này vẫn giữ được giá trị của phép thử mà không phóng đại kết quả. Những khoảng trống có thể được đưa vào kế hoạch benchmark, sandbox test, diễn tập đa zone và xác minh trước phát hành.

## 14. Mẫu ghi giới hạn môi trường trong test report

Có thể dùng cấu trúc sau để ghi từng giới hạn:

~~~text
Environment ID:
Target system:
Test objective:
Tested configuration:
Target configuration:
Observed difference:
Evidence/source:
Affected requirement or SLI:
Potential impact:
Conclusion supported by this test:
Conclusion not supported:
Compensating evidence:
Residual risk:
Owner and next action:
Review date:
~~~

Ví dụ:

~~~text
Environment ID: reliability-staging-03
Test objective: kiểm tra failover ứng dụng khi mất một instance
Tested configuration: 4 instance, 1 zone, dataset 80 GB
Target configuration: 24 instance, 3 zone, dataset 2 TB
Observed difference: không có zone thứ hai và thứ ba trong staging
Evidence/source: deployment manifest và topology inventory
Affected requirement: khả năng duy trì dịch vụ khi mất zone
Potential impact: không thể đánh giá lỗi chung cấp zone
Conclusion supported: traffic được chuyển khi một application instance dừng
Conclusion not supported: hệ thống chịu được mất toàn bộ zone
Compensating evidence: chưa có
Residual risk: khả năng phục hồi khi mất zone chưa được kiểm chứng
Owner and next action: SRE lập diễn tập đa zone
Review date: trước khi phê duyệt production
~~~

Không điền thông tin suy đoán. Nếu một trường chưa có dữ liệu, ghi “chưa xác minh” và nêu ai cần cung cấp bằng chứng.

## 15. Những sai lầm thường gặp

**Gọi staging là bản sao production mà không có bảng so sánh.** Tên môi trường không chứng minh topology, dữ liệu hoặc cấu hình tương đương.

**Ngoại suy throughput tuyến tính.** Số instance tăng không đảm bảo capacity tăng cùng tỷ lệ khi database, network hoặc dependency dùng chung trở thành bottleneck.

**Chỉ so sánh phần trăm CPU.** Cùng phần trăm trên phần cứng khác nhau không có nghĩa năng lực tuyệt đối giống nhau. Cần ghi core, quota và throttling.

**Dùng dataset nhỏ rồi kết luận query production nhanh.** Dữ liệu nhỏ có thể nằm trong cache và không tạo ra cùng query plan hoặc I/O.

**Dùng mock để kết luận dependency thật đáng tin cậy.** Mock chỉ xác minh hành vi đã lập trình. Cần sandbox hoặc kiểm thử riêng để xác minh semantics bên ngoài.

**Dừng một pod rồi tuyên bố đã thử disaster recovery.** Process failure, instance failure, zone outage và region outage là các failure domain khác nhau.

**Bỏ qua giới hạn của load generator.** Nếu generator không đạt tải mục tiêu, kết quả không chứng minh capacity của hệ thống ở mức đó.

**Trộn số đo trực tiếp và bằng chứng gián tiếp.** Báo cáo phải ghi nguồn, ngày, phiên bản và phạm vi của từng nguồn.

**Không đưa giới hạn vào quyết định phát hành.** Khoảng trống về RTO/RPO, dữ liệu hoặc dependency có thể quan trọng hơn một bài test staging đạt.

**Không cập nhật giới hạn khi môi trường thay đổi.** Một môi trường có thể được mở rộng hoặc thay dependency. Bảng so sánh và kết luận phải gắn với đúng phiên bản cấu hình của lần chạy.

## 16. Checklist ghi giới hạn môi trường thu nhỏ

- [ ] Xác định rõ hệ thống mục tiêu và môi trường đã thử.
- [ ] So sánh topology, số node, failure domain và dependency.
- [ ] Ghi CPU, memory, storage, network và giới hạn tài nguyên.
- [ ] Ghi số lượng dữ liệu, phân bố, skew, tuổi và mức độ truy cập.
- [ ] Ghi workload dự kiến và tải thực tế đạt được.
- [ ] Xác minh load generator không phải bottleneck.
- [ ] Phân biệt dependency thật, sandbox, mock và stub.
- [ ] Xác định fault nào có thể và không thể tái tạo trong môi trường thử.
- [ ] Ghi rõ giới hạn của failover, failback, replication, RTO và RPO.
- [ ] Tách kết luận đo trực tiếp khỏi ước lượng và bằng chứng gián tiếp.
- [ ] Không ngoại suy tuyến tính khi chưa xác minh các giả định scaling.
- [ ] Mỗi giới hạn quan trọng có yêu cầu/SLI bị ảnh hưởng và rủi ro còn lại.
- [ ] Có bằng chứng bổ sung hoặc kế hoạch kiểm thử để đóng khoảng trống.
- [ ] Báo cáo chỉ kết luận trong phạm vi mà dữ liệu hỗ trợ.

Ghi giới hạn của môi trường thu nhỏ giúp người đọc hiểu chính xác bài kiểm thử đã chứng minh điều gì và chưa chứng minh điều gì. Khi khác biệt về topology, tài nguyên, workload, dữ liệu và dependency được công khai, kết quả SLI/SLO và fault injection có thể được sử dụng đúng phạm vi, đồng thời các khoảng trống quan trọng được chuyển thành kế hoạch kiểm chứng cụ thể trước khi đưa ra quyết định vận hành hoặc phát hành.
