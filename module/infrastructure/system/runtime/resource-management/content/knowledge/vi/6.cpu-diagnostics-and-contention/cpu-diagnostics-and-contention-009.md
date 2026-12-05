# Đối chiếu kết quả profiling với tải và mục tiêu độ trễ

Một CPU profile cho biết những đoạn code nào đang tiêu thụ thời gian xử lý trong khoảng đo. Nó chưa tự trả lời dịch vụ có đáp ứng tải thực tế hay SLO hay không. Một phương thức có thể chiếm tỷ lệ mẫu CPU lớn nhưng chỉ chạy ở một endpoint ít được gọi; ngược lại, một thao tác nhỏ trên mỗi request có thể trở thành chi phí lớn khi lưu lượng tăng. Tương tự, p99 latency có thể xấu đi dù CPU profile không cho thấy một hàm nào nóng lên, bởi request có thể đang chờ queue, lock, database, network hoặc bị scheduler trì hoãn.

Vì vậy, chẩn đoán CPU cần đặt profiling trong cùng bối cảnh với tốc độ đến, throughput, cơ cấu workload, concurrency, độ trễ và giới hạn runtime. Bài học này trình bày cách đọc profile, chuẩn hóa chi phí theo đơn vị công việc, liên hệ với mục tiêu latency và xác định hướng điều tra tiếp theo.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, mục tiêu là xác định CPU đang được dùng vào đâu, tải nào tạo ra chi phí đó, chi phí có làm vi phạm độ trễ hay không và thay đổi nào có khả năng cải thiện dịch vụ mà vẫn giữ các giới hạn JVM/container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt CPU time, wall-clock time, latency và throughput.
- Hiểu profile CPU, wall-clock, allocation và lock phản ánh những loại chi phí khác nhau.
- Đọc flame graph và phân biệt self time với total/inclusive time.
- Đối chiếu profile với arrival rate, throughput, workload mix và concurrency.
- Chuẩn hóa chi phí CPU trên mỗi request hoặc đơn vị nghiệp vụ.
- Liên hệ profile với p50, p95, p99 và SLO latency.
- Nhận diện các tình huống CPU cao, latency cao hoặc cả hai cùng tăng.
- Xem xét CPU quota, throttling, GC, thread scheduling và contention ở cấp JVM/container.
- Thiết kế phép đo trước/sau tối ưu có điều kiện tương đương và kết luận có căn cứ.

## 1. Các loại thời gian cần phân biệt

Các số liệu thời gian thường xuất hiện cạnh nhau nhưng mô tả những điều khác nhau. Nếu nhầm chúng, nhóm kỹ thuật có thể tối ưu sai thành phần.

| Đại lượng | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| CPU time | Thời gian CPU thực sự chạy trên thread hoặc tiến trình | Code tiêu thụ bao nhiêu năng lực tính toán? |
| Wall-clock time | Thời gian trôi qua từ lúc bắt đầu đến lúc kết thúc một hoạt động | Hoạt động kéo dài bao lâu theo đồng hồ thực? |
| Request latency | Thời gian từ ranh giới nhận request đến khi trả kết quả theo định nghĩa đo | Người gọi phải chờ bao lâu? |
| Throughput | Số đơn vị công việc hoàn tất trong một đơn vị thời gian | Dịch vụ xử lý được bao nhiêu công việc? |
| Queue wait | Thời gian công việc chờ trước khi được xử lý | Công việc bị trì hoãn ở đâu trước khi chạy? |
| CPU utilization | Tỷ lệ năng lực CPU được sử dụng trong một khoảng đo | CPU có đang bận hoặc gần bão hòa không? |

Ví dụ, một request mất 400 ms wall-clock nhưng chỉ dùng 12 ms CPU. Phần thời gian còn lại có thể là chờ connection pool, database, network, lock hoặc queue. Tăng số CPU core có thể không giúp nhiều nếu nguyên nhân chính là thời gian chờ.

Ngược lại, một request dùng 250 ms CPU và hoàn tất trong 280 ms wall-clock cho thấy phần lớn thời gian nằm trên CPU. Khi nhiều request như vậy chạy đồng thời, CPU có thể bão hòa và latency tăng do cạnh tranh thời gian chạy.

### 1.1. CPU profile và wall-clock profile

**CPU profile** lấy mẫu các stack đang thực thi trên CPU. Nó hữu ích để tìm phương thức, vòng lặp, thuật toán, chuyển đổi dữ liệu hoặc đường gọi chiếm nhiều CPU.

**Wall-clock profile** lấy mẫu trạng thái thread theo thời gian thực, kể cả lúc thread đang chạy, chờ hoặc bị block tùy công cụ. Nó giúp tìm các khoảng thời gian dài không nằm trên CPU như chờ monitor, I/O, sleep hoặc park.

Hai loại profile bổ sung nhau:

- CPU profile nóng ở một phương thức tính toán: điều tra thuật toán, số lần gọi, allocation và khả năng reuse.
- CPU profile không có điểm nóng rõ nhưng wall-clock profile tập trung ở socket read hoặc database call: điều tra I/O và phụ thuộc ngoài.
- Wall-clock profile có nhiều thread ở trạng thái blocked/parked: kiểm tra lock, pool, queue và giới hạn concurrency.

