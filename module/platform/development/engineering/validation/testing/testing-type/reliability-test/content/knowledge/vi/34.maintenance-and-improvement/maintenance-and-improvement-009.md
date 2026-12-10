# Theo dõi xu hướng độ tin cậy qua các phiên bản

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), một phiên bản có thể vượt qua toàn bộ bài test hiện tại nhưng vẫn làm hệ thống kém ổn định hơn so với các phiên bản trước. Ví dụ, p99 latency chỉ tăng nhẹ qua từng lần phát hành; tỷ lệ timeout vẫn nằm dưới ngưỡng cảnh báo nhưng tăng đều; thời gian drain backlog dài hơn; memory sau mỗi đợt fault không trở về mức ban đầu; hoặc số giao dịch cần reconciliation tăng dần. Nếu chỉ xem kết quả của một lần chạy hoặc một release, các thay đổi nhỏ này dễ bị bỏ qua.

Bài học này hướng dẫn cách theo dõi xu hướng độ tin cậy qua nhiều phiên bản phần mềm. Trọng tâm là xây dựng baseline có thể so sánh, giữ nhất quán định nghĩa SLI/SLO và workload, phân tích latency/error/throughput cùng dữ liệu và tài nguyên, nhận diện regression hoặc cải thiện, liên kết thay đổi với release, rồi thiết lập release gate dựa trên bằng chứng. Mục tiêu là biết độ tin cậy đang cải thiện, ổn định hay suy giảm theo thời gian và xác định được thay đổi nào cần điều tra.

Sau bài học, bạn có thể:

- Xây dựng chuỗi dữ liệu reliability theo release, build và cấu hình.
- Chọn SLI/SLO phản ánh hành trình người dùng và kết quả nghiệp vụ.
- So sánh các phiên bản bằng workload, môi trường, dataset và fault profile tương đương.
- Theo dõi xu hướng latency percentile, availability, error rate, throughput và recovery time.
- Phát hiện thay đổi nhỏ nhưng tích lũy qua nhiều phiên bản.
- Chuẩn hóa dữ liệu khi traffic, quy mô hoặc môi trường thay đổi.
- Phân biệt regression thực với nhiễu đo lường và sai lệch của công cụ.
- Liên kết thay đổi reliability với code, schema, config, dependency và hạ tầng.
- Theo dõi tính toàn vẹn dữ liệu, backlog, tài nguyên và RTO/RPO qua release.
- Thiết kế trend dashboard, review định kỳ và release gate có thể giải thích.

## 1. Vì sao cần theo dõi xu hướng qua nhiều phiên bản?

Một lần kiểm thử thường trả lời câu hỏi: phiên bản hiện tại có đạt tiêu chí trong kịch bản này không? Theo dõi xu hướng trả lời câu hỏi khác: hệ thống đang thay đổi như thế nào qua thời gian, và mỗi release đóng góp ra sao vào độ tin cậy tổng thể?

Một phiên bản có thể đạt SLO nhưng vẫn là regression so với baseline. Ví dụ:

- p99 latency tăng từ 450 ms lên 620 ms, vẫn dưới ngưỡng 800 ms.
- Tỷ lệ timeout tăng từ 0,05% lên 0,18%, vẫn dưới error budget của test.
- Recovery time sau dependency outage tăng từ 40 giây lên 75 giây.
- Queue oldest age tăng qua mỗi release dù queue depth sau test cuối cùng vẫn giảm.
- Memory sau recovery cao hơn baseline 8% ở mỗi lần chạy.
- Tỷ lệ giao dịch UNKNOWN tăng, dù API success rate không đổi.
- Số message vào DLQ tăng nhẹ qua từng phiên bản.
- Replication lag hoặc thời gian rebuild index ngày càng dài.

Nếu chỉ dùng một ngưỡng pass/fail, những dấu hiệu này có thể không kích hoạt cảnh báo cho đến khi đã tích lũy thành vấn đề lớn. Trend analysis giúp phát hiện sự thay đổi sớm, trước khi SLO bị vi phạm.

### 1.1 Ba câu hỏi trong một lần so sánh

Mỗi lần đánh giá release nên trả lời:

1. **Trạng thái hiện tại:** phiên bản này có đáp ứng SLI/SLO và recovery objective không?
2. **Thay đổi so với trước:** các chỉ số đã cải thiện, ổn định hay suy giảm so với phiên bản gần nhất và baseline dài hạn?
3. **Nguyên nhân và tác động:** thay đổi nào trong code, schema, config, dependency hoặc hạ tầng có thể giải thích xu hướng, và người dùng/dữ liệu bị ảnh hưởng thế nào?

Không kết luận một release tốt hơn chỉ vì một metric cải thiện. Ví dụ throughput tăng nhưng duplicate side effect cũng tăng thì độ tin cậy tổng thể không tốt hơn.

### 1.2 Đánh giá nhiều chiều

Độ tin cậy không phải một con số duy nhất. Nên theo dõi ít nhất bốn nhóm:

- **User outcome:** availability, business completion, latency, error, degraded/unknown outcome.
- **Data correctness:** missing/duplicate/partial record, consistency, freshness, reconciliation.
- **Resource health:** CPU, memory, GC, thread, connection, queue, storage và network.
- **Resilience and recovery:** fault containment, failover, backlog drain, RTO/RPO và thời gian trở lại SLO.

