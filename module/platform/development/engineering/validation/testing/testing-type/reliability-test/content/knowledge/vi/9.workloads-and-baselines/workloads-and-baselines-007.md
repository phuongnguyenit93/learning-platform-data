# Giữ workload tiếp tục trong giai đoạn gây lỗi và phục hồi

Một bài kiểm thử độ tin cậy thường có ba giai đoạn: đo baseline, chủ động tạo lỗi và quan sát phục hồi. Nếu test runner dừng hoặc giảm tải ngay khi fault xuất hiện, rồi chỉ tiếp tục gửi request sau khi hệ thống đã khỏe, nhóm sẽ bỏ lỡ một phần quan trọng của hành vi thực tế. Người dùng vẫn gửi request trong lúc dependency chậm, node failover hoặc queue đang được xử lý lại. Hệ thống phải phục hồi trong khi tiếp tục phục vụ lượng công việc mới.

Vì vậy, với kịch bản cần kiểm tra khả năng chịu lỗi dưới tải, **workload phải tiếp tục xuyên suốt giai đoạn baseline, fault và recovery theo cùng mô hình đã định**. Biến chính thay đổi là fault: được bật ở giai đoạn gây lỗi và được loại bỏ ở giai đoạn phục hồi. Việc giữ workload ổn định giúp so sánh SLI/SLO, tài nguyên, hàng đợi và tính đúng đắn dữ liệu giữa các giai đoạn.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, cách tổ chức này hỗ trợ đo lỗi dependency, quá tải, fault injection, failover, chạy dài hạn và bằng chứng phục hồi theo RTO/RPO. Bài học tập trung vào cách duy trì tải đại diện, kiểm soát load generator và xác minh hệ thống trở lại ổn định khi request mới vẫn tiếp tục đến.

## 1. Vì sao workload cần tiếp tục khi fault xảy ra

Trong production, lưu lượng thường không tự dừng khi một dependency bị chậm hoặc một node bị mất. Gateway vẫn nhận request; client vẫn gửi thao tác; message broker vẫn nhận event; người dùng có thể thử lại. Nếu test dừng workload đúng lúc fault xuất hiện, hệ thống có thể trông như phục hồi rất nhanh vì không còn công việc mới cạnh tranh tài nguyên.

Giữ workload tiếp tục giúp trả lời các câu hỏi quan trọng:

- Hệ thống còn xử lý được bao nhiêu request hợp lệ khi dependency gặp lỗi?
- Timeout, retry, circuit breaker và load shedding có giới hạn tác động mà vẫn phục vụ được hành trình ưu tiên không?
- Khi fault được loại bỏ, dịch vụ có phục hồi trong lúc request mới tiếp tục đến không?
- Queue backlog có giảm hay tiếp tục tăng dưới tải đang duy trì?
- Replica có bắt kịp dữ liệu mới trong khi vẫn nhận ghi/đọc không?
- SLI/SLO có trở lại và duy trì trong ngưỡng, hay chỉ tốt lên vì test runner đã giảm tải?
- Có giao dịch trùng, event bị bỏ sót hoặc ghi đã ACK bị mất trong lúc chuyển trạng thái không?

Nếu workload bị dừng ở giai đoạn fault, phép đo chỉ phản ánh khả năng phục hồi khi hệ thống gần như rảnh. Nếu workload bị giảm trong giai đoạn recovery, nhóm có thể bỏ qua việc backlog không drain nổi hoặc capacity sau failover không đủ để vừa xử lý công việc tồn vừa phục vụ request mới.

## 2. Ba giai đoạn với cùng một mô hình tải

Một kịch bản cơ bản gồm baseline, fault và recovery. Cần định nghĩa workload trước khi chạy và giữ cùng tốc độ đến, concurrency, phân bố thao tác, dữ liệu và think time qua các giai đoạn, trừ khi chính thay đổi đó là biến thử nghiệm có chủ đích.

```mermaid
flowchart LR
    A[Baseline\nWorkload chạy ổn định] --> B[Fault\nWorkload giữ nguyên\nFault được tiêm]
    B --> C[Recovery\nWorkload giữ nguyên\nFault được loại bỏ]
    C --> D[Verify\nSLI/SLO ổn định\nQueue drain và đối soát dữ liệu]
```

