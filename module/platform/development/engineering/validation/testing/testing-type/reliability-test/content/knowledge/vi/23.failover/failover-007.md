# Năng lực phần dự phòng khi phải gánh thêm tải

Một kiến trúc có nhiều replica hoặc nhiều availability zone chưa chắc đã chịu được sự cố. Khi một node, zone hoặc region ngừng phục vụ, traffic và công việc của nó phải chuyển sang phần còn lại. Nếu phần dự phòng chỉ đủ chạy trong điều kiện bình thường, failover có thể làm các replica còn sống quá tải, kéo theo timeout, retry storm, queue backlog và lỗi dây chuyền.

Kiểm thử độ tin cậy cần xác minh **năng lực phần dự phòng sau khi nhận thêm tải** (failover capacity). Câu hỏi cốt lõi là: sau khi mất một failure domain theo thiết kế, phần còn lại có đủ năng lực duy trì hành trình quan trọng, đáp ứng SLI/SLO và tiếp tục xử lý dữ liệu an toàn hay không? Cần tính cả tải được chuyển đến, chi phí phục hồi, thời gian autoscaling, dependency dùng chung và headroom còn lại.

Bài học này thuộc chương **Chuyển đổi dự phòng** của module **kiểm thử độ tin cậy**. Nội dung hướng dẫn cách ước lượng capacity sau failover, nhận diện bottleneck, thiết kế workload và kịch bản thử, đồng thời thu thập bằng chứng về hiệu năng, dữ liệu và thời gian phục hồi theo RTO/RPO.

## 1. Failover làm thay đổi phân bố tải như thế nào?

Trong trạng thái bình thường, traffic thường được phân phối giữa nhiều node, replica, zone hoặc region. Khi một phần ngừng hoạt động, phần còn lại phải xử lý thêm request, connection, message và tác vụ nền.

Ví dụ, ba zone đang chia đều 900 RPS. Mỗi zone xử lý khoảng 300 RPS. Khi một zone mất, 600 RPS của hai zone còn lại phải được xử lý bởi hai zone đó; nếu traffic của zone mất cũng được chuyển sang, mỗi zone còn lại phải xử lý khoảng 450 RPS. Tải trên mỗi zone tăng 50% so với trước sự cố.

Failover có thể làm tải tăng theo nhiều cách:

- **Traffic redistribution:** request từ node hoặc zone mất được định tuyến sang replica còn sống.
- **Connection redistribution:** client và connection pool tạo lại kết nối đến endpoint mới, có thể gây connection storm.
- **Retry amplification:** request timeout được gửi lại, làm tổng số lần gọi tăng cao hơn nhu cầu gốc.
- **Queue catch-up:** worker còn sống phải xử lý backlog hoặc message được giao lại.
- **Replication and recovery work:** database, cache hoặc service phải đồng bộ dữ liệu, rebuild index hoặc warm cache.
- **Control-plane activity:** scheduler, service discovery, health check và autoscaler tạo thêm thao tác trong lúc hệ thống đang chịu tải.
- **Dependency concentration:** các replica còn lại cùng gọi một database, cache, DNS hoặc API bên ngoài, làm dependency đó trở thành bottleneck.

Vì vậy, không thể chỉ lấy traffic bình thường chia cho số replica còn sống rồi kết luận hệ thống đủ capacity. Cần đo toàn bộ đường đi của request và công việc sau khi failover.

## 2. Phân biệt capacity bình thường và failover capacity

**Normal capacity** là năng lực xử lý trong topology bình thường, với các thành phần dự kiến đều hoạt động.

**Failover capacity** là năng lực còn lại khi một hoặc nhiều failure domain không còn phục vụ, có tính đến việc traffic được chuyển, trạng thái dữ liệu, dependency, overhead phục hồi và mục tiêu dịch vụ.

**Degraded capacity** là năng lực khi hệ thống vẫn hoạt động nhưng một số tài nguyên hoặc chức năng đã mất. Nó có thể thấp hơn normal capacity và cần được đo theo từng failure scenario.

**Maximum sustainable throughput** là throughput cao nhất có thể duy trì trong cửa sổ đo đã định mà vẫn đáp ứng tiêu chí latency, error rate, backlog, dữ liệu và SLO. Giá trị này cần đo theo đúng workload profile và topology; throughput cực đại trong vài giây không đại diện cho capacity bền vững.

Một hệ thống có thể đạt 2.000 RPS khi đủ ba zone nhưng chỉ duy trì được 1.100 RPS sau khi mất một zone. Nếu peak demand là 1.300 RPS, kiến trúc vẫn có thể thất bại trong tình huống failover dù bình thường còn nhiều headroom.

