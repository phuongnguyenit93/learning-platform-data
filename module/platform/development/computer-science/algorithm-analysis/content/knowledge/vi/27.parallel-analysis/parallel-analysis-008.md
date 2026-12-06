# Phân biệt quy mô bài toán cố định với quy mô tăng theo tài nguyên

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Phân tích song song**. Khi tăng số bộ xử lý hoặc số máy, thời gian chạy có giảm tương ứng hay không phụ thuộc vào cách kích thước bài toán thay đổi. Có hai câu hỏi khác nhau:

- **Quy mô bài toán cố định:** giữ nguyên tổng lượng công việc, tăng số bộ xử lý để hoàn thành cùng một đầu việc nhanh hơn. Đây là *strong scaling*.
- **Quy mô bài toán tăng theo tài nguyên:** tăng tổng lượng công việc cùng số bộ xử lý, sao cho mỗi bộ xử lý tiếp tục nhận một lượng việc gần như không đổi. Đây là *weak scaling*.

Hai cách đánh giá trả lời hai nhu cầu vận hành khác nhau. Strong scaling hỏi có thể rút ngắn thời gian giải một bài toán đã cho đến đâu. Weak scaling hỏi hệ thống có thể giải bài toán lớn hơn khi được cấp thêm tài nguyên mà thời gian phản hồi vẫn gần ổn định hay không.

Để so sánh đúng, cần nêu rõ tổng kích thước đầu vào, số bộ xử lý, công việc trên mỗi bộ xử lý, phần tuần tự, giao tiếp, đồng bộ và chi phí I/O. Một biểu đồ speedup không có thông tin về cách kích thước bài toán thay đổi có thể dẫn đến kết luận sai.

## 1. Ký hiệu và mô hình chung

Gọi:

- N: kích thước toàn cục của bài toán, chẳng hạn số phần tử, số đỉnh hoặc số ô lưới.
- P: số bộ xử lý, lõi hoặc worker tham gia.
- n₀: lượng công việc cơ sở giao cho một worker.
- \(T_1(N)\): thời gian chạy tuần tự trên một bộ xử lý với đầu vào kích thước N.
- \(T_P(N)\): thời gian chạy song song trên P bộ xử lý với cùng đầu vào N.

Trong strong scaling, N được giữ cố định khi P thay đổi. Trong weak scaling, N được chọn tăng theo P, thường là:

\[
N(P)=P n_0
\]

nếu mỗi worker nhận n₀ đơn vị dữ liệu độc lập.

Không phải bài toán nào cũng có N tỷ lệ tuyến tính với P. Ví dụ, với lưới hai chiều và mỗi worker giữ một tile vuông có cạnh cố định, tổng số ô tăng theo P, còn chiều dài cạnh toàn lưới tăng theo \(\sqrt P\). Cần xác định đúng quan hệ giữa kích thước toàn cục và tài nguyên cho từng bài toán.

### 1.1. Speedup và efficiency

Với cùng một đầu vào N, speedup mạnh được định nghĩa:

\[
S_{\mathrm{strong}}(P,N)=\frac{T_1(N)}{T_P(N)}
\]

Hiệu suất song song:

\[
E_{\mathrm{strong}}(P,N)
=\frac{S_{\mathrm{strong}}(P,N)}{P}
\]

Nếu P bộ xử lý đạt speedup lý tưởng P, hiệu suất bằng 1. Nếu speedup nhỏ hơn P, một phần tài nguyên bị mất do tuần tự, giao tiếp, đồng bộ, mất cân bằng tải hoặc giới hạn bộ nhớ.

Speedup có thể vượt P trong một số tình huống do cache lớn hơn tổng cộng, thay đổi thuật toán hoặc baseline tuần tự không tận dụng cùng tài nguyên bộ nhớ. Khi đó cần giải thích nguyên nhân và kiểm tra tính công bằng của phép đo.

### 1.2. Thời gian, throughput và latency

Ba đại lượng không nên đánh đồng:

- **Latency:** thời gian hoàn thành một yêu cầu hoặc một bài toán.
- **Throughput:** số bài toán hoặc đơn vị công việc hoàn thành trong một đơn vị thời gian.
- **Efficiency:** mức sử dụng hiệu quả số bộ xử lý so với mức tăng lý tưởng.

Strong scaling thường tập trung vào latency của một đầu vào cố định. Weak scaling thường tập trung vào việc giữ latency gần ổn định khi tổng tải tăng, hoặc giữ throughput tăng gần tuyến tính với số worker.

### 1.3. Tính đúng đắn không thay đổi theo cách scale

Khi tăng P hoặc N, thuật toán vẫn phải bảo toàn đặc tả đầu ra. Phân vùng dữ liệu, phép rút gọn, trao đổi biên và thứ tự tổng hợp có thể tạo lỗi nếu giả định rằng mỗi worker nhìn thấy toàn bộ dữ liệu.

Phân tích hiệu năng phải đi cùng điều kiện đúng đắn: mọi phần tử được xử lý đúng số lần, không bỏ sót vùng biên, không ghi đè kết quả của worker khác và mọi phụ thuộc dữ liệu được đồng bộ đúng.

