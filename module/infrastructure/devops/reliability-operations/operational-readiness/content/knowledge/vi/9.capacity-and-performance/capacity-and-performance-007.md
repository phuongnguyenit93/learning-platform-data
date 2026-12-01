# Kiểm chứng mở rộng ngang, mở rộng dọc và độ trễ cấp phát

Một dịch vụ có thể đáp ứng tốt lưu lượng bình thường nhưng suy giảm khi có chiến dịch, đợt tăng người dùng hoặc một vùng triển khai gặp sự cố. Khi đó, đội ngũ thường tăng tài nguyên hoặc số replica để phục hồi năng lực. Tuy nhiên, scale up hay scale out chỉ có tác dụng khi nút thắt thực sự nằm ở thành phần được mở rộng, workload có thể tận dụng tài nguyên mới và nền tảng cấp phát đủ nhanh.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Kiểm chứng mở rộng ngang, mở rộng dọc và độ trễ cấp phát giúp xác định dịch vụ có thể tăng năng lực như dự kiến hay không, mất bao lâu để tài nguyên mới phục vụ được traffic và điều gì xảy ra khi việc mở rộng bị chậm hoặc thất bại.

Bài học này hướng dẫn cách xây dựng workload đại diện, phân biệt scale up và scale out, đo hiệu quả mở rộng, kiểm tra autoscaling, phân rã thời gian cấp phát, tìm bottleneck và chuẩn bị bằng chứng cho Operational Readiness Review (ORR). Các ngưỡng và con số trong ví dụ chỉ minh họa phương pháp; mục tiêu thực tế phải dựa trên SLI/SLO, dữ liệu tải và giới hạn của dịch vụ.

## 1. Mở rộng năng lực là một giả thuyết cần kiểm chứng

Mở rộng (scaling) là thay đổi tài nguyên hoặc cách phân phối workload để đáp ứng tải. Việc thêm CPU, memory hay replica không tự động làm throughput tăng tương ứng. Kết quả phụ thuộc vào khả năng song song hóa, trạng thái ứng dụng, tài nguyên dùng chung, dependency và thời gian nền tảng cần để đưa tài nguyên mới vào phục vụ.

Ví dụ:

- Tăng CPU cho một API không cải thiện latency nếu request đang chờ database lock.
- Tăng số pod có thể làm database cạn connection do mỗi pod mở một pool riêng.
- Thêm worker không giúp queue giảm nếu mọi worker bị giới hạn bởi quota của nhà cung cấp.
- Autoscaler quyết định tăng replica sau khi tải đã tăng, nhưng image pull và startup mất vài phút; trong khoảng đó SLO vẫn có thể bị vi phạm.
- Tăng kích thước VM có thể làm ứng dụng xử lý nhanh hơn nhưng việc resize yêu cầu restart hoặc thay node, gây gián đoạn nếu không có capacity dự phòng.

Vì vậy, kế hoạch scaling cần nêu rõ giả thuyết: thành phần nào đang là giới hạn, thay đổi tài nguyên nào sẽ cải thiện chỉ số nào, trong điều kiện tải nào và có ảnh hưởng gì tới các thành phần khác.

## 2. Phân biệt mở rộng dọc và mở rộng ngang

### Mở rộng dọc (scale up)

Scale up tăng năng lực của một instance hoặc node bằng cách cấp thêm CPU, memory, IOPS, storage hoặc network throughput. Ví dụ chuyển database từ cấu hình 4 vCPU/16 GB RAM sang 8 vCPU/32 GB RAM.

Ưu điểm thường gặp:

- Có thể tận dụng ứng dụng hiện tại mà ít thay đổi logic phân phối tải.
- Hữu ích với workload khó chia nhỏ hoặc có trạng thái tập trung.
- Có thể giảm contention khi bottleneck nằm ở CPU hoặc memory của một node.
- Đơn giản hóa vận hành trong một số hệ thống stateful.

Giới hạn và rủi ro:

- Instance có trần cấu hình và chi phí tăng theo cấp.
- Một node lớn vẫn có thể là điểm lỗi đơn.
- Thay đổi cấu hình có thể cần restart, failover hoặc thời gian bảo trì.
- Không giải quyết được giới hạn ở dependency hoặc quota bên ngoài.
- Tài nguyên lớn hơn có thể không được sử dụng nếu ứng dụng không tận dụng được nhiều CPU hoặc memory.

### Mở rộng ngang (scale out)

Scale out tăng số instance hoặc worker để chia workload. Ví dụ tăng API từ 4 lên 12 replica sau load balancer, hoặc tăng số consumer đọc từ queue.