Không lấy tỷ lệ mẫu của CPU profile để kết luận request dành cùng tỷ lệ wall-clock ở phương thức đó. Mẫu CPU chỉ đại diện cho thời gian thread đang chạy trên CPU.

### 1.2. Profile allocation và lock

Một số công cụ cho phép lấy mẫu allocation hoặc sự kiện lock:

- **Allocation profile** giúp tìm code tạo nhiều đối tượng hoặc cấp phát nhiều byte. Allocation cao có thể làm tăng GC và gián tiếp ảnh hưởng latency.
- **Lock/contention profile** giúp xác định monitor hoặc lock nào khiến thread phải chờ.
- **Thread state profile** cho biết thread đang runnable, blocked, waiting hay timed waiting.

Một vấn đề có thể tạo ra chuỗi nguyên nhân: code cấp phát nhiều object, GC hoạt động dày hơn, thread dừng trong các pha GC và p99 tăng. CPU profile của ứng dụng có thể không chỉ ra đầy đủ chi phí GC nếu chỉ nhìn stack Java; cần đối chiếu sự kiện GC và số liệu heap.

## 2. Đọc CPU profile và flame graph

Profiler thường thu thập mẫu stack trong một khoảng thời gian rồi tổng hợp số mẫu theo phương thức hoặc call stack. Một profile có giá trị khi biết rõ nó được thu ở đâu, trong khoảng nào, với loại event nào và dưới workload nào.

### 2.1. Self time và total time

- **Self time (thời gian riêng):** phần thời gian hoặc mẫu được quy cho chính phương thức, không tính các lời gọi con.
- **Total/inclusive time (thời gian bao gồm):** thời gian hoặc mẫu trong phương thức và các lời gọi bên dưới nó.

Ví dụ, buildResponse() có total time 45% nhưng self time 3%. Phương thức này gọi serializer, formatter và compressor; phần lớn CPU nằm trong các lời gọi con. Tối ưu thân buildResponse() có thể không đem lại nhiều lợi ích. Hãy mở rộng call tree để tìm nhánh con thực sự tốn CPU.

Ngược lại, nếu parseHeader() có self time 25%, bản thân hàm đang làm nhiều công việc. Có thể cần giảm thao tác chuỗi, tránh parse lặp hoặc dùng cấu trúc dữ liệu phù hợp hơn.

### 2.2. Ý nghĩa của flame graph

Trong flame graph phổ biến:

- Trục ngang biểu diễn số mẫu hoặc trọng số CPU tích lũy của các stack; khung rộng hơn thường có nhiều mẫu hơn.
- Trục dọc biểu diễn độ sâu stack; các khung phía trên là lời gọi sâu hơn.
- Khung rộng không đồng nghĩa phương thức đó chạy lâu trong một lần gọi; nó có thể được gọi rất thường xuyên.
- Thứ tự trái/phải thường không biểu diễn trình tự thời gian của request.

Đọc từ khung rộng để tìm nhánh tốn nhiều CPU, sau đó xem các khung con để phân biệt chi phí của caller và callee. Không chỉ nhìn tên phương thức ở đỉnh hoặc một khung rộng nhất rồi kết luận ngay.

### 2.3. Mẫu CPU không phải số đo tuyệt đối

Một profile lấy mẫu có sai số do chu kỳ lấy mẫu, thời lượng capture, trạng thái thread, symbol resolution, JIT và overhead của công cụ. Tỷ lệ 30% trong profile thường là tỷ lệ trên tập mẫu thuộc loại event đã chọn, không tự động là 30% tổng wall-clock của tiến trình.

Để quy đổi gần đúng, cần có số liệu CPU time hoặc core usage của cùng phạm vi và cùng cửa sổ. Nếu một nhánh chiếm khoảng 30% mẫu CPU và tiến trình dùng trung bình 2 core trong cửa sổ đó, có thể ước tính nhánh tương ứng khoảng 0,6 core trong điều kiện profile đại diện tốt. Đây là ước lượng để định hướng điều tra, không phải phép đo chính xác cho từng request.

### 2.4. Gắn profile với loại công việc

Một profile gộp toàn tiến trình có thể che khuất khác biệt giữa endpoint hoặc tenant. Nếu một endpoint chỉ chiếm 2% lưu lượng nhưng có chi phí CPU rất cao trên mỗi request, tỷ lệ của nó trong profile tổng có thể nhỏ.

Khi cần, hãy:

- Thu profile trong một cửa sổ chỉ chạy workload mục tiêu ở môi trường kiểm thử.
- Dùng tracing hoặc nhãn workload để xác định loại request tạo ra đường gọi.
- So sánh profile của từng nhóm công việc có thể phân biệt.
- Đo CPU time trên mỗi đơn vị của từng nhóm thay vì chỉ dùng tỷ lệ profile toàn service.

