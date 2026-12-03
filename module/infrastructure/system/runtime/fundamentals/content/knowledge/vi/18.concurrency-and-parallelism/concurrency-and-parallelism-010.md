# Chi phí phối hợp và giới hạn tăng tốc khi thêm tài nguyên

Chia một công việc thành nhiều phần và chạy trên nhiều CPU, lõi xử lý hoặc máy tính có thể rút ngắn thời gian hoàn thành. Tuy nhiên, mỗi phần việc cần được phân phối, phối hợp và tổng hợp. Các worker có thể phải chờ nhau tại điểm đồng bộ, trao đổi dữ liệu, tranh chấp khóa, truy cập cùng vùng nhớ hoặc chờ tài nguyên dùng chung. Khi số tài nguyên tăng, chi phí phối hợp cũng có thể tăng và phần công việc có thể chạy song song dần trở thành phần nhỏ trong tổng thời gian.

Vì vậy, **thêm tài nguyên không đồng nghĩa tốc độ tăng theo cùng tỷ lệ**. Hiệu năng phụ thuộc vào phần việc thực sự có thể chạy song song, độ dài đường phụ thuộc tuần tự, chi phí tạo và điều phối công việc, khả năng cân bằng tải, băng thông bộ nhớ và mức tranh chấp tài nguyên.

Bài học thuộc chương **Đồng thời và song song** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các nguyên lý áp dụng cho nhiều loại hệ thống: đa luồng trên một máy, nhiều CPU, GPU, worker pool, cụm máy và dịch vụ phân tán. Chi phí và giới hạn cụ thể phụ thuộc kiến trúc, hệ điều hành, runtime, dữ liệu và workload.

## 1. Phân biệt concurrency, parallelism và speedup

Ba khái niệm cần được tách rõ:

- **Concurrency (đồng thời):** hệ thống tổ chức nhiều công việc có thời gian thực hiện chồng lấn; các công việc có thể luân phiên tiến triển hoặc chờ nhau.
- **Parallelism (song song):** nhiều phần công việc thực sự được thực thi cùng lúc trên các tài nguyên xử lý khác nhau.
- **Speedup (mức tăng tốc):** tỷ lệ thời gian hoàn thành khi dùng cách thực thi tham chiếu so với thời gian khi dùng cấu hình đang xét.

Một chương trình có thể concurrency trên một CPU logic bằng cách luân phiên giữa các tác vụ, nhưng không có parallelism tại cùng thời điểm. Ngược lại, một phép tính có thể được chia thành nhiều phần chạy song song trên nhiều lõi nếu các phần đủ độc lập.

Nếu thời gian chạy trên một tài nguyên là T(1), còn thời gian chạy trên N tài nguyên là T(N), speedup được định nghĩa:

~~~text
Speedup(N) = T(1) / T(N)
~~~

Ví dụ, một công việc mất 20 giây trên một CPU và 6 giây trên bốn CPU:

~~~text
Speedup(4) = 20 / 6 = 3.33
~~~

Chương trình nhanh hơn khoảng 3,33 lần. Nó chưa đạt mức tăng tốc lý tưởng 4 lần.

### 1.1. Hiệu suất sử dụng tài nguyên

**Parallel efficiency (hiệu suất song song)** so sánh speedup thực tế với mức tăng tuyến tính lý tưởng:

~~~text
Efficiency(N) = Speedup(N) / N
~~~

Với ví dụ trên:

~~~text
Efficiency(4) = 3.33 / 4 = 0.8325
                ≈ 83.3%
~~~

Hiệu suất này mô tả mức tăng tốc tương đối so với N tài nguyên. Nó không có nghĩa mỗi CPU luôn bận đúng 83,3% thời gian; một phần thời gian có thể được dùng cho đồng bộ, chờ dữ liệu hoặc công việc điều phối.

## 2. Vì sao tăng tốc không tuyến tính?

Nếu mọi phần việc độc lập hoàn toàn, có khối lượng bằng nhau, không cần trao đổi dữ liệu và không có chi phí điều phối, N tài nguyên có thể hoàn thành công việc nhanh gần N lần. Hệ thống thực tế hiếm khi đáp ứng tất cả điều kiện đó.

Các giới hạn thường gặp:

1. **Phần tuần tự:** có bước phải chạy theo thứ tự hoặc chỉ có một luồng điều khiển thực hiện.
2. **Phụ thuộc dữ liệu:** bước sau cần kết quả từ bước trước.
3. **Đồng bộ:** worker phải chờ lock, barrier, event hoặc kết quả của worker khác.
4. **Trao đổi dữ liệu:** truyền dữ liệu giữa worker, CPU, thiết bị hoặc máy tính có chi phí.
5. **Mất cân bằng tải:** một số worker hoàn thành sớm và phải chờ worker chậm nhất.
6. **Tranh chấp tài nguyên:** nhiều worker dùng chung bộ nhớ, cache, I/O, khóa hoặc dịch vụ ngoài.
7. **Chi phí điều phối:** tạo tác vụ, đưa vào queue, lập lịch, chuyển ngữ cảnh và thu nhận kết quả.

~~~mermaid
flowchart TD
    A["Tổng thời gian của công việc"] --> B["Phần tuần tự / critical path"]
    A --> C["Phần có thể song song"]
    C --> D["Thời gian tính toán hữu ích"]
    C --> E["Phối hợp và đồng bộ"]
    C --> F["Trao đổi và di chuyển dữ liệu"]
    C --> G["Chờ do mất cân bằng hoặc tranh chấp"]
    B --> H["Thời gian hoàn thành thực tế"]
    D --> H
    E --> H
    F --> H
    G --> H
~~~

Sơ đồ phân loại các thành phần ảnh hưởng đến thời gian. Trong thực tế chúng có thể chồng lấn: một worker có thể truyền dữ liệu trong khi worker khác tính toán, nên không phải lúc nào cũng cộng cơ học từng thành phần.

## 3. Phần tuần tự và định luật Amdahl

**Amdahl's Law (định luật Amdahl)** mô tả giới hạn tăng tốc khi một phần công việc bắt buộc phải thực hiện tuần tự.

