# Đánh giá lựa chọn công suất, thời hạn sử dụng và gói dịch vụ

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi một nhóm yêu cầu môi trường, database, build runner, cluster capacity hoặc capability dùng chung, họ cần chọn mức công suất phù hợp, thời gian sử dụng và gói dịch vụ đi kèm. Những lựa chọn này ảnh hưởng trực tiếp tới hiệu năng, độ sẵn sàng, chi phí và mức độ hỗ trợ mà nền tảng phải cung cấp.

Nếu chọn công suất quá thấp, workload có thể thiếu CPU, memory, storage hoặc worker slot, gây latency cao và operation thất bại. Nếu chọn quá cao, tài nguyên nhàn rỗi làm tăng chi phí và giảm phần capacity dành cho nhóm khác. Thời hạn sử dụng quá dài khiến môi trường thử nghiệm tồn tại và tiếp tục tính phí; quá ngắn có thể làm gián đoạn kiểm thử, dữ liệu hoặc công việc đang diễn ra. Gói dịch vụ không phù hợp có thể cung cấp SLO thấp hơn nhu cầu, thiếu backup hoặc giới hạn quota không đủ.

Đánh giá lựa chọn cần dựa trên workload, mức độ quan trọng, mô hình sử dụng, SLO, thời gian tồn tại và tổng chi phí trong vòng đời. IDP nên biến các lựa chọn thành profile và package có thông số rõ ràng, hiển thị ước tính chi phí, áp quota và theo dõi mức sử dụng. Người dùng có thể chọn nhanh theo nhu cầu, còn platform team vẫn kiểm soát được capacity, fairness và cam kết vận hành.

## 1. Phân biệt công suất, mức sử dụng và giới hạn

Các khái niệm thường bị nhầm lẫn:

- **Capacity (công suất):** khả năng tối đa mà một tài nguyên hoặc hệ thống có thể cung cấp trong điều kiện xác định.
- **Provisioned capacity:** công suất đã được cấp hoặc đặt trước cho một workload.
- **Utilization (mức sử dụng):** phần công suất đang được dùng trong một khoảng thời gian.
- **Limit:** ngưỡng tối đa một workload hoặc tenant được phép sử dụng.
- **Quota:** ngân sách hoặc lượng tài nguyên được phép tiêu thụ trong một phạm vi/thời kỳ.
- **Headroom:** phần công suất dự phòng để hấp thụ burst, tăng trưởng hoặc sự cố.
- **Reservation:** capacity được giữ sẵn cho một workload hoặc nhóm theo cam kết.
- **Throughput:** lượng công việc hoàn tất trong một đơn vị thời gian.

Ví dụ, một service được cấp 4 vCPU và 8 GiB memory. Đây là provisioned capacity. Nếu CPU trung bình dùng 1,5 vCPU thì utilization theo cách đo tương ứng khoảng 37,5%. Limit có thể quy định service không được dùng quá 4 vCPU; quota của team có thể giới hạn tổng CPU request trên tất cả môi trường. Headroom ở cluster là phần tài nguyên chưa phân bổ để phục vụ pod mới hoặc xử lý node failure.

Một con số utilization thấp không luôn có nghĩa là có thể giảm capacity. Có thể workload có burst ngắn, yêu cầu latency thấp hoặc cần headroom khi một replica/node lỗi. Cần xem percentile, peak, concurrency và SLO trước khi điều chỉnh.

## 2. Xác định workload trước khi chọn profile

Không nên bắt đầu bằng câu hỏi “cần bao nhiêu CPU?”. Trước hết cần hiểu workload làm gì, tải đến theo cách nào và kết quả nào được coi là đạt.

Một workload profile nên mô tả:

- Loại workload: API, worker, batch, build, database, cache, queue hoặc môi trường phát triển.
- Arrival rate: request, job hoặc event đến trong một đơn vị thời gian.
- Concurrency: số request, job hoặc process chạy đồng thời.
- Duration: thời gian một tác vụ hoặc môi trường tồn tại.
- Data volume: dung lượng dữ liệu đầu vào, trạng thái và artifact.
- Resource intensity: CPU, memory, I/O, network và accelerator nếu có.
- Traffic pattern: ổn định, theo giờ, theo mùa, burst hoặc không dự đoán được.
- Criticality: mức ảnh hưởng nếu dịch vụ chậm hoặc ngừng.
- SLO: availability, latency, completion time và recovery.
- Growth expectation: dự kiến tăng trưởng và thời gian dự báo.

