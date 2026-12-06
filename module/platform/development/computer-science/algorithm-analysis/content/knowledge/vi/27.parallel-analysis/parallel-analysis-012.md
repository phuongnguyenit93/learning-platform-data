# Vì sao giảm độ sâu không tự bảo đảm giảm thời gian chạy thực

Trong phân tích song song, độ sâu (depth hoặc span) biểu thị số bước phụ thuộc dài nhất mà thuật toán phải đi qua. Giảm độ sâu thường là mục tiêu quan trọng vì nó rút ngắn đường găng và làm tăng khả năng thực hiện nhiều tác vụ đồng thời. Tuy nhiên, một thuật toán có độ sâu nhỏ hơn chưa chắc chạy nhanh hơn trên máy tính thật.

Thời gian thực tế còn phụ thuộc tổng khối lượng công việc, số bộ xử lý, cách lập lịch, kích thước tác vụ, đồng bộ, truyền dữ liệu, băng thông bộ nhớ, I/O và mức độ cân bằng tải. Một cách biến đổi có thể rút ngắn đường găng nhưng đồng thời tạo thêm phép toán, tạo quá nhiều tác vụ nhỏ, tăng số lần đồng bộ hoặc khiến dữ liệu phải di chuyển nhiều hơn. Khi các chi phí mới lớn hơn phần thời gian tiết kiệm được, chương trình có thể chạy chậm hơn.

Mô hình work-span cho ta hai đại lượng cơ bản: work \(W\), là tổng công việc, và span \(S\), là đường phụ thuộc dài nhất. Với \(P\) bộ xử lý, thời gian lý tưởng bị chặn dưới bởi:

\[
T_P\ge \max\left(\frac WP,S\right).
\]

Cận này giúp nhận diện hai giới hạn quan trọng, nhưng không mô tả đầy đủ overhead của hệ thống. Để đánh giá một thay đổi thuật toán, cần xem cả \(W\), \(S\), cách các tác vụ phân bố theo thời gian và chi phí phần cứng phải trả.

Bài học này giải thích vì sao giảm độ sâu không đồng nghĩa giảm runtime; phân tích tác động của work overhead, lập lịch, đồng bộ, giao tiếp, bộ nhớ, I/O và mất cân bằng tải; minh họa bằng reduction và prefix scan; rồi xây dựng quy trình so sánh, đo và quyết định một thiết kế song song. Mục tiêu là biết cách chuyển từ một cải thiện lý thuyết trên DAG sang một cải thiện có thể quan sát được trong thực nghiệm.

Bài học thuộc chương **Phân tích song song** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Khi đánh giá một biến đổi song song, cần phân tích cả work, span, bộ nhớ, giao tiếp, chi phí I/O và điều kiện đo. Không có ghi chú bổ sung cho bài học này.

## 1. Độ sâu là gì và nó không nói lên điều gì?

Một thuật toán song song có thể được mô tả bằng đồ thị tác vụ có hướng không chu trình (DAG). Mỗi nút biểu diễn một tác vụ; cạnh \(u\rightarrow v\) biểu thị tác vụ \(v\) chỉ được thực hiện sau khi \(u\) hoàn thành.

### 1.1. Work và span

Work là tổng chi phí của mọi tác vụ:

\[
W=\sum_{v\in V}w(v).
\]

Span là tổng chi phí trên đường phụ thuộc dài nhất:

\[
S=\max_{\pi}\sum_{v\in\pi}w(v).
\]

Nếu mỗi nút có chi phí đơn vị, span chính là số nút trên đường dài nhất. Nếu tác vụ có thời gian khác nhau, cần dùng trọng số; chỉ đếm số tầng có thể không phản ánh đúng thời gian.

Trong mô hình lý tưởng:

\[
T_1=W,\qquad T_\infty=S.
\]

\(T_1\) là thời gian trên một bộ xử lý; \(T_\infty\) là thời gian khi có vô hạn bộ xử lý và không có overhead lập lịch hoặc truyền dữ liệu.

### 1.2. Giảm độ sâu có thể cải thiện điều gì?

Nếu biến đổi làm span giảm từ \(S\) xuống \(S'\), với \(S'<S\), đường phụ thuộc dài nhất ngắn hơn. Điều này có thể:

- Giảm thời gian tối thiểu do phụ thuộc.
- Tăng mức song song khả dụng \(W/S\), nếu work không tăng quá nhiều.
- Cho phép scheduler khai thác nhiều bộ xử lý hơn.
- Giảm thời gian chờ giữa các giai đoạn phụ thuộc.

Nhưng span chỉ là một thành phần của cận thời gian. Nếu work tăng, bộ xử lý phải thực hiện thêm việc. Nếu overhead tăng, các bộ xử lý có thể dành thời gian quản lý và chờ đợi thay vì tính toán.

### 1.3. Độ sâu không phải runtime đo được

Độ sâu thường được phân tích trong mô hình trừu tượng, nơi:

- Chi phí mỗi tác vụ đã được xác định.
- Tác vụ độc lập có thể chạy đồng thời.
- Việc đưa tác vụ lên bộ xử lý không tốn chi phí hoặc đã được mô hình hóa.
- Dữ liệu cần thiết sẵn sàng khi tác vụ bắt đầu.
- Đồng bộ và giao tiếp được tính theo giả định cụ thể.

Máy tính thật có giới hạn bộ xử lý, cache, băng thông, mạng, thiết bị lưu trữ và runtime. Một DAG có span nhỏ vẫn có thể chạy lâu nếu các tác vụ liên tục chờ dữ liệu hoặc tranh chấp tài nguyên.

## 2. Cận lý thuyết và giới hạn của nó

Với \(P\) bộ xử lý giống nhau, hai cận dưới cơ bản là:

\[
T_P\ge \frac WP,\qquad T_P\ge S.
\]

Do đó:

\[
\boxed{T_P\ge\max(W/P,S)}.
\]

