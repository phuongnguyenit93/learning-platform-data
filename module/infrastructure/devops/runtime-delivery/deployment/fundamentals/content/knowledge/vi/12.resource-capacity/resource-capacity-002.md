# Giới hạn tài nguyên và biểu hiện thiếu sức chứa khi triển khai

Một phiên bản ứng dụng có thể đúng về mã nguồn và cấu hình nhưng vẫn không thể triển khai nếu môi trường đích không còn đủ tài nguyên để chạy nó. Ngay cả khi ứng dụng khởi động thành công, thiếu CPU, bộ nhớ, dung lượng lưu trữ, kết nối mạng hoặc quota dịch vụ phụ thuộc cũng có thể làm rollout chậm, request tăng lỗi hoặc instance liên tục bị khởi động lại.

**Sức chứa (capacity)** là khả năng hệ thống tiếp nhận và xử lý workload trong các giới hạn tài nguyên và mục tiêu vận hành đã xác định. **Giới hạn tài nguyên (resource limits)** quy định mức tài nguyên một workload hoặc nhóm workload được phép sử dụng. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, hiểu hai khái niệm này giúp nhóm dự báo nhu cầu của phiên bản mới, giữ đủ headroom khi các phiên bản chạy song song và nhận biết dấu hiệu thiếu capacity trước khi mở rộng rollout.

## 1. Phân biệt nhu cầu tài nguyên, giới hạn và sức chứa

Ba khái niệm thường bị nhầm lẫn:

- **Resource request hoặc reservation:** lượng tài nguyên workload cần được cấp hoặc được dùng làm cơ sở lập lịch. Đây thường là mức nền tảng dùng để quyết định có thể đặt workload lên node hoặc phân bổ tài nguyên hay không.
- **Resource limit:** ngưỡng tối đa workload được phép sử dụng đối với tài nguyên có thể giới hạn. Khi chạm ngưỡng, workload có thể bị throttling, từ chối cấp phát thêm hoặc bị kết thúc tùy loại tài nguyên và nền tảng.
- **Capacity khả dụng:** phần tài nguyên thực tế còn có thể cấp cho workload sau khi trừ phần đã dùng, đã đặt trước, dành cho hệ thống và các giới hạn ở cấp node, cluster, account hoặc dịch vụ.

Request không nhất thiết là mức tiêu thụ thực tế; limit cũng không đồng nghĩa hệ thống luôn có sẵn lượng tài nguyên đến mức đó. Ví dụ, một container có memory limit 1 GiB nhưng node không còn đủ bộ nhớ để khởi động container mới thì việc đặt limit không tạo ra thêm RAM. Tương tự, CPU limit cao không bảo đảm ứng dụng nhận được CPU nếu node đang quá tải hoặc quota cấp trên hạn chế.

Capacity cần được đánh giá ở nhiều lớp: process/container, node hoặc máy ảo, cluster, tài khoản cloud và các dịch vụ phụ thuộc như database, queue hay registry. Một lớp còn dư tài nguyên không bù được cho một lớp khác đã chạm giới hạn.

## 2. Những loại tài nguyên cần theo dõi

### CPU

CPU quyết định tốc độ thực thi của thread, xử lý request, mã hóa, nén, garbage collection và tác vụ nền. Khi CPU khan hiếm, thời gian xử lý tăng, hàng đợi request dài hơn và latency p95/p99 có thể xấu đi dù tỷ lệ lỗi ban đầu chưa tăng.

Một workload có CPU limit có thể bị throttling khi vượt mức được cấp trong khoảng thời gian điều tiết. Dấu hiệu thường gặp là tỷ lệ throttling tăng, CPU usage gần limit trong thời gian dài và thời gian phản hồi tăng. CPU request thấp có thể khiến scheduler đánh giá workload nhẹ hơn nhu cầu thực, làm nhiều workload được đặt chung một node và cạnh tranh CPU.

### Bộ nhớ (memory)

Bộ nhớ được dùng cho heap, cache, buffer, thread stack, runtime và thư viện. Khi gần giới hạn, garbage collection có thể chạy thường xuyên, ứng dụng tăng độ trễ hoặc từ chối cấp phát. Khi vượt giới hạn, runtime hoặc hệ điều hành có thể kết thúc process; trong môi trường container, sự kiện này thường được thể hiện qua trạng thái như `OOMKilled`.

Memory request cần phản ánh mức sử dụng bình thường và biến động hợp lý. Memory limit phải đủ cho peak thực tế, bao gồm startup, tải dữ liệu, cache lạnh, tác vụ batch và thời điểm rollout nhiều instance cùng khởi động. Đặt limit quá thấp có thể làm process bị kill lặp lại; đặt quá cao mà không có capacity tương ứng có thể khiến scheduler không thể xếp workload.