### 2.1. Capacity phải gắn với SLO

Capacity không chỉ là số request tối đa. Một hệ thống xử lý được 2.000 RPS nhưng p99 vượt ngưỡng, error rate tăng hoặc dữ liệu không nhất quán thì không thể xem đó là capacity đáp ứng yêu cầu.

Khi đo capacity, cần định nghĩa đồng thời:

- Arrival rate và completed throughput.
- Operation mix và kích thước payload.
- Latency p50/p95/p99.
- Tỷ lệ lỗi, timeout và request bị từ chối.
- Queue depth, oldest message age và consumer lag.
- Tài nguyên compute, connection, storage và network.
- Tính đúng đắn của transaction và invariant dữ liệu.
- Thời gian phục hồi và cửa sổ ổn định sau failover.

Capacity nên được biểu diễn dưới dạng: “hệ thống duy trì X RPS trong Y phút với profile Z, p95/p99 và error rate nằm trong mục tiêu, backlog ổn định, dữ liệu đúng trên topology T”. Cách mô tả này có thể kiểm chứng và so sánh được.

## 3. Ước lượng tải trên phần còn lại

Với một cụm có \(n\) đơn vị phục vụ tương đương, tải tổng \(L\) và phân phối đều, tải trung bình trên mỗi đơn vị trước sự cố là:

\[
L_{\text{normal per unit}} = \frac{L}{n}
\]

Khi mất một đơn vị và toàn bộ tải được chuyển sang \(n-1\) đơn vị còn lại:

\[
L_{\text{after failure per unit}} = \frac{L}{n-1}
\]

Hệ số tăng tải trên mỗi đơn vị là:

\[
F = \frac{n}{n-1}
\]

Ví dụ:

| Số đơn vị ban đầu | Còn lại sau khi mất một đơn vị | Hệ số tải trên mỗi đơn vị còn lại |
|---:|---:|---:|
| 2 | 1 | 2,00× |
| 3 | 2 | 1,50× |
| 4 | 3 | 1,33× |
| 5 | 4 | 1,25× |
| 6 | 5 | 1,20× |

Đây là mô hình đơn giản giả định các đơn vị có capacity tương đương, tải phân phối đều và không có overhead. Trong thực tế, traffic có thể phân phối lệch, zone có số replica khác nhau, request có chi phí khác nhau và dependency có thể dùng chung.

### 3.1. Tính utilization sau failover

Nếu mỗi đơn vị còn sống có sustainable capacity \(C\), utilization lý thuyết sau khi chuyển tải đều là:

\[
U_{\text{after}} = \frac{L}{(n-1)C}
\]

Ví dụ, ba zone có capacity bền vững 500 RPS mỗi zone và tổng tải 900 RPS. Khi một zone mất, hai zone còn lại mỗi zone nhận khoảng 450 RPS:

\[
U_{\text{after}} = \frac{900}{2 \times 500} = 90\%
\]

Hệ thống còn 10% capacity theo mô hình này. Tuy nhiên, nếu failover tạo thêm 10% retry hoặc recovery traffic, tải thực có thể vượt 500 RPS mỗi zone. Vì thế cần đo tải thực sau chuyển đổi và tính đến overhead.

### 3.2. Mô hình tổng quát theo capacity không đồng đều

Nếu mỗi node hoặc zone có capacity khác nhau, không nên dùng phép chia đều. Hãy mô hình hóa tải được định tuyến đến từng đơn vị:

\[
L_i^{\text{after}} = \sum_j L_j \times r_{j \rightarrow i} + H_i
\]

Trong đó:
- \(L_j\) là tải phát sinh từ vùng hoặc nhóm client j.
- \(r_{j \rightarrow i}\) là tỷ lệ tải từ j được chuyển đến đơn vị i.
- \(H_i\) là overhead bổ sung trên i, như retry, replication hoặc recovery work.

Điều kiện cơ bản là:

\[
L_i^{\text{after}} \leq C_i^{\text{sustainable}}
\]

cho từng đơn vị còn sống, đồng thời các SLI và invariant phải đạt. Tổng capacity của cụm có thể đủ nhưng một zone hoặc shard cụ thể vẫn quá tải nếu routing lệch.

## 4. N+1, N+2 và headroom dự phòng

Thiết kế N+1 có nghĩa hệ thống có đủ năng lực để tiếp tục phục vụ mục tiêu khi mất một đơn vị dự phòng trong phạm vi được xác định. N+2 hướng đến việc chịu mất hai đơn vị, nếu yêu cầu và chi phí cho phép.

