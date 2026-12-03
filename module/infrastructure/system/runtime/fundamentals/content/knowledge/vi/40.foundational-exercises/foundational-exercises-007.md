# So sánh công việc thiên về CPU với công việc chờ I/O

## Mục tiêu học tập

Trong chương **Thực hành nền tảng** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài thực hành này giúp bạn:

1. Phân biệt công việc thiên về CPU (CPU-bound) với công việc thiên về I/O (I/O-bound).
2. Nhận biết phần thời gian một tác vụ thực sự dùng CPU và phần thời gian chờ tài nguyên bên ngoài.
3. Đọc các chỉ số CPU utilization, wall-clock time, CPU time, throughput, latency và I/O wait.
4. Dự đoán tác động của việc tăng số worker đối với từng loại workload.
5. Thiết kế phép đo có kiểm soát để phân loại workload thay vì suy đoán từ tên chức năng.
6. Hiểu vì sao concurrency có thể giúp che lấp thời gian chờ I/O nhưng không tự làm một phép tính tuần tự nhanh hơn.
7. Nhận biết workload hỗn hợp, bottleneck chuyển tầng và các yếu tố làm kết quả benchmark sai lệch.
8. Thực hiện bài tập đọc số liệu, tính toán và đề xuất cấu hình phù hợp.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. CPU-bound và I/O-bound mô tả đặc điểm công việc khi chương trình chạy. Chúng áp dụng cho CLI, desktop app, service, worker, job tự động, hệ thống nhúng và phần mềm trên nhiều runtime khác nhau.

## 1. Bắt đầu từ câu hỏi: thời gian đang được dùng vào việc gì?

Một tác vụ có thể mất 10 giây để hoàn tất. Chỉ nhìn thời gian đó chưa cho biết chương trình đã:

- Dùng CPU gần như liên tục để tính toán.
- Chờ disk đọc dữ liệu.
- Chờ network response.
- Chờ database hoặc dịch vụ bên ngoài.
- Chờ lock, queue hoặc worker khác.
- Bị scheduler trì hoãn vì thiếu CPU.

Những tình huống này có thể có cùng wall-clock time nhưng cần cách tối ưu khác nhau.

Hai nhóm cơ bản:

- **CPU-bound:** thời gian hoàn thành chủ yếu bị giới hạn bởi năng lực tính toán của CPU hoặc một tài nguyên tính toán gần CPU.
- **I/O-bound:** thời gian hoàn thành chủ yếu bị giới hạn bởi việc chờ trao đổi dữ liệu với tài nguyên bên ngoài như disk, network, database hoặc thiết bị.

Phân loại này nói về bottleneck của một workload trong điều kiện đo cụ thể. Một chương trình có thể CPU-bound ở một mức tải và trở thành I/O-bound ở mức tải khác.

## 2. Công việc CPU-bound

Một workload CPU-bound dành phần lớn thời gian thực thi cho các phép tính hoặc xử lý dữ liệu trên CPU.

Ví dụ:

- Nén hoặc giải nén dữ liệu.
- Mã hóa, băm hoặc kiểm tra chữ ký.
- Xử lý ảnh, âm thanh hoặc video.
- Mô phỏng số và tính toán khoa học.
- Parse hoặc biến đổi cấu trúc dữ liệu lớn khi chi phí tính toán chiếm ưu thế.
- Tìm kiếm, sắp xếp hoặc tính toán trên tập dữ liệu trong memory.
- Render hoặc xử lý hình học.

### Dấu hiệu thường gặp

- CPU utilization của process hoặc các core liên quan cao trong thời gian xử lý.
- CPU time gần với wall-clock time của một tác vụ đơn lẻ khi nó chạy liên tục trên một core.
- Tăng tốc độ CPU hoặc tối ưu thuật toán có thể giảm thời gian.
- Thêm worker có thể tăng throughput nếu có nhiều phần việc độc lập và còn CPU khả dụng.
- Khi CPU đã bão hòa, thêm worker thường ít cải thiện và có thể làm hiệu năng giảm.

Đây là dấu hiệu định hướng. CPU utilization thấp không tự động chứng minh workload I/O-bound; process có thể đang chờ lock, scheduler, memory hoặc một dependency khác.

## 3. Công việc I/O-bound

Một workload I/O-bound dành phần đáng kể thời gian chờ dữ liệu được đọc, ghi, gửi hoặc nhận từ một hệ thống khác.

Ví dụ:

- Đọc file từ disk hoặc network filesystem.
- Gửi request tới HTTP API và chờ response.
- Truy vấn database.
- Nhận message từ queue.
- Ghi dữ liệu tới object storage.
- Chờ thiết bị hoặc peripheral hoàn tất thao tác.
- Chờ socket có dữ liệu hoặc chờ một remote service.

### Dấu hiệu thường gặp

- Wall-clock time cao nhưng CPU time của tác vụ thấp hơn đáng kể.
- Thread có thể ở trạng thái blocked hoặc waiting.
- Trace cho thấy phần lớn thời gian nằm giữa thời điểm gửi request và nhận completion.
- Thêm concurrency có thể tăng throughput bằng cách xử lý công việc khác trong lúc một operation chờ.
- Tăng concurrency quá mức có thể làm dependency quá tải, queue dài và latency tăng.