Các nhóm này có thể có xu hướng khác nhau. Một release có thể cải thiện latency nhờ cache nhưng làm dữ liệu stale lâu hơn; hoặc giảm error rate bằng cách retry nhiều hơn, khiến queue và downstream load tăng. Cần đọc chúng cùng nhau.

## 2. Xây dựng baseline có thể so sánh

Trend analysis chỉ đáng tin khi dữ liệu giữa các lần chạy có thể so sánh. Nếu workload, môi trường, dataset hoặc cấu hình thay đổi đáng kể, chênh lệch metric có thể không đến từ phiên bản phần mềm.

### 2.1 Baseline theo release

Mỗi release nên có một hoặc nhiều lần chạy chuẩn:

- workload đại diện;
- steady-state load;
- fault scenario đã chọn;
- recovery observation;
- dataset hoặc quy tắc sinh dữ liệu;
- môi trường và tài nguyên;
- phiên bản ứng dụng, runtime và dependency;
- cấu hình timeout/retry/concurrency;
- phiên bản schema và migration;
- công cụ load generator/fault injector;
- cách tính metric và cửa sổ đo.

Ghi rõ run ID và release ID. Không chỉ ghi tên branch hoặc tag có thể thay đổi; ưu tiên commit SHA, artifact digest và build identifier bất biến.

### 2.2 Baseline ngắn hạn và dài hạn

Có thể duy trì hai loại baseline:

- **Baseline gần nhất:** dùng để phát hiện thay đổi từ release ngay trước đó.
- **Baseline chuẩn dài hạn:** đại diện cho một phiên bản hoặc giai đoạn đã được xác nhận ổn định.

Baseline gần nhất giúp phát hiện regression mới. Baseline dài hạn tránh việc các thay đổi nhỏ liên tiếp làm chuẩn so sánh trôi dần theo hướng xấu.

Ví dụ, nếu p99 tăng 20 ms ở mỗi release, so với release liền trước có thể luôn nằm trong ngưỡng chấp nhận. Nhưng sau 15 release, p99 đã tăng 300 ms. So sánh thêm với baseline dài hạn sẽ cho thấy mức suy giảm tích lũy.

### 2.3 Không thay đổi định nghĩa SLI âm thầm

Nếu cách tính SLI thay đổi giữa các phiên bản, chuỗi trend có thể không còn cùng ý nghĩa. Ví dụ:

- trước đây tính success theo HTTP 2xx;
- sau đó chuyển sang business completion;
- hoặc loại timeout khỏi denominator;
- hoặc thay đổi cửa sổ latency từ 1 phút sang 5 phút.

Khi thay định nghĩa, cần version hóa SLI, ghi thời điểm thay đổi và nếu có thể tính lại dữ liệu lịch sử theo định nghĩa mới. Không nối trực tiếp hai chuỗi không tương thích.

### 2.4 Hồ sơ run chuẩn

Một hồ sơ chuẩn có thể gồm:

| Nhóm | Trường cần lưu |
|---|---|
| Release | release ID, commit SHA, artifact digest, build time |
| Runtime | Java/runtime version, framework, library versions |
| Schema | migration version, schema fingerprint |
| Config | config hash, feature flags, timeout/retry/concurrency |
| Environment | cluster/region, instance size, node count, storage class |
| Workload | model, arrival rate, concurrency, mix, payload distribution |
| Data | dataset ID, size, cardinality, seed, baseline checksum |
| Fault | type, target, intensity, duration, fault ID |
| Tooling | load generator version, injector version, test script revision |
| Metrics | SLI definition version, sampling interval, histogram config |

Không cần lưu secret hoặc payload nhạy cảm. Có thể lưu hash hoặc reference tới cấu hình đã được quản lý an toàn.

## 3. Chọn chỉ số theo dõi xu hướng

Chỉ số cần liên hệ trực tiếp với hành trình người dùng hoặc khả năng phục hồi. CPU và queue depth là tín hiệu quan trọng, nhưng không thay thế kết quả nghiệp vụ.

### 3.1 User-facing SLI

| Chỉ số | Cách theo dõi qua release | Câu hỏi |
|---|---|---|
| Availability | Tỷ lệ request đủ điều kiện được phục vụ | Có nhiều thời điểm không thể sử dụng hơn không? |
| Business completion | Tỷ lệ hành trình hoàn tất đúng | Người dùng có nhận kết quả đúng không? |
| p50/p95/p99 latency | Phân bố theo journey và stage | Tail latency có xấu dần không? |
| Error/timeout rate | Theo loại lỗi và dependency | Lỗi nào tăng qua release? |
| Rejection rate | Theo admission policy và capacity | Hệ thống từ chối nhiều hơn hay đúng lúc hơn? |
| Degraded outcome | Tỷ lệ fallback/degraded response | Chế độ suy giảm có xuất hiện thường xuyên hơn? |
| Unknown outcome | Giao dịch chưa xác định kết quả | Reconciliation burden có tăng không? |

Không gộp mọi endpoint thành một SLI tổng nếu hành trình có mức quan trọng khác nhau. Theo dõi riêng các journey như đăng nhập, tra cứu, tạo giao dịch, thanh toán và xử lý event.