Tránh đưa request ID, user ID hoặc giá trị có cardinality cao vào nhãn metric. Dùng tên endpoint, nhóm nghiệp vụ hoặc loại workload đã chuẩn hóa.

## 3. Đặt profile vào cùng cửa sổ tải

Profiling chỉ có ý nghĩa khi biết tải nào đã tạo ra profile đó. Cửa sổ đo phải bao gồm thông tin về tốc độ đến, throughput, concurrency, workload mix, payload và các sự kiện môi trường.

### 3.1. Tốc độ đến và throughput

**Arrival rate** là số công việc đến trong một đơn vị thời gian. **Throughput** là số công việc hoàn tất trong một đơn vị thời gian. Trong trạng thái ổn định, hai giá trị có thể gần nhau nếu hệ thống không từ chối hoặc tích lũy backlog.

Nếu arrival rate cao hơn throughput trong thời gian kéo dài, queue sẽ tăng. Khi đó, latency người dùng có thể tăng mạnh dù CPU profile không thay đổi nhiều, vì một phần request chờ lâu trước khi được thực thi.

Ghi nhận trong cùng cửa sổ:

- Request/message được nhận.
- Công việc được chấp nhận, hoàn tất, lỗi và bị từ chối.
- Throughput thành công theo từng nhóm.
- Queue depth và tuổi công việc cũ nhất.
- Retry và số lượt thực thi trên mỗi công việc logic.

Không dùng arrival rate làm mẫu số cho CPU/work nếu nhiều công việc bị từ chối hoặc chưa hoàn tất. Hãy dùng cùng ranh giới đo và nêu rõ mẫu số là công việc logic, lượt thực thi hay công việc hoàn tất.

### 3.2. Workload mix và kích thước dữ liệu

Hai lần đo có cùng 500 request/giây vẫn có thể tiêu thụ CPU khác nhau nếu tỷ trọng endpoint hoặc payload khác nhau. Ví dụ, 500 request tra cứu cache không tương đương 500 request tạo báo cáo.

Ghi nhận tỷ trọng theo nhóm công việc, kích thước payload, số bản ghi xử lý, cache hit/miss và nhánh nghiệp vụ. Nếu profile cho thấy JSON serializer chiếm 20% CPU, cần biết payload của cửa sổ đo có lớn hơn baseline hay không.

### 3.3. Concurrency và định luật Little

Định luật Little mô tả quan hệ giữa số công việc trung bình trong hệ thống, tốc độ đi qua và thời gian lưu lại:

**L = λ × W**

Trong đó L là số công việc trung bình trong phạm vi đo, λ là throughput trung bình qua ranh giới đó và W là thời gian trung bình một công việc ở trong phạm vi.

Ví dụ, dịch vụ hoàn tất 200 request/giây và thời gian trung bình trong hệ thống là 150 ms:

200 × 0,150 = **30 request đang tồn tại trung bình**.

Nếu latency tăng lên 300 ms trong khi throughput giữ 200 request/giây, số request trung bình trong hệ thống tăng lên khoảng 60. Điều này có thể làm tăng concurrency, số buffer, connection lease hoặc số task đang chờ. Phép tính dùng giá trị trung bình và chỉ đúng khi hệ thống ở trạng thái ổn định, ranh giới đo thống nhất.

### 3.4. Tải mở và tải đóng

Với workload mở, tốc độ đến được điều khiển độc lập với phản hồi của hệ thống. Nó phù hợp để kiểm tra dịch vụ có duy trì được một arrival rate xác định hay không.

Với workload đóng, một client thường chờ request trước hoàn tất rồi mới gửi request tiếp theo. Khi dịch vụ chậm, tốc độ phát sinh tự giảm; bài kiểm thử có thể vô tình che giấu tình trạng quá tải.

Khi đánh giá SLO dưới một tốc độ đến đã cam kết, cần bảo đảm công cụ tạo tải duy trì được tốc độ đó và ghi nhận cả request bị chậm hoặc bị từ chối. Kiểm tra hiện tượng coordinated omission: nếu load generator chỉ gửi request mới sau khi request cũ hoàn tất, histogram có thể bỏ sót thời gian mà người dùng sẽ phải chờ trong thực tế.

## 4. Đối chiếu CPU với mục tiêu độ trễ

SLO latency thường được đặt theo phân vị, ví dụ p95 hoặc p99 trong một cửa sổ và một phạm vi request xác định. CPU profile cần được phân tích cùng các phân vị này.

### 4.1. Vì sao cần p50, p95 và p99?

- **p50** mô tả trải nghiệm của request ở giữa phân bố.
- **p95** cho biết phần 5% request chậm hơn ngưỡng này.
- **p99** giúp quan sát phần đuôi chậm, nơi queue, GC, lock hoặc phụ thuộc ngoài có thể gây ảnh hưởng lớn.

Latency trung bình có thể ổn định trong khi một nhóm nhỏ request trở nên rất chậm. Profile CPU tổng hợp cũng có thể làm loãng nhóm này vì các request chậm chiếm tỷ lệ nhỏ trong tổng số mẫu.