Ví dụ, API nội bộ có tải ổn định và latency thấp cần capacity luôn sẵn sàng. Batch job chạy một lần mỗi đêm cần khả năng xử lý nhanh trong cửa sổ thời gian, sau đó có thể giải phóng worker. Development environment có thể chỉ hoạt động vài giờ mỗi ngày và có thể tự động sleep. Ba loại workload không nên dùng cùng một profile chỉ vì chúng đều chạy container.

## 3. Đánh giá CPU và memory

CPU và memory thường là hai giới hạn đầu tiên khi chọn compute profile.

### CPU

CPU ảnh hưởng tới tốc độ xử lý request, build, compile, compression, serialization và các tác vụ tính toán. Cần xem:

- CPU utilization trung bình và peak.
- CPU throttling.
- Run queue hoặc thời gian chờ CPU.
- Số thread/process hoạt động.
- Throughput và latency khi CPU tăng.
- Hành vi khi scale số replica hoặc worker.

Trong môi trường container, CPU request giúp scheduler đặt workload và CPU limit giới hạn mức sử dụng. Limit quá thấp có thể gây throttling dù node còn CPU. Request quá cao có thể làm scheduler không đặt được workload dù mức sử dụng thực tế thấp. Nên đo và điều chỉnh dựa trên dữ liệu thực tế.

### Memory

Memory thường khó co giãn tức thời hơn CPU. Thiếu memory có thể dẫn đến garbage collection kéo dài, swap, OOM kill hoặc process restart.

Cần theo dõi:

- Working set và heap usage.
- Peak memory trong lúc khởi động hoặc xử lý burst.
- Garbage collection pause.
- Memory leak theo thời gian.
- Cache size và buffer.
- OOM/restart count.
- Memory per request hoặc per job.

Không nên chọn memory chỉ dựa trên mức trung bình. Cần có khoảng dự phòng cho peak, startup và workload tăng đột biến. Với JVM hoặc runtime có heap riêng, cần tính cả memory ngoài heap, native buffer và overhead của process.

## 4. Đánh giá storage và I/O

Dung lượng storage là một phần của capacity nhưng không phản ánh đầy đủ hiệu năng. Một volume đủ dung lượng vẫn có thể không đáp ứng nếu IOPS hoặc throughput quá thấp.

Cần phân biệt:

- Capacity: tổng dung lượng được cấp.
- IOPS: số thao tác đọc/ghi mỗi giây.
- Throughput: lượng dữ liệu truyền mỗi giây.
- Latency: thời gian hoàn thành một thao tác I/O.
- Durability: khả năng giữ dữ liệu khi lỗi.
- Availability: khả năng truy cập dữ liệu.
- Retention: thời gian dữ liệu được giữ.

Build runner có thể cần disk throughput cao để unpack dependency và tạo artifact; database cần latency thấp và IOPS ổn định; môi trường thử nghiệm có thể dùng storage tạm thời và được xóa sau TTL.

Khi chọn storage package, phải xem backup, snapshot, replication, encryption, restore time và chi phí lưu trữ dài hạn. Không nên chọn loại volume chỉ theo giá mỗi GiB.

## 5. Ước lượng công suất từ lưu lượng và thời gian xử lý

Có thể dùng định luật Little để ước lượng số công việc trung bình đang tồn tại:

`L = λ × W`

Trong đó L là số công việc trung bình, λ là arrival rate và W là thời gian trung bình trong hệ thống. Nếu một worker nhận 4 job mỗi giây và mỗi job mất trung bình 5 giây, có khoảng 20 job đang được xử lý hoặc chờ trong trạng thái ổn định.

Để ước lượng số worker slot cần thiết, có thể bắt đầu từ arrival rate nhân thời gian xử lý, sau đó thêm headroom và kiểm tra bằng load test. Tuy nhiên, Little's Law không tự cho biết mức concurrency tối ưu, giới hạn provider hay phân phối tail latency. Cần đo throughput, queue wait, CPU, memory và dependency time.

Với API, có thể ước lượng số request đồng thời từ RPS và latency. Với batch, nên ước lượng số job cần hoàn tất trong cửa sổ thời gian. Với build farm, nên đo thời lượng build theo loại project và mức tiêu thụ CPU/memory/disk.

## 6. Xác định headroom và dự phòng

Capacity không nên được cấp sát mức tải bình thường. Headroom giúp hệ thống hấp thụ burst, deploy, node failure, rolling update và tăng trưởng ngắn hạn.

Các yếu tố quyết định headroom:

- Biến động traffic và peak-to-average ratio.
- Mức tăng trưởng dự kiến.
- Số replica tối thiểu cần duy trì.
- Khả năng chịu lỗi node/zone.
- Thời gian scale-up.
- Thời gian khởi động workload.
- Quota và capacity provider.
- SLO trong giai đoạn tải cao.

Không có một tỷ lệ headroom phù hợp cho mọi workload. API có autoscaling nhanh có thể cần headroom khác batch job phải hoàn tất trong một cửa sổ cố định. Database stateful có thể cần capacity dự phòng theo topology và failover requirement.

Nên đặt ngưỡng cảnh báo trước khi hết headroom. Nếu cluster còn 5% capacity nhưng autoscaler cần vài phút để thêm node, hệ thống có thể đã ở vùng nguy hiểm.

## 7. Chọn mức công suất theo profile chuẩn

IDP có thể cung cấp các resource profile đã được kiểm thử để người dùng không phải tự chọn từng thông số hạ tầng.

Ví dụ:

| Profile | CPU request | Memory request | Trường hợp sử dụng |
|---|---:|---:|---|
| XS | 250m | 512 MiB | Công cụ nhỏ, môi trường thử nghiệm |
| Small | 500m | 1 GiB | API nội bộ tải thấp |
| Medium | 1 vCPU | 2 GiB | API hoặc worker thông thường |
| Large | 2 vCPU | 4 GiB | Tải cao hơn hoặc xử lý nền |
| XL | 4 vCPU | 8 GiB | Workload nặng, cần review capacity |

Thông số chỉ là ví dụ để minh họa profile. Profile thực tế cần dựa trên benchmark của runtime, cluster và loại workload. CPU/memory request không phải dự báo chính xác mức sử dụng, và một profile không thay thế load testing.

Nên có profile theo loại workload thay vì chỉ theo kích thước. Ví dụ, build runner cần disk và CPU burst; API cần memory ổn định và latency thấp; worker có thể cần concurrency giới hạn theo provider.

## 8. Autoscaling và công suất tối thiểu

Autoscaling điều chỉnh số instance hoặc worker theo tải. Nó giúp tránh cấp capacity tối đa liên tục, nhưng có độ trễ và không phải workload nào cũng scale ngang được.

Các kiểu thường gặp:

- Horizontal scaling: tăng/giảm replica.
- Vertical scaling: tăng/giảm CPU hoặc memory của instance.
- Queue-based scaling: tăng worker theo queue depth hoặc message age.
- Scheduled scaling: thay đổi capacity theo lịch.
- Predictive scaling: dự đoán nhu cầu từ lịch sử hoặc pattern.
- Scale-to-zero: đưa workload về không khi không có nhu cầu, nếu cold start chấp nhận được.

Autoscaling cần có min/max, cooldown, stabilization window và metric đúng. Nếu scale theo CPU trong khi bottleneck là provider API quota, tăng replica có thể làm tình hình xấu hơn. Nếu scale theo queue depth mà không giới hạn concurrency tới provider, worker mới có thể tạo request burst.

Với API latency-sensitive, thường cần một mức capacity tối thiểu. Với development environment, scale-to-zero hoặc sleep có thể giảm chi phí nếu có thể chấp nhận thời gian khởi động lại.

## 9. Phân biệt quota, limit và reservation trong lựa chọn capacity

Các cơ chế này phục vụ mục đích khác nhau:

| Cơ chế | Ý nghĩa | Ví dụ |
|---|---|---|
| Limit | Giới hạn tối đa workload có thể dùng | Một service không vượt 4 vCPU |
| Quota | Ngân sách tổng trong scope/thời kỳ | Team có 100 vCPU request trong cluster |
| Reservation | Capacity được giữ cho workload | 8 build slots dành riêng cho release |
| Priority | Thứ tự được cấp tài nguyên khi thiếu | Production operation ưu tiên hơn sandbox |
| Budget | Giới hạn chi phí hoặc mức tiêu thụ tiền | Team có ngân sách tháng |
| Commitment | Cam kết dùng/mua capacity trong thời hạn | Mức sử dụng tối thiểu theo năm |

Quota không bảo đảm tài nguyên thực sự sẵn có. Reservation có thể giữ capacity nhưng làm giảm phần dùng chung. Budget cảnh báo hoặc chặn chi tiêu theo policy, còn limit có thể ngăn một workload tiêu thụ quá nhiều tài nguyên dù budget team còn.

IDP cần giải thích rõ cơ chế nào được áp dụng cho mỗi profile và package để người dùng không nhầm quota với guaranteed capacity.