### 3.2 Resilience SLI

Theo dõi thêm:

- thời gian phát hiện fault;
- thời gian kích hoạt containment;
- tỷ lệ request còn phục vụ trong fault;
- thời gian failover;
- thời gian dependency recovery;
- thời gian backlog drain;
- thời gian SLI trở lại mục tiêu;
- tỷ lệ retry và circuit breaker open;
- số lần worker restart hoặc task redelivery;
- số operation cần reconciliation.

Một release có thể có availability bình thường tốt hơn nhưng recovery chậm hơn. Trend resilience cần thể hiện cả thời gian fault đang diễn ra và khoảng phục hồi sau khi fault được gỡ.

### 3.3 Data correctness SLI

Các chỉ số dữ liệu nên gồm:

- missing record count;
- duplicate business operation count;
- partial transaction count;
- unknown outcome count;
- reconciliation mismatch;
- checksum mismatch;
- replication lag;
- event processing lag;
- stale read age;
- DLQ count và oldest age;
- tỷ lệ accepted operation có trạng thái cuối.

Nếu một chỉ số luôn bằng 0, vẫn cần ghi cách kiểm tra và phạm vi quan sát. “Không phát hiện” không có nghĩa “không thể xảy ra” nếu chỉ kiểm tra một tập dữ liệu nhỏ.

### 3.4 Resource and saturation indicators

Theo dõi:

- CPU utilization và throttling;
- heap/RSS và memory after recovery;
- GC pause p95/p99;
- thread pool active/queued/rejected;
- connection pool active/pending/timeout;
- queue depth, oldest age và drain rate;
- database lock wait và active transaction;
- storage capacity, IOPS, fsync latency;
- network throughput, retransmission và packet loss.

Metric tài nguyên giúp giải thích tại sao SLI thay đổi. Ví dụ p99 tăng cùng connection acquisition wait có thể gợi ý pool contention; queue age tăng cùng consumer lag có thể gợi ý năng lực xử lý giảm.

## 4. So sánh phiên bản trong điều kiện tương đương

Khi so sánh release, cần kiểm soát các biến ngoài code. Nếu không, trend có thể phản ánh môi trường hoặc workload khác nhau.

### 4.1 Giữ workload tương đương

Cố gắng giữ:

- open/closed workload model;
- offered arrival rate;
- concurrent users;
- tỷ lệ read/write;
- tỷ lệ từng journey;
- payload size distribution;
- tenant/key distribution;
- think time;
- timeout và deadline;
- duration của baseline/fault/recovery.

Nếu production traffic tăng gấp đôi giữa hai release, throughput tuyệt đối không thể so sánh trực tiếp. Dùng normalized metric như latency tại cùng arrival rate, error rate theo journey hoặc resource cost trên mỗi operation.

### 4.2 Giữ dataset và trạng thái dữ liệu

Dataset ảnh hưởng cache hit, index size, query plan, storage và replication. Cần ghi dataset version, số record, cardinality, data skew và mức nóng/lạnh.

Nếu dataset thay đổi, có thể:

- chạy cả dataset chuẩn và dataset gần production;
- phân tích riêng theo data size;
- chuẩn hóa resource theo record hoặc operation;
- ghi rõ điểm khác nhau.

Không so sánh p99 của dataset nhỏ với p99 của dataset lớn rồi quy toàn bộ chênh lệch cho code.

### 4.3 Kiểm soát môi trường

Ghi lại:

- instance type và số replica;
- CPU/memory quota;
- cluster node count;
- database size và storage class;
- network path;
- dependency version;
- cache state;
- background workload;
- autoscaling policy;
- vùng hoặc region.

Nếu môi trường không tương đương, đánh dấu comparison là adjusted hoặc non-comparable. Không ép mọi run vào một đường trend duy nhất.

### 4.4 Warm-up và cửa sổ đo

Giữ cùng quy tắc warm-up và steady-state. Nếu phiên bản mới cần thời gian JIT hoặc cache warm-up dài hơn, ghi nhận như một đặc tính riêng thay vì âm thầm bỏ qua.

Dùng cùng độ dài cửa sổ baseline, fault hold và recovery khi có thể. Với soak test, giữ thời lượng tương đương hoặc phân tích theo cùng thời gian đã chạy. Một run 15 phút không thể trực tiếp chứng minh memory stability 8 giờ.

## 5. Phân tích trend và phát hiện regression

Trend không chỉ là vẽ metric theo thời gian. Cần chọn phép so sánh, ngưỡng và cách xử lý biến động.

### 5.1 So sánh theo release

Với mỗi metric, ghi:

- giá trị của release hiện tại;
- giá trị release trước;
- baseline dài hạn;
- mức thay đổi tuyệt đối;
- mức thay đổi tương đối;
- ngưỡng SLO hoặc release gate;
- độ biến thiên giữa các lần chạy.

Ví dụ:

| Metric | Baseline chuẩn | Release N-1 | Release N | Thay đổi N so với N-1 |
|---|---:|---:|---:|---:|
| p99 latency | 500 ms | 520 ms | 610 ms | +17,3% |
| Timeout rate | 0,10% | 0,11% | 0,19% | +0,08 điểm % |
| Recovery time | 45 s | 48 s | 72 s | +50% |
| Backlog drain | 4 min | 4,2 min | 6,5 min | +54,8% |
| Memory sau recovery | 1,8 GiB | 1,9 GiB | 2,1 GiB | +10,5% |