## 2. Strong scaling: cố định bài toán, tăng tài nguyên

Trong strong scaling, tổng đầu vào N không đổi. Ta tăng P và đo xem cùng bài toán hoàn thành nhanh hơn bao nhiêu.

Ví dụ, một tập dữ liệu 100 triệu bản ghi được xử lý trên 1, 2, 4, 8 hoặc 16 worker. Dù số worker tăng, tổng số bản ghi vẫn là 100 triệu.

Nếu công việc có thể chia đều và không có overhead, thời gian lý tưởng là:

\[
T_P(N)=\frac{T_1(N)}P
\]

và speedup lý tưởng là P. Trong thực tế, thời gian không thể giảm vô hạn vì luôn có phần không song song được hoặc chi phí phối hợp.

### 2.1. Khi nào strong scaling hữu ích?

- Một mô phỏng có kích thước đầu vào cố định cần hoàn thành nhanh hơn.
- Một truy vấn phân tích dữ liệu có deadline.
- Một tác vụ dựng hình hoặc xử lý ảnh cần giảm thời gian chờ.
- Một bài toán khoa học có độ phân giải cố định nhưng cần chạy trên nhiều lõi.

### 2.2. Giới hạn khi tăng P

Khi N cố định, lượng công việc trung bình mỗi worker giảm theo P. Đến một điểm, mỗi worker chỉ còn ít việc nhưng vẫn phải trả chi phí tạo task, gửi message, đồng bộ và phân phối dữ liệu.

Nếu chi phí phối hợp không giảm theo lượng việc, việc thêm worker có thể không giúp nhanh hơn, thậm chí làm chậm hơn.

## 3. Định luật Amdahl và giới hạn strong scaling

Định luật Amdahl mô hình hóa giới hạn của việc tăng tốc một chương trình khi một phần công việc không thể song song hóa.

Giả sử:
- s là tỷ lệ thời gian tuần tự trong chương trình chạy một bộ xử lý.
- 1−s là tỷ lệ công việc có thể chia đều cho nhiều bộ xử lý.
- Phần tuần tự không được rút ngắn khi tăng P.
- Phần song song được chia lý tưởng, chưa tính giao tiếp và đồng bộ.

Chuẩn hóa thời gian chạy tuần tự thành 1. Thời gian trên P bộ xử lý là:

\[
T_P=s+\frac{1-s}{P}
\]

Do đó speedup:

\[
\boxed{
S_{\mathrm{Amdahl}}(P)
=\frac{1}{s+\frac{1-s}{P}}
}
\]

Khi P tiến tới vô hạn:

\[
\boxed{
S_{\max}=\frac1s
}
\]

Ngay cả khi phần song song được xử lý tức thời, phần tuần tự vẫn tạo giới hạn.

### 3.1. Ví dụ số

Giả sử 5% thời gian là tuần tự, tức s = 0,05.

| P | Speedup lý tưởng theo Amdahl | Efficiency |
|---:|---:|---:|
| 1 | 1,00 | 100% |
| 2 | 1,90 | 95% |
| 4 | 3,48 | 87% |
| 8 | 5,93 | 74% |
| 10 | 6,90 | 69% |
| 16 | 9,14 | 57% |
| 32 | 12,55 | 39% |
| 64 | 15,42 | 24% |
| 100 | 16,81 | 17% |

Với P = 100, dù có 100 bộ xử lý, speedup chỉ khoảng 16,8 lần theo mô hình. Giới hạn khi P tăng vô hạn là 20 lần.

### 3.2. Suy ra công thức

Thời gian tuần tự được chia thành hai phần:

\[
T_1=T_{\mathrm{serial}}+T_{\mathrm{parallel}}
\]

Với tỷ lệ s:

\[
T_{\mathrm{serial}}=sT_1
\]

\[
T_{\mathrm{parallel}}=(1-s)T_1
\]

Nếu phần song song được chia đều cho P bộ xử lý:

\[
T_P=sT_1+\frac{(1-s)T_1}{P}
\]

Chia T₁ cho hai vế để lấy speedup, ta thu được công thức Amdahl.

### 3.3. Phần tuần tự có thể xuất hiện ở đâu?

- Đọc và phân tích đầu vào trước khi chia việc.
- Tạo cấu trúc dữ liệu chung.
- Điều phối task hoặc lập lịch.
- Gộp kết quả sau khi worker hoàn thành.
- Một đoạn phụ thuộc tuần tự trong thuật toán.
- Khởi tạo hoặc ghi kết quả cuối cùng.

Phần tuần tự không nhất thiết là một đoạn mã rõ ràng. Nó có thể xuất hiện do tranh chấp khóa, một tài nguyên dùng chung hoặc một bước giao tiếp bắt buộc.

### 3.4. Amdahl trong hệ thống thực tế

Mô hình Amdahl cơ bản chưa tính overhead phụ thuộc P. Một mô hình thực tế hơn có thể viết:

\[
T_P(N)=sT_1(N)+\frac{(1-s)T_1(N)}P+T_o(P,N)
\]

Trong đó T_o gồm giao tiếp, đồng bộ, tạo task, mất cân bằng tải và các chi phí phụ khác.