Không phải mọi lần chờ đều là I/O. Chờ mutex, condition variable hoặc CPU scheduler cũng làm thread không chạy, nhưng nguyên nhân và cách xử lý khác với disk/network I/O.

## 4. So sánh hai loại workload

| Khía cạnh | CPU-bound | I/O-bound |
| --- | --- | --- |
| Bottleneck thường gặp | Năng lực tính toán | Tốc độ hoặc khả năng đáp ứng của I/O/dependency |
| Hoạt động chính | Thực thi instruction và xử lý dữ liệu | Gửi/nhận dữ liệu rồi chờ completion |
| CPU utilization | Thường cao khi chạy đơn lẻ và không bị giới hạn khác | Có thể thấp trong lúc chờ |
| CPU time so với wall time | Có thể gần nhau cho tác vụ chạy liên tục trên một core | Thường thấp hơn wall time rõ rệt |
| Tăng worker | Có lợi tới giới hạn CPU và mức song song | Có thể che lấp thời gian chờ, tới giới hạn dependency |
| Tối ưu thường xem xét | Thuật toán, vectorization, locality, parallelism | Batching, connection reuse, async I/O, latency và concurrency |
| Rủi ro khi tăng worker | Oversubscription, cache contention, CPU scheduling | Quá tải server, pool cạn, rate limit, queue tăng |

Đây là hai đầu của một phổ. Nhiều workload thực tế là hỗn hợp và thay đổi theo dữ liệu, tải, cache hoặc cấu hình.

## 5. Phân biệt CPU time và wall-clock time

Hai phép đo cơ bản:

- **Wall-clock time:** thời gian thực tế trôi qua từ lúc bắt đầu đến lúc kết thúc.
- **CPU time:** tổng thời gian CPU thực sự thực thi cho process hoặc thread được đo.

Ví dụ, một tác vụ bắt đầu lúc 10:00:00 và kết thúc lúc 10:00:05 có wall-clock time là 5 giây. Nếu thread chỉ dùng CPU 0,4 giây và chờ network trong phần còn lại, CPU time có thể gần 0,4 giây.

### Ví dụ đơn giản

~~~text
Task starts
  CPU work:       100 ms
  Wait for disk:  700 ms
  CPU work:        50 ms
  Wait for API:   900 ms
  CPU work:       250 ms
Task completes

Wall-clock time: about 2,000 ms
CPU time:           400 ms
~~~

Tác vụ này có nhiều thời gian chờ hơn thời gian CPU thực thi. Tuy nhiên, cần kiểm tra trace để biết thời gian chờ thực sự là disk/API hay một trạng thái chờ khác.

### CPU time có thể lớn hơn wall time

Với process đa luồng, CPU time được cộng từ nhiều thread. Nếu 4 thread cùng chạy CPU trong 1 giây, process có thể tiêu thụ gần 4 CPU-seconds trong khoảng 1 wall-clock second.

Do đó, không so sánh CPU time của toàn process với wall time như thể chúng luôn cùng một đơn vị phạm vi. Cần ghi rõ đang đo process, thread hay một operation cụ thể.

## 6. CPU utilization nói lên điều gì?

CPU utilization biểu thị mức độ CPU đang bận trong một khoảng đo và phạm vi được chọn.

- Process utilization có thể phản ánh tổng CPU time của process.
- Core utilization cho biết từng logical CPU bận ở mức nào.
- System utilization bao gồm nhiều process và công việc kernel.
- Container CPU usage có thể được chuẩn hóa theo quota hoặc CPU được cấp.

Một process đơn luồng chạy liên tục có thể dùng gần một logical CPU, trong khi biểu đồ toàn máy chỉ hiển thị một phần nhỏ nếu máy có nhiều core.

### Không đọc CPU utilization một mình

CPU cao có thể là:

- Tính toán hữu ích.
- Busy-wait.
- Retry loop.
- Garbage collection.
- Context switching hoặc runtime overhead.
- Mã xử lý lặp lại không cần thiết.

CPU thấp có thể là:

- Chờ network/disk/database.
- Chờ lock hoặc queue.
- Bị giới hạn bởi scheduler.
- Chờ thiết bị.
- Process đang idle vì không có công việc.

Hãy kết hợp CPU utilization với CPU time, wall-clock time, thread state, throughput và trace.

## 7. Một phép đo đầu tiên để phân loại workload

Giả sử có một tác vụ xử lý 100 đơn vị dữ liệu. Bạn đo:

- Wall-clock duration.
- CPU time.
- Số operation I/O.
- Thời gian chờ dependency.
- Throughput.

Một tỷ lệ tham khảo cho tác vụ đơn:

\[
CPU\ ratio = \frac{CPU\ time}{Wall\text{-}clock\ time}
\]

Ví dụ:

- CPU time 4 giây, wall time 5 giây: CPU ratio khoảng 0,8.
- CPU time 0,5 giây, wall time 5 giây: CPU ratio khoảng 0,1.

