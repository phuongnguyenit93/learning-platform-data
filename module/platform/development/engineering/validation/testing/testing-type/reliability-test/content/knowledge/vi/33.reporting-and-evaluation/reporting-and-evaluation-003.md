# Kết quả người dùng, dữ liệu và tài nguyên trong từng giai đoạn

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), một kịch bản có thể trải qua nhiều giai đoạn: baseline trước sự cố, phát tải, tiêm lỗi, suy giảm, loại bỏ fault, phục hồi và ổn định sau phục hồi. Chỉ nhìn một biểu đồ tổng hợp hoặc một tỷ lệ thành công chung sẽ che khuất việc người dùng đã trải nghiệm điều gì, dữ liệu có bị mất hoặc sai lệch không, và tài nguyên đã tiến gần giới hạn nào.

Bài học này hướng dẫn cách đánh giá kết quả theo từng giai đoạn bằng ba góc nhìn liên kết: kết quả người dùng, trạng thái dữ liệu và mức sử dụng tài nguyên. Trọng tâm là xác định chỉ số và mẫu số phù hợp, phân đoạn timeline, so sánh với baseline, phát hiện tác động tích lũy, đối soát dữ liệu và chứng minh hệ thống đã phục hồi. Một giai đoạn chỉ được đánh giá đầy đủ khi biết request nào được người dùng chấp nhận, dữ liệu nào thực sự được commit hoặc cần đối soát, và tài nguyên nào đã tạo ra giới hạn.

Sau bài học, bạn có thể:

- Chia một lần kiểm thử thành các giai đoạn có mốc bắt đầu/kết thúc rõ ràng.
- Đánh giá trải nghiệm người dùng qua tỷ lệ hoàn tất, latency, lỗi và trạng thái nghiệp vụ.
- Đánh giá dữ liệu qua tính đầy đủ, chính xác, nhất quán, freshness và side effect.
- Đánh giá tài nguyên qua CPU, memory, GC, thread, connection, queue, disk và network.
- Chọn mẫu số và phân đoạn metric để tránh che giấu lỗi trong giai đoạn ngắn.
- So sánh baseline, fault, degradation và recovery bằng cùng định nghĩa chỉ số.
- Phân biệt lỗi của load generator, lỗi môi trường và lỗi của hệ thống được kiểm thử.
- Đối soát giao dịch chưa rõ, dữ liệu trùng, dữ liệu thiếu và event chưa xử lý.
- Đánh giá thời gian phục hồi, backlog drain, SLI/SLO và RTO/RPO.
- Lập báo cáo có thể kiểm tra lại từ metric, log, trace và bằng chứng dữ liệu.

## 1. Ba góc nhìn cần đánh giá trong mỗi giai đoạn

Một bài kiểm thử độ tin cậy không chỉ hỏi hệ thống có trả HTTP 200 hay không. Cần biết người dùng nhận được kết quả gì, dữ liệu cuối cùng ở trạng thái nào và hệ thống đã tiêu thụ tài nguyên ra sao.

### 1.1 Kết quả người dùng

Góc nhìn người dùng trả lời:

- Người dùng có bắt đầu được hành trình không?
- Hành trình có hoàn tất trong thời hạn cam kết không?
- Kết quả có đúng về nghiệp vụ không?
- Nếu chức năng suy giảm, trạng thái có được thông báo trung thực không?
- Request bị từ chối có được phân biệt với request đã được tiếp nhận không?
- Người dùng có phải thử lại hoặc thực hiện thao tác nhiều lần không?

Các chỉ số thường dùng:

| Chỉ số | Ý nghĩa |
|---|---|
| Request/operation rate | Số request hoặc thao tác nghiệp vụ được đưa vào mỗi đơn vị thời gian |
| Business completion rate | Tỷ lệ hành trình hoàn tất đúng theo điều kiện nghiệp vụ |
| Availability | Tỷ lệ request đủ điều kiện được phục vụ theo định nghĩa SLI |
| Latency p50/p95/p99 | Thời gian phản hồi ở các percentile |
| Error rate | Tỷ lệ lỗi theo loại và theo hành trình |
| Timeout rate | Tỷ lệ request hết thời gian chờ |
| Rejection rate | Tỷ lệ request bị từ chối trước khi được chấp nhận |
| Degraded response rate | Tỷ lệ kết quả trả về ở chế độ suy giảm |
| Unknown outcome rate | Tỷ lệ thao tác chưa xác định được kết quả cuối |
| Retry burden | Số lần người dùng hoặc client phải thử lại cho một hành trình |

Một request trả 2xx chưa chắc là thành công nghiệp vụ. Ví dụ, API tạo đơn có thể trả accepted vì đã lưu yêu cầu vào queue, nhưng đơn chưa được xác nhận. SLI cần định nghĩa rõ trạng thái nào được tính là hoàn tất.

### 1.2 Trạng thái dữ liệu

Góc nhìn dữ liệu trả lời:

- Các giao dịch đã xác nhận có tồn tại đầy đủ không?
- Có bản ghi nào bị thiếu, trùng hoặc ghi một phần không?
- Trạng thái giữa database, broker, cache và hệ thống ngoài có khớp không?
- Dữ liệu có đúng thứ tự và đúng version không?
- Kết quả có còn mới trong giới hạn nghiệp vụ không?
- Có thao tác nào timeout nhưng thực tế đã commit không?
- Các message và job được chấp nhận có được xử lý hoặc đối soát không?