Các số liệu chỉ minh họa. Chúng cho thấy một release có thể vẫn đạt ngưỡng tuyệt đối nhưng đã suy giảm đáng kể so với trạng thái trước.

### 5.2 Dùng thay đổi tuyệt đối và tương đối

Phần trăm thay đổi có thể phóng đại metric rất nhỏ. Ví dụ timeout tăng từ 0,001% lên 0,003% là tăng 200% nhưng chỉ tăng 0,002 điểm phần trăm. Ngược lại, tăng từ 1% lên 1,5% là tăng 0,5 điểm phần trăm và có thể ảnh hưởng lớn.

Báo cả:

- delta tuyệt đối;
- delta tương đối;
- count thực tế;
- denominator;
- khoảng tin cậy hoặc biến động giữa các run khi phù hợp.

### 5.3 Trend theo thời gian, không chỉ theo release

Release không phải lúc nào cũng được phát hành theo nhịp đều. Có thể theo dõi cả:

- trend hàng ngày/tuần của production SLI;
- trend theo build hoặc commit;
- trend theo release candidate;
- trend trong soak/fault test;
- trend sau thay đổi hạ tầng hoặc dependency.

Dùng chú thích cho thời điểm deploy, migration, config change, incident và dependency upgrade. Điều này giúp liên kết sự thay đổi metric với sự kiện.

### 5.4 Nhận diện regression tích lũy

Một regression nhỏ có thể lặp lại qua nhiều release. Ví dụ:

- p99 tăng 3–5% mỗi release;
- memory baseline tăng sau mỗi lần deploy;
- thời gian drain backlog dài dần;
- số connection pending tăng;
- retry count tăng;
- tỷ lệ event cần DLQ tăng.

Có thể dùng rolling average, rolling median hoặc đường xu hướng để quan sát. Tuy nhiên, không làm mượt dữ liệu đến mức che mất spike do fault. Giữ cả raw series và trend line.

## 6. Thống kê và độ tin cậy của phép đo

Không phải mọi khác biệt đều là regression. Load test có biến động do scheduling, network, GC, noisy neighbor và trạng thái cache.

### 6.1 Lặp lại phép đo

Với các metric quan trọng, chạy nhiều lần trên mỗi release theo cùng profile. So sánh median và phân bố giữa các lần chạy thay vì chọn lần tốt nhất.

Nếu run-to-run variance lớn, trước tiên cần ổn định môi trường và generator. Không chọn lọc bỏ các lần chạy xấu nếu không có bằng chứng test invalid.

### 6.2 Histogram và percentile

Đối với latency, lưu histogram có độ phân giải đủ để so sánh p95/p99. Không tính percentile bằng cách lấy trung bình percentile của từng máy hoặc từng run nếu cách tổng hợp không đúng. Hãy merge histogram/sketch tương thích hoặc tính trên sample đã được thu thập đúng.

Không chỉ lưu mean. Tail latency thường là nơi reliability regression xuất hiện trước.

### 6.3 Sample size và rare failure

Nếu không quan sát lỗi trong 1.000 request, không thể kết luận tỷ lệ lỗi bằng 0. Với lỗi hiếm, cần đủ sample hoặc thời gian chạy. Ghi số request và số event thực tế cùng confidence/giới hạn thống kê khi phù hợp.

Ví dụ, một test có 10.000 request không đủ để chứng minh chắc chắn một lỗi có tỷ lệ 1 trên một triệu không tồn tại. Báo cáo nên nêu giới hạn phát hiện.

### 6.4 Tránh coordinated omission

Nếu load generator giảm tốc theo response time trong khi production arrival rate không giảm, hệ thống chậm có thể làm số request được gửi ít đi và latency report trông tốt giả tạo.

Giữ offered load và achieved load riêng; ghi dropped/skipped arrival; chọn open model nếu nguồn tải là open; không bỏ timeout khỏi báo cáo. Nếu generator saturation khác nhau giữa release, so sánh không hợp lệ cho đến khi nguyên nhân được xử lý.

### 6.5 Khi nào cần đánh dấu không thể so sánh?

Đánh dấu non-comparable nếu:

- workload model hoặc profile thay đổi lớn;
- dataset hoặc schema khác biệt chưa chuẩn hóa;
- generator không đạt target;
- môi trường hoặc quota khác đáng kể;
- fault intensity không giống nhau;
- metric definition thay đổi;
- telemetry bị mất trong giai đoạn quan trọng.

Có thể vẫn phân tích từng run, nhưng không nối chúng thành một trend định lượng duy nhất.

## 7. Theo dõi dữ liệu và tính toàn vẹn qua release

Một thay đổi về reliability có thể không xuất hiện trong latency hoặc error rate. Dữ liệu là một chiều bắt buộc của trend analysis.

### 7.1 Duy trì bộ kiểm tra invariant

Chọn các bất biến nghiệp vụ ổn định qua release, ví dụ:

