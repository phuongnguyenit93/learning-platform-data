# Cân bằng tải, độ hạt công việc và chi phí lập lịch

Khi chia một chương trình thành nhiều công việc để chạy trên nhiều lõi CPU, số lượng worker lớn không tự động làm chương trình nhanh hơn. Nếu một worker nhận quá nhiều việc, các worker khác có thể rảnh trong khi worker đó vẫn bận. Nếu công việc được chia quá nhỏ, hệ thống lại tốn nhiều thời gian tạo task, đưa task vào hàng đợi, đánh thức worker và đồng bộ kết quả. Nếu chia quá lớn, khả năng phân phối lại công việc giảm và tải dễ mất cân bằng.

Ba yếu tố cần thiết kế cùng nhau là:

- **Cân bằng tải (load balancing):** phân phối công việc sao cho các đơn vị xử lý có lượng việc và thời gian chờ hợp lý.
- **Độ hạt công việc (task granularity):** kích thước của mỗi phần việc được giao cho một worker.
- **Chi phí lập lịch (scheduling overhead):** thời gian và tài nguyên dùng để tạo, xếp hàng, phân phối, đồng bộ và hoàn tất công việc.

Mục tiêu không phải làm cho mọi worker có số lượng task bằng nhau bằng mọi giá. Mục tiêu là giảm thời gian hoàn thành toàn bộ workload, giữ worker hữu ích, hạn chế chi phí quản lý và bảo toàn tính đúng đắn của chương trình.

Bài học này xây dựng mô hình chi phí, so sánh lập lịch tĩnh và động, phân tích chunk size, work stealing và task graph, rồi áp dụng vào vòng lặp song song, xử lý ảnh và dịch vụ nhiều yêu cầu. Người học cũng sẽ biết cách đo imbalance, overhead, throughput và latency để chọn chiến lược phù hợp với workload.

## 1. Vì sao cần cân bằng tải?

Giả sử một chương trình có 100 công việc độc lập và 4 worker. Nếu mỗi công việc mất đúng 10 ms, phân phối 25 việc cho mỗi worker có vẻ hợp lý. Mỗi worker cần khoảng 250 ms và cả chương trình hoàn thành sau khoảng thời gian đó, chưa tính chi phí quản lý.

Nhưng nếu thời gian mỗi công việc khác nhau, phân phối đều số lượng chưa chắc phân phối đều thời gian:

| Worker | Số công việc | Thời gian mỗi việc | Tổng thời gian làm việc |
|---|---:|---:|---:|
| A | 25 | 2 ms | 50 ms |
| B | 25 | 3 ms | 75 ms |
| C | 25 | 4 ms | 100 ms |
| D | 25 | 12 ms | 300 ms |

Ba worker có thể hoàn tất sớm và phải chờ D. Thời gian toàn bộ workload bị quyết định bởi worker chậm nhất cùng các chi phí liên quan. Đây là **load imbalance**.

Nếu công việc có thời gian không đồng nhất, hệ thống có thể phân phối theo từng task hoặc theo chunk để worker rảnh nhận thêm việc. Nhưng việc lấy task từ hàng đợi cũng tốn thời gian; nếu mỗi task chỉ mất vài micro giây mà mỗi lần lập lịch tốn gần bằng thời gian đó, lợi ích song song sẽ biến mất.

### 1.1. Makespan và thời gian nhàn rỗi

**Makespan** là khoảng thời gian từ lúc bắt đầu đến khi công việc cuối cùng hoàn tất. Với P worker, gọi Wᵢ là tổng thời gian tính toán thực tế của worker i, makespan tối thiểu bị chi phối bởi worker có tổng tải lớn nhất:

\[
T_{\text{work}} \geq \max_{1 \leq i \leq P} W_i
\]

Nếu tổng lượng công việc là W, giới hạn lý tưởng khi chia đều là W/P. Nhưng phân phối thực tế thường không đạt chính xác giới hạn này do:

- Thời gian mỗi task khác nhau.
- Task phụ thuộc nhau và không thể chạy sớm.
- Worker phải chờ dữ liệu hoặc tài nguyên.
- Có chi phí tạo và phân phối task.
- Có tranh chấp bộ nhớ, cache, khóa hoặc băng thông.

Một worker kết thúc sớm không nhất thiết là lỗi; điều đáng quan tâm là nó còn có thể nhận việc hữu ích hay không, và chi phí để lấy việc mới có nhỏ hơn lợi ích không.

### 1.2. Hai dạng mất cân bằng thường gặp

- **Mất cân bằng do phân phối:** một số worker được giao nhiều việc hoặc việc nặng hơn ngay từ đầu.
- **Mất cân bằng do tiến triển:** thời gian chạy thay đổi theo dữ liệu, cache, I/O hoặc sự kiện; các worker ban đầu cân bằng nhưng sau đó lệch nhau.

Ví dụ xử lý ảnh: mỗi worker xử lý một số hàng ảnh. Nếu vùng ảnh có mật độ vật thể khác nhau, một số hàng cần nhiều bước phân tích hơn. Ví dụ server: mỗi request có thể cần một truy vấn nhanh hoặc một pipeline xử lý lâu. Chia số lượng request đều không bảo đảm thời gian xử lý đều.

## 2. Mô hình chi phí của chương trình song song

Để hiểu hiệu năng, cần phân biệt thời gian tính toán hữu ích với thời gian quản lý song song.

Một mô hình đơn giản:

\[
T_P \approx \frac{W}{P} + T_{\text{imbalance}} +
T_{\text{schedule}} + T_{\text{sync}} + T_{\text{communication}}
\]

Trong đó:

- W: tổng lượng công việc tính toán tuần tự.
- P: số worker hoặc đơn vị xử lý có thể chạy đồng thời.
- T_imbalance: thời gian bị kéo dài do tải không đều.
- T_schedule: chi phí tạo, lấy và phân phối task.
- T_sync: chi phí khóa, barrier, atomic hoặc chờ điều kiện.
- T_communication: chi phí trao đổi dữ liệu và di chuyển dữ liệu.

Đây là mô hình khái niệm để suy luận, không phải công thức dự báo chính xác cho mọi máy. Các thành phần có thể chồng lấn: một worker chờ dữ liệu có thể đồng thời chịu ảnh hưởng của scheduling hoặc contention.

### 2.1. Speedup và efficiency

Speedup đo mức tăng tốc so với chạy tuần tự:

\[
S(P) = \frac{T_1}{T_P}
\]

Efficiency đo mức sử dụng hiệu quả số worker:

\[
E(P) = \frac{S(P)}{P}
\]