Cận thứ nhất xuất phát từ tổng work; cận thứ hai xuất phát từ critical path.

### 2.1. Cận trên theo work và span

Trong mô hình DAG với scheduler phù hợp, một cận trên thường dùng có dạng:

\[
T_P=O\left(\frac WP+S\right).
\]

Định lý Brent cho thấy có thể lập lịch công việc của DAG trên \(P\) bộ xử lý với thời gian cùng bậc với tổng của phần work chia cho \(P\) và span.

Đây là một kết quả mạnh, nhưng phải hiểu đúng phạm vi: nó áp dụng cho mô hình lập lịch lý tưởng đã chọn. Nếu hệ thống phải trả thêm chi phí tạo task, đồng bộ, truyền dữ liệu, cache miss hoặc I/O mà các chi phí đó chưa có trong DAG, runtime thực có thể lớn hơn đáng kể.

### 2.2. Khi biến đổi thay cả work và span

Giả sử thuật toán A có \((W_A,S_A)\), thuật toán B có \((W_B,S_B)\), và:

\[
S_B<S_A,\qquad W_B>W_A.
\]

Cận lý tưởng của hai thuật toán có dạng:

\[
T_A(P)\approx W_A/P+S_A,
\]

\[
T_B(P)\approx W_B/P+S_B.
\]

Đây là biểu thức để so sánh xu hướng, không phải thời gian chính xác. Nếu work của B tăng nhiều, thành phần \(W_B/P\) có thể lớn hơn phần span tiết kiệm được.

Một biến đổi giảm span chỉ có lợi khi tổng tác động của work, span và overhead trên cấu hình mục tiêu làm runtime giảm.

### 2.3. Ví dụ số đơn giản

Giả sử hai thuật toán có các đại lượng sau:

| Đại lượng | Thuật toán A | Thuật toán B |
|---|---:|---:|
| Work \(W\) | 1.000.000 | 4.000.000 |
| Span \(S\) | 100.000 | 10.000 |
| \(W/S\) | 10 | 400 |

B có span ngắn hơn 10 lần và parallelism lớn hơn. Nhưng trên \(P=8\) bộ xử lý:

\[
W_A/P=125.000,\qquad W_B/P=500.000.
\]

Cận dưới của A là 125.000, còn cận dưới của B là 500.000. B có đường găng ngắn hơn nhưng phải làm lượng công việc lớn hơn nhiều. Chỉ từ span không thể kết luận B nhanh hơn.

Nếu có \(P=256\), thành phần work chia cho P giảm xuống; lợi thế span của B có thể trở nên quan trọng hơn. Vì thế, thứ hạng hai thuật toán có thể phụ thuộc số bộ xử lý.

## 3. Work overhead: giảm span bằng cách làm thêm việc

Một cách giảm độ sâu là tạo thêm phép tính song song, sao chép dữ liệu hoặc tính lại một số kết quả. Khi đó critical path có thể ngắn đi nhưng tổng work tăng.

### 3.1. Work-efficient

Một thuật toán song song được gọi là work-efficient khi work của nó cùng bậc với thuật toán tuần tự tốt nhất hoặc thuật toán tuần tự chuẩn đang dùng để so sánh.

Ví dụ, tính tổng \(n\) phần tử bằng cây reduction có:

\[
W=\Theta(n),\qquad S=\Theta(\log n).
\]

Nó giữ work tuyến tính như cách cộng tuần tự, đồng thời rút span từ tuyến tính xuống logarit.

### 3.2. Work overhead

Gọi \(W_s\) là work của thuật toán tuần tự tham chiếu và \(W_p\) là work của thuật toán song song. Hệ số:

\[
\rho_W=\frac{W_p}{W_s}
\]

đo mức work overhead.

- \(\rho_W\) gần 1: thuật toán song song làm lượng công việc cùng bậc với bản tuần tự.
- \(\rho_W\) lớn: thuật toán song song thực hiện thêm nhiều công việc.
- \(\rho_W\) tăng theo kích thước đầu vào: phần công việc dư thừa có thể ngày càng đáng kể.

Work overhead không luôn xấu. Có thể chấp nhận làm thêm việc để giảm span nếu số bộ xử lý đủ lớn và runtime tổng thể vẫn giảm. Nhưng cần đo và giải thích sự đánh đổi.

### 3.3. Ví dụ: prefix scan

Prefix scan nhận mảng \(A\) và tạo:

\[
B[i]=\sum_{j=0}^{i}A[j].
\]

Cách tuần tự có work \(\Theta(n)\) và span \(\Theta(n)\).

Một phương pháp recursive doubling cập nhật nhiều vị trí qua \(\Theta(\log n)\) giai đoạn. Mỗi giai đoạn có thể thực hiện \(\Theta(n)\) phép toán, dẫn đến:

\[
W=\Theta(n\log n),\qquad S=\Theta(\log n).
\]

Phương pháp này giảm span nhưng làm work tăng từ tuyến tính lên \(n\log n\).

Một thuật toán scan work-efficient như Blelloch scan có:

\[
W=\Theta(n),\qquad S=\Theta(\log n),
\]

với các hằng số và số lần đọc/ghi phụ thuộc cách cài đặt. Nó đạt được span ngắn mà không phải trả work overhead \(O(\log n)\) cho mỗi phần tử.

### 3.4. So sánh scan

| Phương pháp | Work | Span | Đặc điểm |
|---|---:|---:|---|
| Cộng prefix tuần tự | \(\Theta(n)\) | \(\Theta(n)\) | Ít overhead, phụ thuộc nối tiếp |
| Recursive doubling | \(\Theta(n\log n)\) | \(\Theta(\log n)\) | Độ sâu thấp, work lớn hơn |
| Work-efficient scan | \(\Theta(n)\) | \(\Theta(\log n)\) | Giữ work tuyến tính, có nhiều giai đoạn và đồng bộ |