Nếu T_o tăng nhanh khi P tăng, strong scaling có thể bão hòa sớm hơn dự đoán của công thức Amdahl cơ bản.

### 3.5. Granularity và kích thước task

Nếu task quá nhỏ, chi phí lập lịch và giao tiếp có thể lớn hơn thời gian tính toán của task. Nếu task quá lớn, số task ít và khó phân phối đều trên P worker.

Granularity là kích thước công việc mỗi task. Trong strong scaling, N cố định nên granularity trung bình giảm khi P tăng. Cần có đủ công việc độc lập để mỗi worker bận trong thời gian đủ dài so với overhead.

## 4. Weak scaling: tăng bài toán cùng tài nguyên

Trong weak scaling, khi tăng số worker, tổng kích thước bài toán cũng tăng để giữ lượng công việc trên mỗi worker gần như không đổi.

Một mô hình đơn giản là:

\[
N(P)=P n_0
\]

trong đó n₀ là lượng dữ liệu mỗi worker xử lý.

Nếu mỗi worker thực hiện cùng một lượng công việc độc lập và overhead không tăng đáng kể, thời gian chạy có thể gần như không đổi khi P tăng.

### 4.1. Hiệu suất weak scaling

Gọi \(T_1(n_0)\) là thời gian một worker xử lý lượng việc cơ sở n₀. Khi P worker xử lý tổng Pn₀ phần tử, định nghĩa một dạng weak-scaling efficiency:

\[
\boxed{
E_{\mathrm{weak}}(P)
=\frac{T_1(n_0)}{T_P(Pn_0)}
}
\]

Nếu thời gian giữ nguyên, hiệu suất bằng 1. Nếu thời gian tăng 20%, hiệu suất là 1/1,2 ≈ 0,833.

Theo cách định nghĩa này, scaled speedup tương ứng là:

\[
S_{\mathrm{weak}}(P)=P E_{\mathrm{weak}}(P)
\]

Khi E_weak gần 1, throughput toàn hệ thống tăng gần tuyến tính với P trong khi công việc mỗi worker không đổi.

Cần ghi rõ baseline và cách đo. Một số hệ thống báo cáo trực tiếp thời gian weak scaling thay vì một chỉ số efficiency; không nên so sánh các con số nếu cách chuẩn hóa khác nhau.

### 4.2. Ví dụ xử lý bản ghi

Giả sử mỗi worker xử lý 1 triệu bản ghi độc lập trong 2 giây. Khi tăng từ 1 lên 64 worker, tổng số bản ghi tăng từ 1 triệu lên 64 triệu.

Nếu mỗi worker vẫn xử lý 1 triệu bản ghi và không có giao tiếp toàn cục, thời gian lý tưởng vẫn khoảng 2 giây. Throughput tăng 64 lần.

Nếu phải thực hiện bước tổng hợp toàn cục, đồng bộ hoặc trao đổi dữ liệu, thời gian có thể tăng, chẳng hạn từ 2 giây lên 2,4 giây. Khi đó:

\[
E_{\mathrm{weak}}=\frac{2}{2,4}\approx0,833
\]

Hệ thống vẫn mở rộng khá tốt, nhưng chi phí toàn cục đã trở nên đáng kể.

### 4.3. Ví dụ mô phỏng lưới

Một mô phỏng stencil hai chiều chia lưới thành các tile. Mỗi worker giữ một tile có diện tích gần cố định. Khi tăng P, số tile tăng và lưới toàn cục lớn hơn.

Nếu tile có cạnh t, diện tích mỗi tile xấp xỉ t². Với P tile, tổng số ô tăng gần Pt², còn cạnh lưới vuông tăng gần t√P.

Mỗi bước thời gian, worker cập nhật ô bên trong và trao đổi vùng biên (halo) với các worker lân cận. Công việc tính toán mỗi worker có thể giữ ổn định, nhưng lượng giao tiếp biên và số worker lân cận cũng ảnh hưởng thời gian.

### 4.4. Weak scaling không có nghĩa mọi chi phí đều cố định

Dù dữ liệu cục bộ mỗi worker không đổi:
- Số message toàn hệ thống có thể tăng.
- Một bước reduction có thể cần O(log P) vòng trao đổi.
- Mạng có thể bão hòa băng thông.
- Metadata điều phối có thể tăng theo P.
- Một dịch vụ lưu trữ chung có thể trở thành nút nghẽn.
- Mất cân bằng tải có thể tăng khi số worker lớn.

Weak scaling đo khả năng giữ thời gian gần ổn định khi mở rộng cả bài toán và tài nguyên; nó không đảm bảo điều đó xảy ra.

## 5. Định luật Gustafson và cách nhìn scaled speedup

Định luật Gustafson mô tả tình huống khi có thêm bộ xử lý, ta dùng tài nguyên để giải một bài toán lớn hơn trong khoảng thời gian gần cố định.

Giả sử một lần chạy song song trên P bộ xử lý có thời gian đã chuẩn hóa bằng 1:
- Phần tuần tự chiếm tỷ lệ α của thời gian chạy đó.
- Phần song song chiếm tỷ lệ 1−α.