Các chỉ số và phép kiểm tra có thể gồm:

- số operation được accepted, committed, rejected, expired và unknown;
- số bản ghi trước/sau fault;
- số business ID duy nhất;
- duplicate count và missing record count;
- số transaction rollback hoặc cần reconciliation;
- checksum, version, sequence và watermark;
- số message pending, processed, retried và dead-letter;
- replication lag và recovery point;
- freshness của cache, index hoặc read model;
- số side effect đã thực hiện ở hệ thống ngoài.

Không chỉ dựa vào log ứng dụng để khẳng định dữ liệu đã commit. Log có thể được ghi trước hoặc sau transaction, có thể bị mất trong sự cố hoặc không phản ánh kết quả của hệ thống ngoài. Cần đối chiếu với nguồn dữ liệu có thẩm quyền.

### 1.3 Tài nguyên hệ thống

Góc nhìn tài nguyên trả lời:

- Hệ thống còn headroom hay đã gần bão hòa?
- Request chậm đang giữ thread, connection hoặc lock trong bao lâu?
- Queue có tăng liên tục không?
- Memory có tăng theo thời gian hoặc không giảm sau fault không?
- Storage và network có tạo nút thắt không?
- Tài nguyên có được giải phóng sau timeout, cancellation và restart không?
- Sau phục hồi, backlog có được drain mà không tạo quá tải lần hai không?

Các nhóm metric:

| Nhóm tài nguyên | Chỉ số cần xem |
|---|---|
| CPU | utilization, run queue, throttling |
| Memory | heap, RSS, memory limit, allocation rate |
| Garbage collection | pause duration, frequency, allocation pressure |
| Thread | active, blocked, waiting, rejected task |
| Connection | pool active/idle/pending, acquisition timeout |
| Queue | depth, oldest age, wait time, drain rate |
| Database | active transaction, lock wait, connection, query/commit latency |
| Storage | capacity, inode, IOPS, throughput, fsync/write latency |
| Network | throughput, packet loss, retransmission, connection reset |
| Broker | consumer lag, partition backlog, disk usage, publish/consume rate |

Utilization cao không tự động có nghĩa hệ thống thất bại. Cần đối chiếu với giới hạn, latency, throughput và khả năng tiếp tục phục vụ. Ngược lại, utilization trung bình thấp có thể che giấu một pool hoặc partition cụ thể đã bão hòa.

## 2. Chia timeline thành các giai đoạn có thể so sánh

Mỗi lần chạy cần có các mốc thời gian rõ ràng. Không nên chia giai đoạn chỉ theo cảm nhận hoặc nhìn biểu đồ rồi chọn đoạn có vẻ thuận tiện.

### 2.1 Các giai đoạn tham khảo

| Giai đoạn | Mục đích | Điều cần xác nhận |
|---|---|---|
| Setup | Chuẩn bị môi trường và dữ liệu | Phiên bản, cấu hình, dataset, fault target và telemetry đúng |
| Warm-up | Làm nóng runtime, connection pool và cache | Tác động khởi tạo giảm trước khi đo |
| Baseline | Đo trạng thái không fault | Workload ổn định và các chỉ số nền được ghi |
| Load ramp | Tăng tải theo profile | Offered load và achieved load theo đúng kế hoạch |
| Fault activation | Bắt đầu fault | Fault thực sự được áp dụng và có marker |
| Fault hold | Duy trì fault cùng workload | Tác động người dùng, dữ liệu và tài nguyên |
| Degradation/containment | Đánh giá cơ chế bảo vệ | Admission control, retry, breaker, fallback và load shedding |
| Fault removal | Gỡ fault | Fault injector xác nhận đã loại bỏ điều kiện lỗi |
| Recovery | Hệ thống phục hồi dưới tải | Queue drain, latency, data reconciliation và resource release |
| Steady after recovery | Đo trạng thái ổn định sau phục hồi | SLI/SLO và tài nguyên trở về ngưỡng chấp nhận |
| Cleanup | Kết thúc thử nghiệm | Không còn fault, tải hoặc dữ liệu thử chưa được xử lý |

Không phải kịch bản nào cũng cần đủ tất cả giai đoạn. Tuy nhiên, baseline, fault window và recovery observation thường cần được phân biệt nếu mục tiêu là đánh giá phục hồi.

### 2.2 Marker cho mỗi giai đoạn

Dùng timestamp hoặc event marker để ghi:

- test run ID;
- stage name;
- stage start/end;
- fault ID và target;
- fault intensity hoặc tỷ lệ request chịu tác động;
- workload profile;
- phiên bản ứng dụng và cấu hình;
- thay đổi routing hoặc concurrency;
- người hoặc automation xác nhận chuyển stage.

Đồng bộ clock giữa load generator, fault injector, ứng dụng, database và observability platform. Nếu các đồng hồ lệch nhau, timeline có thể kết luận sai rằng lỗi xuất hiện trước fault hoặc recovery bắt đầu trước khi fault được gỡ.

Nên ghi marker tập trung trong hệ thống quan sát hoặc test orchestrator. Nếu phải dùng log từng máy, ghi timezone và clock offset để chuẩn hóa khi phân tích.

### 2.3 Xác định khoảng ổn định

Không phải toàn bộ thời gian của một stage đều đại diện cho trạng thái ổn định. Khi chuyển từ baseline sang fault, một khoảng ngắn có thể phản ánh transition. Khi fault vừa được gỡ, queue và retry vẫn còn tồn.