### Lưu trữ và I/O

Ứng dụng có thể cần dung lượng cho image cache, log, file tạm, upload, dữ liệu xử lý trung gian và volume. Thiếu dung lượng đĩa hoặc inode có thể khiến image pull thất bại, container không ghi được file, log bị mất hoặc node chuyển sang trạng thái không thể nhận workload mới.

Dung lượng còn trống chưa phản ánh đầy đủ hiệu năng lưu trữ. IOPS, throughput và latency của volume cũng có thể là nút thắt. Một migration hoặc backfill tạo nhiều thao tác ghi có thể làm database chậm dù CPU và memory vẫn còn dư.

### Mạng và kết nối

Mạng có giới hạn về băng thông, packet rate, số kết nối đồng thời, NAT/conntrack table, socket và file descriptor. Khi số kết nối tăng trong rollout, ứng dụng có thể gặp timeout, lỗi mở socket hoặc cạn connection pool. Một node có thể còn CPU và RAM nhưng không thể phục vụ thêm workload do giới hạn mạng hoặc hệ điều hành.

### Tài nguyên và quota ở dịch vụ phụ thuộc

Database có giới hạn connection, transaction, IOPS hoặc throughput; message broker có giới hạn connection, partition, consumer hoặc tốc độ publish; API bên ngoài có rate limit; cloud account có quota về IP, load balancer, volume hoặc instance. Các giới hạn này cũng là một phần của capacity.

Ví dụ, rollout tăng số pod từ 10 lên 16 có thể làm tổng connection pool đến database vượt `max_connections`, dù cluster vẫn đủ CPU và RAM. Vì vậy, phải tính capacity xuyên suốt đường đi của request.

## 3. Biểu hiện thiếu capacity trong quá trình triển khai

Thiếu tài nguyên có thể xuất hiện ở các giai đoạn khác nhau và tạo ra các dấu hiệu khác nhau:

| Dấu hiệu | Nguyên nhân có thể | Ảnh hưởng |
|---|---|---|
| Workload ở trạng thái Pending hoặc không được schedule | Request vượt capacity node, quota hoặc ràng buộc placement | Rollout không tạo đủ instance mới |
| Container bị OOMKilled hoặc restart liên tục | Memory limit quá thấp, memory leak hoặc peak vượt dự kiến | Instance không ổn định, readiness thất bại |
| CPU throttling tăng, latency tăng | CPU limit hoặc capacity node không đủ | Request chậm, queue tăng |
| Image pull hoặc ghi file thất bại | Thiếu disk, inode, registry bandwidth hoặc quyền lưu trữ | Instance không thể khởi động |
| Timeout khi kết nối database/broker | Connection quota, IOPS hoặc throughput phụ thuộc bị chạm ngưỡng | Ứng dụng không ready hoặc xử lý request lỗi |
| Tỷ lệ lỗi tăng khi tăng traffic | Backend hoặc dependency bão hòa | Canary có thể trông ổn ở tải thấp nhưng lỗi khi mở rộng |
| Autoscaler không tăng được replica | Thiếu node, quota cloud hoặc metric không phản ánh đúng tải | Sức chứa không theo kịp nhu cầu |

Một dấu hiệu riêng lẻ chưa đủ để kết luận nguyên nhân. Ví dụ, Pending có thể do node thiếu CPU, nhưng cũng có thể do node selector, affinity, taint, vùng lưu trữ hoặc quota. Cần đối chiếu event, metric và log ở đúng lớp tài nguyên.

## 4. Capacity cần tính cả phần tăng thêm trong rollout

Trong quá trình thay thế phiên bản, hệ thống thường chạy phiên bản cũ và mới song song. Vì thế, tài nguyên cần thiết trong rollout có thể cao hơn mức vận hành ổn định.

Với rolling deployment, số instance tạm thời có thể tăng theo cấu hình surge. Với blue-green, hai pool có thể cùng tồn tại cho đến khi chuyển traffic và xác minh thành công. Canary cần tài nguyên riêng cho backend mới trong khi stable tiếp tục xử lý phần lớn lưu lượng. Migration, cache warm-up và kiểm thử sau triển khai cũng có thể tạo tải bổ sung.

