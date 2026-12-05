# Tranh chấp, mất cân bằng tải và chia sẻ giả

Một chương trình song song có thể chạy chậm dù đã chia công việc cho nhiều luồng. Nguyên nhân thường không nằm ở số phép toán của thuật toán tuần tự mà ở cách các luồng dùng chung tài nguyên và cách công việc được phân phối. Khi nhiều luồng cùng tranh một khóa, bộ đếm, hàng đợi hoặc băng thông bộ nhớ, chúng phải chờ nhau. Khi các phần công việc có thời lượng khác nhau, một số luồng kết thúc sớm trong khi luồng khác vẫn bận. Khi các luồng cập nhật những biến độc lập nhưng các biến nằm trên cùng cache line, giao thức nhất quán cache có thể liên tục chuyển quyền sở hữu dòng cache giữa các lõi. Hiện tượng cuối cùng gọi là chia sẻ giả (false sharing).

Ba vấn đề này có thể xuất hiện đồng thời và làm giảm speedup, tăng độ trễ, tiêu thụ nhiều năng lượng hơn hoặc khiến kết quả benchmark khó ổn định. Muốn phân tích một thuật toán song song, ta cần xem cả lượng công việc, chiều dài đường găng, mức tranh chấp, phân bố tải, hành vi cache và chi phí điều phối.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Phân tích song song** và tập trung vào tranh chấp, mất cân bằng tải và chia sẻ giả.

Sau bài học, bạn có thể:

- Phân biệt tranh chấp tài nguyên, mất cân bằng tải, chia sẻ thật và chia sẻ giả.
- Giải thích tác động của khóa, phép toán nguyên tử, bộ đếm nóng và băng thông bộ nhớ.
- Dùng work, span, speedup và efficiency để hiểu giới hạn song song.
- Phân tích vì sao một lịch phân công tĩnh có thể để lõi nhàn rỗi.
- Chọn giữa phân công tĩnh, động, guided scheduling và work stealing.
- Nhận diện false sharing ở mức cache line dù các luồng ghi các biến khác nhau.
- Áp dụng phân vùng dữ liệu, giảm cục bộ, batching, padding và căn chỉnh bộ nhớ.
- Cân bằng kích thước tác vụ với overhead lập lịch.
- Đánh giá ảnh hưởng của NUMA, affinity và I/O dùng chung.
- Thiết kế benchmark và kiểm tra tính đúng đắn của chương trình song song.

## 1. Ba hiện tượng thường làm giảm hiệu năng

### 1.1. Tranh chấp (contention)

Tranh chấp xảy ra khi nhiều luồng cần cùng một tài nguyên có giới hạn tại cùng thời điểm. Tài nguyên có thể là:
- Một mutex hoặc spinlock.
- Một biến nguyên tử được nhiều lõi cập nhật.
- Một hàng đợi dùng chung.
- Một cấu trúc dữ liệu có khóa.
- Một cache line mà nhiều lõi muốn ghi.
- Băng thông RAM, cache, mạng hoặc thiết bị lưu trữ.

Nếu tài nguyên chỉ cho phép một thao tác tại một thời điểm, các luồng còn lại phải chờ hoặc thử lại. Thêm luồng có thể làm tăng số lần chờ thay vì tăng lượng công việc hoàn thành.

Ví dụ, nếu mọi luồng đều cập nhật một biến total được bảo vệ bằng khóa, các phép cộng vốn độc lập bị tuần tự hóa tại vùng khóa.

### 1.2. Mất cân bằng tải (load imbalance)

Mất cân bằng tải xảy ra khi công việc được chia không đều về thời gian thực hiện. Một số luồng có thể hoàn thành sớm và nhàn rỗi, trong khi một vài luồng còn lại xử lý các phần việc nặng.

Ví dụ, chia mảng thành bốn đoạn có cùng số phần tử không bảo đảm mỗi đoạn có cùng chi phí nếu một số phần tử kích hoạt xử lý phức tạp hơn. Trong đồ thị, chia số đỉnh bằng nhau cũng không bảo đảm chia số cạnh hoặc khối lượng duyệt bằng nhau.

### 1.3. Chia sẻ giả (false sharing)

Chia sẻ giả xảy ra khi hai hoặc nhiều luồng truy cập các biến khác nhau nhưng những biến đó nằm trên cùng một cache line, và ít nhất một luồng ghi. Giao thức nhất quán cache phải phối hợp quyền ghi đối với cả cache line, khiến các lõi liên tục vô hiệu hóa hoặc chuyển quyền sở hữu dòng cache.

Các luồng không chia sẻ cùng biến về mặt logic, vì vậy chương trình có thể không có data race. Tuy nhiên, phần cứng quản lý tính nhất quán theo cache line chứ không theo từng biến riêng lẻ.

### 1.4. Bảng phân biệt

| Hiện tượng | Nguyên nhân chính | Dấu hiệu thường thấy | Hướng xử lý |
|---|---|---|---|
| Tranh chấp | Nhiều luồng cần cùng tài nguyên | Thời gian chờ khóa, retry nguyên tử, hàng đợi nóng | Giảm vùng dùng chung, phân mảnh tài nguyên, gom lô |
| Mất cân bằng tải | Phần việc có thời lượng khác nhau | Một số worker nhàn rỗi trong khi worker khác còn chạy | Chia việc tốt hơn, lập lịch động, work stealing |
| Chia sẻ giả | Biến độc lập nằm trên cùng cache line | Cache coherence traffic tăng khi nhiều luồng ghi | Padding, căn chỉnh, bố trí dữ liệu, quyền sở hữu theo vùng |
| Giới hạn băng thông | Nhiều luồng cùng tiêu thụ băng thông hữu hạn | Thêm luồng không tăng throughput | Tăng tái sử dụng dữ liệu, giảm byte truyền, blocking |

Không nên suy luận nguyên nhân chỉ từ việc CPU utilization cao hoặc speedup thấp. Cần đo và kiểm tra cấu trúc truy cập thực tế.

## 2. Mô hình hiệu năng song song