Ví dụ, nếu chương trình chạy một worker mất 8 giây, chạy 4 worker mất 3 giây:

- Speedup = 8/3 ≈ 2,67.
- Efficiency = 2,67/4 ≈ 0,67, tức khoảng 67%.

Phần hiệu năng không đạt mức lý tưởng có thể đến từ phần tuần tự, imbalance, scheduling overhead, đồng bộ hoặc giới hạn bộ nhớ. Không thể kết luận nguyên nhân chỉ từ hai con số speedup và efficiency; cần đo sâu hơn.

### 2.2. Amdahl và phần công việc không thể song song

Nếu tỷ lệ f của workload bắt buộc tuần tự, speedup lý tưởng bị giới hạn:

\[
S(P) \leq \frac{1}{f + \frac{1-f}{P}}
\]

Scheduling overhead và load imbalance làm thời gian thực tế lớn hơn giới hạn lý tưởng này. Vì vậy, thêm worker không sửa được phần tuần tự, và cũng không nhất thiết sửa được công việc bị phân phối lệch.

## 3. Độ hạt công việc (task granularity)

**Độ hạt** mô tả kích thước công việc mà scheduler giao cho một worker trong một lần. Có thể hình dung:

- **Hạt thô (coarse-grained):** mỗi task làm nhiều công việc, thời gian tương đối dài.
- **Hạt mịn (fine-grained):** mỗi task làm ít việc, thời gian ngắn.

Ví dụ, xử lý một triệu phần tử:

- Hạt thô: chia thành 4 đoạn, mỗi worker xử lý 250.000 phần tử.
- Hạt mịn: chia thành 10.000 chunk, mỗi chunk 100 phần tử.

Hạt thô giảm số lần lập lịch nhưng có thể làm mất cân bằng nếu thời gian mỗi đoạn khác nhau. Hạt mịn giúp phân phối linh hoạt hơn nhưng làm tăng số lần lấy task, cập nhật hàng đợi, đồng bộ và quản lý metadata.

### 3.1. Vì sao task quá nhỏ gây chậm?

Giả sử một task cần 5 micro giây tính toán nhưng mất 2 micro giây để tạo và phân phối. Gần 29% tổng thời gian task đã dùng cho quản lý:

\[
\frac{2}{5+2} \approx 0,286
\]

Nếu task chỉ cần 1 micro giây tính toán, cùng overhead 2 micro giây sẽ chiếm 2/3 tổng thời gian. Khi đó, tăng số task có thể làm chương trình chậm hơn.

Task quá nhỏ còn có thể gây:

- Tăng số lần khóa hàng đợi hoặc thao tác atomic.
- Tăng số lượng đối tượng và bộ nhớ metadata.
- Tăng context switch hoặc wake-up nếu scheduler dùng worker thread.
- Làm cache locality kém do dữ liệu bị chia nhỏ hoặc di chuyển giữa worker.
- Tăng chi phí gom kết quả.

### 3.2. Vì sao task quá lớn cũng gây chậm?

Task quá lớn có thể:

- Giữ một worker bận lâu trong khi worker khác đã hết việc.
- Làm chậm thời điểm có thể phân phối lại công việc.
- Tăng độ trễ của một request trong hệ thống chia sẻ worker.
- Giảm khả năng hủy, ưu tiên hoặc điều chỉnh tải.
- Tăng bộ nhớ tạm cần giữ cho mỗi task.

Độ hạt phù hợp phụ thuộc thời gian xử lý, mức biến thiên, chi phí scheduler, số worker, dữ liệu và yêu cầu latency.

## 4. Chunk và kích thước chunk

Trong nhiều hệ thống, scheduler không phân phối từng phần tử riêng lẻ mà phân phối một **chunk** gồm nhiều phần tử hoặc task nhỏ.

Nếu có N phần tử và chunk size là C, số chunk xấp xỉ:

\[
K = \left\lceil \frac{N}{C} \right\rceil
\]

Chunk lớn:

- Ít lần lấy việc và overhead thấp.
- Tăng locality khi phần tử liên tiếp nằm gần nhau trong bộ nhớ.
- Nhưng dễ mất cân bằng khi thời gian từng phần tử khác nhau.

Chunk nhỏ:

- Nhiều cơ hội phân phối lại.
- Giảm phần việc còn lại của worker chậm ở cuối.
- Nhưng tăng overhead lập lịch và có thể làm locality kém.

Một quy tắc khởi đầu thường dùng là tạo nhiều chunk hơn số worker để có cơ hội cân bằng, nhưng không quá nhiều đến mức scheduler trở thành nút thắt. Đây chỉ là điểm bắt đầu để benchmark, không phải hằng số tối ưu.

### 4.1. Ví dụ chunk size

Giả sử có 1.000.000 phần tử và 8 worker:

| Chunk size | Số chunk gần đúng | Đặc điểm |
|---:|---:|---|
| 125.000 | 8 | Mỗi worker nhận một chunk; overhead thấp nhưng khó cân bằng lại |
| 25.000 | 40 | Có nhiều cơ hội lấy chunk mới |
| 1.000 | 1.000 | Linh hoạt hơn, nhưng nhiều lần lập lịch hơn |
| 10 | 100.000 | Rất nhiều chunk; nguy cơ overhead chiếm ưu thế |

Nếu mỗi phần tử có thời gian xử lý tương đương, chunk lớn thường hợp lý. Nếu thời gian xử lý lệch mạnh, chunk nhỏ hơn hoặc scheduling động có thể cải thiện makespan.

## 5. Lập lịch tĩnh (static scheduling)

Với **static scheduling**, công việc được chia và gán cho worker trước hoặc ở đầu vòng lặp. Mỗi worker thường biết phần việc của mình mà không cần liên tục lấy task từ một hàng đợi chung.

Ví dụ chia 16 phần tử cho 4 worker:

    Worker 0: 0 1 2 3
    Worker 1: 4 5 6 7
    Worker 2: 8 9 10 11
    Worker 3: 12 13 14 15

Ưu điểm:

- Chi phí lập lịch thấp.
- Phân phối dễ dự đoán.
- Có thể giữ locality tốt nếu mỗi worker xử lý vùng dữ liệu liên tiếp.
- Phù hợp khi mỗi phần tử có chi phí gần tương đương.

Hạn chế:

- Khó thích ứng nếu thời gian từng phần tử thay đổi.
- Worker xong sớm có thể phải chờ worker chậm nhất.
- Dữ liệu phân phối không đều có thể gây imbalance lớn.

### 5.1. Static theo block và static theo vòng