## 10. Chọn thời hạn sử dụng theo vòng đời workload

Thời hạn sử dụng (duration/TTL) quyết định resource hoặc capability được duy trì bao lâu. Đây là yếu tố quan trọng với môi trường tạm, build runner, preview deployment, test database và sandbox.

Có thể phân loại:

- **Ephemeral:** tạo cho một tác vụ hoặc phiên làm việc, tự hủy khi hoàn tất.
- **Short-lived:** tồn tại vài giờ hoặc vài ngày cho kiểm thử, demo hoặc review.
- **Long-lived:** tồn tại nhiều tuần/tháng cho staging hoặc integration.
- **Persistent:** phục vụ workload lâu dài như production hoặc shared service.
- **Scheduled:** hoạt động theo lịch, có thể sleep ngoài giờ.

Thời hạn cần gắn với mục đích và dữ liệu. Môi trường preview có thể TTL 3 ngày; test environment có thể TTL 14 ngày nếu owner gia hạn; production không nên tự xóa chỉ vì hết một TTL thông thường.

TTL cần có owner, thời điểm hết hạn, cảnh báo trước, quy trình gia hạn, hành vi khi hết hạn và ngoại lệ. Nếu resource chứa dữ liệu quan trọng, phải có chính sách backup/export trước cleanup.

## 11. Thiết kế TTL và tự động cleanup

Một lifecycle policy có thể gồm:

1. Khi tạo resource, ghi owner, purpose, createdAt và expiresAt.
2. Gửi thông báo trước thời hạn.
3. Cho phép owner gia hạn theo quota và policy.
4. Khi hết hạn, chuyển sang trạng thái Expiring hoặc PendingDeletion.
5. Kiểm tra dependency, lock và hoạt động đang chạy.
6. Thực hiện snapshot/export nếu policy yêu cầu.
7. Xóa resource theo thứ tự dependency.
8. Xác minh cleanup và giải phóng quota.
9. Ghi audit và cập nhật catalog.

Không nên xóa ngay khi TTL vừa hết mà không kiểm tra trạng thái. Một test job có thể vẫn chạy, một developer có thể đang review hoặc resource có thể chứa dữ liệu cần giữ. Ngược lại, nếu chỉ gửi email nhắc mà không có cleanup tự động, tài nguyên tạm có thể tồn tại vô thời hạn.

Nên hỗ trợ grace period và policy khác nhau theo loại resource. Grace period không nên trở thành thời gian gia hạn vô hạn; cần có giới hạn số lần gia hạn và owner rõ ràng.

## 12. Chọn gói dịch vụ theo mức độ quan trọng

Gói dịch vụ (service tier/package) gom các mức công suất, SLO, tính năng bảo vệ, support và chính sách vận hành thành lựa chọn dễ hiểu. Một package có thể mô tả:

- Capacity baseline và scaling range.
- Availability target/SLO.
- Backup, retention và recovery.
- Observability và alert.
- Security controls và isolation.
- Support hours và incident response.
- Quota, usage cap và cost model.
- Thời hạn cam kết hoặc lifecycle.
- Điều kiện eligibility và approval.

Ví dụ gói:

| Gói | Mục tiêu | Năng lực điển hình |
|---|---|---|
| Sandbox | Học tập, thử nghiệm, prototype | Capacity giới hạn, TTL ngắn, best-effort |
| Standard | Dịch vụ nội bộ thông thường | Baseline capacity, monitoring, backup phù hợp |
| Business Critical | Hành trình nghiệp vụ quan trọng | SLO cao hơn, redundancy, alert/on-call và recovery rõ |
| Dedicated | Workload cần cô lập hoặc capacity đặt trước | Resource reservation, isolation và support riêng |

Tên và nội dung package phải phản ánh năng lực thực tế. Không nên dùng nhãn “Premium” nếu không có SLO, capacity hoặc support khác biệt được đo và vận hành.

## 13. Không đồng nhất service tier với kích thước máy

Một package không chỉ là số CPU và memory. Hai service có cùng compute nhưng nhu cầu availability, backup, support và security khác nhau.

Ví dụ, một API staging có thể cần 2 vCPU nhưng không cần multi-zone hoặc 24/7 on-call. Một API thanh toán có thể chỉ dùng 2 vCPU nhưng cần redundancy, backup, restore test, alert và incident response chặt chẽ.

Vì vậy, package nên tách:

- Compute profile.
- Data/storage profile.
- Availability/recovery profile.
- Security profile.
- Observability/support profile.
- Duration/lifecycle profile.

Người dùng có thể chọn một bundle đã được kiểm thử hoặc cấu hình các dimension trong phạm vi cho phép. Nếu các dimension được chọn không tương thích, IDP phải báo conflict thay vì âm thầm bỏ qua một yêu cầu.

## 14. Tính tổng chi phí theo thời gian sử dụng

Giá mỗi giờ hoặc mỗi đơn vị tài nguyên chỉ là một phần của tổng chi phí. Cần tính cả phí compute, storage, network, license, backup, observability, support và chi phí nhàn rỗi.

Một mô hình khái niệm:

`Total Cost = Compute + Storage + Network + Managed Services + Observability + Support + Idle/Reservation Cost`

Với tài nguyên tính theo thời gian:

`Compute Cost = Provisioned Units × Unit Price × Billable Duration`

Với storage:

`Storage Cost = Stored Capacity × Unit Price × Retention Duration`

Với package có phí cố định:

`Package Cost = Base Fee × Billing Period + Variable Usage Charges`

Các công thức là khung ước lượng; provider có thể tính theo giây, giờ, request, IOPS, GB-month, egress hoặc tier. Cần công bố đơn vị, thời điểm bắt đầu tính phí, làm tròn, minimum charge và các khoản không bao gồm.

### Ví dụ ước tính

Một môi trường test có 2 vCPU, 4 GiB memory và 100 GiB storage trong 10 ngày. Nếu đơn giá minh họa là 0,04 đơn vị tiền/vCPU-giờ, 0,006 đơn vị tiền/GiB-giờ và 0,10 đơn vị tiền/GiB-tháng, có thể tính phần compute và storage riêng rồi cộng network, backup và managed service nếu có.

Không nên đưa ví dụ giá minh họa thành bảng giá thật. Portal cần lấy rate card hiện hành từ nguồn billing có thẩm quyền và hiển thị thời điểm cập nhật.

## 15. Đánh giá thời hạn và cam kết mua capacity

Một số provider hoặc nền tảng nội bộ có mức giá khác nhau tùy thời hạn cam kết. Commitment có thể giảm đơn giá nhưng tạo nghĩa vụ trả phí trong cả thời hạn, kể cả khi mức sử dụng giảm.

Cần so sánh:

- On-demand: linh hoạt, giá đơn vị thường cao hơn.
- Reserved capacity: giữ trước capacity hoặc quyền sử dụng trong một kỳ.
- Savings/commitment plan: cam kết mức chi tiêu hoặc usage trong kỳ.
- Spot/preemptible: giá thấp hơn nhưng có thể bị thu hồi.
- Dedicated capacity: cô lập hoặc đảm bảo capacity theo hợp đồng.
- Shared pool: tận dụng capacity chung, có thể có quota/fairness.

Không nên chọn commitment chỉ vì đơn giá thấp. Cần xem utilization ổn định, forecast, khả năng thay đổi workload, portability, cancellation terms và rủi ro trả phí cho capacity không dùng.

Với workload biến động mạnh hoặc chưa có lịch sử, on-demand/shared pool có thể phù hợp hơn. Với workload nền ổn định, reservation có thể giảm chi phí nếu cam kết không vượt nhu cầu dài hạn.

## 16. So sánh chi phí theo workload profile

Chi phí cần được so sánh trên cùng một workload và cùng mức SLO. Nếu package A rẻ hơn nhưng thiếu backup hoặc có thời gian hoàn tất dài hơn, hai lựa chọn không tương đương.

Một bảng so sánh nên gồm:

| Dimension | Package A | Package B | Ý nghĩa |
|---|---|---|---|
| Capacity baseline | Shared small | Dedicated medium | Tốc độ và isolation |
| Scaling | Giới hạn thấp | Mở rộng theo quota | Burst handling |
| Availability | Best-effort | Multi-zone | Rủi ro downtime |
| Backup | Theo ngày | Theo giờ | RPO |
| Recovery | Best-effort | Có restore target | RTO |
| Support | Giờ làm việc | On-call | Thời gian phản hồi |
| Duration | TTL 7 ngày | Persistent | Lifecycle |
| Billing | Theo usage | Base + usage | Chi phí dự đoán |

Nên tính chi phí trên đơn vị kết quả hữu ích: cost per successful build, cost per deployment, cost per active environment-day hoặc cost per request đạt SLO. Cách này giúp so sánh package hiệu quả hơn chi phí tổng đơn thuần.