Nên theo dõi latency theo endpoint hoặc nhóm nghiệp vụ, cùng với số lượng mẫu và histogram có thể tổng hợp đúng. Không lấy trung bình các giá trị p95 của nhiều instance để tạo p95 toàn service; cần tổng hợp histogram tương thích hoặc dữ liệu đủ chi tiết.

### 4.2. Định nghĩa ranh giới latency

Trước khi so sánh, xác định latency được đo từ đâu đến đâu:

- Từ lúc gateway nhận request đến lúc gửi response?
- Từ lúc ứng dụng nhận request đến lúc trả response?
- Có bao gồm thời gian chờ queue không?
- Có bao gồm retry hoặc thời gian gọi phụ thuộc ngoài không?
- Với message, đo từ lúc publish, lúc consumer nhận hay lúc xử lý hoàn tất?

Nếu SLO đo ở gateway nhưng profiler chỉ bao phủ một đoạn code trong service, hai số liệu không có cùng ranh giới. Cần dùng tracing hoặc các mốc thời gian để phân rã latency thành queue wait, application processing và external wait.

### 4.3. Tương quan CPU time với latency

Một phép so sánh hữu ích là CPU time trên mỗi công việc hoàn tất và latency của cùng nhóm:

- CPU/work tăng, latency tăng: có thể code tốn CPU hơn hoặc CPU đang bão hòa.
- CPU/work ổn định, latency tăng: điều tra queueing, contention, throttling, GC và phụ thuộc ngoài.
- CPU/work giảm, latency tăng: có thể batching làm tăng thời gian chờ, lock hoặc pool bị giữ lâu hơn.
- CPU/work tăng, latency ổn định: còn headroom hoặc concurrency che giấu chi phí; cần đánh giá capacity.
- CPU/work giảm, latency giảm và throughput giữ nguyên: dấu hiệu cải thiện tốt nếu các guardrail khác cũng đạt.

Các mẫu trên định hướng điều tra, không phải bằng chứng nhân quả tự thân. Phải đối chiếu thêm thời điểm, workload và các metric runtime.

## 5. Chuẩn hóa profile thành chi phí trên mỗi đơn vị

Tỷ lệ mẫu cho biết vị trí tương đối trong profile; chi phí trên mỗi đơn vị cho biết một công việc tiêu thụ bao nhiêu CPU. Đây là cầu nối quan trọng để đánh giá ảnh hưởng của workload.

### 5.1. Tính CPU time trên mỗi request

Nếu tổng CPU time trong cửa sổ là C CPU-seconds và có N request hoàn tất trong cùng phạm vi:

**CPU time/request = C / N**

Ví dụ, một service dùng 720 CPU-seconds để hoàn tất 120.000 request:

720 / 120.000 = **0,006 giây**, tức **6 ms CPU/request**.

Nếu throughput là 200 request/giây và chi phí trung bình là 6 ms CPU/request, nhu cầu CPU trung bình xấp xỉ:

200 × 0,006 = **1,2 CPU core**.

Đây là ước tính cấp service khi cửa sổ đo ở trạng thái ổn định và CPU time với số request hoàn tất có cùng phạm vi. Request bắt đầu trước cửa sổ hoặc kết thúc sau cửa sổ có thể làm lệch phép chia; hãy dùng cửa sổ đủ dài, đo nhiều lần hoặc dùng tracing/profiling theo nhóm để phân bổ chi phí chính xác hơn. CPU time cấp tiến trình cũng có thể bao gồm GC, JIT và tác vụ nền, nên không mặc định toàn bộ giá trị thuộc về request nghiệp vụ. Khi lập capacity cần tính thêm runtime, tác vụ nền, sidecar và headroom.

### 5.2. Tách chi phí theo nhóm

Nếu service có nhiều nhóm công việc, gọi λᵢ là throughput của nhóm i và cᵢ là CPU-seconds trên mỗi đơn vị:

**CPU cores trung bình ≈ Σ(λᵢ × cᵢ)**

Ví dụ:

| Nhóm | Throughput | CPU/request | Nhu cầu CPU |
|---|---:|---:|---:|
| Tra cứu | 150/giây | 3 ms | 0,45 core |
| Ghi dữ liệu | 40/giây | 12 ms | 0,48 core |
| Xuất báo cáo | 2/giây | 180 ms | 0,36 core |
| **Tổng** | | | **1,29 core** |

Các số liệu là giả định để minh họa. Nếu tỷ trọng báo cáo tăng gấp đôi, nhu cầu CPU tăng thêm khoảng 0,36 core dù tổng request/giây chỉ tăng rất ít. Đây là lý do profile phải được đối chiếu với workload mix.

### 5.3. Chuẩn hóa số mẫu profile

Khi công cụ chỉ cung cấp sample count, hãy ghi lại:

- Loại event và chu kỳ lấy mẫu.
- Thời gian capture.
- Số thread được profile và phạm vi tiến trình.
- Số request hoặc đơn vị công việc hoàn tất trong cùng cửa sổ.
- CPU time hoặc core usage trong cửa sổ đó.