Scan cho thấy giảm span có thể đạt được bằng nhiều cách. Cách có work hiệu quả thường là điểm xuất phát tốt, nhưng runtime vẫn phụ thuộc giao tiếp, bộ nhớ và cấu trúc phần cứng.

## 4. Overhead lập lịch và tạo tác vụ

Một tác vụ song song không tự xuất hiện trên bộ xử lý. Runtime phải tạo, lưu, phân phối, lấy ra và theo dõi trạng thái của nó.

### 4.1. Tác vụ quá nhỏ

Nếu một task chỉ thực hiện vài phép cộng nhưng tạo task và đưa vào hàng đợi tốn thời gian tương đương hoặc lớn hơn, overhead sẽ lấn át công việc hữu ích.

Ví dụ, tạo một task riêng cho mỗi phần tử của mảng có thể sinh ra hàng triệu task. Dù DAG có nhiều nút độc lập và span tính toán thấp, runtime phải quản lý số lượng task khổng lồ.

### 4.2. Tác vụ quá lớn

Nếu gom dữ liệu thành vài task rất lớn, tổng số task có thể ít hơn số bộ xử lý. Một số bộ xử lý không có việc trong khi task lớn vẫn chạy.

Tác vụ lớn cũng làm mất cân bằng tải nếu thời gian xử lý mỗi khối khác nhau.

### 4.3. Grain size

Grain size là lượng công việc trong mỗi task. Khi chọn grain size cần cân bằng:

- Task đủ lớn để overhead nhỏ so với phần tính toán.
- Có đủ task để phân phối cho các bộ xử lý.
- Task không quá lớn để scheduler có thể cân bằng tải.
- Dữ liệu trong task có locality tốt.
- Chi phí tạo task không làm tăng critical path.

Không có một grain size tối ưu cho mọi dữ liệu và phần cứng. Cần thử một số kích thước khối hợp lý và đo.

### 4.4. Chi phí lập lịch có thể nằm trên đường găng

Nếu một task chỉ được tạo sau khi task trước hoàn tất, chi phí tạo task có thể nối tiếp với critical path. Một thuật toán giảm span tính toán nhưng thêm nhiều lần tạo task nối tiếp có thể không giảm span thực thi.

Khi lập mô hình, có thể biểu diễn chi phí tạo task như nút hoặc cạnh có trọng số. Nếu bỏ qua chi phí đó, cận span chỉ phản ánh DAG tính toán lý tưởng.

## 5. Đồng bộ và barrier

Đồng bộ bảo đảm các tác vụ quan sát dữ liệu ở trạng thái hợp lệ. Nhưng đồng bộ cũng khiến bộ xử lý phải chờ.

### 5.1. Barrier

Barrier buộc các tác vụ trong một nhóm phải đến cùng một điểm trước khi giai đoạn tiếp theo bắt đầu.

Một thuật toán có \(k\) tầng reduction có thể cần đồng bộ sau mỗi tầng. Dù số phép toán ở mỗi tầng độc lập, tầng sau vẫn phải đợi tầng trước hoàn thành và barrier kết thúc.

Nếu mỗi barrier có chi phí \(h\), phần overhead có thể tỷ lệ với:

\[
O(kh).
\]

Với reduction cây, \(k=\Theta(\log n)\). Với các tác vụ rất nhỏ, thời gian barrier có thể lớn hơn thời gian tính toán mỗi tầng.

### 5.2. Lock và atomic operation

Lock, compare-and-swap và atomic update có thể gây tranh chấp khi nhiều bộ xử lý cùng cập nhật một vị trí.

Một biến tổng dùng atomic add có thể tạo điểm nóng. Nhiều tác vụ độc lập về mặt dữ liệu đầu vào vẫn phải tuần tự hóa tại thao tác cập nhật chung.

### 5.3. Giảm đồng bộ

Một số kỹ thuật giảm số lần đồng bộ:

- Gộp nhiều thao tác vào một task.
- Dùng reduction cục bộ rồi gộp kết quả.
- Dùng cấu trúc dữ liệu phân vùng.
- Thay một lock toàn cục bằng nhiều lock cục bộ nếu tính đúng cho phép.
- Dùng thuật toán hai pha thay cho cập nhật chung liên tục.

Những thay đổi này cũng có chi phí bộ nhớ hoặc công việc bổ sung; cần phân tích cả hai.

## 6. Giao tiếp và chi phí truyền dữ liệu

Trong hệ thống nhiều máy hoặc nhiều nút, tác vụ có thể cần dữ liệu từ một bộ xử lý khác. Truyền dữ liệu có độ trễ và chi phí theo kích thước thông điệp.

### 6.1. Mô hình latency-bandwidth

Một mô hình đơn giản cho thời gian truyền thông điệp \(m\) byte là:

\[
T_{\text{comm}}(m)=\alpha+\beta m,
\]

trong đó:

- \(\alpha\): độ trễ cố định khi khởi tạo truyền.
- \(\beta\): thời gian truyền mỗi byte, liên quan nghịch đảo băng thông.
- \(m\): kích thước dữ liệu.

Một thuật toán có span tính toán nhỏ nhưng tạo rất nhiều thông điệp nhỏ có thể trả chi phí \(\alpha\) nhiều lần.

### 6.2. Số thông điệp và kích thước thông điệp

Hai thiết kế có thể truyền cùng tổng số byte nhưng thời gian khác nhau:

- Nhiều thông điệp nhỏ: chịu độ trễ khởi tạo nhiều lần.
- Ít thông điệp lớn: giảm số lần khởi tạo nhưng có thể cần chờ gom dữ liệu.

Tối ưu thường cần giảm cả tổng byte lẫn số thông điệp.

### 6.3. Topology và vị trí dữ liệu

Giao tiếp trong cùng socket, giữa socket, qua mạng nội bộ hoặc qua cụm máy có độ trễ khác nhau. Một DAG không trọng số không phản ánh sự khác biệt này.