Nếu giữ phần tuần tự ở mức α nhưng mở rộng phần song song lên P lần để mỗi worker có lượng việc tương tự, thời gian tuần tự tương ứng của bài toán mở rộng là:

\[
T_1^{\mathrm{scaled}}=\alpha+P(1-\alpha)
\]

Do đó scaled speedup:

\[
\boxed{
S_{\mathrm{Gustafson}}(P)
=P-\alpha(P-1)
}
\]

### 5.1. Ví dụ

Nếu α = 0,05 và P = 16:

\[
S_{\mathrm{Gustafson}}
=16-0,05(15)=15,25
\]

Kết quả gần speedup lý tưởng 16. Đây là một cách nhìn khác Amdahl: thay vì giữ nguyên tổng bài toán, ta tăng phần công việc song song khi có thêm tài nguyên.

### 5.2. Amdahl và Gustafson không mâu thuẫn

- Amdahl giữ N cố định và hỏi thời gian giảm được bao nhiêu.
- Gustafson giữ thời gian chạy song song gần cố định và hỏi có thể tăng kích thước bài toán bao nhiêu.

Cùng một hệ thống có thể có strong scaling bão hòa nhưng weak scaling vẫn tốt. Ví dụ, một mô phỏng có phần khởi tạo tuần tự đáng kể sẽ khó rút ngắn một bài toán nhỏ cố định, nhưng có thể xử lý lưới lớn hơn khi tăng số worker vì phần cập nhật lưới chiếm đa số thời gian.

### 5.3. Diễn giải α cẩn thận

Trong công thức Gustafson, α là tỷ lệ thời gian tuần tự quan sát được trong lần chạy song song chuẩn hóa trên P worker. Nó không nhất thiết bằng tỷ lệ s được đo từ chương trình tuần tự ở một kích thước khác.

Khi công việc được mở rộng, phần song song tăng theo P, còn phần tuần tự giả định giữ nguyên. Nếu workload hoặc thuật toán thay đổi theo cách khác, công thức cần được điều chỉnh.

### 5.4. Chọn định luật phù hợp

Nếu mục tiêu là giảm thời gian hoàn thành một đầu vào đã cho, Amdahl và strong scaling là góc nhìn phù hợp. Nếu mục tiêu là tăng quy mô dữ liệu xử lý với hệ thống lớn hơn, weak scaling và Gustafson thường phù hợp hơn.

Không nên chọn công thức chỉ vì nó cho speedup lớn hơn. Phải chọn mô hình phù hợp với câu hỏi vận hành.

## 6. So sánh strong scaling và weak scaling

| Thuộc tính | Strong scaling | Weak scaling |
|---|---|---|
| Tổng kích thước N | Cố định | Tăng theo P |
| Công việc mỗi worker | Giảm khi P tăng | Gần như cố định |
| Mục tiêu | Giảm latency cho cùng bài toán | Giữ latency khi bài toán lớn hơn |
| Baseline | T₁(N) | T₁(n₀) |
| Chỉ số thường dùng | Speedup, strong efficiency | Weak efficiency, scaled speedup |
| Giới hạn điển hình | Phần tuần tự, task quá nhỏ, overhead | Giao tiếp toàn cục, mạng, I/O, điều phối |
| Câu hỏi | Cùng bài toán chạy nhanh hơn bao nhiêu? | Tài nguyên tăng giúp xử lý thêm bao nhiêu dữ liệu? |

### 6.1. Một hệ thống có thể tốt ở weak scaling nhưng kém ở strong scaling

Giả sử mỗi worker có thể xử lý 10.000 phần tử độc lập trong 1 giây. Với 100 worker, hệ thống xử lý 1 triệu phần tử trong khoảng 1 giây.

Nhưng nếu chỉ có 10.000 phần tử và vẫn dùng 100 worker, mỗi worker chỉ nhận khoảng 100 phần tử. Chi phí điều phối và giao tiếp có thể lớn hơn phần tính toán. Vì vậy hệ thống có thể giữ thời gian tốt khi dữ liệu tăng cùng P nhưng không hiệu quả khi chia một bài toán nhỏ cho quá nhiều worker.

### 6.2. Một hệ thống có thể tốt ở strong scaling nhưng yếu ở weak scaling

Một chương trình có thể chia tốt một ma trận cố định, nhưng khi tăng số worker và tăng ma trận theo P, lượng trao đổi biên hoặc dữ liệu trung gian có thể tăng nhanh. Khi đó thời gian mỗi worker giữ ổn định nhưng tổng giao tiếp toàn cục làm weak scaling suy giảm.

### 6.3. Không so sánh speedup khác bài toán mà không chuẩn hóa

Nếu T₁ đo bài toán N còn T_P đo bài toán 10N, tỷ số T₁/T_P không phải strong-scaling speedup vì đầu vào khác nhau. Nó có thể là một phần của đánh giá scaled speedup, nhưng cần dùng đúng baseline và công thức.

Mỗi báo cáo phải ghi rõ N(P), P, thời gian, metric và cách chuẩn hóa.

## 7. Work, span và giới hạn song song