Ưu điểm thường gặp:

- Có thể tăng throughput bằng cách xử lý nhiều request/song song.
- Có thể phân bố workload qua nhiều zone để giảm tác động của lỗi cục bộ.
- Cho phép tăng/giảm linh hoạt theo tải.
- Có thể triển khai rolling update mà vẫn duy trì số instance phục vụ.

Giới hạn và rủi ro:

- Ứng dụng cần có khả năng chia tải; state/session cục bộ có thể làm scale khó khăn.
- Shared dependency như database, cache, queue hoặc provider có thể trở thành bottleneck.
- Số connection, thread, request và retry tổng thể tăng theo replica.
- Điều phối, discovery, load balancing và consistency phức tạp hơn.
- Có thể gặp diminishing returns hoặc thậm chí throughput giảm khi contention tăng.

### So sánh nhanh

| Tiêu chí | Scale up | Scale out |
|---|---|---|
| Thay đổi chính | Tăng tài nguyên của một instance | Tăng số instance/worker |
| Phù hợp | Workload khó phân tán, bottleneck CPU/memory cục bộ | Workload stateless hoặc có thể partition |
| Giới hạn | Trần instance, chi phí, thời gian resize | Shared dependency, coordination, quota |
| Khả năng chịu lỗi | Không tự tạo thêm miền lỗi độc lập | Có thể phân bố qua instance/zone |
| Thời gian cấp phát | Có thể cần resize/restart/failover | Cần schedule, provision, start và readiness |
| Đo hiệu quả | Throughput/latency trên cấu hình lớn hơn | Throughput/latency theo số replica |
| Rủi ro chính | Instance lớn vẫn là điểm lỗi đơn | Khuếch đại tải và độ phức tạp phân tán |

Hai phương pháp có thể kết hợp. Một dịch vụ có thể chọn instance vừa phải và scale out theo tải, trong khi database dùng scale up kết hợp read replica hoặc partitioning. Lựa chọn cần dựa trên bottleneck, yêu cầu sẵn sàng và chi phí.

## 3. Xây dựng workload và baseline trước khi thử nghiệm

Không thể đánh giá hiệu quả scaling nếu không biết hệ thống đang phục vụ loại tải nào. Một bài test chỉ gửi nhiều request đơn giản có thể không đại diện cho hành vi production.

### Xác định workload profile

Ghi nhận ít nhất:

- Request rate bình thường, peak, burst và tốc độ tăng trưởng.
- Tỷ lệ đọc/ghi và phân bố theo endpoint hoặc use case.
- Kích thước request/response và lượng dữ liệu xử lý.
- Số người dùng hoặc session đồng thời.
- Độ phức tạp truy vấn và số lần gọi dependency trong mỗi request.
- Tỷ lệ cache hit/miss, hot key và mẫu truy cập dữ liệu.
- Message rate, kích thước message, thời gian xử lý và queue backlog.
- Retry, timeout, batch và concurrency.
- Phân bố tải theo tenant, vùng địa lý hoặc nhóm khách hàng nếu có ý nghĩa.

Nên dùng dữ liệu đã được tổng hợp và xử lý phù hợp với chính sách bảo mật. Không đưa dữ liệu nhạy cảm production vào môi trường thử nghiệm nếu chưa có cơ sở và biện pháp bảo vệ.

### Xác định baseline

Trước khi thay đổi tài nguyên, đo hệ thống ở cấu hình hiện tại:

- Throughput: số request, giao dịch hoặc message xử lý thành công mỗi giây.
- Latency: p50, p95, p99 và thời gian đầu cuối của hành trình.
- Error rate: lỗi kỹ thuật và lỗi nghiệp vụ, tách theo loại.
- Saturation: CPU, memory, disk I/O, network, connection pool, thread và queue.
- Dependency health: latency, error, quota và connection tới database/provider.
- Cost: chi phí trên đơn vị công việc hoặc trong khoảng thời gian đo.
- SLI/SLO: mức độ đáp ứng mục tiêu dịch vụ trong điều kiện tải.

Baseline phải đi kèm phiên bản ứng dụng, cấu hình tài nguyên, loại máy, số replica, dữ liệu thử, topology, region và thời gian đo. Nếu các điều kiện khác nhau giữa hai lần thử, cần ghi rõ để tránh kết luận sai.

### Chọn đơn vị công việc