Nếu tác vụ thường xuyên gửi dữ liệu qua mạng, span thực thi có thể bao gồm nhiều lần truyền nối tiếp. Khi đó giảm số tầng tính toán mà tăng số vòng giao tiếp có thể làm runtime xấu đi.

## 7. Bộ nhớ, cache và locality

CPU chỉ xử lý dữ liệu khi dữ liệu đến được đơn vị tính toán. Băng thông và độ trễ bộ nhớ có thể chi phối thời gian ngay cả khi DAG có nhiều tác vụ độc lập.

### 7.1. Cache locality

Một thuật toán có thể giảm span bằng cách chia dữ liệu thành nhiều task nhỏ. Nhưng nếu mỗi task truy cập các vùng nhớ rời rạc, cache miss tăng và hiệu quả giảm.

Ngược lại, task xử lý một khối dữ liệu liên tục thường tận dụng cache tốt hơn.

### 7.2. False sharing

Hai luồng có thể ghi vào hai biến khác nhau nhưng nằm trên cùng cache line. Cache coherence phải trao đổi quyền sở hữu dòng cache, làm phát sinh lưu lượng và chậm trễ.

Về logic, hai tác vụ độc lập; về phần cứng, chúng vẫn tranh chấp một đơn vị truyền dữ liệu.

### 7.3. NUMA

Trên hệ thống NUMA, thời gian truy cập bộ nhớ phụ thuộc vị trí bộ nhớ so với CPU. Nếu task chạy trên socket khác với nơi dữ liệu được cấp phát, truy cập có thể chậm hơn.

Một lịch làm giảm span nhưng phân phối task xa dữ liệu có thể làm tăng thời gian bộ nhớ.

### 7.4. Băng thông bão hòa

Khi nhiều bộ xử lý cùng đọc/ghi dữ liệu, băng thông bộ nhớ có thể đạt giới hạn. Thêm CPU sau điểm bão hòa không tăng tốc độ truyền dữ liệu.

Một thuật toán có nhiều song song tính toán nhưng cường độ tính toán thấp (ít phép toán trên mỗi byte) thường bị giới hạn bởi bộ nhớ.

## 8. I/O và thuật toán ngoài bộ nhớ

Nếu dữ liệu lớn hơn RAM, thuật toán phải đọc và ghi dữ liệu qua lưu trữ ngoài. Khi đó số lần I/O có thể quan trọng hơn số phép toán CPU.

### 8.1. Mô hình I/O

Một mô hình thường dùng xét:

- \(N\): số phần tử dữ liệu.
- \(B\): số phần tử trong một block I/O.
- \(M\): dung lượng bộ nhớ chính tính theo phần tử.

Số lần chuyển block giữa bộ nhớ chính và lưu trữ ngoài có thể là tài nguyên chi phối.

Một thuật toán giảm span nhưng làm tăng số lượt quét dữ liệu hoặc tạo nhiều file trung gian có thể chạy chậm hơn vì I/O tăng.

### 8.2. Gộp truy cập

Đọc và ghi theo block lớn, tuần tự thường hiệu quả hơn truy cập ngẫu nhiên nhỏ. Thiết kế song song cần cân nhắc việc các worker đọc cùng vùng hoặc tạo nhiều yêu cầu I/O nhỏ.

### 8.3. Khi nào cần mô hình khác?

Nếu thời gian bị chi phối bởi đọc/ghi đĩa, mạng hoặc thiết bị tăng tốc, chỉ số W/S chưa đủ. Cần kết hợp mô hình I/O, mô hình giao tiếp hoặc đo băng thông thực tế.

## 9. Mất cân bằng tải và tác vụ kéo dài

Ngay cả khi tổng work và span tốt, thời gian chạy có thể bị chi phối bởi một số task chậm.

### 9.1. Phân bố thời gian tác vụ

Giả sử có \(P\) worker và nhiều task. Nếu phần lớn task hoàn thành nhanh nhưng một task mất thời gian dài, các worker khác có thể rảnh trong khi chờ task cuối.

Đây là hiện tượng tail effect.

### 9.2. Dữ liệu không đồng đều

Trong đồ thị, tìm kiếm, xử lý ảnh hoặc phân tích dữ liệu, số bước xử lý mỗi phần tử có thể khác nhau. Chia đều số phần tử cho mỗi worker không nhất thiết chia đều work.

Ví dụ, một worker nhận một vùng đồ thị dày đặc có thể phải xử lý nhiều cạnh hơn worker nhận vùng thưa.

### 9.3. Dynamic scheduling

Scheduler động có thể phân phối task mới cho worker rảnh. Nó giúp cân bằng tải nhưng có overhead hàng đợi, đồng bộ và truy cập trạng thái task.

Nếu task quá nhỏ, chi phí scheduler có thể lớn. Nếu task quá lớn, worker có thể chờ lâu khi một khối khó chưa hoàn thành.

### 9.4. Work stealing

Một số runtime dùng work stealing: worker rảnh lấy task từ hàng đợi của worker bận. Kỹ thuật này có thể cải thiện cân bằng tải cho DAG phù hợp, nhưng không xóa được critical path hoặc chi phí di chuyển dữ liệu.

## 10. Phần tuần tự và điểm nghẽn Amdahl

Một thuật toán có thể giảm span ở phần lớn chương trình nhưng vẫn bị một đoạn tuần tự chi phối.

Nếu tỷ lệ \(f\) của thời gian tuần tự là phần không thể song song hóa, định luật Amdahl cho:

\[
\operatorname{Speedup}(P)
\le
\frac{1}{f+(1-f)/P}.
\]

Khi số bộ xử lý tiến tới vô hạn:

\[
\operatorname{Speedup}_{\max}\le\frac1f.
\]

### 10.1. Ví dụ

Nếu 5% thời gian là tuần tự, giới hạn speedup lý tưởng là:

\[
1/0{,}05=20.
\]

Dù giảm span của phần song song xuống rất nhỏ, speedup vẫn không vượt quá 20 trong mô hình này.