## 17. Tối ưu capacity bằng rightsizing

Rightsizing là điều chỉnh tài nguyên theo mức sử dụng và yêu cầu thực tế. Nó có thể giảm chi phí nhưng cần tránh cắt quá sát khiến workload không còn headroom.

Quy trình:

1. Thu thập metrics đủ dài để bao phủ chu kỳ tải.
2. Phân tích average, p95, p99 và peak.
3. Xem CPU throttling, OOM, queue và latency.
4. Xác định resource request/limit hiện tại.
5. Mô phỏng profile thấp hơn trong staging hoặc canary.
6. Theo dõi SLO và error budget.
7. Thay đổi theo từng bước.
8. Giữ khả năng rollback.
9. Đo cost saving và tác động vận hành.

Không nên rightsizing dựa trên một ngày yên tĩnh hoặc một khoảng thời gian không có batch job. Cần xem mùa vụ, lịch release, backup, data import và peak traffic.

Với workload có burst, có thể chọn baseline nhỏ cùng autoscaling hoặc queue-based scaling. Với workload stateful, thay đổi memory/storage có thể cần kế hoạch riêng.

## 18. Capacity planning và dự báo tăng trưởng

Capacity planning dự báo nhu cầu trong một khoảng thời gian để tránh thiếu tài nguyên hoặc mua dư. Nên kết hợp lịch sử usage với kế hoạch sản phẩm, adoption và thay đổi kiến trúc.

Các bước:

- Xác định metric nhu cầu: active service, build minutes, environment count, request rate, storage.
- Thu thập lịch sử theo ngày/tuần/tháng.
- Tách trend, seasonality và burst.
- Xác định growth assumption.
- Tính capacity theo SLO và headroom.
- Đánh giá provider quota và lead time cấp thêm capacity.
- Tạo kịch bản thấp, cơ sở và cao.
- Review định kỳ với platform owners và service teams.

Dự báo không phải con số chính xác tuyệt đối. Nên ghi rõ giả định và cập nhật khi adoption, workload mix hoặc provider constraints thay đổi.

## 19. Showback và chargeback theo team/service

Showback cung cấp thông tin chi phí cho owner mà chưa trực tiếp thu tiền nội bộ. Chargeback phân bổ chi phí vào ngân sách hoặc đơn vị chịu trách nhiệm.

Để phân bổ đúng, resource cần có metadata:

- Owner team và service.
- Environment và cost center.
- Resource type và region.
- Project/product hoặc tenant.
- Tag nhận diện shared resource.
- Thời điểm tạo và xóa.
- Usage quantity và rate card version.

Chi phí shared platform cần có quy tắc phân bổ minh bạch, ví dụ theo usage, số service, request volume hoặc tỷ lệ cố định. Không nên phân bổ toàn bộ shared cost theo số lượng service nếu một số service tiêu thụ nhiều hơn đáng kể.

Showback nên giúp nhóm hiểu cost driver và cơ hội tối ưu. Nếu số liệu chỉ hiển thị tổng tiền mà không giải thích compute, storage, egress và idle resource, nhóm khó hành động.

## 20. Thiết kế package catalog trong IDP

Package catalog nên trình bày lựa chọn bằng ngôn ngữ người dùng hiểu, nhưng thông số bên dưới phải có contract rõ.

Một package definition có thể gồm:

~~~yaml
apiVersion: platform.example/v1
kind: ServicePackage
metadata:
  name: standard-api
  version: 2.1.0
spec:
  description: Standard internal API service
  eligibility:
    environments:
      - development
      - staging
      - production
  capacity:
    cpuRequest: "1"
    memoryRequest: "2Gi"
    minReplicas: 2
    maxReplicas: 6
  availability:
    topology: zone-aware
    sloTarget: "99.9%"
  lifecycle:
    defaultDuration: persistent
    reviewIntervalDays: 90
  operations:
    backupProfile: standard
    observabilityProfile: default
    supportTier: business-hours
  quota:
    maxStorageGiB: 100
~~~

Đây là schema minh họa. Package thực tế cần xác định semantics cho SLO, backup, support và quota; tránh khai báo một giá trị mà platform không có khả năng thực thi hoặc đo lường.

Catalog cần cho biết package bao gồm gì, giới hạn gì, chi phí ước tính, thời hạn, điều kiện nâng cấp và owner hỗ trợ. Nếu package yêu cầu approval hoặc chỉ áp dụng production, điều đó cần hiển thị trước khi người dùng submit.

## 21. Workflow chọn package và capacity