Để hiểu tác động của ba hiện tượng, trước hết cần xác định giới hạn lý thuyết của công việc.

### 2.1. Work và span

- **Work W:** tổng số công việc cần thực hiện nếu chạy trên một bộ xử lý theo mô hình đã chọn.
- **Span S:** độ dài đường phụ thuộc dài nhất; đây là thời gian tối thiểu trong mô hình lý tưởng với số bộ xử lý không giới hạn.

Với P bộ xử lý, thời gian chạy \(T_P\) có cận dưới:

\[
T_P\geq \max\left(\frac{W}{P},S\right)
\]

Cận này cho biết hai giới hạn:
- Không thể làm nhanh hơn W/P vì phải thực hiện tổng lượng công việc W.
- Không thể làm nhanh hơn S vì các bước trên đường găng phụ thuộc tuần tự.

### 2.2. Parallelism

Mức song song tiềm năng được định nghĩa:

\[
\mathcal{P}=\frac{W}{S}
\]

Nếu P lớn hơn nhiều W/S, phần cứng có thể không có đủ công việc độc lập để giữ mọi bộ xử lý bận. Nếu P nhỏ hơn hoặc gần W/S, còn có cơ hội khai thác song song, nhưng tranh chấp và mất cân bằng vẫn có thể làm thời gian thực tế cao hơn cận lý tưởng.

### 2.3. Speedup và efficiency

Speedup:

\[
Speedup(P)=\frac{T_1}{T_P}
\]

Efficiency:

\[
Efficiency(P)=\frac{Speedup(P)}{P}
\]

Nếu speedup là P, efficiency bằng 1 (100%). Trong thực tế, chi phí đồng bộ, lập lịch, giao tiếp, contention và giới hạn bộ nhớ thường làm efficiency thấp hơn 1.

### 2.4. Phần tuần tự và định luật Amdahl

Nếu tỷ lệ f công việc là tuần tự, phần còn lại có thể song song lý tưởng, speedup tối đa theo P bộ xử lý bị giới hạn:

\[
Speedup(P)\leq
\frac{1}{f+\frac{1-f}{P}}
\]

Ngay cả khi không có tranh chấp hay false sharing, một phần tuần tự vẫn giới hạn speedup. Nếu vùng tuần tự là khóa dùng chung, contention làm phần tuần tự hiệu dụng lớn hơn.

### 2.5. Overhead thực tế

Có thể mô tả thời gian thực tế bằng một mô hình khái niệm:

\[
T_P \approx \frac{W}{P}+S+
T_{\text{sync}}+
T_{\text{imbalance}}+
T_{\text{coherence}}+
T_{\text{memory}}
\]

Đây không phải đẳng thức tổng quát chính xác cho mọi hệ thống; các thành phần có thể chồng lấp. Mục đích là nhắc người phân tích xem xét từng nguồn overhead riêng.

## 3. Tranh chấp khóa

Khóa bảo vệ vùng dữ liệu dùng chung để tránh cập nhật đồng thời không an toàn. Tuy nhiên, nếu quá nhiều luồng thường xuyên cần cùng khóa, vùng được bảo vệ trở thành điểm nghẽn.

### 3.1. Vùng tới hạn

Ví dụ:

    lock(mutex)
    shared_total = shared_total + value
    unlock(mutex)

Nếu thao tác bên trong rất ngắn, chi phí lấy/nhả khóa và chờ khóa có thể lớn hơn công việc hữu ích. Khi số luồng tăng, nhiều luồng tranh cùng một khóa.

### 3.2. Tuần tự hóa

Giả sử P luồng đều phải vào cùng vùng tới hạn và vùng này chỉ cho một luồng chạy tại một thời điểm. Nếu tổng thời gian giữ khóa là đáng kể, thông lượng của vùng đó bị giới hạn bởi tốc độ xử lý tuần tự.

Thêm luồng không làm tăng tốc phần bị khóa. Nó có thể làm tăng:
- Số lần chuyển ngữ cảnh.
- Số lần luồng bị đánh thức.
- Chi phí chờ và tranh chấp cache line của khóa.
- Độ trễ đuôi khi một luồng giữ khóa lâu.

### 3.3. Khóa thô và khóa tinh

- **Khóa thô (coarse-grained):** một khóa bảo vệ nhiều dữ liệu. Dễ viết và dễ chứng minh đúng, nhưng có thể hạn chế song song.
- **Khóa tinh (fine-grained):** nhiều khóa bảo vệ các vùng nhỏ hơn. Có thể cho phép nhiều thao tác đồng thời, nhưng tăng độ phức tạp, chi phí quản lý và nguy cơ deadlock.

Không nên chia khóa quá nhỏ nếu thao tác vốn ngắn hoặc phần lớn truy cập vẫn tập trung vào cùng một vùng.

### 3.4. Deadlock và thứ tự khóa

Khi một thao tác cần nhiều khóa, các luồng có thể chờ vòng tròn. Một quy tắc phổ biến là lấy khóa theo thứ tự toàn cục cố định. Quy tắc này giúp tránh chu trình chờ trong những thiết kế phù hợp.

Việc giảm contention không được làm mất tính đúng đắn đồng thời. Mỗi tối ưu cần giữ nguyên bất biến dữ liệu và quy tắc đồng bộ.

## 4. Tranh chấp trên phép toán nguyên tử

Atomic operation cho phép cập nhật biến dùng chung mà không cần một mutex tường minh. Tuy nhiên, atomic không miễn phí và không tự loại bỏ contention.

### 4.1. Bộ đếm dùng chung

Ví dụ:

    parallel_for each item:
        atomic_add(global_count, 1)

Mỗi luồng thực hiện một phép tăng nguyên tử. Nếu tất cả cùng cập nhật một địa chỉ, cache line chứa bộ đếm trở thành điểm nóng. Phần cứng phải phối hợp quyền ghi giữa các lõi.

### 4.2. Chi phí retry

Một số phép toán nguyên tử hoặc cấu trúc lock-free dùng vòng lặp compare-and-swap (CAS). Khi nhiều luồng cùng sửa một vị trí, một luồng thành công có thể khiến các luồng khác phải đọc lại và thử lại.