### 10.2. Phần tuần tự có thể xuất hiện ở đâu?

- Đọc và phân tích đầu vào.
- Cấp phát cấu trúc dữ liệu.
- Khởi tạo runtime.
- Tạo lịch hoặc phân vùng.
- Gộp kết quả cuối.
- Ghi kết quả.
- Một bước thuật toán phụ thuộc tuần tự.

Một cải tiến chỉ tối ưu phần song song không thể khắc phục nút thắt ở giai đoạn khác.

## 11. Cạnh tranh tài nguyên và oversubscription

Số worker lớn hơn số lõi hoặc số luồng phần cứng có thể làm hệ thống phải chuyển ngữ cảnh thường xuyên.

### 11.1. Context switching

Khi có quá nhiều luồng runnable, hệ điều hành phải luân phiên cho chúng dùng CPU. Chuyển ngữ cảnh có chi phí và có thể làm mất dữ liệu cache.

### 11.2. Tranh chấp tài nguyên dùng chung

Các worker có thể cạnh tranh:

- Băng thông bộ nhớ.
- Cache dùng chung.
- Bộ cấp phát bộ nhớ.
- Khóa toàn cục.
- Bộ điều khiển I/O.
- Kết nối mạng.

Tăng số worker có thể làm throughput giảm sau một ngưỡng.

### 11.3. Chọn số worker

Không nên mặc định số worker càng lớn càng tốt. Cần đo theo số lõi vật lý, luồng phần cứng, NUMA và workload. Có thể cần ít worker hơn số luồng logic nếu tác vụ bị giới hạn bởi bộ nhớ hoặc I/O.

## 12. Thay đổi thứ tự tính toán và tính đúng đắn

Giảm span thường yêu cầu đổi thứ tự thực hiện phép toán. Với một số phép toán, kết quả không thay đổi; với số học dấu phẩy động, thứ tự có thể ảnh hưởng kết quả.

### 12.1. Tính kết hợp

Phép toán \(\oplus\) có tính kết hợp nếu:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Tính kết hợp cho phép thay cây thực hiện mà không đổi kết quả toán học.

### 12.2. Số thực dấu phẩy động

Phép cộng dấu phẩy động không hoàn toàn kết hợp do làm tròn. Ví dụ, một số rất lớn cộng với một số nhỏ có thể làm mất phần nhỏ; thay đổi thứ tự cộng có thể cho kết quả khác.

Do đó, reduction cây có thể cho kết quả khác cộng tuần tự dù cùng công thức toán học.

### 12.3. Tính xác định

Nếu yêu cầu kết quả lặp lại bit-for-bit, cần kiểm soát thứ tự reduction, cách phân vùng và phép toán được sử dụng. Một thuật toán song song không xác định thứ tự có thể cho kết quả hơi khác giữa các lần chạy.

### 12.4. Tính đúng là điều kiện bắt buộc

Một thuật toán chạy nhanh hơn nhưng tạo race condition, bỏ sót phụ thuộc hoặc thay đổi ngữ nghĩa đầu ra không phải là một tối ưu hợp lệ. Trước khi so runtime, phải xác nhận hai phiên bản giải cùng bài toán và đáp ứng cùng điều kiện đúng đắn.

## 13. Ví dụ: reduction cây trên mảng nhỏ

Xét việc tính tổng \(n\) phần tử.

### 13.1. Cộng tuần tự

~~~text
SUM_SEQUENTIAL(A):
    total = 0

    for i = 0 to n - 1:
        total = total + A[i]

    return total
~~~

Với phép cộng chi phí đơn vị:

\[
W_s=\Theta(n),\qquad S_s=\Theta(n).
\]

### 13.2. Reduction cây

~~~text
SUM_TREE(A):
    while length(A) > 1:
        in parallel for each pair of values:
            replace pair with their sum

    return A[0]
~~~

Work và span lý tưởng:

\[
W_p=\Theta(n),\qquad S_p=\Theta(\log n).
\]

Về cấu trúc DAG, đây là cải thiện rõ ràng.

### 13.3. Vì sao mảng nhỏ vẫn có thể chạy chậm?

Một triển khai thực tế có thể cần:

- Khởi tạo thread pool hoặc task runtime.
- Chia mảng thành task.
- Cấp phát buffer trung gian.
- Đồng bộ sau mỗi tầng.
- Gộp kết quả cuối.
- Di chuyển dữ liệu giữa cache hoặc worker.

Nếu \(n\) nhỏ, cộng tuần tự chỉ cần một vòng lặp đơn giản. Overhead song song có thể lớn hơn thời gian tiết kiệm.

### 13.4. Ví dụ chi phí minh họa

Giả sử mỗi phép cộng có chi phí 1 đơn vị, \(n=64\), \(P=8\).

- Cộng tuần tự: khoảng 64 đơn vị.
- Reduction cây: work vẫn khoảng 63 phép cộng; phần tính toán lý tưởng trên 8 worker có thể chỉ khoảng 8–12 đơn vị tùy lịch.
- Nếu tạo task, đồng bộ và cấp phát tốn tổng 40 đơn vị, runtime song song có thể khoảng 48–52 đơn vị.

Trong ví dụ này, song song vẫn có thể nhanh hơn một chút, nhưng lợi ích nhỏ hơn nhiều so với dự đoán chỉ từ span. Nếu overhead là 70 đơn vị, phiên bản song song sẽ chậm hơn.

Các con số chỉ minh họa cách so sánh; overhead thực tế phải đo trên hệ thống mục tiêu.

### 13.5. Ngưỡng chuyển sang song song

Có thể đặt ngưỡng \(n_0\):

~~~text
SUM(A):
    if length(A) < n0:
        return SUM_SEQUENTIAL(A)
    else:
        return SUM_TREE(A)
~~~

Chọn \(n_0\) bằng benchmark cho các kích thước đầu vào đại diện. Ngưỡng phụ thuộc CPU, runtime, kiểu dữ liệu, kích thước cache và cách cài đặt.