Giả sử:

- s là tỷ lệ thời gian của phần tuần tự trong cấu hình tham chiếu.
- 1 - s là tỷ lệ phần việc có thể chia đều cho N tài nguyên.
- Chi phí phối hợp và các nút thắt khác tạm thời được bỏ qua.

Khi đó, speedup lý tưởng theo mô hình Amdahl:

~~~text
Speedup(N) = 1 / (s + (1 - s) / N)
~~~

### 3.1. Ví dụ với 10% công việc tuần tự

Nếu 10% công việc không thể song song, còn 90% có thể chia cho nhiều CPU:

| Số CPU | Speedup lý tưởng theo Amdahl |
| ---: | ---: |
| 1 | 1.00x |
| 2 | 1.82x |
| 4 | 3.08x |
| 8 | 4.71x |
| 16 | 6.40x |
| 32 | 7.80x |
| Rất lớn | Tiệm cận 10.00x |

Ngay cả khi có vô hạn tài nguyên xử lý, phần tuần tự vẫn cần thời gian. Giới hạn tăng tốc tối đa trong mô hình này là:

~~~text
Maximum speedup = 1 / s
~~~

Với s = 0,1, giới hạn là 10 lần. Thêm CPU sau một mức nhất định chỉ tạo ra lợi ích rất nhỏ vì phần tuần tự đã chiếm phần lớn thời gian còn lại.

~~~mermaid
xychart-beta
    title "Speedup lý tưởng khi phần tuần tự là 10%"
    x-axis ["1", "2", "4", "8", "16", "32"]
    y-axis "Speedup" 0 --> 10
    line [1, 1.82, 3.08, 4.71, 6.40, 7.80]
~~~

Đồ thị minh họa tốc độ tăng dần chậm lại khi số CPU tăng. Đây là mô hình lý tưởng, chưa tính overhead, contention hoặc giới hạn bộ nhớ.

### 3.2. Phần tuần tự không chỉ là một đoạn code đơn lẻ

Phần tuần tự có thể xuất hiện ở nhiều vị trí:

- Khởi tạo dữ liệu và phân chia công việc.
- Đọc cấu hình hoặc chuẩn bị tài nguyên.
- Một bước tính toán có phụ thuộc tuần tự.
- Điểm tổng hợp kết quả.
- Ghi kết quả cuối cùng.
- Một khóa toàn cục buộc các worker phải lần lượt đi qua.

Ngay cả khi từng hàm riêng lẻ có thể chạy song song, một chuỗi phụ thuộc dữ liệu vẫn tạo ra đường thực thi không thể rút ngắn chỉ bằng cách thêm CPU.

### 3.3. Tối ưu phần tuần tự thường có giá trị lớn

Nếu phần tuần tự chiếm tỷ lệ cao, giảm thời gian ở phần đó có thể đem lại lợi ích lớn hơn việc tăng số worker. Ví dụ:

- Thay bước chuẩn bị dữ liệu tuần tự bằng phân vùng độc lập.
- Giảm một khóa toàn cục bằng sharding.
- Dùng cấu trúc dữ liệu cho phép tổng hợp theo cây.
- Loại bỏ bước sao chép hoặc chuyển đổi dữ liệu không cần thiết.
- Thay một phụ thuộc tuần tự bằng pipeline hoặc xử lý theo batch nếu ngữ nghĩa cho phép.

Không phải mọi phần tuần tự đều có thể loại bỏ. Một số thứ tự là yêu cầu đúng đắn của nghiệp vụ; cần phân biệt phụ thuộc thật với giới hạn do thiết kế hiện tại.

## 4. Gustafson's Law và bài toán tăng kích thước công việc

Amdahl thường xét cùng một lượng công việc rồi thêm tài nguyên. Nhưng trong thực tế, khi có nhiều tài nguyên hơn, người dùng có thể chọn giải quyết bài toán lớn hơn trong khoảng thời gian tương đương.

**Gustafson's Law (định luật Gustafson)** mô tả speedup khi kích thước phần song song tăng theo số tài nguyên, còn phần tuần tự giữ tỷ lệ hoặc thời gian tương đối theo mô hình giả định.

Một dạng biểu diễn:

~~~text
Scaled speedup(N) = N - s * (N - 1)
~~~

Trong đó s là phần tuần tự được quan sát trong thời gian chạy song song của cấu hình tham chiếu theo giả định của mô hình.

Ví dụ, nếu phần tuần tự chiếm 5% thời gian trên cấu hình đang chạy với 8 CPU:

~~~text
Scaled speedup(8) = 8 - 0.05 * 7
                  = 7.65
~~~

Kết quả cho thấy có thể xử lý bài toán lớn hơn nhiều khi tăng tài nguyên mà thời gian vẫn gần như giữ nguyên, nếu phần lớn công việc mới có thể song song.

### 4.1. Amdahl và Gustafson không mâu thuẫn

| Câu hỏi | Mô hình thường dùng |
| --- | --- |
| Giữ nguyên kích thước bài toán, thêm tài nguyên thì nhanh hơn bao nhiêu? | Amdahl |
| Tăng kích thước bài toán theo tài nguyên, có thể xử lý thêm bao nhiêu trong thời gian tương tự? | Gustafson |

Hai định luật dùng những giả định và cách diễn giải khác nhau. Chúng không phải dự báo chính xác cho mọi chương trình; cả hai đều giúp nhận diện ảnh hưởng của phần tuần tự. Chi phí phối hợp, băng thông và contention có thể làm kết quả thực tế thấp hơn.

## 5. Work, span và critical path

Một cách phân tích song song khác là nhìn vào **work** và **span** của đồ thị công việc.

- **Work (W):** tổng lượng công việc tính toán nếu cộng tất cả các thao tác, không tính việc chúng chạy đồng thời.
- **Span (S):** độ dài đường phụ thuộc dài nhất; đây là thời gian tối thiểu trong mô hình lý tưởng với số tài nguyên không giới hạn.
- **Critical path:** chuỗi thao tác phụ thuộc quyết định span.