Tỷ lệ cao gợi ý công việc CPU-bound hơn; tỷ lệ thấp gợi ý có nhiều thời gian không chạy trên CPU. Nhưng tỷ lệ thấp không xác định được nguyên nhân chờ. Cần thêm thread state hoặc event trace để phân biệt I/O, lock, queue và scheduler delay.

Với process nhiều thread, CPU time có thể được cộng dồn vượt wall time. Khi đó ratio có thể lớn hơn 1; hãy dùng đúng phạm vi đo và không diễn giải nó như tỷ lệ phần trăm thời gian của một thread.

## 8. Thí nghiệm 1 — So sánh một phép tính với một thao tác chờ

Mục tiêu là quan sát khác biệt giữa một công việc chủ yếu dùng CPU và một công việc chủ yếu chờ I/O.

### Chuẩn bị

Chọn môi trường thử nghiệm có thể đo:

- Một phép tính lặp đủ lâu để quan sát CPU usage.
- Một thao tác đọc file hoặc gọi test endpoint có độ trễ được kiểm soát.
- Cùng cách ghi nhận start/end timestamp.
- Không chạy tải nền lớn nếu không cần thiết.

Không cần dùng một ngôn ngữ cụ thể. Có thể dùng bất kỳ công cụ hoặc chương trình nào có thể thực hiện hai loại operation.

### Quy trình

1. Chạy phép tính CPU với một worker.
2. Ghi wall time, CPU time và CPU utilization.
3. Chạy thao tác I/O với cùng số lần lặp.
4. Ghi wall time, CPU time và thời gian chờ.
5. Lặp lại nhiều lần để giảm ảnh hưởng của cache, background load và biến thiên hệ thống.
6. So sánh dữ liệu thay vì chỉ dựa vào cảm giác chương trình nhanh/chậm.

### Kết quả cần quan sát

| Chỉ số | Phép tính CPU | Thao tác I/O |
| --- | --- | --- |
| Wall time | Ghi kết quả đo | Ghi kết quả đo |
| CPU time | Ghi kết quả đo | Ghi kết quả đo |
| CPU utilization | Ghi trong cửa sổ đo | Ghi trong cửa sổ đo |
| I/O wait/dependency duration | Không đáng kể nếu phép tính nằm trong memory | Ghi thời gian chờ thực tế |
| Throughput | Số phép tính/giây | Số operation hoàn tất/giây |

Không dùng một file cache sẵn có để kết luận về disk I/O vật lý nếu hệ điều hành đang phục vụ dữ liệu từ page cache. Hãy xác định bạn đang đo filesystem API, page cache hay thiết bị lưu trữ thực tế.

## 9. Thí nghiệm 2 — Tăng số worker cho CPU-bound workload

Giả sử một tập dữ liệu có thể chia thành các phần độc lập. Mỗi worker tính toán trên một phần rồi trả kết quả.

~~~mermaid
flowchart TD
    A["Dataset"] --> B["Chia thành partition"]
    B --> C["Worker pool"]
    C --> D["Worker 1"]
    C --> E["Worker 2"]
    C --> F["Worker N"]
    D --> G["Tổng hợp kết quả"]
    E --> G
    F --> G
~~~

### Cách thử

Chạy cùng workload với các mức worker:

- 1 worker.
- 2 workers.
- 4 workers.
- 8 workers.
- Một mức cao hơn nếu tài nguyên cho phép.

Ghi lại:

- Tổng wall-clock time.
- CPU time của process.
- Throughput.
- CPU utilization theo core.
- Context switch.
- Memory usage.
- Kết quả đầu ra có giống nhau không.

### Kỳ vọng

Nếu workload CPU-bound và phần việc độc lập:

- Throughput có thể tăng khi worker count tăng.
- CPU utilization có thể trải trên nhiều core hơn.
- Tốc độ cải thiện sẽ giảm dần khi chạm giới hạn CPU hoặc bottleneck khác.
- Worker quá nhiều có thể làm context switch, memory usage và contention tăng.

Nếu kết quả không tăng tốc, hãy kiểm tra phần tuần tự, lock, memory bandwidth, workload partition và CPU quota trước khi kết luận runtime không hỗ trợ parallelism.

## 10. Thí nghiệm 3 — Tăng concurrency cho I/O-bound workload

Giả sử mỗi operation gửi request tới một test endpoint và mất phần lớn thời gian chờ response.

~~~mermaid
flowchart TD
    A["Nhiều request"] --> B["Bounded concurrency"]
    B --> C["Operation 1"]
    B --> D["Operation 2"]
    B --> E["Operation N"]
    C --> F["Chờ response"]
    D --> F
    E --> F
    F --> G["Nhận completion"]
    G --> H["Tổng hợp kết quả"]
~~~

### Cách thử

Giữ nguyên tổng số operation, thay đổi mức concurrency:

- 1 operation tại một thời điểm.
- 2 operation đồng thời.
- 5 operation đồng thời.
- 10 operation đồng thời.
- Mức cao hơn trong giới hạn test endpoint.

Ghi lại:

- Tổng wall-clock time.
- Throughput.
- p50, p95 và p99 latency.
- CPU utilization.
- Số operation đang pending.
- Queue depth.
- Error, timeout và retry count.
- Connection pool utilization hoặc rate-limit response nếu có.