Ví dụ, dịch vụ đang có 10 instance, mỗi instance cần request 500 millicore CPU và 768 MiB memory. Nếu rollout cho phép thêm 3 instance mới, riêng request đã khai báo của phần surge cần thêm 1.5 CPU và 2.25 GiB memory, chưa tính daemon, hệ thống nền, cache image, log và headroom. Nếu không có phần dự phòng này, instance mới có thể Pending và rollout bị mắc kẹt.

Capacity planning cần tính cả:

- Số instance cũ và mới cùng chạy ở đỉnh rollout.
- Tài nguyên của init container, sidecar, agent giám sát và tác vụ migration.
- Mức sử dụng tăng khi cache lạnh hoặc nhiều instance khởi động đồng thời.
- Kết nối đến database, queue, cache và API bên ngoài từ cả hai phiên bản.
- Tài nguyên dự phòng cho node hỏng hoặc workload khác tăng tải cùng lúc.
- Giới hạn quota ở cấp cluster, account và region.

Không nên chỉ tính theo replica count. Một phiên bản mới có thể tiêu thụ nhiều bộ nhớ hơn do cache hoặc runtime thay đổi; một sidecar mới có thể tăng CPU và network; một migration có thể làm I/O database tăng mạnh.

## 5. Headroom và giới hạn an toàn

**Headroom** là phần capacity được giữ lại để hấp thụ biến động tải, rollout, lỗi node hoặc nhu cầu tăng đột ngột. Nếu hệ thống vận hành liên tục sát giới hạn, một thay đổi nhỏ hoặc một node hỏng có thể khiến nhiều workload không thể schedule.

Headroom nên được xác định theo loại tài nguyên và mức độ quan trọng của dịch vụ. CPU có thể chia sẻ linh hoạt hơn memory; memory cần tránh overcommit quá mức nếu workload có peak khó dự đoán. Database connection cần dự phòng cho tác vụ quản trị, migration và các dịch vụ khác. Storage cần dung lượng cho log tăng đột biến và thao tác thay thế image.

Một cách đánh giá đơn giản là so sánh peak demand dự kiến với allocatable capacity sau khi đã trừ phần dành cho hệ thống và dự phòng lỗi. Không có một tỷ lệ headroom chung phù hợp với mọi nền tảng; cần dựa trên lịch sử tải, tốc độ tăng, thời gian cấp phát thêm tài nguyên và mục tiêu phục hồi.

Nếu cluster chỉ đủ capacity khi mọi node đều khỏe, nhóm cần xác định rõ điều gì xảy ra khi mất một node. Với dịch vụ quan trọng, nên tính capacity theo kịch bản N-1 hoặc failure domain phù hợp: hệ thống vẫn có thể duy trì mức phục vụ tối thiểu sau khi mất một phần hạ tầng.

## 6. Requests, limits, quota và overcommit

Trong các nền tảng điều phối container, resource request thường được dùng để lập lịch và phân bổ; resource limit kiểm soát mức sử dụng tối đa. Cần hiểu semantics cụ thể của nền tảng vì CPU, memory và ephemeral storage có hành vi giới hạn khác nhau.

**Request quá thấp:** scheduler có thể đặt quá nhiều workload lên cùng node. Khi tải tăng, các workload tranh chấp tài nguyên, gây throttling hoặc latency cao.

**Request quá cao:** workload khó được xếp lịch dù mức dùng thực tế thấp, dẫn đến lãng phí capacity và Pending kéo dài.

**Limit quá thấp:** ứng dụng bị throttling, OOM hoặc không đủ dung lượng xử lý startup/peak.

**Limit quá cao hoặc không có limit:** một workload lỗi có thể chiếm tài nguyên của workload khác. Nếu nền tảng cho phép overcommit, cần hiểu cơ chế ưu tiên và hành vi khi node chịu áp lực.

**Quota cấp namespace/project/account:** tổng request, số object hoặc tài nguyên có thể bị giới hạn dù node còn tài nguyên. Khi chạm quota, việc tạo replica hoặc tài nguyên phụ trợ có thể bị từ chối.

Requests và limits nên được hiệu chỉnh bằng dữ liệu quan sát ở môi trường gần production. Dùng mức trung bình làm cơ sở duy nhất dễ bỏ sót startup peak và tải đột biến. Cần xem phân bố p95/p99, mức peak, thời gian duy trì peak và mức tăng theo từng lần phát hành.

## 7. Autoscaling không thay thế capacity planning

Autoscaling có thể tăng replica hoặc cấp thêm node khi tải tăng, nhưng nó không tạo capacity tức thời và không thể vượt quota hoặc giới hạn của dịch vụ phụ thuộc.