Có thể so sánh tỷ lệ mẫu của một stack giữa hai lần chạy nếu cấu hình profiler và điều kiện tải tương đương. Để so sánh chi phí trên mỗi request, cần kết hợp sample count hoặc CPU time với số đơn vị hoàn tất. Không so sánh trực tiếp hai profile có thời lượng, sampling interval hoặc phạm vi thread khác nhau mà không chuẩn hóa.

### 5.4. Chi phí theo mỗi đơn vị và tổng chi phí

Một tối ưu có thể giảm CPU/request nhưng tổng CPU của service vẫn tăng nếu throughput tăng nhanh hơn. Ngược lại, tổng CPU có thể giảm chỉ vì traffic giảm.

Luôn báo cáo cả:

- Tổng CPU time hoặc core usage trong cửa sổ.
- CPU time trên mỗi đơn vị hoàn tất.
- Throughput và workload mix.
- Latency phân vị và tỷ lệ lỗi.

Nhờ đó, có thể phân biệt cải thiện hiệu quả xử lý với thay đổi đơn thuần về lượng tải.

## 6. Nhận diện các mẫu triệu chứng

Kết hợp CPU, profile, latency và queue giúp thu hẹp nguyên nhân.

| Triệu chứng | Dấu hiệu cần kiểm tra | Hướng điều tra |
|---|---|---|
| CPU cao, latency cao | CPU cores gần quota, profile có stack nóng, runnable thread tăng | Hot method, thuật toán, allocation, CPU throttling |
| CPU cao, latency vẫn đạt SLO | Throughput cao, headroom còn ít | Capacity, dự phòng burst, chi phí nền và giới hạn scale |
| CPU thấp, latency cao | Thread chờ nhiều, queue hoặc pool wait tăng | DB/network, lock, queue, giới hạn connection |
| CPU thấp, throughput thấp | Arrival rate thấp hoặc worker không hoạt động | Load generator, queue dispatch, thread starvation, giới hạn concurrency |
| p99 tăng, p50 ổn định | Tail latency, GC pause hoặc một nhóm request chậm | Trace mẫu chậm, lock, retry, payload lớn, phụ thuộc ngoài |
| CPU/work tăng, profile đổi stack | Một nhánh mới chiếm tỷ trọng mẫu | Regression code, workload mix, cache miss hoặc dữ liệu khác |
| CPU/work ổn định, tổng CPU tăng | Throughput tăng hoặc retry nhiều hơn | Traffic growth, retry amplification, công việc nền |
| CPU profile phẳng nhưng wall time cao | Không có stack CPU chiếm ưu thế, nhiều thread blocked | Wall-clock profile, lock, I/O và pool |

### 6.1. CPU cao và latency cao

Kiểm tra CPU time/work, top self-time, total-time, số runnable thread và CPU throttling. Nếu một thuật toán chiếm tỷ lệ lớn và chi phí trên mỗi request tăng, hãy xem số lần gọi, độ phức tạp, dữ liệu đầu vào và allocation. Nếu CPU time/work không đổi nhưng latency tăng khi concurrency tăng, có thể CPU đã bão hòa và request phải chờ scheduler.

### 6.2. CPU thấp nhưng latency cao

Đây là trường hợp không nên tiếp tục tối ưu hot method một cách máy móc. Hãy phân rã request latency:

- Thời gian chờ queue.
- Thời gian chờ connection pool.
- Thời gian chờ lock hoặc semaphore.
- Thời gian I/O database, network, file hoặc remote API.
- Thời gian pause GC hoặc safepoint.
- Thời gian thread bị scheduler trì hoãn.

Wall-clock profile và distributed tracing thường hữu ích hơn CPU profile trong trường hợp này.

### 6.3. p99 xấu đi nhưng profile trung bình ít thay đổi

Profile tổng hợp có thể bị chi phối bởi request phổ biến và không thể hiện nhóm hiếm nhưng chậm. Hãy lấy trace đại diện cho p99, phân nhóm theo endpoint, payload, tenant hoặc trạng thái cache; so sánh request chậm với request bình thường.

Không gắn nhãn metric bằng ID duy nhất để tìm request. Dùng trace sampling hoặc công cụ truy vấn trace có kiểm soát, giữ metric ở cardinality thấp.

## 7. Kiểm tra JVM và container trước khi kết luận

CPU mà ứng dụng nhìn thấy có thể bị giới hạn bởi container hoặc bị chia sẻ với các tiến trình khác. JVM cũng có chi phí runtime không xuất hiện như một phương thức nghiệp vụ thông thường.

### 7.1. CPU quota và throttling

Trong container, CPU limit có thể giới hạn thời gian CPU được phép dùng trong mỗi chu kỳ quota. Khi tiến trình chạm quota, thread có thể bị throttled dù host vẫn còn CPU rảnh.

Đối chiếu:

- CPU usage của container và node.
- CPU request/limit hoặc quota thực tế.
- Thời gian và số lần CPU throttling.
- Số CPU mà JVM nhận diện.
- Runnable thread và latency trong cùng cửa sổ.