Có thể chia theo block liên tiếp hoặc phân phối vòng:

    Block:
      W0: 0 1 2 3
      W1: 4 5 6 7
      W2: 8 9 10 11
      W3: 12 13 14 15

    Cyclic:
      W0: 0 4 8 12
      W1: 1 5 9 13
      W2: 2 6 10 14
      W3: 3 7 11 15

Block scheduling thường có locality tốt khi các phần tử kề nhau truy cập vùng nhớ gần nhau. Cyclic scheduling có thể phân tán các phần tử nặng đều hơn nếu chi phí có tính chu kỳ theo chỉ số, nhưng có thể làm giảm locality.

## 6. Lập lịch động (dynamic scheduling)

Với **dynamic scheduling**, worker lấy công việc từ hàng đợi khi sẵn sàng. Worker hoàn tất sớm có thể nhận thêm việc thay vì ngồi chờ worker khác.

Mô hình:

    Hàng đợi task: [T1][T2][T3][T4][T5]...
                    |   |   |   |
                    v   v   v   v
                   W0  W1  W2  W3

Ưu điểm:

- Thích ứng tốt hơn khi thời gian task không đồng đều.
- Worker rảnh có thể tiếp tục xử lý.
- Giảm thời gian nhàn rỗi do phân phối ban đầu không chính xác.

Hạn chế:

- Mỗi lần lấy task có chi phí.
- Hàng đợi chung có thể bị tranh chấp.
- Thứ tự thực thi khó dự đoán.
- Có thể giảm locality nếu worker liên tục nhận dữ liệu ở nhiều vùng khác nhau.

Dynamic scheduling thường phù hợp khi thời gian xử lý từng phần tử biến thiên hoặc không thể dự đoán trước. Nếu task rất nhỏ, cần gom thành chunk để giảm số lần truy cập hàng đợi.

## 7. Guided scheduling và các chính sách kết hợp

**Guided scheduling** thường bắt đầu bằng chunk lớn rồi giảm dần kích thước chunk khi số công việc còn lại giảm. Mục tiêu là giảm overhead ở đầu vòng lặp nhưng vẫn giữ khả năng cân bằng ở giai đoạn cuối.

Một cách hình dung:

    Đầu vòng lặp:   [chunk lớn] [chunk lớn] [chunk lớn]
    Giữa vòng lặp:  [chunk vừa] [chunk vừa] [chunk vừa]
    Cuối vòng lặp:  [chunk nhỏ] [chunk nhỏ] ...

Kích thước chunk chính xác phụ thuộc implementation và tham số tối thiểu. Guided scheduling không phải luôn nhanh hơn dynamic; cần benchmark với workload thực tế.

Một số hệ thống còn hỗ trợ:

- **Work queue:** mọi worker lấy task từ một hàng đợi chung.
- **Per-worker queue:** mỗi worker có hàng đợi riêng để giảm tranh chấp.
- **Work stealing:** worker hết việc lấy task từ hàng đợi của worker khác.
- **Priority scheduling:** task có độ ưu tiên cao được chọn trước.
- **Affinity-aware scheduling:** ưu tiên chạy task gần dữ liệu hoặc trên CPU đã từng chạy task đó.

Các chính sách có thể kết hợp. Ví dụ, hệ thống dùng hàng đợi riêng, work stealing khi worker cạn việc và affinity để giữ locality.

## 8. Work stealing

**Work stealing** là chiến lược trong đó mỗi worker thường có hàng đợi task riêng. Worker lấy task từ hàng đợi của mình; khi hết việc, nó tìm và lấy một task từ worker khác.

Mô hình:

    Queue W0: [A][B][C]       Queue W1: [D]
           |                       |
           v                       v
          W0                      W1
                                   |
                                   | hết việc
                                   v
                            steal một task từ W0

Work stealing có thể giảm tranh chấp trên một hàng đợi toàn cục và thích ứng với workload có thời gian task khác nhau. Nó thường xuất hiện trong runtime task, fork-join framework và bộ lập lịch song song.

### 8.1. Vì sao steal từ đầu hoặc cuối hàng đợi?

Một thiết kế thường dùng là worker sở hữu deque (double-ended queue):

- Worker chủ lấy task từ một đầu theo thứ tự thuận tiện cho locality.
- Worker khác steal từ đầu còn lại.

Việc này giảm xung đột khi worker chủ và thief thao tác đồng thời, nhưng chi tiết phụ thuộc thuật toán và cấu trúc dữ liệu. Không phải mọi runtime đều dùng cùng hướng lấy task.

### 8.2. Giới hạn của work stealing

Work stealing không loại bỏ mọi chi phí:

- Tìm worker có việc và lấy task tốn thời gian.
- Nhiều thief có thể tranh cùng một queue.
- Task bị chuyển sang worker khác có thể làm dữ liệu lạnh cache.
- Task có phụ thuộc chưa sẵn sàng không thể được thực thi ngay.
- Với workload rất nhỏ, chi phí steal có thể lớn hơn phần tính toán còn lại.

Vì vậy, work stealing thường kết hợp task granularity đủ lớn và cơ chế giữ affinity khi có lợi.

## 9. Task graph và critical path

Không phải mọi task đều độc lập. Một số task chỉ có thể bắt đầu khi các task tiền nhiệm hoàn tất. Có thể biểu diễn chương trình thành **task graph**:

    A -----> C -----> E
      \       ^
       \     /
        -> B

Trong sơ đồ, C cần A và B hoàn tất trước khi chạy; E cần C. Những cạnh thể hiện quan hệ phụ thuộc.

**Critical path** là đường phụ thuộc dài nhất tính theo tổng thời gian task. Dù có nhiều worker, thời gian hoàn thành không thể nhỏ hơn độ dài critical path:

\[
T_P \geq T_{\text{critical path}}
\]

Nếu một task nằm trên critical path bị chậm, toàn bộ chương trình có thể bị kéo dài. Cân bằng số lượng task giữa các worker không giải quyết được giới hạn do phụ thuộc tuần tự này.

### 9.1. Ví dụ pipeline

Một pipeline xử lý dữ liệu có thể gồm:

1. Đọc dữ liệu.
2. Giải mã.
3. Biến đổi.
4. Nén.
5. Ghi kết quả.

Các phần tử khác nhau có thể đi qua các giai đoạn đồng thời. Tuy nhiên, trong một phần tử, giai đoạn nén có thể phải chờ biến đổi hoàn tất. Nếu một giai đoạn chậm hơn nhiều, nó trở thành bottleneck và tạo hàng đợi ở phía trước.

### 9.2. Granularity trong task graph

Task quá lớn có thể làm giảm số nhánh song song sẵn có. Task quá nhỏ làm tăng số node, cạnh, metadata và chi phí quản lý graph. Cần chọn mức chia để:

- Có đủ task sẵn sàng cho các worker.
- Không tạo quá nhiều task rỗng hoặc task rất ngắn.
- Giữ được phụ thuộc cần thiết mà không thêm barrier thừa.
- Giữ dữ liệu gần worker sẽ sử dụng nó.

## 10. Scheduling overhead đến từ đâu?

Scheduling overhead là phần công việc quản lý để đưa task đến nơi thực thi và thu kết quả. Nó có thể gồm:

- Tạo đối tượng task, closure hoặc future.
- Đưa task vào hàng đợi và lấy task ra.
- Đồng bộ queue bằng mutex hoặc atomic.
- Đánh thức worker đang ngủ.
- Context switch giữa các luồng.
- Theo dõi trạng thái task, dependency và cancellation.
- Thu gom bộ nhớ hoặc giải phóng tài nguyên sau task.
- Trao đổi dữ liệu và chuyển task giữa các CPU.

### 10.1. Chi phí cố định và chi phí theo task

Một mô hình gần đúng cho N task:

\[
T_{\text{overhead}} \approx T_{\text{startup}} +
N \cdot t_{\text{schedule}} + T_{\text{sync}}
\]

Trong đó t_schedule là chi phí trung bình để tạo/đưa/lấy một task. Đây chỉ là mô hình ước lượng; chi phí thực tế có thể phụ thuộc contention, kích thước queue và trạng thái worker.

Nếu mỗi task có thời gian tính toán t_work, tỷ lệ overhead xấp xỉ:

\[
R = \frac{t_{\text{schedule}}}
{t_{\text{work}} + t_{\text{schedule}}}
\]

Khi t_work nhỏ, R tăng. Gom nhiều đơn vị công việc thành một chunk có thể giảm số lần lập lịch.

### 10.2. Worker startup và thread pool

Tạo thread/process mới cho từng task có thể tốn chi phí cấp phát stack, khởi tạo runtime và đăng ký với hệ điều hành. **Thread pool** giữ sẵn một nhóm worker để tái sử dụng:

- Producer tạo task và đưa vào queue.
- Worker đang rảnh lấy task.
- Worker chạy task rồi quay lại queue.

Thread pool giảm chi phí tạo/hủy luồng liên tục, nhưng pool có kích thước hữu hạn. Nếu task chặn lâu hoặc pool quá nhỏ, queue có thể tăng và latency tăng. Nếu pool quá lớn, oversubscription và contention có thể làm giảm throughput.

### 10.3. Barrier và đồng bộ toàn cục

Barrier buộc các worker chờ cho đến khi mọi worker trong nhóm đến cùng một điểm. Barrier hữu ích khi thuật toán có các pha rõ ràng, nhưng một worker chậm có thể khiến tất cả worker khác đứng chờ.

Nếu vòng lặp có nhiều barrier nhỏ, chi phí chờ và đồng bộ có thể đáng kể. Khi có thể, thiết kế task dependency hoặc pipeline có thể giảm đồng bộ toàn cục, nhưng phải giữ đúng quan hệ dữ liệu.

## 11. Locality, cache và NUMA

Phân phối công việc chỉ dựa trên số task có thể bỏ qua vị trí dữ liệu. CPU thường truy cập nhanh hơn khi dữ liệu còn trong cache gần lõi. Nếu task liên tục chuyển giữa worker hoặc đọc dữ liệu ở vùng nhớ xa, hiệu năng có thể giảm dù tải nhìn bề ngoài cân bằng.

### 11.1. Cache locality

Nếu các phần tử liên tiếp nằm trong cùng cache line, một worker xử lý một block liên tiếp có thể tận dụng cache tốt. Static block scheduling thường có lợi thế này.

Ngược lại, cyclic scheduling hoặc dynamic scheduling với chunk quá nhỏ có thể khiến nhiều worker chạm vào các vùng dữ liệu xen kẽ, làm tăng cache miss hoặc cache-line bouncing.

### 11.2. False sharing

**False sharing** xảy ra khi các worker cập nhật các biến khác nhau nhưng các biến nằm trên cùng cache line. CPU phải phối hợp quyền sở hữu cache line giữa các lõi, làm giảm hiệu năng dù chương trình không có race logic trên cùng biến.

Ví dụ:

~~~c
struct Counters {
    long count_a;
    long count_b;
};
~~~

Nếu worker A liên tục cập nhật count_a và worker B cập nhật count_b, hai biến có thể nằm cùng cache line. Padding hoặc bố trí dữ liệu theo cache line có thể giảm false sharing, nhưng cần đo trước vì padding tăng dung lượng bộ nhớ và phụ thuộc kiến trúc.

False sharing là vấn đề hiệu năng; nó không giống data race. Hai luồng vẫn có thể cập nhật hai biến riêng biệt một cách đúng đắn nhưng chậm do cache coherence.

### 11.3. NUMA

Trên hệ thống NUMA (Non-Uniform Memory Access), thời gian truy cập RAM phụ thuộc vị trí bộ nhớ so với CPU socket hoặc node. Một worker chạy trên node này nhưng liên tục truy cập dữ liệu nằm ở node khác có thể chịu độ trễ và băng thông kém hơn.

Các chiến lược:

- First-touch: khởi tạo dữ liệu trên node mà worker dự kiến sử dụng.
- CPU affinity: giữ worker gần CPU hoặc node chứa dữ liệu.
- Chia partition theo NUMA node.
- Hạn chế di chuyển task nếu dữ liệu lớn và locality quan trọng.

Affinity quá cứng có thể làm mất cơ hội cân bằng tải khi một node bận hơn. Cần cân bằng giữa locality và khả năng di chuyển công việc.

## 12. Ví dụ vòng lặp song song với OpenMP

OpenMP cung cấp các chính sách scheduling cho vòng lặp song song. Ví dụ:

~~~c
#include <omp.h>
#include <stdio.h>

int main(void) {
    const int n = 1000000;
    double sum = 0.0;

    #pragma omp parallel for reduction(+:sum) schedule(static)
    for (int i = 0; i < n; ++i) {
        sum += 1.0 / (i + 1);
    }

    printf("sum = %.6f\n", sum);
    return 0;
}
~~~

reduction tạo cách kết hợp kết quả cục bộ của các worker để tránh nhiều luồng cập nhật trực tiếp cùng biến sum mà không đồng bộ. schedule(static) phân phối iteration theo cách tĩnh.

### 12.1. Static, dynamic và guided

Có thể thay phần schedule:

~~~c
#pragma omp parallel for schedule(static)
for (int i = 0; i < n; ++i) {
    work(i);
}

