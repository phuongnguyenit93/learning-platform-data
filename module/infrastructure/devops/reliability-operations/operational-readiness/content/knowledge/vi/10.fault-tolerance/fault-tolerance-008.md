# Kiểm tra hành vi khi mất một tiến trình, máy chủ hoặc miền lỗi

Một dịch vụ production không thể được xem là sẵn sàng chỉ vì nó hoạt động tốt khi mọi thành phần đều khỏe mạnh. Trong thực tế, tiến trình có thể bị dừng, máy chủ có thể mất kết nối, node có thể bị thay thế, một zone có thể ngừng hoạt động hoặc phụ thuộc dùng chung có thể gặp lỗi. Khả năng chịu lỗi (fault tolerance) thể hiện việc dịch vụ tiếp tục cung cấp chức năng ở mức đã thỏa thuận, hoặc suy giảm có kiểm soát, khi một hay nhiều thành phần gặp sự cố.

Trong đánh giá Operational Readiness Review (ORR), đội ngũ cần chứng minh hành vi đó bằng kiểm thử và diễn tập có kiểm soát. Cần biết hệ thống phát hiện lỗi như thế nào, chuyển tải ra sao, dữ liệu có nhất quán không, người dùng nhìn thấy điều gì, người trực nhận cảnh báo nào và dịch vụ phục hồi về trạng thái bình thường bằng cách nào. Việc có nhiều replica hoặc nhiều máy chủ chỉ chứng minh rằng đã triển khai dự phòng; nó chưa chứng minh rằng dự phòng hoạt động khi một miền lỗi thực sự biến mất.

Bài học này tập trung vào ba cấp độ sự cố thường gặp: mất một tiến trình, mất một máy chủ hoặc node, và mất một miền lỗi như zone hay site. Cách tiếp cận cũng áp dụng cho các phụ thuộc như database, cache, message broker, DNS, load balancer và dịch vụ bên ngoài. Mục tiêu là biến giả định về khả năng chịu lỗi thành các kịch bản có thể kiểm tra, có tiêu chí thành công và có bằng chứng phục vụ quyết định phát hành.

## 1. Khái niệm nền tảng về khả năng chịu lỗi

### 1.1. Failure, fault và error

Ba thuật ngữ thường được dùng gần nhau:

- **Fault:** nguyên nhân hoặc khiếm khuyết có thể dẫn tới hành vi sai, ví dụ lỗi phần mềm, hỏng ổ đĩa, cấu hình sai hoặc mất kết nối.
- **Error:** trạng thái nội bộ không đúng mà fault tạo ra, ví dụ dữ liệu trong bộ nhớ bị sai hoặc một replica không còn đồng bộ.
- **Failure:** dịch vụ không thực hiện được hành vi mà người dùng hoặc hệ thống phụ thuộc mong đợi, ví dụ request timeout, giao dịch bị mất hoặc kết quả không chính xác.

Một fault không phải lúc nào cũng lập tức tạo ra failure. Replica, retry có giới hạn hoặc cơ chế dự phòng có thể che giấu lỗi thành phần. Tuy nhiên, nếu lỗi không được phát hiện hoặc xử lý đúng, nó có thể lan rộng và cuối cùng ảnh hưởng người dùng.

### 1.2. Fault tolerance và high availability

High availability (HA) thường tập trung vào việc duy trì khả năng truy cập trong một khoảng thời gian, thông qua redundancy, health check và failover. Fault tolerance nhấn mạnh khả năng tiếp tục hành vi đúng khi một thành phần lỗi, đôi khi không gây gián đoạn đáng kể.

Hai khái niệm có liên quan nhưng không đồng nghĩa. Một hệ thống có active-passive failover có thể chịu lỗi nhưng vẫn có một khoảng gián đoạn trong lúc chuyển vai trò. Một hệ thống active-active có thể tiếp tục nhận tải khi mất một node, nhưng nếu hai node cùng ghi dữ liệu không nhất quán thì dịch vụ vẫn không chịu lỗi đúng nghĩa.

### 1.3. Failure domain

Failure domain là phạm vi tài nguyên có thể cùng bị ảnh hưởng bởi một sự kiện lỗi. Các cấp thường gặp:

| Cấp độ | Ví dụ | Rủi ro cần kiểm tra |
|---|---|---|
| Process | JVM, worker, sidecar hoặc một container process dừng | Restart, mất request đang xử lý, trạng thái trong bộ nhớ và xử lý trùng |
| Container/pod | Container crash, pod bị evict hoặc bị xóa | Rescheduling, readiness, volume, termination và service endpoint |
| Host/node | VM, bare-metal server hoặc Kubernetes node mất | Workload chuyển node, capacity còn lại, storage attach và network |
| Rack/cluster | Switch, rack hoặc cụm điều phối gặp lỗi | Phụ thuộc dùng chung, quorum và phạm vi blast radius |
| Availability zone/site | Một zone hoặc trung tâm dữ liệu không truy cập được | Phân phối traffic, replication, quota và khả năng tiếp nhận tải ở nơi khác |
| Region | Một vùng cloud hoặc khu vực địa lý mất | DR, DNS/routing, dữ liệu, identity, key và phụ thuộc ngoài vùng |
| External dependency | DNS, identity provider, payment API hoặc SaaS ngừng hoạt động | Timeout, fallback, queue, degraded mode và escalation với nhà cung cấp |

Không nên giả định hai replica là độc lập chỉ vì chúng chạy trên hai máy khác nhau. Nếu cả hai cùng dùng một switch, storage array, DNS, identity provider hoặc zone, một fault có thể làm cả hai cùng mất. Kiểm kê kiến trúc cần chỉ ra failure domain thực tế và những điểm lỗi tập trung.