## 14. Ví dụ: prefix scan và số lần đồng bộ

Prefix scan minh họa rõ sự khác biệt giữa span, work và overhead.

### 14.1. Recursive doubling

Một phương pháp cập nhật các phần tử qua nhiều giai đoạn. Ở giai đoạn \(k\), phần tử \(i\) có thể cộng với phần tử cách nó \(2^k\) vị trí nếu vị trí đó tồn tại.

Số giai đoạn là \(\Theta(\log n)\), nhưng mỗi giai đoạn có thể cập nhật \(\Theta(n)\) phần tử:

\[
W=\Theta(n\log n),\qquad S=\Theta(\log n).
\]

Ngoài work tăng, mỗi giai đoạn thường cần barrier để bảo đảm dữ liệu của giai đoạn trước đã sẵn sàng.

### 14.2. Work-efficient scan

Blelloch scan dùng hai pha:

1. Up-sweep: tính tổng các đoạn theo cây.
2. Down-sweep: phân phối tổng tiền tố cho các nhánh.

Cận điển hình:

\[
W=\Theta(n),\qquad S=\Theta(\log n).
\]

Phương pháp này giữ work tuyến tính nhưng vẫn cần nhiều tầng phụ thuộc và đồng bộ.

### 14.3. Runtime phụ thuộc phần cứng

Trên một hệ thống có chi phí barrier lớn, số tầng đồng bộ có thể chi phối. Trên GPU, các thao tác trong một warp có thể phối hợp rất hiệu quả, nhưng đồng bộ giữa block hoặc truy cập bộ nhớ toàn cục có chi phí khác.

Vì vậy, thuật toán có cùng \(W,S\) có thể có runtime khác nhau do cách ánh xạ tác vụ lên phần cứng.

## 15. Mô hình runtime mở rộng

Một cách tư duy hữu ích là phân chia thời gian thực thành các thành phần:

\[
T_{\text{real}}
\approx
T_{\text{compute}}
+
T_{\text{schedule}}
+
T_{\text{sync}}
+
T_{\text{comm}}
+
T_{\text{memory}}
+
T_{\text{I/O}}.
\]

Đây là cách hạch toán khái niệm, không phải đẳng thức chính xác trong mọi hệ thống. Các thành phần có thể chồng lấp: CPU có thể tính toán trong lúc DMA truyền dữ liệu, hoặc một số I/O có thể chạy đồng thời với task khác.

Một mô hình khác có thể dùng nút thắt lớn nhất thay vì cộng tất cả thành phần, tùy mức chồng lấp và kiến trúc. Điều quan trọng là phải biết mô hình đang dùng tính chi phí nào và bỏ qua chi phí nào.

### 15.1. Compute

Thời gian thực hiện phép toán hữu ích. Nó phụ thuộc work, số bộ xử lý, tốc độ xử lý và vectorization.

### 15.2. Schedule

Thời gian tạo task, đưa task vào hàng đợi, lấy task, phân phối và chuyển ngữ cảnh.

### 15.3. Sync

Thời gian chờ barrier, lock, atomic contention và các điểm hội tụ.

### 15.4. Communication

Thời gian truyền dữ liệu giữa thread, socket, máy hoặc thiết bị.

### 15.5. Memory

Thời gian do cache miss, truy cập RAM, băng thông, NUMA và tranh chấp cache line.

### 15.6. I/O

Thời gian đọc/ghi tệp, mạng hoặc thiết bị lưu trữ.

Giảm span tính toán có thể chỉ cải thiện \(T_{\text{compute}}\), trong khi một thành phần khác vẫn chi phối runtime.

## 16. Cách so sánh hai thiết kế song song

Khi một thiết kế mới giảm độ sâu, hãy so sánh theo cùng một bộ tiêu chí.

| Tiêu chí | Thiết kế A | Thiết kế B |
|---|---|---|
| Work \(W\) | Tổng công việc | Có tăng hay giảm? |
| Span \(S\) | Đường găng | Có thực sự ngắn hơn? |
| Task count | Số task | Có quá nhiều task nhỏ? |
| Synchronization | Số điểm chờ | Có thêm barrier/lock? |
| Communication | Byte và số thông điệp | Có truyền nhiều hơn? |
| Memory | Dung lượng và locality | Có thêm buffer/cache miss? |
| I/O | Số lượt đọc/ghi | Có thêm lượt quét? |
| Correctness | Ngữ nghĩa đầu ra | Có race hoặc thay đổi thứ tự? |
| Runtime | Thời gian đo | Có cải thiện trên workload mục tiêu? |

### 16.1. Kiểm tra mô hình trước

Tính:

\[
L_A(P)=\max(W_A/P,S_A),
\]

\[
L_B(P)=\max(W_B/P,S_B).
\]

Đây là cận dưới lý tưởng, không phải dự đoán hoàn chỉnh. Nếu cận dưới của B đã lớn hơn cận dưới của A trên cấu hình P, B khó có thể tốt hơn đáng kể trong cùng mô hình.

Nếu cận của B nhỏ hơn, đó chỉ là tín hiệu tiềm năng; cần kiểm tra overhead và benchmark.

### 16.2. So sánh trên nhiều P

Một thuật toán có thể tốt ở P nhỏ nhưng kém ở P lớn, hoặc ngược lại. Hãy đo tại các cấu hình:

- Một worker.
- Số worker bằng số lõi vật lý.
- Số worker bằng số luồng phần cứng.
- Một số cấu hình thấp hơn và cao hơn để quan sát điểm bão hòa.

Không suy ra cấu hình tối ưu từ \(W/S\) duy nhất.

### 16.3. So sánh trên nhiều kích thước đầu vào

Overhead cố định thường chiếm tỷ lệ lớn ở đầu vào nhỏ. Với đầu vào lớn, work và băng thông có thể chi phối.

Cần đo nhiều kích thước để xác định điểm hòa vốn giữa thuật toán tuần tự và song song.