Một workflow có thể thực hiện:

1. Người dùng chọn loại workload và mục đích.
2. Portal đề xuất profile phù hợp dựa trên workload type.
3. Người dùng chọn capacity, duration và package.
4. IDP tính cost estimate từ rate card và usage assumption.
5. Policy engine kiểm tra quota, eligibility, environment và SLO.
6. Nếu vượt quota hoặc cần reservation, yêu cầu approval.
7. Workflow tạo resource và gắn owner, expiry, package version.
8. Telemetry theo dõi usage, saturation và cost.
9. Trước khi hết hạn, portal thông báo gia hạn hoặc cleanup.
10. Sau một khoảng usage, IDP có thể đề xuất rightsizing hoặc package khác.

Đề xuất tự động chỉ nên là gợi ý có giải thích. Không tự ý đổi package production hoặc hạ capacity mà không qua policy và owner approval phù hợp.

## 22. Ví dụ: chọn gói cho ba loại workload

Giả sử một team có ba nhu cầu:

**Preview environment cho pull request:** chỉ dùng vài giờ hoặc vài ngày, dữ liệu có thể tạo lại, không cần SLO cao. Có thể chọn sandbox profile, shared capacity, TTL 3 ngày và cleanup tự động. Chi phí được tính theo environment-hour và storage-day.

**API staging tích hợp:** hoạt động thường xuyên trong giờ làm việc, cần kết nối với các service khác và dữ liệu test ổn định. Có thể chọn standard package, baseline 2 replica, backup phù hợp và TTL 30 ngày có owner review.

**API production quan trọng:** cần availability, backup, alert, support và capacity dự phòng. Có thể chọn business-critical package với topology phù hợp, min replicas, scaling range, recovery target và review định kỳ.

Ba workload có thể dùng cùng một runtime nhưng cần package khác nhau do duration, criticality và SLO khác nhau. Nếu team chọn sandbox cho production, policy phải chặn hoặc yêu cầu thay đổi package trước khi deploy.

## 23. Theo dõi usage và cảnh báo capacity/cost

Sau khi provision, IDP cần so sánh capacity đã cấp với usage thực tế.

Các tín hiệu:

- CPU/memory utilization và throttling.
- Storage used, IOPS và throughput.
- Network egress và request volume.
- Active/idle environment.
- Build minutes và runner occupancy.
- Queue depth và worker concurrency.
- Provider quota consumption.
- Cost theo service/team/environment.
- Resource age và thời gian sau lần sử dụng cuối.
- SLO, error budget và saturation.

Cảnh báo có thể kích hoạt khi quota gần hết, budget vượt ngưỡng, environment sắp hết TTL, storage gần đầy hoặc capacity headroom thấp. Cảnh báo cần hướng dẫn hành động: tăng quota, giảm tài nguyên, gia hạn, chuyển package hoặc cleanup.

Không nên chỉ gửi cảnh báo sau khi chi phí đã vượt budget. Có thể dùng forecast để cảnh báo sớm khi tốc độ tiêu thụ hiện tại dự kiến vượt ngân sách cuối kỳ.

## 24. Quy tắc nâng cấp, hạ cấp và gia hạn package

Thay đổi package có thể ảnh hưởng runtime, dữ liệu, SLO và chi phí. Cần có quy trình rõ:

- **Upgrade:** tăng capacity hoặc SLO, bổ sung backup/support.
- **Downgrade:** giảm capacity hoặc chuyển sang tier thấp hơn.
- **Renewal:** kéo dài thời hạn sử dụng hoặc commitment.
- **Suspend:** tạm ngừng workload nhưng giữ dữ liệu hoặc metadata.
- **Expire:** hết hạn theo policy.
- **Terminate:** thu hồi resource và xử lý dữ liệu theo retention.

Trước khi downgrade, kiểm tra usage peak, replica, storage, SLO và dependency. Trước khi terminate, kiểm tra backup, owner approval, legal/data retention và resource dependencies. Gia hạn cần kiểm tra quota và budget.

Với package có commitment, cần hiển thị ngày bắt đầu/kết thúc, phí tối thiểu, điều kiện hủy và hậu quả nếu giảm usage trước khi người dùng xác nhận.

## 25. Đo hiệu quả capacity và package