Nếu throttling tăng cùng p99, vấn đề có thể nằm ở quota hoặc burst vượt giới hạn. Profile CPU vẫn cho thấy code tiêu thụ CPU, nhưng không giải thích toàn bộ thời gian chờ do bị throttled.

### 7.2. Garbage collection và allocation

Khi profile chỉ ra serializer, mapper hoặc builder tạo nhiều object, hãy đối chiếu allocation rate, số lần GC, pause và heap sau GC. Một tối ưu giảm allocation có thể cải thiện latency gián tiếp bằng cách giảm áp lực GC.

Không suy luận GC là nguyên nhân chỉ vì CPU và latency cùng tăng. Xác nhận bằng GC logs hoặc JFR events, phân bố pause và tương quan thời gian với request chậm.

### 7.3. Thread scheduling và contention

Số thread cao không đồng nghĩa CPU đang làm nhiều việc hữu ích. Nhiều thread runnable có thể cạnh tranh CPU; nhiều thread blocked có thể chờ lock hoặc tài nguyên. Thread dump tại một thời điểm cho ảnh chụp trạng thái, trong khi profile theo thời gian cho thấy xu hướng.

Đối chiếu thread count, runnable/blocked/waiting, lock contention, queue depth và thời gian chờ executor. Nếu nhiều request cùng chờ một lock, tăng số thread có thể làm contention nặng hơn.

### 7.4. Chi phí native và hệ điều hành

Một số CPU tiêu thụ trong native code, TLS, compression, cryptography, kernel I/O hoặc thư viện bên thứ ba. Nếu profiler không phân giải được symbol, stack có thể hiện native frame hoặc vùng chưa xác định.

Đừng quy toàn bộ phần chưa phân giải cho JVM hoặc ứng dụng. Cần dùng công cụ phù hợp với hệ điều hành, JDK và profiler; kiểm tra symbol, native library và cấu hình capture.

## 8. Thu profile trong điều kiện có thể so sánh

Một profile đáng tin cần có điều kiện đo được ghi lại và đủ đại diện cho tải thực.

### 8.1. Chuẩn bị

Trước khi capture:

1. Chốt phiên bản ứng dụng, JDK, cấu hình JVM và container.
2. Ghi CPU request/limit, số replica, số vCPU và memory limit.
3. Chọn workload và tỷ trọng nhóm công việc.
4. Xác định arrival rate, concurrency, payload và dataset.
5. Xác định latency SLO và các guardrail.
6. Kiểm tra metric, tracing và đồng hồ của các nguồn dữ liệu.
7. Chọn thời lượng capture đủ dài để lấy nhiều mẫu nhưng không làm tăng overhead không cần thiết.

### 8.2. Warm-up và cửa sổ ổn định

JVM có JIT compilation, class loading, cache và pool initialization. Profile quá sớm có thể phản ánh chi phí khởi động thay vì trạng thái phục vụ ổn định.

Nếu mục tiêu là hiệu năng steady-state, hãy warm-up trước khi capture và xác nhận throughput, latency, CPU/work đã ổn định. Nếu cần phân tích startup, hãy tạo bài đo riêng và giữ rõ pha khởi động.

### 8.3. Công cụ và ví dụ JFR

Java Flight Recorder (JFR) có thể thu thập sự kiện runtime với chi phí thường phù hợp cho chẩn đoán production khi cấu hình và thời lượng được kiểm soát. Lệnh dưới đây minh họa cách bắt một profile trong khoảng thời gian giới hạn:

~~~shell
jcmd PID JFR.start name=cpu-check settings=profile duration=120s filename=cpu-check.jfr
jfr summary cpu-check.jfr
jfr print --events jdk.ExecutionSample,jdk.CPULoad,jdk.ThreadCPULoad cpu-check.jfr
~~~

PID là process ID của JVM cần đo. Hãy dùng công cụ JDK tương thích với tiến trình và kiểm tra lệnh trợ giúp của jcmd cho JFR.start hoặc jfr help print vì tùy chọn và sự kiện có thể khác theo phiên bản JDK. JFR profile có thể được mở bằng công cụ phân tích hỗ trợ JFR để xem call tree, thread, GC và các sự kiện liên quan.

Các profiler như async-profiler có thể cung cấp CPU, wall-clock, allocation hoặc lock profile tùy phiên bản và cấu hình. Chọn event đúng với giả thuyết đang kiểm tra. CPU event không trả lời đầy đủ câu hỏi về thời gian chờ; wall-clock hoặc lock event có thể cần thiết khi latency cao mà CPU thấp.

### 8.4. Kiểm soát overhead và dữ liệu

Profiling có thể tạo overhead, đặc biệt khi capture dài, sampling dày hoặc thu nhiều event. Hãy bắt đầu với cấu hình phù hợp, giới hạn thời gian, quan sát tác động và tuân thủ chính sách vận hành của môi trường.

Profile và trace có thể chứa tên lớp, SQL, URL hoặc dữ liệu nhạy cảm tùy công cụ. Lưu trữ và chia sẻ artifact theo chính sách truy cập của tổ chức; không đưa payload hay thông tin định danh vào nhãn metric.