Đơn vị đo phải gắn với kết quả người dùng hoặc công việc nghiệp vụ. Ví dụ, số HTTP request/s có thể cao nhưng nhiều request chỉ trả lỗi hoặc chưa hoàn tất giao dịch. Với dịch vụ đặt hàng, nên đo cả request được tiếp nhận, đơn được xác nhận và thời gian từ lúc gửi đến lúc có kết quả cuối.

## 4. Thiết kế thử nghiệm scale up

Thử nghiệm scale up cần chứng minh cấu hình instance lớn hơn cải thiện năng lực trong khi vẫn đáp ứng SLO và không làm thay đổi rủi ro vận hành ngoài dự kiến.

### Quy trình thử nghiệm

1. Chọn thành phần có bằng chứng cho thấy CPU, memory, IOPS hoặc giới hạn instance là bottleneck.
2. Giữ nguyên workload, phiên bản phần mềm, topology và dependency.
3. Ghi cấu hình baseline và các metric trước thử nghiệm.
4. Tăng một cấp tài nguyên tại một thời điểm, ví dụ CPU hoặc memory.
5. Chạy lại cùng workload đủ lâu để loại bỏ dao động ngắn hạn.
6. So sánh throughput, latency, error rate, saturation và cost.
7. Kiểm tra hành vi khi instance được resize, restart hoặc failover.
8. Xác định điểm diminishing returns và giới hạn cấu hình tối đa đã kiểm chứng.

Không nên đồng thời tăng CPU, memory, replica và thay đổi cache trong một lần thử rồi kết luận nguyên nhân. Thay đổi một biến chính giúp hiểu tác động rõ hơn.

### Cần đo những gì?

| Chỉ số | Câu hỏi |
|---|---|
| Throughput | Cấu hình lớn hơn xử lý được nhiều công việc thành công hơn không? |
| p95/p99 latency | Độ trễ của nhóm request chậm có cải thiện không? |
| CPU utilization/throttling | Có giảm saturation hoặc CPU throttling không? |
| Memory/GC | Có giảm pressure, allocation pause hoặc nguy cơ OOM không? |
| Disk/network | Bottleneck có chuyển sang I/O hoặc network không? |
| Dependency | Tài nguyên lớn hơn có làm tăng số kết nối hoặc tải sang dependency không? |
| Cost per unit | Chi phí trên mỗi giao dịch thành công thay đổi thế nào? |
| Recovery behavior | Restart/resize có gây gián đoạn hoặc kéo dài phục hồi không? |

### Khi scale up không có tác dụng

Nếu CPU tăng nhưng throughput không đổi, hãy xem thread contention, lock, I/O wait hoặc dependency. Nếu memory tăng nhưng latency không giảm, có thể workload không cần thêm memory hoặc GC policy chưa phù hợp. Nếu instance lớn hơn làm chi phí tăng mạnh mà SLO không cải thiện, cần cân nhắc scale out, tối ưu ứng dụng hoặc thay đổi kiến trúc.

## 5. Thiết kế thử nghiệm scale out

Thử nghiệm scale out cần chứng minh năng lực tăng theo số instance trong giới hạn có thể dự đoán và các shared dependency vẫn chịu được tải.

### Quy trình thử nghiệm

1. Xác nhận workload có thể chia qua nhiều instance và state được quản lý phù hợp.
2. Ghi baseline với số replica ban đầu.
3. Tăng replica theo từng mức, ví dụ 2, 4, 8 và 12.
4. Giữ workload và các điều kiện khác ổn định.
5. Đo throughput thành công, latency, error rate, saturation và dependency load.
6. Kiểm tra load distribution có cân bằng và instance mới có nhận traffic sau readiness không.
7. Kiểm tra scale down, drain và xử lý request/message đang chạy.
8. Thử nghiệm khi một instance hoặc zone bị loại bỏ.
9. Xác định mức replica mà tại đó throughput không còn tăng hoặc SLO bắt đầu xấu đi.

### Hiệu suất mở rộng

Với một workload cố định, có thể so sánh speedup:

**Speedup(N) = Throughput(N) / Throughput(1)**

Trong đó N là số instance. Nếu tăng từ 1 lên 4 instance mà throughput chỉ tăng 2 lần, hiệu suất mở rộng thấp hơn tuyến tính. Điều này không nhất thiết là lỗi; shared dependency, coordination và phần việc không thể song song hóa có thể giới hạn mức tăng.

Hiệu suất mở rộng tương đối có thể biểu diễn:

**Efficiency(N) = Speedup(N) / N**

Các tỷ lệ này chỉ có ý nghĩa khi workload, tiêu chí thành công và điều kiện đo giống nhau. Không dùng throughput thô nếu error rate hoặc latency đã vượt ngưỡng.