Lock-free không có nghĩa mọi luồng đều tiến triển nhanh hoặc không có contention. Tính chất lock-free thường bảo đảm có ít nhất một thao tác hoàn thành trong một số điều kiện, nhưng một luồng riêng lẻ vẫn có thể phải thử lại nhiều lần.

### 4.3. Local aggregation

Thay vì cập nhật một bộ đếm chung mỗi phần tử, mỗi luồng có bộ đếm riêng:

    parallel_for worker t:
        local_count[t] = 0
        for item in partition[t]:
            if predicate(item):
                local_count[t] += 1

    total = sum(local_count)

Mỗi luồng cập nhật dữ liệu riêng; sau đó một bước reduction cộng các kết quả. Số thao tác tăng cục bộ vẫn O(N), còn số giá trị cần hợp nhất chỉ là O(P).

Cách này giảm tranh chấp nếu phần hợp nhất nhỏ so với số cập nhật ban đầu.

### 4.4. Sharding

Sharding chia một tài nguyên logic thành nhiều phân vùng. Ví dụ, thay một bộ đếm toàn cục bằng P bộ đếm hoặc một tập bucket. Mỗi luồng cập nhật một phân vùng theo quy tắc xác định, rồi kết quả được hợp nhất.

Cần lưu ý:
- Phân phối không đều có thể làm một shard trở thành điểm nóng.
- Đọc tổng cần hợp nhất nhiều shard.
- Tăng số shard tiêu tốn bộ nhớ.
- Nếu nhiều luồng cùng ghi một shard, contention vẫn tồn tại.

### 4.5. Batching

Nếu một luồng có nhiều cập nhật, có thể gom chúng thành một lô rồi cập nhật tài nguyên dùng chung một lần. Ví dụ, thay 1.000 lần tăng nguyên tử bằng một lần cộng thêm 1.000.

Batching giảm số lần đồng bộ, nhưng có thể làm tăng độ trễ cập nhật và yêu cầu giữ trạng thái cục bộ. Chọn kích thước lô dựa trên throughput và giới hạn độ trễ.

## 5. Tranh chấp bộ nhớ và băng thông

Ngay cả khi không có khóa dùng chung, nhiều luồng vẫn có thể cạnh tranh băng thông bộ nhớ.

### 5.1. Bài toán memory-bound

Một vòng lặp có thể thực hiện ít phép tính trên mỗi byte dữ liệu. Khi nhiều lõi cùng đọc/ghi mảng lớn, băng thông RAM có thể đạt giới hạn trước khi CPU hết khả năng tính toán.

Trong trường hợp này:
- Tăng số luồng ban đầu có thể cải thiện throughput.
- Sau một điểm, thêm luồng không tăng tốc.
- CPU có thể không đạt 100% ở mọi lõi dù hệ thống đã bão hòa bộ nhớ.
- Tối ưu phép tính số học có thể không giúp nhiều bằng giảm lượng dữ liệu truyền.

### 5.2. Arithmetic intensity

Arithmetic intensity là số phép toán số học trên mỗi byte được truyền:

\[
I=\frac{\text{số phép toán}}{\text{số byte truyền}}
\]

Thuật toán có I thấp thường nhạy với băng thông bộ nhớ. Tăng tái sử dụng dữ liệu trong cache hoặc dùng blocking có thể tăng số phép toán trên mỗi byte truyền.

### 5.3. Đọc dùng chung và ghi dùng chung

Nhiều luồng chỉ đọc cùng dữ liệu bất biến thường không gây tranh chấp quyền ghi trên cache line. Nhưng nhiều luồng ghi cùng cache line hoặc cùng vị trí có thể gây giao tiếp nhất quán cache.

Nếu một cấu trúc có cả trường đọc nhiều và trường cập nhật thường xuyên, tách chúng có thể giảm tương tác không cần thiết.

### 5.4. NUMA

Trên hệ thống NUMA, thời gian truy cập bộ nhớ phụ thuộc vị trí node chứa trang dữ liệu. Một luồng chạy trên socket này nhưng liên tục đọc dữ liệu được cấp phát ở socket khác có thể chịu độ trễ và băng thông khác.

Các chiến lược thường dùng:
- Gắn luồng với CPU hoặc nhóm CPU phù hợp (affinity).
- Cấp phát dữ liệu gần node xử lý (first-touch hoặc chính sách NUMA phù hợp).
- Chia dữ liệu theo node.
- Hạn chế truy cập từ xa không cần thiết.

NUMA là vấn đề vị trí dữ liệu và băng thông; không nên nhầm với false sharing.

## 6. Mất cân bằng tải

Mục tiêu phân phối tải là giữ các worker có đủ việc để làm trong suốt thời gian chạy, đồng thời không để overhead lập lịch lấn át công việc hữu ích.

### 6.1. Tải bằng nhau về số lượng chưa chắc bằng nhau về thời gian

Giả sử có 100 tác vụ:
- 90 tác vụ tốn 1 ms.
- 10 tác vụ tốn 20 ms.

Chia mỗi luồng 25 tác vụ có thể tạo thời gian hoàn thành rất khác nhau tùy cách phân bố 10 tác vụ nặng. Nếu nhiều tác vụ nặng rơi vào cùng một luồng, các luồng khác sẽ nhàn rỗi trước.

Đối với đồ thị, số đỉnh không phản ánh đầy đủ công việc nếu bậc đỉnh khác nhau. Đối với xử lý ảnh, vùng có nhiều đối tượng có thể tốn nhiều công hơn vùng nền.

### 6.2. Thời gian hoàn thành phụ thuộc worker chậm nhất

Nếu mỗi worker được giao một phân vùng và không có tái phân phối, thời gian vòng song song gần bằng thời gian của phân vùng chậm nhất cộng overhead:

\[
T_P\approx \max_i W_i + T_{\text{overhead}}
\]

Trong đó \(W_i\) là thời gian xử lý phần việc của worker i. Tổng công việc có thể được chia đều về số phần tử nhưng max \(W_i\) vẫn lớn.