#pragma omp parallel for schedule(dynamic, 64)
for (int i = 0; i < n; ++i) {
    work(i);
}

#pragma omp parallel for schedule(guided, 64)
for (int i = 0; i < n; ++i) {
    work(i);
}
~~~

- static: chia iteration trước; có thể chỉ định chunk size nếu muốn.
- dynamic: worker lấy chunk tiếp theo khi hoàn thành chunk hiện tại; số 64 là chunk size tối thiểu theo dạng khai báo này.
- guided: chunk thường bắt đầu lớn và giảm dần, không nhỏ hơn chunk size tối thiểu đã chỉ định (ngoại trừ chunk cuối).

Chi tiết phân phối chính xác phụ thuộc OpenMP implementation và dạng schedule. Khi không chỉ định chunk, implementation áp dụng quy tắc mặc định của OpenMP.

### 12.2. Chọn schedule theo workload

| Đặc điểm workload | Chính sách thường đáng thử | Lý do |
|---|---|---|
| Mỗi iteration có chi phí gần như nhau | static | Overhead thấp và locality tốt |
| Chi phí biến thiên mạnh, khó dự đoán | dynamic | Worker rảnh lấy thêm chunk |
| Muốn giảm overhead đầu vòng lặp nhưng cân bằng ở cuối | guided | Chunk lớn trước, nhỏ dần sau |
| Dữ liệu có locality theo block | static theo block | Giữ vùng dữ liệu gần worker |
| Chi phí biến thiên theo mẫu tuần hoàn | static cyclic hoặc dynamic | Cần đo theo cách dữ liệu phân bố |

Không nên chọn dynamic chỉ vì muốn cân bằng tải. Nếu static đã cân bằng tốt và có locality tốt hơn, dynamic có thể làm chậm chương trình.

## 13. Ví dụ thread pool và hàng đợi task

Một thread pool thường gồm:

- Một hàng đợi chứa task đang chờ.
- Một nhóm worker thread.
- Cơ chế đồng bộ để worker lấy task an toàn.
- Cơ chế báo kết quả, exception hoặc trạng thái hoàn tất.
- Chính sách giới hạn số task đang chờ.

Mô hình:

    Producer
       |
       | submit(task)
       v
    +--------------------+
    | Task queue         |
    +--------------------+
      |       |       |
      v       v       v
     W0      W1      W2
      |       |       |
      +-------+-------+
              |
              v
       Kết quả / completion

### 13.1. Hàng đợi không giới hạn có thể gây vấn đề

Nếu producer tạo task nhanh hơn tốc độ worker hoàn tất, hàng đợi tăng liên tục. Hệ quả:

- Bộ nhớ dùng cho task và dữ liệu đính kèm tăng.
- Thời gian chờ trước khi task bắt đầu tăng.
- Latency của request tăng dù worker vẫn bận.
- Khi quá tải, hệ thống có thể hết bộ nhớ hoặc mất khả năng phản hồi.

**Bounded queue** giới hạn số task chờ. Khi hàng đợi đầy, producer phải chờ, giảm tốc độ, từ chối công việc hoặc áp dụng chính sách backpressure.

### 13.2. Chọn số worker

Với workload CPU-bound, số worker ban đầu thường được thử quanh số logical processors có thể sử dụng. Nhưng đây chỉ là mốc thử nghiệm:

- SMT không tương đương thêm một lõi vật lý.
- Runtime có thể có giới hạn song song riêng.
- Tiến trình có thể bị giới hạn CPU bởi container hoặc cgroup.
- Một số worker có thể chờ memory bandwidth hoặc khóa.
- Các tác vụ nền của hệ thống cũng dùng CPU.

Với workload I/O-bound, có thể cần nhiều worker hơn số logical processors vì nhiều worker ở trạng thái chờ. Tuy nhiên, tăng worker quá mức có thể làm tăng số kết nối đồng thời, áp lực bộ nhớ và contention ở backend.

### 13.3. Tránh pool starvation

Pool starvation xảy ra khi mọi worker bị chiếm bởi task đang chờ một công việc khác cũng cần chạy trên cùng pool. Ví dụ, mỗi worker submit một task con rồi chặn chờ task con hoàn tất; nếu không còn worker rảnh để chạy task con, hệ thống có thể bị kẹt.

Giải pháp có thể gồm:

- Tránh chặn worker khi đợi task con trong cùng pool.
- Dùng async continuation hoặc cơ chế giúp worker thực thi task khác trong lúc chờ.
- Tách pool theo loại công việc nếu có lý do và giới hạn rõ ràng.
- Dùng structured concurrency hoặc task runtime có hỗ trợ dependency phù hợp.

Tách nhiều pool không tự động tốt hơn: nó có thể gây phân mảnh tài nguyên và làm một pool rảnh trong khi pool khác quá tải.

## 14. Độ hạt trong các mô hình xử lý thực tế

### 14.1. Xử lý ảnh

Một ảnh 8.000 × 8.000 pixel có thể được chia thành tile:

- Tile lớn: ít task, locality tốt, nhưng vùng có nhiều chi phí xử lý có thể làm worker chậm.
- Tile nhỏ: nhiều cơ hội phân phối, cân bằng tốt hơn nếu độ phức tạp thay đổi theo vùng, nhưng tăng overhead và có thể tạo nhiều biên tile.

Nếu bộ lọc cần đọc pixel lân cận, tile cần vùng halo/overlap để worker có đủ dữ liệu ở biên. Khi ghép kết quả, phải bảo đảm không ghi chồng sai vùng.

### 14.2. Xử lý tập dữ liệu

Với một mảng số lớn, chia block liên tiếp giúp tận dụng cache và prefetcher. Nếu mỗi phần tử có chi phí tính toán gần nhau, static block thường là điểm bắt đầu tốt.

Nếu một số phần tử kích hoạt nhánh tính toán nặng, dynamic chunking có thể giảm imbalance. Tuy nhiên, chunk quá nhỏ làm worker đọc dữ liệu rải rác và giảm locality.

### 14.3. Máy chủ xử lý request

Request không đồng nhất: request đọc cache có thể hoàn tất nhanh, request gọi dịch vụ ngoài có thể chờ lâu, request báo cáo có thể cần nhiều CPU và bộ nhớ.

Một server có thể dùng:

- Event loop để quản lý socket và I/O.
- Thread pool cho tác vụ blocking hoặc CPU-bound.
- Queue giới hạn để kiểm soát số công việc chờ.
- Priority hoặc deadline cho loại request quan trọng.
- Rate limit và admission control để từ chối tải vượt khả năng.