Với P tài nguyên xử lý, thời gian hoàn thành không thể nhỏ hơn:

~~~text
T(P) >= max(W / P, S)
~~~

Giới hạn này cho thấy hai điều:

- Tài nguyên không thể xử lý tổng work nhanh hơn tốc độ W/P.
- Dù có nhiều tài nguyên, critical path vẫn phải được thực hiện theo thứ tự phụ thuộc.

Parallelism trung bình của đồ thị có thể mô tả bằng:

~~~text
Available parallelism = W / S
~~~

Nếu W/S bằng 4, đồ thị có trung bình khoảng bốn đơn vị công việc độc lập theo mô hình này. Dùng 32 CPU không thể đạt hiệu suất tuyến tính nếu đồ thị chỉ có đủ song song cho khoảng bốn CPU.

### 5.1. Ví dụ đồ thị phụ thuộc

~~~mermaid
flowchart TD
    A["Bắt đầu"] --> B["Tính A"]
    A --> C["Tính B"]
    A --> D["Tính C"]
    B --> E["Tổng hợp"]
    C --> E
    D --> E
    E --> F["Kết thúc"]
~~~

Ba phép tính B, C, D có thể chạy song song, nhưng bước tổng hợp E phải đợi cả ba. Nếu D mất thời gian lâu hơn nhiều so với B và C, nó quyết định thời điểm E có thể bắt đầu.

### 5.2. Critical path và phần việc song song dư thừa

Thêm worker chỉ hữu ích nếu có đủ công việc độc lập nằm ngoài critical path. Nếu đồ thị có một chuỗi dài và chỉ vài nhánh ngắn, nhiều CPU có thể không được sử dụng hết.

Để tăng parallelism, có thể tìm cách:

- Tách một bước lớn thành các phần độc lập hơn.
- Giảm phụ thuộc dữ liệu giữa các giai đoạn.
- Thực hiện chuẩn bị dữ liệu song song.
- Dùng pipeline để chồng lấn các giai đoạn có thể độc lập.
- Thay thuật toán tuần tự bằng thuật toán có cấu trúc song song phù hợp.

Việc biến đổi thuật toán cần giữ nguyên kết quả và thứ tự nghiệp vụ cần thiết.

## 6. Chi phí phối hợp (coordination overhead)

**Coordination overhead** là thời gian và tài nguyên dành cho việc tổ chức các worker, đồng bộ trạng thái, truyền dữ liệu và kết hợp kết quả thay vì trực tiếp thực hiện công việc hữu ích.

Các thành phần thường gặp:

| Thành phần | Ví dụ | Tác động |
| --- | --- | --- |
| Tạo và kết thúc worker | Tạo thread, process, task hoặc remote worker | Chi phí khởi tạo, stack, metadata và thu hồi. |
| Dispatch | Đưa task vào queue, lấy task, chọn worker | Tốn CPU và có thể gây tranh chấp queue. |
| Scheduling | Chọn worker chạy, preempt, context switch | Tạo thời gian điều phối và chờ. |
| Synchronization | Lock, semaphore, barrier, condition | Worker có thể phải chờ nhau. |
| Communication | Message, RPC, shared-memory handoff | Có latency, copy và serialization. |
| Data movement | Copy buffer, cache miss, remote memory | Tăng lưu lượng bộ nhớ và độ trễ. |
| Result aggregation | Gộp partial results, reduction, commit | Có thể tạo điểm tuần tự hoặc nút thắt. |
| Error coordination | Hủy worker, retry, thu nhận lỗi | Tăng công việc khi một phần thất bại. |

Overhead có thể xuất hiện cả trong runtime lẫn hệ điều hành, thư viện, mạng và dịch vụ bên ngoài.

### 6.1. Khi nào overhead lấn át công việc hữu ích?

Giả sử một task chỉ cần 20 microsecond để tính toán nhưng mất 30 microsecond để đưa vào queue, lấy ra và đồng bộ. Chia công việc thành nhiều task nhỏ hơn không làm tổng thời gian giảm; nó có thể khiến chương trình chậm hơn.

Một quy tắc thực hành là mỗi đơn vị công việc nên đủ lớn để chi phí tạo, dispatch và đồng bộ chỉ chiếm phần nhỏ so với thời gian tính toán hữu ích. Tuy nhiên, task quá lớn lại có thể làm mất cân bằng tải hoặc tăng latency.

## 7. Granularity: kích thước đơn vị công việc

**Granularity (độ hạt)** mô tả kích thước của một đơn vị công việc được phân phối cho worker.

| Độ hạt | Đặc điểm | Rủi ro |
| --- | --- | --- |
| **Fine-grained** | Nhiều task nhỏ, linh hoạt trong phân phối | Dispatch, queue và synchronization overhead cao. |
| **Coarse-grained** | Ít task lớn, mỗi task làm nhiều việc | Worker có thể mất cân bằng; task dài khó chia lại. |
| **Medium-grained** | Kích thước đủ lớn để amortize overhead, vẫn có nhiều task hơn worker | Cần đo và điều chỉnh theo workload. |

Ví dụ, xử lý 1 triệu phần tử:

- Tạo một task cho mỗi phần tử: dễ phân phối nhưng có thể có 1 triệu lần dispatch.
- Tạo một task cho toàn bộ mảng: overhead thấp nhưng chỉ một worker làm việc.
- Chia thành các chunk có kích thước phù hợp: có thể cân bằng chi phí dispatch và khả năng phân phối.

### 7.1. Amortize overhead

**Amortization** là phân bổ một chi phí cố định lên nhiều đơn vị công việc. Nếu mỗi lần dispatch tốn C và một task xử lý K phần tử, chi phí dispatch trung bình trên mỗi phần tử xấp xỉ C/K.

Tăng K làm giảm overhead trên mỗi phần tử, nhưng nếu K quá lớn:

- Số task giảm và có thể không đủ cho mọi worker.
- Một task chậm có thể giữ worker lâu.
- Khó phản hồi yêu cầu ưu tiên cao.
- Khả năng retry hoặc hủy theo đơn vị nhỏ giảm.