### 1.4. Phân biệt dự phòng với chịu lỗi đã được chứng minh

Redundancy là có thêm thành phần hoặc đường thay thế. Fault tolerance còn cần cơ chế phát hiện, quyết định chuyển đổi, đồng bộ trạng thái, năng lực còn lại, định tuyến và xác minh sau chuyển đổi.

Ví dụ, hai instance cùng chạy nhưng load balancer không loại instance lỗi thì người dùng vẫn nhận lỗi. Hai database replica cùng tồn tại nhưng replica bị lag và được promote sai có thể làm mất giao dịch. Hai zone có compute nhưng zone dự phòng thiếu quota thì failover không thể mở rộng. ORR phải xem toàn bộ chuỗi thay vì chỉ kiểm tra số lượng thành phần.

## 2. Xác định kịch bản lỗi và tiêu chí thành công

### 2.1. Bắt đầu từ luồng nghiệp vụ quan trọng

Chọn các hành trình người dùng hoặc giao dịch cần bảo vệ, sau đó lần theo các thành phần tham gia. Ví dụ, luồng tạo đơn có thể đi qua DNS, load balancer, API, database, message broker và dịch vụ thanh toán. Mỗi thành phần có kiểu lỗi và khả năng phục hồi khác nhau.

Với mỗi luồng, xác định:

- Chức năng nào phải tiếp tục hoạt động khi một thành phần lỗi.
- Mức suy giảm nào được chấp nhận và trong bao lâu.
- Yêu cầu về dữ liệu: không mất, có thể phát lại hay cần đối soát.
- Mức tải cần duy trì sau khi mất thành phần hoặc miền lỗi.
- RTO/RPO hoặc SLO liên quan.
- Người hoặc hệ thống nào phát hiện, điều phối và xác nhận phục hồi.

### 2.2. Lập ma trận failure scenario

Ma trận giúp tránh chỉ kiểm thử những tình huống dễ thực hiện. Ví dụ:

| Kịch bản | Tác động giả định | Hành vi mong đợi cần xác minh |
|---|---|---|
| Một process bị kill | Request đang xử lý có thể thất bại | Instance được restart hoặc thay thế; request mới tới replica khỏe; giao dịch không bị nhân đôi |
| Một container/pod crash | Endpoint tạm thời không sẵn sàng | Readiness loại pod khỏi traffic; scheduler tạo pod thay thế; service phục hồi |
| Một node mất kết nối | Nhiều pod trên node cùng mất | Health check phát hiện, workload được reschedule, capacity còn lại đáp ứng tải |
| Một zone mất | Nhiều node và phụ thuộc trong zone không dùng được | Traffic chuyển sang zone còn lại; dữ liệu và quota đáp ứng; mục tiêu dịch vụ được giữ |
| Database primary lỗi | Ghi dữ liệu bị gián đoạn | Replica phù hợp được promote; ứng dụng nối lại; dữ liệu nhất quán và không split-brain |
| Broker hoặc consumer lỗi | Message backlog tăng | Message được giữ theo retention; consumer phục hồi; backlog drain không gây quá tải |
| Cache mất | Cache miss tăng đột ngột | Database chịu được tải hoặc có biện pháp giảm tải; dữ liệu chuẩn không bị mất |
| DNS/resolver lỗi | Client không tìm được endpoint | Resolver hoặc đường thay thế hoạt động; cache và TTL không làm kéo dài gián đoạn ngoài dự kiến |
| External API timeout | Giao dịch phụ thuộc bị chậm | Timeout, retry budget, circuit breaker và fallback bảo vệ luồng chính |

Mỗi scenario cần có phạm vi, điều kiện bắt đầu, giả định, tín hiệu quan sát, tiêu chí dừng và phương án khôi phục. Không gộp nhiều lỗi độc lập vào một thử nghiệm nếu chưa hiểu tác động riêng của từng lỗi.

### 2.3. Đặt tiêu chí đo được

Trước khi thử nghiệm, thống nhất các tiêu chí như:

- Tỷ lệ request thành công và độ trễ p95/p99 không vượt giới hạn đã đặt.
- Thời gian phát hiện và loại thành phần lỗi khỏi traffic.
- Thời gian khởi tạo replica hoặc chuyển vai trò.
- Số lượng request có thể thất bại trong cửa sổ chuyển đổi.
- Không mất giao dịch đã xác nhận vượt quá RPO.
- Không tạo bản ghi hoặc thanh toán trùng ngoài hành vi được thiết kế.
- Queue backlog không vượt ngưỡng và có thể drain trong thời gian chấp nhận.
- Cảnh báo tới đúng người trực và runbook có thể thực hiện.

Tiêu chí phải phản ánh trải nghiệm nghiệp vụ. Một pod được tạo lại trong 30 giây không chứng minh dịch vụ phục hồi trong 30 giây nếu người dùng phải chờ 5 phút để kết nối database và xử lý backlog.

## 3. Phát hiện lỗi và xác định trạng thái thành phần

### 3.1. Health check cần đúng mục đích

Các loại health check thường có vai trò khác nhau:

- **Liveness:** xác định process còn sống và có khả năng tiếp tục chạy hay cần restart. Không nên phụ thuộc vào mọi dịch vụ bên ngoài, vì một dependency lỗi có thể khiến tất cả instance cùng restart và làm sự cố nặng hơn.
- **Readiness:** xác định instance có thể nhận traffic hay chưa. Nó có thể kiểm tra trạng thái khởi tạo, kết nối thiết yếu hoặc khả năng phục vụ chức năng cụ thể.
- **Startup probe:** cho phép ứng dụng có thời gian khởi động trước khi liveness/readiness bắt đầu áp dụng.
- **Synthetic check:** thực hiện luồng kiểm tra từ góc nhìn người dùng hoặc client để xác minh dịch vụ đầu cuối.