Strong scaling và weak scaling mô tả cách kích thước đầu vào thay đổi. Work-span cung cấp một mô hình khác để hiểu giới hạn song song của thuật toán.

Gọi:
- W: tổng số thao tác, tức work.
- S: độ dài đường phụ thuộc dài nhất, tức span hoặc critical path.
- P: số bộ xử lý.

Thời gian chạy trên P bộ xử lý bị chặn dưới bởi:

\[
\boxed{
T_P\geq\max\left(\frac WP,S\right)
}
\]

Do đó speedup không thể vượt quá:

\[
S_P\leq\min\left(P,\frac WS\right)
\]

Tỷ số W/S được gọi là parallelism tối đa theo mô hình work-span.

### 7.1. Hệ quả với strong scaling

Nếu N cố định thì W(N) và S(N) cố định. Khi P vượt quá W/S, span trở thành giới hạn: thêm bộ xử lý không thể giảm thời gian dưới S.

Ngay cả trước giới hạn đó, overhead lập lịch, đồng bộ và giao tiếp có thể khiến hiệu suất suy giảm.

### 7.2. Hệ quả với weak scaling

Nếu N tăng theo P, W(N(P)) cũng tăng. Parallelism W/S có thể tăng đủ để sử dụng thêm bộ xử lý, nhưng điều đó còn phụ thuộc span có tăng nhanh hay không.

Ví dụ, một phép reduction trên P phần tử có thể dùng cây reduction với span O(log P), trong khi work là O(P). Cấu trúc cây giúp giữ chiều sâu nhỏ hơn cách cộng tuần tự O(P), nhưng vẫn có các vòng giao tiếp và đồng bộ.

### 7.3. Phân biệt work và thời gian trên mỗi worker

Trong weak scaling, mỗi worker có thể nhận cùng số phần tử nhưng tổng work tăng theo P. Nếu thuật toán có một bước tuần tự trên toàn bộ N, phần đó cũng tăng theo N và có thể phá vỡ thời gian ổn định.

Do đó, chỉ giữ công việc cục bộ không đổi là chưa đủ; cần kiểm tra cả các bước toàn cục.

## 8. Overhead, giao tiếp và mất cân bằng tải

Hiệu năng song song phụ thuộc nhiều vào chi phí ngoài phép tính chính.

### 8.1. Giao tiếp

Worker có thể phải gửi dữ liệu cho nhau hoặc cho coordinator. Chi phí giao tiếp phụ thuộc:
- Số message.
- Kích thước message.
- Độ trễ khởi tạo mỗi message.
- Băng thông mạng.
- Cấu trúc liên kết và khoảng cách giữa các node.

Một mô hình đơn giản cho một message kích thước m byte là:

\[
T_{\mathrm{message}}\approx\lambda+\frac{m}{B_{\mathrm{net}}}
\]

Trong đó λ là độ trễ khởi tạo và B_net là băng thông hiệu dụng. Gửi nhiều message nhỏ có thể đắt hơn gửi ít message lớn dù tổng byte tương đương.

### 8.2. Đồng bộ

Barrier buộc worker chờ nhau trước khi tiếp tục. Nếu một worker chậm, các worker còn lại có thể nhàn rỗi tại barrier.

Reduction, khóa và atomic operation cũng tạo phụ thuộc hoặc tranh chấp. Khi P tăng, số luồng cạnh tranh tài nguyên chung có thể tăng.

### 8.3. Mất cân bằng tải

Nếu worker i nhận công việc W_i, thời gian hoàn thành pha song song thường bị quyết định bởi worker chậm nhất:

\[
T_{\mathrm{phase}}\approx\max_i T_i
\]

Chia số phần tử đều không đảm bảo chia thời gian đều nếu một số phần tử đòi hỏi nhiều xử lý hơn.

Dynamic scheduling có thể giảm mất cân bằng nhưng thêm chi phí lấy task, đồng bộ và truyền dữ liệu.

### 8.4. Băng thông bộ nhớ

Khi nhiều worker cùng quét dữ liệu, tổng lưu lượng có thể vượt băng thông bộ nhớ. Sau khi bão hòa, tăng P không làm dữ liệu được đọc nhanh hơn đáng kể.

Đây là lý do strong scaling của các kernel memory-bound thường bão hòa sớm, dù còn nhiều lõi CPU chưa được sử dụng hết.

### 8.5. I/O và lưu trữ chung

Trong weak scaling, tổng dữ liệu tăng cùng P. Nếu tất cả worker đọc từ một hệ thống lưu trữ chung, tải I/O có thể tăng nhanh hơn năng lực cấp dữ liệu. Cần phân tích số block, số request, băng thông và mức song song của thiết bị.

### 8.6. Tổng hợp thời gian

Có thể dùng mô hình khái quát:

\[
T_P=T_{\mathrm{compute}}+
T_{\mathrm{communication}}+
T_{\mathrm{sync}}+
T_{\mathrm{I/O}}+
T_{\mathrm{imbalance}}
\]

Các thành phần có thể chồng lấp nhau, nên phép cộng chỉ là mô hình phân rã để suy nghĩ và đo đạc. Khi có overlap, cần tránh cộng hai lần cùng một khoảng thời gian.

