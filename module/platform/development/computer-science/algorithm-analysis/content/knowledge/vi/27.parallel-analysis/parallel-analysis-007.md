# Phân tích song song

## Định luật Amdahl và phần công việc phải chạy tuần tự

Định luật Amdahl mô tả giới hạn tăng tốc của một chương trình khi chỉ một phần công việc có thể được thực hiện song song. Với một bài toán có kích thước cố định, giả sử phần \(s\) của thời gian chạy trên một bộ xử lý không thể song song hóa, còn phần \(1-s\) có thể chia đều cho \(p\) bộ xử lý. Trong mô hình lý tưởng, thời gian chạy chuẩn hóa là:

\[
T_p=s+\frac{1-s}{p}
\]

Do đó, tốc độ tăng tốc (speedup) là:

\[
\boxed{S(p)=\frac{1}{s+(1-s)/p}}
\]

Khi số bộ xử lý tăng vô hạn, phần song song tiến dần về thời gian 0, nhưng phần tuần tự vẫn còn. Vì vậy:

\[
\boxed{\lim_{p\to\infty}S(p)=\frac1s}
\]

Nếu 10% thời gian ban đầu thuộc phần không thể song song hóa, tốc độ tăng tốc không thể vượt quá 10 lần trong mô hình này, dù có thêm bao nhiêu bộ xử lý. Giới hạn đó cho thấy tối ưu phần tuần tự thường quan trọng hơn việc chỉ tăng số lõi.

Bài học thuộc chương **Phân tích song song** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Định luật Amdahl giúp đặt giới hạn định lượng cho lợi ích của song song hóa, còn phân tích work, span, đồng bộ và truyền dữ liệu giúp giải thích khoảng cách giữa mô hình lý tưởng và hiệu năng thực tế.

Sau bài học, người học có thể:

- Định nghĩa phần tuần tự \(s\), phần song song \(1-s\) và số bộ xử lý \(p\).
- Suy dẫn công thức tốc độ tăng tốc của Amdahl.
- Tính speedup và hiệu suất với số bộ xử lý cho trước.
- Giải thích giới hạn \(1/s\) khi số bộ xử lý tăng rất lớn.
- Tính số bộ xử lý cần thiết để đạt một mục tiêu speedup.
- Xác định mức giảm phần tuần tự cần có cho một mục tiêu hiệu năng.
- Phân biệt phần tuần tự thực sự với phần mã chỉ tình cờ được viết tuần tự.
- Nhận diện phụ thuộc dữ liệu, đồng bộ và I/O có thể tạo nút thắt.
- Bổ sung chi phí truyền thông, mất cân bằng tải và khởi tạo vào mô hình thực tế.
- Liên hệ Amdahl với work-span và đường găng.
- Phân biệt Amdahl cho kích thước bài toán cố định với định luật Gustafson cho bài toán mở rộng.
- Đề xuất cách đo và cải thiện phần tuần tự trong một chương trình.

## 1. Vì sao song song hóa có giới hạn?

Một chương trình có thể gồm nhiều công việc độc lập và một số công việc phụ thuộc lẫn nhau. Nhiều bộ xử lý có thể thực hiện các công việc độc lập cùng lúc, nhưng các bước phụ thuộc phải chờ kết quả trước đó.

Ví dụ, để tính tổng một mảng:

\[
x=\sum_{i=1}^{N}a_i
\]

ta có thể chia mảng thành các đoạn, tính tổng cục bộ trên từng bộ xử lý rồi cộng các tổng cục bộ. Nhưng chương trình vẫn cần một số thao tác điều phối, tạo tác vụ, kết hợp kết quả và xử lý đầu vào. Nếu phần kết hợp được viết tuần tự hoặc dữ liệu không thể chia độc lập, tốc độ tăng sẽ bị giới hạn.

Một chương trình song song vì vậy không chỉ phụ thuộc số bộ xử lý. Nó còn phụ thuộc vào tỷ lệ công việc có thể chạy đồng thời.

### 1.1. Công việc tuần tự

Phần tuần tự là phần công việc mà mô hình đang xét giả định không thể phân chia cho nhiều bộ xử lý để thực hiện đồng thời. Các nguyên nhân có thể gồm:

- Một bước phải chờ kết quả của bước trước.
- Một trạng thái dùng chung phải được cập nhật theo thứ tự.
- Một giai đoạn khởi tạo hoặc kết thúc chỉ chạy một lần.
- Một phép tính phụ thuộc dữ liệu được tạo ra từ giai đoạn trước.
- Một đoạn mã có khóa độc quyền khiến các luồng phải lần lượt đi qua.
- Một thao tác I/O hoặc điều phối chỉ có một luồng thực hiện trong thiết kế hiện tại.

Không phải mọi đoạn mã chạy trên một luồng đều là tuần tự không thể tránh. Có thể thiết kế lại thuật toán để phân chia hoặc thay đổi thứ tự tính toán. Amdahl mô tả phần còn tuần tự sau khi đã chọn một cách thiết kế cụ thể.

### 1.2. Công việc song song

Phần song song là phần có thể chia thành các tác vụ độc lập hoặc đủ ít phụ thuộc để nhiều bộ xử lý cùng thực hiện.

Ví dụ:

- Xử lý từng phần tử của một mảng.
- Tính nhiều điểm ảnh độc lập.
- Xử lý nhiều bản ghi độc lập.
- Tính các nhánh con của một cây tìm kiếm.
- Thực hiện các phép nhân ma trận trên những tile khác nhau, khi không ghi đè dữ liệu dùng chung.

Trong mô hình Amdahl đơn giản, phần này được chia đều cho p bộ xử lý nên thời gian giảm theo hệ số p. Giả định chia đều là lý tưởng; trong hệ thống thực, số tác vụ và chi phí điều phối có thể khiến thời gian không giảm tuyến tính.