Health check phải tránh báo khỏe khi ứng dụng không thể phục vụ và tránh báo lỗi giả khiến instance khỏe bị loại bỏ. Với dependency quan trọng, cần cân nhắc mức độ ảnh hưởng: một chức năng phụ trợ lỗi có thể khiến readiness toàn ứng dụng thất bại hay chỉ nên làm chức năng đó suy giảm?

### 3.2. Timeout và failure detector

Hệ thống phân tán không thể luôn phân biệt ngay giữa một process đã chết và một process chỉ phản hồi chậm do network hoặc CPU quá tải. Timeout, heartbeat và health check đưa ra quyết định dựa trên ngưỡng và thời gian quan sát; chúng có thể có false positive hoặc phát hiện muộn.

Ngưỡng quá ngắn làm instance chậm bị loại nhầm, gây churn và giảm capacity. Ngưỡng quá dài làm traffic tiếp tục tới instance lỗi. Cần hiệu chỉnh theo latency bình thường, thời gian pause của runtime, network condition và mục tiêu phát hiện.

### 3.3. Quan sát lỗi theo nhiều tín hiệu

Kết hợp:

- Metrics: request rate, error rate, latency, restart count, node condition, queue lag, replication lag.
- Logs: process exit, exception, timeout, leader change, connection reset và thông tin tương quan.
- Traces: request nào đi qua thành phần lỗi, thời gian chờ ở đâu và retry diễn ra bao nhiêu lần.
- Events: scheduler eviction, node not-ready, pod reschedule, failover event và cloud provider event.
- Synthetic transaction: người dùng có thể hoàn thành luồng nghiệp vụ hay không.

Mỗi cảnh báo quan trọng cần có owner, mức độ, runbook và đường chuyển cấp. Không nên dùng một tín hiệu đơn lẻ như CPU cao để kết luận một node đã lỗi hoặc cần failover.

## 4. Kiểm tra khi mất một tiến trình

### 4.1. Những gì có thể mất khi process dừng

Khi một process bị dừng đột ngột, hệ thống có thể mất:

- Request đang xử lý và trạng thái chưa ghi ra storage.
- Message đã nhận nhưng chưa ack hoặc chưa commit.
- Lock, lease hoặc trạng thái leader đang giữ trong bộ nhớ.
- Kết nối database, cache, broker và external API.
- Cache cục bộ hoặc dữ liệu session không được chia sẻ.
- Công việc nền đang chạy và checkpoint chưa được lưu.

Kiểm thử cần xác định request đang xử lý sẽ thất bại, được retry hay được tiếp tục ở worker khác. Đối với giao dịch có side effect, retry phải an toàn và có cơ chế chống xử lý trùng.

### 4.2. Restart policy và thay thế process

Kiểm tra process manager, container runtime hoặc orchestrator có khởi động lại process theo policy đúng không. Xác minh backoff khi crash liên tục, giới hạn restart, readiness sau khởi động và cách cảnh báo crash loop.

Restart liên tục không phải lúc nào cũng là phục hồi. Nếu lỗi cấu hình hoặc dependency khiến process crash ngay khi khởi động, restart loop có thể làm tăng tải và che giấu nguyên nhân. Cần có log, alert và cơ chế ngăn restart không kiểm soát.

### 4.3. Xử lý request đang chạy

Khi deploy hoặc shutdown có kiểm soát, graceful shutdown nên ngừng nhận request mới, hoàn thành hoặc hủy an toàn request đang chạy, dừng nhận message và giải phóng tài nguyên. Khi process bị kill đột ngột, không thể dựa vào hook shutdown để bảo toàn mọi thao tác.

Với request có thể retry, dùng idempotency key hoặc cơ chế deduplication. Với message consumer, chỉ ack sau khi xử lý đã được commit theo semantics phù hợp. Với tác vụ dài, lưu checkpoint hoặc thiết kế thao tác có thể tiếp tục từ trạng thái an toàn.

### 4.4. Kịch bản kiểm thử process failure

1. Ghi lại baseline: request rate, error rate, latency, process count và queue state.
2. Chọn một instance hoặc worker thử nghiệm đã được xác định, không chọn ngẫu nhiên process dùng chung quan trọng.
3. Tạo lỗi có kiểm soát, ví dụ dừng process hoặc xóa một pod thử nghiệm.
4. Quan sát health check, routing, restart/reschedule và cảnh báo.
5. Gửi request đại diện trong lúc chuyển đổi; kiểm tra lỗi, retry, duplicate và dữ liệu.
6. Xác nhận process mới khỏe, nhận tải và không còn backlog bất thường.
7. Ghi timeline, kết quả, phát hiện và khôi phục trạng thái thử nghiệm.

Trong Kubernetes, có thể dùng thao tác xóa pod trong namespace thử nghiệm sau khi đã xác nhận workload và quyền. Không dùng lệnh xóa diện rộng hoặc nhắm theo selector chưa kiểm tra.

## 5. Kiểm tra khi mất một máy chủ hoặc node

### 5.1. Tác động của node failure

Một node có thể chạy nhiều pod hoặc process. Khi node mất, tất cả workload trên node có thể cùng biến mất; volume attach, local cache, network path và địa chỉ endpoint có thể thay đổi. Việc scheduler tạo lại pod chỉ thành công nếu cluster còn CPU, memory, IP, storage và quota.

Kiểm tra topology spread, anti-affinity, PodDisruptionBudget hoặc cơ chế tương đương. Nếu tất cả replica nằm trên cùng một node, mất node sẽ làm mất toàn bộ dịch vụ dù deployment khai báo nhiều replica.