Kích thước chunk phù hợp là điểm cân bằng, không phải giá trị càng lớn càng tốt.

## 8. Chi phí đồng bộ

Các worker thường cần phối hợp để bảo vệ dữ liệu hoặc xác nhận một giai đoạn đã hoàn thành.

### 8.1. Lock contention

Nếu nhiều worker thường xuyên cần cùng một mutex, chúng phải xếp hàng. Khi một worker giữ khóa lâu, những worker khác không thể vào vùng tới hạn.

~~~text
Worker 0: lock(shared_state) -> update -> unlock
Worker 1: wait for shared_state lock
Worker 2: wait for shared_state lock
Worker 3: wait for shared_state lock
~~~

Trong trường hợp cực đoan, các worker gần như tuần tự hóa quanh một khóa. Thêm worker làm số bên chờ tăng mà phần công việc hữu ích không tăng tương ứng.

### 8.2. Critical section

**Critical section** là đoạn thao tác cần bảo vệ để tránh các truy cập xung đột. Critical section càng dài và càng thường xuyên được dùng chung, khả năng contention càng lớn.

Có thể giảm chi phí bằng cách:

- Thu hẹp phạm vi khóa.
- Không thực hiện I/O hoặc tính toán dài khi đang giữ khóa.
- Dùng cấu trúc dữ liệu phân vùng hoặc sharding.
- Tích lũy dữ liệu cục bộ rồi cập nhật chung theo lô.
- Chuyển sang message passing hoặc ownership nếu phù hợp.

Chia nhỏ khóa không phải lúc nào cũng tốt: nhiều khóa làm tăng độ phức tạp, thứ tự khóa và nguy cơ deadlock.

### 8.3. Barrier và điểm đồng bộ

Barrier buộc các worker trong một nhóm chờ đến khi tất cả tới một điểm. Worker hoàn thành sớm vẫn phải chờ worker chậm nhất.

Nếu thời gian xử lý mỗi worker là 2, 2, 3 và 12 ms, barrier chỉ có thể tiếp tục sau khoảng 12 ms cộng chi phí điều phối. Ba worker nhanh đã có thời gian chờ đáng kể.

Barrier phù hợp khi các giai đoạn cần đồng bộ rõ ràng, nhưng đặt quá nhiều barrier có thể làm mất lợi ích song song.

## 9. Chi phí giao tiếp và di chuyển dữ liệu

Trong hệ thống đa lõi, worker có thể trao đổi qua shared memory, cache coherence hoặc message queue. Trong hệ thống phân tán, dữ liệu còn phải đi qua mạng và có thể cần serialization.

Chi phí giao tiếp có thể gồm:

- Đóng gói và giải mã dữ liệu.
- Copy buffer giữa vùng nhớ hoặc tiến trình.
- Network latency và bandwidth.
- Đồng bộ thứ tự thông điệp.
- Retry, timeout và xử lý lỗi.
- Chờ dữ liệu từ worker hoặc dịch vụ khác.

Một phép tính song song có thể không hiệu quả nếu mỗi worker chỉ làm ít tính toán nhưng phải gửi/nhận lượng dữ liệu lớn.

### 9.1. Compute-to-communication ratio

Một cách đánh giá là so sánh lượng tính toán hữu ích với lượng dữ liệu phải trao đổi. Workload có nhiều phép tính trên mỗi byte truyền thường dễ mở rộng hơn workload cần trao đổi dữ liệu liên tục.

Ví dụ:

- Xử lý độc lập từng ảnh lớn có thể có compute-to-communication ratio cao.
- Mô phỏng mà mỗi bước mọi worker cần trao đổi biên dữ liệu với hàng xóm có chi phí giao tiếp lặp lại.
- Một thuật toán cần đồng bộ toàn cục sau mỗi vài phép tính có thể bị giới hạn bởi latency giao tiếp.

### 9.2. Locality giúp giảm data movement

Đặt dữ liệu gần worker, tái sử dụng dữ liệu trong cache, chia dữ liệu theo vùng và giảm copy có thể giảm chi phí. Nhưng dữ liệu local quá phân mảnh hoặc cần tổng hợp thường xuyên có thể làm tăng chi phí merge.

## 10. Mất cân bằng tải (load imbalance)

**Load imbalance** xảy ra khi các worker có lượng công việc hoặc thời gian xử lý khác nhau. Thời gian hoàn thành của một giai đoạn đồng bộ thường bị quyết định bởi worker chậm nhất.

Ví dụ:

| Worker | Thời gian xử lý |
| --- | ---: |
| Worker A | 4 ms |
| Worker B | 5 ms |
| Worker C | 5 ms |
| Worker D | 18 ms |

Nếu tất cả phải tới barrier, A, B và C chờ D. CPU của các worker hoàn thành sớm có thể bị lãng phí trong thời gian chờ.

### 10.1. Nguyên nhân

- Chia số lượng phần tử đều nhưng độ phức tạp mỗi phần tử khác nhau.
- Một số worker gặp cache miss hoặc I/O nhiều hơn.
- Dữ liệu bị lệch phân bố.
- Worker chạy trên CPU chậm hơn hoặc bị cạnh tranh tài nguyên.
- Một worker bị preempt hoặc throttle trong khi worker khác không bị.
- Công việc phát sinh động và không được phân phối lại.

### 10.2. Static partitioning

Static partitioning chia công việc trước khi chạy. Nó có chi phí điều phối thấp và locality dễ dự đoán, nhưng giả định thời gian xử lý tương đối cân bằng.

### 10.3. Dynamic scheduling và work stealing

Dynamic scheduling phân phối công việc khi worker sẵn sàng. Work stealing cho phép worker đang rảnh lấy task từ hàng đợi của worker khác.

Các cơ chế này giúp xử lý workload không đều, nhưng có thêm chi phí queue, đồng bộ, di chuyển dữ liệu và locality. Nếu task quá nhỏ, chi phí lấy việc có thể vượt lợi ích cân bằng.