| Giai đoạn | Workload | Điều kiện hệ thống | Điều cần ghi nhận |
|---|---|---|---|
| Baseline | Bắt đầu và duy trì ở mức đại diện | Không có fault chủ động; hệ thống ổn định | Error rate, p95/p99, throughput, tài nguyên, queue, trạng thái dữ liệu |
| Fault | Tiếp tục cùng mô hình tải | Tiêm latency, packet loss, node failure, dependency outage hoặc fault đã chọn | Mức suy giảm, blast radius, retry, failover, queue growth, invariant |
| Recovery | Tiếp tục cùng mô hình tải | Loại bỏ fault; hệ thống phải phục hồi và xử lý backlog | Thời gian SLI trở lại, queue drain, resource headroom, replica catch-up, RTO/RPO |
| Verify | Giữ tải đủ lâu theo cửa sổ xác nhận | Không còn fault; trạng thái cần ổn định | SLI/SLO duy trì, không tái phát, dữ liệu nhất quán và công việc tồn được xử lý |

Giai đoạn Verify là phần quan sát sau khi các chỉ số bắt đầu trở lại ngưỡng. Không nên kết luận phục hồi ngay ở mẫu metric đầu tiên có vẻ tốt; cần một cửa sổ ổn định đã định trước.

## 3. Định nghĩa workload trước khi bắt đầu

Workload phải đại diện cho hành vi người dùng hoặc hệ thống nền mà bài test muốn mô phỏng. Một con số request/giây đơn lẻ thường không đủ để mô tả tải.

Các yếu tố cần xác định:

- **Arrival rate:** số request hoặc event được đưa vào mỗi giây/phút.
- **Concurrency:** số thao tác đồng thời đang được xử lý hoặc chờ.
- **Workload mix:** tỷ lệ đọc/ghi, endpoint, tenant, loại giao dịch và kích thước payload.
- **Think time:** khoảng nghỉ giữa thao tác của một virtual user nếu mô hình cần mô phỏng hành vi người dùng.
- **Data profile:** kích thước, phân bố, hot key, tenant skew và trạng thái dữ liệu.
- **Client behavior:** deadline, timeout, retry, backoff và idempotency theo hành vi thực tế.
- **Duration:** thời gian baseline, fault, recovery và verify.
- **Offered load và achieved throughput:** lượng công việc được gửi so với lượng hệ thống hoàn tất.

Ví dụ, một luồng checkout có thể gồm 60% đọc tồn kho, 25% tạo đơn và 15% truy vấn trạng thái. Nếu test chỉ gửi request đọc, nó không kiểm tra được transaction, idempotency hoặc tính nhất quán khi failover. Workload mix cần phản ánh các thao tác tạo tải và rủi ro liên quan đến giả thuyết.

Giữ seed hoặc dữ liệu đầu vào có thể tái tạo để các lần chạy so sánh được. Nếu mỗi giai đoạn dùng một tập dữ liệu khác hẳn, sự khác biệt kết quả có thể đến từ dữ liệu thay vì fault.

## 4. Chọn mô hình phát tải phù hợp

Hai cách phát tải phổ biến có đặc tính khác nhau:

**Open-loop (arrival-rate driven):** test runner lên lịch gửi request theo tốc độ đến đã định, không chờ request trước hoàn tất mới gửi request tiếp theo. Mô hình này phù hợp khi muốn giữ offered load độc lập với tốc độ phản hồi của hệ thống, ví dụ lưu lượng người dùng hoặc event đến liên tục. Cần theo dõi request bị trễ ngay tại load generator, số request không gửi kịp và giới hạn outstanding work để tránh generator tự tạo backlog vô hạn.

**Closed-loop (concurrency/user driven):** một virtual user chỉ gửi thao tác tiếp theo sau khi thao tác trước hoàn tất, có thể cộng thêm think time. Khi hệ thống chậm, tốc độ phát sinh request tự giảm. Mô hình này phù hợp nếu hành vi người dùng thực sự chờ phản hồi rồi mới tiếp tục, nhưng có thể làm offered load giảm trong lúc fault và che khuất mức tải mà hệ thống phải chịu.

| Đặc tính | Open-loop | Closed-loop |
|---|---|---|
| Điều khiển chính | Tốc độ request đến | Số user/concurrency |
| Khi hệ thống chậm | Offered load vẫn theo lịch nếu generator đủ năng lực | Throughput thường giảm do user chờ phản hồi |
| Rủi ro đo lường | Generator không gửi kịp hoặc tạo backlog cục bộ | Coordinated omission và tải giảm theo phản hồi |
| Phù hợp khi | Cần duy trì arrival rate độc lập với response time | Cần mô phỏng user tuần tự có think time |