### 5.2. Capacity sau khi mất node

Tính năng lực còn lại sau khi loại node bị lỗi. Kiểm tra không chỉ CPU/memory mà cả database connection, network, storage IOPS, load balancer và quota. Nếu node thay thế mất nhiều phút để cấp phát, phần capacity còn lại phải đủ che phủ trong thời gian đó.

Với workload stateful, kiểm tra cách volume được detach/attach, thời gian fencing node cũ, consistency và khả năng khởi động trên node mới. Không để hai node cùng ghi vào volume nếu hệ thống không hỗ trợ cơ chế đó.

### 5.3. Kịch bản kiểm thử node failure

1. Chọn cluster và node có thể thử nghiệm; xác định workload và phụ thuộc trên node.
2. Xác minh cluster còn capacity để reschedule workload.
3. Ghi baseline metrics, pod placement, volume state và traffic.
4. Cordon/drain hoặc mô phỏng node failure theo phương án thử đã phê duyệt.
5. Quan sát phát hiện node not-ready, eviction, rescheduling và attach storage.
6. Kiểm tra request, queue, dữ liệu và thời gian phục hồi.
7. Xác minh node trở lại hoặc được thay thế, workload cân bằng lại và cảnh báo được đóng.

Drain có kiểm soát khác với mất node đột ngột. Nên thử cả hai theo mức rủi ro vì graceful eviction có thể không bộc lộ các vấn đề về timeout, dữ liệu trong bộ nhớ hoặc volume fencing.

### 5.4. Node failure trong Kubernetes

Đối với Kubernetes, cần kiểm tra:

- Node condition và thời gian trước khi controller đánh dấu node không sẵn sàng.
- Pod eviction và thời gian scheduler tạo pod mới.
- PodDisruptionBudget có ngăn thao tác drain ngoài dự kiến hoặc gây kẹt rollout không.
- Topology spread/anti-affinity có phân phối replica qua node và zone không.
- PersistentVolume có thể detach/attach và phục hồi an toàn không.
- Cluster autoscaler có quota và node capacity để thay thế không.
- Readiness và endpoint controller loại pod lỗi khỏi traffic đúng lúc không.

Không giả định PDB bảo vệ được trước mọi dạng node failure; PDB chủ yếu điều phối voluntary disruption. Một node mất đột ngột vẫn có thể làm số pod khả dụng giảm dưới mức PDB mong muốn.

## 6. Kiểm tra khi mất một miền lỗi

### 6.1. Xác định miền lỗi thực tế

Một zone hoặc site có thể chứa compute, storage, network, load balancer, DNS resolver, KMS endpoint hoặc dịch vụ nền tảng. Cần kiểm tra topology và phụ thuộc để xác định sự kiện nào có thể đồng thời làm nhiều thành phần mất khả năng phục vụ.

Nếu hai zone dùng chung một database primary đặt trong một zone, database có thể trở thành điểm lỗi tập trung. Nếu cả hai vùng phụ thuộc cùng một identity provider ngoài vùng, lỗi identity có thể làm cả hai vùng không thể khởi động workload mới.

### 6.2. Active-active và active-passive

| Mô hình | Hành vi khi lỗi | Điểm cần kiểm tra |
|---|---|---|
| Active-active | Nhiều vùng cùng phục vụ; traffic có thể được phân phối lại | Data consistency, conflict, capacity sau khi một vùng mất, routing và health check |
| Active-passive / warm standby | Vùng chính phục vụ, vùng dự phòng được promote hoặc mở rộng | Replication lag, quyền promote, quota, thời gian warm-up và split-brain |
| Backup and restore | Dựng lại dịch vụ từ bản sao lưu | Thời gian provisioning/restore, RTO/RPO và khả năng truy cập backup |
| Pilot light | Một phần nền tảng cốt lõi luôn sẵn sàng | Thành phần nào cần scale, dependency và thời gian khôi phục phần còn lại |

Mỗi mô hình có chi phí và giới hạn riêng. ORR cần xác minh mô hình đang triển khai và hành vi thực tế, không chỉ tên gọi trong tài liệu kiến trúc.

### 6.3. Failover và failback

Failover chuyển dịch vụ hoặc vai trò sang vùng còn hoạt động. Cần xác định điều kiện kích hoạt, người có quyền quyết định, cơ chế tự động/thủ công, thứ tự chuyển đổi và cách xác minh dữ liệu. Tránh hai vùng cùng nhận ghi khi hệ thống không hỗ trợ multi-writer an toàn.

Failback đưa dịch vụ trở lại vùng chính hoặc trạng thái vận hành bình thường sau khi sự cố kết thúc. Đây là một thay đổi riêng, có thể phức tạp hơn failover vì cần đồng bộ dữ liệu phát sinh ở vùng dự phòng, kiểm tra replication và chuyển traffic có kiểm soát. Không tự động failback ngay khi vùng chính vừa hoạt động trở lại.

### 6.4. Capacity và phụ thuộc ở vùng dự phòng

Vùng dự phòng phải có quota và tài nguyên phù hợp với demand sau failover. Kiểm tra compute, database, storage, network, IP, DNS, KMS, secrets, observability, image registry và quyền truy cập. Một DR region không đủ năng lực nếu chỉ có vài node nhưng cần phục vụ toàn bộ tải production.

Nếu nhiều dịch vụ cùng dựa vào một vùng DR, cần tính tổng demand và thứ tự ưu tiên. Không để mỗi service owner giả định toàn bộ capacity vùng dự phòng dành riêng cho dịch vụ của mình.

## 7. Bảo vệ dữ liệu và tính nhất quán khi lỗi

### 7.1. Replica và replication lag