### 1.3. Kích thước bài toán cố định

Amdahl xét cùng một bài toán với cùng lượng công việc tổng thể. Khi tăng p, ta phân phối phần song song của chính bài toán đó cho nhiều bộ xử lý hơn.

Nếu tăng cả kích thước bài toán theo số bộ xử lý, câu hỏi hiệu năng đã thay đổi. Đó là bối cảnh thường được phân tích bằng định luật Gustafson, sẽ được phân biệt ở phần sau.

## 2. Định nghĩa các đại lượng trong định luật Amdahl

Gọi:

- \(T_1\): thời gian chạy chương trình trên một bộ xử lý.
- \(s\): tỷ lệ thời gian của phần tuần tự trong \(T_1\), với \(0\le s\le1\).
- \(1-s\): tỷ lệ thời gian của phần có thể song song hóa.
- \(p\): số bộ xử lý được dùng.
- \(T_p\): thời gian chạy trên p bộ xử lý.
- \(S(p)\): tốc độ tăng tốc so với chạy trên một bộ xử lý.

Ta có:

\[
T_1=T_{\text{seq}}+T_{\text{par}}
\]

và:

\[
s=\frac{T_{\text{seq}}}{T_1},
\qquad
1-s=\frac{T_{\text{par}}}{T_1}
\]

Trong mô hình lý tưởng, phần tuần tự giữ nguyên thời gian; phần song song được chia đều cho p bộ xử lý.

### 2.1. Phân biệt tỷ lệ thời gian với tỷ lệ dòng mã

s không phải tỷ lệ số dòng mã tuần tự. Một đoạn mã ngắn có thể chiếm phần lớn thời gian, ví dụ chờ khóa hoặc đọc dữ liệu. Một đoạn mã dài có thể chỉ chiếm ít thời gian.

s phải được hiểu là tỷ lệ thời gian của công việc không thể song song hóa theo mô hình và thuật toán đang xét. Khi ước lượng s, cần dựa trên phân tích phụ thuộc và đo đạc, không đếm dòng lệnh.

### 2.2. s phụ thuộc vào thuật toán và đầu vào

Cùng một chương trình có thể có s khác nhau với dữ liệu khác nhau. Nếu đầu vào khiến một nhánh xử lý đặc biệt được thực hiện, phần tuần tự có thể tăng. Nếu kích thước dữ liệu thay đổi, thời gian của các pha khởi tạo, xử lý và tổng hợp cũng thay đổi theo.

Vì vậy, khi báo cáo Amdahl, cần nói rõ:

- Bài toán và bộ dữ liệu được dùng.
- Kích thước đầu vào.
- Cách xác định phần tuần tự.
- Mô hình phần cứng.
- Phiên bản thuật toán và cách chia tác vụ.

## 3. Suy dẫn công thức Amdahl

Ta chuẩn hóa thời gian chạy một bộ xử lý thành 1 đơn vị:

\[
T_1=1
\]

Phần tuần tự chiếm s đơn vị thời gian:

\[
T_{\text{seq}}=s
\]

Phần song song chiếm \(1-s\) đơn vị thời gian. Nếu chia đều cho p bộ xử lý lý tưởng, thời gian của phần này là:

\[
T_{\text{par}}(p)=\frac{1-s}{p}
\]

Hai phần được thực hiện theo thứ tự, nên tổng thời gian:

\[
\boxed{T_p=s+\frac{1-s}{p}}
\]

Speedup là thời gian cũ chia cho thời gian mới:

\[
S(p)=\frac{T_1}{T_p}
\]

Thay \(T_1=1\):

\[
\boxed{S(p)=\frac{1}{s+(1-s)/p}}
\]

Đây là công thức Amdahl trong mô hình lý tưởng.

### 3.1. Kiểm tra trường hợp p=1

Với một bộ xử lý:

\[
S(1)=\frac{1}{s+(1-s)}=1
\]

Kết quả đúng: không có tăng tốc khi so sánh chương trình với chính nó trên một bộ xử lý.

### 3.2. Trường hợp không có phần tuần tự

Nếu s=0:

\[
S(p)=\frac{1}{1/p}=p
\]

Toàn bộ công việc có thể chia đều nên speedup lý tưởng bằng số bộ xử lý.

### 3.3. Trường hợp không có phần song song

Nếu s=1:

\[
S(p)=1
\]

Thêm bộ xử lý không giúp giảm thời gian vì toàn bộ công việc phải thực hiện tuần tự.

### 3.4. Khi có cả hai phần

Với \(0<s<1\), speedup nhỏ hơn p và tiến đến một giới hạn hữu hạn khi p tăng.

Ví dụ, nếu s=0,2 và p=4:

\[
T_4=0,2+\frac{0,8}{4}=0,4
\]

\[
S(4)=\frac1{0,4}=2,5
\]

Dù có bốn bộ xử lý, tốc độ tăng chỉ là 2,5 lần.

## 4. Giới hạn tăng tốc khi số bộ xử lý rất lớn

Ta xét giới hạn:

\[
\lim_{p\to\infty}S(p)
=
\lim_{p\to\infty}
\frac{1}{s+(1-s)/p}
\]

Khi p tăng vô hạn:

\[
\frac{1-s}{p}\to0
\]

Do đó, nếu s>0:

\[
\boxed{S_{\max}=\frac1s}
\]

Đây là giới hạn tăng tốc của Amdahl.

### 4.1. Ví dụ phần tuần tự 10%

Nếu s=0,1:

\[
S_{\max}=10
\]

Không có số bộ xử lý hữu hạn nào giúp đạt đúng 10 lần trong mô hình lý tưởng; 10 chỉ là giới hạn khi p tiến tới vô hạn. Với p hữu hạn, speedup luôn nhỏ hơn 10.

### 4.2. Ví dụ phần tuần tự 5%

Nếu s=0,05:

\[
S_{\max}=20
\]

Ngay cả khi có hàng nghìn bộ xử lý, speedup vẫn không thể vượt 20 lần theo mô hình Amdahl này.

### 4.3. Bảng giới hạn theo phần tuần tự

| Phần tuần tự s | Phần song song | Giới hạn \(1/s\) |
|---:|---:|---:|
| 0,20 (20%) | 80% | 5 lần |
| 0,10 (10%) | 90% | 10 lần |
| 0,05 (5%) | 95% | 20 lần |
| 0,02 (2%) | 98% | 50 lần |
| 0,01 (1%) | 99% | 100 lần |
| 0,001 (0,1%) | 99,9% | 1.000 lần |

Bảng cho thấy giảm phần tuần tự từ 10% xuống 1% làm giới hạn lý tưởng tăng từ 10 lên 100 lần.

### 4.4. Vì sao thêm bộ xử lý dần ít tác dụng?

Khi p còn nhỏ, chia phần song song cho thêm bộ xử lý có thể giảm đáng kể thời gian. Khi p đã lớn, thành phần \((1-s)/p\) nhỏ hơn nhiều so với s. Tiếp tục tăng p chỉ làm giảm một thành phần vốn đã nhỏ, trong khi phần tuần tự không đổi.

Đó là hiện tượng lợi ích biên giảm dần.

## 5. Tính speedup và hiệu suất

Speedup đo chương trình nhanh hơn bao nhiêu lần so với chạy trên một bộ xử lý:

\[
S(p)=\frac{T_1}{T_p}
\]

Hiệu suất song song (parallel efficiency) là speedup chia cho số bộ xử lý:

\[
\boxed{E(p)=\frac{S(p)}p}
\]

Trong mô hình Amdahl lý tưởng:

\[
E(p)=
\frac{1}{ps+(1-s)}
\]

### 5.1. Ý nghĩa hiệu suất

- \(E=1\): mỗi bộ xử lý đóng góp hiệu quả như một bộ xử lý đơn trong mô hình lý tưởng.
- \(E<1\): speedup thấp hơn p.
- Hiệu suất giảm khi p tăng nếu s>0.

Hiệu suất không phải tỷ lệ CPU bận tuyệt đối trong hệ điều hành. Nó là thước đo mức sử dụng tài nguyên song song so với speedup tuyến tính lý tưởng.

### 5.2. Ví dụ tính với 8 bộ xử lý

Cho s=0,1 và p=8:

\[
T_8=0,1+\frac{0,9}{8}=0,2125
\]

\[
S(8)=\frac1{0,2125}\approx4,706
\]

Hiệu suất:

\[
E(8)=\frac{4,706}{8}\approx0,588
\]

Tức khoảng 58,8% hiệu suất theo định nghĩa speedup trên số bộ xử lý.

### 5.3. Bảng theo số bộ xử lý

Với s=0,1:

| Số bộ xử lý p | \(T_p\) chuẩn hóa | Speedup \(S(p)\) | Hiệu suất |
|---:|---:|---:|---:|
| 1 | 1,0000 | 1,00 | 100% |
| 2 | 0,5500 | 1,82 | 90,9% |
| 4 | 0,3250 | 3,08 | 76,9% |
| 8 | 0,2125 | 4,71 | 58,8% |
| 16 | 0,1563 | 6,40 | 40,0% |
| 32 | 0,1281 | 7,80 | 24,4% |
| 64 | 0,1141 | 8,76 | 13,7% |

Tăng p từ 8 lên 16 vẫn cải thiện speedup, nhưng mức tăng nhỏ hơn nhiều so với giai đoạn từ 1 lên 8.

## 6. Tính số bộ xử lý để đạt mục tiêu speedup

Giả sử muốn đạt speedup ít nhất R lần:

\[
S(p)\ge R
\]

Thay công thức Amdahl:

\[
\frac{1}{s+(1-s)/p}\ge R
\]

Với các đại lượng dương, điều kiện tương đương:

\[
s+\frac{1-s}{p}\le\frac1R
\]

Sắp xếp:

\[
\frac{1-s}{p}\le\frac1R-s
\]

Nếu \(s<1/R\), ta suy ra:

\[
\boxed{
p\ge
\frac{1-s}{1/R-s}
}
\]

Vì p là số nguyên, phải làm tròn lên.

### 6.1. Điều kiện khả thi

Nếu:

\[
s\ge\frac1R
\]

thì mục tiêu R không thể đạt với số bộ xử lý hữu hạn trong mô hình Amdahl. Khi s=1/R, R chính là giới hạn tiệm cận và chỉ tiến gần chứ không đạt với p hữu hạn.

Nói cách khác, để đạt speedup R, phần tuần tự phải nhỏ hơn \(1/R\).

### 6.2. Ví dụ: mục tiêu 8 lần

Giả sử s=0,05 và muốn đạt R=8:

\[
p\ge\frac{0,95}{1/8-0,05}
=\frac{0,95}{0,075}
\approx12,67
\]

Cần ít nhất 13 bộ xử lý trong mô hình lý tưởng.

### 6.3. Ví dụ: mục tiêu 10 lần

Vẫn với s=0,05:

\[
p\ge\frac{0,95}{0,1-0,05}
=19
\]

Cần ít nhất 19 bộ xử lý lý tưởng để đạt speedup 10 lần.

Nếu s=0,1, mục tiêu 10 lần không thể đạt với p hữu hạn, vì giới hạn chỉ là 10.

## 7. Mức tuần tự cho phép đối với mục tiêu hiệu năng

Từ công thức:

\[
S(p)=\frac{1}{s+(1-s)/p}
\]

có thể giải theo s. Với mục tiêu speedup R và số bộ xử lý p cố định:

\[
s+\frac{1-s}{p}\le\frac1R
\]

Nhân với p:

\[
ps+1-s\le\frac pR
\]

\[
s(p-1)\le\frac pR-1
\]

Nếu p>1:

\[
\boxed{
s\le\frac{p/R-1}{p-1}
}
\]

Điều kiện này cho biết phần tuần tự tối đa được phép để đạt R lần với p bộ xử lý trong mô hình lý tưởng.

### 7.1. Ví dụ

Có 16 bộ xử lý và mục tiêu speedup 8 lần:

\[
s\le\frac{16/8-1}{16-1}
=\frac1{15}
\approx0,0667
\]

Phần tuần tự phải không vượt quá khoảng 6,67%.

Nếu phần tuần tự hiện tại là 10%, cần thiết kế lại thuật toán hoặc giảm chi phí tuần tự trước khi mục tiêu trở nên khả thi.

### 7.2. Ưu tiên cải thiện phần nào?

Nếu p đã lớn, giảm s thường đem lại lợi ích cao hơn tăng p. Khi s còn lớn, giới hạn \(1/s\) thấp; thêm bộ xử lý không thể vượt qua giới hạn này.

Một quyết định tối ưu hóa nên dựa trên câu hỏi:

- Phần tuần tự chiếm bao nhiêu thời gian?
- Phần nào có thể biến thành các tác vụ độc lập?
- Có thể thay phép tính tuần tự bằng một thuật toán khác không?
- Có thể giảm khởi tạo, đồng bộ hoặc tổng hợp không?
- Chi phí truyền dữ liệu có đang biến phần song song thành nút thắt mới không?

## 8. Phần tuần tự đến từ đâu?

Trong một chương trình thực tế, phần tuần tự có thể xuất hiện ở nhiều giai đoạn.

### 8.1. Khởi tạo

Một số bước chuẩn bị chỉ chạy một lần:

- Đọc cấu hình.
- Cấp phát cấu trúc dữ liệu.
- Xây dựng chỉ mục.
- Phân tích đầu vào.
- Khởi tạo trạng thái dùng chung.

Một số bước khởi tạo có thể song song hóa, nhưng nếu thiết kế hiện tại chỉ có một luồng thực hiện, chúng đóng góp vào thời gian tuần tự đo được.

### 8.2. Phụ thuộc dữ liệu

Nếu bước sau cần kết quả của bước trước, các bước đó không thể được thực hiện đồng thời theo thứ tự tùy ý.

Ví dụ, tính dãy:

\[
x_i=x_{i-1}+a_i
\]

theo cách tuần tự trực tiếp có chuỗi phụ thuộc giữa các phần tử. Có thể dùng thuật toán prefix-sum song song để thay đổi cấu trúc phụ thuộc, nhưng thuật toán mới cần thêm công việc và bước kết hợp.

### 8.3. Đồng bộ và vùng găng

Một đoạn mã nằm trong khóa độc quyền (critical section) chỉ cho phép một luồng cập nhật tài nguyên dùng chung tại một thời điểm.

Nếu nhiều luồng liên tục tranh chấp cùng khóa, thời gian chờ có thể tăng theo p. Khi đó phần đồng bộ không chỉ là một hằng số cố định mà còn có thể tăng theo số luồng.

### 8.4. Tổng hợp kết quả

Sau khi các luồng hoàn thành, chương trình có thể cần:

- Cộng kết quả cục bộ.
- Hợp nhất danh sách.
- Ghi một tệp kết quả duy nhất.
- Kiểm tra điều kiện kết thúc.
- Cập nhật trạng thái toàn cục.

Nếu tổng hợp thực hiện tuần tự, nó tạo phần tuần tự. Có thể dùng cây giảm (tree reduction) để kết hợp theo nhiều tầng, giảm chiều sâu từ O(p) xuống O(log p) trong mô hình phù hợp.

### 8.5. I/O và truyền dữ liệu

Đọc một luồng duy nhất, ghi vào một tệp duy nhất hoặc truyền dữ liệu qua một nút trung tâm có thể tạo nút thắt tuần tự. Nhưng I/O không mặc nhiên là tuần tự: có thể dùng nhiều luồng, chia vùng dữ liệu hoặc xử lý bất đồng bộ nếu thiết bị và định dạng cho phép.

Cần phân tích đường đi dữ liệu cụ thể thay vì gắn nhãn toàn bộ I/O là tuần tự.

## 9. Tách phần tuần tự khỏi phần có thể song song

Khi phân tích một thuật toán, có thể chia thời gian một bộ xử lý thành các pha:

\[
T_1=T_A+T_B+T_C+T_D
\]

Giả sử:

- Pha A bắt buộc tuần tự.
- Pha B có thể chia đều cho p bộ xử lý.
- Pha C có thể song song nhưng có một phần kết hợp.
- Pha D ghi kết quả tuần tự.

Khi đó không nên gom toàn bộ B và C thành một phần lý tưởng nếu chi phí kết hợp đáng kể. Có thể mô hình hóa:

\[
T_p=T_A+\frac{T_B}{p}+\frac{T_C}{p}+T_{\text{combine}}(p)+T_D
\]

Nếu T_A, T_D và một phần T_combine không thể song song, chúng góp vào phần tuần tự. Nếu T_combine tăng theo p, công thức Amdahl đơn giản không còn mô tả đầy đủ.

### 9.1. Sơ đồ phân rã thời gian

    Chương trình trên một bộ xử lý
       |
       +-- Phần tuần tự: s*T1
       |
       +-- Phần có thể song song: (1-s)*T1
                    |
                    +-- Chia cho p bộ xử lý
                    |
                    +-- Chờ và đồng bộ (mô hình lý tưởng bỏ qua)
       |
       v
    Thời gian song song lý tưởng:
    Tp = s*T1 + (1-s)*T1/p

### 9.2. Phần tuần tự có thể thay đổi khi thiết kế lại