Có thể phân loại:

- **Transition interval:** khoảng chuyển trạng thái, giữ riêng để phân tích.
- **Steady interval:** khoảng đủ ổn định để so sánh metric.
- **Recovery interval:** khoảng backlog và tài nguyên đang trở về bình thường.
- **Terminal interval:** giai đoạn cuối dùng để xác nhận trạng thái đạt hoặc chưa đạt.

Không loại bỏ transition khỏi báo cáo. Nó có thể chứa lỗi ngắn nhưng ảnh hưởng lớn như burst timeout, request bị từ chối hoặc consumer xử lý trùng. Chỉ tách riêng để tránh trộn với steady-state average.

## 3. Thiết kế bảng kết quả theo từng giai đoạn

Một báo cáo tốt cần giữ cùng định nghĩa chỉ số qua các stage. Nếu baseline tính success theo request nhưng fault tính success theo business transaction, hai tỷ lệ không thể so sánh trực tiếp.

### 3.1 Ma trận ba góc nhìn

| Giai đoạn | Người dùng | Dữ liệu | Tài nguyên |
|---|---|---|---|
| Baseline | Completion, latency, error và rejection nền | Record/transaction baseline, checksum, watermark | CPU, memory, pool, queue, storage nền |
| Load ramp | Completion theo mức tải, latency khi tăng tải | Tỷ lệ commit, duplicate và pending | Resource growth, queue, saturation |
| Fault hold | Timeout, degraded response, hành trình bị ảnh hưởng | Commit/rollback/unknown, partial data, event backlog | Pool exhaustion, queue age, CPU, I/O |
| Containment | Request bị shed/reject, fallback và chức năng còn dùng được | Accepted/rejected, dữ liệu không xác định, side effect | Circuit breaker, admission, concurrency và headroom |
| Recovery | Completion phục hồi, latency và thời gian người dùng chờ | Reconciliation, replay, missing/duplicate và consistency | Backlog drain, resource release, replica lag |
| Steady after recovery | SLI/SLO trở lại, hành trình hoàn tất đúng | Invariants, checksum và trạng thái cuối | Resource trở về baseline hoặc mức vận hành mới |

Bảng này nên được cụ thể hóa theo từng hành trình và dependency. Không gộp mọi API thành một nhóm nếu lỗi chỉ ảnh hưởng một chức năng.

### 3.2 Mẫu báo cáo định lượng

| Stage | Offered ops | Completed đúng | Rejected | Timeout | Unknown | p95 latency | Queue oldest age |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 30.000 | 29.970 | 10 | 5 | 0 | 180 ms | 0,4 s |
| Fault hold | 30.000 | 23.400 | 4.500 | 1.700 | 300 | 1.800 ms | 42 s |
| Recovery | 30.000 | 28.900 | 500 | 120 | 40 | 420 ms | 8 s |
| Steady after recovery | 30.000 | 29.960 | 20 | 5 | 0 | 190 ms | 0,6 s |

Các số liệu trên chỉ minh họa cách trình bày. Trong báo cáo thật, cần ghi rõ khoảng thời gian, đơn vị, nguồn dữ liệu và cách định nghĩa “completed đúng”. Không cộng các nhóm nếu chúng chồng lấn; ví dụ timeout có thể là một phần của error và unknown.

### 3.3 Phân đoạn theo hành trình

Nếu một API hỗ trợ nhiều journey, báo cáo riêng:

- đăng nhập;
- tra cứu dữ liệu;
- tạo/cập nhật giao dịch;
- thanh toán;
- xử lý bất đồng bộ;
- báo cáo hoặc chức năng phụ.

Một SLI tổng hợp có thể trông tốt vì phần lớn request là read-only, trong khi một hành trình ghi quan trọng bị lỗi hoàn toàn. Hãy báo cáo cả aggregate và nhóm nghiệp vụ quan trọng.

## 4. Đánh giá kết quả người dùng trong từng giai đoạn

Người dùng quan tâm đến việc hoàn tất đúng và đúng thời hạn. Mã HTTP chỉ là một tín hiệu.

### 4.1 Phân loại outcome

Với mỗi operation, xác định trạng thái cuối:

- **Completed:** nghiệp vụ hoàn tất và có bằng chứng.
- **Accepted/pending:** đã lưu yêu cầu bền vững nhưng chưa hoàn tất.
- **Rejected:** không được tiếp nhận; caller biết cần xử lý lại hoặc thông báo.
- **Failed:** thao tác được xử lý nhưng thất bại theo hợp đồng.
- **Degraded:** có kết quả giới hạn hoặc fallback được công bố rõ.
- **Unknown:** chưa xác định được side effect hoặc commit cuối.
- **Expired/cancelled:** hết hạn hoặc bị hủy theo quy tắc.

Không gộp accepted/pending vào completed. Không coi degraded là success nếu dữ liệu thay thế không đáp ứng điều kiện nghiệp vụ.

### 4.2 Mẫu số phải nhất quán

Ví dụ, success rate có thể được tính theo request được gửi, request được hệ thống nhận, operation đã accepted hoặc giao dịch nghiệp vụ hoàn tất. Mỗi mẫu số trả lời một câu hỏi khác nhau.

Ghi rõ:

- số arrival dự kiến;
- số request load generator thực sự gửi;
- số request server nhận;
- số request được accepted;
- số operation hoàn tất đúng;
- số request bị từ chối;
- số outcome chưa xác định.