Không có mô hình nào luôn đúng. Chọn theo nguồn tải thực tế và ghi rõ cách diễn giải. Nếu dùng closed-loop, không kết luận rằng hệ thống chịu được arrival rate cố định chỉ từ số user cố định. Nếu dùng open-loop, phải chứng minh load generator có đủ CPU, network và connection để giữ lịch gửi.

Với open-loop, nên ghi thời điểm request dự kiến được gửi và thời điểm thực sự gửi. Nếu generator bị nghẽn, latency tính từ thời điểm thực gửi có thể đánh giá thấp trải nghiệm; cần đo cả scheduled-to-completion latency hoặc chỉ rõ phần request bị trễ trước khi rời generator.

## 5. Giữ workload nhất quán qua baseline, fault và recovery

Để so sánh công bằng, giữ các yếu tố sau ổn định:

1. Cùng arrival rate hoặc concurrency mục tiêu.
2. Cùng tỷ lệ endpoint và loại thao tác.
3. Cùng kích thước payload, phân bố tenant và đặc tính dữ liệu.
4. Cùng timeout/retry behavior của client, trừ khi đó là biến được thử.
5. Cùng số load generator, vị trí mạng và cấu hình máy phát tải.
6. Cùng cửa sổ đo và quy tắc tính SLI/SLO.

Ghi rõ mốc chuyển pha. Test runner nên phát sự kiện `baseline_started`, `fault_started`, `fault_ended`, `recovery_verified` cùng `test_run_id` và `scenario_id`. Fault injector và workload generator phải dùng cùng đồng hồ chuẩn hoặc có thể đối chiếu timestamp.

Nếu cần thử nhiều mức tải, có thể thiết kế các lượt riêng với mức arrival rate khác nhau. Trong mỗi lượt, giữ mức tải mục tiêu xuyên suốt các pha. Không thay đổi workload giữa fault và recovery rồi quy toàn bộ khác biệt cho cơ chế phục hồi.

Một số workload thực tế có chu kỳ như giờ cao điểm hoặc batch. Có thể phát lại cùng một profile thời gian ở mỗi lần chạy hoặc dùng một profile cố định qua cả ba pha. Điều quan trọng là nhóm biết thay đổi nào thuộc workload và thay đổi nào thuộc fault.

## 6. Đo offered load, achieved throughput và backlog

Khi fault xảy ra, throughput hoàn tất có thể thấp hơn arrival rate. Phần chênh lệch tích lũy thành backlog nếu hệ thống hoặc broker giữ công việc chờ xử lý.

Có thể dùng quan hệ gần đúng:

\[
\Delta Q \approx (\lambda - \mu) \times \Delta t
\]

Trong đó:

- (Q) là số công việc đang chờ.
- (lambda) là tốc độ công việc đến (arrival rate).
- (mu) là tốc độ công việc được hoàn tất (service/completion rate).
- (Delta t) là khoảng thời gian quan sát.

Nếu (lambda > \mu), queue có xu hướng tăng. Khi fault được loại bỏ, queue chỉ giảm nếu năng lực hoàn tất vượt tốc độ công việc mới đến, tức (mu > \lambda). Nếu throughput phục hồi chỉ bằng arrival rate, backlog cũ có thể không bao giờ được xử lý hết.

Ước lượng đơn giản thời gian drain backlog là:

\[
T_{drain} \approx \frac{Q_{backlog}}{\mu - \lambda}
\]

Công thức chỉ là ước lượng khi arrival và completion rate tương đối ổn định, mỗi công việc có chi phí tương đương và không có giới hạn khác. Trong hệ thống thực tế, cần đo phân bố kích thước công việc, ưu tiên queue, retry và biến động tải.

Theo dõi cả offered load và achieved throughput. Nếu chỉ nhìn throughput, hệ thống có thể có vẻ ổn định vì nó chỉ xử lý được một phần lượng request đang đến. Nếu chỉ nhìn arrival rate, không biết generator có thực sự gửi đủ hay không. Đối chiếu hai phía giúp phát hiện backlog hình thành ở generator, gateway, broker hoặc service.

## 7. Điều gì cần tiếp tục chạy trong từng loại fault

Workload nên tiếp tục theo mô hình đã định, nhưng nội dung quan sát cần chú ý đến từng failure mode:

| Fault | Hành vi cần giữ trong workload | Chỉ số cần quan sát |
|---|---|---|
| Dependency latency | Tiếp tục gửi các hành trình gọi dependency và hành trình không phụ thuộc | Timeout, retry, p99, pool utilization, blast radius |
| Dependency unavailable | Tiếp tục thao tác cần dependency và thao tác độc lập | Fallback, circuit breaker, tỷ lệ thành công theo journey |
| Node/zone failure | Duy trì request mix qua lúc định tuyến lại | Error burst, failover time, capacity dự phòng, SLI |
| Quá tải | Giữ arrival rate hoặc concurrency mục tiêu đã chọn | Offered/achieved throughput, queue, saturation, load shedding |
| Replica lag | Tiếp tục đọc/ghi theo mô hình có read-after-write hoặc eventual consistency | Data age, replication lag, version và invariant |
| Consumer restart | Tiếp tục publish event trong lúc consumer dừng/chuyển node | Consumer lag, redelivery, duplicate, dead-letter và commit |
| Disk/IO degradation | Duy trì thao tác đọc/ghi đại diện | I/O latency, queue depth, write durability và p99 |

Không phải mọi request đều phải thành công trong fault phase. Kịch bản có thể cho phép một mức suy giảm theo SLO hoặc graceful degradation. Điều bắt buộc là các giới hạn đó được quy định trước và thao tác không được xác nhận sai, tạo dữ liệu trùng hoặc vượt blast radius.

## 8. Giai đoạn recovery vẫn phải có tải mới

Recovery không chỉ là thời điểm fault injector tắt. Hệ thống có thể vẫn còn backlog, retry đang chờ, replica chưa bắt kịp hoặc cache đang được làm nóng lại. Vì vậy, tiếp tục workload giúp kiểm tra phục hồi trong điều kiện có cạnh tranh tài nguyên thực tế.

Trong recovery phase, quan sát:

- **Service restoration:** tỷ lệ hoàn tất đúng, p95/p99 và error rate có trở lại SLO không?
- **Queue drain:** backlog có giảm trong khi công việc mới vẫn đến không? Thời gian drain có nằm trong mục tiêu không?
- **Capacity headroom:** service có đủ năng lực xử lý arrival rate mới và backlog còn lại không?
- **Retry recovery:** retry queue có được xử lý có kiểm soát, tránh retry storm sau khi dependency hồi phục không?
- **Replica catch-up:** replication lag có giảm về ngưỡng, dữ liệu đọc có đạt freshness yêu cầu không?
- **Data correctness:** thao tác đã ACK có tồn tại, thao tác chưa rõ kết quả có được đối soát, không có bản ghi/giao dịch trùng không?
- **Stability:** SLI có duy trì ổn định trong cửa sổ verify hay tiếp tục dao động khi backlog được xử lý?

Nếu giảm tải ngay khi fault kết thúc, queue có thể drain nhanh dù production vẫn có traffic. Điều đó không chứng minh capacity phục hồi đủ. Nếu giữ workload và queue vẫn tăng, hệ thống chưa có đủ headroom hoặc fault chưa thực sự được khắc phục.

## 9. Phân biệt fault đã kết thúc với hệ thống đã phục hồi

Hai mốc này khác nhau:

- **Fault ended:** điều kiện tiêm lỗi đã được loại bỏ, ví dụ network latency trở lại bình thường hoặc node đã khởi động.
- **System recovered:** dịch vụ đã trở lại tiêu chí SLI/SLO, backlog được xử lý theo mục tiêu, dữ liệu nhất quán và trạng thái vận hành ổn định.

Một node có thể đã healthy nhưng load balancer chưa định tuyến traffic về đúng; database có thể nhận kết nối nhưng replica lag vẫn cao; consumer có thể chạy lại nhưng dead-letter queue vẫn chứa event chưa xử lý. Do đó, recovery time không nên chỉ tính đến lúc injector dừng hoặc process báo healthy.

Định nghĩa trước điều kiện phục hồi, ví dụ: error rate và p99 dưới ngưỡng liên tục trong một cửa sổ ổn định; queue depth giảm về giới hạn; replica lag dưới ngưỡng; đối soát không phát hiện sai lệch. Mốc đạt đủ các điều kiện này mới là `recovery_verified`.

## 10. Liên hệ workload liên tục với RTO và RPO

**RTO (Recovery Time Objective)** là mục tiêu thời gian để đưa dịch vụ trở lại mức hoạt động chấp nhận được. Khi workload tiếp tục chạy, có thể đo rõ thời điểm failure bắt đầu và thời điểm hành trình người dùng thực sự trở lại SLO. Cần nêu rõ RTO kết thúc tại service restoration hay bao gồm cả data recovery; nếu hai mốc khác nhau, báo cáo riêng.

**RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận. Trong khi workload vẫn chạy, test runner cần lưu danh sách transaction/event đã được xác nhận cùng ID và timestamp. Sau failover/recovery, đối chiếu các ghi đó với nguồn dữ liệu phục hồi để xác định điểm nhất quán cuối cùng.

Các kiểm tra dữ liệu nên bao gồm:

- Mọi write đã ACK theo hợp đồng còn tồn tại sau phục hồi.
- Retry không tạo giao dịch hoặc reservation trùng; dùng idempotency key để đối soát.
- Event được xử lý ít nhất một lần không gây tác dụng nghiệp vụ lặp ngoài chính sách.
- Dữ liệu replica/cache tuân thủ giới hạn freshness.
- Queue tồn được drain, retry hoặc dead-letter theo quy tắc; không âm thầm bỏ công việc.
- Trạng thái nghiệp vụ cuối cùng khớp với nguồn chuẩn.

Không thể suy ra RPO chỉ từ số liệu queue hoặc replication lag nếu chưa đối chiếu dữ liệu thực. Cần xác định thao tác nào đã được xác nhận và điểm phục hồi dữ liệu nào là nhất quán.

## 11. Thiết kế điều kiện dừng an toàn

Giữ workload liên tục không có nghĩa tiếp tục vô hạn khi hệ thống vượt giới hạn an toàn. Trước khi chạy, xác định điều kiện dừng và người/tiến trình có quyền kích hoạt:

- Ảnh hưởng lan ra ngoài tenant, vùng hoặc môi trường test được phép.
- Xuất hiện mất dữ liệu, giao dịch trùng, split-brain hoặc vi phạm cách ly tenant.
- Error rate, latency, CPU, memory, disk hoặc queue vượt ngưỡng dừng đã duyệt.
- Load generator hoặc telemetry pipeline không còn đủ năng lực/độ tin cậy.
- Fault injector tác động nhầm thành phần hoặc vượt thời lượng.
- Hệ thống không thể phục hồi trong giới hạn thử nghiệm và có nguy cơ gây ảnh hưởng hệ thống dùng chung.

Khi chạm điều kiện dừng, ngừng fault injection trước hoặc theo quy trình đã định, sau đó giảm/dừng workload có kiểm soát nếu cần để đưa môi trường về trạng thái an toàn. Ghi rõ thời điểm dừng và lý do; không diễn giải một lần chạy bị dừng vì an toàn như một lần recovery hoàn chỉnh.

Nếu mục tiêu là đo recovery dưới tải, chỉ dừng workload sau khi đã đạt điều kiện verify hoặc khi điều kiện dừng an toàn bị kích hoạt. Không tự ý giảm tải chỉ để dashboard trở lại màu xanh.

## 12. Ví dụ thực hành: inventory chậm rồi phục hồi trong lúc checkout tiếp tục

Giả sử checkout gọi inventory để giữ hàng, payment để thu tiền và order service để tạo đơn. Nhóm muốn kiểm tra inventory chậm có làm cạn worker hay tạo đơn/payment trùng không, đồng thời muốn biết hệ thống mất bao lâu để phục hồi sau khi dependency khỏe lại.

**Thiết lập workload:** chạy một arrival rate đại diện, giữ nguyên tỷ lệ checkout thành công mới, truy vấn trạng thái và các request đọc độc lập. Dùng test data có ID duy nhất và idempotency key ổn định. Load generator ghi số request dự kiến, số đã gửi, số hoàn tất và số bị trễ tại chính generator.

**Baseline:** duy trì workload đến khi p95/p99, error rate, throughput, pool utilization và queue ổn định. Lưu số lượng order/reservation/payment để làm mốc đối soát.

**Fault:** tiêm latency vào inventory trong cửa sổ đã định. Không dừng workload. Theo dõi timeout, retry, circuit breaker, worker pool, queue, tỷ lệ checkout đúng và ảnh hưởng lên các hành trình không liên quan.

**Recovery:** loại bỏ latency nhưng tiếp tục cùng arrival rate và workload mix. Theo dõi queue có giảm không, inventory có đủ capacity xử lý cả request mới lẫn backlog không, p99 có trở lại SLO không và các request đang chờ có kết thúc đúng trạng thái không.