### Kiểm tra shared dependency

Khi tăng replica, hãy theo dõi:

- Tổng database connection và connection pool wait.
- Query rate, lock, transaction latency và replica lag.
- Cache throughput, hot key và eviction.
- Queue partition, consumer lag và broker throughput.
- Provider quota và concurrent request.
- NAT/SNAT, network bandwidth và connection tracking.
- Log/metric ingest và cardinality.

Scale out ở tầng ứng dụng có thể làm tầng dưới quá tải. Cần có giới hạn tổng thể, không chỉ giới hạn mỗi instance.

### State và tính nhất quán

Scale out hiệu quả hơn khi workload stateless hoặc state được lưu ở hệ thống dùng chung. Nếu session, file hoặc state giao dịch nằm trong bộ nhớ local, cần xem xét session affinity, external session store, replication hoặc partitioning.

Session affinity có thể giảm thay đổi ứng dụng nhưng làm mất cân bằng tải và gây gián đoạn khi instance bị loại bỏ. External state store tạo dependency mới và cần được tính vào capacity, availability và failure analysis.

## 6. Kiểm chứng autoscaling

Autoscaling tự động thay đổi tài nguyên dựa trên metric hoặc lịch. Một policy chỉ được xem là hiệu quả khi phản ứng đúng với workload, tăng năng lực trước khi SLO bị vi phạm và giảm tài nguyên mà không làm mất công việc hoặc tạo dao động.

### Các tín hiệu autoscaling

- CPU hoặc memory utilization.
- Request rate hoặc concurrent request.
- Queue depth, consumer lag hoặc tuổi message cũ nhất.
- Số worker đang bận hoặc thời gian xử lý.
- Custom metric phản ánh công việc nghiệp vụ.
- Lịch dự báo tải, sự kiện hoặc khung giờ cao điểm.

CPU không phải tín hiệu phù hợp cho mọi workload. Một worker có thể bị giới hạn bởi I/O hoặc quota bên ngoài dù CPU thấp. Một queue consumer có thể cần scale theo lag hoặc tuổi message hơn là CPU.

### Các tham số cần ghi

| Tham số | Ý nghĩa |
|---|---|
| Minimum capacity | Số instance/tài nguyên tối thiểu luôn duy trì |
| Maximum capacity | Trần scale đã được phê duyệt |
| Target metric | Metric và mục tiêu autoscaler cố gắng duy trì |
| Evaluation window | Khoảng thời gian đánh giá metric |
| Scale-out step | Số lượng hoặc tỷ lệ tài nguyên tăng mỗi lần |
| Scale-in step | Số lượng hoặc tỷ lệ tài nguyên giảm |
| Cooldown/stabilization | Khoảng hạn chế thay đổi liên tiếp |
| Provisioning timeout | Thời gian chờ tài nguyên mới sẵn sàng |
| Quota/limit | Giới hạn nền tảng có thể ngăn scale |
| Fallback | Hành vi khi autoscaler hoặc metrics không khả dụng |

### Các kịch bản cần thử

- Tải tăng từ từ.
- Spike tăng nhanh trong thời gian ngắn.
- Tải duy trì ở mức cao.
- Tải giảm và scale-in.
- Metric bị trễ hoặc mất.
- Autoscaler không thể tạo thêm instance do quota.
- Instance mới khởi động chậm hoặc readiness thất bại.
- Một zone mất và tải chuyển sang zone còn lại.
- Scale-out đồng thời với deployment.

Quan sát số lần scale, số instance thực tế, thời gian quyết định, thời gian cấp phát, thời gian tới readiness, thời gian nhận traffic và ảnh hưởng đến SLI/SLO.

### Tránh dao động scaling

Nếu metric dao động quanh ngưỡng, autoscaler có thể liên tục thêm/bớt instance. Cần đánh giá evaluation window, cooldown, stabilization, hysteresis và mức scale tối thiểu. Scale-in nên thận trọng hơn scale-out khi việc loại bỏ instance có thể ảnh hưởng request, session hoặc message đang xử lý.

## 7. Đo độ trễ cấp phát từ yêu cầu đến phục vụ traffic

Độ trễ cấp phát (provisioning latency) là thời gian từ khi có yêu cầu hoặc quyết định cấp thêm tài nguyên đến khi tài nguyên thực sự sẵn sàng thực hiện công việc. Cần phân biệt nó với thời gian autoscaler ra quyết định hoặc thời gian API cloud trả về trạng thái tạo resource thành công.