## 9. Thiết kế thí nghiệm cho hai kiểu scaling

### 9.1. Thí nghiệm strong scaling

1. Chọn một đầu vào cố định N.
2. Chạy với P = 1 để lấy baseline T₁(N).
3. Chạy lại cùng dữ liệu với các giá trị P tăng dần.
4. Giữ nguyên thuật toán, độ chính xác, cấu hình và cách đo.
5. Tính speedup \(T_1(N)/T_P(N)\).
6. Tính efficiency bằng speedup/P.
7. Ghi thời gian từng pha, giao tiếp, đồng bộ và I/O.
8. Xác định điểm bão hòa khi tăng P không còn giảm thời gian đáng kể.

Không được thay dữ liệu hoặc độ khó đầu vào giữa các lần chạy nếu đang đo strong scaling.

### 9.2. Thí nghiệm weak scaling

1. Chọn lượng việc cục bộ n₀ cho mỗi worker.
2. Với P worker, tạo đầu vào tổng N(P) theo quy tắc đã định, ví dụ Pn₀.
3. Bảo đảm mỗi worker nhận workload cục bộ tương đương.
4. Đo thời gian hoàn thành toàn hệ thống.
5. So sánh với baseline một worker xử lý n₀.
6. Tính \(E_{\mathrm{weak}}=T_1(n_0)/T_P(Pn_0)\).
7. Ghi số message, tổng byte, barrier, I/O và mức mất cân bằng.
8. Kiểm tra kết quả đúng khi N thay đổi.

Trong weak scaling, không nên giữ nguyên tổng đầu vào rồi chia nhỏ hơn cho nhiều worker; như vậy đó là strong scaling.

### 9.3. Các yếu tố phải kiểm soát

- Cùng loại CPU, số lõi và tần số nếu có thể.
- Cùng phiên bản chương trình và compiler flags.
- Cùng cách phân vùng dữ liệu.
- Ghi rõ thời gian khởi động, nạp dữ liệu và tiền xử lý có được tính hay không.
- Chạy lặp nhiều lần, báo cáo trung vị hoặc phân vị.
- Tránh so sánh một lần chạy warm cache với một lần chạy cold cache.
- Ghi cả số worker thực sự hoạt động và số worker được cấu hình.

### 9.4. Bảng báo cáo mẫu

| P | N | Thời gian | Speedup/Scaled speedup | Efficiency | Ghi chú |
|---:|---:|---:|---:|---:|---|
| 1 | N₀ | ... | 1,00 | 1,00 | Baseline |
| 2 | ... | ... | ... | ... | ... |
| 4 | ... | ... | ... | ... | ... |
| 8 | ... | ... | ... | ... | ... |
| 16 | ... | ... | ... | ... | ... |

Bảng phải ghi rõ cột N thay đổi hay giữ cố định. Không dùng chung một tiêu đề “speedup” cho hai loại thí nghiệm mà không nêu cách chuẩn hóa.

### 9.5. Vẽ hai đồ thị riêng

- Strong scaling: trục ngang là P, trục dọc là speedup hoặc thời gian cho cùng N; có thể thêm đường lý tưởng S=P.
- Weak scaling: trục ngang là P, trục dọc là thời gian cho workload cục bộ cố định hoặc weak efficiency; đường lý tưởng là thời gian không đổi hoặc efficiency bằng 1.

Hai đồ thị trực quan hóa hai mục tiêu khác nhau. Không nên đặt chúng cạnh nhau rồi so sánh trực tiếp độ dốc mà không xét đơn vị và baseline.

## 10. Isoefficiency và khả năng mở rộng

Một thuật toán có thể cần tăng kích thước bài toán theo P nhanh đến mức nào để giữ hiệu suất gần một giá trị mục tiêu? Câu hỏi này được mô tả bằng hàm isoefficiency.

Gọi W là work tuần tự của bài toán và T_o(P,W) là overhead song song. Trong một mô hình chi phí phổ biến:

\[
E(P,W)=\frac{W}{W+T_o(P,W)}
\]

Để giữ efficiency không thấp hơn một hằng số E₀, overhead phải được kiểm soát tương ứng với work:

\[
T_o(P,W)=O(W)
\]

Hàm isoefficiency mô tả mức tăng tối thiểu của W theo P để đạt điều kiện đó. Nếu W cần tăng quá nhanh, thuật toán khó mở rộng vì phải tăng bài toán rất lớn mới sử dụng hiệu quả thêm tài nguyên.

### 10.1. Ví dụ trực giác

Nếu overhead giao tiếp tăng theo P² còn work chỉ tăng theo P, efficiency có thể suy giảm khi P lớn. Để giữ efficiency, phải tăng W đủ nhanh để overhead không lấn át work; điều đó có thể đòi hỏi kích thước bài toán tăng mạnh.

Nếu overhead chỉ tăng gần tuyến tính theo P và work cũng tăng tuyến tính, thuật toán có thể duy trì hiệu suất tốt hơn.

Đây là trực giác phụ thuộc mô hình overhead cụ thể; muốn tính hàm isoefficiency phải thay biểu thức T_o của thuật toán vào công thức efficiency.