Nếu tất cả request được đưa vào cùng một FIFO queue, request dài ở đầu hàng có thể làm request ngắn chờ lâu (head-of-line blocking). Có thể dùng queue theo loại công việc, mức ưu tiên hoặc deadline, nhưng phải tránh starvation của nhóm ưu tiên thấp.

## 15. Priority, deadline và công bằng

Không phải mọi task đều có mức quan trọng giống nhau. Scheduler có thể xét:

- Priority: mức ưu tiên tương đối.
- Deadline: thời điểm task cần hoàn tất.
- Fairness: cơ hội nhận CPU hoặc worker giữa các task/tenant.
- Age: thời gian task đã chờ.
- Cost estimate: thời gian hoặc tài nguyên dự kiến.

### 15.1. Priority inversion và starvation

Nếu task ưu tiên thấp giữ khóa cần bởi task ưu tiên cao, task cao có thể phải chờ. Đây là một dạng priority inversion. Nếu scheduler liên tục chọn task ưu tiên cao, task ưu tiên thấp có thể bị starvation.

Các chính sách giảm rủi ro:

- Aging: tăng ưu tiên dần theo thời gian chờ.
- Giới hạn thời gian chiếm worker.
- Dùng priority inheritance ở nơi phù hợp với mutex và scheduler hỗ trợ.
- Đặt quota cho từng nhóm hoặc tenant.
- Tránh để task giữ khóa trong lúc chờ I/O dài.

### 15.2. Deadline scheduling

Với task có deadline, scheduler có thể ưu tiên task có deadline gần. Nhưng deadline gần không phải lúc nào cũng đồng nghĩa task đó có thể hoàn tất kịp; cần ước lượng chi phí và kiểm soát admission.

Trong hệ thống thời gian thực, việc chứng minh deadline cần mô hình thời gian thực và giới hạn worst-case execution time (WCET). Scheduler ưu tiên theo deadline đơn thuần không bảo đảm mọi deadline đều được đáp ứng khi hệ thống bị quá tải.

## 16. Backpressure và admission control

Khi tốc độ đến của công việc lớn hơn tốc độ xử lý trong thời gian đủ dài, queue tăng. Không có chiến lược lập lịch nào có thể làm hệ thống xử lý vô hạn tải vượt công suất.

**Backpressure** làm chậm hoặc giới hạn producer để không đẩy thêm công việc vào một hệ thống đã quá tải. **Admission control** quyết định có nhận task mới hay từ chối ngay.

Một số chính sách:

- Giới hạn số task đang chờ.
- Giới hạn số task đang chạy.
- Từ chối request với mã quá tải hoặc retry-after.
- Giảm chất lượng xử lý khi tải cao nếu nghiệp vụ cho phép.
- Giới hạn concurrency theo tenant hoặc loại tác vụ.
- Dùng timeout và deadline để bỏ công việc không còn giá trị.

Queue dài có thể làm throughput trông cao trong thời gian ngắn nhưng latency tăng mạnh. Giới hạn queue giúp giữ thời gian chờ có thể kiểm soát và tránh cạn bộ nhớ.

## 17. Đo lường load balancing và scheduling

Không thể chọn granularity chỉ bằng cảm giác. Cần đo cả thời gian tính toán và chi phí quản lý.

### 17.1. Các chỉ số quan trọng

- **Makespan:** thời gian từ khi bắt đầu đến khi task cuối cùng hoàn tất.
- **Throughput:** số công việc hoàn tất trên một đơn vị thời gian.
- **Latency:** thời gian từ khi nhận task đến khi hoàn tất; nên xem p50, p95 và p99.
- **Queue wait:** thời gian task nằm trong queue trước khi chạy.
- **Execution time:** thời gian worker thực sự chạy task.
- **Worker utilization:** tỷ lệ thời gian worker có việc hữu ích.
- **Scheduling overhead:** thời gian tạo, phân phối và quản lý task.
- **Imbalance:** độ lệch thời gian làm việc giữa worker.
- **Memory bandwidth/cache misses:** giúp nhận diện bottleneck bộ nhớ và locality.

### 17.2. Đo imbalance

Nếu Wᵢ là thời gian worker i thực hiện công việc hữu ích, một chỉ số đơn giản là:

\[
I = \frac{\max_i W_i}{\frac{1}{P}\sum_i W_i}
\]

I gần 1 cho thấy tổng thời gian hữu ích giữa worker khá đều. I lớn hơn 1 nhiều cho thấy có worker chịu tải cao hơn mức trung bình.

Chỉ số này không phản ánh đầy đủ thời gian chờ, overhead hoặc critical path. Nên ghi thêm thời gian worker idle và thời gian task chờ queue.

### 17.3. Benchmark có kiểm soát

Một quy trình đo:

1. Chọn workload đại diện và cố định dữ liệu đầu vào.
2. Chạy phiên bản tuần tự để lấy baseline.
3. Đo static scheduling với vài chunk size.
4. Đo dynamic và guided với cùng số worker.
5. Thay đổi số worker quanh số CPU logic khả dụng.
6. Lặp nhiều lần, có warm-up và ghi phân vị latency.
7. Kiểm tra kết quả tính toán giống nhau giữa các cấu hình.
8. Ghi CPU utilization, context switch, cache miss hoặc memory bandwidth nếu công cụ hỗ trợ.
9. Thử lại với dữ liệu có độ biến thiên khác nhau.

Không so sánh hai cấu hình khi một cấu hình chạy trên dữ liệu cache nóng và cấu hình kia chạy cache lạnh, hoặc khi tải nền thay đổi lớn. Nên báo cáo cả điều kiện máy, runtime, compiler và số worker.

## 18. Ví dụ benchmark đơn giản với Python

Đoạn mã dưới đây minh họa cách đo ảnh hưởng của chunk size khi các chunk được gửi vào hàng đợi của ProcessPoolExecutor. Worker rảnh sẽ lấy task tiếp theo từ pool; đây là cách phân phối theo hàng đợi ở mức ứng dụng, không phải phép so sánh đầy đủ mọi chính sách static/dynamic của một runtime song song. Ví dụ dùng nhiều tiến trình vì các bản CPython có GIL thường không chạy song song bytecode CPU-bound bằng nhiều thread.

~~~python
from concurrent.futures import ProcessPoolExecutor
from time import perf_counter

def work_range(bounds):
    start, end = bounds
    total = 0
    for value in range(start, end):
        total += (value % 97) * (value % 89)
    return total

def make_chunks(total_items, chunk_size):
    return [
        (start, min(start + chunk_size, total_items))
        for start in range(0, total_items, chunk_size)
    ]