**Verify:** giữ workload thêm một cửa sổ ổn định. Đối soát order, reservation và payment theo idempotency key; kiểm tra không mất ghi đã ACK, không tạo giao dịch trùng và mọi queue tồn được xử lý theo chính sách.

Kết quả chỉ đạt khi các tiêu chí đã định đều thỏa mãn trong cả pha fault và recovery. Nếu p99 trở lại ngưỡng chỉ sau khi workload giảm, bài test không chứng minh được khả năng phục hồi dưới tải. Nếu queue vẫn tăng dù fault đã kết thúc, hệ thống chưa có đủ năng lực phục hồi trong điều kiện arrival rate đang duy trì.

## 13. Mẫu cấu hình workload xuyên suốt các pha

Mẫu dưới đây minh họa cách mô tả một phiên test. Thay placeholder bằng tải, cửa sổ và ngưỡng đã được chủ dịch vụ phê duyệt.

```yaml
reliability_workload_run:
  run_id: checkout-recovery-001
  scenario: inventory-latency-and-recovery
  workload:
    model: open_loop
    arrival_rate: approved_requests_per_second
    mix:
      checkout: approved_share
      status_read: approved_share
      independent_read: approved_share
    data_profile: representative-test-data
    client_retry_policy: production-relevant-policy
  phases:
    baseline:
      duration: approved_baseline_window
      workload: continue
      fault: none
    fault:
      duration: approved_fault_window
      workload: continue_same_rate_and_mix
      injection:
        target: inventory-service
        type: controlled_latency
    recovery:
      duration: until_recovery_verified
      workload: continue_same_rate_and_mix
      injection: removed
    verify:
      duration: approved_stability_window
      workload: continue_same_rate_and_mix
      required:
        - sli_within_slo
        - backlog_within_limit
        - data_invariants_hold
  measurements:
    - offered_arrival_rate
    - achieved_throughput
    - generator_scheduled_to_send_delay
    - error_rate
    - p95_and_p99_latency
    - queue_depth_and_drain_rate
    - resource_headroom
    - replication_lag
    - transaction_reconciliation
  recovery_targets:
    rto: approved_target
    rpo: approved_target
  stop_conditions:
    - out_of_scope_impact
    - data_integrity_violation
    - generator_or_telemetry_invalid
    - safety_threshold_exceeded
```

Trong báo cáo, ghi rõ workload có thực sự được duy trì qua từng pha không. Nếu load generator bị nghẽn hoặc không đạt arrival rate, kết quả về khả năng chịu tải có thể không đủ bằng chứng. Nếu workload thay đổi giữa fault và recovery, phải ghi thay đổi đó và giới hạn kết luận.

## 14. Những sai lầm thường gặp

- **Dừng workload ngay khi fault bắt đầu.** Không quan sát được tác động dưới tải thực và có thể đánh giá thấp suy giảm.
- **Giảm tải khi fault kết thúc.** Queue drain nhanh giả tạo, che việc capacity phục hồi không đủ cho traffic mới.
- **Chỉ giữ số virtual user mà không xem arrival rate.** Khi response chậm, closed-loop có thể tự giảm lượng request đến.
- **Không đo load generator.** Generator nghẽn làm hệ thống nhận ít tải hơn kế hoạch và kết quả không hợp lệ.
- **Chỉ nhìn throughput hoàn tất.** Throughput có thể thấp hơn offered load trong lúc backlog tăng.
- **Coi fault ended là system recovered.** Cần kiểm tra SLI/SLO, queue, replica, dữ liệu và cửa sổ ổn định.
- **Không giữ workload mix và dữ liệu nhất quán.** Khác biệt giữa các pha có thể đến từ workload thay vì fault.
- **Bỏ qua request đang chờ và retry.** Có thể còn giao dịch không rõ kết quả, event trùng hoặc queue chưa drain.
- **Không có stop condition.** Thử nghiệm có thể vượt phạm vi an toàn khi failure lan rộng.

Giữ workload tiếp tục qua fault và recovery cho phép đánh giá hệ thống trong điều kiện gần với thực tế hơn: công việc mới vẫn đến trong khi thành phần lỗi được cô lập, thay thế hoặc phục hồi. Khi offered load được đo đúng, workload mix được giữ nhất quán, backlog được theo dõi và dữ liệu được đối soát, nhóm có thể chứng minh không chỉ rằng hệ thống đã khỏe lại mà còn rằng nó phục hồi đủ năng lực để tiếp tục phục vụ người dùng theo SLI/SLO và mục tiêu RTO/RPO.