Cần phân biệt số lượng replica với năng lực dự phòng. Ba replica không tự động là N+1 nếu mỗi replica chỉ đủ xử lý một phần tải và hai replica còn lại không đủ capacity khi một replica mất.

Một cách kiểm tra N+1:
1. Xác định peak demand cần phục vụ.
2. Xác định failure scenario, ví dụ mất một host hoặc một zone.
3. Tính capacity bền vững của các đơn vị còn lại trong topology đó.
4. Trừ capacity bị chiếm bởi overhead, recovery và tải nền.
5. Xác minh phần còn lại vẫn đáp ứng SLO và invariant.
6. Lặp lại với các failure domain khác nhau nếu chúng không tương đương.

### 4.1. Headroom sau failover

Có thể biểu diễn headroom sau failover như sau:

\[
Headroom_{\text{failover}} =
\frac{C_{\text{remaining}}-L_{\text{after}}}
{C_{\text{remaining}}}\times100\%
\]

Trong đó \(C_{\text{remaining}}\) là capacity bền vững của phần còn lại và \(L_{\text{after}}\) là tải thực tế dự kiến hoặc đo được sau failover. Hai đại lượng phải dùng cùng đơn vị và cùng workload profile.

Nếu headroom bằng 0, hệ thống đã ở sát capacity bền vững. Nếu headroom âm, tải vượt năng lực. Nếu headroom dương nhưng rất thấp, một spike nhỏ, retry hoặc biến động dependency có thể làm SLO vi phạm.

Không đặt một ngưỡng headroom chung cho mọi dịch vụ. Mức dự phòng cần dựa trên biến động traffic, thời gian scale, độ bất định của capacity, mức độ quan trọng và số failure domain cần chịu được.

## 5. Những nguồn overhead khi chuyển đổi dự phòng

Tải sau failover thường lớn hơn phần traffic được chuyển đơn thuần.

### 5.1. Retry và timeout

Khi client không nhận được response từ node lỗi, nó có thể retry. Nếu nhiều client cùng retry ngay lập tức, hệ thống nhận một burst lớn đúng lúc capacity đang giảm.

Cần xem:
- Retry có giới hạn số lần không?
- Có exponential backoff và jitter không?
- Retry có tuân theo deadline đầu cuối không?
- Chỉ retry lỗi tạm thời và thao tác idempotent không?
- Có retry ở nhiều tầng cùng lúc làm nhân số lần gọi không?
- Circuit breaker có chặn request đến dependency đang lỗi không?

Một request có thể bị retry ở client, API gateway, service và worker. Nếu mỗi tầng retry nhiều lần, một thao tác nghiệp vụ có thể tạo ra rất nhiều request nội bộ. Hãy đo retry amplification thay vì chỉ nhìn traffic bên ngoài.

### 5.2. Connection storm

Khi endpoint hoặc leader thay đổi, nhiều client có thể đồng loạt mở connection mới. TLS handshake, DNS lookup, authentication và connection pool warm-up tạo thêm tải CPU và network.

Biện pháp có thể gồm:
- Connection pooling với giới hạn hợp lý.
- Jitter khi reconnect.
- Giới hạn tốc độ tạo connection.
- Keepalive và timeout phù hợp.
- Phân tán reconnect theo thời gian.
- Theo dõi connection establishment rate, handshake latency và pool wait.

Kiểm thử nên quan sát thời điểm routing đổi, số connection mới và tác động đến dependency. Một database có thể có đủ query capacity nhưng bị quá tải do hàng nghìn connection mở cùng lúc.

### 5.3. Replication, cache warm-up và recovery work

Sau failover, replica mới hoặc zone dự phòng có thể cần:
- Bắt kịp replication log.
- Tải snapshot hoặc state.
- Warm cache.
- Rebuild index hoặc metadata.
- Rebalance partition.
- Xử lý backlog.
- Kiểm tra và đối soát transaction pending.

Các công việc này tranh tài nguyên với traffic người dùng. Không nên tính toàn bộ CPU hoặc IOPS là dành cho request mới nếu recovery đang diễn ra.

### 5.4. Dependency dùng chung

Ứng dụng có thể được phân bố trên nhiều zone nhưng vẫn dùng chung database primary, cache cluster, identity provider, DNS, KMS hoặc API bên ngoài. Khi một zone mất, tất cả traffic dồn vào các dependency chung và có thể làm chúng quá tải.

Cần lập dependency map và đo capacity tại từng điểm chung. Năng lực của phần dự phòng chỉ bằng năng lực của bottleneck quan trọng nhất trên đường xử lý.

## 6. Capacity theo từng mô hình dự phòng