## 11. Tranh chấp tài nguyên dùng chung

Ngay cả khi công việc độc lập về logic, các worker vẫn có thể tranh chấp tài nguyên vật lý:

- **CPU execution units:** nhiều luồng runnable cạnh tranh CPU time.
- **Cache:** working set lớn hoặc dữ liệu chia sẻ làm tăng cache miss/coherence traffic.
- **Memory bandwidth:** nhiều worker cùng đọc/ghi dữ liệu lớn.
- **Memory capacity:** nhiều buffer và stack làm tăng áp lực RAM.
- **I/O bandwidth:** nhiều worker cùng đọc/ghi một thiết bị.
- **Locks và queues:** nhiều worker cập nhật cùng trạng thái.
- **External services:** database, API hoặc broker có giới hạn kết nối/throughput.

Khi một tài nguyên đã bão hòa, thêm worker thường làm tăng hàng đợi hoặc contention thay vì tăng throughput.

### 11.1. Memory bandwidth bound

Nếu workload chủ yếu đọc/ghi mảng lớn, nhiều worker có thể nhanh chóng sử dụng hết băng thông bộ nhớ. CPU vẫn có thể bận chờ dữ liệu, trong khi throughput không tăng theo số lõi.

Giải pháp có thể là tăng reuse trong cache, giảm dữ liệu phải đọc/ghi, thay đổi layout hoặc dùng thuật toán có ít traffic hơn. Thêm CPU không tự tăng băng thông DRAM.

### 11.2. Cache coherence và false sharing

Nhiều worker cập nhật dữ liệu độc lập nhưng nằm trên cùng cache line có thể gây false sharing. Coherence traffic làm các dòng cache chuyển qua lại giữa lõi, tăng chi phí phối hợp ở mức phần cứng.

Có thể giảm bằng cách tách dữ liệu nóng theo worker, alignment/padding phù hợp hoặc local accumulation. Cần đo trước vì padding cũng làm tăng footprint cache và bộ nhớ.

### 11.3. I/O và dịch vụ ngoài

Nếu mọi worker gửi yêu cầu tới cùng database hoặc dịch vụ có throughput giới hạn, số worker tăng có thể chỉ làm hàng đợi phía dịch vụ dài hơn. Cần dùng connection pool, rate limit, batching và backpressure theo giới hạn của dịch vụ đích.

## 12. Strong scaling và weak scaling

Hai cách đánh giá khả năng mở rộng thường được dùng:

### 12.1. Strong scaling

**Strong scaling** giữ nguyên kích thước bài toán và tăng số tài nguyên.

Câu hỏi: cùng một lượng công việc, thêm CPU có giảm thời gian hoàn thành bao nhiêu?

Ví dụ xử lý cùng một tập dữ liệu 100 GB trên 1, 2, 4 và 8 CPU. Thời gian giảm càng nhiều thì strong scaling càng tốt.

Strong scaling bị giới hạn bởi phần tuần tự, overhead phối hợp, critical path và tài nguyên dùng chung.

### 12.2. Weak scaling

**Weak scaling** tăng kích thước bài toán theo số tài nguyên, thường giữ lượng công việc trên mỗi tài nguyên gần như không đổi.

Câu hỏi: nếu tăng cả dữ liệu và tài nguyên theo cùng tỷ lệ, thời gian hoàn thành có giữ gần ổn định không?

Ví dụ:

| Số worker | Dữ liệu tổng | Dữ liệu mỗi worker |
| ---: | ---: | ---: |
| 1 | 10 GB | 10 GB |
| 2 | 20 GB | 10 GB |
| 4 | 40 GB | 10 GB |
| 8 | 80 GB | 10 GB |

Weak scaling tốt không bảo đảm strong scaling cũng tốt. Khi giữ dữ liệu mỗi worker cố định, phần song song có thể tăng cùng tài nguyên; nhưng giao tiếp, tổng hợp và tranh chấp toàn cục vẫn có thể tăng.

### 12.3. So sánh

| Thuộc tính | Strong scaling | Weak scaling |
| --- | --- | --- |
| Kích thước bài toán | Giữ cố định | Tăng theo tài nguyên |
| Mục tiêu | Giảm thời gian cho cùng công việc | Giữ thời gian khi xử lý bài toán lớn hơn |
| Thước đo | Speedup, efficiency, latency | Thời gian, throughput trên mỗi worker, efficiency |
| Giới hạn thường thấy | Phần tuần tự và overhead | Giao tiếp, cân bằng, contention toàn cục |

## 13. Khi thêm tài nguyên làm chương trình chậm hơn

Scaling không chỉ dừng ở mức lợi ích giảm dần. Có trường hợp thêm worker làm tổng thời gian tăng:

- Số task nhỏ tạo dispatch overhead quá lớn.
- Lock contention tăng theo số worker.
- Cache line ping-pong và memory bandwidth contention tăng.
- Context switch và run queue tăng.
- Remote memory access hoặc network traffic tăng.
- Thêm worker làm queue tới dịch vụ ngoài quá tải.
- Chi phí tổng hợp kết quả lớn hơn phần tính toán tiết kiệm được.

Ví dụ, một công việc mất 10 giây với 4 worker nhưng mất 13 giây với 16 worker. Có thể thuật toán không có đủ parallelism, hoặc 16 worker đang tranh chấp tài nguyên. Cần profile để tìm nguyên nhân; không nên kết luận đơn giản rằng scheduler hoạt động kém.

## 14. Mô hình thời gian có tính overhead

Mô hình Amdahl cơ bản bỏ qua overhead. Một mô hình thực tế hơn có thể viết:

~~~text
T(N) = T_serial
     + T_parallel_work(N)
     + T_coordination(N)
     + T_communication(N)
     + T_contention(N)
     + T_imbalance(N)
~~~

Các thành phần có thể chồng lấn trong hệ thống thật; công thức này là cách phân loại để phân tích, không phải luôn là phép cộng đo trực tiếp.

Speedup thực tế:

~~~text
Speedup(N) = T(1) / T(N)
~~~