## 17. Quy trình benchmark đáng tin cậy

Đo thực nghiệm là bước cần thiết để xác nhận một cải tiến lý thuyết.

1. Xác nhận hai phiên bản trả kết quả đúng và cùng ngữ nghĩa.
2. Dùng cùng dữ liệu đầu vào và cùng điều kiện môi trường.
3. Tách thời gian khởi tạo khỏi thời gian xử lý nếu mục tiêu đo không bao gồm khởi tạo.
4. Chạy warm-up để giảm ảnh hưởng của JIT, cache khởi động hoặc cấp phát ban đầu.
5. Đo lặp lại nhiều lần.
6. Báo cáo median và độ phân tán, không chỉ một lần chạy tốt nhất.
7. Đo nhiều kích thước đầu vào.
8. Đo nhiều số worker.
9. Theo dõi CPU utilization, cache miss, memory bandwidth, context switch và I/O nếu có công cụ.
10. Dùng profiler hoặc trace để xác định thời gian nằm ở compute, schedule, sync, memory hay I/O.
11. Ghi rõ phần cứng, hệ điều hành, runtime, compiler và cờ tối ưu.
12. Tính speedup và efficiency so với baseline phù hợp.

### 17.1. Speedup đo được

Nếu \(T_1\) là thời gian baseline tuần tự và \(T_P\) là thời gian song song:

\[
\operatorname{Speedup}(P)=\frac{T_1}{T_P}.
\]

Hiệu suất:

\[
\operatorname{Efficiency}(P)=\frac{T_1}{PT_P}.
\]

Nếu thuật toán song song có work lớn hơn baseline, speedup vẫn có thể đo được nhưng phải ghi rõ work overhead. Một speedup cao trên một kích thước không đủ chứng minh thuật toán tốt hơn trên mọi workload.

### 17.2. Strong scaling và weak scaling

- **Strong scaling:** giữ nguyên tổng kích thước bài toán, tăng số bộ xử lý.
- **Weak scaling:** tăng kích thước bài toán tương ứng với số bộ xử lý, giữ lượng công việc trên mỗi bộ xử lý gần cố định.

Hai phép đo trả lời hai câu hỏi khác nhau. Một thiết kế có thể strong-scale kém nhưng weak-scale tốt, hoặc ngược lại.

### 17.3. Tránh benchmark sai

- Không đo khi máy đang tải nặng không kiểm soát.
- Không chỉ dùng dữ liệu quá nhỏ vừa cache.
- Không chỉ dùng một loại dữ liệu dễ cân bằng.
- Không bỏ qua khởi tạo nếu ứng dụng thực phải trả chi phí đó.
- Không đưa thời gian biên dịch vào runtime nếu người dùng không trả chi phí đó mỗi lần.
- Không loại bỏ các lần chạy chậm mà không có lý do rõ ràng.
- Không thay đổi cấu hình worker giữa hai thuật toán mà không ghi lại.

## 18. Cách quyết định có nên giảm độ sâu

Một quy trình thực tế:

1. Xác định đường găng hiện tại và lý do các tác vụ phụ thuộc.
2. Đề xuất biến đổi làm giảm span.
3. Tính work trước và sau biến đổi.
4. Kiểm tra biến đổi có tạo thêm task, buffer, giao tiếp hoặc barrier không.
5. Ước lượng tác động tới locality và băng thông.
6. Kiểm tra tính đúng, đặc biệt với phép toán không kết hợp hoặc trạng thái dùng chung.
7. Tính cận work/span cho số worker mục tiêu.
8. Cài đặt phiên bản thử nghiệm có thể đo riêng.
9. Benchmark trên nhiều kích thước và số worker.
10. Profile để xác định thành phần chi phối.
11. Giữ biến đổi nếu nó cải thiện runtime hoặc một mục tiêu hệ thống đã xác định mà không vi phạm yêu cầu khác.

### 18.1. Khi nào giảm span thường hữu ích?

- Work không tăng đáng kể.
- Có đủ tác vụ độc lập để lấp đầy các worker.
- Task đủ lớn để amortize scheduling overhead.
- Dữ liệu có locality tốt.
- Số lần đồng bộ không tăng quá nhiều.
- Giao tiếp không chi phối.
- Critical path là nút thắt thực sự trên cấu hình mục tiêu.

### 18.2. Khi nào giảm span có thể không hữu ích?

- Work tăng mạnh.
- Runtime bị giới hạn bởi memory bandwidth hoặc I/O.
- Số task quá nhỏ.
- Đồng bộ trở thành nút thắt.
- Dữ liệu phân bố không đều.
- Phần tuần tự khác vẫn chi phối.
- Đầu vào quá nhỏ để bù overhead.
- Phần cứng không có đủ tài nguyên thực thi song song.

## 19. Những nhầm lẫn thường gặp

- **Cho rằng span giảm thì runtime chắc chắn giảm.** Runtime còn phụ thuộc work, overhead và tài nguyên.
- **Chỉ so sánh \(S\).** Cần so sánh cả \(W\), \(S\), giao tiếp và bộ nhớ.
- **Coi cận Brent là thời gian đo thực.** Cận dựa trên mô hình lập lịch và giả định chi phí cụ thể.
- **Tạo thật nhiều task để tăng song song.** Task nhỏ có thể làm overhead lớn hơn phần tính toán.
- **Giảm số tầng nhưng thêm nhiều barrier.** Số lần đồng bộ và chi phí mỗi lần có thể chi phối.
- **Bỏ qua work overhead.** Một thuật toán có span thấp nhưng làm thêm \(n\log n\) phép toán có thể kém hơn thuật toán work-efficient.
- **Giả định các worker có lượng việc bằng nhau.** Dữ liệu không đồng đều có thể tạo tail effect.
- **Bỏ qua cache và NUMA.** Tác vụ độc lập vẫn có thể tranh chấp bộ nhớ hoặc truy cập dữ liệu xa.
- **Bỏ qua I/O.** Nhiều lượt đọc/ghi có thể xóa lợi ích giảm span.
- **Nhầm số lõi với số worker tối ưu.** Workload bị giới hạn bởi bộ nhớ hoặc I/O có thể cần ít worker hơn.
- **Không kiểm tra tính đúng khi đổi thứ tự phép toán.** Reduction dấu phẩy động có thể cho kết quả khác.
- **Chỉ benchmark một kích thước.** Điểm hòa vốn thay đổi theo kích thước đầu vào.
- **Chỉ báo cáo thời gian tốt nhất.** Cần đo lặp và báo cáo độ phân tán.
- **So sánh hai thuật toán khác ngữ nghĩa.** Runtime chỉ có ý nghĩa khi hai phiên bản giải cùng bài toán.