| Mô hình | Cách cung cấp capacity | Rủi ro khi failover | Điều cần xác minh |
|---|---|---|---|
| Active-active | Nhiều zone/region cùng xử lý traffic | Phần còn lại phải nhận thêm traffic ngay | Capacity sau phân phối lại, consistency và routing |
| Active-passive cold standby | Vùng dự phòng chưa chạy đầy đủ workload | Provision và startup có thể kéo dài | Quota, image, secret, data restore và RTO |
| Active-passive warm standby | Vùng dự phòng chạy ở quy mô nhỏ | Cần scale nhanh khi chuyển đổi | Thời gian scale, capacity cuối cùng và dependency |
| Hot standby | Replica dự phòng sẵn sàng với capacity gần đầy đủ | Chi phí cao; vẫn có thể thiếu capacity khi peak | Readiness, data freshness và traffic switch |
| Multi-region active-active | Nhiều region cùng phục vụ | Traffic và ghi dữ liệu có thể phân bố lệch | Regional capacity, conflict handling và network |

Tên gọi cold/warm/hot standby có thể khác giữa tổ chức. Điều quan trọng là ghi rõ phần nào đã được provision, phần nào đang chạy, dữ liệu mới đến đâu và thời gian để đạt capacity mục tiêu.

### 6.1. Cold standby

Cold standby có thể cần tạo instance, cấp quota, nạp cấu hình, khôi phục dữ liệu và khởi động ứng dụng sau khi sự cố xảy ra. Thời gian provisioning và dependency startup là một phần của RTO.

Kiểm thử cần xác minh quota có sẵn, image/secret/certificate truy cập được, database có thể restore hoặc promote và traffic chỉ được chuyển khi dịch vụ thực sự sẵn sàng.

### 6.2. Warm standby

Warm standby thường chạy một phần capacity ở vùng dự phòng. Khi failover, autoscaling hoặc thao tác vận hành tăng capacity để tiếp nhận tải.

Cần đo:
- Capacity trước khi chuyển.
- Thời gian từ lệnh scale đến replica ready.
- Tốc độ traffic được chuyển.
- Capacity trong giai đoạn scale-up.
- Backlog và latency trong khoảng chờ.
- Capacity ổn định sau khi scale xong.

Nếu traffic chuyển nhanh hơn tốc độ scale, hệ thống có thể có một khoảng suy giảm nghiêm trọng. Có thể cần chuyển traffic theo từng bước hoặc giữ capacity dự phòng lớn hơn.

### 6.3. Hot standby và active-active

Hot standby có thể nhận traffic ngay nhưng vẫn cần xác minh data freshness, connection và cache. Active-active cần kiểm tra cả capacity và tính nhất quán khi nhiều region ghi hoặc xử lý đồng thời.

Không nên coi “replica healthy” là đủ. Một replica chỉ có thể phục vụ an toàn khi có trạng thái dữ liệu phù hợp, dependency sẵn sàng và capacity đủ theo workload.

## 7. Capacity phải được kiểm tra theo từng failure domain

Mất một process, host, rack, zone hoặc region tạo ra mức tải và overhead khác nhau. Nên xây ma trận failure scenario:

| Failure domain mất | Tải chuyển đi đâu? | Dependency cần chú ý | Rủi ro capacity |
|---|---|---|---|
| Process/replica | Các replica cùng service | Connection pool, queue consumer | Replica còn lại nhận thêm request |
| Host/node | Host hoặc node khác | Storage, network, scheduler | Nhiều workload cùng chuyển một lúc |
| Rack/cluster | Cụm hoặc rack khác | Network switch, storage, quorum | Nhiều node và volume cùng phục hồi |
| Availability zone | Các zone còn lại | Cross-zone network, database, NAT, DNS | Traffic tăng mạnh trên mỗi zone |
| Region | Region dự phòng | Replication, DNS, identity, external API | Provisioning, data lag và regional quota |
| Nhà cung cấp/khu vực | Provider hoặc vùng thay thế | Identity, DNS, KMS, network, SaaS | Dependency dùng chung và capacity thay thế |

Đừng chỉ thử một node đại diện nếu các zone hoặc region có cấu hình, quota, hardware và routing khác nhau. Cần xác minh từng failure domain có đặc tính đủ tương đương trước khi suy rộng kết quả.

## 8. Kiểm tra autoscaling và tốc độ bổ sung capacity

Autoscaling có thể bổ sung capacity sau failover nhưng không phải lúc nào cũng đủ nhanh. Có độ trễ giữa lúc tải tăng, metric được thu thập, policy đánh giá, instance được cấp phát, ứng dụng startup và readiness thành công.