### Kỳ vọng

Khi endpoint có capacity còn dư, concurrency có thể giúp che lấp thời gian chờ và tăng throughput. Khi endpoint đạt giới hạn, thêm concurrency có thể làm latency tăng, retry nhiều hơn hoặc tạo lỗi.

Không tạo tải thử nghiệm không kiểm soát lên production. Dùng test endpoint, quota được cấp và giới hạn rõ ràng.

## 11. Đọc số liệu: CPU-bound hay I/O-bound?

Bảng dưới đây là dữ liệu giả định để luyện phân tích. Mỗi dòng đại diện một workload đo trong cùng một cửa sổ 10 giây.

| Workload | CPU time | Wall time | CPU utilization trung bình | Quan sát thêm |
| --- | ---: | ---: | ---: | --- |
| A | 9,2 s | 10 s | 92% của một core | Ít I/O, thread thường running |
| B | 1,1 s | 10 s | 11% của một core | Trace cho thấy chờ API khoảng 8 s |
| C | 5,0 s | 10 s | 50% của một core | Chờ lock và queue khoảng 4 s |
| D | 16 s | 10 s | 160% của một core | Hai thread CPU chạy song song một phần |

### Phân tích

- **A:** có dấu hiệu CPU-bound rõ rệt trong điều kiện đo.
- **B:** có dấu hiệu I/O-bound do trace cho thấy thời gian chờ API chiếm phần lớn.
- **C:** CPU không bận nhiều nhưng chưa đủ căn cứ gọi là I/O-bound; phần lớn thời gian là chờ lock/queue.
- **D:** process dùng nhiều hơn một CPU core trung bình; CPU time cộng từ nhiều thread có thể vượt wall time.

Điểm quan trọng: CPU time thấp chỉ cho biết process không thực thi CPU trong phần lớn thời gian. Cần xác định nó đang chờ gì trước khi chọn cách tối ưu.

## 12. Bài tập 1 — Phân loại workload

Đọc các tình huống và phân loại chúng là CPU-bound, I/O-bound hay mixed/khác. Ghi thêm dữ liệu nào cần thu thập để xác nhận.

**Tình huống A:** Một chương trình mã hóa một tập dữ liệu lớn trong memory. CPU utilization của một core gần 100%, không có network hoặc disk operation trong vòng lặp chính.

**Tình huống B:** Một service nhận request, gọi database, chờ kết quả rồi trả response. CPU time của request thấp hơn nhiều so với wall time.

**Tình huống C:** Một chương trình đọc file lớn, parse dữ liệu và tính toán trên từng record. Disk read và CPU processing đều chiếm thời gian đáng kể.

**Tình huống D:** Worker không dùng CPU nhiều nhưng chờ một mutex được giữ bởi thread khác.

**Tình huống E:** Một pipeline gửi request tới nhiều API, sau đó thực hiện nén và tổng hợp kết quả.

**Câu hỏi bổ sung:** Có thể phân loại một chương trình duy nhất cho mọi môi trường hay không? Vì sao?

## 13. Bài tập 2 — Tính CPU ratio

Một operation được đo ba lần:

| Lần đo | CPU time | Wall-clock time |
| --- | ---: | ---: |
| 1 | 800 ms | 1.000 ms |
| 2 | 120 ms | 1.000 ms |
| 3 | 1.500 ms | 1.000 ms |

Hãy tính CPU ratio theo công thức CPU time chia wall-clock time và trả lời:

1. Lần đo nào có tỷ lệ CPU cao nhất?
2. Lần đo nào có dấu hiệu chờ nhiều hơn?
3. Vì sao lần 3 có ratio lớn hơn 1?
4. Có thể kết luận lần 2 là network-bound chỉ từ hai con số không?

Ghi nhớ: lần 3 có thể là process đa luồng, với CPU time cộng từ nhiều thread. Nếu số liệu thuộc một thread đơn lẻ, cần xem lại cách đo hoặc phạm vi.

## 14. Bài tập 3 — Phân tích ảnh hưởng của worker count

Một workload CPU-bound được chạy với các mức worker sau:

| Worker | Throughput | CPU utilization toàn process | p95 latency |
| ---: | ---: | ---: | ---: |
| 1 | 100 đơn vị/s | 95% của một core | 10 ms |
| 2 | 185 đơn vị/s | 190% | 11 ms |
| 4 | 340 đơn vị/s | 380% | 13 ms |
| 8 | 360 đơn vị/s | 395% | 25 ms |
| 16 | 355 đơn vị/s | 400% | 48 ms |

Trả lời:

1. Mức worker nào có throughput cao nhất?
2. Từ 4 lên 8 worker, throughput cải thiện bao nhiêu phần trăm?
3. Từ 8 lên 16 worker, throughput thay đổi ra sao?
4. Mức worker nào có vẻ cân bằng tốt hơn nếu latency cũng quan trọng?
5. Cần xem thêm metric nào để giải thích plateau?

Không có một đáp án cấu hình duy nhất nếu chưa biết SLA. Mục tiêu bài tập là nhận ra điểm lợi ích biên giảm và latency bắt đầu xấu đi.