## 9. Quy trình đối chiếu profile với latency SLO

Có thể dùng quy trình sau cho một sự cố CPU hoặc một đợt tối ưu:

**1. Xác định triệu chứng.** Nêu rõ endpoint/nhóm công việc, cửa sổ thời gian, p50/p95/p99, throughput, lỗi và mức độ vi phạm SLO.

**2. Xác định tải trong cửa sổ.** Ghi arrival rate, throughput hoàn tất, workload mix, payload, concurrency, retry và queue depth.

**3. Xác minh giới hạn runtime.** Kiểm tra CPU quota, throttling, số replica, GC, thread và tình trạng node/container.

**4. Thu profile đúng loại.** Dùng CPU profile khi nghi ngờ tính toán; wall-clock khi nghi ngờ chờ đợi; allocation khi nghi ngờ tạo object; lock profile khi nghi ngờ contention.

**5. Đọc call tree.** Tìm self time và total time, xác định nhánh nóng, số lần gọi và mối liên hệ với nhóm công việc. Không dừng ở một phương thức có tỷ lệ cao.

**6. Chuẩn hóa chi phí.** Tính CPU time trên mỗi đơn vị hoàn tất, phân tích theo nhóm và đối chiếu tỷ trọng tải. Kiểm tra tổng CPU có tăng vì throughput hay retry tăng không.

**7. Phân rã latency.** Dùng trace hoặc mốc thời gian để tách queue wait, CPU execution, external wait, lock/pool wait và pause runtime.

**8. Đặt giả thuyết cụ thể.** Ví dụ: serializer tạo nhiều object trên mỗi response lớn; một lock tuần tự hóa cập nhật; CPU throttling kéo dài thời gian runnable.

**9. Thử một thay đổi có kiểm soát.** Chỉ thay đổi một nhóm yếu tố chính, giữ workload và môi trường tương đương, rồi capture lại cùng loại profile.

**10. Đánh giá theo tiêu chí.** Xác nhận CPU/work, throughput, p95/p99, lỗi, memory, GC, pool và queue. Chỉ chấp nhận nếu mục tiêu cải thiện đạt và guardrail vẫn nằm trong giới hạn.

## 10. Ví dụ: profile thay đổi nhưng SLO không đổi

Giả sử một API có SLO p95 dưới 200 ms tại 300 request/giây. Một profile baseline cho thấy:

| Chỉ số | Baseline |
|---|---:|
| Throughput hoàn tất | 300 request/giây |
| CPU time/request | 5 ms |
| CPU demand ước tính | 1,5 core |
| p50 latency | 45 ms |
| p95 latency | 150 ms |
| p99 latency | 280 ms |
| Tỷ lệ lỗi | 0,05% |

Profile CPU cho thấy serializer chiếm 28% mẫu CPU, nhưng phần lớn là self time trong chuyển đổi object và ghi trường. Trace của request p99 cho thấy một số request chờ database lâu; profile wall-clock có nhiều stack chờ socket read.

Nhận định đúng phải tách hai vấn đề:

- Serializer là ứng viên giảm CPU trên mỗi request.
- Database wait đang góp phần vào tail latency.

Tối ưu serializer có thể giảm CPU nhưng không nhất thiết giải quyết p99 nếu request chậm chủ yếu do DB. Cần đo riêng thời gian DB, connection pool wait và số query của request chậm.

Giả sử sau tối ưu serializer:

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Throughput | 300 request/giây | 300 request/giây |
| CPU time/request | 5 ms | 4 ms |
| CPU demand | 1,5 core | 1,2 core |
| p50 latency | 45 ms | 42 ms |
| p95 latency | 150 ms | 145 ms |
| p99 latency | 280 ms | 275 ms |
| Tỷ lệ lỗi | 0,05% | 0,05% |

Các số liệu giả định cho thấy CPU/work giảm 20%, còn p99 chỉ cải thiện nhẹ. Đây vẫn có thể là tối ưu có giá trị về capacity, nhưng chưa đủ để kết luận đã xử lý nguyên nhân tail latency. Cần tiếp tục điều tra DB wait và các request thuộc p99.

## 11. Ví dụ: CPU thấp nhưng p99 vượt SLO

Giả sử service nhận 180 request/giây, CPU utilization chỉ 35%, p50 là 60 ms nhưng p99 tăng lên 1,2 giây. CPU profile không có phương thức nào chiếm ưu thế.

Các số liệu bổ sung cho thấy:

- Thời gian chờ connection pool p99 là 800 ms.
- Số kết nối đang được mượn thường xuyên chạm max pool.
- Thread dump có nhiều request thread chờ lấy connection.
- Thời gian query thực tế ở DB chỉ khoảng 70 ms.

CPU profile không thể chỉ ra thời gian request nằm chờ pool vì thread không thực thi CPU trong khoảng đó. Hướng xử lý cần xem thời gian giữ connection, transaction mở quá lâu, số worker đồng thời và giới hạn pool. Tăng CPU limit không giải quyết được nguyên nhân.