Một timeline cần ghi:
- Failure detected.
- Scaling decision.
- Provision request.
- Instance/node allocated.
- Container/process started.
- Readiness passed.
- Traffic assigned.
- Capacity stabilized.

Trong thời gian scale-up, các replica hiện tại phải chịu phần tải chuyển đến. Nếu vượt capacity trước khi instance mới sẵn sàng, hệ thống có thể timeout hoặc từ chối request.

Cần kiểm tra:
- Quota có đủ cho scale-out ở vùng dự phòng không?
- Autoscaler có bị giới hạn bởi metric chậm hoặc ngưỡng sai không?
- Instance startup có phụ thuộc image registry, secret store hoặc control plane đang lỗi không?
- Replica mới có warm cache và đủ dữ liệu không?
- Scale-down có diễn ra quá sớm sau khi traffic dao động không?
- Nhiều service có đồng thời scale và tranh quota không?

Có thể dùng pre-provisioned reserve capacity hoặc minimum replica count để giảm thời gian bổ sung. Chi phí dự phòng cần được cân đối với RTO và mức độ quan trọng của dịch vụ.

## 9. Kiểm tra queue và worker capacity sau failover

Với hệ thống bất đồng bộ, failover có thể làm queue tăng dù API vẫn trả response. Nếu consumer capacity không đủ, message age tăng, giao dịch hoàn tất chậm và backlog kéo dài sau khi traffic đã ổn định.

Các đại lượng cần đo:
- Message arrival rate.
- Completed/acknowledged rate.
- Queue depth.
- Oldest message age.
- Consumer lag hoặc offset lag.
- Redelivery và retry count.
- Dead-letter queue.
- Thời gian drain backlog sau khi capacity được phục hồi.

Nếu arrival rate là \(\lambda\) và consumer xử lý tổng cộng \(\mu\), backlog chỉ giảm khi \(\mu > \lambda\). Nếu \(\mu \leq \lambda\), queue không thể bắt kịp khi tải mới vẫn tiếp tục đến.

Khi failover, consumer throughput có thể giảm vì số worker ít hơn hoặc dependency chậm. Hệ thống cần có giới hạn retry, backpressure và chính sách ưu tiên message quan trọng. Đừng tăng worker vô hạn nếu database hoặc dependency đã là bottleneck; điều đó có thể làm hệ thống tệ hơn.

## 10. Degraded mode và bảo vệ chức năng quan trọng

Khi capacity còn lại không đủ phục vụ mọi chức năng ở mức bình thường, hệ thống có thể cần degraded mode: duy trì các hành trình quan trọng và giảm hoặc tạm ngừng chức năng ít quan trọng hơn.

Ví dụ:
- Giữ tạo đơn và xác nhận trạng thái giao dịch.
- Tạm giảm tần suất cập nhật gợi ý hoặc báo cáo.
- Trì hoãn tác vụ phân tích không đồng bộ.
- Giới hạn request không thiết yếu.
- Dùng cache cho thao tác đọc có thể chấp nhận dữ liệu cũ trong giới hạn.
- Từ chối sớm request vượt quota thay vì để mọi request timeout.

Degraded mode cần được định nghĩa trong yêu cầu và kiểm thử. Cần ghi rõ chức năng nào tiếp tục, chức năng nào bị giới hạn, dữ liệu nào có thể stale và cách phục hồi sau đó. Không được âm thầm bỏ qua giao dịch quan trọng hoặc trả thành công khi side effect chưa được xác nhận.

### 10.1. Load shedding và backpressure

Load shedding chủ động từ chối một phần công việc khi hệ thống gần hoặc vượt capacity. Backpressure làm chậm tốc độ nhận hoặc truyền công việc để bảo vệ downstream.

Kiểm thử cần xác minh:
- Request bị từ chối có mã và trạng thái rõ ràng.
- Client không retry ngay lập tức gây khuếch đại tải.
- Ưu tiên cho hành trình quan trọng được áp dụng đúng.
- Queue và connection pool có giới hạn.
- Khi capacity trở lại, hệ thống tăng tải dần và không tạo recovery storm.
- Không mất hoặc nhân đôi công việc vượt delivery contract.

## 11. Thiết kế workload cho failover capacity test

Workload phải đại diện cho tải sẽ được chuyển đến phần còn lại, không chỉ tải tổng ở trạng thái bình thường.

Một profile nên ghi:
- Arrival rate tổng và phân bổ theo zone/region.
- Operation mix và chi phí từng loại request.
- Concurrency, session và connection count.
- Payload size và data locality.
- Retry policy của client và worker.
- Tải nền như backup, replication, batch job và monitoring.
- Tải recovery như cache warm-up hoặc queue drain.
- Thời gian ramp-up, steady-state, fault, failover và ramp-down.