### Phân rã các giai đoạn

Một lần scale out cho container workload có thể gồm:

1. **Detection delay:** metric cần thời gian thu thập và cửa sổ đánh giá.
2. **Decision delay:** autoscaler tính toán và gửi yêu cầu scale.
3. **Scheduling delay:** scheduler tìm node, IP, quota và tài nguyên phù hợp.
4. **Infrastructure provisioning:** tạo VM/node, volume, network hoặc runtime nếu cần.
5. **Image/artifact pull:** tải image, package hoặc artifact.
6. **Container/process startup:** khởi tạo runtime, đọc cấu hình và secret.
7. **Dependency initialization:** tạo connection, warm cache, load model hoặc kết nối broker.
8. **Readiness delay:** health/readiness check đạt điều kiện.
9. **Traffic admission:** load balancer, service discovery hoặc mesh bắt đầu gửi traffic.

Tổng provisioning latency từ lúc phát hiện tải đến khi instance nhận traffic là tổng thời gian các giai đoạn liên quan. Một số giai đoạn có thể chạy song song, nên cần đo timeline thực tế thay vì cộng cơ học các giá trị độc lập.

~~~mermaid
flowchart LR
    A[Phát hiện tải tăng] --> B[Autoscaler quyết định]
    B --> C[Scheduler cấp vị trí]
    C --> D[Tạo node hoặc resource]
    D --> E[Tải image và cấu hình]
    E --> F[Process khởi động]
    F --> G[Khởi tạo dependency]
    G --> H[Readiness đạt]
    H --> I[Nhận traffic]
~~~

### Định nghĩa mốc bắt đầu và kết thúc

Để đo nhất quán, hãy xác định:

- Bắt đầu: thời điểm metric vượt ngưỡng, sự kiện scaling được phát ra hay autoscaler gửi yêu cầu tạo resource.
- Kết thúc: instance được tạo, process started, readiness passed hay nhận request đầu tiên thành công.

Đối với readiness vận hành, mốc kết thúc hữu ích thường là khi instance đã được phép nhận traffic và xử lý thành công loại công việc mục tiêu. Nếu chỉ đo đến lúc VM hoặc pod tồn tại, kết quả sẽ thấp hơn thời gian người dùng thực sự được hưởng lợi.

### Đo phân vị thay vì chỉ lấy trung bình

Provisioning latency có thể biến động mạnh do tải control plane, cache image, quota, node capacity, registry hoặc dependency. Hãy ghi p50, p95 và p99 qua nhiều lần thử, theo môi trường và loại thay đổi.

Ví dụ, p50 là 45 giây nhưng p95 là 4 phút có nghĩa là phần lớn lần cấp phát nhanh, song một tỷ lệ đáng kể vẫn chậm. Nếu SLO không chịu được khoảng trễ đó, cần warm capacity hoặc cơ chế giảm tải trong lúc chờ.

## 8. Những yếu tố làm chậm cấp phát

### Hạ tầng và control plane

- Thiếu node capacity hoặc không có instance type phù hợp.
- Quota VM, IP, volume, load balancer hoặc API cloud đã cạn.
- Scheduler bị quá tải hoặc placement constraint quá chặt.
- Cần tạo node mới thay vì đặt workload lên node hiện có.
- Network policy, route hoặc volume attach mất nhiều thời gian.
- Region/zone gặp sự cố hoặc nhà cung cấp giới hạn control plane.

### Image và artifact

- Image lớn hoặc có nhiều layer chưa được cache.
- Registry chậm, rate limit hoặc không truy cập được.
- Image scan/signature verification làm tăng thời gian khởi động.
- Package install hoặc download model/data diễn ra trong startup.

Có thể giảm độ trễ bằng image nhỏ hơn, layer caching, pre-pull, registry gần workload và chuẩn bị artifact trước rollout. Những tối ưu này cần được kiểm chứng cả về bảo mật và tính nhất quán phiên bản.

### Ứng dụng và dependency

- Startup thực hiện migration hoặc tải lượng dữ liệu lớn.
- Ứng dụng chờ một dependency theo timeout dài.
- Secret manager, identity provider hoặc KMS phản hồi chậm.
- Cache warm-up hoặc model loading kéo dài.
- Connection pool mở đồng thời quá nhiều kết nối.
- Readiness check quá nghiêm hoặc phụ thuộc một dịch vụ phụ không cần thiết.

Không nên làm readiness quá lỏng chỉ để giảm thời gian cấp phát. Instance phải thực sự có khả năng phục vụ chức năng mà load balancer sẽ gửi tới.