Horizontal scaling thêm instance phù hợp khi workload có thể chia nhỏ và backend phụ thuộc chịu được thêm kết nối. Vertical scaling tăng CPU hoặc memory cho từng instance, nhưng có thể cần restart và bị giới hạn bởi kích thước máy. Cluster/node autoscaling bổ sung node khi scheduler không thể đặt workload, nhưng cần thời gian cấp phát, tải image và khởi tạo node.

Các giới hạn cần tính đến:

- Metric kích hoạt có thể trễ so với tải thực tế.
- Thời gian tạo node, tải image và startup ứng dụng tạo ra khoảng trễ trước khi capacity mới sẵn sàng.
- Quota cloud, IP, volume hoặc vùng có thể ngăn scale-out.
- Database hoặc API bên ngoài có thể bão hòa trước khi ứng dụng đạt số replica mong muốn.
- Scale-out có thể làm tăng chi phí hoặc tạo hiệu ứng khuếch đại khi retry và connection pool không được giới hạn.

Vì vậy, autoscaling cần đi cùng minimum/maximum replica, quota, headroom, startup time, connection budget và kiểm thử tải. Trong rollout, có thể cần cấp capacity trước hoặc giới hạn tốc độ tăng traffic để autoscaler có thời gian phản ứng.

## 8. Phân biệt thiếu capacity với lỗi ứng dụng

Triệu chứng có thể giống nhau: readiness thất bại, request timeout hoặc process restart. Để phân biệt, hãy đối chiếu tín hiệu ở nhiều lớp:

| Quan sát | Gợi ý thiếu capacity | Gợi ý lỗi ứng dụng/cấu hình |
|---|---|---|
| CPU | Throttling hoặc usage bão hòa cùng lúc latency tăng | CPU thấp nhưng process crash hoặc không mở listener |
| Memory | Working set sát limit, OOM event, restart khi peak | Lỗi cấu hình hoặc exception xảy ra dù memory còn dư |
| Scheduler | Pending kèm event insufficient resources/quota | Pending do node selector, affinity hoặc image policy |
| Storage | Disk/inode đầy, I/O latency tăng | Đường dẫn sai hoặc quyền file không hợp lệ |
| Dependency | Connection count, IOPS, rate limit hoặc queue backlog chạm ngưỡng | DNS sai, credential sai hoặc endpoint không tồn tại |
| Traffic | Lỗi tăng theo tải hoặc số replica | Lỗi tái hiện cả khi tải thấp và tài nguyên dư |

Một cách điều tra hiệu quả là so sánh phiên bản mới với phiên bản ổn định dưới cùng loại tải. Nếu cả hai cùng chậm khi node hoặc database bão hòa, nguyên nhân có thể nằm ở capacity chung. Nếu chỉ phiên bản mới tăng memory hoặc mở nhiều connection hơn, thay đổi trong artifact hoặc cấu hình có thể là nguyên nhân trực tiếp.

## 9. Ví dụ: rolling update bị mắc ở trạng thái Pending

Giả sử `orders-api` đang chạy 12 replica trên một cluster. Mỗi replica khai báo CPU request 500 millicore và memory request 768 MiB. Cluster còn một phần CPU nhưng memory allocatable gần hết do các workload khác. Rolling update được cấu hình cho phép thêm 3 replica mới trước khi thay thế instance cũ.

Khi rollout bắt đầu, scheduler không thể đặt đủ replica mới vì tổng memory request vượt capacity khả dụng. Các replica mới ở trạng thái Pending; phiên bản cũ tiếp tục phục vụ nhưng rollout không tiến triển. Nếu nhóm chỉ nhìn CPU tổng thể, có thể kết luận cluster còn dư tài nguyên và không hiểu vì sao rollout bị kẹt.

Nhóm kiểm tra event scheduler và thấy lý do thiếu memory. Metric cho thấy node còn ít headroom; đồng thời một số replica mới có mức memory peak cao hơn do cache khởi tạo. Nhóm có thể chọn một hoặc nhiều hành động: bổ sung node hoặc tăng quota, giải phóng workload không cần thiết, điều chỉnh surge để thay ít instance hơn mỗi đợt, hoặc tối ưu memory của phiên bản mới sau khi đo và kiểm thử.

Nếu giảm surge, cần kiểm tra số replica khả dụng có còn đáp ứng capacity và SLO trong suốt rollout hay không. Nếu bổ sung node, cần xác nhận quota region, thời gian node ready và kết nối database vẫn còn đủ. Sau khi có capacity, nhóm tiếp tục rollout theo từng bước và theo dõi memory peak của phiên bản mới.