### 6.3. Static scheduling

Static scheduling chia trước các phần việc cho worker. Ví dụ, chia mảng thành P đoạn liên tiếp có kích thước gần bằng nhau.

Ưu điểm:
- Overhead lập lịch thấp.
- Dễ dự đoán quyền sở hữu dữ liệu.
- Có thể cải thiện locality.
- Kết quả thường dễ tái lập.

Nhược điểm:
- Nhạy với biến thiên chi phí từng phần tử.
- Worker có thể nhàn rỗi nếu phân vùng của nó kết thúc sớm.
- Không thích hợp khi công việc xuất hiện động hoặc thời lượng khó dự đoán.

### 6.4. Dynamic scheduling

Dynamic scheduling chia công việc thành các chunk. Worker hoàn thành chunk hiện tại sẽ lấy chunk tiếp theo từ hàng đợi hoặc bộ lập lịch.

Ưu điểm:
- Tự điều chỉnh khi chunk có thời gian xử lý khác nhau.
- Giảm nguy cơ một worker giữ toàn bộ phần việc nặng.
- Phù hợp với tác vụ có thời lượng khó đoán.

Nhược điểm:
- Tốn chi phí lấy việc và điều phối.
- Hàng đợi chung có thể trở thành điểm contention.
- Chunk nhỏ có thể làm locality xấu đi.
- Thứ tự xử lý có thể thay đổi giữa các lần chạy.

### 6.5. Guided scheduling

Guided scheduling thường bắt đầu với chunk lớn rồi giảm kích thước chunk theo thời gian. Các chunk lớn đầu tiên giảm overhead điều phối; các chunk nhỏ hơn về cuối giúp cân bằng phần việc còn lại.

Đây là một lựa chọn trung gian khi chi phí tác vụ biến động nhưng không muốn trả overhead cao cho chunk nhỏ ngay từ đầu.

## 7. Work stealing và tác vụ đệ quy

Work stealing phù hợp với nhiều thuật toán có cây công việc hoặc tác vụ sinh động.

### 7.1. Ý tưởng

Mỗi worker có một deque (hàng đợi hai đầu) chứa các tác vụ:
- Worker thường lấy tác vụ ở một đầu hàng đợi cục bộ.
- Worker nhàn rỗi có thể lấy cắp một tác vụ từ worker khác.
- Việc lấy cắp thường xảy ra ít hơn thao tác lấy việc cục bộ.

Cách này giảm sự phụ thuộc vào một hàng đợi trung tâm.

### 7.2. Vì sao có thể cân bằng tốt?

Nếu một worker có nhiều tác vụ còn worker khác đã hết việc, worker nhàn rỗi có thể lấy một phần công việc từ worker bận. Hệ thống tự thích nghi với độ sâu và độ rộng khác nhau của cây tác vụ.

### 7.3. Giới hạn

Work stealing vẫn có overhead:
- Thử lấy cắp.
- Đồng bộ deque.
- Chuyển trạng thái và dữ liệu giữa worker.
- Cache miss khi worker xử lý dữ liệu vốn thuộc worker khác.

Nếu tác vụ quá nhỏ, chi phí lấy cắp có thể lớn hơn công việc. Nếu công việc có phụ thuộc chặt hoặc dữ liệu không thể chuyển quyền sở hữu dễ dàng, lợi ích cũng giảm.

### 7.4. Cận thời gian lý tưởng hóa

Với một số mô hình work stealing cho computation DAG, có kết quả kỳ vọng dạng:

\[
T_P=O\left(\frac{W}{P}+S\right)
\]

cộng các hằng số và giả định của mô hình lập lịch. Không được xem đây là bảo đảm cho mọi runtime, mọi workload hoặc mọi hệ thống có I/O và contention tùy ý.

## 8. Chọn kích thước chunk

Kích thước chunk quyết định sự đánh đổi giữa cân bằng tải và overhead.

### 8.1. Chunk quá lớn

- Ít lần điều phối.
- Locality thường tốt hơn.
- Nhưng phần việc cuối có thể tập trung ở một worker.
- Khó cân bằng nếu thời gian mỗi phần tử biến động.

### 8.2. Chunk quá nhỏ

- Có nhiều cơ hội cân bằng tải.
- Worker có thể nhận việc mới nhanh.
- Nhưng tăng số lần lấy việc, cập nhật hàng đợi và đồng bộ.
- Dữ liệu có thể bị phân tán, làm tăng cache miss và false sharing.

### 8.3. Một mô hình lựa chọn

Giả sử mỗi chunk có g phần tử, chi phí lập lịch mỗi chunk là c_s và chi phí xử lý mỗi phần tử trung bình là c_w. Overhead lập lịch trên mỗi phần tử xấp xỉ:

\[
\frac{c_s}{g}
\]

Khi g tăng, chi phí lập lịch phân bổ trên mỗi phần tử giảm. Nhưng chunk lớn làm giảm số đơn vị có thể phân phối lại, tăng nguy cơ mất cân bằng.

Không có một g tối ưu cho mọi workload. Có thể bắt đầu với chunk đủ lớn để overhead nhỏ, sau đó benchmark các giá trị khác nhau.

### 8.4. Chunk liên tục

Với mảng, chunk liên tục giúp worker đọc các vùng kề nhau. Điều này có thể cải thiện prefetch và locality. Tuy nhiên, ranh giới chunk cần được xem xét nếu các worker ghi vào phần tử ở hai phía cùng cache line.

## 9. Chia sẻ giả ở mức cache line

Chia sẻ giả là vấn đề bố trí dữ liệu và giao thức cache coherence.

### 9.1. Cache line

CPU thường chuyển dữ liệu cache theo các dòng (cache line), thường có kích thước cố định theo kiến trúc. Một biến nhỏ có thể nằm cùng dòng với nhiều biến khác.

Nếu một lõi ghi vào một byte hoặc word trong cache line, giao thức coherence có thể cần cấp quyền sở hữu dòng cache đó cho lõi ghi. Các bản sao của dòng trên lõi khác có thể bị invalidated.