- mỗi idempotency key chỉ tạo một kết quả nghiệp vụ;
- đơn đã xác nhận có đủ dòng chi tiết;
- tổng tiền khớp các thành phần;
- số lượng tồn kho không vi phạm quy tắc;
- transaction đã xác nhận vẫn tồn tại sau restart;
- event ID không tạo side effect trùng;
- mỗi operation accepted có trạng thái cuối hoặc trạng thái pending/unknown được giải thích.

Version hóa test và dữ liệu kiểm tra invariant. Nếu quy tắc nghiệp vụ thay đổi, ghi phiên bản của invariant để không so sánh sai.

### 7.2 Theo dõi reconciliation burden

Đo:

- số operation UNKNOWN;
- số record cần sửa hoặc backfill;
- số duplicate được phát hiện;
- số event cần replay;
- số message vào DLQ;
- thời gian hoàn tất reconciliation;
- tỷ lệ mismatch còn tồn sau recovery.

Nếu API success rate ổn định nhưng reconciliation burden tăng, reliability đang suy giảm ở lớp dữ liệu hoặc side effect.

### 7.3 Schema và migration

Theo dõi migration version, schema fingerprint, thời gian migration, lock duration, backfill rate và sai lệch dữ liệu. Một release có thể làm startup nhanh hơn nhưng migration giữ lock lâu hơn, gây ảnh hưởng lớn khi deploy.

Ghi cả kết quả rollback/failback test nếu release thay đổi schema hoặc format. Không chỉ kiểm tra migration chạy thành công; cần kiểm tra dữ liệu sau migration và khả năng phiên bản trước cùng tồn tại trong rollback window.

### 7.4 Replication, event và freshness

Theo dõi replication lag, broker consumer lag, watermark, object version và cache freshness qua các release. Thay đổi consumer concurrency hoặc batch size có thể cải thiện throughput nhưng làm tăng load lên database hoặc làm sai thứ tự xử lý.

Đối chiếu trạng thái cuối cùng sau fault, không chỉ đo tốc độ xử lý message.

## 8. Theo dõi tài nguyên và hiệu quả phục hồi

Trend resource giúp phát hiện việc mỗi release cần nhiều tài nguyên hơn để duy trì cùng mức SLI.

### 8.1 Resource cost trên mỗi operation

Có thể chuẩn hóa:

- CPU-seconds trên 1.000 operation;
- memory peak hoặc memory-after-recovery;
- số connection-second trên operation;
- bytes ghi trên operation;
- I/O operations trên transaction;
- network bytes trên request;
- worker concurrency cần để giữ cùng throughput.

Metric normalized giúp so sánh khi throughput khác nhau. Cần định nghĩa cách tính và nguồn metric nhất quán.

### 8.2 Memory và GC trend

So sánh:

- heap baseline sau warm-up;
- peak heap trong fault;
- heap sau khi queue drain;
- RSS và native memory;
- allocation rate;
- GC pause p95/p99;
- số lần full GC;
- OOM/restart.

Nếu memory sau recovery tăng qua release, có thể có leak hoặc cache/queue không được giải phóng. Chạy soak test đủ dài để xác minh, không kết luận từ một snapshot.

### 8.3 Pool và queue trend

Theo dõi:

- connection pool active/pending;
- thread pool active/queued/rejected;
- queue depth và oldest age;
- retry backlog;
- database lock wait;
- consumer lag;
- time to drain.

Một release có thể tăng throughput nhưng làm queue peak cao hơn. Đánh giá cả peak capacity và thời gian trở lại baseline.

### 8.4 Resource headroom

Tính headroom so với hard limit, không chỉ utilization trung bình. Ví dụ:

\[
\text{Headroom} = \text{Capacity limit} - \text{Peak usage}
\]

Theo dõi headroom trong fault và recovery. Nếu headroom giảm dần qua release, hệ thống có thể sắp mất khả năng chịu burst dù hiện tại vẫn đạt SLO.

## 9. Theo dõi fault containment và recovery qua release

Các fault scenario chuẩn nên được lặp lại qua các release để đo khả năng chịu lỗi.

### 9.1 Giữ fault profile cố định

Với mỗi scenario, ghi:

- fault type;
- target/dependency;
- intensity hoặc tỷ lệ request bị ảnh hưởng;
- duration;
- thời điểm start/end;
- workload profile;
- retry/timeout policy;
- số replica và topology;
- điều kiện cleanup.

Nếu fault profile thay đổi, ghi rõ và không so sánh trực tiếp với run cũ nếu không chuẩn hóa được.

### 9.2 Chỉ số containment

- thời gian phát hiện;
- thời gian mở circuit breaker hoặc kích hoạt fallback;
- tỷ lệ request lỗi trong fault;
- số request lan sang dependency khác;
- queue growth;
- thread/connection saturation;
- tỷ lệ chức năng critical vẫn hoạt động;
- số lần restart hoặc failover.

Một release tốt hơn có thể không giảm mọi error trong fault, nhưng phải giới hạn phạm vi ảnh hưởng và bảo vệ tài nguyên.

### 9.3 Chỉ số recovery

- time to dependency healthy;
- time to service ready;
- time to first successful business transaction;
- time to SLI restoration;
- backlog drain duration;
- replica catch-up duration;
- reconciliation completion time;
- memory/connection/queue return-to-baseline time.