### Thiết kế điều phối

- Autoscaler dùng metric có độ trễ cao.
- Evaluation window quá dài.
- Cooldown ngăn scale-out tiếp dù tải vẫn tăng.
- Min capacity quá thấp khiến mọi burst đều phải chờ cấp phát.
- Max capacity hoặc quota không đủ cho failure scenario.
- Placement constraint hoặc anti-affinity khiến scheduler khó tìm vị trí.

## 9. Dự báo nhu cầu và chọn warm capacity

Nếu provisioning latency dài hơn thời gian hệ thống có thể chịu tải tăng, cần duy trì một phần năng lực sẵn có hoặc chủ động chuẩn bị trước.

### Các lựa chọn

- **Minimum replicas:** giữ số instance tối thiểu để xử lý tải cơ sở và khởi động nhanh.
- **Warm pool:** duy trì VM/node đã cấp phát nhưng chưa nhận workload.
- **Pre-scaling:** tăng tài nguyên trước chiến dịch hoặc sự kiện dự kiến.
- **Scheduled scaling:** thay đổi capacity theo lịch có tính lặp lại.
- **Queue buffering:** tiếp nhận công việc và xử lý dần nếu nghiệp vụ cho phép.
- **Rate limiting/load shedding:** giới hạn tải để bảo vệ chức năng cốt lõi trong lúc capacity tăng.
- **Graceful degradation:** tắt hoặc trì hoãn chức năng phụ để giữ luồng thiết yếu.

Warm capacity làm tăng chi phí nhưng giảm thời gian chờ. Mức tối thiểu cần dựa trên tốc độ tăng tải, provisioning latency, khả năng chịu backlog và mục tiêu SLO.

### Ước tính warm capacity

Giả sử tải có thể tăng thêm 400 request/s trong khi p95 provisioning latency là 120 giây. Nếu không có buffer, hệ thống cần có headroom để xử lý phần tải tăng trong khoảng 120 giây đó. Một ước lượng backlog hoặc capacity dự phòng có thể dùng:

**Work cần hấp thụ trong thời gian cấp phát ≈ tốc độ tải tăng thêm × provisioning latency**

Với ví dụ trên: 400 request/s × 120 s = 48.000 request cần được xử lý bởi headroom hiện có, queue hoặc cơ chế giảm tải trong lúc instance mới sẵn sàng. Đây chỉ là phép ước tính sơ bộ; request có thể có chi phí xử lý khác nhau và queue có thể không phù hợp với thao tác đồng bộ.

## 10. Kiểm thử suy giảm và failure capacity

Hệ thống cần duy trì chức năng quan trọng khi một phần năng lực bị mất. Thử nghiệm chỉ scale trong điều kiện bình thường chưa chứng minh khả năng chịu lỗi.

Các kịch bản cần xem xét:

- Mất một instance khi đang ở tải đỉnh.
- Mất một node hoặc availability zone.
- Database chậm hoặc chỉ còn một replica.
- Queue broker hoặc consumer bị suy giảm.
- Provider ngoài rate limit hoặc timeout.
- Autoscaler không hoạt động.
- Quota ngăn cấp phát thêm tài nguyên.
- Image registry hoặc secret manager không truy cập được.
- Scale-out xảy ra cùng lúc với rolling deployment.

Với mỗi kịch bản, xác định tải còn lại, SLI/SLO, thời gian phát hiện, thời gian phục hồi, backlog, dữ liệu có thể mất và điều kiện dừng thử nghiệm.

Không thực hiện fault injection hoặc gây mất tài nguyên trên production nếu chưa có phê duyệt, phạm vi, giám sát và kế hoạch khôi phục. Có thể dùng staging, môi trường kiểm thử riêng hoặc thử nghiệm giới hạn theo từng thành phần.

## 11. Tối ưu và xử lý các vấn đề thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Scale out nhưng throughput không tăng | Shared dependency, lock, state cục bộ hoặc load không cân bằng | Trace, database saturation, connection pool và request distribution |
| Throughput tăng nhưng p99 xấu đi | Queueing, contention, GC, dependency chậm | Latency theo span, thread/connection wait và saturation |
| Scale up không cải thiện | Bottleneck không nằm ở CPU/memory instance | I/O wait, lock, query plan, network và provider latency |
| Autoscaler phản ứng muộn | Metric lag, evaluation window hoặc cooldown dài | Timeline metric, decision và scale event |
| Instance tạo xong nhưng chưa nhận traffic | Image pull, startup, secret, dependency hoặc readiness chậm | Timeline từ provision đến readiness |
| Scale-out thất bại | Quota, thiếu node, IP, volume hoặc placement constraint | Scheduler event, cloud quota và capacity inventory |
| Scale-in gây lỗi | Drain chưa hoàn tất, worker bị kill hoặc session cục bộ | Termination event, request/message in-flight |
| Tăng replica làm database lỗi | Tổng connection hoặc query rate vượt capacity | Pool theo replica, connection count, lock và IOPS |
| Warm pool vẫn khởi động chậm | Image/config/dependency initialization chưa sẵn sàng | Startup trace và readiness stage |