Nếu T_coordination hoặc T_contention tăng nhanh theo N, speedup có thể dừng tăng hoặc giảm. Vì vậy, tối ưu song song cần làm hai việc:

1. Tăng phần công việc hữu ích có thể thực thi độc lập.
2. Giảm chi phí phối hợp và tranh chấp cần thiết để thực hiện phần việc đó.

## 15. Ví dụ: xử lý một tập ảnh bằng worker pool

Giả sử cần xử lý 1.000 ảnh. Mỗi ảnh có thể giải mã, áp dụng bộ lọc và lưu kết quả độc lập.

### 15.1. Chia task quá nhỏ

~~~text
for each image:
    create_task(process_one_image, image)
~~~

Nếu tạo task có chi phí đáng kể và mỗi ảnh rất nhỏ, hệ thống có thể dành nhiều thời gian cho queue, dispatch và thu nhận kết quả.

### 15.2. Chia task theo chunk

~~~text
chunks = split(images, chunk_size)

for each chunk:
    submit(worker_pool, process_chunk, chunk)

wait_for_all()
combine_results()
~~~

Chunk lớn hơn giảm số lần dispatch. Nhưng nếu ảnh có độ phức tạp rất khác nhau, một chunk có nhiều ảnh nặng có thể trở thành straggler.

### 15.3. Dynamic task distribution

Có thể chia ảnh thành các task vừa phải và để worker lấy task tiếp theo khi hoàn thành. Cách này giảm mất cân bằng nhưng tăng queue operations và có thể làm locality kém hơn.

Một thiết kế tốt thường cần đo:

- Thời gian xử lý trung bình và độ biến thiên giữa ảnh.
- Chi phí dispatch mỗi task.
- Số worker và mức sử dụng CPU.
- Thời gian chờ ở barrier hoặc wait-for-all.
- Throughput và p95/p99 latency.
- Bộ nhớ cho ảnh, buffer trung gian và queue.

Không có chunk size tối ưu cho mọi tập dữ liệu. Nó phụ thuộc thời gian xử lý từng ảnh, overhead queue và mức biến thiên workload.

## 16. Ví dụ: tổng hợp kết quả song song

Một phép tính tổng có thể chia mảng thành các phần:

~~~text
Worker 0: sum(partition_0) -> partial_0
Worker 1: sum(partition_1) -> partial_1
Worker 2: sum(partition_2) -> partial_2
Worker 3: sum(partition_3) -> partial_3

Final:
    total = partial_0 + partial_1 + partial_2 + partial_3
~~~

Nếu mọi worker cùng cập nhật một biến total dùng chung sau mỗi phần tử, chúng phải đồng bộ liên tục. Thay vào đó, mỗi worker tạo partial result riêng rồi tổng hợp một lần có thể giảm contention.

Có thể tổng hợp theo cây:

~~~mermaid
flowchart TD
    A["Partial 0"] --> E["Sum 0 + 1"]
    B["Partial 1"] --> E
    C["Partial 2"] --> F["Sum 2 + 3"]
    D["Partial 3"] --> F
    E --> G["Final sum"]
    F --> G
~~~

Tree reduction có thể giảm độ sâu tổng hợp so với một chuỗi cộng tuần tự khi có đủ tài nguyên. Tuy nhiên, nó cần thêm điều phối và có thể tạo khác biệt về thứ tự cộng đối với số thực do phép toán dấu phẩy động không luôn kết hợp chính xác theo mọi thứ tự.

## 17. Độ chính xác và tính tất định khi tính song song

Thay đổi thứ tự thực hiện có thể làm thay đổi kết quả nếu phép toán không kết hợp hoặc có side effect phụ thuộc thứ tự.

Ví dụ, với số thực dấu phẩy động:

~~~text
(large_value + small_value) - large_value
~~~

có thể cho kết quả khác:

~~~text
large_value + (small_value - large_value)
~~~

do độ chính xác hữu hạn và cách làm tròn. Khi chuyển từ tổng tuần tự sang tree reduction, thứ tự phép cộng thay đổi.

Ngoài số học, kết quả cũng có thể khác nếu:

- Nhiều worker ghi log hoặc gửi thông điệp theo thứ tự không xác định.
- Cập nhật trạng thái dùng chung phụ thuộc thứ tự.
- Retry làm một tác vụ có side effect được thực hiện nhiều lần.
- Kết quả được tổng hợp khi một số worker chưa hoàn tất.

Tăng tốc phải đi cùng hợp đồng đúng đắn: xác định thao tác nào có thể đổi thứ tự, thao tác nào cần deterministic ordering và thao tác nào cần idempotency.

## 18. Pipeline và overlap công việc

Một hệ thống có thể chia công việc thành các giai đoạn và chồng lấn chúng:

~~~text
Stage 1: Read
Stage 2: Transform
Stage 3: Write

Batch A: Read -> Transform -> Write
Batch B:          Read -> Transform -> Write
Batch C:                    Read -> Transform -> Write
~~~

Pipeline có thể tăng throughput vì trong khi một batch đang transform, batch khác được đọc và batch trước được ghi. Nhưng latency của một batch vẫn phải đi qua các giai đoạn; pipeline cũng cần buffer, queue và backpressure.

Nếu một stage chậm hơn hẳn, nó trở thành bottleneck và queue trước stage đó tăng. Thêm worker ở stage khác không giải quyết được nút thắt.

## 19. Giới hạn do định luật Little và hàng đợi

Khi công việc chờ trong queue, tăng số tác vụ đang được nhận vào không nhất thiết tăng tốc độ hoàn thành. **Little's Law** mô tả quan hệ trong một hệ thống ổn định:

~~~text
L = λ * W
~~~

Trong đó:

- L là số công việc trung bình đang ở trong hệ thống.
- λ là throughput trung bình (công việc trên một đơn vị thời gian).
- W là thời gian trung bình một công việc ở trong hệ thống.

Nếu throughput đã bị giới hạn bởi một dịch vụ ngoài, tăng số công việc đang chờ có thể làm L tăng và W dài hơn mà λ gần như không đổi.