Replication có thể đồng bộ hoặc bất đồng bộ. Đồng bộ có thể giảm nguy cơ mất dữ liệu đã xác nhận nhưng tăng latency và phụ thuộc vào khả năng liên lạc giữa các replica. Bất đồng bộ thường giảm latency nhưng có thể mất các thay đổi chưa kịp sao chép khi primary bị mất.

Theo dõi replication lag, trạng thái replica, commit position và điều kiện promote. Không promote một replica chỉ vì nó đang hoạt động; cần biết dữ liệu gần nhất đã nhận và mức mất dữ liệu có thể xảy ra so với RPO.

### 7.2. Quorum và split-brain

Một số hệ thống phân tán cần quorum để bầu leader hoặc xác nhận ghi. Khi mất kết nối giữa các node, mỗi phía có thể không biết phía kia còn sống hay không. Nếu cả hai phía cùng tự nhận là primary, split-brain có thể gây ghi xung đột và hỏng dữ liệu.

Kiểm tra cơ chế quorum, fencing, lease, epoch hoặc consensus mà hệ thống sử dụng. Trong diễn tập network partition, xác minh chỉ một phía có quyền ghi theo thiết kế và hệ thống còn lại từ chối hoặc chuyển sang chế độ an toàn.

### 7.3. Idempotency và xử lý giao dịch trùng

Khi process hoặc network lỗi sau khi side effect đã xảy ra nhưng trước khi client nhận phản hồi, client có thể gửi lại request. Hệ thống cần cơ chế idempotency key, deduplication hoặc trạng thái giao dịch để tránh tạo hai đơn hàng, hai lần thanh toán hoặc hai sự kiện không mong muốn.

Kiểm thử các điểm lỗi quanh commit: trước ghi, sau ghi nhưng trước response, sau publish nhưng trước ack, và khi retry từ client. Kiểm tra kết quả trong database và hệ thống phụ thuộc, không chỉ response HTTP.

### 7.4. Message delivery và backlog

Với queue hoặc event stream, xác định semantics at-most-once, at-least-once hoặc exactly-once trong phạm vi công nghệ và ứng dụng. Exactly-once ở một tầng không tự động bảo đảm side effect xuyên nhiều hệ thống chỉ xảy ra một lần.

Kiểm tra message chưa ack, consumer restart, redelivery, poison message, dead-letter queue và thứ tự sự kiện. Sau khi consumer phục hồi, backlog phải drain mà không làm downstream quá tải hoặc vi phạm thứ tự nghiệp vụ.

### 7.5. Backup và phục hồi dữ liệu

Replication không thay thế backup. Một lỗi logic, thao tác xóa nhầm hoặc mã độc có thể được sao chép sang replica. Cần có bản sao lưu độc lập, quyền truy cập tách biệt và restore test. Sau failover hoặc restore, xác minh tính toàn vẹn, đối soát dữ liệu và RPO/RTO đã phê duyệt.

## 8. Cơ chế ứng dụng hỗ trợ chịu lỗi

### 8.1. Timeout và retry có giới hạn

Mọi lời gọi tới phụ thuộc nên có timeout phù hợp với ngân sách latency của request. Retry chỉ nên áp dụng cho lỗi có khả năng tạm thời và thao tác an toàn khi thực hiện lại. Dùng exponential backoff và jitter để tránh nhiều client retry cùng lúc.

Retry không giới hạn có thể khuếch đại sự cố: một dependency chậm làm request tồn đọng, client retry tạo thêm tải và dependency càng khó phục hồi. Cần retry budget, giới hạn tổng thời gian và phân biệt lỗi có thể retry với lỗi nghiệp vụ không thể khắc phục bằng retry.

### 8.2. Circuit breaker

Circuit breaker tạm ngừng lời gọi tới dependency khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, cho phép dependency có thời gian phục hồi và bảo vệ tài nguyên của caller. Sau một khoảng thời gian, breaker chuyển sang trạng thái half-open để thử một số request trước khi đóng lại.

Kiểm tra threshold, open duration, half-open probe, metric và fallback. Nếu breaker quá nhạy, chức năng có thể bị ngắt dù dependency vẫn hoạt động; nếu quá chậm, caller có thể bị treo và cạn thread/connection.

### 8.3. Bulkhead và giới hạn concurrency

Bulkhead tách tài nguyên cho các nhóm chức năng hoặc phụ thuộc để một lỗi không chiếm hết thread, connection hoặc worker của toàn ứng dụng. Giới hạn concurrency và queue size giúp hệ thống từ chối tải vượt khả năng một cách có kiểm soát.

Kiểm tra pool riêng cho dependency quan trọng, giới hạn số request đồng thời, queue capacity và hành vi khi pool cạn. Không tạo quá nhiều pool hoặc thread khiến tài nguyên bị phân mảnh và khó dự báo.

### 8.4. Graceful degradation

Khi một thành phần lỗi, dịch vụ có thể duy trì chức năng cốt lõi bằng cách tạm tắt hoặc giảm chức năng phụ trợ. Ví dụ, trang sản phẩm có thể tạm bỏ gợi ý cá nhân hóa khi recommendation service lỗi; Order API vẫn nhận đơn nhưng trì hoãn email thông báo trong queue.

Degraded mode phải được định nghĩa cùng nghiệp vụ: chức năng nào có thể tắt, dữ liệu nào được phép trì hoãn, thông báo nào hiển thị cho người dùng và ai có quyền bật/tắt. Tránh fallback trả dữ liệu cũ hoặc mặc định thành công nếu điều đó có thể gây quyết định sai hoặc mất dữ liệu.

### 8.5. Load shedding và backpressure