def run_benchmark(total_items, chunk_size, workers):
    chunks = make_chunks(total_items, chunk_size)
    start_time = perf_counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(work_range, chunks))
    elapsed = perf_counter() - start_time
    return sum(results), elapsed, len(chunks)

if __name__ == "__main__":
    total_items = 2_000_000
    workers = 4

    for chunk_size in (500_000, 100_000, 20_000, 5_000):
        result, elapsed, chunk_count = run_benchmark(
            total_items, chunk_size, workers
        )
        print(
            f"chunk={chunk_size:>7}, tasks={chunk_count:>4}, "
            f"time={elapsed:.3f}s, result={result}"
        )
~~~

Ví dụ này có một số giới hạn:

- Mỗi chunk có chi phí tính toán gần như tương đương, nên static partition có thể đã đủ tốt.
- ProcessPoolExecutor có chi phí serialize, truyền tham số, IPC và khởi tạo worker.
- Pool được tạo lại trong mỗi lượt đo nên thời gian bao gồm startup; nếu muốn đo riêng thời gian task, cần giữ pool sống qua nhiều lượt.
- Kết quả phụ thuộc CPU, hệ điều hành, Python runtime và trạng thái máy.
- Đây không phải benchmark chuẩn để kết luận chunk size tối ưu cho mọi workload.

Để mô phỏng workload không đồng đều, có thể thay work_range bằng hàm có lượng tính toán phụ thuộc vào start hoặc dữ liệu. Khi đó, so sánh cách phân phối chunk và độ lệch thời gian giữa worker sẽ có ý nghĩa hơn.

## 19. Quy trình chọn granularity trong thực tế

Một cách tiếp cận thực dụng:

1. **Đo baseline:** xác định thời gian tuần tự và phần công việc có thể song song.
2. **Chọn đơn vị dữ liệu tự nhiên:** ví dụ block mảng, tile ảnh, request batch hoặc node trong task graph.
3. **Bắt đầu với static:** nếu chi phí công việc tương đối đồng đều, dùng static để có overhead thấp.
4. **Đo thời gian mỗi worker:** nếu có imbalance rõ, thử chunk nhỏ hơn hoặc dynamic/guided.
5. **Theo dõi overhead:** nếu số task tăng nhưng throughput giảm, tăng chunk size hoặc gom task.
6. **Kiểm tra locality:** quan sát cache miss, NUMA và thời gian truy cập bộ nhớ.
7. **Điều chỉnh số worker:** tránh oversubscription và tính đến giới hạn CPU của môi trường triển khai.
8. **Đặt giới hạn queue:** nếu workload đến liên tục, dùng backpressure và admission control.
9. **Xác minh tính đúng đắn:** kiểm tra race, thứ tự kết quả, dependency và lỗi khi hủy task.
10. **Đo lại dưới tải đại diện:** không chọn cấu hình chỉ dựa trên microbenchmark.

Mục tiêu là tìm điểm cân bằng giữa khả năng phân phối, overhead, locality và độ trễ của toàn hệ thống.

## 20. Task scheduler và CPU scheduler là hai tầng khác nhau

Trong một ứng dụng song song, thường có hai tầng lập lịch:

1. **Task scheduler của runtime hoặc framework** quyết định task nào được giao cho worker nào.
2. **CPU scheduler của hệ điều hành** quyết định software thread/worker thread nào được chạy trên logical processor nào.

Mô hình:

    Các task của ứng dụng
          |
          v
    Task scheduler / runtime
          |
          v
    Worker threads
          |
          v
    OS CPU scheduler
          |
          v
    Logical processors / CPU cores

Task scheduler có thể cân bằng task giữa worker, nhưng không kiểm soát hoàn toàn CPU scheduler. Nếu máy đang chạy nhiều tiến trình khác, worker thread có thể phải chờ CPU dù task queue còn việc.

Ngược lại, CPU scheduler của hệ điều hành có thể phân phối công bằng thời gian CPU giữa các thread nhưng không hiểu ý nghĩa nghiệp vụ của từng task. Nó không biết task A là một tile ảnh nặng hay task B là một request có deadline, trừ khi ứng dụng cung cấp thông tin qua cơ chế ưu tiên hoặc chính sách nền tảng.

Vì vậy, khi đo thấy worker chậm, cần xác định nguyên nhân thuộc tầng nào:

- Task queue không có việc để giao.
- Task scheduler bị contention.
- Worker đang chờ khóa hoặc dữ liệu.
- Worker thread runnable nhưng OS chưa cấp CPU.
- CPU đang bị giới hạn bởi quota hoặc affinity.
- CPU có việc nhưng bị giới hạn bởi memory bandwidth hoặc cache miss.

## 21. Work-conserving và fairness

Một scheduler được gọi là **work-conserving** nếu có worker đủ điều kiện chạy và còn task sẵn sàng thì scheduler cố gắng không để worker đó rảnh. Đây là mục tiêu hữu ích để giảm idle time, nhưng có thể xung đột với locality hoặc fairness.

Ví dụ, worker W0 đang gần dữ liệu của task T. Nếu W1 rảnh và lấy T ngay, hệ thống giảm thời gian idle nhưng có thể phải di chuyển dữ liệu qua cache hoặc NUMA node. Nếu giữ T cho W0, locality tốt hơn nhưng W1 phải chờ.

**Fairness** là cách phân chia cơ hội sử dụng tài nguyên. Một scheduler có thể tối ưu makespan của toàn workload nhưng khiến một task hoặc tenant chờ lâu. Ngược lại, ưu tiên fairness có thể làm tổng thời gian hoàn thành tăng.

Thiết kế hệ thống thường cần xác định rõ mục tiêu:

- Tối đa hóa throughput tổng.
- Giảm p99 latency.
- Đảm bảo mỗi tenant nhận một phần tài nguyên công bằng.
- Đáp ứng deadline.
- Giữ locality và giảm di chuyển dữ liệu.

Không có một chính sách duy nhất tối ưu đồng thời mọi mục tiêu.

## 22. Tính xác định và thứ tự hoàn tất

Khi dùng dynamic scheduling hoặc work stealing, thứ tự task bắt đầu và hoàn tất có thể thay đổi giữa các lần chạy. Nếu chương trình giả định task luôn hoàn tất theo thứ tự đầu vào, kết quả có thể sai.

Ví dụ, task A và B cùng cập nhật một cấu trúc dùng chung. Nếu không có đồng bộ hoặc thiết kế phân vùng dữ liệu, thứ tự xen kẽ có thể làm kết quả khác nhau. Dù từng task độc lập về mặt dữ liệu, kết quả thu về từ worker vẫn có thể đến theo thứ tự khác với thứ tự submit.