Ví dụ, database chỉ hoàn thành 500 yêu cầu mỗi giây. Nếu ứng dụng gửi 5.000 yêu cầu mỗi giây, queue sẽ tăng hoặc hệ thống phải từ chối/backpressure. Tạo thêm worker gửi yêu cầu không làm database xử lý nhanh hơn.

Little's Law áp dụng cho hệ thống ổn định với cách đo nhất quán; nó không phải công thức dự báo khi queue đang tăng vô hạn hoặc workload biến động mạnh.

## 20. Cách đánh giá điểm mở rộng tối ưu

Một cấu hình phù hợp không nhất thiết là cấu hình dùng nhiều CPU nhất. Cần chọn điểm cân bằng giữa:

- Throughput đạt được.
- p95/p99 latency.
- Chi phí CPU, RAM, GPU hoặc máy chủ.
- Coordination overhead.
- Độ ổn định khi tải thay đổi.
- Mức sử dụng dịch vụ phụ thuộc.
- Độ phức tạp vận hành và khả năng quan sát.

Ví dụ, 8 worker có thể đạt 95% throughput của 16 worker nhưng dùng ít CPU hơn đáng kể và có p99 tốt hơn. Nếu mục tiêu là hiệu quả chi phí hoặc latency, 8 worker có thể là lựa chọn phù hợp hơn.

### 20.1. Dùng hiệu suất biên

Có thể xem lợi ích tăng thêm khi tăng tài nguyên từ N lên N+1:

~~~text
Marginal gain = Throughput(N + 1) - Throughput(N)
Marginal efficiency = Marginal gain / Additional resource cost
~~~

Nếu mỗi worker bổ sung chỉ tăng throughput rất ít nhưng làm chi phí CPU, bộ nhớ và vận hành tăng đáng kể, điểm mở rộng đó có thể không kinh tế.

### 20.2. Xác định điểm bão hòa

Điểm bão hòa xuất hiện khi thêm tài nguyên không còn làm throughput tăng đáng kể hoặc làm latency xấu đi. Nguyên nhân có thể là:

- Phần tuần tự/critical path.
- Memory bandwidth.
- Lock hoặc queue contention.
- Giới hạn dịch vụ ngoài.
- CPU quota hoặc scheduler.
- Giao tiếp mạng.
- Load imbalance.

Nên xác định bottleneck trước khi quyết định tăng tài nguyên hoặc thay thuật toán.

## 21. Quy trình benchmark song song có kiểm soát

Một phép đo hữu ích cần giữ các điều kiện so sánh nhất quán:

1. **Chọn workload đại diện:** dữ liệu, kích thước, phân bố và số lần chạy phản ánh sử dụng thực tế.
2. **Đo baseline:** ghi thời gian và throughput của cấu hình tham chiếu.
3. **Thay đổi số tài nguyên từng bước:** ví dụ 1, 2, 4, 8, 16 worker.
4. **Giữ các yếu tố khác ổn định:** phiên bản, cấu hình, dữ liệu, CPU affinity và trạng thái cache nếu có thể.
5. **Warm-up phù hợp:** tránh so sánh một lần chạy đã khởi tạo với một lần chạy chưa khởi tạo.
6. **Lặp lại:** báo median và phân phối, không chỉ một lần đo tốt nhất.
7. **Đo latency phân vị:** p50, p95 và p99 nếu ứng dụng nhạy latency.
8. **Quan sát overhead:** run queue, context switch, lock wait, barrier wait, network, memory bandwidth và queue depth.
9. **Tách chi phí khởi động:** đo cả startup và steady state nếu hai giai đoạn có ý nghĩa khác nhau.
10. **Kiểm tra tính đúng đắn:** xác minh kết quả và side effects vẫn đáp ứng hợp đồng.

### 21.1. Chỉ số nên báo cáo

| Chỉ số | Ý nghĩa |
| --- | --- |
| T(1), T(N) | Thời gian hoàn thành ở các cấu hình. |
| Speedup | Tỷ lệ tăng tốc so với baseline. |
| Efficiency | Speedup chia cho số tài nguyên. |
| Throughput | Số công việc hoàn thành mỗi đơn vị thời gian. |
| p50/p95/p99 latency | Phân phối thời gian phản hồi. |
| CPU utilization và CPU time | Mức sử dụng CPU thực tế. |
| Run queue / runnable wait | Mức cạnh tranh CPU. |
| Lock/barrier wait | Thời gian chờ phối hợp. |
| Memory/network traffic | Chi phí di chuyển dữ liệu. |
| Queue depth | Mức công việc đang chờ. |
| Memory footprint | Chi phí bộ nhớ của worker và dữ liệu trung gian. |

## 22. Chẩn đoán khi thêm tài nguyên nhưng không tăng tốc

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Speedup dừng tăng sớm | Phần tuần tự hoặc critical path lớn | Profile từng giai đoạn, dựng dependency graph. |
| Nhiều worker chờ cùng khóa | Lock contention | Đo thời gian giữ/chờ lock, sharding hoặc giảm critical section. |
| Worker nhanh chờ worker chậm | Load imbalance | Xem phân bố thời gian task, dynamic scheduling hoặc work stealing. |
| CPU thấp nhưng thời gian cao | I/O, network, lock hoặc dependency wait | Phân loại blocked time và wait reason. |
| CPU cao, throughput không tăng | Oversubscription, spin, memory bandwidth hoặc coherence contention | Xem run queue, CPU profile và hardware counters. |
| Queue tăng nhưng throughput cố định | Downstream bottleneck | Đo capacity dịch vụ ngoài và áp dụng backpressure. |
| Task nhỏ làm chậm | Dispatch/coordination overhead | Tăng granularity, batching hoặc giảm số task. |
| Kết quả tổng hợp mất nhiều thời gian | Aggregation bottleneck | Dùng local partial results hoặc tree reduction nếu hợp lệ. |
| Thêm node làm latency tăng | Network, serialization hoặc remote data | Đo bytes, message count, network latency và data locality. |
| Tốc độ dao động mạnh | Scheduler, quota, tải nền hoặc contention | Lặp benchmark và quan sát hệ thống cùng thời điểm. |