Load shedding từ chối hoặc hạ ưu tiên một phần tải khi hệ thống gần quá tải, bảo vệ luồng quan trọng. Backpressure làm chậm producer hoặc giới hạn tốc độ gửi khi consumer không theo kịp. Hai cơ chế cần có ngưỡng, hành vi và thông điệp lỗi rõ ràng.

Nếu từ chối request, dùng mã lỗi và hướng retry phù hợp; tránh khiến client retry tức thì. Với queue, giới hạn backlog, tuổi message và dung lượng lưu trữ để tránh đầy disk hoặc vi phạm retention.

## 9. Kiểm thử fault tolerance có kiểm soát

### 9.1. Nguyên tắc thiết kế thử nghiệm

Một thử nghiệm tốt có giả thuyết rõ, phạm vi nhỏ, tiêu chí thành công, điều kiện dừng và cách khôi phục. Bắt đầu ở môi trường test hoặc staging đại diện; với thử nghiệm production, cần phê duyệt phù hợp, giới hạn blast radius và giám sát trực tiếp.

Trước khi gây lỗi, xác nhận:

- Đã có baseline và dashboard theo dõi.
- Người trực, người điều phối và owner phụ thuộc biết thời điểm thử.
- Có thể dừng thử nghiệm và phục hồi trạng thái.
- Không ảnh hưởng dữ liệu thật ngoài phạm vi cho phép.
- Có quota/capacity dự phòng để hấp thụ chuyển tải.
- Các hệ thống hỗ trợ như DNS, IAM, KMS và observability sẵn sàng.

### 9.2. Chaos engineering và fault injection

Chaos engineering là cách thử nghiệm có giả thuyết để quan sát hệ thống dưới điều kiện lỗi thực tế hoặc được mô phỏng. Fault injection có thể gồm kill process, dừng container, chặn network, tăng latency, làm đầy một giới hạn hoặc mô phỏng mất zone.

Không nên tạo lỗi ngẫu nhiên không có giới hạn rồi xem kết quả là bằng chứng. Bắt đầu với một fault domain, tăng dần độ phức tạp sau khi hiểu kết quả. Một thử nghiệm có thể được coi là thành công khi hệ thống duy trì hành vi đã định nghĩa và đội vận hành phát hiện/ứng phó đúng, ngay cả khi thử nghiệm phát hiện ra một khoảng trống cần sửa.

### 9.3. Game day và tabletop exercise

Game day là buổi diễn tập thực hành với các nhóm kỹ thuật và vận hành. Tabletop exercise mô phỏng quyết định, liên lạc và phân vai mà không nhất thiết tạo lỗi kỹ thuật. Hai hình thức bổ sung cho nhau: tabletop tìm khoảng trống về quy trình; game day kiểm tra hành vi thực tế của hệ thống.

Kịch bản nên có incident commander, người thực hiện kỹ thuật, người quan sát, người ghi timeline và người phụ trách truyền thông. Người quan sát ghi lại thời gian phát hiện, thời gian quyết định, thao tác thực hiện, kết quả và điểm cần cải thiện.

### 9.4. Điều kiện dừng

Thử nghiệm phải dừng nếu xảy ra một trong các điều kiện đã định nghĩa, ví dụ:

- Error rate hoặc latency vượt ngưỡng an toàn.
- SLO burn rate tăng nhanh hoặc luồng nghiệp vụ quan trọng ngừng hoạt động.
- Capacity dự phòng gần chạm ngưỡng hoặc xuất hiện lỗi lan sang dịch vụ khác.
- Dữ liệu có nguy cơ mất, sai lệch hoặc xử lý trùng ngoài phạm vi thử.
- Không còn khả năng rollback hoặc người điều phối mất liên lạc.

Điều kiện dừng cần được cấu hình và phân công người có quyền kích hoạt. Không đợi tới khi thử nghiệm kết thúc mới xem lại mức độ ảnh hưởng.

## 10. Quy trình diễn tập mất process, node hoặc zone

### Bước 1: Chọn một luồng và failure domain

Chọn luồng nghiệp vụ quan trọng, thành phần sẽ bị tác động và failure domain cụ thể. Ghi rõ những thành phần không nằm trong phạm vi để tránh nhầm kết quả.

### Bước 2: Định nghĩa giả thuyết và tiêu chí

Ví dụ: “Khi một pod API bị dừng, load balancer loại endpoint đó trong thời gian mục tiêu; request mới tiếp tục thành công qua replica khác; giao dịch đã commit không bị tạo trùng; on-call nhận cảnh báo nếu phục hồi vượt ngưỡng.”

### Bước 3: Xác minh điều kiện an toàn

Kiểm tra người trực, dashboard, runbook, quota, backup, dữ liệu thử và điều kiện dừng. Đảm bảo thử nghiệm có thể rollback và không tác động ngoài phạm vi được phép.

### Bước 4: Ghi baseline

Thu thập throughput, latency, error rate, saturation, replica count, queue lag, replication lag và các tín hiệu nghiệp vụ. Ghi timestamp đồng bộ để dựng timeline.

### Bước 5: Tạo lỗi có kiểm soát

Thực hiện đúng thao tác đã phê duyệt: dừng process, làm node unavailable hoặc mô phỏng mất zone. Chỉ thay đổi một yếu tố trong lần thử đầu để dễ xác định nguyên nhân.

### Bước 6: Quan sát phát hiện và chuyển đổi

Ghi thời điểm fault xảy ra, health check phát hiện, alert được gửi, người trực xác nhận, traffic chuyển đổi, replica mới sẵn sàng và luồng nghiệp vụ phục hồi.

### Bước 7: Xác minh dữ liệu và trải nghiệm

Chạy giao dịch đại diện, đối chiếu trạng thái trong database và các hệ thống phụ thuộc, kiểm tra duplicate, missing message, backlog và consistency. Xác nhận người dùng thấy hành vi đúng hoặc thông báo suy giảm đã định nghĩa.