Tách các mốc này. “Service ready” có thể đến trước “business restored”. Đừng dùng một con số recovery time duy nhất nếu nó che giấu dữ liệu hoặc backlog chưa hoàn tất.

### 9.4 RTO/RPO trend

So sánh RTO/RPO thực tế qua release và diễn tập. RTO có thể cải thiện nhờ tự động hóa nhưng RPO xấu đi nếu thay đổi replication hoặc commit acknowledgment. Theo dõi riêng từng data store và hành trình.

RPO cần có transaction/offset/version evidence. RTO cần có timestamp từ fault start đến business restoration theo tiêu chí đã định.

## 10. Liên kết trend với thay đổi release

Một đường trend cho biết điều gì đã thay đổi; để tìm nguyên nhân cần liên kết với thay đổi kỹ thuật.

### 10.1 Metadata phát hành

Ghi:

- commit và pull request liên quan;
- artifact digest;
- dependency/library upgrades;
- runtime/JVM flags;
- database migration;
- config và feature flag;
- autoscaling/resource request/limit;
- timeout/retry/concurrency changes;
- broker/consumer configuration;
- cache/index schema;
- deployment strategy và rollout percentage.

Không cần đưa toàn bộ diff vào dashboard. Cần có reference có thể truy ngược từ run đến release metadata.

### 10.2 Change correlation

Khi metric thay đổi, so sánh timeline với:

- release deploy;
- config rollout;
- migration;
- dependency upgrade;
- node/cluster change;
- traffic mix;
- incident hoặc maintenance;
- thay đổi data volume.

Correlation không chứng minh causation. Cần thử lại hoặc cô lập thay đổi để xác nhận. Ví dụ, p99 tăng sau dependency upgrade có thể do code mới, nhưng cũng có thể do traffic mix hoặc storage latency cùng thời điểm.

### 10.3 Phân tích theo component

Nếu tổng thể suy giảm, phân rã theo:

- endpoint/journey;
- service;
- dependency;
- region/zone;
- tenant;
- instance/pod;
- database query;
- broker topic/partition;
- job type.

Điều này giúp xác định regression nằm ở một component hay lan rộng. Không chỉ nhìn aggregate cluster.

### 10.4 Regression bisection

Nếu nhiều release liên tiếp có regression, có thể kiểm tra một tập commit hoặc build giữa phiên bản tốt và xấu. Chạy cùng workload/fault profile cho từng build hoặc dùng canary để thu hẹp phạm vi.

Giữ environment và test data ổn định. Nếu phải thay đổi nhiều biến, ghi rõ giới hạn của kết luận.

## 11. Thiết kế trend dashboard

Dashboard cần giúp trả lời nhanh: phiên bản nào, metric nào, stage nào, và mức thay đổi ra sao.

### 11.1 Các vùng dashboard

Một dashboard có thể gồm:

1. **Release overview:** release ID, build, environment, test run và trạng thái gate.
2. **User outcome:** availability, business completion, latency percentile, error/timeout/degraded/unknown.
3. **Data correctness:** missing/duplicate, reconciliation, checksum, replication/event lag.
4. **Resource health:** CPU, memory, GC, thread, connection, queue, storage và network.
5. **Fault response:** containment time, error amplification, circuit breaker, failover.
6. **Recovery:** time to service ready, business restored, backlog drain, RTO/RPO.
7. **Trend comparison:** current vs previous vs long-term baseline.
8. **Evidence links:** logs, traces, reports, fault timeline và reconciliation output.

### 11.2 Dashboard theo stage

Có thể dùng filter hoặc panel riêng cho:

- baseline;
- fault activation/hold;
- degradation/containment;
- recovery;
- steady after recovery.

Giữ cùng màu và cách đặt tên stage qua các run. Nếu stage duration khác nhau, so sánh theo cửa sổ hoặc normalized time từ marker, không đặt các timestamp tuyệt đối cạnh nhau mà không căn chỉnh.

### 11.3 Tránh cardinality và aggregation sai

Không dùng user ID, request ID hoặc transaction ID làm label metric. Lưu các ID trong log/trace có kiểm soát và dùng link từ dashboard để tra cứu.

Khi aggregate nhiều instance, dùng histogram merge đúng cách cho latency. Không lấy trung bình p99 từng instance để tạo p99 toàn hệ thống. Cũng cần báo số request và sample size để người đọc hiểu độ tin cậy của percentile.

## 12. Đặt release gate dựa trên trend

Release gate nên kết hợp ngưỡng tuyệt đối và ngưỡng regression tương đối.

### 12.1 Absolute gate

Ví dụ:

- business completion rate không thấp hơn mục tiêu;
- p99 latency không vượt giới hạn;
- timeout/error rate nằm trong ngưỡng;
- không có missing/duplicate transaction;
- recovery time nằm trong RTO;
- RPO đáp ứng yêu cầu;
- queue và resource không vượt hard limit.

Absolute gate bảo đảm phiên bản đáp ứng yêu cầu tối thiểu.

### 12.2 Regression gate

Ví dụ:

- p99 không tăng quá 10% so với baseline tương đương;
- recovery time không tăng quá 15%;
- memory after recovery không tăng quá 5%;
- backlog drain không chậm hơn quá 20%;
- unknown outcome không tăng vượt ngưỡng count/rate;
- resource cost trên mỗi operation không tăng bất thường.