Nếu chỉ tính success trên request đã được server nhận, các request bị drop trước ingress hoặc bị load generator bỏ qua sẽ biến mất khỏi mẫu số. Báo cáo cần cho biết phần nào không được quan sát.

### 4.3 Latency và deadline

Đo latency cho từng giai đoạn và từng journey:

- thời gian từ arrival dự kiến đến lúc gửi;
- thời gian client-to-server;
- thời gian xử lý server;
- thời gian queue wait;
- thời gian downstream dependency;
- thời gian end-to-end đến outcome cuối.

Với công việc bất đồng bộ, thời gian API trả accepted không phải thời gian hoàn tất nghiệp vụ. Cần đo từ lúc accepted đến lúc job hoàn tất.

Báo cáo p50/p95/p99 và timeout. Mean có thể che giấu tail latency. Nếu request timeout, không loại nó khỏi phân tích trải nghiệm chỉ vì không có response thành công.

### 4.4 Tác động của fallback và thông báo suy giảm

Khi fault, hệ thống có thể trả fallback hoặc chế độ degraded. Kiểm tra:

- người dùng có biết dữ liệu là tạm thời, thiếu hoặc stale không;
- hành trình có tiếp tục được không;
- chức năng quan trọng có bị khóa đúng không;
- phản hồi có vô tình khẳng định giao dịch thành công không;
- người dùng có thể tra cứu trạng thái sau đó không;
- hành động tiếp theo có thể gây side effect trùng không.

Ví dụ, recommendation có thể tạm thời không khả dụng mà không chặn checkout. Ngược lại, thanh toán chưa được xác minh không thể được hiển thị như đã thành công.

## 5. Đánh giá dữ liệu trong từng giai đoạn

Dữ liệu cần được đối chiếu xuyên suốt vòng đời test. Chỉ kiểm tra một lần sau cùng có thể bỏ lỡ thời điểm dữ liệu sai hoặc bị ghi đè.

### 5.1 Tạo baseline dữ liệu

Trước fault, ghi lại:

- tập ID nghiệp vụ hoặc dải ID test;
- số bản ghi theo trạng thái;
- checksum hoặc hash theo tập dữ liệu;
- version/sequence/watermark;
- số message pending và processed;
- trạng thái outbox/inbox;
- replication position;
- các invariant nghiệp vụ;
- external transaction reference nếu có.

Dùng dữ liệu test có thể nhận diện và không trộn với dữ liệu ngoài phạm vi. Lưu baseline ở nơi không bị fault target ảnh hưởng.

### 5.2 Theo dõi commit, rollback và unknown

Trong fault window, phân loại operation theo bằng chứng:

| Trạng thái dữ liệu | Cách xác minh |
|---|---|
| Commit confirmed | Transaction ID hoặc record có trạng thái cuối được xác nhận |
| Rolled back | Không có thay đổi nghiệp vụ và transaction được xác nhận rollback |
| Accepted but pending | Durable record/outbox/job tồn tại, chưa có kết quả cuối |
| Unknown | Caller mất response hoặc không xác định side effect |
| Partial | Một phần dữ liệu/side effect đã xảy ra nhưng toàn bộ hành trình chưa hoàn tất |
| Duplicate | Nhiều record hoặc side effect cùng một operation key |
| Missing | Operation đã được xác nhận nhưng không tìm thấy dữ liệu tương ứng |

Không suy ra rollback chỉ vì client nhận timeout. Với thao tác ghi, timeout có thể xảy ra sau khi database hoặc nhà cung cấp đã commit.

### 5.3 Kiểm tra tính đầy đủ

Đối chiếu số operation đã accepted với số trạng thái cuối:

\[
N_{\text{accepted}} =
N_{\text{completed}} +
N_{\text{failed-final}} +
N_{\text{cancelled}} +
N_{\text{pending}} +
N_{\text{unknown}}
\]

Phương trình này chỉ dùng khi các nhóm loại trừ lẫn nhau và cùng một phạm vi operation. Nếu có trạng thái khác, bổ sung rõ. Mục tiêu là mọi operation đã accepted đều được giải thích, không biến mất khỏi báo cáo.

Với dữ liệu quan hệ, kiểm tra:

- số lượng record;
- primary/foreign key;
- unique constraint;
- tổng hợp số lượng hoặc tiền;
- quan hệ cha/con;
- trạng thái giữa bảng;
- outbox và business record;
- record mồ côi.

### 5.4 Kiểm tra tính nhất quán và freshness

Nếu có nhiều replica, cache hoặc read model, kiểm tra version và watermark. Dữ liệu có thể nhất quán cuối cùng nhưng chưa nhất quán ngay sau fault. Cần biết thời gian chấp nhận được để đồng bộ và trạng thái nào được phép phục vụ trong thời gian đó.

Kiểm tra:

- sequence không lùi nếu yêu cầu monotonic;
- cache không ghi đè version mới bằng dữ liệu cũ;
- search index đã theo kịp watermark;
- event replay không bỏ qua partition;
- object version và checksum khớp metadata;
- replica lag trở về giới hạn.

Nếu nghiệp vụ cho phép stale read, báo cáo cần nêu rõ độ cũ tối đa và hành trình nào bị ảnh hưởng.

### 5.5 Đối soát external side effect

Với thanh toán, gửi email, giao hàng hoặc API đối tác, dữ liệu nội bộ không đủ để xác minh kết quả. Dùng external transaction ID, idempotency key, webhook hoặc báo cáo đối tác để xác định side effect.