Nên kiểm tra ít nhất:
1. Normal load trước khi fault.
2. Peak demand trước khi fault.
3. Peak demand sau khi mất một failure domain.
4. Burst trong giai đoạn failover.
5. Tải duy trì sau khi failover hoàn tất.
6. Tải khi recovery hoặc failback diễn ra.

Nếu mục tiêu là xác minh năng lực dự phòng cho peak, không đủ nếu chỉ thử failover ở normal load. Ngược lại, bắt đầu bằng normal load giúp xác minh quy trình trước khi tăng cường độ.

## 12. Trình tự thực hiện một bài kiểm thử failover capacity

### Bước 1: Chốt giả thuyết và failure scenario

Ví dụ: “Khi zone A mất ở peak demand, hai zone còn lại tiếp nhận traffic, duy trì hành trình thanh toán trong SLO, queue không tăng không kiểm soát và không có giao dịch trùng; hệ thống ổn định trong RTO đã phê duyệt.”

### Bước 2: Đo baseline và capacity

- Ghi normal/peak load.
- Đo sustainable throughput của từng zone hoặc node.
- Xác minh operation mix và SLI.
- Ghi dependency capacity và quota.
- Đo headroom ở topology bình thường.
- Ghi phiên bản, cấu hình và placement.

### Bước 3: Xác minh điều kiện an toàn

- Chỉ dùng môi trường và tenant được phép.
- Xác định failure domain mục tiêu.
- Chuẩn bị fault removal và rollback.
- Đặt stop conditions.
- Xác nhận dashboard, log, trace và audit.
- Đảm bảo dữ liệu thử có thể đối soát.

### Bước 4: Tạo tải đại diện

Tăng tải theo profile đã định và giữ steady-state đủ lâu. Xác minh generator thực sự tạo đúng arrival rate, operation mix và concurrency. Ghi metric trước khi fault.

### Bước 5: Tiêm lỗi và quan sát phân phối lại

- Làm mất một replica, host hoặc zone theo kịch bản.
- Xác minh fault có hiệu lực.
- Ghi traffic chuyển đến từng đơn vị còn lại.
- Theo dõi connection storm, retry, queue, dependency và autoscaling.
- Xác minh SLI và business invariant.

### Bước 6: Giữ tải sau failover

Không kết thúc ngay khi leader hoặc replica mới được chọn. Duy trì tải sau failover để xác minh capacity bền vững, queue và tài nguyên. Ghi cả giai đoạn ngay sau chuyển đổi và giai đoạn ổn định.

### Bước 7: Khôi phục và đối soát

- Gỡ fault hoặc phục hồi failure domain.
- Theo dõi failback nếu được thiết kế.
- Đảm bảo không có hai writer hoặc routing sai.
- Đối soát transaction, message và dữ liệu.
- Đo RTO/RPO và thời gian drain backlog.
- Xác minh SLI ổn định sau khi tải giảm.

## 13. Metric và bằng chứng cần thu thập

| Nhóm | Metric/bằng chứng | Câu hỏi |
|---|---|---|
| Traffic | Arrival rate, completed throughput theo node/zone | Traffic có được phân phối đúng không? |
| Capacity | Sustainable throughput, utilization, headroom | Phần còn lại có đủ năng lực không? |
| Latency | p50/p95/p99, timeout | SLO có bị vi phạm trong chuyển đổi không? |
| Errors | Error rate, rejected request, retry amplification | Hệ thống lỗi hay từ chối có kiểm soát? |
| Connection | New connection rate, active/idle pool, handshake | Có connection storm hoặc pool exhaustion không? |
| Queue | Depth, oldest age, consumer lag, redelivery | Backlog có tăng và được xử lý lại không? |
| Dependency | DB connections, lock wait, cache hit, API quota | Bottleneck có chuyển sang dependency không? |
| Autoscaling | Decision, provision time, ready time, quota | Capacity bổ sung có đến kịp không? |
| Data | Transaction audit, duplicate/missing/conflict | Có dữ liệu mất hoặc side effect trùng không? |
| Recovery | Detection, failover, service restore, reconciliation time | RTO/RPO và ổn định sau sự cố có đạt không? |

Metric cần gắn với Experiment ID, Run ID, failure domain, version và timestamp. Nên thu thập ở cả cấp tổng thể và từng node/zone; số liệu tổng có thể che giấu một zone quá tải trong khi zone khác còn rảnh.

## 14. Ví dụ tính capacity: mất một zone ở peak