### 9.2. Ví dụ false sharing

Giả sử cấu trúc:

    struct Counters:
        count_A
        count_B

Luồng 0 chỉ cập nhật count_A; luồng 1 chỉ cập nhật count_B. Hai trường khác nhau nên không có xung đột dữ liệu logic. Nhưng nếu chúng nằm cùng cache line, mỗi lần ghi có thể khiến cache line phải chuyển qua lại giữa hai lõi.

### 9.3. False sharing và true sharing

- **True sharing:** nhiều luồng thực sự đọc/ghi cùng một biến hoặc cùng một vị trí dữ liệu.
- **False sharing:** các luồng truy cập các biến khác nhau nhưng cùng cache line.

True sharing thường cần thay đổi thuật toán đồng bộ hoặc cách phân vùng dữ liệu. False sharing thường có thể giảm bằng thay đổi bố trí bộ nhớ và quyền sở hữu vùng dữ liệu.

### 9.4. Không nhất thiết có data race

Nếu mỗi luồng chỉ ghi vào biến riêng và không đọc biến của luồng khác, chương trình có thể hoàn toàn đúng theo mô hình bộ nhớ của ngôn ngữ. False sharing vẫn làm giảm hiệu năng do coherence traffic.

Ngược lại, nếu hai luồng cùng ghi một biến không đồng bộ, đó có thể là data race hoặc vi phạm quy tắc đồng thời; padding không sửa được lỗi đúng đắn này.

### 9.5. Dấu hiệu

- Chương trình chạy nhanh với một luồng nhưng chậm bất thường khi thêm luồng.
- CPU utilization cao nhưng throughput tăng ít.
- Các bộ đếm cục bộ riêng vẫn gây coherence traffic.
- Thay đổi padding hoặc căn chỉnh làm hiệu năng đổi rõ rệt.
- Profiler phần cứng báo cache-to-cache transfer hoặc coherence events tăng.

Đây là dấu hiệu gợi ý, không phải bằng chứng duy nhất. Cần kiểm tra bằng profiler hoặc thí nghiệm có kiểm soát.

## 10. Khắc phục false sharing

### 10.1. Padding và căn chỉnh

Có thể đặt các biến được cập nhật độc lập ở các vùng cache line khác nhau. Ví dụ minh họa:

    struct alignas(CACHE_LINE_SIZE) PaddedCounter:
        value
        padding_to_next_line

    counters[P]  // mỗi phần tử bắt đầu ở ranh giới cache line

CACHE_LINE_SIZE phải phù hợp với kiến trúc hoặc được cung cấp bởi nền tảng. Không nên giả định mọi máy có cùng kích thước cache line.

Padding làm tăng bộ nhớ sử dụng. Nếu có hàng triệu bộ đếm, chi phí này có thể đáng kể.

### 10.2. Mỗi worker sở hữu vùng dữ liệu

Thay vì để worker ghi vào các phần tử rải rác, phân vùng thành đoạn liên tục và gán mỗi đoạn cho một worker. Ranh giới phân vùng có thể căn chỉnh để tránh hai worker ghi vào cùng cache line.

### 10.3. Local aggregation rồi reduction

Mỗi worker ghi kết quả vào biến cục bộ hoặc vùng riêng. Cuối cùng, một bước reduction hợp nhất các kết quả.

Cách này thường hiệu quả hơn cập nhật một biến dùng chung cho từng phần tử.

### 10.4. Tách trường nóng và trường lạnh

Nếu một cấu trúc có trường cập nhật thường xuyên và trường chỉ đọc, có thể tách chúng ra các vùng bộ nhớ khác nhau. Điều này giảm việc ghi vào cache line chứa dữ liệu mà worker khác chỉ muốn đọc.

### 10.5. Structure of Arrays và Array of Structures

- **Array of Structures (AoS):** mỗi phần tử chứa nhiều trường.
- **Structure of Arrays (SoA):** mỗi trường được lưu trong một mảng riêng.

Nếu các worker cập nhật cùng một trường trên các phần tử liên tiếp, SoA có thể cải thiện bố trí và locality. Tuy nhiên, lựa chọn còn phụ thuộc mẫu truy cập tổng thể; không phải SoA luôn tốt hơn AoS.

### 10.6. Padding không phải giải pháp cho mọi contention

Nếu mọi luồng cập nhật cùng một biến thật, đặt biến đó trên cache line riêng không loại bỏ true sharing. Nếu giới hạn là băng thông RAM, padding có thể làm tình hình xấu hơn vì tăng lượng dữ liệu. Cần xác định đúng nguyên nhân trước khi tối ưu.

## 11. Ví dụ: bộ đếm song song

Bài toán: đếm số phần tử trong mảng thỏa điều kiện P(x).

### 11.1. Cách dùng bộ đếm chung

    atomic_count = 0

    parallel_for x in A:
        if P(x):
            atomic_add(atomic_count, 1)

Ưu điểm là mã ngắn, kết quả dễ hiểu và atomic bảo vệ phép tăng. Nhược điểm là mọi luồng cập nhật cùng địa chỉ.

Nếu N lớn và tỷ lệ phần tử thỏa điều kiện cao, số lần cập nhật nguyên tử có thể lớn và gây contention.

### 11.2. Cách dùng bộ đếm riêng

    parallel_for worker t:
        local[t] = 0
        for x in partition[t]:
            if P(x):
                local[t] += 1

    result = 0
    for t = 0 to P - 1:
        result += local[t]

Mỗi worker cập nhật bộ đếm riêng. Bước hợp nhất chỉ cần P phép cộng. Tổng số phép kiểm tra vẫn O(N), và tổng work bổ sung là O(P).

Nếu local[t] nằm gần local[t+1] trong cùng cache line và các worker cập nhật liên tục, false sharing vẫn có thể xảy ra. Có thể padding hoặc bố trí vùng riêng theo cache line nếu profiler xác nhận vấn đề.

### 11.3. So sánh