### 10.2. Isoefficiency không thay thế weak scaling

Weak scaling thường đặt một workload cục bộ cố định và quan sát thời gian. Isoefficiency là phân tích lý thuyết xem cần tăng work thế nào để duy trì efficiency. Hai cách nhìn bổ sung nhau:
- Weak scaling là một thiết kế workload và thí nghiệm.
- Isoefficiency là một quan hệ giữa overhead, work và số bộ xử lý.

## 11. Chọn chiến lược scaling theo nhu cầu

### 11.1. Khi cần hoàn thành một bài toán nhanh hơn

Ưu tiên strong scaling. Tìm phần tuần tự, giảm đồng bộ, tăng granularity hợp lý, cải thiện locality và giảm tranh chấp tài nguyên. Khi đã gần giới hạn span hoặc băng thông, thêm worker có thể không đáng chi phí.

### 11.2. Khi cần xử lý dữ liệu lớn hơn

Ưu tiên weak scaling. Giữ công việc cục bộ ổn định, kiểm tra chi phí toàn cục, mở rộng lưu trữ và mạng, đồng thời bảo đảm phân vùng dữ liệu không tạo hotspot.

### 11.3. Khi hệ thống cần cả hai

Một nền tảng có thể cần vừa giảm latency cho job nhỏ vừa xử lý throughput cao cho workload lớn. Có thể dùng cấu hình khác nhau:
- Job nhỏ dùng ít worker để tránh overhead.
- Job lớn dùng nhiều worker và phân vùng dữ liệu.
- Batch độc lập được chạy song song giữa các job thay vì chia một job nhỏ thành quá nhiều task.

Quyết định cần dựa trên latency, throughput, chi phí tài nguyên và SLA của hệ thống.

## 12. Những lỗi thường gặp

**Gọi mọi phép đo nhiều bộ xử lý là strong scaling.** Nếu tổng kích thước bài toán tăng theo P, đó là weak scaling hoặc một thí nghiệm scaled-size khác.

**Tính speedup bằng hai bài toán khác kích thước mà không ghi rõ.** Strong speedup phải dùng cùng N ở baseline và lần chạy song song.

**Cho rằng weak scaling lý tưởng luôn có thời gian bằng 0 overhead.** Giao tiếp, reduction, I/O và điều phối vẫn có thể tăng theo P.

**Nhầm công việc cục bộ cố định với tổng work cố định.** Trong weak scaling, tổng work tăng theo tài nguyên; mỗi worker chỉ giữ lượng việc gần cố định.

**Dùng định luật Amdahl để kết luận về workload mở rộng mà không nêu giả định.** Amdahl mô tả bài toán cố định; Gustafson mô tả cách nhìn scaled workload với phần tuần tự được chuẩn hóa.

**Nhầm α trong Gustafson với s đo từ chương trình tuần tự.** α là tỷ lệ thời gian tuần tự trong lần chạy song song được chuẩn hóa theo mô hình Gustafson.

**Bỏ qua span.** Ngay cả khi work rất lớn, đường phụ thuộc tuần tự vẫn giới hạn tốc độ.

**Giả định chia đều số phần tử là chia đều thời gian.** Chi phí mỗi phần tử có thể khác nhau, tạo mất cân bằng tải.

**Bỏ qua băng thông và I/O.** Nhiều worker có thể tranh cùng một tài nguyên và làm throughput bão hòa.

**Tính overhead hai lần.** Nếu giao tiếp đã được chồng lấp với tính toán, mô hình thời gian phải phản ánh overlap.

**So sánh benchmark khác môi trường.** Khác CPU, mạng, cache, runtime hoặc dữ liệu có thể làm kết quả không còn công bằng.

**Không ghi N(P).** Thiếu quan hệ giữa kích thước bài toán và số worker khiến không thể diễn giải kết quả scaling.

## 13. Quy trình phân tích một thuật toán song song

Khi đánh giá khả năng mở rộng:

1. **Xác định mục tiêu:** giảm thời gian một bài toán hay tăng kích thước xử lý.
2. **Định nghĩa N:** mô tả chính xác kích thước đầu vào.
3. **Định nghĩa P:** số worker thực sự tham gia.
4. **Chọn strong hay weak scaling:** ghi rõ N cố định hay N tăng theo P.
5. **Xác định baseline:** T₁(N) cho strong scaling hoặc T₁(n₀) cho weak scaling.
6. **Đo speedup và efficiency:** dùng đúng công thức tương ứng.
7. **Phân tích phần tuần tự:** áp dụng Amdahl nếu giả định phù hợp.
8. **Phân tích scaled workload:** dùng góc nhìn Gustafson khi công việc tăng theo P.
9. **Tính work và span:** xác định giới hạn song song lý thuyết.
10. **Đo overhead:** giao tiếp, đồng bộ, lập lịch, I/O và mất cân bằng.
11. **Kiểm tra tài nguyên dùng chung:** băng thông bộ nhớ, mạng, lưu trữ và khóa.
12. **Thiết kế benchmark:** giữ N cố định cho strong scaling; giữ n₀ cục bộ cố định cho weak scaling.
13. **Báo cáo đầy đủ:** P, N(P), thời gian, speedup, efficiency và môi trường.
14. **Nêu phạm vi kết luận:** workload, phần cứng, mô hình và giới hạn đã kiểm tra.

