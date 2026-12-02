# Quy mô bài toán thay đổi và góc nhìn của định luật Gustafson

## 1. Vì sao cần một góc nhìn khác về tốc độ song song?

Khi đánh giá một chương trình chạy trên nhiều bộ xử lý, ta thường hỏi: nếu giữ nguyên bài toán và tăng số lõi CPU, chương trình sẽ chạy nhanh hơn bao nhiêu? Đây là câu hỏi của **strong scaling** và là góc nhìn quen thuộc trong định luật Amdahl.

Nhưng nhiều công việc thực tế không giữ nguyên kích thước bài toán. Khi có thêm bộ xử lý, nhóm phát triển thường muốn giải quyết bài toán lớn hơn trong khoảng thời gian tương tự: mô phỏng nhiều hạt hơn, tăng độ phân giải lưới tính toán, xử lý nhiều mẫu dữ liệu hơn hoặc mô phỏng khoảng thời gian dài hơn.

**Định luật Gustafson (Gustafson's law)** mô tả góc nhìn này. Thay vì chỉ hỏi một bài toán cố định được giải nhanh hơn bao nhiêu, định luật xem xét lượng công việc có thể hoàn thành khi quy mô bài toán tăng cùng số bộ xử lý trong khi thời gian chạy vẫn được giữ ở mức chấp nhận được.

Trong môn **Computer Science System Foundations**, định luật Gustafson giúp kết nối khả năng song song của CPU, phân chia công việc, đồng bộ, giao tiếp và hiệu năng của hệ thống. Nó cũng nhắc rằng đánh giá máy tính song song cần gắn với loại bài toán mà hệ thống thực sự phải giải quyết.

## 2. Hai cách đặt câu hỏi về hiệu năng song song

Có hai tình huống thường gặp:

- **Giữ nguyên bài toán, tăng số bộ xử lý:** mục tiêu là hoàn thành cùng một lượng công việc trong thời gian ngắn hơn. Đây là strong scaling.
- **Tăng quy mô bài toán khi tăng số bộ xử lý:** mục tiêu là xử lý lượng công việc lớn hơn trong thời gian tương tự. Đây là góc nhìn của định luật Gustafson và có liên hệ với weak scaling.

Ví dụ, một chương trình mô phỏng chất lỏng có thể được dùng theo hai cách:

1. Giữ nguyên lưới 1 triệu ô. Khi tăng từ 4 lên 16 lõi, ta muốn mô phỏng hoàn thành nhanh hơn.
2. Khi tăng từ 4 lên 16 lõi, ta tăng lưới lên khoảng 4 triệu ô để mô phỏng chi tiết hơn, nhưng vẫn muốn thời gian chạy gần như cũ.

Trường hợp thứ nhất đo tốc độ xử lý một bài toán cố định. Trường hợp thứ hai đo khả năng mở rộng quy mô công việc. Hai cách đánh giá trả lời những câu hỏi khác nhau và đều hữu ích.

## 3. Mô hình của định luật Gustafson

Giả sử một chương trình chạy trên \(N\) bộ xử lý và hoàn thành trong tổng thời gian:

\[
T_N = T_s + T_p
\]

Trong đó:

- \(T_s\) là thời gian của phần công việc tuần tự, không thể chia cho nhiều bộ xử lý trong mô hình.
- \(T_p\) là thời gian thực tế của phần công việc song song khi chạy trên \(N\) bộ xử lý.
- \(T_N\) là tổng thời gian chạy song song.

Để ước lượng thời gian cần thiết nếu chỉ có một bộ xử lý thực hiện cùng lượng công việc đã được mở rộng, ta giữ nguyên phần tuần tự và giả sử phần song song cần thời gian gấp \(N\) lần:

\[
T_1(N) = T_s + N T_p
\]

Đây là mô hình lý tưởng: công việc song song được chia đều, có thể mở rộng tuyến tính và chưa tính chi phí giao tiếp, đồng bộ hay mất cân bằng tải.

**Speedup theo quy mô mở rộng** là tỷ số giữa thời gian tương đương trên một bộ xử lý và thời gian thực tế trên \(N\) bộ xử lý:

\[
S_G(N) = \frac{T_1(N)}{T_N}
       = \frac{T_s + N T_p}{T_s + T_p}
\]

Đặt \(\alpha\) là tỷ lệ thời gian tuần tự trong lần chạy song song:

\[
\alpha = \frac{T_s}{T_s + T_p}
\]

Khi đó:

\[
\boxed{S_G(N) = N - \alpha(N-1)}
\]

Đây là công thức thường được gọi là định luật Gustafson.

**Cần nhớ cách hiểu của \(\alpha\):** trong công thức này, \(\alpha\) là tỷ lệ thời gian tuần tự đo trên tổng thời gian chạy song song của bài toán đã mở rộng. Nó không nhất thiết bằng tỷ lệ tuần tự \(s\) được đo trên một bộ xử lý cho bài toán cố định trong định luật Amdahl.

## 4. Hiểu công thức qua một ví dụ số

Giả sử chương trình chạy trên 8 bộ xử lý và mất tổng cộng 5 giây:

- Phần tuần tự mất \(T_s = 0{,}5\) giây.
- Phần song song mất \(T_p = 4{,}5\) giây.
- Tổng thời gian \(T_8 = 5\) giây.

Tỷ lệ tuần tự là:

\[
\alpha = \frac{0{,}5}{0{,}5 + 4{,}5} = 0{,}1
\]

Theo mô hình lý tưởng, nếu một bộ xử lý phải làm toàn bộ phần công việc song song đã mở rộng, phần đó cần \(8 \times 4{,}5 = 36\) giây. Cộng phần tuần tự 0,5 giây, thời gian tương đương là 36,5 giây.

\[
S_G(8) = \frac{36{,}5}{5} = 7{,}3
\]

Dùng công thức trực tiếp:

\[
S_G(8) = 8 - 0{,}1(8-1) = 7{,}3
\]

Như vậy, trong mô hình Gustafson, 8 bộ xử lý có thể hoàn thành lượng công việc tương đương với 36,5 giây tính toán trên một bộ xử lý chỉ trong 5 giây. Speedup theo quy mô là 7,3 lần.

## 5. Tỷ lệ tuần tự ảnh hưởng thế nào?

Từ công thức:

\[
S_G(N) = N - \alpha(N-1)
\]

ta thấy speedup phụ thuộc vào cả số bộ xử lý \(N\) và tỷ lệ tuần tự \(\alpha\).

| Số bộ xử lý \(N\) | \(\alpha=0\) | \(\alpha=0{,}05\) | \(\alpha=0{,}10\) | \(\alpha=0{,}25\) |
|---:|---:|---:|---:|---:|
| 1 | 1,00 | 1,00 | 1,00 | 1,00 |
| 2 | 2,00 | 1,95 | 1,90 | 1,75 |
| 4 | 4,00 | 3,85 | 3,70 | 3,25 |
| 8 | 8,00 | 7,65 | 7,30 | 6,25 |
| 16 | 16,00 | 15,25 | 14,50 | 12,25 |

Khi \(\alpha=0\), toàn bộ công việc trong mô hình là song song và speedup lý tưởng bằng \(N\). Khi \(\alpha=1\), toàn bộ thời gian là tuần tự và speedup bằng 1, dù có thêm bộ xử lý.

Với \(\alpha\) cố định, mỗi bộ xử lý tăng thêm làm speedup tăng xấp xỉ \(1-\alpha\). Tỷ lệ tuần tự càng nhỏ, lợi ích biên của việc tăng số bộ xử lý càng lớn.

Tuy nhiên, bảng trên là dự báo theo mô hình lý tưởng. Trong hệ thống thật, \(\alpha\) hiệu dụng có thể thay đổi khi tăng số bộ xử lý hoặc quy mô bài toán.

## 6. Vì sao bài toán lớn hơn có thể tận dụng thêm bộ xử lý?

Nhiều bài toán khoa học và kỹ thuật có phần công việc có thể lặp lại trên các đơn vị dữ liệu độc lập hoặc tương đối độc lập.

Ví dụ, mô phỏng thời tiết trên lưới không gian:

- Mỗi ô lưới cần tính nhiệt độ, áp suất, độ ẩm hoặc vận tốc.
- Nhiều ô có thể được xử lý đồng thời trong một bước tính.
- Khi tăng số bộ xử lý, ta có thể chia lưới thành nhiều miền và tăng tổng số ô.
- Các miền chỉ cần trao đổi dữ liệu ở biên tại những thời điểm nhất định.

Nếu số ô tăng theo số bộ xử lý, phần tính toán có thể tăng mạnh trong khi thời gian xử lý mỗi bước vẫn tương tự, miễn là giao tiếp biên và đồng bộ không trở thành nút thắt.

Các ví dụ khác:

- Tăng số hạt trong mô phỏng vật lý.
- Tăng độ phân giải ảnh hoặc video.
- Xử lý nhiều bản ghi hơn trong một cửa sổ thời gian.
- Mô phỏng nhiều kịch bản hoặc nhiều mẫu Monte Carlo.
- Tăng kích thước lưới trong mô hình phần tử hữu hạn.

Định luật Gustafson phù hợp khi việc tăng quy mô tạo ra thêm công việc song song có ích và phần tuần tự không tăng quá nhanh.

## 7. So sánh với định luật Amdahl

Định luật Amdahl và Gustafson không phủ định nhau. Chúng đặt ra hai giả định khác nhau về cách bài toán thay đổi.

### 7.1. Định luật Amdahl: giữ nguyên kích thước bài toán

Gọi \(s\) là tỷ lệ phần công việc tuần tự của một bài toán cố định khi thực hiện trên một bộ xử lý. Phần còn lại \(1-s\) có thể được chia đều cho \(N\) bộ xử lý.

Speedup lý tưởng theo Amdahl là:

\[
S_A(N) = \frac{1}{s + \frac{1-s}{N}}
\]

Khi số bộ xử lý tiến tới vô hạn:

\[
\lim_{N\to\infty} S_A(N) = \frac{1}{s}
\]

Phần tuần tự tạo ra giới hạn tốc độ cho một bài toán cố định. Nếu 10% thời gian của bài toán là tuần tự thì speedup tối đa theo mô hình Amdahl là 10 lần.

### 7.2. Định luật Gustafson: mở rộng phần công việc song song

Gustafson dùng tỷ lệ \(\alpha\) đo trong lần chạy song song của bài toán đã mở rộng:

\[
S_G(N) = N - \alpha(N-1)
\]

Nếu \(\alpha\) nhỏ, speedup có thể gần \(N\), bởi phần công việc song song được tăng theo năng lực xử lý sẵn có.

| Khía cạnh | Amdahl | Gustafson |
|---|---|---|
| Quy mô bài toán | Cố định | Tăng khi có thêm bộ xử lý |
| Mục tiêu | Giải cùng bài toán nhanh hơn | Giải bài toán lớn hơn trong thời gian tương tự |
| Tỷ lệ tuần tự | \(s\), đo trên bài toán một bộ xử lý | \(\alpha\), tỷ lệ thời gian tuần tự trong lần chạy song song |
| Công thức | \(1/(s+(1-s)/N)\) | \(N-\alpha(N-1)\) |
| Câu hỏi | Phần tuần tự giới hạn tốc độ đến đâu? | Có thể mở rộng lượng công việc bao nhiêu? |

Không nên lấy cùng một giá trị số rồi mặc định \(s=\alpha\). Hai tỷ lệ được xác định từ hai cách đo và hai mô hình bài toán khác nhau.

## 8. Liên hệ với strong scaling và weak scaling

Hai phép đo thường dùng khi đánh giá hệ thống song song là:

**Strong scaling** giữ nguyên tổng kích thước bài toán và tăng số bộ xử lý. Ta đo thời gian hoàn thành giảm bao nhiêu. Mục tiêu lý tưởng là thời gian giảm gần tỷ lệ nghịch với số bộ xử lý.

**Weak scaling** tăng kích thước bài toán theo số bộ xử lý, thường giữ lượng công việc trên mỗi bộ xử lý gần như không đổi. Ta đo thời gian thực hiện có giữ ổn định khi toàn hệ thống xử lý nhiều dữ liệu hơn hay không.

Góc nhìn của Gustafson gần với tư duy mở rộng quy mô của weak scaling, nhưng hai khái niệm không hoàn toàn đồng nhất. Định luật Gustafson mô hình hóa speedup của một bài toán được mở rộng bằng cách tách phần tuần tự và phần song song; weak scaling là một cách thiết kế thí nghiệm, giữ tải trên mỗi bộ xử lý gần cố định.

| Phép đo | Tổng dữ liệu khi tăng \(N\) | Chỉ số quan tâm |
|---|---|---|
| Strong scaling | Giữ nguyên | Thời gian hoàn thành |
| Weak scaling | Tăng gần theo \(N\) | Thời gian khi tải mỗi bộ xử lý gần cố định |
| Gustafson | Tăng phần song song trong mô hình | Speedup của bài toán đã mở rộng |

## 9. Các giả định của định luật Gustafson

Công thức \(S_G(N)=N-\alpha(N-1)\) dựa trên một số giả định quan trọng:

1. Phần tuần tự có thể được xác định và không tăng đáng kể khi mở rộng bài toán.
2. Phần công việc song song tăng theo quy mô bài toán.
3. Phần song song được chia tương đối đều cho các bộ xử lý.
4. Chi phí giao tiếp và đồng bộ đủ nhỏ để không làm thay đổi đáng kể thời gian chạy.
5. Bộ nhớ và băng thông đủ đáp ứng dữ liệu tăng thêm.
6. Không có nút thắt tuần tự mới xuất hiện khi quy mô tăng.

Các giả định này giúp tạo mô hình dễ hiểu, nhưng không phải lúc nào cũng đúng. Một bài toán có thể song song về mặt thuật toán nhưng không mở rộng tốt trên phần cứng do chi phí di chuyển dữ liệu hoặc đồng bộ.

## 10. Vì sao hiệu năng thực tế thấp hơn dự đoán?

Khi tăng số bộ xử lý, thời gian chạy thực tế thường bao gồm nhiều chi phí ngoài phần tuần tự và phần tính toán song song lý tưởng:

\[
T_{\text{thực tế}} =
T_s + T_p + T_{\text{comm}} + T_{\text{sync}} +
T_{\text{imbalance}} + T_{\text{other}}
\]

Trong đó:

- \(T_{\text{comm}}\): thời gian trao đổi dữ liệu giữa các luồng, lõi hoặc nút mạng.
- \(T_{\text{sync}}\): thời gian chờ barrier, khóa, atomic operation hoặc cơ chế phối hợp.
- \(T_{\text{imbalance}}\): thời gian do các bộ xử lý nhận lượng công việc không đều.
- \(T_{\text{other}}\): chi phí lập lịch, tạo tác vụ, cấp phát bộ nhớ, I/O và các phần phụ khác.

Một số giới hạn thường gặp:

### 10.1. Giao tiếp tăng theo quy mô

Khi chia bài toán thành nhiều miền, các miền phải trao đổi dữ liệu. Với mô phỏng lưới, mỗi miền có thể cần gửi giá trị ở biên cho các miền lân cận. Nếu số miền tăng quá nhiều, tỷ lệ dữ liệu biên so với dữ liệu tính toán có thể tăng.

### 10.2. Đồng bộ và chờ đợi

Một bước tính có thể phải chờ mọi luồng hoàn thành trước khi chuyển sang bước tiếp theo. Một lõi chậm có thể khiến các lõi khác đứng chờ tại barrier. Khóa dùng chung cũng có thể trở thành điểm tranh chấp.

### 10.3. Mất cân bằng tải

Nếu một số phần dữ liệu cần nhiều phép tính hơn phần khác, chia đều số phần tử chưa chắc chia đều thời gian. Bộ xử lý hoàn thành sớm phải chờ phần còn lại.

### 10.4. Băng thông và độ trễ bộ nhớ

Nhiều lõi có thể cùng truy cập RAM, cache hoặc vùng dữ liệu dùng chung. Khi băng thông bộ nhớ đạt giới hạn, thêm lõi không làm tăng tốc độ đọc dữ liệu. Tranh chấp cache, false sharing và truy cập NUMA không phù hợp cũng có thể làm giảm hiệu năng.

### 10.5. I/O và phần tuần tự

Đọc dữ liệu, ghi kết quả, tạo checkpoint hoặc tổng hợp kết quả có thể chỉ được thực hiện bởi một phần nhỏ chương trình. Nếu dữ liệu tăng nhưng đường I/O không mở rộng tương ứng, phần này có thể trở thành nút thắt.

## 11. Ví dụ mô phỏng lưới khi tăng số bộ xử lý

Giả sử một mô phỏng chia miền không gian thành các ô. Mỗi bước thời gian gồm:

1. Đọc trạng thái hiện tại của các ô.
2. Tính trạng thái mới cho từng ô.
3. Trao đổi giá trị ở biên giữa các miền.
4. Đồng bộ trước khi bắt đầu bước tiếp theo.
5. Ghi checkpoint định kỳ.

Khi tăng số bộ xử lý từ 4 lên 16, nhóm phát triển có thể tăng số ô từ 4 triệu lên 16 triệu. Phần tính toán trên mỗi bộ xử lý gần như không đổi nếu mỗi bộ xử lý phụ trách số ô tương tự.

Tuy nhiên, số miền tăng làm số vùng biên và số lần trao đổi tăng. Nếu các miền phải giao tiếp nhiều hoặc có kích thước quá nhỏ, chi phí truyền dữ liệu có thể chiếm tỷ lệ lớn. Nếu bộ nhớ của mỗi nút không đủ chứa dữ liệu mới, bài toán cũng không thể mở rộng dù còn CPU.

Định luật Gustafson cho biết tiềm năng tăng quy mô trong mô hình lý tưởng; đo đạc thực tế cho biết hệ thống còn mở rộng được đến đâu.

## 12. Đo lường và sử dụng định luật Gustafson

Để dùng định luật Gustafson một cách có ý nghĩa, cần xác định rõ bài toán và cách đo:

1. Chọn một bài toán đại diện, xác định phần tuần tự và phần song song.
2. Chạy trên \(N\) bộ xử lý với quy mô bài toán phù hợp mục tiêu.
3. Đo tổng thời gian chạy và thời gian của phần tuần tự trong lần chạy song song.
4. Tính \(\alpha=T_s/T_N\).
5. Tính speedup Gustafson theo \(N-\alpha(N-1)\).
6. So sánh với thời gian thực tế và phân tích phần chênh lệch do giao tiếp, đồng bộ, I/O hoặc mất cân bằng tải.
7. Lặp lại với nhiều số bộ xử lý và quy mô dữ liệu để thấy giới hạn mở rộng.

Không nên chỉ đo một lần chạy ngắn. Cần dùng dữ liệu đại diện, loại bỏ hoặc ghi nhận ảnh hưởng của thời gian khởi tạo, warm-up, cache, JIT nếu có, và chạy đủ số lần để đánh giá biến động.

Các chỉ số nên theo dõi:

- Wall-clock time của toàn chương trình.
- Thời gian từng pha tuần tự và song song.
- CPU utilization và mức sử dụng từng lõi.
- Thời gian chờ đồng bộ và giao tiếp.
- Băng thông bộ nhớ, cache miss và truy cập NUMA nếu công cụ hỗ trợ.
- Throughput hoặc kích thước bài toán hoàn thành trong một khoảng thời gian.
- Bộ nhớ sử dụng và lượng dữ liệu trao đổi.

## 13. Một ví dụ tính nhanh

Giả sử một ứng dụng chạy trên 12 lõi. Trong lần chạy song song, phần tuần tự chiếm 8% tổng thời gian.

\[
N=12,\quad \alpha=0{,}08
\]

Speedup Gustafson dự đoán:

\[
S_G(12)=12-0{,}08(12-1)
\]

\[
S_G(12)=12-0{,}88=11{,}12
\]

Theo mô hình, 12 lõi có thể xử lý một bài toán đã mở rộng với speedup tương đương 11,12 lần so với thời gian một lõi cần cho chính lượng công việc đó.

Hiệu suất song song theo định nghĩa \(E=S/N\):

\[
E=\frac{11{,}12}{12}\approx 0{,}927
\]

Tức khoảng 92,7% trong mô hình này. Đây là hiệu suất lý tưởng hóa dựa trên tỷ lệ tuần tự đã đo; hiệu suất thực tế còn chịu ảnh hưởng của giao tiếp, đồng bộ và giới hạn phần cứng.

## 14. Khi nào góc nhìn Gustafson hữu ích?

Định luật Gustafson hữu ích khi mục tiêu của hệ thống là tăng chất lượng hoặc quy mô kết quả thay vì chỉ rút ngắn thời gian của một bài toán cố định.

Ví dụ:

- Trung tâm dự báo tăng độ phân giải không gian khi có thêm nút tính toán.
- Nhóm nghiên cứu tăng số hạt hoặc số bước mô phỏng.
- Hệ thống phân tích tăng số bản ghi được xử lý trong mỗi đợt.
- Công cụ dựng hình tăng độ phân giải hoặc số mẫu lấy sáng.
- Hệ thống huấn luyện tăng kích thước dữ liệu hoặc mô hình khi tài nguyên cho phép.

Góc nhìn này giúp giải thích vì sao hệ thống song song vẫn có giá trị lớn ngay cả khi speedup strong scaling của một bài toán cố định bị giới hạn bởi phần tuần tự.

## 15. Những hiểu lầm thường gặp

- **“Gustafson chứng minh thêm lõi luôn làm chương trình nhanh hơn.”** Định luật giả định quy mô bài toán được tăng và phần song song mở rộng tốt; nó không bảo đảm hiệu năng thực tế.
- **“Có thể bỏ qua phần tuần tự.”** Phần tuần tự vẫn làm giảm speedup theo công thức. Nếu nó tăng theo quy mô, lợi ích có thể giảm mạnh.
- **“Gustafson và Amdahl mâu thuẫn.”** Hai định luật mô tả hai cách đặt bài toán: cố định quy mô và mở rộng quy mô.
- **“Tỷ lệ tuần tự trong hai công thức là cùng một đại lượng.”** \(s\) của Amdahl và \(\alpha\) của Gustafson được đo theo hai mô hình khác nhau.
- **“Weak scaling chính là định luật Gustafson.”** Weak scaling là cách tổ chức phép đo; Gustafson là mô hình speedup cho bài toán được mở rộng.
- **“Speedup gần N nghĩa là hệ thống không có overhead.”** Một con số speedup có thể che giấu chi phí giao tiếp hoặc khác biệt về lượng công việc; cần đọc rõ cách thiết kế phép đo.

## 16. Ghi nhớ

- Định luật Gustafson đánh giá khả năng xử lý bài toán lớn hơn khi có thêm bộ xử lý trong khi thời gian chạy được giữ ở mức tương tự.
- Công thức là \(S_G(N)=N-\alpha(N-1)\), với \(\alpha\) là tỷ lệ thời gian tuần tự trong lần chạy song song của bài toán đã mở rộng.
- Mô hình giả định phần song song được chia đều và chi phí giao tiếp, đồng bộ, mất cân bằng tải chưa đáng kể.
- Định luật Amdahl xem xét bài toán cố định; Gustafson xem xét bài toán được mở rộng. Hai góc nhìn bổ sung cho nhau.
- Strong scaling giữ nguyên tổng dữ liệu; weak scaling tăng tổng dữ liệu theo số bộ xử lý và giữ tải trên mỗi bộ xử lý gần cố định.
- Hệ thống thực tế bị giới hạn bởi giao tiếp, đồng bộ, băng thông bộ nhớ, I/O, mất cân bằng tải và dung lượng bộ nhớ.
- Cần đo cả thời gian, quy mô dữ liệu và chi phí từng pha để đánh giá khả năng mở rộng song song có ý nghĩa.