| Tiêu chí | Bộ đếm nguyên tử chung | Bộ đếm cục bộ |
|---|---|---|
| Cập nhật mỗi phần tử | Atomic trên một vị trí | Cộng cục bộ |
| Contention | Có thể cao | Thấp hơn |
| Bước hợp nhất | Không cần | O(P) |
| Bộ nhớ phụ | O(1) | O(P) |
| False sharing | True sharing trên biến chung | Có thể có nếu bộ đếm gần nhau |
| Độ phức tạp mã | Đơn giản | Cần reduction |

### 11.4. Tính đúng đắn

Nếu mỗi phần tử được xử lý đúng một lần và mỗi worker chỉ cập nhật bộ đếm riêng của mình, kết quả cuối là tổng các bộ đếm cục bộ. Vì các phân vùng không chồng lấp và bao phủ toàn bộ mảng, mọi phần tử được xét đúng một lần.

Nếu các phân vùng chồng lấp hoặc bỏ sót phần tử, kết quả sai dù không có contention.

## 12. Ví dụ: xử lý đồ thị không đều

Duyệt đồ thị song song có thể gặp mất cân bằng tải do bậc đỉnh khác nhau.

### 12.1. Chia đều số đỉnh

Nếu chia V đỉnh thành P nhóm bằng nhau, mỗi worker nhận khoảng V/P đỉnh. Nhưng một đỉnh có thể có rất ít cạnh, còn một đỉnh khác có hàng triệu cạnh.

Số đỉnh bằng nhau không có nghĩa số cạnh phải duyệt bằng nhau.

### 12.2. Chia theo công việc ước lượng

Có thể dùng tổng bậc đỉnh để phân vùng gần đều hơn. Tuy nhiên, chi phí thực tế còn phụ thuộc:
- Số cạnh mới được khám phá.
- Trùng lặp và kiểm tra visited.
- Tranh chấp khi nhiều worker phát hiện cùng đỉnh.
- Kích thước frontier qua từng vòng.

### 12.3. Frontier và hàng đợi dùng chung

Nếu tất cả worker thêm đỉnh mới vào một hàng đợi chung, hàng đợi có thể trở thành điểm contention. Có thể dùng buffer cục bộ cho từng worker, rồi hợp nhất frontier theo từng vòng.

### 12.4. Work stealing

Các worker có ít việc có thể lấy thêm tác vụ từ worker khác. Tuy nhiên, cần xem chi phí chuyển dữ liệu, tính cục bộ của adjacency list và đồng bộ trạng thái visited.

## 13. Tính đúng đắn khi tối ưu song song

Tối ưu contention hoặc false sharing không được phá vỡ tính đúng đắn.

### 13.1. Data race

Data race xảy ra khi nhiều luồng truy cập cùng vị trí bộ nhớ, ít nhất một thao tác ghi, và không có đồng bộ phù hợp theo mô hình bộ nhớ của ngôn ngữ.

False sharing không tự động là data race vì các luồng có thể truy cập các biến khác nhau.

### 13.2. Race condition

Race condition là lỗi logic khi kết quả phụ thuộc thứ tự thực thi không được kiểm soát. Nó có thể xuất hiện ngay cả khi các thao tác riêng lẻ là atomic.

Ví dụ, kiểm tra rồi cập nhật một cấu trúc bằng hai thao tác riêng có thể bị luồng khác xen vào giữa, làm sai bất biến.

### 13.3. Atomicity và visibility

Atomic operation bảo đảm tính nguyên tử của thao tác cụ thể và có thể cung cấp thứ tự bộ nhớ theo memory order được chọn. Nó không tự bảo vệ một chuỗi nhiều thao tác như một giao dịch duy nhất.

Khi thay mutex bằng atomic, cần chứng minh:
- Mỗi cập nhật là nguyên tử ở đúng vị trí.
- Các quan hệ happens-before cần thiết được thiết lập.
- Không có trạng thái trung gian bị quan sát trái phép.
- Mọi đường thoát và lỗi đều giữ được bất biến.

### 13.4. Reduction và thứ tự phép toán

Với phép cộng số nguyên trong miền không tràn, thay đổi thứ tự nhóm phép cộng không đổi kết quả. Với số thực dấu phẩy động, phép cộng không kết hợp chính xác:

\[
(a+b)+c\ne (a+(b+c))
\]

do làm tròn. Parallel reduction có thể cho kết quả khác vài bit so với chạy tuần tự. Nếu yêu cầu kết quả tái lập hoặc sai số chặt, cần chọn chiến lược cộng và tiêu chí sai số phù hợp.

### 13.5. Kiểm tra

Nên kết hợp:
- Kiểm tra bất biến dữ liệu.
- Stress test với nhiều số luồng.
- Chạy nhiều lịch thực thi hoặc seed.
- Thread sanitizer/race detector khi nền tảng hỗ trợ.
- So sánh kết quả với phiên bản tuần tự đáng tin cậy.
- Kiểm tra biên như mảng rỗng, một phần tử, phân vùng không đều và tác vụ rất nặng.

## 14. Đo lường và chẩn đoán

Không nên tối ưu theo cảm giác. Cần đo để phân biệt contention, imbalance, false sharing và giới hạn băng thông.

### 14.1. Đo speedup theo số luồng

Chạy cùng workload với:

\[
P=1,2,4,8,\ldots
\]

Ghi \(T_P\), speedup và efficiency. Nếu thời gian không giảm khi tăng P, tìm nguyên nhân:
- Work/span đã giới hạn.
- Contention tăng.
- Tải mất cân bằng.
- Băng thông bộ nhớ bão hòa.
- Overhead tạo tác vụ hoặc đồng bộ.
- I/O là nút thắt.

### 14.2. Đo thời gian chờ

Nếu runtime hoặc profiler cung cấp, ghi:
- Thời gian chờ mutex.
- Số lần lock contention.
- Số CAS retry.
- Thời gian worker nhàn rỗi.
- Số tác vụ mỗi worker.
- Thời gian lấy việc.
- Thời gian chờ I/O.

Các số liệu này giúp xác định chi phí nào tăng theo P.

### 14.3. Đo cache coherence và false sharing