Đội nền tảng cần đo cả hiệu quả sử dụng, độ tin cậy và trải nghiệm lựa chọn.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Utilization | CPU/memory/storage utilization theo profile | Capacity có bị cấp dư hoặc thiếu không? |
| Headroom | Capacity còn khả dụng và thời gian scale-up | Có hấp thụ burst/failure được không? |
| Performance | p95/p99 latency, throughput, completion time | Package có đáp ứng SLO không? |
| Saturation | Queue wait, worker busy, throttling, pool wait | Điểm nghẽn ở đâu? |
| Cost efficiency | Cost per active environment-day/build/deployment | Chi phí có tương xứng giá trị không? |
| Idle waste | Tỷ lệ tài nguyên nhàn rỗi và resource age | Có thể cleanup hoặc sleep không? |
| Lifecycle | Tỷ lệ resource hết TTL được cleanup đúng hạn | Duration policy có hiệu quả không? |
| Fairness | Quota/concurrency theo tenant và wait time | Các team có được phân bổ công bằng không? |
| Package fit | Tỷ lệ upgrade/downgrade sau usage review | Package ban đầu có phù hợp không? |
| Forecast accuracy | Sai lệch giữa capacity forecast và actual | Kế hoạch có đáng tin cậy không? |
| Experience | Thời gian chọn package và số lần cần hỗ trợ | Lựa chọn có dễ hiểu không? |

Nên phân đoạn theo workload type, environment, package, tenant và criticality. Utilization trung bình toàn cluster có thể che giấu một node pool hoặc provider quota đã bão hòa.

## 26. Những sai lầm cần tránh

- **Chọn CPU/memory theo cảm tính:** không dựa trên workload và metrics.
- **Dùng utilization trung bình:** bỏ qua peak, tail latency và burst.
- **Nhầm quota với guaranteed capacity:** quota cho phép dùng nhưng không giữ tài nguyên sẵn.
- **Chỉ nhìn giá compute:** bỏ qua storage, egress, backup, observability và support.
- **Chọn package theo tên:** không kiểm tra SLO và năng lực thực tế.
- **Dùng một profile cho mọi workload:** API, batch, build và database có đặc điểm khác nhau.
- **Đặt TTL nhưng không cleanup:** resource vẫn tồn tại và phát sinh chi phí.
- **Xóa ngay khi hết hạn:** có thể làm mất dữ liệu hoặc gián đoạn công việc.
- **Cam kết dài hạn khi demand chưa ổn định:** tạo chi phí không sử dụng.
- **Scale theo metric không liên quan:** tăng replica khi bottleneck là provider quota.
- **Rightsize theo một khoảng yên tĩnh:** thiếu capacity khi peak hoặc batch chạy.
- **Không tính chi phí shared platform:** showback thiếu chính xác.
- **Không có owner hoặc expiry:** resource mồ côi và khó thu hồi.
- **Tự động downgrade production:** có thể vi phạm SLO hoặc recovery target.
- **Không theo dõi forecast:** chỉ phát hiện budget vượt khi đã quá muộn.

## 27. Tiêu chí của một quy trình chọn capacity, duration và package đáng tin cậy

Một IDP hỗ trợ lựa chọn tốt thường đáp ứng:

- Workload profile mô tả traffic, concurrency, duration, data và criticality.
- Capacity được chọn theo benchmark, SLO và headroom.
- CPU, memory, storage, I/O và network được đánh giá riêng.
- Resource profile có thông số, giới hạn và trường hợp sử dụng rõ.
- Autoscaling có min/max, cooldown và metric phù hợp.
- Quota, limit, reservation, priority và budget được phân biệt.
- Duration/TTL gắn với owner, purpose, expiry, grace period và cleanup.
- Service package mô tả capacity, SLO, backup, support, security và cost.
- Giá ước tính dùng rate card có nguồn và thời điểm cập nhật.
- Commitment được đánh giá theo forecast và rủi ro utilization.
- Rightsizing dựa trên metrics đủ dài và có canary/rollback.
- Showback/chargeback gắn resource với owner và cost center.
- Portal hiển thị upgrade, downgrade, renewal và expiry semantics.
- Usage, saturation, idle waste, cost và package fit được đo liên tục.

Khi capacity, thời hạn và gói dịch vụ được đánh giá cùng nhau, lập trình viên có thể chọn cấu hình đáp ứng nhu cầu mà hiểu rõ chi phí và giới hạn; platform team có thể phân bổ tài nguyên công bằng, giữ headroom và bảo vệ SLO; tổ chức có thể dự báo ngân sách, giảm tài nguyên nhàn rỗi và thu hồi môi trường tạm đúng lúc. IDP biến quyết định hạ tầng thành lựa chọn có thông tin, có policy và có thể theo dõi trong toàn bộ vòng đời.