Ví dụ này cho thấy capacity không chỉ quyết định ứng dụng có chạy được hay không; nó còn quyết định tốc độ và mức độ an toàn của chiến lược rollout.

## 10. Các biện pháp xử lý khi capacity không đủ

Khi phát hiện thiếu capacity, cần chọn biện pháp phù hợp với lớp đang bị giới hạn:

- **Điều chỉnh rollout:** giảm surge, chia nhỏ batch, giới hạn tỷ lệ canary hoặc chọn thời điểm tải thấp hơn.
- **Bổ sung tài nguyên:** thêm node, tăng kích thước máy, mở rộng volume hoặc yêu cầu tăng quota theo quy trình.
- **Giảm nhu cầu:** tối ưu memory/CPU, giảm cache không cần thiết, giới hạn concurrency hoặc tách tác vụ batch khỏi giờ cao điểm.
- **Bảo vệ dependency:** giới hạn connection pool, concurrency, retry và tốc độ migration để không làm database hoặc broker quá tải.
- **Ưu tiên workload:** bảo đảm dịch vụ quan trọng có resource reservation và policy ưu tiên phù hợp.
- **Tạm dừng rollout:** nếu không thể bảo đảm mức phục vụ tối thiểu, dừng mở rộng để tránh làm tình trạng xấu hơn.

Không nên chỉ tăng limit một cách máy móc. Nếu node không có capacity, limit cao hơn không giải quyết được vấn đề lập lịch. Nếu database connection đã cạn, thêm application replica có thể làm tình trạng nặng hơn. Cần xác định bottleneck trước khi thay đổi cấu hình.

## 11. Quan sát capacity và đặt ngưỡng cảnh báo

Capacity cần được theo dõi trước, trong và sau rollout. Những tín hiệu hữu ích gồm:

- CPU usage, throttling và thời gian chờ CPU theo workload/node.
- Memory working set, peak, OOM event, restart và tỷ lệ sử dụng cache.
- Disk usage, inode, ephemeral storage, IOPS, throughput và storage latency.
- Network throughput, packet drop, connection count, socket/file descriptor và conntrack pressure.
- Số workload Pending, lý do scheduler từ chối và quota còn lại.
- Database connection, query latency, lock, IOPS và transaction rate.
- Queue depth, consumer lag, broker connection và publish/consume rate.
- Replica desired/available, rollout progress, autoscaler activity và thời gian scale-out.
- Request rate, error rate, latency p95/p99 và saturation của dịch vụ.

Metric nên được phân đoạn theo version, node, namespace hoặc môi trường khi phù hợp. Số liệu tổng hợp toàn cluster có thể che khuất một node cụ thể bị quá tải hoặc một phiên bản mới dùng tài nguyên nhiều hơn.

Ngưỡng cảnh báo cần phản ánh cả mức sử dụng và thời gian duy trì. Một spike CPU ngắn có thể bình thường; CPU throttling cao kéo dài cùng latency tăng là dấu hiệu cần hành động. Với memory, cần cảnh báo trước limit đủ sớm để có thời gian dừng rollout hoặc tăng capacity trước khi OOM xảy ra.

## 12. Checklist capacity trước khi rollout

Trước khi bắt đầu triển khai, người phụ trách nên xác nhận:

- Đã đo CPU, memory, storage và network của phiên bản hiện tại và workload mới.
- Requests/limits phản ánh mức dùng thực tế, bao gồm startup và peak.
- Cluster/node/account quota đủ cho số instance cũ và mới cùng tồn tại.
- Có headroom cho surge, node failure và workload hệ thống.
- Storage còn đủ dung lượng, inode và I/O cho image, log, file tạm và migration.
- Database, queue, cache và API phụ thuộc còn connection/concurrency/throughput budget.
- Autoscaler có giới hạn phù hợp, quota cho phép scale và thời gian cấp phát đã được tính.
- Chiến lược rollout không làm số replica khả dụng thấp hơn yêu cầu phục vụ.
- Có metric và cảnh báo để phát hiện Pending, throttling, OOM, saturation và latency tăng.
- Có điều kiện dừng rollout và người chịu trách nhiệm khi capacity vượt ngưỡng.

Giới hạn tài nguyên và sức chứa cần được xem như một phần của kế hoạch triển khai. Khi nhóm hiểu request, limit, quota và headroom ở mọi lớp, đồng thời tính đến phần tải tăng thêm khi phiên bản cũ và mới chạy song song, rollout có thể tiến triển ổn định hơn và giảm nguy cơ biến một lần phát hành thành sự cố do cạn tài nguyên.