Profiler phần cứng có thể cung cấp sự kiện cache miss, cache-to-cache transfer hoặc coherence traffic. Tên và ý nghĩa sự kiện phụ thuộc CPU và công cụ.

Thí nghiệm hữu ích là so sánh:
1. Các bộ đếm đặt cạnh nhau.
2. Các bộ đếm được padding/căn chỉnh.
3. Cùng số luồng và cùng workload.
4. Nhiều lần chạy trong điều kiện giống nhau.

Nếu padding làm giảm coherence traffic và cải thiện thời gian, đó là bằng chứng mạnh hơn so với chỉ nhìn speedup.

### 14.4. Đo phân bố tải

Ghi thời gian xử lý hoặc số đơn vị công việc của từng worker. Có thể so sánh:
- Trung bình.
- Trung vị.
- Giá trị lớn nhất.
- Độ lệch chuẩn.
- Tỷ lệ thời gian nhàn rỗi.

Nếu max lớn hơn nhiều trung bình, phân phối tải có thể là vấn đề.

### 14.5. Kiểm soát benchmark

- Dùng cùng dữ liệu đầu vào và seed.
- Warm-up runtime nếu cần.
- Ghi số luồng thực sự được dùng.
- Tránh các tiến trình khác gây tải CPU/I/O không kiểm soát.
- Lặp lại đủ lần và báo cáo trung vị hoặc phân vị.
- Đo cả wall-clock và CPU time.
- Không chỉ đo workload nhỏ vừa cache nếu ứng dụng thực xử lý dữ liệu lớn.
- Ghi rõ compiler, runtime, CPU, RAM, NUMA và chính sách affinity.

### 14.6. Một mẫu bảng benchmark

| P | Thời gian \(T_P\) | Speedup | Efficiency | Worker idle | Lock wait | Ghi chú |
|---:|---:|---:|---:|---:|---:|---|
| 1 | \(T_1\) | 1.0 | 1.0 | — | — | Mốc tuần tự |
| 2 | đo | \(T_1/T_2\) | Speedup/2 | đo | đo | |
| 4 | đo | \(T_1/T_4\) | Speedup/4 | đo | đo | |
| 8 | đo | \(T_1/T_8\) | Speedup/8 | đo | đo | |

Không điền số liệu giả định vào bảng kết quả. Các ô “đo” cần được thay bằng số liệu thực nghiệm.

## 15. Quy trình xử lý một nút thắt song song

Khi speedup thấp hoặc giảm khi tăng số luồng, hãy xử lý theo thứ tự:

1. **Xác nhận workload.** Đầu vào, số phép toán và kết quả có giống giữa các lần chạy không?
2. **Đo mốc tuần tự.** Có phiên bản tuần tự đúng và được tối ưu hợp lý không?
3. **Tính W và ước lượng S.** Công việc có đủ song song để dùng P worker không?
4. **Đo phân bố tải.** Các worker có thời gian hoàn thành gần nhau không?
5. **Đo đồng bộ.** Khóa, atomic hoặc hàng đợi có bị tranh chấp không?
6. **Kiểm tra memory bandwidth.** Có dấu hiệu bão hòa khi tăng luồng không?
7. **Kiểm tra false sharing.** Các biến được cập nhật độc lập có nằm cùng cache line không?
8. **Kiểm tra NUMA và affinity.** Dữ liệu có ở gần worker xử lý không?
9. **Thử lịch lập lịch khác.** Static, dynamic, guided hoặc work stealing.
10. **Điều chỉnh chunk.** Cân bằng chi phí lập lịch với mất cân bằng.
11. **Giảm cập nhật dùng chung.** Local aggregation, batching hoặc sharding.
12. **Đo lại từng thay đổi.** Giữ một biến thay đổi mỗi lần để biết tác động.
13. **Kiểm tra đúng đắn.** Stress test và so sánh với kết quả tuần tự.
14. **Báo cáo giới hạn.** Nêu rõ phần tuần tự, contention còn lại và giới hạn phần cứng.

Không nên thay đồng thời khóa, chunk size, bố trí dữ liệu và số luồng rồi kết luận nguyên nhân từ một kết quả duy nhất.

## 16. Bảng chọn kỹ thuật

| Dấu hiệu | Nguyên nhân có thể | Kỹ thuật nên thử | Điều cần theo dõi |
|---|---|---|---|
| Lock wait cao | Nhiều worker cùng vào vùng tới hạn | Thu hẹp vùng khóa, sharding, local aggregation | Tính đúng đắn và số lần lock |
| CAS retry nhiều | Atomic hotspot | Gom lô, phân mảnh trạng thái, reduction | Độ trễ hợp nhất |
| Worker idle không đều | Tác vụ có chi phí khác nhau | Dynamic scheduling, work stealing | Overhead lập lịch |
| Padding cải thiện rõ | False sharing | Căn chỉnh, padding, phân vùng theo cache line | Bộ nhớ tăng |
| Thêm worker không tăng throughput | Băng thông RAM bão hòa | Blocking, tái sử dụng cache, giảm dữ liệu truyền | Cache miss và bandwidth |
| Remote memory nhiều | NUMA placement không phù hợp | First-touch, affinity, phân vùng theo node | Cân bằng giữa các node |
| Hàng đợi chung nóng | Contention ở scheduler/queue | Queue cục bộ, batching, work stealing | Chi phí lấy và chuyển việc |

## 17. Bài tập tự kiểm tra

### Bài 1: Phân biệt ba hiện tượng

Ba worker cập nhật ba biến riêng nhưng ba biến nằm trong cùng cache line. Hiện tượng nào có thể xảy ra?

**Đáp án tham khảo:** False sharing. Các biến khác nhau về logic nhưng cache coherence quản lý cả dòng cache.

### Bài 2: True sharing

Mười luồng cùng tăng một biến nguyên tử. Đây là false sharing hay true sharing?

**Đáp án tham khảo:** True sharing, vì tất cả thực sự cập nhật cùng một vị trí logic. Atomic bảo đảm tính nguyên tử nhưng không loại bỏ contention.