Tách các trạng thái đã thu tiền, chưa thu tiền và chưa rõ. Không gửi lại thao tác chưa rõ chỉ để giảm số lượng unknown. Reconciliation cần có audit, idempotency và bằng chứng nguồn.

## 6. Đánh giá tài nguyên trong từng giai đoạn

Metric tài nguyên cần được đọc cùng kết quả người dùng và dữ liệu. Ví dụ, CPU 95% có thể là tải hợp lệ nếu throughput đạt và latency nằm trong SLO; CPU 40% vẫn có thể có sự cố nếu connection pool đã hết hoặc một queue bị kẹt.

### 6.1 CPU và throttling

Theo dõi utilization, run queue, throttling và CPU theo process/container. Phân biệt:

- CPU bận do xử lý workload hữu ích;
- CPU tăng do retry hoặc vòng lặp;
- CPU thấp vì thread đang chờ I/O;
- CPU bị giới hạn bởi quota hoặc cgroup;
- một node bão hòa trong khi trung bình cluster còn thấp.

So sánh CPU với throughput và latency. Nếu CPU tăng nhưng completed throughput không tăng, có thể đã đến điểm bão hòa hoặc có công việc lặp không hiệu quả.

### 6.2 Memory và garbage collection

Theo dõi heap, RSS, memory limit, allocation rate, GC frequency và pause. Trong soak hoặc fault test, chú ý:

- heap tăng đều theo thời gian;
- queue giữ object không giải phóng;
- memory không giảm sau khi backlog drain;
- GC pause kéo dài;
- OOM hoặc container restart;
- direct buffer hoặc native memory tăng.

Ghi cả memory trước, trong và sau fault. Một hệ thống có thể không OOM trong fault hold nhưng memory tiếp tục tăng và chỉ thất bại sau khi fault đã kết thúc.

### 6.3 Thread, connection và lock

Theo dõi active/blocked/waiting thread, pool utilization, pending acquisition, timeout và lock wait. Nếu dependency chậm, caller có thể giữ thread và connection lâu hơn bình thường.

Đánh giá:

- pool có chạm max không;
- thời gian chờ lấy connection;
- thread bị block trên I/O hoặc lock;
- timeout có giải phóng permit/connection không;
- transaction có giữ lock sau khi client timeout không;
- pool có trở về mức bình thường sau recovery không.

### 6.4 Queue và backlog

Theo dõi depth, oldest age, arrival rate, completion rate, retry rate và estimated drain time. Một queue có thể tăng trong fault nhưng vẫn nằm trong capacity. Cần xác định liệu hệ thống có thể drain backlog khi vẫn tiếp nhận traffic mới.

Nếu service rate sau fault không lớn hơn arrival rate, backlog sẽ không giảm. Báo cáo cần nêu rõ năng lực drain và thời gian phục hồi.

### 6.5 Storage và network

Theo dõi disk capacity, inode, IOPS, throughput, fsync latency, queue depth, packet loss, retransmission và network saturation. Fault có thể làm log/WAL tăng, retry tạo thêm network traffic hoặc cache rebuild tạo I/O burst sau phục hồi.

Kiểm tra tài nguyên ở cả target và dependency. Nếu chỉ nhìn ứng dụng, có thể bỏ lỡ storage hoặc network đang là nút thắt.

## 7. So sánh baseline, fault và recovery

So sánh chỉ có ý nghĩa khi cùng định nghĩa, cùng đơn vị và workload tương đương.

### 7.1 Baseline là mốc đối chiếu

Baseline cần ghi:

- workload profile và achieved rate;
- latency percentile;
- error và business completion;
- data invariants;
- resource utilization;
- queue depth/age;
- trạng thái dependency;
- phiên bản và cấu hình.

Nếu baseline không ổn định, kết quả fault khó diễn giải. Có thể cần chạy lại hoặc đánh dấu test không hợp lệ.

### 7.2 Đo mức suy giảm

Một số cách so sánh:

- latency tăng bao nhiêu lần so với baseline;
- completion rate giảm bao nhiêu điểm phần trăm;
- timeout/rejection tăng bao nhiêu;
- queue oldest age tăng bao nhiêu;
- pool hoặc memory đạt bao nhiêu phần trăm giới hạn;
- số unknown/partial/duplicate tăng bao nhiêu.

Không chỉ báo phần trăm tương đối. Nếu baseline error rate gần 0, mức tăng tương đối có thể rất lớn nhưng số lượng nhỏ; báo cả tỷ lệ và count.

### 7.3 Đo mức phục hồi

Sau fault, xem:

- thời điểm error rate trở về ngưỡng;
- thời điểm p95/p99 đạt mục tiêu;
- thời điểm business completion trở lại;
- thời điểm queue age và backlog trở về giới hạn;
- thời điểm resource pool được giải phóng;
- thời điểm dữ liệu được đối soát;
- thời điểm replica và read model theo kịp.

Có thể hệ thống phục hồi kỹ thuật trước khi phục hồi nghiệp vụ. Ví dụ, API trả response bình thường nhưng reconciliation backlog vẫn còn. Báo cáo cần tách hai thời điểm.

### 7.4 Không dùng average để che giai đoạn lỗi ngắn

Một lần chạy 60 phút có 2 phút lỗi nghiêm trọng có thể vẫn có average latency tốt. Hãy báo theo stage và cửa sổ thời gian ngắn đủ để nhìn thấy fault. Dùng histogram hoặc time series có resolution phù hợp, không chỉ một summary cuối.