Các cách quản lý:

- Gắn sequence number hoặc chỉ số đầu vào vào kết quả.
- Gom kết quả theo index thay vì thứ tự completion.
- Dùng reduction với phép kết hợp phù hợp.
- Thiết kế task độc lập và tránh cập nhật trạng thái chung nếu có thể.
- Đồng bộ đúng khi nhiều task cùng sửa dữ liệu.

Đối với phép cộng số thực, thứ tự cộng có thể ảnh hưởng kết quả do sai số làm tròn. Parallel reduction có thể cho kết quả hơi khác chạy tuần tự dù không có race condition. Nếu cần tính tái lập nghiêm ngặt, phải chọn thuật toán reduction xác định và quy tắc số học phù hợp.

## 23. Thực hành: tìm chunk size phù hợp

Thực hiện bài thực hành trên một workload có thể chia thành nhiều phần độc lập, chẳng hạn xử lý mảng, lọc ảnh hoặc tính tổng các đoạn dữ liệu.

### Phần A — Tạo baseline

1. Viết phiên bản tuần tự.
2. Ghi thời gian chạy, kết quả và kích thước dữ liệu.
3. Lặp nhiều lần và lấy median, p95 nếu phép đo đủ dài.
4. Giữ nguyên đầu vào cho các cấu hình sau.

### Phần B — Chia block tĩnh

1. Chia dữ liệu thành P block bằng nhau cho P worker.
2. Đo thời gian từng worker.
3. Tính makespan và chỉ số imbalance.
4. Kiểm tra locality và kết quả cuối.

### Phần C — Thử chunk nhỏ hơn

1. Chia dữ liệu thành nhiều chunk hơn số worker.
2. Dùng dynamic queue hoặc scheduler hỗ trợ dynamic.
3. Đo thời gian queue wait, execution và overhead.
4. Tăng/giảm chunk size theo từng bước.
5. Tìm điểm mà giảm imbalance còn đáng giá so với overhead tăng thêm.

### Phần D — Thử workload không đồng đều

1. Tạo dữ liệu khiến một số phần tử cần nhiều tính toán hơn.
2. So sánh static, dynamic và guided.
3. Quan sát worker nào hoàn tất sớm và worker nào trở thành critical tail.
4. Thử work stealing nếu runtime hỗ trợ.
5. Kiểm tra xem dynamic có làm giảm locality hoặc tăng cache miss không.

### Phần E — Thử số worker

1. Chạy với 1, 2, 4, 8 worker hoặc các mức phù hợp với máy.
2. Ghi speedup và efficiency.
3. Kiểm tra CPU quota nếu chạy trong container.
4. Xem liệu throughput có ngừng tăng khi số worker tăng.
5. Giải thích nguyên nhân dựa trên overhead, memory bandwidth, đồng bộ hoặc phần tuần tự.

### Kết quả cần nộp

- Mã nguồn phiên bản tuần tự và song song.
- Bảng kết quả theo số worker và chunk size.
- Thời gian từng worker hoặc biểu đồ worker utilization.
- Phân tích imbalance và scheduling overhead.
- Lựa chọn chính sách lập lịch và giải thích trade-off.
- Kiểm tra chứng minh kết quả tính toán đúng.

## 24. Những nhầm lẫn thường gặp

- **Chia đều số lượng task không đồng nghĩa cân bằng thời gian.** Task có chi phí khác nhau có thể khiến worker lệch tải.
- **Dynamic scheduling không miễn phí.** Lấy task từ queue, đồng bộ và di chuyển dữ liệu đều có overhead.
- **Task càng nhỏ không phải lúc nào càng tốt.** Task quá nhỏ làm scheduler chiếm tỷ lệ thời gian lớn.
- **Task càng lớn không phải lúc nào càng tốt.** Task lớn làm giảm khả năng phân phối lại và tăng critical tail.
- **Tăng số worker không bảo đảm tăng throughput.** Có thể bị giới hạn bởi phần tuần tự, memory bandwidth, khóa hoặc quota.
- **Work stealing không loại bỏ mọi imbalance.** Task phụ thuộc, task dài không thể chia và locality vẫn giới hạn khả năng cân bằng.
- **Static scheduling không phải lúc nào kém linh hoạt.** Với workload đều, static thường giảm overhead và giữ locality tốt.
- **Một hàng đợi không giới hạn không bảo đảm hệ thống ổn định.** Queue có thể tăng vô hạn khi tải đến vượt công suất.
- **Task scheduler và CPU scheduler không phải một.** Runtime phân phối task cho worker; OS phân phối worker thread lên CPU.
- **Worker utilization cao không đồng nghĩa hiệu năng tốt.** Worker có thể bận spin, chờ khóa hoặc xử lý công việc không hữu ích.
- **Throughput cao không bảo đảm latency thấp.** Queue dài có thể tăng throughput tạm thời nhưng làm p95/p99 xấu đi.
- **Thứ tự hoàn tất task không nhất thiết giống thứ tự submit.** Cần thiết kế cách gom kết quả và xử lý dữ liệu chung.

## 25. Tự kiểm tra

1. Load imbalance ảnh hưởng makespan như thế nào?
2. Vì sao chia đều số task có thể vẫn tạo mất cân bằng?
3. Task granularity là gì? Task quá nhỏ và quá lớn có nhược điểm nào?
4. Chunk size ảnh hưởng số lần lập lịch và locality như thế nào?
5. Static, dynamic và guided scheduling khác nhau ở cách phân phối việc nào?
6. Work stealing hoạt động ra sao và vì sao runtime dùng hàng đợi riêng cho worker?
7. Task graph và critical path giới hạn speedup như thế nào?
8. Scheduling overhead gồm những chi phí nào?
9. Thread pool giúp giảm chi phí gì và có thể gặp pool starvation ra sao?
10. False sharing khác data race như thế nào?
11. NUMA locality ảnh hưởng việc phân phối task ra sao?
12. Vì sao task scheduler và CPU scheduler cần được phân tích ở hai tầng?
13. Bounded queue và backpressure giúp hệ thống tránh quá tải như thế nào?
14. Vì sao phải đo queue wait, p95/p99 latency và worker idle bên cạnh throughput?
15. Khi nào static scheduling phù hợp hơn dynamic scheduling?

Khi hoàn thành bài học và thực hành, người học có thể giải thích mối quan hệ giữa tải, độ hạt và chi phí lập lịch; lựa chọn static, dynamic, guided hoặc work stealing; nhận diện giới hạn do dependency, locality và NUMA; đồng thời đo và điều chỉnh số worker, chunk size và queue policy dựa trên workload thực tế.