Các mức này chỉ minh họa. Chọn ngưỡng dựa trên độ biến thiên đo được, SLO và chi phí tác động. Không đặt một tỷ lệ regression chung cho mọi metric.

### 12.3 Gate có nhiều mức

Có thể dùng:

- **Pass:** absolute và regression gate đều đạt.
- **Warn:** absolute đạt nhưng có regression đáng điều tra.
- **Hold:** thiếu dữ liệu hoặc comparison không hợp lệ.
- **Fail:** vi phạm SLO, data invariant hoặc hard resource limit.
- **Exception:** có phê duyệt rõ, phạm vi, lý do, thời hạn và biện pháp giảm thiểu.

Không tự động cho qua regression chỉ vì SLO hiện tại còn headroom. Cần lưu quyết định và theo dõi ở release tiếp theo.

### 12.4 Canary và progressive delivery

Trong canary, so sánh phiên bản mới với phiên bản ổn định trên cùng thời gian và traffic mix gần tương đương. Theo dõi cả user outcome và resource cost. Nếu chỉ một phần traffic vào canary, chuẩn hóa theo số request và phân bố journey.

Không dùng canary làm bằng chứng duy nhất cho fault recovery nếu chưa có fault scenario. Có thể kết hợp synthetic fault test trước release và canary production sau deploy.

## 13. Ví dụ tổng hợp: phát hiện regression recovery qua nhiều release

Giả sử Order service chạy ba release liên tiếp. Cả ba đều đạt availability gate, nhưng test dependency timeout cho thấy:

| Metric | Release A | Release B | Release C |
|---|---:|---:|---:|
| Business completion trong fault | 96,5% | 96,2% | 95,8% |
| p99 latency trong fault | 1,2 s | 1,35 s | 1,6 s |
| Retry/op trung bình | 1,1 | 1,3 | 1,6 |
| Queue oldest age peak | 18 s | 25 s | 39 s |
| Backlog drain | 2,5 min | 3,4 min | 5,2 min |
| Memory sau recovery | 1,6 GiB | 1,7 GiB | 1,9 GiB |
| RTO đến business restored | 42 s | 51 s | 68 s |

Các số liệu chỉ minh họa. Release C vẫn có thể nằm trong một số ngưỡng tuyệt đối, nhưng xu hướng cho thấy containment và recovery yếu đi.

Cách điều tra:

1. Xác minh workload, fault duration, dataset và generator giống nhau.
2. So sánh retry policy, timeout và connection pool giữa A/B/C.
3. Kiểm tra dependency call count trên mỗi operation logic.
4. Phân tích queue age và worker concurrency.
5. So sánh memory sau recovery và GC log.
6. Liên kết thay đổi với dependency upgrade hoặc config rollout.
7. Chạy lại A và C trên cùng môi trường nếu còn artifact.
8. Cô lập thay đổi nghi ngờ và xác nhận tác động.
9. Đặt gate tạm thời cho p99, retry amplification và RTO.
10. Ghi hành động khắc phục và chạy lại test.

Kết luận không nên chỉ là “Release C chậm hơn”. Cần nêu metric nào suy giảm, điều kiện so sánh có hợp lệ không, bằng chứng nào liên kết với thay đổi và tác động nghiệp vụ ra sao.

## 14. Quy trình review reliability theo release

Một quy trình định kỳ giúp trend được sử dụng trong quyết định phát hành và cải tiến.

1. Thu thập artifact, run ID và release metadata.
2. Xác minh test hợp lệ: generator, fault injector, telemetry và workload.
3. Chuẩn hóa stage, SLI definition và denominator.
4. So sánh với release trước và baseline dài hạn.
5. Phân tích user outcome theo journey.
6. Đối soát data correctness và side effect.
7. So sánh resource utilization và headroom.
8. Đánh giá containment, failover, recovery và RTO/RPO.
9. Phân loại regression, improvement hoặc inconclusive.
10. Liên kết thay đổi kỹ thuật có khả năng liên quan.
11. Quyết định pass/warn/hold/fail hoặc exception.
12. Ghi action owner, due date và test cần chạy lại.
13. Theo dõi action ở release tiếp theo để xác nhận xu hướng đã đổi.

### 14.1 Phân loại regression

- **User-visible regression:** latency, availability hoặc business completion xấu đi.
- **Data correctness regression:** missing, duplicate, stale hoặc reconciliation tăng.
- **Resource regression:** cùng workload nhưng cần nhiều CPU, memory, connection hoặc I/O hơn.
- **Resilience regression:** fault containment yếu, failover hoặc recovery chậm hơn.
- **Observability regression:** mất metric, log hoặc trace cần thiết để phát hiện và chẩn đoán.
- **Test validity regression:** generator hoặc tooling không còn tạo/đo workload theo cách cũ.

Phân loại giúp giao đúng nhóm chịu trách nhiệm và chọn phép kiểm tra tiếp theo.

### 14.2 Theo dõi action

Mỗi action nên có:

- metric hoặc failure mode liên quan;
- release đầu tiên phát hiện;
- giả thuyết nguyên nhân;
- owner;
- thay đổi dự kiến;
- tiêu chí xác nhận;
- run hoặc release sẽ kiểm tra lại;
- trạng thái và bằng chứng đóng action.