### Bước 8: Khôi phục và đóng thử nghiệm

Đưa hệ thống về topology mong muốn, xác minh node/zone cũ không còn trạng thái ghi xung đột, backlog đã xử lý và cảnh báo trở lại bình thường. Ghi phát hiện, owner và thời hạn.

## 11. Ví dụ minh họa: Order API mất một node

Giả sử Order API chạy ba replica trên Kubernetes, phân bố qua ba node và gửi sự kiện tới message broker sau khi ghi đơn vào database. Mục tiêu là vẫn nhận đơn khi một node bị mất, trong giới hạn latency và error rate đã thống nhất.

**Trước thử nghiệm:** nhóm xác nhận topology spread phân bố replica, cluster còn capacity để reschedule, database và broker không nằm trong cùng failure domain với node thử. Dashboard hiển thị request rate, error rate, latency, pod readiness, node condition, database connection và consumer lag. On-call biết runbook và điều kiện dừng.

**Tạo lỗi:** nhóm mô phỏng node thử nghiệm mất kết nối. Kubernetes phát hiện node không sẵn sàng; traffic không còn được gửi tới pod trên node lỗi sau khi endpoint được cập nhật. Scheduler tạo pod thay thế trên node khác.

**Quan sát:** trong thời gian chuyển đổi, một số request đang xử lý có thể thất bại. Client retry với idempotency key; API kiểm tra khóa để không tạo đơn trùng. Database giữ trạng thái đơn đã commit. Outbox publisher tiếp tục phát sự kiện sau khi process mới sẵn sàng.

**Xác minh:** nhóm so sánh số request, số đơn đã commit và số sự kiện được xử lý. Kiểm tra không có duplicate ngoài quy tắc, không mất giao dịch đã xác nhận và queue backlog trở lại bình thường. Đo thời gian phát hiện node, reschedule, readiness và phục hồi SLI.

**Phát hiện giả định:** nếu pod thay thế không được tạo vì node pool đã chạm quota, hệ thống có thể chỉ còn hai replica và không đủ reserve cho tải peak. ORR phải ghi khoảng trống về capacity/quota và giao owner xử lý. Nếu cảnh báo node lỗi tới đúng người nhưng runbook không chỉ cách kiểm tra volume attach, cần cập nhật runbook và diễn tập lại.

Ví dụ cho thấy kết quả không chỉ là pod mới chạy. Cần chứng minh luồng tạo đơn tiếp tục đúng, dữ liệu nhất quán, capacity còn đủ và đội vận hành có thể xử lý tình huống.

## 12. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Failure domain | Sơ đồ topology, placement và phụ thuộc dùng chung | Chọn một thành phần và xác định blast radius nếu nó mất |
| Redundancy | Replica, quorum, zone placement và capacity | Kiểm tra replica thực tế nằm ở failure domain độc lập |
| Detection | Health check, timeout, alert và synthetic check | Tạo lỗi thử và đo thời gian phát hiện/loại khỏi traffic |
| Process failure | Restart policy, graceful shutdown, idempotency | Dừng một process và kiểm tra request/message đang xử lý |
| Node failure | Scheduler, PDB, topology spread, storage attach | Mô phỏng node unavailable và đo reschedule/recovery |
| Zone failure | Failover plan, quota, routing và replication | Diễn tập chuyển tải và kiểm tra năng lực vùng còn lại |
| Data integrity | Replication lag, transaction log, deduplication và reconciliation | Đối soát giao dịch trước/sau thử nghiệm |
| Degraded mode | Feature flag, load shedding, fallback và policy | Làm lỗi dependency và xác minh chức năng cốt lõi tiếp tục |
| Operations | Runbook, on-call, escalation và incident roles | Yêu cầu người trực thực hiện kịch bản theo tài liệu |
| Recovery | Timeline, RTO/RPO result, backlog drain và failback | Đối chiếu kết quả thực tế với mục tiêu đã phê duyệt |

Bằng chứng cần gắn với artifact, cấu hình, môi trường, failure domain, thời điểm và người thực hiện. Báo cáo chỉ ghi “test passed” mà không có timeline, metric và tiêu chí không đủ để đánh giá khả năng lặp lại.

### 12.1. Đánh giá kết quả

Có thể phân loại kết quả diễn tập:

- **Đạt:** hệ thống đáp ứng tiêu chí chức năng, dữ liệu, thời gian và vận hành đã thống nhất.
- **Đạt có điều kiện:** còn khoảng trống giới hạn, có biện pháp giảm thiểu đang hoạt động, owner, hạn xử lý và cách theo dõi.
- **Chưa đạt:** dịch vụ vượt ngưỡng ảnh hưởng, mất dữ liệu ngoài RPO, không đủ capacity, failover sai hoặc không có người xử lý cần thiết.
- **Không kết luận:** thử nghiệm không đủ điều kiện, thiếu tín hiệu hoặc phạm vi không đại diện; cần thiết kế lại và thử lại.

Không biến một thử nghiệm không kết luận thành đạt. Nếu một lỗi không thể tạo được do giới hạn môi trường, ghi rõ điều đó và xác định bằng chứng thay thế hoặc kế hoạch thử ở môi trường phù hợp.

## 13. Runbook và vai trò trong sự cố

Runbook cho fault tolerance cần mô tả:

1. Triệu chứng và điều kiện kích hoạt.
2. Dashboard, logs, traces và event cần kiểm tra.
3. Cách xác định failure domain và phạm vi ảnh hưởng.
4. Điều kiện chuyển đổi tự động hoặc thao tác failover thủ công.
5. Quyền cần thiết và người có quyền phê duyệt.
6. Cách xác minh dữ liệu, quorum, replica và endpoint.
7. Điều kiện chuyển sang degraded mode hoặc load shedding.
8. Cách khôi phục, failback và xử lý backlog.
9. Kênh thông báo, escalation và xác nhận kết thúc.