## 15. Bài tập 4 — Phân tích concurrency của I/O

Một job cần gửi tổng cộng 100 request tới test service. Dữ liệu đo:

| Concurrency | Tổng thời gian | Throughput | p95 latency | Error rate |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 20 s | 5 req/s | 210 ms | 0% |
| 5 | 5 s | 20 req/s | 240 ms | 0% |
| 10 | 3 s | 33 req/s | 420 ms | 0% |
| 25 | 2,8 s | 36 req/s | 1.100 ms | 4% |
| 50 | 4 s | 25 req/s | 2.000 ms | 18% |

Trả lời:

1. Concurrency nào cho tổng thời gian thấp nhất?
2. Vì sao concurrency 50 chậm hơn concurrency 25?
3. Nếu yêu cầu p95 dưới 500 ms và error rate bằng 0%, mức nào đáp ứng dữ liệu mẫu?
4. Có nên chọn concurrency 25 chỉ vì tổng thời gian thấp nhất không?
5. Cần kiểm tra gì ở phía test service?

## 16. Bài tập 5 — Workload hỗn hợp

Một request thực hiện:

1. Nhận payload qua network.
2. Đọc metadata từ database.
3. Giải mã và biến đổi dữ liệu trong CPU.
4. Ghi kết quả ra object storage.
5. Trả response.

Hãy:

- Phân loại từng giai đoạn.
- Chỉ ra metric cần đo cho từng giai đoạn.
- Vẽ timeline start/end.
- Nêu cách xác định giai đoạn nào nằm trên critical path.
- Đề xuất cách tối ưu nếu CPU processing chiếm 70% latency.
- Đề xuất cách tối ưu nếu database và object storage chiếm 80% latency.

Không gán nhãn toàn bộ request chỉ từ một giai đoạn. Một request có thể chuyển bottleneck theo kích thước payload hoặc trạng thái cache.

## 17. Bài tập 6 — Chẩn đoán CPU thấp nhưng hệ thống chậm

Một service có các số liệu:

- CPU utilization toàn process: 18%.
- p95 latency: 2,4 giây.
- Queue depth tăng liên tục.
- Database pool sử dụng 100% connection.
- Database query latency tăng.
- Số worker được tăng từ 8 lên 64 trong lần triển khai gần nhất.

Hãy trả lời:

1. Có đủ căn cứ gọi workload là CPU-bound không?
2. Bottleneck có khả năng nằm ở đâu?
3. Vì sao tăng worker có thể làm tình trạng nặng hơn?
4. Nên kiểm tra metric nào trước?
5. Đề xuất một thay đổi an toàn để thử ở staging.

## 18. Bài tập 7 — Thiết kế phép đo có kiểm soát

Hãy thiết kế một thí nghiệm để xác định một chương trình xử lý file đang CPU-bound hay I/O-bound.

Bản kế hoạch cần ghi:

- Artifact và phiên bản.
- Kích thước, định dạng và nguồn dữ liệu.
- Cách kiểm soát page cache nếu mục tiêu là disk I/O.
- CPU time và wall time.
- Disk throughput, I/O wait hoặc file read duration.
- CPU utilization.
- Warm-up và số lần lặp.
- Background load cần kiểm soát.
- Điều kiện dừng và cách lưu kết quả.

### Gợi ý thiết kế

Chạy hai trường hợp:

- File được đọc từ storage trong điều kiện được mô tả rõ.
- Dữ liệu đã nằm trong memory hoặc cache để giảm ảnh hưởng storage.

Nếu thời gian giảm mạnh khi không còn chờ storage, I/O có khả năng là bottleneck. Nếu CPU time vẫn chiếm phần lớn và wall time ít thay đổi, xử lý tính toán có thể là bottleneck.

Không dùng thao tác xóa cache hệ thống trên máy dùng chung hoặc production chỉ để tạo benchmark. Chọn môi trường test và cách kiểm soát cache an toàn.

## 19. Bài tập 8 — Chọn hướng tối ưu

Với mỗi dấu hiệu, chọn một hoặc nhiều hướng điều tra phù hợp:

| Dấu hiệu | Hướng điều tra ban đầu |
| --- | --- |
| CPU gần bão hòa, một hàm chiếm nhiều sample | Profile CPU, tối ưu thuật toán hoặc data locality |
| CPU thấp, network call chiếm phần lớn duration | Đo dependency latency, connection reuse và concurrency |
| CPU thấp, lock wait cao | Xem critical section, lock ownership và contention |
| CPU cao, throughput không tăng khi thêm worker | Xem oversubscription, phần tuần tự và memory bandwidth |
| Disk throughput thấp nhưng read duration cao | Kiểm tra storage latency, queue và access pattern |
| Queue tăng, dependency pool đầy | Admission control, pool capacity và dependency bottleneck |
| CPU cao do retry loop | Kiểm tra error handling, backoff và retry policy |
| p99 tăng mạnh khi concurrency tăng | Xem queueing, tail latency và rate limit |

Giải thích vì sao mỗi hướng phù hợp. Một dấu hiệu đơn lẻ không đủ để chứng minh nguyên nhân.