Amdahl không nói rằng s là một hằng số tự nhiên bất biến của bài toán. s phụ thuộc vào thuật toán, cách chia việc, cấu trúc dữ liệu và phần cứng.

Ví dụ, một bước tổng hợp tuần tự O(N) có thể được thay bằng phép giảm song song với chiều sâu O(log N). Thuật toán mới có thể giảm phần tuần tự nhưng thêm công việc và đồng bộ.

Do đó, tối ưu song song không chỉ là chia một chương trình hiện tại cho nhiều bộ xử lý; đôi khi cần thay đổi thuật toán để giảm chuỗi phụ thuộc.

## 10. Chi phí thực tế ngoài mô hình Amdahl lý tưởng

Công thức cơ bản giả định phần song song được chia đều, không mất thời gian tạo tác vụ, truyền dữ liệu hoặc đồng bộ. Hệ thống thật có các chi phí này.

Một mô hình mở rộng đơn giản:

\[
T_p=
T_1\left(s+\frac{1-s}{p}\right)
+T_{\text{overhead}}(p,N)
\]

Trong đó \(T_{\text{overhead}}\) có thể gồm:

- Tạo và phân phối tác vụ.
- Truyền dữ liệu giữa các bộ xử lý.
- Đồng bộ và khóa.
- Chờ do mất cân bằng tải.
- Khởi tạo và kết thúc luồng.
- I/O và sao chép dữ liệu.
- Tranh chấp cache và bộ nhớ.

Khi các chi phí bổ sung không âm, thời gian thực tế không nhỏ hơn thời gian lý tưởng trong mô hình cùng lượng công việc. Speedup đo được vì vậy thường thấp hơn cận Amdahl lý tưởng.

### 10.1. Truyền thông

Trong hệ thống nhiều máy, các bộ xử lý có thể phải gửi dữ liệu qua mạng. Độ trễ và băng thông làm tăng thời gian. Một tác vụ nhỏ có thể tốn ít thời gian tính nhưng nhiều thời gian truyền dữ liệu.

### 10.2. Đồng bộ

Barrier, khóa, atomic và hàng đợi công việc đều có chi phí. Nếu nhiều luồng phải chờ một luồng chậm nhất, thời gian toàn pha bị kéo dài.

### 10.3. Mất cân bằng tải

Nếu một bộ xử lý nhận nhiều công việc hơn các bộ xử lý khác, nó có thể trở thành nút thắt. Thời gian pha song song bị quyết định bởi bộ xử lý hoàn thành muộn nhất, không phải trung bình số công việc.

### 10.4. Chi phí tạo tác vụ quá nhỏ

Chia công việc thành quá nhiều tác vụ nhỏ có thể làm chi phí lập lịch và chuyển ngữ cảnh lớn hơn phần tính toán hữu ích. Cần chọn kích thước hạt (grain size) đủ lớn để amortize overhead.

### 10.5. Giới hạn băng thông bộ nhớ

Nhiều luồng có thể cùng đọc hoặc ghi RAM. Khi băng thông bộ nhớ đã bão hòa, thêm bộ xử lý không làm tăng tốc độ dữ liệu. Đây là một nút thắt khác với phần tuần tự thuần túy, nhưng nó cũng khiến speedup dừng tăng.

## 11. Liên hệ với work, span và đường găng

Amdahl dùng một tỷ lệ tuần tự s để mô tả chương trình. Một mô hình khác của phân tích song song là work-span.

- **Work \(W\):** tổng số thao tác cần thực hiện.
- **Span \(D\):** độ dài đường phụ thuộc dài nhất, tức số thao tác trên đường găng.
- **\(p\):** số bộ xử lý.

Một cận cơ bản cho thời gian chạy song song là:

\[
T_p\ge\max(W/p,D)
\]

Không thể chạy nhanh hơn W/p vì p bộ xử lý phải chia tổng công việc W. Cũng không thể chạy nhanh hơn D vì các thao tác trên đường găng phải tuân theo thứ tự phụ thuộc.

### 11.1. Phần tuần tự và span

Nếu có một đoạn công việc thực sự bắt buộc tuần tự với thời gian sT1, đường găng ít nhất có độ dài đó:

\[
D\ge sT_1
\]

Suy ra:

\[
T_p\ge sT_1
\]

và:

\[
S(p)\le1/s
\]

Đây là cách nhìn đường găng giải thích giới hạn Amdahl.

Tuy nhiên, span có thể lớn hơn phần tuần tự được ước lượng bằng một tỷ lệ duy nhất. Một đồ thị phụ thuộc có nhiều tầng tuần tự xen giữa các pha song song có thể bị giới hạn bởi đường găng dù không có một khối tuần tự lớn liên tục.

### 11.2. Parallelism

Parallelism của thuật toán thường được định nghĩa:

\[
\mathcal{P}=\frac WD
\]

Đây là mức song song tối đa theo tỷ lệ work trên span trong mô hình lý tưởng. Nếu p lớn hơn nhiều so với \(\mathcal{P}\), hệ thống không có đủ công việc độc lập để giữ tất cả bộ xử lý bận.

### 11.3. Amdahl và work-span bổ sung nhau

Amdahl hữu ích để đánh giá ảnh hưởng của phần tuần tự trên một workload cố định. Work-span mô tả chi tiết hơn cấu trúc phụ thuộc của thuật toán.

Khi thiết kế thuật toán, nên dùng cả hai:

- Dùng Amdahl để định lượng giới hạn từ phần tuần tự.
- Dùng span để tìm đường găng và các phụ thuộc phân tán.
- Dùng work để đánh giá tổng công việc và chi phí tài nguyên.

## 12. Cải thiện phần tuần tự

Nếu phần tuần tự là nút thắt, thêm bộ xử lý chỉ đem lại lợi ích giới hạn. Cần tìm cách giảm s hoặc thay đổi cấu trúc thuật toán.