Không sửa nhiều tham số cùng lúc khi chưa xác định nguyên nhân. Thay đổi từng yếu tố, đo lại và cập nhật capacity record để tránh tối ưu cục bộ làm tăng rủi ro toàn hệ thống.

## 12. Ghi nhận kết quả thử nghiệm và quyết định capacity

Một kết quả thử nghiệm có thể được dùng trong ORR khi người khác có thể lặp lại hoặc hiểu rõ điều kiện tạo ra kết quả đó.

### Thông tin cần lưu

- Mục tiêu và giả thuyết thử nghiệm.
- Service, thành phần, môi trường, region và phiên bản.
- Workload profile, dữ liệu và thời gian chạy.
- Baseline và cấu hình scale up/scale out.
- Số instance/node, resource request/limit và autoscaling policy.
- Throughput, latency percentiles, error rate và saturation.
- Dependency load, quota và bottleneck.
- Provisioning latency theo từng giai đoạn và phân vị.
- Cost hoặc cost per successful unit.
- Failure scenario, kết quả và thời gian phục hồi.
- Người thực hiện, reviewer, ngày thử và liên kết dashboard/report.
- Giới hạn chưa xác minh và owner.

### Mẫu capacity experiment record

~~~yaml
service: "<service-name>"
environment: "staging"
experiment:
  name: "<scale-up-or-scale-out-test>"
  hypothesis: "<expected-impact>"
  workload_reference: "<workload-profile>"
  release: "<application-version>"
baseline:
  replicas: "<count>"
  instance_shape: "<cpu-memory>"
  throughput: "<measured-value>"
  p95_latency: "<measured-value>"
  error_rate: "<measured-value>"
result:
  replicas: "<count>"
  instance_shape: "<cpu-memory>"
  throughput: "<measured-value>"
  p95_latency: "<measured-value>"
  error_rate: "<measured-value>"
provisioning:
  start_event: "<defined-start>"
  ready_event: "<defined-end>"
  p50: "<duration>"
  p95: "<duration>"
constraints:
  bottleneck: "<verified-or-unknown>"
  quota_reference: "<approved-reference>"
evidence:
  dashboard: "<reference>"
  report: "<reference>"
  verified_by: "<owner-or-reviewer>"
  verified_at: "<YYYY-MM-DD>"
~~~

Không điền số liệu giả định vào báo cáo như kết quả đo. Nếu chỉ có ước lượng, ghi rõ là estimate và nêu cách sẽ xác minh.

## 13. Sử dụng kết quả trong Operational Readiness Review

ORR cần kiểm tra liệu năng lực đã được chứng minh có đủ cho tải dự kiến và kịch bản lỗi hay không.

### Câu hỏi về scale up/scale out

- Đã xác định bottleneck bằng metric hoặc trace chưa?
- Workload test có đại diện cho hành vi người dùng và dữ liệu thật không?
- Scale up có cải thiện throughput/latency theo SLO không?
- Scale out có tăng năng lực mà không làm shared dependency quá tải không?
- State/session và tính nhất quán có phù hợp với nhiều replica không?
- Có giới hạn instance, replica, quota và cost được phê duyệt không?

### Câu hỏi về autoscaling và provisioning latency

- Tín hiệu autoscaling có liên hệ với tải và SLO không?
- Đã đo từ lúc phát hiện tải tới lúc instance nhận traffic chưa?
- Có p95/p99 provisioning latency và phân rã các giai đoạn không?
- Warm capacity có đủ trong khoảng chờ cấp phát không?
- Quota, node capacity, registry và dependency có thể làm scale thất bại không?
- Scale-in có drain request/message an toàn không?
- Autoscaler hoặc metrics backend lỗi thì hệ thống phản ứng thế nào?

### Câu hỏi về khả năng chịu lỗi