Giả sử một dịch vụ có ba zone, mỗi zone có sustainable capacity 500 RPS theo cùng operation mix và SLO.

- Peak demand: 900 RPS.
- Normal distribution: 300 RPS mỗi zone.
- Khi mất một zone, traffic được phân phối đều lên hai zone còn lại: 450 RPS mỗi zone.
- Utilization sau failover: 450/500 = 90%.
- Headroom danh nghĩa: 10%.

Nếu retry và recovery overhead làm tăng tải thêm 8% trên traffic chuyển đến, mỗi zone phải xử lý:

\[
450 \times 1.08 = 486\ \text{RPS}
\]

Headroom còn lại chỉ là:

\[
\frac{500-486}{500}\times100\%=2.8\%
\]

Mức dự phòng này rất mỏng. Một biến động traffic nhỏ hoặc một dependency chậm có thể làm SLO vi phạm. Nhóm cần kiểm tra phân phối thực tế, load shedding, retry policy hoặc tăng reserve capacity.

Nếu một zone còn lại chỉ có capacity 450 RPS do cấu hình khác, tổng capacity còn lại là 950 RPS trước overhead nhưng tải có thể phân phối lệch. Chỉ tổng capacity là chưa đủ; phải kiểm tra từng zone và dependency.

## 15. Mẫu đặc tả thí nghiệm

Mẫu YAML sau mô tả bài kiểm thử mất một zone ở peak load. Các giá trị chỉ minh họa, cần thay bằng profile, capacity và ngưỡng được phê duyệt.

~~~yaml
experiment_id: REL-FAILOVER-CAPACITY-007
scenario: peak-load-single-zone-loss
objective: Verify remaining zones sustain peak demand after one zone fails

topology:
  zones: [zone-a, zone-b, zone-c]
  initial_distribution: balanced
  target_failure_domain: zone-a
  remaining_zone_capacity_rps:
    zone-b: 500
    zone-c: 500

workload:
  arrival_rate_rps: 900
  operation_mix: checkout-peak-v3
  duration_minutes: 45
  concurrency_target: recorded-by-generator
  retry_policy: bounded-backoff-with-jitter

preconditions:
  - All zones healthy and ready
  - Sustainable capacity measured with the same workload profile
  - Dependency quotas and database capacity verified
  - Baseline SLI, queue and data invariants recorded
  - Test tenant and fault scope isolated

injection:
  type: zone-unavailable
  target: zone-a
  expected_redistribution:
    zone-b: 450
    zone-c: 450

observations:
  - arrival_rate_by_zone
  - completed_throughput_by_zone
  - latency_p95
  - latency_p99
  - error_rate
  - retry_amplification
  - connection_establishment_rate
  - queue_oldest_message_age
  - database_connection_wait
  - autoscaling_ready_time
  - duplicate_and_missing_transactions

acceptance:
  - Critical journey remains within approved degraded-mode SLO
  - Remaining zones stay below measured sustainable capacity
  - Queue backlog remains bounded and drains within target
  - No duplicate or missing business transaction
  - Dependency quotas are not exceeded
  - Service stabilizes within the approved recovery objective

stop_conditions:
  - Critical SLI exceeds safety threshold
  - Remaining zone reaches unsafe saturation
  - Data invariant is violated
  - Fault affects resources outside the isolated scope

recovery:
  - Restore zone-a connectivity and health
  - Verify routing and capacity rebalance
  - Reconcile transactions and messages
  - Confirm stable SLI window and data consistency

evidence:
  - Per-zone metrics and load-generator output
  - Fault and routing events
  - Autoscaling and dependency logs
  - Transaction reconciliation
  - UTC timeline and run manifest
~~~

Không giả định traffic sẽ phân phối đúng 50/50. Hãy dùng routing metric để xác nhận tỷ lệ thực tế và cập nhật capacity theo phân bố đó.

## 16. Đọc kết quả và quyết định cải thiện

Một bài test có thể cho nhiều loại kết quả:

- **Capacity đủ:** phần còn lại duy trì peak demand, SLI đạt, backlog ổn định và dữ liệu đúng.
- **Capacity đủ nhưng headroom thấp:** SLO hiện tại đạt nhưng ít khả năng hấp thụ spike hoặc overhead bất ngờ.
- **Autoscaling đến muộn:** capacity cuối cùng đủ nhưng khoảng thời gian chờ scale làm vi phạm SLO/RTO.
- **Bottleneck dependency:** compute còn dư nhưng database, cache, queue hoặc API ngoài không đủ capacity.
- **Traffic phân phối lệch:** tổng capacity đủ nhưng một zone hoặc shard bị quá tải.
- **Retry amplification:** tải nội bộ tăng mạnh khi dependency lỗi hoặc client timeout.
- **Recovery backlog kéo dài:** request mới đã ổn định nhưng message cũ chưa được xử lý trong thời gian mục tiêu.
- **Data integrity failure:** throughput và latency đạt nhưng transaction bị mất, trùng hoặc sai trạng thái.