## 20. Bài tập 9 — Đọc trace theo giai đoạn

Một request có timeline giả định:

~~~text
0 ms     Request received
10 ms    Queue wait begins
110 ms   Worker starts
130 ms   Database call starts
430 ms   Database call ends
440 ms   CPU transform starts
540 ms   CPU transform ends
550 ms   Object storage write starts
1,050 ms Object storage write ends
1,060 ms Response sent
~~~

Trả lời:

1. Tổng wall-clock time là bao nhiêu?
2. Queue wait kéo dài bao lâu?
3. Database call kéo dài bao lâu?
4. CPU transform kéo dài bao lâu?
5. Object storage write kéo dài bao lâu?
6. Giai đoạn nào chiếm thời gian lớn nhất?
7. Nếu CPU transform được tối ưu nhanh gấp đôi, tổng latency giảm tối đa bao nhiêu theo timeline này?
8. Có thể giảm latency bằng cách chạy database call và CPU transform song song không? Điều kiện nào phải đúng?

## 21. Bài tập 10 — Nhận biết kết luận chưa đủ bằng chứng

Đánh giá từng nhận định là hợp lý, chưa đủ bằng chứng hay sai:

1. “CPU utilization thấp nên chắc chắn chương trình đang chờ disk.”
2. “CPU time thấp hơn wall time đáng kể, và trace cho thấy request chờ API; workload có phần I/O-bound.”
3. “Tăng worker làm throughput tăng nên cứ tăng tiếp.”
4. “CPU time của process có thể lớn hơn wall time khi nhiều thread chạy song song.”
5. “Một chương trình có thể vừa CPU-bound vừa I/O-bound ở các giai đoạn khác nhau.”
6. “Nếu disk cache đang phục vụ dữ liệu, phép đo file read không nhất thiết phản ánh tốc độ storage vật lý.”
7. “CPU thấp và latency cao có thể do lock contention hoặc queueing.”

Giải thích bằng chứng còn thiếu hoặc điều kiện khiến nhận định đúng.

## 22. Bảng dữ liệu tổng hợp để thực hành

Sử dụng bảng sau để tự phân loại và đề xuất bước tiếp theo:

| Case | CPU time | Wall time | CPU usage | Wait/trace | Worker |
| --- | ---: | ---: | ---: | --- | ---: |
| P1 | 8,8 s | 10 s | 88% của một core | I/O thấp | 1 |
| P2 | 0,7 s | 10 s | 7% của một core | API wait 8,5 s | 1 |
| P3 | 3,5 s | 10 s | 35% của một core | Lock wait 5 s | 8 |
| P4 | 22 s | 10 s | 220% của một core | Hai core hoạt động | 4 |
| P5 | 4,0 s | 10 s | 40% của một core | Disk wait 4 s, parse CPU 3 s | 2 |
| P6 | 0,9 s | 10 s | 9% của một core | Queue wait 7 s, API wait 2 s | 64 |

Với mỗi case:

- Phân loại sơ bộ.
- Xác định điều chưa biết.
- Chọn một công cụ hoặc metric bổ sung.
- Đề xuất một thay đổi có thể kiểm chứng.
- Nêu rủi ro nếu chỉ tăng worker.

## 23. Đáp án gợi ý — Bài tập phân loại

**Bài tập 1:**

- A: CPU-bound. Xác nhận bằng CPU profile, CPU time và số mẫu trong vùng tính toán.
- B: I/O-bound nếu trace xác nhận thời gian chờ database/API chiếm phần lớn.
- C: Mixed. Cần tách disk read duration và CPU parse/process duration.
- D: Không nên gọi là I/O-bound. Đây là synchronization/lock-bound hoặc contention-bound.
- E: Mixed. Network wait và CPU compression/aggregation cùng đóng góp.
- Không nên gán nhãn cố định cho toàn chương trình; workload và môi trường có thể làm bottleneck thay đổi.

**Bài tập 2:**

- Lần 1: 800/1.000 = 0,8.
- Lần 2: 120/1.000 = 0,12.
- Lần 3: 1.500/1.000 = 1,5.
- Lần 1 có CPU ratio cao nhất trong hai trường hợp đầu; lần 3 có ratio cao nhất tổng thể.
- Lần 2 có phần thời gian không chạy CPU lớn hơn, nhưng chưa biết đó là network, disk, lock hay queue.
- Lần 3 có thể cộng CPU time của nhiều thread chạy đồng thời.

**Bài tập 3:**

- Throughput cao nhất là 8 worker với 360 đơn vị/giây.
- Từ 4 lên 8: tăng 20 đơn vị/giây, tương đương khoảng 5,9%.
- Từ 8 lên 16: giảm 5 đơn vị/giây, khoảng 1,4%.
- Nếu latency quan trọng, 4 worker có thể là lựa chọn cân bằng hơn: throughput chỉ thấp hơn khoảng 5,6% so với mức cao nhất nhưng p95 thấp hơn đáng kể.
- Cần xem context switch, lock wait, memory bandwidth, queue và CPU quota để giải thích plateau.