### 12.1. Thay đổi thuật toán

Một phép tính tuần tự có thể có thuật toán khác với ít phụ thuộc hơn. Ví dụ:

- Prefix-sum tuần tự có thể chuyển sang scan song song.
- Tổng tuần tự có thể chuyển sang tree reduction.
- Một bước tìm kiếm tuần tự có thể dùng cấu trúc chỉ mục hoặc phân hoạch.
- Một thao tác cập nhật toàn cục có thể được thay bằng cập nhật cục bộ rồi hợp nhất.

### 12.2. Giảm vùng găng

Có thể giảm thời gian giữ khóa bằng cách:

- Dùng cấu trúc dữ liệu phân vùng.
- Gom cập nhật cục bộ rồi hợp nhất.
- Dùng bộ đếm hoặc bộ đệm riêng theo luồng.
- Giảm số lần truy cập trạng thái dùng chung.
- Thay một khóa toàn cục bằng khóa theo vùng nếu phù hợp.

Các kỹ thuật này có thể tăng bộ nhớ hoặc chi phí hợp nhất. Cần đánh giá tổng thời gian, không chỉ thời gian chờ khóa.

### 12.3. Song song hóa khâu chuẩn bị và I/O

Nếu dữ liệu đầu vào có thể chia thành các phần độc lập, có thể đọc hoặc giải mã nhiều phần đồng thời. Nếu đầu ra có thể phân vùng, các luồng có thể ghi riêng rồi hợp nhất.

Điều này có thể làm giảm phần tuần tự, nhưng phụ thuộc thiết bị, định dạng tệp, thứ tự kết quả và giới hạn băng thông.

### 12.4. Giảm lượng công việc cần làm

Một thuật toán tốt hơn có thể giảm tổng work W và cả phần tuần tự. Ví dụ, dùng chỉ mục để tránh quét dữ liệu không cần thiết hoặc loại bỏ các bước trung gian không cần thiết.

Amdahl không yêu cầu giữ nguyên thuật toán. Nó giúp thấy rằng nếu phần tuần tự còn lớn thì tối ưu phần song song đơn thuần không đủ.

## 13. Định luật Amdahl cho tối ưu một thành phần

Nguyên lý Amdahl cũng áp dụng khi tăng tốc một phần của chương trình bằng thuật toán hoặc phần cứng tốt hơn.

Giả sử một thành phần chiếm tỷ lệ f thời gian ban đầu và được tăng tốc r lần. Phần còn lại không đổi. Speedup tổng thể là:

\[
\boxed{
S=\frac{1}{(1-f)+f/r}
}
\]

Đây là cùng một cấu trúc toán học: phần không được cải thiện vẫn giữ nguyên thời gian, phần được cải thiện giảm theo hệ số r.

### 13.1. Ví dụ

Một bước chiếm 80% thời gian chương trình và được tối ưu nhanh hơn 4 lần:

\[
S=\frac{1}{0,2+0,8/4}
=\frac1{0,4}=2,5
\]

Dù thành phần đó nhanh hơn bốn lần, toàn chương trình chỉ nhanh hơn 2,5 lần.

### 13.2. Tối ưu phần nhỏ có giới hạn

Nếu chỉ 10% thời gian được tối ưu và phần đó nhanh vô hạn, speedup tổng thể tối đa là:

\[
S_{\max}=\frac1{0,9}\approx1,111
\]

Điều này nhấn mạnh tầm quan trọng của việc đo đúng thành phần chi phối trước khi tối ưu.

## 14. Phân biệt Amdahl và Gustafson

Amdahl xét kích thước bài toán cố định. Khi p tăng, ta chia cùng một lượng công việc cho nhiều bộ xử lý.

Trong nhiều ứng dụng khoa học, khi có thêm bộ xử lý, người dùng muốn giải bài toán lớn hơn trong thời gian tương tự. Đây là mô hình kích thước bài toán mở rộng, thường được phân tích bằng định luật Gustafson.

### 14.1. Dạng Gustafson

Gọi \(\alpha\) là tỷ lệ thời gian tuần tự quan sát trong lần chạy song song trên p bộ xử lý, với tổng thời gian chuẩn hóa bằng 1. Phần song song chiếm \(1-\alpha\).

Nếu giữ phần tuần tự và mở rộng phần song song tương ứng với p bộ xử lý, speedup theo mô hình Gustafson là:

\[
\boxed{
S_G(p)=\alpha+p(1-\alpha)
=p-\alpha(p-1)
}
\]

Ở đây \(\alpha\) được đo trong thời gian chạy song song của bài toán đã mở rộng; không nên tự động đồng nhất nó với s trong công thức Amdahl, vốn là tỷ lệ phần tuần tự trong thời gian chạy một bộ xử lý cho bài toán cố định.

### 14.2. Hai câu hỏi khác nhau

| Khía cạnh | Amdahl | Gustafson |
|---|---|---|
| Kích thước bài toán | Cố định | Tăng theo số bộ xử lý |
| Mục tiêu | Giảm thời gian cho cùng bài toán | Giải bài toán lớn hơn trong thời gian tương tự |
| Phần tuần tự | Tỷ lệ trong thời gian một bộ xử lý | Tỷ lệ tuần tự trong lần chạy song song |
| Công thức | \(1/(s+(1-s)/p)\) | \(p-\alpha(p-1)\) |

Hai định luật không mâu thuẫn; chúng mô hình hóa hai mục tiêu sử dụng song song khác nhau.

### 14.3. Khi nào dùng mỗi định luật?

Dùng Amdahl khi:

- Đầu vào và lượng công việc cần hoàn thành được giữ cố định.
- Muốn biết thêm lõi giúp giảm thời gian bao nhiêu.
- Cần xác định giới hạn do phần tuần tự.

Dùng Gustafson khi:

- Có thể tăng kích thước dữ liệu theo số bộ xử lý.
- Mục tiêu là giữ thời gian xử lý trong giới hạn và giải bài toán lớn hơn.
- Phần song song có thể mở rộng cùng tài nguyên.

## 15. Đo phần tuần tự trong chương trình thực tế

Không nên suy ra s chỉ từ mã nguồn. Cần kết hợp phân tích phụ thuộc và đo đạc.

### 15.1. Lập hồ sơ các pha

Chia chương trình thành các pha có ý nghĩa:

- Đọc và chuẩn bị dữ liệu.
- Khởi tạo cấu trúc.
- Tính toán chính.
- Đồng bộ.
- Hợp nhất kết quả.
- Ghi đầu ra.

Đo thời gian từng pha trên một bộ xử lý và trên nhiều bộ xử lý. Xác định pha nào có thể chia việc và pha nào bị giới hạn bởi phụ thuộc hoặc tài nguyên dùng chung.

### 15.2. Ước lượng s từ thời gian

Nếu mô hình phù hợp và đo được speedup S khi chạy p bộ xử lý, có thể giải công thức Amdahl theo s:

\[
S=\frac{1}{s+(1-s)/p}
\]

Suy ra:

\[
\boxed{
s=\frac{1/S-1/p}{1-1/p}
}
\]

với p>1.

Đây là ước lượng hiệu dụng theo mô hình, bao gồm các ảnh hưởng khiến tốc độ tăng thấp hơn lý tưởng nếu ta không tách overhead riêng. Vì vậy, không nên diễn giải s suy ra từ benchmark là phần phụ thuộc tuần tự thuần túy nếu truyền thông, đồng bộ và mất cân bằng tải chưa được đo riêng.

### 15.3. Thử nhiều số bộ xử lý

Đo với p=1, 2, 4, 8, ... giúp nhận biết:

- Speedup tăng gần tuyến tính ở vùng p nhỏ.
- Tốc độ tăng bắt đầu giảm.
- Hiệu suất suy giảm.
- Điểm bão hòa do phần tuần tự hoặc băng thông.
- Mức tăng p không còn đáng chi phí.

### 15.4. Kiểm soát điều kiện thử nghiệm

Khi benchmark, cần:

- Dùng cùng dữ liệu và cùng kết quả cần tính.
- Cố định phiên bản mã và cấu hình compiler.
- Ghi rõ số lõi vật lý và luồng logic.
- Chạy lặp lại và dùng thống kê phù hợp.
- Tránh tiến trình khác chiếm CPU hoặc bộ nhớ.
- Đo cả thời gian tổng và thời gian từng pha.
- Kiểm tra đầu ra để bảo đảm các phiên bản làm cùng công việc.

## 16. Những ngộ nhận thường gặp

1. **Cho rằng thêm p bộ xử lý luôn tạo speedup p.** Điều đó chỉ đúng trong mô hình lý tưởng khi s=0 và không có overhead.
2. **Coi s là tỷ lệ dòng mã tuần tự.** s là tỷ lệ thời gian của phần không thể song song hóa theo mô hình.
3. **Cho rằng phần tuần tự không thể thay đổi.** Thiết kế lại thuật toán có thể giảm phụ thuộc hoặc thay phép tính tuần tự bằng phép tính song song.
4. **Nghĩ giới hạn \(1/s\) đạt được với p hữu hạn.** Nếu s>0, đây là giới hạn khi p tiến tới vô hạn.
5. **Nhầm speedup với hiệu suất.** Speedup là \(T_1/T_p\); hiệu suất là speedup chia cho p.
6. **Bỏ qua đồng bộ và truyền thông.** Chúng làm thời gian thực tế lớn hơn mô hình lý tưởng.
7. **Gọi mọi I/O là tuần tự.** I/O có thể được phân vùng hoặc thực hiện đồng thời; cần xét thiết kế cụ thể.
8. **Dùng số bộ xử lý logic thay cho lõi thực mà không giải thích.** SMT và lõi vật lý có tài nguyên khác nhau.
9. **Suy ra s chỉ từ một lần đo.** Một phép đo có thể bị ảnh hưởng bởi nhiễu, cache, băng thông hoặc overhead.
10. **Không giữ cố định kích thước bài toán khi áp dụng Amdahl.** Nếu tăng đầu vào cùng p, câu hỏi có thể thuộc mô hình Gustafson.
11. **Bỏ qua mất cân bằng tải.** Thời gian pha song song bị chi phối bởi tác vụ hoàn thành muộn nhất.
12. **Tối ưu phần nhỏ nhất vì dễ sửa.** Speedup tổng thể bị giới hạn bởi phần thời gian chưa được cải thiện.
13. **Cho rằng work-span và Amdahl là cùng một mô hình.** Amdahl dùng tỷ lệ tuần tự; work-span mô tả tổng công việc và đường phụ thuộc dài nhất.
14. **Không kiểm tra tính đúng đắn khi song song hóa.** Race condition hoặc thứ tự kết hợp sai có thể làm kết quả không còn tương đương.

## 17. Bài tập tự kiểm tra

### Bài 1: Tính speedup cơ bản

Một chương trình có 20% phần tuần tự và chạy trên 4 bộ xử lý. Speedup lý tưởng là bao nhiêu?

**Đáp án:**

\[
S(4)=\frac1{0,2+0,8/4}
=\frac1{0,4}=2,5
\]

### Bài 2: Giới hạn Amdahl

Nếu phần tuần tự là 5%, speedup tối đa theo Amdahl là bao nhiêu?

**Đáp án:**

\[
S_{\max}=1/0,05=20
\]

### Bài 3: Hiệu suất

Với speedup 6 lần trên 8 bộ xử lý, hiệu suất là bao nhiêu?

**Đáp án:**

\[
E=6/8=0,75=75\%
\]