Với sự cố lớn, incident commander điều phối, kỹ sư chuyên trách thực hiện thao tác, người ghi nhận giữ timeline và bộ phận truyền thông cập nhật trạng thái. Phân vai rõ giúp tránh nhiều người cùng thực hiện failover hoặc thay đổi cấu hình đồng thời.

## 14. Những sai lầm thường gặp

**Chỉ đếm số replica.** Replica có thể nằm cùng node hoặc zone. Kiểm tra placement và failure domain thực tế.

**Chỉ thử graceful drain.** Drain có thể không bộc lộ hành vi khi node hoặc process chết đột ngột. Cần kịch bản phù hợp cho cả shutdown có kiểm soát và mất đột ngột.

**Restart mọi instance khi dependency lỗi.** Health check phụ thuộc quá nhiều vào hệ thống bên ngoài có thể khiến toàn bộ instance cùng restart. Phân biệt liveness và readiness.

**Retry không giới hạn.** Retry storm có thể làm dependency quá tải hơn. Dùng timeout, retry budget, backoff, jitter và circuit breaker.

**Failover mà không kiểm tra dữ liệu.** Replica có thể lag hoặc hai phía cùng ghi. Xác minh replication, quorum, fencing và đối soát.

**Vùng dự phòng thiếu quota.** Có cấu hình DR nhưng không thể cấp đủ compute, IP hoặc storage khi cần. Kiểm tra quota và diễn tập chuyển vùng.

**Không thử failback.** Chuyển sang vùng dự phòng thành công chưa chứng minh có thể trở về vùng chính an toàn. Lập kế hoạch đồng bộ và thử failback riêng.

**Không có tiêu chí dừng thử nghiệm.** Một fault injection có thể lan sang dịch vụ khác. Xác định blast radius, guardrail, người điều phối và điều kiện abort trước khi thử.

**Chỉ nhìn metric hạ tầng.** CPU và pod count có thể bình thường trong khi giao dịch sai hoặc message bị mất. Kiểm tra luồng nghiệp vụ và tính toàn vẹn dữ liệu.

## 15. Checklist kiểm tra fault tolerance trước production

### Thiết kế và failure domain

- [ ] Đã xác định process, node, zone, region và dependency failure domain.
- [ ] Replica được phân bố qua các miền lỗi độc lập theo yêu cầu.
- [ ] Các điểm lỗi tập trung và shared dependencies được ghi nhận.
- [ ] Capacity sau khi mất thành phần/miền lỗi đáp ứng mức dịch vụ yêu cầu.

### Phát hiện và chuyển đổi

- [ ] Liveness, readiness, startup probe và synthetic check có mục đích rõ.
- [ ] Timeout và failure detection được hiệu chỉnh theo hành vi thực tế.
- [ ] Traffic loại thành phần lỗi và chuyển sang thành phần khỏe đúng cách.
- [ ] Restart, reschedule, failover và failback có runbook và owner.

### Dữ liệu và hành vi ứng dụng

- [ ] Request/message đang xử lý có hành vi retry hoặc recovery an toàn.
- [ ] Có idempotency/deduplication cho thao tác có side effect.
- [ ] Replication lag, quorum, fencing và split-brain được kiểm soát.
- [ ] Queue backlog, dead-letter và thứ tự message được kiểm tra.
- [ ] Backup/restore, RPO/RTO và data reconciliation có bằng chứng.
- [ ] Graceful degradation, load shedding và backpressure được định nghĩa.

### Diễn tập và vận hành

- [ ] Có scenario test cho process, node và failure domain phù hợp.
- [ ] Thử nghiệm có giả thuyết, baseline, tiêu chí đạt và điều kiện dừng.
- [ ] Người trực nhận đúng cảnh báo và có thể thực hiện runbook.
- [ ] Timeline phát hiện, chuyển đổi và phục hồi được ghi nhận.
- [ ] Phát hiện có owner, mức ưu tiên, thời hạn và biện pháp giảm thiểu.
- [ ] Có kế hoạch thử lại và rà soát khi kiến trúc hoặc tải thay đổi.

## 16. Duy trì khả năng chịu lỗi trong vòng đời dịch vụ

Khả năng chịu lỗi thay đổi khi thêm replica, chuyển node pool, đổi database, cập nhật broker, thay DNS, tăng tải hoặc thay nhà cung cấp. Service owner và technical owner cần rà soát failure domain khi có thay đổi ảnh hưởng tới topology hoặc phụ thuộc. Các bài diễn tập cần lặp lại theo mức độ quan trọng và sau những thay đổi lớn.

Sau mỗi sự cố hoặc game day, phân tích điều gì phát hiện đúng, điều gì phát hiện muộn, hành vi nào gây tác động dây chuyền và giả định nào không còn đúng. Chuyển phát hiện thành hành động có owner và hạn xử lý; cập nhật kiến trúc, cảnh báo, runbook, capacity plan và tiêu chí ORR khi cần.

Một dịch vụ có cơ sở để được đánh giá là chịu lỗi khi đội ngũ có thể chỉ ra failure domain, dự đoán hành vi khi thành phần mất, quan sát được quá trình chuyển đổi, bảo vệ dữ liệu và duy trì luồng nghiệp vụ trong giới hạn đã phê duyệt. Bằng chứng từ thử nghiệm process, node và zone giúp xác nhận rằng dự phòng thực sự hoạt động và đội vận hành có thể ứng phó khi production gặp lỗi.