## 24. Đáp án gợi ý — Bài tập concurrency và trace

**Bài tập 4:**

- Tổng thời gian thấp nhất trong bảng là concurrency 25.
- Concurrency 50 có thể làm endpoint quá tải, gây queueing, rate limit, retry hoặc connection contention.
- Nếu yêu cầu p95 dưới 500 ms và error rate 0%, concurrency 10 đáp ứng bảng mẫu.
- Không chọn 25 chỉ vì tổng thời gian thấp nhất; nó có p95 1.100 ms và error rate 4%.
- Cần xem server CPU, queue, rate limit, connection count, server-side latency và retry.

**Bài tập 5:**

- Network receive, database read và object storage write là các giai đoạn I/O.
- Decode/transform là giai đoạn CPU.
- Cần ghi start/end cho từng giai đoạn và correlation ID.
- Critical path là chuỗi phụ thuộc quyết định response; nếu các giai đoạn chạy tuần tự như mô tả, chúng cùng nằm trên đường hoàn tất.
- Nếu CPU chiếm 70%, profile và tối ưu transform, thuật toán, batching hoặc parallelism an toàn.
- Nếu I/O chiếm 80%, kiểm tra latency dependency, connection reuse, batch, async I/O và khả năng overlap mà không quá tải dependency.

**Bài tập 6:**

- Không có dấu hiệu CPU-bound rõ; CPU usage thấp và pool đầy.
- Bottleneck có khả năng ở database pool/database hoặc queue phía trước.
- Tăng worker làm nhiều request cùng chờ connection, tăng queue và áp lực database.
- Kiểm tra pool wait duration, active/idle connection, query latency, queue depth, retry và database saturation.
- Thử giảm concurrency hoặc giới hạn admission ở staging, đồng thời đo lại latency và throughput.

**Bài tập 7:**

- Cố định artifact, file và cấu hình.
- Đo wall time, CPU time, disk I/O throughput, read latency và CPU utilization.
- So sánh lần đọc từ storage với dữ liệu đã ở memory/cache trong môi trường kiểm soát.
- Lặp lại, tách warm-up và ghi background load.
- Không xóa cache hệ thống trên máy dùng chung.

**Bài tập 8:**

- CPU hotspot: bắt đầu bằng CPU sampling/profile và kiểm tra thuật toán.
- Network wait: event trace, dependency latency, connection reuse.
- Lock wait: lock profiling và phân tích critical section.
- CPU saturation: xem serial fraction, oversubscription và memory.
- Disk read chậm: storage latency, queue và access pattern.
- Queue/pool đầy: kiểm soát admission, pool và capacity dependency.
- Retry loop: error classification, backoff và retry budget.
- p99 tăng: queueing, contention và rate limit.

**Bài tập 9:**

- Tổng wall time: 1.060 ms.
- Queue wait: 100 ms.
- Database: 300 ms.
- CPU transform: 100 ms.
- Object storage: 500 ms.
- Object storage write là giai đoạn dài nhất.
- Tối ưu CPU transform nhanh gấp đôi tiết kiệm tối đa 50 ms nếu các phần khác không đổi.
- Chỉ chạy database và CPU transform song song nếu CPU transform không cần kết quả database và semantics cho phép; nếu phụ thuộc metadata từ database, chúng phải tuần tự.

## 25. Đáp án gợi ý — Bằng chứng và dữ liệu tổng hợp

**Bài tập 10:**

1. Chưa đủ bằng chứng: CPU thấp có thể do lock, queue, scheduler hoặc idle.
2. Hợp lý: trace xác nhận API wait chiếm phần lớn wall time.
3. Sai: throughput có thể đạt trần hoặc latency/error rate xấu đi.
4. Hợp lý: CPU time cộng từ nhiều thread có thể vượt wall time.
5. Hợp lý: một pipeline có thể có nhiều phase với bottleneck khác nhau.
6. Hợp lý: page cache có thể làm phép đo file read không chạm storage vật lý.
7. Hợp lý: chờ lock hoặc queue có thể làm CPU thấp và latency cao.

**Bài tập 22:**

- P1: CPU-bound; profile vùng CPU, kiểm tra thuật toán và khả năng song song.
- P2: I/O-bound theo trace API; xem dependency latency và timeout.
- P3: Lock/contention-bound; xác định owner và thời gian giữ lock.
- P4: CPU-bound đa luồng; process tiêu thụ hơn hai CPU-seconds mỗi wall second trong cửa sổ đo.
- P5: Mixed; tách disk wait và parse CPU, kiểm tra cache và pipeline overlap.
- P6: Queue/dependency-bound có khả năng cao; 64 worker không đồng nghĩa 64 request được phục vụ nhanh hơn, cần xem admission và pool.

Các phân loại này là giả thuyết ban đầu dựa trên dữ liệu minh họa. Một phép đo thực tế vẫn cần xác minh phạm vi CPU time, thread state, dependency trace và điều kiện tải.

## 26. Mẫu ghi kết quả thực hành

~~~text
Workload:
  Tên tác vụ và mô tả.

Artifact and environment:
  Version, runtime, OS, architecture, CPU quota.