## 8. Phân biệt lỗi hệ thống và lỗi công cụ thử nghiệm

Load generator, fault injector và telemetry đều có thể gặp lỗi. Nếu không kiểm tra chúng, báo cáo có thể kết luận sai.

### 8.1 Load generator

Xác minh:

- offered rate và achieved rate;
- dropped/skipped arrivals;
- CPU, memory, GC và network;
- scheduler lag;
- open socket và connection;
- timeout ở client;
- response processing overhead.

Nếu generator không phát đủ tải, không được kết luận target đã chịu được tải mục tiêu.

### 8.2 Fault injector

Xác minh:

- fault đã được áp dụng đúng target;
- thời điểm start/end;
- intensity hoặc tỷ lệ request chịu tác động;
- không ảnh hưởng ngoài phạm vi;
- cleanup hoàn tất;
- trạng thái dependency sau gỡ fault.

Nếu fault không xảy ra hoặc bị gỡ sớm, lần chạy không thể dùng để chứng minh khả năng chịu lỗi dự kiến.

### 8.3 Telemetry và đồng hồ

Kiểm tra:

- metric scrape không bị mất;
- log có đủ timestamp và correlation ID;
- trace sampling không bỏ toàn bộ request lỗi;
- dashboard dùng cùng timezone;
- clock offset giữa generator, target và dependency;
- label không bị cardinality explosion;
- dữ liệu metric không bị aggregate quá thô.

Thiếu telemetry trong đúng fault window có thể làm kết quả inconclusive. Không điền giá trị 0 cho khoảng dữ liệu bị mất.

## 9. Đánh giá theo SLI/SLO và error budget

SLI cần mô tả kết quả quan trọng với người dùng hoặc nghiệp vụ. Không phải metric nào cũng là SLI. CPU và queue depth thường là tín hiệu chẩn đoán; business completion hoặc latency đúng định nghĩa mới có thể là SLI trực tiếp.

### 9.1 Xây dựng SLI cho hành trình

Ví dụ:

| Hành trình | SLI có thể dùng | Cách tính cần làm rõ |
|---|---|---|
| Đăng nhập | Tỷ lệ đăng nhập hợp lệ trong thời gian mục tiêu | Loại trừ request credential sai theo định nghĩa |
| Tra cứu tài khoản | Tỷ lệ trả dữ liệu đúng và đủ | Không tính response stale ngoài giới hạn là success |
| Tạo đơn | Tỷ lệ đơn được tạo đúng một lần và xác nhận đúng | Đối chiếu operation ID và transaction |
| Thanh toán | Tỷ lệ giao dịch có kết quả cuối được xác minh | Unknown không được tính là success |
| Xử lý event | Tỷ lệ event được xử lý trong deadline | Tính từ accepted đến business completion |
| Báo cáo nền | Tỷ lệ job hoàn tất trong cửa sổ thời gian | Tách expired, failed và pending |

### 9.2 SLO theo stage

SLO thường được định nghĩa cho một khoảng thời gian vận hành, nhưng trong fault test có thể đặt tiêu chí stage-specific để đánh giá phản ứng. Ví dụ:

- baseline: latency và completion đạt mục tiêu bình thường;
- fault hold: chức năng critical vẫn đạt mức tối thiểu, chức năng phụ được degraded rõ;
- containment: queue và resource không vượt giới hạn;
- recovery: backlog drain và SLI trở lại trong RTO;
- after recovery: không còn dữ liệu sai hoặc operation unknown chưa được giải thích.

Đây là tiêu chí của test scenario, cần được phân biệt với SLO production đã công bố.

### 9.3 Error budget

Nếu fault test được dùng để đánh giá error budget, xác định rõ cửa sổ đo và loại request đủ điều kiện. Một test ngắn có thể không đủ mẫu để suy luận SLO dài hạn, nhưng vẫn có thể chứng minh một failure mode hoặc recovery objective cụ thể.

Không suy rộng một lần chạy nhỏ thành kết luận availability cả tháng. Ghi rõ phạm vi và giới hạn thống kê.

## 10. Đánh giá RTO và RPO từ kết quả từng giai đoạn

RTO và RPO cần gắn với dữ liệu và hành trình, không chỉ với thời điểm process khởi động.

### 10.1 RTO

Đo các mốc:

- fault bắt đầu;
- phát hiện và cảnh báo;
- cơ chế containment được kích hoạt;
- dependency hoặc thành phần phục hồi;
- service readiness;
- business journey thành công trở lại;
- SLI đạt ngưỡng ổn định;
- backlog và reconciliation hoàn tất.

RTO có thể được tính từ thời điểm gián đoạn bắt đầu đến thời điểm dịch vụ đáp ứng tiêu chí phục hồi đã thống nhất. Nếu tiêu chí là hành trình nghiệp vụ, không dừng đồng hồ ở health check.

### 10.2 RPO

Xác định:

- transaction cuối cùng được xác nhận trước sự cố;
- recovery point được chọn;
- transaction cuối cùng còn tồn tại sau phục hồi;
- event offset/watermark;
- object version/checksum;
- operation chưa rõ hoặc phải replay;
- dữ liệu bị mất hoặc cần tái tạo.

Nếu không có mất dữ liệu, cần có bằng chứng đối soát chứ không chỉ ghi RPO = 0. Nếu RPO khác nhau giữa database và broker, báo từng nguồn.