### 13.1. Mẫu kết luận kỹ thuật

Một kết luận strong scaling có thể viết:

“Với đầu vào cố định N = ..., tăng P từ ... lên ... làm thời gian giảm từ ... xuống ...; speedup là ... và efficiency là .... Tốc độ cải thiện bão hòa sau P = ... do phần tuần tự/giao tiếp/băng thông ... chi phối.”

Một kết luận weak scaling có thể viết:

“Giữ n₀ = ... đơn vị trên mỗi worker, tăng P từ ... lên ... làm tổng kích thước N(P) tăng từ ... lên .... Thời gian tăng từ ... lên ..., weak efficiency là .... Chi phí tăng chủ yếu đến từ ...”

Hai mẫu này giúp người đọc hiểu rõ câu hỏi đã được kiểm tra và giới hạn của kết quả.

## 14. Bài tập tự kiểm tra

**Bài 1.** Phân biệt strong scaling và weak scaling bằng cách mô tả N thay đổi thế nào khi P tăng.

**Bài 2.** Một bài toán cố định có T₁ = 100 giây, chạy trên 10 worker mất 20 giây. Tính speedup và efficiency strong scaling.

**Bài 3.** Với phần tuần tự s = 0,1, tính giới hạn speedup theo Amdahl khi P tiến tới vô hạn.

**Bài 4.** Với s = 0,05 và P = 10, tính speedup Amdahl xấp xỉ.

**Bài 5.** Một worker xử lý n₀ bản ghi trong 2 giây. Với 32 worker, tổng đầu vào là 32n₀ và thời gian là 2,5 giây. Tính weak efficiency theo định nghĩa của bài.

**Bài 6.** Với α = 0,1 và P = 20, tính scaled speedup theo Gustafson.

**Bài 7.** Vì sao Amdahl và Gustafson không mâu thuẫn dù có thể cho kết quả speedup khác nhau?

**Bài 8.** Một thuật toán có work W = 1200 và span S = 100. Theo cận work-span, speedup không thể vượt quá bao nhiêu?

**Bài 9.** Nêu hai nguyên nhân làm weak scaling suy giảm dù công việc cục bộ mỗi worker không đổi.

**Bài 10.** Vì sao cần giữ cùng N khi đo strong scaling?

**Bài 11.** Một thuật toán xử lý số phần tử bằng nhau trên mọi worker nhưng mỗi phần tử có chi phí khác nhau. Vấn đề gì có thể xảy ra?

**Bài 12.** Phân biệt weak scaling efficiency và scaled speedup.

### Gợi ý đáp án

1. Strong scaling giữ N cố định; weak scaling tăng N theo P để giữ lượng việc trên mỗi worker gần cố định.
2. Speedup = 100/20 = 5; efficiency = 5/10 = 0,5 hay 50%.
3. \(S_{\max}=1/s=10\).
4. \(S=1/(0,05+0,95/10)=1/0,145\approx6,90\).
5. \(E_{\mathrm{weak}}=2/2,5=0,8\), tức 80%.
6. \(S_G=20-0,1(19)=18,1\).
7. Amdahl giữ bài toán cố định; Gustafson mở rộng phần công việc song song khi tăng P. Hai công thức trả lời hai câu hỏi khác nhau.
8. \(W/S=1200/100=12\); speedup không vượt quá min(P,12).
9. Giao tiếp/reduction tăng theo P; mạng hoặc I/O bão hòa; điều phối, đồng bộ hoặc mất cân bằng tăng.
10. Nếu N thay đổi, tỷ số thời gian trộn cả tác động của kích thước đầu vào và số worker, không còn đo riêng khả năng tăng tốc cùng một bài toán.
11. Mất cân bằng tải; worker nhận phần tử đắt hơn sẽ kết thúc muộn và giữ các worker khác chờ.
12. Weak efficiency là tỷ số thời gian baseline cục bộ với thời gian chạy bài toán mở rộng; scaled speedup bằng P nhân weak efficiency theo định nghĩa đã nêu.

## Kết luận

Strong scaling giữ nguyên tổng kích thước bài toán và tăng tài nguyên để giảm thời gian hoàn thành. Weak scaling tăng kích thước bài toán cùng tài nguyên để giữ công việc cục bộ gần như không đổi. Amdahl giải thích giới hạn khi phần tuần tự chi phối một bài toán cố định; Gustafson mô tả khả năng tăng quy mô công việc khi có thêm bộ xử lý.

Để đánh giá đúng, hãy công bố N(P), P, baseline, speedup, efficiency, work, span và overhead. Giao tiếp, đồng bộ, mất cân bằng tải, băng thông bộ nhớ và I/O có thể làm cả hai kiểu scaling suy giảm. Chọn mô hình theo mục tiêu thực tế: giảm latency cho một bài toán đã cho hay tăng throughput và kích thước dữ liệu khi tài nguyên tăng.