Ví dụ này cho thấy phải dùng loại profile và metric tương ứng với loại thời gian đang chiếm latency.

## 12. Tiêu chí kết luận sau khi đối chiếu

Một báo cáo chẩn đoán nên kết luận ở mức mà bằng chứng hỗ trợ:

| Kết luận | Bằng chứng cần có |
|---|---|
| Một nhánh code là hot path | CPU profile lặp lại cho thấy self/total time cao trong workload đại diện |
| Chi phí trên mỗi request tăng | CPU time/work tăng sau khi chuẩn hóa throughput và workload mix |
| CPU đang gây latency | CPU gần giới hạn, runnable/queue tăng và latency tương quan theo tải |
| Latency do chờ phụ thuộc ngoài | Trace/wall-clock profile cho thấy external wait chiếm phần lớn thời gian |
| Lock gây contention | Lock profile hoặc thread state cho thấy nhiều thread chờ cùng điểm đồng bộ |
| GC góp phần vào tail latency | GC pause/safepoint trùng với các đợt latency tăng và có số liệu hỗ trợ |
| Container throttling góp phần gây chậm | Throttling tăng cùng runnable delay và latency dưới quota |
| Tối ưu cải thiện hiệu quả | CPU/work giảm trong điều kiện tương đương, throughput giữ mục tiêu và guardrail đạt |

Tránh kết luận “CPU là nguyên nhân” chỉ từ việc CPU utilization cao cùng lúc latency tăng. Cần kiểm tra tương quan theo thời gian, theo nhóm request và qua một phép thử có kiểm soát nếu có thể.

## 13. Những sai lầm thường gặp

- **Đọc tỷ lệ flame graph như tỷ lệ latency:** CPU sample chỉ đại diện cho thời gian chạy trên CPU.
- **Chỉ xem khung rộng nhất:** bỏ qua self time, call tree và số lần gọi.
- **So sánh profile khác thời lượng hoặc sampling interval:** tỷ lệ mẫu không còn cùng điều kiện.
- **Không ghi workload mix:** một profile khác có thể chỉ do endpoint hoặc payload thay đổi.
- **Chỉ nhìn CPU utilization:** bỏ qua CPU time trên mỗi đơn vị và throughput.
- **Dùng throughput thay arrival rate mà không xem backlog:** queue có thể tăng dù throughput ổn định.
- **Dùng tải đóng để kết luận capacity cho tải mở:** tốc độ phát sinh tự giảm khi request chậm.
- **Chỉ xem latency trung bình:** p99 có thể vi phạm trong khi trung bình ổn định.
- **Gộp p95 của nhiều instance bằng phép lấy trung bình:** tạo phân vị sai.
- **Tối ưu hot method dù request đang chờ I/O:** không giải quyết phần thời gian chiếm latency.
- **Bỏ qua CPU throttling:** nhầm giới hạn container với code chậm.
- **Bỏ qua GC và allocation:** không nhìn thấy chi phí gián tiếp lên latency.
- **Profile trong lúc warm-up rồi so với steady-state:** kết quả không cùng pha hoạt động.
- **Kết luận nhân quả từ một lần đo:** bỏ qua nhiễu và biến động môi trường.

## 14. Checklist thực hiện một phiên chẩn đoán

- [ ] Đã xác định endpoint/nhóm công việc và cửa sổ SLO bị ảnh hưởng.
- [ ] Có p50, p95, p99, throughput, lỗi và arrival rate trong cùng cửa sổ.
- [ ] Đã ghi workload mix, payload, concurrency, retry và queue depth.
- [ ] Đã xác minh CPU quota/limit, throttling và số CPU JVM nhìn thấy.
- [ ] Đã chọn CPU, wall-clock, allocation hoặc lock profile đúng với giả thuyết.
- [ ] Đã ghi thời lượng capture, sampling/event settings và phạm vi thread.
- [ ] Đã warm-up nếu mục tiêu là steady-state.
- [ ] Đã đọc self time, total time và call tree của nhánh nóng.
- [ ] Đã chuẩn hóa CPU time trên mỗi đơn vị hoàn tất.
- [ ] Đã đối chiếu trace, queue wait, external wait, GC và pool khi latency cao.
- [ ] Đã phân tích riêng tail latency nếu p99 xấu nhưng p50 ổn định.
- [ ] Đã kiểm tra workload và môi trường tương đương khi so sánh trước/sau.
- [ ] Đã xác nhận throughput, latency, lỗi và các guardrail sau thay đổi.
- [ ] Đã lưu profile, cấu hình capture, dashboard và kết luận có phạm vi rõ ràng.

Profiling chỉ trở thành bằng chứng hữu ích khi được đọc cùng tải và mục tiêu latency. Profile cho biết CPU chạy ở đâu; workload cho biết công việc nào tạo ra chi phí; latency và tracing cho biết người gọi đang chờ ở đâu. Kết hợp ba góc nhìn này giúp chọn đúng hướng tối ưu, phân biệt nút thắt CPU với nút thắt chờ đợi và xác nhận cải thiện bằng số liệu có thể so sánh.