Không đóng action chỉ vì metric tạm thời tốt hơn trong một run không tương đương.

## 15. Bằng chứng cần lưu

Trend report phải truy ngược được tới dữ liệu nguồn.

Lưu tối thiểu:

- release/build/commit/artifact digest;
- config và schema version;
- environment và resource allocation;
- workload profile, dataset và run ID;
- fault profile, fault ID và timeline;
- định nghĩa SLI/SLO và phiên bản metric;
- raw histogram hoặc dữ liệu đủ để tính percentile;
- user outcome và denominator;
- data reconciliation, invariant và checksum;
- resource metrics và headroom;
- RTO/RPO markers;
- dashboard/report snapshot hoặc reference;
- test validity result;
- regression analysis và quyết định gate;
- action owner và follow-up result.

Không chỉ lưu ảnh dashboard. Cần giữ dữ liệu hoặc artifact đủ để tái tính toán khi định nghĩa metric hoặc cách phân tích thay đổi.

## 16. Sai lầm thường gặp

- **Chỉ kiểm tra pass/fail từng release:** bỏ qua regression nhỏ tích lũy. So sánh với baseline gần và dài hạn.
- **So sánh workload khác nhau:** quy chênh lệch do traffic hoặc dataset cho code. Chuẩn hóa điều kiện và đánh dấu non-comparable.
- **Thay đổi định nghĩa SLI mà không version hóa:** chuỗi trend mất ý nghĩa. Ghi metric definition version.
- **Chỉ xem mean latency:** tail latency xấu dần bị che khuất. Theo dõi p95/p99 và timeout.
- **Chỉ xem availability:** giao dịch sai hoặc unknown có thể tăng trong khi API vẫn phản hồi. Thêm data correctness và business completion.
- **Không theo dõi resource sau recovery:** leak hoặc backlog giữ tài nguyên bị bỏ qua. Đo cả peak và return-to-baseline.
- **Lấy trung bình p99 của các instance:** kết quả aggregate sai. Merge histogram hoặc dùng phép tổng hợp phù hợp.
- **Bỏ qua sample size:** một tỷ lệ lỗi nhỏ có thể dựa trên quá ít request. Báo count và denominator.
- **Nối dữ liệu non-comparable:** generator, fault intensity hoặc môi trường khác làm trend sai. Đánh dấu rõ.
- **Chỉ nhìn release liền trước:** baseline trôi dần và regression tích lũy không lộ. Giữ baseline dài hạn.
- **Quy correlation thành causation:** metric đổi cùng lúc với release chưa chứng minh release gây ra. Cô lập và chạy lại.
- **Cho qua regression vì còn dưới SLO:** headroom có thể cạn qua vài release. Có regression gate và review.
- **Không giữ raw evidence:** không thể tái tính toán hoặc điều tra. Lưu histogram, timeline và reconciliation.
- **Đóng action khi một run tốt hơn:** cải thiện có thể do nhiễu. Xác nhận bằng các run tương đương và theo dõi tiếp.

## 17. Checklist hoàn tất

Trước khi kết luận xu hướng độ tin cậy qua các phiên bản đã được theo dõi đúng, hãy xác nhận:

- [ ] Mỗi run có release ID, commit SHA hoặc artifact digest bất biến.
- [ ] Baseline gần nhất và baseline dài hạn được duy trì.
- [ ] SLI/SLO có định nghĩa và version rõ ràng.
- [ ] Workload, dataset, fault profile và môi trường được ghi đầy đủ.
- [ ] Comparison được đánh dấu comparable hoặc non-comparable.
- [ ] User outcome được phân tích theo journey và denominator.
- [ ] Latency percentile, availability, error, timeout và throughput được theo dõi.
- [ ] Missing, duplicate, partial, unknown và reconciliation được so sánh.
- [ ] CPU, memory, GC, thread, connection, queue, storage và network có trend.
- [ ] Resource headroom và trạng thái sau recovery được đánh giá.
- [ ] Fault containment, failover, backlog drain và RTO/RPO được theo dõi.
- [ ] Load generator, fault injector và telemetry được xác minh hợp lệ.
- [ ] Regression được đánh giá bằng delta tuyệt đối, tương đối và sample size.
- [ ] Thay đổi code/schema/config/dependency/hạ tầng được liên kết với timeline.
- [ ] Release gate có cả absolute threshold và regression threshold.
- [ ] Dashboard và report có link tới evidence nguồn.
- [ ] Action có owner, tiêu chí xác nhận và follow-up ở release sau.

## Kết luận

Theo dõi xu hướng độ tin cậy qua các phiên bản giúp phát hiện những regression nhỏ trước khi chúng trở thành sự cố lớn. Muốn so sánh đúng, cần giữ định nghĩa SLI, workload, dataset, fault profile và môi trường đủ tương đương; đồng thời xem kết quả người dùng, tính đúng đắn dữ liệu, tài nguyên và khả năng phục hồi như các chiều liên kết. Kết hợp baseline ngắn hạn và dài hạn, phân tích thống kê, release metadata và gate theo cả ngưỡng tuyệt đối lẫn mức regression sẽ giúp quyết định phát hành dựa trên xu hướng và bằng chứng có thể kiểm tra lại.