### Bài 3: Mất cân bằng tải

Một luồng xử lý 100 tác vụ nặng, ba luồng khác xử lý 100 tác vụ nhẹ. Vì sao chia số tác vụ bằng nhau chưa chắc tốt?

**Đáp án tham khảo:** Thời lượng tác vụ khác nhau. Worker nhận nhiều tác vụ nặng có thể trở thành nút thắt; số tác vụ không phản ánh work.

### Bài 4: Work và span

Một DAG có W = 120 triệu đơn vị công việc và S = 10 triệu đơn vị thời gian trong mô hình. Với P = 8, cận dưới nào áp dụng?

**Đáp án tham khảo:**

\[
T_8\geq\max(120/8,10)=15
\]

theo cùng đơn vị công việc/thời gian của mô hình.

### Bài 5: Speedup và efficiency

Một chương trình có \(T_1=40\) giây và \(T_4=14\) giây. Speedup và efficiency là bao nhiêu?

**Đáp án tham khảo:**

\[
Speedup=40/14\approx2.86
\]

\[
Efficiency=2.86/4\approx0.714
\]

tức khoảng 71,4%.

### Bài 6: Local aggregation

Vì sao bộ đếm cục bộ rồi reduction có thể nhanh hơn atomic counter chung?

**Đáp án tham khảo:** Mỗi worker cập nhật trạng thái riêng, giảm true sharing; chỉ cần hợp nhất P giá trị thay vì đồng bộ cho từng lần cập nhật.

### Bài 7: Chunk size

Chunk quá nhỏ có thể gây những chi phí nào?

**Đáp án tham khảo:** Tăng số lần lấy việc, overhead scheduler, đồng bộ hàng đợi và có thể làm locality xấu đi.

### Bài 8: Static hay dynamic

Một vòng lặp có chi phí mỗi phần tử gần như giống nhau và dữ liệu liên tục. Lịch nào thường là điểm bắt đầu hợp lý?

**Đáp án tham khảo:** Static scheduling với các đoạn liên tục, vì overhead thấp và locality tốt. Cần benchmark để xác nhận.

### Bài 9: Work stealing

Vì sao work stealing có ích với cây tác vụ có nhánh không đều?

**Đáp án tham khảo:** Worker nhàn rỗi có thể lấy thêm công việc từ worker bận, thích nghi với phân bố tác vụ động.

### Bài 10: False sharing và data race

Nếu mỗi worker ghi một biến riêng, false sharing có chứng minh có data race không?

**Đáp án tham khảo:** Không. False sharing là vấn đề hiệu năng do cache line; data race phụ thuộc việc truy cập cùng vị trí và quy tắc đồng bộ của ngôn ngữ.

### Bài 11: Padding

Padding có thể giải quyết mọi contention không?

**Đáp án tham khảo:** Không. Nó có thể giảm false sharing nhưng không loại bỏ true sharing trên một biến chung hoặc giới hạn băng thông RAM.

### Bài 12: Băng thông

Thêm worker khiến throughput không tăng nhưng thời gian CPU của mỗi worker vẫn thấp. Một nguyên nhân nào cần kiểm tra?

**Đáp án tham khảo:** Băng thông bộ nhớ có thể đã bão hòa hoặc worker đang chờ dữ liệu từ tầng bộ nhớ.

### Bài 13: NUMA

Một worker chạy trên socket 0 nhưng dữ liệu được cấp phát chủ yếu ở socket 1. Có thể xảy ra điều gì?

**Đáp án tham khảo:** Truy cập bộ nhớ từ xa qua liên kết NUMA, tăng độ trễ hoặc giảm băng thông. Có thể xem xét first-touch, affinity và phân vùng theo node.

### Bài 14: Benchmark false sharing

Thiết kế một thí nghiệm để kiểm tra false sharing.

**Đáp án tham khảo:** Chạy cùng workload với các bộ đếm riêng đặt liền nhau và đặt cách nhau theo cache line; giữ số luồng, dữ liệu và cấu hình giống nhau; đo thời gian và coherence events qua nhiều lần chạy.

### Bài 15: Reduction số thực

Vì sao parallel reduction trên số thực có thể khác kết quả tuần tự?

**Đáp án tham khảo:** Phép cộng dấu phẩy động không kết hợp chính xác do làm tròn; thứ tự nhóm phép cộng thay đổi có thể làm kết quả khác vài bit.

## 18. Ghi nhớ

Tranh chấp, mất cân bằng tải và false sharing là ba nguyên nhân khác nhau nhưng có thể cùng làm giảm hiệu năng song song. Tranh chấp xuất hiện khi nhiều worker cần cùng tài nguyên; mất cân bằng tải xuất hiện khi thời lượng phần việc khác nhau; false sharing xảy ra khi các biến độc lập nằm trên cùng cache line và được ghi bởi nhiều lõi.

Work W và span S cho cận dưới \(T_P\geq\max(W/P,S)\), nhưng thời gian thực tế còn chịu chi phí đồng bộ, lập lịch, coherence, bộ nhớ và I/O. Static scheduling thường có overhead thấp và locality tốt; dynamic scheduling, guided scheduling và work stealing thích hợp hơn khi chi phí tác vụ biến động, với điều kiện overhead điều phối không quá lớn.

Để giảm contention, có thể thu hẹp vùng khóa, dùng local aggregation, reduction, sharding hoặc batching. Để giảm mất cân bằng, chia việc theo work ước lượng, điều chỉnh chunk hoặc tái phân phối tác vụ. Để giảm false sharing, bố trí dữ liệu theo cache line, padding có kiểm soát và giao quyền sở hữu vùng liên tục cho từng worker. Padding không sửa được true sharing hay data race.

Một tối ưu chỉ đáng tin khi được đo trong cùng workload và cấu hình, đồng thời vẫn giữ tính đúng đắn. Hãy ghi speedup, efficiency, thời gian chờ, phân bố tải, cache/coherence events, băng thông và I/O nếu có. Luôn nêu mô hình, phần cứng, số luồng và giả định khi báo cáo kết quả.