### Bài 4: Phần tuần tự từ giới hạn

Một ứng dụng không thể tăng tốc quá 25 lần theo giới hạn Amdahl. Phần tuần tự tối thiểu tương ứng là bao nhiêu?

**Đáp án:**

\[
s=1/25=0,04=4\%
\]

### Bài 5: Suy ra thời gian

Cho s=0,1 và p=16. Thời gian chuẩn hóa \(T_p\) là bao nhiêu?

**Đáp án:**

\[
T_{16}=0,1+0,9/16=0,15625
\]

### Bài 6: Tính speedup với 16 bộ xử lý

Dùng kết quả bài 5, speedup là bao nhiêu?

**Đáp án:**

\[
S(16)=1/0,15625=6,4
\]

### Bài 7: Tính số bộ xử lý

Phần tuần tự là 5%, muốn đạt speedup ít nhất 8 lần. Cần ít nhất bao nhiêu bộ xử lý theo mô hình lý tưởng?

**Đáp án:**

\[
p\ge\frac{0,95}{1/8-0,05}
=\frac{0,95}{0,075}
\approx12,67
\]

Cần ít nhất 13 bộ xử lý.

### Bài 8: Mục tiêu không khả thi

Nếu s=0,1, có thể đạt speedup 12 lần theo Amdahl không?

**Đáp án:**

Không. Giới hạn là \(1/0,1=10\), thấp hơn 12.

### Bài 9: Phần tuần tự tối đa

Có 16 bộ xử lý và muốn speedup ít nhất 8. Phần tuần tự tối đa là bao nhiêu?

**Đáp án:**

\[
s\le\frac{16/8-1}{16-1}
=\frac1{15}\approx6,67\%
\]

### Bài 10: Tăng tốc một thành phần

Một thành phần chiếm 60% thời gian được tối ưu nhanh hơn 3 lần. Speedup toàn chương trình là bao nhiêu?

**Đáp án:**

\[
S=\frac1{0,4+0,6/3}
=\frac1{0,6}\approx1,667
\]

### Bài 11: Phân biệt dòng mã và thời gian

Một chương trình có 30% số dòng mã tuần tự. Có thể kết luận s=0,3 không?

**Đáp án:**

Không. s được tính theo tỷ lệ thời gian của phần không thể song song hóa, không phải tỷ lệ dòng mã.

### Bài 12: Nguồn phần tuần tự

Nêu ba nguồn có thể tạo phần tuần tự trong chương trình song song.

**Đáp án:**

Ví dụ: phụ thuộc dữ liệu, vùng găng dùng khóa độc quyền, khởi tạo tuần tự, tổng hợp kết quả tuần tự hoặc một luồng I/O duy nhất.

### Bài 13: Tác động overhead

Nếu thời gian thực tế có thêm chi phí đồng bộ và truyền dữ liệu không âm, speedup thực tế thường so với Amdahl lý tưởng như thế nào?

**Đáp án:**

Thấp hơn hoặc bằng speedup lý tưởng trong cùng mô hình công việc, vì overhead làm tăng thời gian chạy song song.

### Bài 14: Work-span

Một thuật toán có work W=1.000 và span D=100. Với 20 bộ xử lý, cận dưới đơn giản cho thời gian là bao nhiêu?

**Đáp án:**

\[
T_p\ge\max(W/p,D)
=\max(1000/20,100)=100
\]

### Bài 15: Phân biệt Amdahl và Gustafson

Amdahl phù hợp với tình huống nào?

**Đáp án:**

Khi kích thước bài toán và tổng lượng công việc được giữ cố định, còn số bộ xử lý thay đổi. Nếu tăng kích thước bài toán theo số bộ xử lý, có thể xem xét Gustafson.

### Bài 16: Ước lượng s từ speedup

Một chương trình đạt speedup S=4 trên p=8 bộ xử lý. Ước lượng phần tuần tự hiệu dụng theo Amdahl là bao nhiêu?

**Đáp án:**

\[
s=\frac{1/S-1/p}{1-1/p}
=\frac{1/4-1/8}{7/8}
=\frac{1/8}{7/8}
=\frac17\approx14,29\%
\]

Đây là phần tuần tự hiệu dụng theo mô hình; nếu overhead chưa được tách riêng, nó có thể bao gồm cả các chi phí song song khác.

## 18. Kết luận về định luật Amdahl và phần công việc phải chạy tuần tự

Với một bài toán cố định, nếu tỷ lệ công việc không thể song song hóa là s và phần còn lại được chia đều cho p bộ xử lý, thời gian chuẩn hóa lý tưởng là:

\[
T_p=s+\frac{1-s}{p}
\]

và speedup là:

\[
S(p)=\frac1{s+(1-s)/p}
\]

Khi p tiến tới vô hạn, speedup tiến tới \(1/s\). Vì vậy, phần tuần tự đặt ra giới hạn cứng cho lợi ích của việc tăng số bộ xử lý. Hiệu suất \(E=S/p\) cũng giảm khi p tăng nếu s khác 0.

Trong chương trình thực tế, s có thể đến từ phụ thuộc dữ liệu, khởi tạo, vùng găng, tổng hợp kết quả, I/O hoặc thiết kế thuật toán. Truyền thông, đồng bộ, mất cân bằng tải và giới hạn băng thông làm thời gian lớn hơn mô hình lý tưởng. Phân tích work-span bổ sung góc nhìn về tổng công việc và đường găng; Gustafson mô tả tình huống tăng kích thước bài toán cùng số bộ xử lý.

Khi tối ưu, hãy đo tỷ lệ thời gian thực sự không thể song song hóa, xác định đường găng và tìm cách thay đổi thuật toán để giảm phần đó. Thêm bộ xử lý chỉ phát huy tác dụng khi vẫn còn đủ công việc độc lập và chi phí điều phối không lấn át lợi ích.