Input:
  Dataset, kích thước, số operation.

Configuration:
  Worker count, concurrency, pool size, timeout.

Measurement scope:
  Process / thread / operation.

Results:
  Wall-clock time:
  CPU time:
  CPU utilization:
  Throughput:
  p50 / p95 / p99 latency:
  I/O duration / wait:
  Queue depth:
  Error and retry count:

Classification:
  CPU-bound / I/O-bound / mixed / other bottleneck.

Evidence:
  Profile, trace, log, metric.

Hypothesis:
  Cơ chế có thể giải thích kết quả.

Next experiment:
  Biến số sẽ thay đổi và kết quả dự đoán.
~~~

Hãy ghi rõ số liệu là đo trực tiếp hay ước lượng. Không so sánh kết quả nếu phạm vi đo hoặc workload khác nhau mà không nêu khác biệt.

## 27. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
| --- | --- | --- |
| CPU thấp nghĩa là I/O-bound | Có thể đang chờ lock, queue hoặc scheduler | Thu thập thread state và trace |
| CPU cao nghĩa là tính toán hữu ích | Có thể là retry loop hoặc busy-wait | Dùng CPU profile để xác định hotspot |
| File read luôn là disk I/O | Dữ liệu có thể đến từ page cache | Ghi rõ trạng thái cache và storage |
| Tăng worker luôn giảm thời gian | Dependency và CPU có giới hạn | Đo nhiều mức concurrency |
| Chỉ đo average latency | Tail latency có thể xấu đi | Theo dõi p50/p95/p99 và error rate |
| So CPU time với wall time không cùng phạm vi | Process nhiều thread cộng CPU time | Ghi rõ process/thread/operation |
| Benchmark một lần là đủ | Background load và cache gây biến thiên | Warm-up, lặp lại và báo độ phân tán |
| Gọi mọi thời gian không chạy CPU là I/O wait | Có thể là lock hoặc scheduler wait | Phân loại trạng thái chờ cụ thể |
| Chỉ tối ưu tầng đầu | Bottleneck có thể chuyển sang dependency | Đo end-to-end sau mỗi thay đổi |

## 28. Nguyên tắc thực hành

1. **Đo trước khi phân loại:** dùng CPU time, wall time, thread state và trace.
2. **Phân biệt CPU-bound với I/O-bound:** tìm giới hạn thực sự của workload.
3. **Không suy luận từ CPU utilization đơn lẻ:** CPU thấp không chỉ ra nguyên nhân chờ.
4. **Đo đúng phạm vi:** process, thread và operation có semantics khác nhau.
5. **Giữ workload ổn định:** cùng artifact, input, config và điều kiện nền.
6. **Thay đổi một biến số:** tăng worker hoặc concurrency theo từng mức.
7. **Theo dõi latency và throughput:** bao gồm p95/p99 và error rate.
8. **Xem dependency capacity:** database, API, disk và queue đều có giới hạn.
9. **Phân biệt I/O wait với lock wait:** chọn cách tối ưu đúng bottleneck.
10. **Tách workload hỗn hợp theo phase:** đo từng giai đoạn trên critical path.
11. **Kiểm soát benchmark:** warm-up, lặp lại, ghi background load và cache.
12. **Không gây tải ngoài kiểm soát:** thử nghiệm trên môi trường và quota được phép.
13. **Xác minh sau tối ưu:** đo lại end-to-end và kiểm tra tính đúng đắn kết quả.

## 29. Tóm tắt

CPU-bound và I/O-bound mô tả hai kiểu giới hạn khác nhau. CPU-bound chủ yếu cần năng lực tính toán; I/O-bound chủ yếu chờ dữ liệu hoặc completion từ tài nguyên bên ngoài. CPU time, wall-clock time, CPU utilization và trace giúp phân biệt, nhưng mỗi chỉ số riêng lẻ đều có giới hạn.

Tăng worker có thể giúp CPU-bound khi có phần việc độc lập và còn CPU khả dụng. Với I/O-bound, concurrency có thể che lấp thời gian chờ nhưng phải nằm trong capacity của dependency. Workload hỗn hợp cần được phân tích theo từng giai đoạn, vì bottleneck có thể chuyển từ CPU sang I/O, queue hoặc lock khi điều kiện thay đổi.

## 30. Ghi nhớ

Đừng phân loại workload chỉ bằng tên tác vụ hoặc một con số CPU utilization. Hãy đo **CPU time, wall-clock time, thread state, I/O duration, throughput và latency** trong cùng điều kiện. CPU-bound thường hưởng lợi từ tối ưu tính toán và parallelism có giới hạn; I/O-bound thường hưởng lợi từ concurrency, batching hoặc xử lý bất đồng bộ khi dependency còn capacity.

Nếu CPU thấp nhưng hệ thống chậm, hãy tìm xem chương trình đang chờ I/O, lock, queue hay scheduler. Nếu tăng worker mà throughput không tăng hoặc tail latency xấu đi, hãy kiểm tra bottleneck ở tầng dùng chung. **Phân loại bằng bằng chứng, thay đổi từng biến số và đo lại end-to-end trước khi kết luận cách tối ưu có hiệu quả.**