Hành động cải thiện có thể gồm tăng reserve capacity, điều chỉnh placement, cải thiện routing, giới hạn retry, dùng backpressure/load shedding, tối ưu dependency, tăng tốc startup, warm cache hoặc thay đổi degraded mode. Sau thay đổi cần chạy lại cùng profile và failure scenario để xác minh hiệu quả.

Không nên chỉ ghi “scale thêm instance” khi bottleneck thực tế nằm ở database hoặc quota. Mọi đề xuất cần liên kết với metric đã chứng minh điểm nghẽn.

## 17. Những sai lầm thường gặp

- **Chỉ tính tổng capacity:** không thấy một zone hoặc shard bị quá tải do phân phối lệch.
- **Dùng CPU làm đại diện capacity:** database, queue, network hoặc quota có thể bão hòa trước.
- **Đo capacity trong vài giây:** throughput ngắn hạn không phản ánh sustainable throughput.
- **Bỏ qua retry và connection storm:** tải sau failover lớn hơn traffic gốc.
- **Chỉ thử failover ở normal load:** không chứng minh hệ thống chịu được peak demand.
- **Không tính recovery overhead:** replication, cache warm-up và backlog tranh tài nguyên với request.
- **Giả định autoscaling tức thời:** provisioning, startup và readiness đều cần thời gian.
- **Không kiểm tra dependency chung:** compute đa zone vẫn có thể cùng phụ thuộc một database hoặc API.
- **Chỉ nhìn số replica healthy:** replica có thể healthy nhưng không đủ capacity hoặc dữ liệu chưa sẵn sàng.
- **Bỏ qua degraded mode:** cố phục vụ mọi chức năng có thể làm chức năng cốt lõi cũng thất bại.
- **Không kiểm tra queue sau failover:** backlog có thể tồn tại lâu sau khi API phục hồi.
- **Không đối soát dữ liệu:** SLI tốt không bảo đảm transaction đúng.
- **Kết thúc test ngay sau election:** leader được chọn chưa chứng minh service đã phục hồi ổn định.

## 18. Checklist đánh giá năng lực phần dự phòng

- [ ] Peak demand và workload profile có nguồn dữ liệu rõ ràng.
- [ ] Sustainable capacity được đo theo đúng operation mix và SLO.
- [ ] Failure domain mục tiêu và số đơn vị còn lại được xác định.
- [ ] Capacity được tính theo từng node/zone/region, không chỉ tổng.
- [ ] Retry, reconnect, replication, cache warm-up và recovery overhead được tính.
- [ ] Dependency, quota, storage, network và database capacity được kiểm tra.
- [ ] Autoscaling decision, provision time và readiness time được đo.
- [ ] Capacity sau failover được thử ở peak hoặc tải mục tiêu.
- [ ] Queue depth, oldest age, consumer lag và backlog drain được theo dõi.
- [ ] Degraded mode, load shedding và backpressure có tiêu chí rõ.
- [ ] SLI/SLO, error rate và latency được đo trong suốt chuyển đổi.
- [ ] Transaction, idempotency và data invariant được đối soát.
- [ ] RTO/RPO và cửa sổ ổn định sau failover được xác minh.
- [ ] Stop conditions và cách phục hồi môi trường đã được chuẩn bị.
- [ ] Báo cáo nêu rõ headroom còn lại và giới hạn của thí nghiệm.

## 19. Ghi nhớ

Năng lực phần dự phòng phải được đánh giá trong topology sau sự cố, với toàn bộ tải chuyển đến và overhead phát sinh. Tính tổng capacity là chưa đủ; cần xác minh từng node hoặc zone, dependency dùng chung, routing, retry, connection, queue, autoscaling và recovery work. Capacity chỉ có ý nghĩa khi đáp ứng SLI/SLO và giữ đúng dữ liệu trong cửa sổ ổn định.

Hãy thử ở peak demand, đo tải thực sau failover, tính headroom còn lại và xác minh hành trình nghiệp vụ cùng RTO/RPO. Nếu phần còn lại chỉ vừa đủ trong điều kiện lý tưởng, cần đánh giá thêm spike, retry và biến động dependency trước khi kết luận kiến trúc có khả năng chịu lỗi theo yêu cầu.