Không nên chỉ tăng số worker để xử lý mọi trường hợp. Cần xác định phần thời gian bị tiêu thụ và chọn giải pháp tương ứng.

## 23. Những ngộ nhận thường gặp

**“Có N CPU thì chương trình sẽ nhanh hơn N lần.”** Chỉ có thể gần đúng trong trường hợp công việc đủ song song và overhead rất nhỏ. Phần tuần tự, critical path và contention giới hạn speedup.

**“Concurrency đồng nghĩa với parallelism.”** Không. Nhiều công việc có thể cùng tiến triển theo thời gian mà không chạy đồng thời trên nhiều CPU.

**“Amdahl nói thêm CPU luôn vô ích sau một mức cố định.”** Không. Định luật mô tả giới hạn cho cùng một bài toán dưới giả định nhất định; tăng kích thước workload có thể được phân tích bằng mô hình khác như Gustafson.

**“Gustafson chứng minh có thể tăng tốc tuyến tính vô hạn.”** Không. Mô hình vẫn có giả định; communication, memory bandwidth, imbalance và phần tuần tự thực tế tiếp tục giới hạn.

**“Nhiều task nhỏ luôn cân bằng tải tốt hơn.”** Không. Task quá nhỏ có thể làm dispatch và synchronization overhead lấn át công việc.

**“Thêm worker luôn giảm thời gian chờ.”** Không. Worker có thể tranh chấp lock, CPU, cache, memory bandwidth hoặc dịch vụ ngoài.

**“Barrier chỉ tốn một lệnh.”** Không. Barrier có thể phải đợi worker chậm nhất và cần phối hợp giữa nhiều lõi hoặc máy.

**“Nếu CPU utilization cao thì chương trình đang làm việc hữu ích.”** Không nhất thiết. CPU có thể bận spin, đồng bộ, xử lý overhead hoặc lặp lại công việc.

**“Throughput cao hơn luôn có nghĩa trải nghiệm tốt hơn.”** Không. p99 latency, queueing, lỗi và mức sử dụng tài nguyên cũng cần được xem xét.

## 24. Câu hỏi tự kiểm tra

**Tình huống 1.** Một công việc có 20% phần tuần tự và 80% phần song song. Theo Amdahl, speedup tối đa lý tưởng khi số CPU tiến tới rất lớn là bao nhiêu?

Giới hạn là 1 / 0,2 = 5 lần. Phần tuần tự vẫn chiếm 20% thời gian tham chiếu nên không thể tăng tốc vô hạn trong mô hình giữ nguyên bài toán.

**Tình huống 2.** Một chương trình chạy nhanh hơn khi tăng từ 1 lên 4 worker nhưng chậm hơn khi tăng lên 16. Những nguyên nhân nào cần kiểm tra?

Có thể có oversubscription, lock contention, memory bandwidth saturation, cache coherence traffic, task quá nhỏ, load imbalance hoặc giới hạn CPU quota. Cần profile để xác định bottleneck.

**Tình huống 3.** Bốn worker xử lý bốn chunk và phải chờ tại barrier. Ba worker xong sau 3 ms, worker cuối xong sau 15 ms. Thời gian chờ của ba worker nói lên điều gì?

Thời gian hoàn thành giai đoạn bị quyết định bởi worker chậm nhất. Đây là biểu hiện load imbalance; cần xem phân bố công việc và khả năng chia động hoặc giảm chênh lệch.

**Tình huống 4.** Tạo một task cho mỗi phần tử của mảng lớn khiến chương trình chậm hơn. Vì sao?

Chi phí tạo/dispatch/queue và đồng bộ cho từng task có thể lớn hơn thời gian xử lý phần tử. Có thể gom phần tử thành chunk để amortize overhead.

**Tình huống 5.** Một database đã đạt throughput tối đa. Ứng dụng tăng worker gấp đôi và queue yêu cầu tăng mạnh. Throughput có chắc tăng không?

Không. Database là bottleneck; worker thêm vào có thể chỉ làm tăng số yêu cầu chờ và latency. Cần backpressure, giới hạn concurrency hoặc cải thiện capacity của downstream.

**Tình huống 6.** Khi nào dùng strong scaling và khi nào dùng weak scaling?

Dùng strong scaling khi giữ nguyên bài toán và muốn giảm thời gian hoàn thành. Dùng weak scaling khi tăng kích thước bài toán theo tài nguyên và muốn xem thời gian có giữ gần ổn định hay không.

**Tình huống 7.** Hai worker tính toán độc lập nhưng phải gửi nhiều dữ liệu qua mạng sau mỗi bước nhỏ. Vì sao thêm node có thể không giúp?

Communication latency và bandwidth có thể lớn hơn phần tính toán được tiết kiệm. Cần tăng compute-to-communication ratio, gom thông điệp hoặc giảm tần suất đồng bộ nếu thuật toán cho phép.

## Tổng kết

Tăng tài nguyên chỉ làm công việc nhanh hơn khi có đủ phần việc độc lập và chi phí phối hợp không lấn át lợi ích. **Amdahl** cho thấy phần tuần tự giới hạn speedup của cùng một bài toán; **Gustafson** giúp phân tích khả năng xử lý bài toán lớn hơn khi tăng tài nguyên; **work/span** làm rõ giới hạn do critical path.

Trong hệ thống thực tế, coordination overhead đến từ tạo và dispatch task, scheduling, lock, barrier, communication, data movement, aggregation và xử lý lỗi. Granularity, load balance, cache/memory locality, băng thông, dịch vụ ngoài và queueing đều ảnh hưởng khả năng mở rộng. Muốn chọn số worker hoặc số máy phù hợp, cần đo speedup, efficiency, throughput, tail latency và các chỉ số chờ/tranh chấp trên workload đại diện. **Mục tiêu là tăng phần công việc hữu ích hoàn thành với chi phí tài nguyên hợp lý**, không phải chỉ làm số worker lớn hơn.