- Còn đủ capacity khi mất một instance hoặc zone không?
- Có thể xử lý backlog sau khi dependency phục hồi không?
- Runbook có hướng dẫn quota exhaustion, scale failure và degraded mode không?
- Có alert cho capacity headroom, provisioning latency và scaling failure không?
- Người chịu trách nhiệm có thể thực hiện và xác minh hành động scale không?

Nếu capacity chỉ được chứng minh trong điều kiện lý tưởng hoặc provisioning latency vượt khoảng thời gian SLO có thể chịu, ORR cần ghi nhận rủi ro và yêu cầu warm capacity, pre-scaling, buffering hoặc giới hạn tải trước khi go-live.

## 14. Ví dụ: scale out API trong đợt tăng tải

Giả sử dịch vụ đặt hàng xử lý bình thường 300 request/s với 4 API replica. Một chiến dịch dự kiến đưa tải lên 1.200 request/s. Load test cho thấy một replica xử lý khoảng 100 request/s trong khi vẫn đạt SLO. Theo phép nhân đơn giản, cần 12 replica cho tải 1.200 request/s, nhưng chưa tính headroom và failure scenario.

Nhóm thử nghiệm:

1. Chạy 4 replica ở tải 300 request/s để xác nhận baseline.
2. Tăng lên 8 replica, chạy tải 800 request/s và đo database connection, p95/p99 cùng error rate.
3. Tăng lên 12 replica, chạy tải 1.200 request/s.
4. Thử 15 replica để xác định điểm diminishing returns.
5. Loại một replica và mô phỏng mất một zone trong điều kiện được kiểm soát.
6. Đo thời gian từ trigger autoscaling đến khi replica mới nhận traffic.

Kết quả giả định cho thấy 12 replica xử lý được 1.200 request/s nhưng database connection tăng gần giới hạn; 15 replica không làm throughput tăng vì database trở thành bottleneck. Provisioning p95 mất 150 giây, trong khi tải chiến dịch có thể tăng trong 30 giây. Nhóm quyết định duy trì warm capacity trước chiến dịch, giới hạn tổng connection, điều chỉnh autoscaling theo request rate và chuẩn bị rate limit để bảo vệ database.

Các con số trên chỉ minh họa cách phân tích. Trong thực tế, nhóm phải đo trên phiên bản, topology, dữ liệu và dependency của chính dịch vụ. ORR cần xem report, dashboard, quota, owner và runbook trước khi chấp nhận capacity.

## 15. Checklist trước khi bàn giao

Trước khi xác nhận chiến lược scaling sẵn sàng vận hành:

- [ ] Workload profile đại diện và baseline được ghi rõ.
- [ ] Đã xác định bottleneck bằng metric/trace.
- [ ] Scale up được thử ở nhiều cấu hình và có đánh giá cost.
- [ ] Scale out được thử theo nhiều mức replica.
- [ ] Shared dependency, connection pool, quota và state được kiểm tra khi scale.
- [ ] Autoscaling có metric, threshold, min/max, cooldown và failure behavior.
- [ ] Provisioning latency được đo từ trigger tới khi nhận traffic.
- [ ] Các giai đoạn cấp phát được phân rã và có p50/p95/p99.
- [ ] Warm capacity/headroom phù hợp với tốc độ tăng tải và thời gian cấp phát.
- [ ] Scale-in, drain và xử lý công việc đang chạy đã được kiểm thử.
- [ ] Có thử nghiệm mất instance/zone hoặc dependency suy giảm phù hợp.
- [ ] Dashboard và alert bao phủ saturation, capacity headroom và scaling failure.
- [ ] Runbook hướng dẫn xử lý quota, provisioning chậm và degraded mode.
- [ ] Báo cáo có phiên bản, cấu hình, workload, người xác minh và nguồn bằng chứng.

## Kết luận

Scale up tăng tài nguyên của một instance; scale out tăng số instance để chia workload. Cả hai chỉ có giá trị khi cải thiện throughput hoặc latency theo mục tiêu chất lượng và không đẩy bottleneck sang dependency khác. Autoscaling còn phụ thuộc thời gian phát hiện, quyết định, cấp phát hạ tầng, khởi động ứng dụng và readiness trước khi traffic được chuyển tới.

Khi đội ngũ kiểm thử với workload đại diện, đo hiệu quả mở rộng, phân rã provisioning latency, đánh giá headroom và diễn tập failure scenario, họ có thể xác định warm capacity, giới hạn an toàn và hành động khi scale không kịp. Những bằng chứng này giúp Operational Readiness Review quyết định dịch vụ có đủ năng lực và khả năng phục hồi trước khi đưa vào production.