### 10.3 Bảng RTO/RPO theo stage

| Stage | Mốc dữ liệu | Mốc dịch vụ | Câu hỏi |
|---|---|---|---|
| Baseline | Watermark và transaction cuối | SLI ổn định | Điểm xuất phát là gì? |
| Fault | Commit/offset cuối được xác nhận | Gián đoạn bắt đầu | Dữ liệu nào bị ảnh hưởng? |
| Recovery | Recovery point và replay | Service ready | Dữ liệu đã được phục hồi đến đâu? |
| Business restored | Reconciliation hoàn tất | Journey đạt SLO | Có thể tiếp tục phục vụ đúng không? |

## 11. Quy trình phân tích kết quả

Một trình tự nhất quán giúp người đánh giá tái dựng sự kiện và tránh kết luận từ một biểu đồ đơn lẻ.

1. Xác minh test run ID, phiên bản, cấu hình và dataset.
2. Kiểm tra load generator đạt offered/achieved load theo mục tiêu.
3. Kiểm tra fault injector tạo đúng fault và marker.
4. Chia timeline thành các stage và transition interval.
5. Tính outcome người dùng theo cùng định nghĩa và mẫu số.
6. Đối chiếu transaction, message, event và external side effect.
7. Kiểm tra resource utilization và saturation ở từng stage.
8. So sánh fault với baseline và recovery với baseline.
9. Xác định thời điểm containment và business restoration.
10. Đo RTO/RPO và kiểm tra reconciliation.
11. Phân loại kết quả PASS, FAIL, INVALID hoặc INCONCLUSIVE.
12. Ghi giới hạn, bằng chứng và hành động tiếp theo.

### 11.1 Phân loại kết quả

- **PASS:** workload và fault hợp lệ; tiêu chí người dùng, dữ liệu và tài nguyên đạt; phục hồi có bằng chứng.
- **FAIL:** test hợp lệ nhưng một hoặc nhiều tiêu chí bị vi phạm.
- **INVALID:** load generator không đạt tải, fault không được áp dụng, hoặc môi trường thử nghiệm bị sai lệch khiến kết quả không thể dùng.
- **INCONCLUSIVE:** có dấu hiệu tác động nhưng thiếu dữ liệu hoặc đối soát để kết luận.

Một lần chạy có thể đạt mục tiêu người dùng nhưng thất bại về dữ liệu. Ví dụ, API vẫn phản hồi nhanh nhưng tạo đơn trùng. Kết quả tổng thể không nên được đánh dấu PASS chỉ vì latency tốt.

## 12. Ví dụ tổng hợp: dependency timeout trong hành trình đặt hàng

Giả sử hệ thống nhận yêu cầu đặt hàng, kiểm tra inventory và gọi payment provider. Test giữ workload ổn định, sau đó làm payment provider timeout trong một khoảng thời gian.

### 12.1 Baseline

Ghi:

- số order operation được gửi và accepted;
- số đơn hoàn tất;
- tỷ lệ thanh toán được xác minh;
- p95/p99 của hành trình;
- số transaction UNKNOWN;
- database connection, thread và queue;
- payment dependency latency;
- broker/outbox backlog.

Xác minh dữ liệu baseline và business invariant trước khi fault.

### 12.2 Fault hold

Trong khi workload tiếp tục:

- đo timeout và retry theo operation;
- phân loại đơn completed, rejected, pending và unknown;
- xác minh API không báo thanh toán thành công khi chưa xác minh;
- kiểm tra idempotency key và external transaction reference;
- theo dõi connection pool, thread, queue và circuit breaker;
- kiểm tra các hành trình không phụ thuộc payment vẫn phục vụ.

Không gộp request bị từ chối trước acceptance với giao dịch đã accepted nhưng chưa có kết quả.

### 12.3 Recovery

Sau khi gỡ fault:

- xác minh provider thực sự phục hồi;
- tiếp tục workload trong recovery window;
- đối soát các payment operation UNKNOWN;
- resume retry theo budget và rate limit;
- theo dõi outbox, queue và reconciliation backlog;
- kiểm tra đơn không bị tạo hoặc thanh toán trùng;
- đo thời điểm p95, completion rate và queue age trở lại mục tiêu.

### 12.4 Báo cáo ba góc nhìn

| Giai đoạn | Người dùng | Dữ liệu | Tài nguyên |
|---|---|---|---|
| Baseline | Đơn hoàn tất đúng, latency nền | Order/payment record khớp | Pool và queue ổn định |
| Fault hold | Thanh toán pending/unknown được thông báo đúng | External transaction chưa rõ được ghi nhận | Retry, pool và queue trong giới hạn |
| Recovery | Trạng thái đơn được cập nhật sau đối soát | Không mất/trùng payment hoặc order | Backlog drain, pool được giải phóng |
| After recovery | Hành trình đạt SLO | Invariant và reconciliation hoàn tất | Resource trở về mức ổn định |

Tiêu chí đạt cần bao gồm cả kết quả cuối cùng, không chỉ phản hồi trong fault window.

## 13. Mẫu cấu trúc báo cáo

Có thể dùng cấu trúc sau để báo cáo một lần chạy:

### 13.1 Thông tin lần chạy

- Test run ID:
- Mục tiêu và giả thuyết:
- Phiên bản ứng dụng/config:
- Dataset và workload:
- Offered/achieved load:
- Fault target, intensity và duration:
- Môi trường:
- Thời điểm bắt đầu/kết thúc:

### 13.2 Bảng stage

| Stage | Thời gian | Người dùng | Dữ liệu | Tài nguyên | Gate |
|---|---|---|---|---|---|
| Baseline | | | | | |
| Fault activation | | | | | |
| Fault hold | | | | | |
| Containment | | | | | |
| Recovery | | | | | |
| After recovery | | | | | |

Mỗi ô cần có giá trị, đơn vị, nguồn metric và link hoặc ID bằng chứng. Nếu không có dữ liệu, ghi “không đo được” hoặc “không áp dụng”, không ghi 0.

### 13.3 Kết luận và hành động

- Kết quả tổng thể: PASS / FAIL / INVALID / INCONCLUSIVE.
- SLI/SLO đạt và không đạt:
- Người dùng/hành trình bị ảnh hưởng:
- Dữ liệu cần đối soát:
- Tài nguyên chạm ngưỡng:
- RTO/RPO thực tế:
- Nguyên nhân đã xác minh:
- Giới hạn bằng chứng:
- Hành động khắc phục và chủ sở hữu:
- Điều kiện cần chạy lại:

## 14. Sai lầm thường gặp

- **Chỉ báo một success rate tổng:** lỗi ngắn trong fault window bị che khuất. Phân đoạn theo stage và journey.
- **Dùng HTTP 2xx làm business success:** request có thể chỉ được accepted hoặc trả fallback. Định nghĩa outcome nghiệp vụ.
- **Không ghi mẫu số:** tỷ lệ giữa request gửi, nhận và accepted bị trộn. Ghi từng population.
- **Coi timeout là rollback:** transaction có thể đã commit. Đối soát theo operation ID.
- **Chỉ kiểm tra dữ liệu ở cuối:** không biết dữ liệu sai xuất hiện ở giai đoạn nào. Ghi checkpoint và watermark theo stage.
- **Chỉ theo dõi CPU/memory:** pool, queue, lock hoặc storage có thể bão hòa trước. Quan sát mọi tài nguyên liên quan.
- **Dùng average latency:** che giấu tail latency và timeout. Báo percentile và count.
- **Bỏ qua queue age:** queue depth có thể thấp nhưng một partition bị kẹt. Theo dõi oldest age và lag theo nhóm.
- **Không phân biệt degraded với completed:** fallback có thể không đáp ứng nghiệp vụ. Báo riêng degraded outcome.
- **Gộp recovery với steady-state:** backlog vẫn tồn dù request mới đã tốt. Đo đến khi dữ liệu và tài nguyên ổn định.
- **Bỏ qua generator/fault injector:** tải không đủ hoặc fault không xảy ra. Xác minh công cụ trước khi đánh giá target.
- **Điền 0 cho telemetry bị mất:** tạo kết luận sai về lỗi hoặc tài nguyên. Đánh dấu khoảng trống dữ liệu.
- **Kết luận RPO bằng 0 mà không đối soát:** thiếu bằng chứng về transaction cuối cùng được phục hồi. Dùng watermark và business ID.
- **Đánh dấu PASS khi một góc nhìn thất bại:** latency tốt không bù được dữ liệu sai. Tiêu chí phải bao gồm người dùng, dữ liệu và tài nguyên.

## 15. Checklist hoàn tất

Trước khi kết luận kết quả kiểm thử theo từng giai đoạn, hãy xác nhận:

- [ ] Test run ID, phiên bản, cấu hình, dataset và workload được ghi.
- [ ] Các stage có marker và timestamp đồng bộ.
- [ ] Baseline ổn định và đủ dữ liệu so sánh.
- [ ] Fault start/end được xác minh độc lập.
- [ ] Offered load, achieved load và dropped arrival được phân biệt.
- [ ] Kết quả người dùng được phân loại completed, accepted, rejected, failed, degraded và unknown.
- [ ] Latency p50/p95/p99, timeout và business completion được đo theo journey.
- [ ] Mẫu số và denominator của từng SLI được ghi rõ.
- [ ] Transaction, message, event và side effect được đối soát.
- [ ] Có kiểm tra missing, duplicate, partial, stale và unknown data.
- [ ] CPU, memory, GC, thread, connection, queue, storage và network được quan sát.
- [ ] Queue depth, oldest age và drain time được đo trong recovery.
- [ ] Công cụ phát tải và fault injector không làm sai lệch kết quả.
- [ ] Recovery được xác nhận ở cả service, data và business level.
- [ ] RTO/RPO được tính từ các mốc có bằng chứng.
- [ ] Báo cáo phân loại PASS/FAIL/INVALID/INCONCLUSIVE và nêu giới hạn.
- [ ] Có hành động khắc phục, chủ sở hữu và điều kiện chạy lại.

## Kết luận

Đánh giá kết quả theo từng giai đoạn cần kết hợp ba góc nhìn: người dùng có hoàn tất hành trình đúng hạn không, dữ liệu có đầy đủ và nhất quán không, và tài nguyên có còn trong giới hạn vận hành không. Phân đoạn baseline, fault, containment và recovery với marker rõ ràng giúp so sánh cùng định nghĩa và phát hiện tác động ngắn hoặc tích lũy. Khi kết hợp SLI/SLO, đối soát dữ liệu, resource telemetry và mốc RTO/RPO, báo cáo có thể chứng minh hệ thống đã suy giảm và phục hồi như thế nào, thay vì chỉ đưa ra một tỷ lệ thành công tổng hợp.