## 20. Bài tập tự kiểm tra

1. Span \(S\) biểu thị đại lượng nào trong DAG?
2. Vì sao giảm span không tự động bảo đảm giảm \(T_P\)?
3. Nêu hai cận dưới cơ bản của thời gian trên \(P\) bộ xử lý.
4. Nếu một thuật toán giảm span nhưng work tăng gấp bốn, thành phần nào có thể làm runtime tăng?
5. Work-efficient nghĩa là gì?
6. Recursive doubling scan có work và span điển hình ra sao?
7. Vì sao scan work-efficient thường được ưu tiên hơn một scan có work \(\Theta(n\log n)\), nếu cả hai có span \(\Theta(\log n)\)?
8. Grain size là gì?
9. Vì sao task quá nhỏ có thể làm chương trình chậm?
10. Barrier có thể ảnh hưởng span thực thi như thế nào?
11. Viết mô hình đơn giản cho thời gian truyền một thông điệp \(m\) byte.
12. False sharing là gì?
13. NUMA có thể làm thay đổi runtime dù DAG không đổi như thế nào?
14. Vì sao thuật toán có nhiều tác vụ độc lập vẫn có thể bị giới hạn bởi memory bandwidth?
15. Tail effect xuất hiện khi nào?
16. Định luật Amdahl giới hạn speedup như thế nào khi tỷ lệ tuần tự là \(f\)?
17. Vì sao reduction song song có thể cho kết quả dấu phẩy động khác cộng tuần tự?
18. Phân biệt strong scaling và weak scaling.
19. Nêu ít nhất năm thông tin cần ghi trong benchmark song song.
20. Hãy mô tả cách đánh giá một thay đổi làm span giảm từ \(S\) xuống \(S'\) nhưng work tăng từ \(W\) lên \(W'\).

**Đáp án gợi ý**

1. Tổng chi phí trên đường phụ thuộc dài nhất của DAG.
2. Vì work, scheduling, synchronization, communication, memory, I/O và load balance cũng ảnh hưởng runtime.
3. \(T_P\ge W/P\) và \(T_P\ge S\).
4. Thành phần \(W/P\) có thể tăng, đặc biệt khi P nhỏ hoặc vừa.
5. Work của thuật toán song song cùng bậc với thuật toán tuần tự chuẩn.
6. Thường \(W=\Theta(n\log n)\), \(S=\Theta(\log n)\).
7. Vì scan work-efficient giữ tổng công việc tuyến tính mà vẫn có span logarit.
8. Lượng công việc được gom trong một task.
9. Chi phí tạo, phân phối và đồng bộ task có thể lớn hơn công việc hữu ích.
10. Barrier buộc các task của giai đoạn sau chờ tất cả task trước hoàn tất; nhiều barrier có thể cộng thêm thời gian chờ.
11. \(T_{\text{comm}}(m)=\alpha+\beta m\).
12. Hai luồng ghi biến khác nhau nhưng cùng cache line, gây trao đổi quyền sở hữu cache line.
13. Truy cập bộ nhớ từ socket xa có thể chậm hơn và làm tăng thời gian dữ liệu.
14. Nhiều worker cùng đọc/ghi có thể bão hòa băng thông bộ nhớ.
15. Khi một vài task kéo dài làm các worker khác rảnh trong lúc chờ phần việc cuối.
16. \(\operatorname{Speedup}(P)\le1/(f+(1-f)/P)\), giới hạn vô hạn worker là \(1/f\).
17. Vì phép cộng dấu phẩy động không hoàn toàn kết hợp; cây reduction đổi thứ tự cộng và làm thay đổi làm tròn.
18. Strong scaling giữ nguyên bài toán khi tăng P; weak scaling tăng kích thước bài toán theo P để giữ work trên mỗi worker gần cố định.
19. Phần cứng, runtime/compiler, kích thước dữ liệu, số worker, warm-up, số lần lặp, median/độ phân tán, thời gian khởi tạo và điều kiện môi trường.
20. So sánh cận \(\max(W/P,S)\), đánh giá work overhead, overhead task/sync/communication/memory/I/O, kiểm tra tính đúng, rồi benchmark nhiều P và nhiều kích thước.

## 21. Ghi nhớ

Độ sâu ngắn hơn làm giảm đường phụ thuộc dài nhất trong mô hình DAG, nhưng runtime thực không chỉ do span quyết định. Biến đổi có thể tăng work, số task, đồng bộ, giao tiếp, truy cập bộ nhớ hoặc I/O; mất cân bằng tải và phần tuần tự cũng có thể giữ runtime ở mức cao.

Hãy đánh giá cả \(W\) và \(S\), sau đó đưa overhead của scheduler và phần cứng vào mô hình. Reduction và scan cho thấy có thể giảm span mà vẫn giữ work tuyến tính, nhưng số tầng đồng bộ và locality vẫn ảnh hưởng kết quả. Cuối cùng, benchmark có kiểm soát trên nhiều kích thước và số worker là cách xác nhận cải tiến. **Giảm độ sâu tạo ra tiềm năng song song; chỉ đo runtime mới xác nhận được lợi ích thực tế.**
