# Giải truy hồi

## Phương pháp thế và chứng minh cận trên bằng quy nạp

Phương pháp thế (substitution method) là cách giải một hệ thức truy hồi bằng cách **đoán dạng cận**, sau đó chứng minh dự đoán đó bằng quy nạp. Ta có thể dựa vào khai triển truy hồi, cây đệ quy, định lý đã biết hoặc trực giác về tốc độ tăng trưởng để đưa ra một giả thuyết như \(T(n)=O(n\log n)\). Phần quan trọng là chứng minh giả thuyết đúng với mọi kích thước đầu vào đủ lớn.

Một phép biến đổi đại số có vẻ hợp lý chưa phải là chứng minh. Khi dùng quy nạp, cần xác định trường hợp cơ sở, phát biểu giả thiết quy nạp đủ mạnh, thay giả thiết vào truy hồi và kiểm tra bất đẳng thức còn lại. Nhiều chứng minh thất bại vì chọn hằng số quá nhỏ, bỏ qua các kích thước cơ sở hoặc đoán cận đúng về bậc nhưng thiếu một lượng dự phòng để bước quy nạp khép kín.

Bài học thuộc chương **Giải truy hồi** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Giải thích phương pháp thế và vai trò của chứng minh quy nạp.
- Đoán một cận tiệm cận từ cách khai triển truy hồi.
- Chọn hằng số và ngưỡng \(n_0\) phù hợp để chứng minh cận trên.
- Dùng quy nạp mạnh khi truy hồi phụ thuộc vào nhiều kích thước nhỏ hơn.
- Xử lý các số hạng sàn, trần và các kích thước cơ sở.
- Nhận ra khi giả thiết quy nạp quá yếu và biết cách tăng cường nó.
- Chứng minh các cận O cho truy hồi tuyến tính, giảm một nửa và chia để trị.
- Phân biệt chứng minh cận trên O với chứng minh cận chặt Θ.

## 1. Phương pháp thế là gì?

Xét một thuật toán có thời gian chạy \(T(n)\) được mô tả bằng truy hồi. Ví dụ:

\[
T(n)=T(n-1)+n,\qquad T(1)=1
\]

Ta có thể khai triển:

\[
\begin{aligned}
T(n)
&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=\cdots\\
&=T(1)+2+3+\cdots+n
\end{aligned}
\]

Tổng các số nguyên từ 1 đến n có bậc Θ(n²), nên ta dự đoán:

\[
T(n)=\Theta(n^2)
\]

Kết quả khai triển gợi ý dạng nghiệm, nhưng để chứng minh cận trên O(n²), ta cần chỉ ra tồn tại hằng số c > 0 và ngưỡng \(n_0\) sao cho:

\[
T(n)\le c n^2
\]

với mọi n đủ lớn.

Phương pháp thế thực hiện hai công việc:

1. **Đoán:** đề xuất một cận có dạng phù hợp với truy hồi.
2. **Chứng minh:** dùng quy nạp để xác nhận cận đó đúng.

Tên “phương pháp thế” xuất phát từ việc thay giả thiết quy nạp về các giá trị nhỏ hơn vào vế phải của truy hồi. Nó không có nghĩa chỉ cần thế vài giá trị n để đoán quy luật.

### 1.1. Vì sao cần quy nạp?

Một truy hồi liên hệ \(T(n)\) với các giá trị như \(T(n-1)\), \(T(\lfloor n/2\rfloor)\) hoặc \(T(n/3)\). Nếu đã biết một bất đẳng thức đúng cho các kích thước nhỏ hơn, ta có thể dùng nó để chứng minh bất đẳng thức tại n.

Cấu trúc chứng minh thường là:

- Cơ sở: xác nhận cận đúng tại một hoặc nhiều kích thước nhỏ.
- Giả thiết quy nạp: giả sử cận đúng với các kích thước nhỏ hơn n.
- Bước quy nạp: dùng truy hồi và giả thiết để chứng minh cận đúng tại n.

Với truy hồi có thể gọi nhiều kích thước con khác nhau, quy nạp mạnh thường thuận tiện: giả sử mệnh đề đúng cho mọi kích thước từ cơ sở đến n - 1, thay vì chỉ giả sử đúng tại n - 1.

### 1.2. Cận trên O được phát biểu thế nào?

Muốn chứng minh:

\[
T(n)=O(f(n))
\]

ta cần tìm các hằng số c > 0 và \(n_0\) sao cho:

\[
T(n)\le c f(n)
\]

với mọi \(n\ge n_0\).

Hằng số c không cần là giá trị nhỏ nhất có thể. Ta chỉ cần chọn một hằng số đủ lớn để bất đẳng thức đúng từ một ngưỡng nào đó.

Điều này cho phép xử lý các trường hợp cơ sở riêng. Nếu một công thức chưa đúng tại n = 1 hoặc n = 2 nhưng đúng từ n = 10 trở đi, ta có thể chọn \(n_0=10\), miễn là các giá trị nhỏ hơn được xử lý đầy đủ khi áp dụng quy nạp.

### 1.3. Cận O, Ω và Θ

Phương pháp thế có thể được dùng để chứng minh cả cận trên và cận dưới:

- Cận trên: giả sử \(T(n)\le c f(n)\).
- Cận dưới: giả sử \(T(n)\ge c f(n)\) với c > 0.
- Cận chặt: chứng minh cả hai, từ đó kết luận \(T(n)=\Theta(f(n))\).

Bài học này tập trung vào chứng minh cận trên bằng quy nạp. Khi chỉ chứng minh được \(T(n)=O(f(n))\), chưa được kết luận \(T(n)=\Theta(f(n))\) nếu chưa có cận dưới tương ứng.

## 2. Khuôn chứng minh cận trên bằng quy nạp

Giả sử muốn chứng minh:

\[
T(n)\le c f(n)
\]

với mọi n đủ lớn.

Ta có thể triển khai theo các bước sau.

### Bước 1: Xác định miền n và trường hợp cơ sở

Đọc truy hồi để biết n là số nguyên dương, lũy thừa của một số, hay thuộc miền khác. Xác định giá trị của T tại những kích thước mà truy hồi dừng.

Nếu truy hồi có dạng \(T(n)=2T(n/2)+g(n)\), miền n có thể được đơn giản hóa bằng cách xét n là lũy thừa của 2. Nếu muốn kết quả cho mọi số nguyên, phải xử lý floor, ceil hoặc chứng minh một cận bao phù hợp.

### Bước 2: Đoán dạng f(n)

Dùng khai triển, cây đệ quy, tổng quen thuộc hoặc định lý đã học để đoán bậc tăng trưởng.

Ví dụ:

\[
T(n)=T(n-1)+\Theta(1)
\]

gợi ý f(n) = n.

\[
T(n)=T(n/2)+\Theta(1)
\]

gợi ý f(n) = log n.

\[
T(n)=2T(n/2)+\Theta(n)
\]

gợi ý f(n) = n log n.

### Bước 3: Phát biểu mệnh đề đủ mạnh

Viết rõ mệnh đề muốn chứng minh, chẳng hạn:

\[
P(n): T(n)\le c n\log_2 n
\]

Nếu bước quy nạp không khép kín, có thể cần thêm một số hạng dự phòng hoặc thay đổi dạng cận.

### Bước 4: Kiểm tra cơ sở

Thay các kích thước cơ sở vào mệnh đề. Nếu công thức có \(\log n\), cần chú ý \(\log 1=0\); cận dạng \(c n\log n\) không thể chặn một giá trị T(1) dương tại n = 1. Có thể chọn cơ sở n = 2, hoặc dùng dạng \(c n\log n+d n\).

### Bước 5: Giả sử mệnh đề đúng ở các kích thước nhỏ hơn

Với quy nạp mạnh, giả sử:

\[
T(k)\le c f(k)
\]

cho mọi k thuộc miền cơ sở đến n - 1.

Nếu truy hồi chỉ dùng \(T(n-1)\), giả thiết tại n - 1 có thể đủ. Nếu dùng nhiều kích thước con hoặc kích thước không giảm theo một đơn vị cố định, quy nạp mạnh thường tự nhiên hơn.

### Bước 6: Thay giả thiết vào truy hồi

Ví dụ, nếu:

\[
T(n)=2T(n/2)+n
\]

thì giả thiết quy nạp cho:

\[
T(n/2)\le c\frac n2\log_2(n/2)
\]

Thay vào:

\[
T(n)\le 2c\frac n2\log_2(n/2)+n
\]

### Bước 7: Chứng minh bất đẳng thức còn lại

Rút gọn vế phải và chọn c đủ lớn để nó không vượt quá cận đã đoán.

Nếu còn một số hạng dương không thể hấp thụ, hãy kiểm tra xem có thể chọn c lớn hơn, tăng ngưỡng cơ sở hoặc tăng cường giả thiết quy nạp hay không.

### Bước 8: Kết luận đúng phạm vi

Khi cơ sở và bước quy nạp đều đúng, kết luận cận đã chứng minh cho mọi n trong miền được xét. Nêu rõ nếu kết quả chỉ áp dụng cho lũy thừa của 2 hoặc cho n đủ lớn.

## 3. Ví dụ 1: Truy hồi giảm một đơn vị với chi phí tuyến tính

Xét:

\[
T(n)=T(n-1)+n,\qquad T(1)=1
\]

Ta đoán \(T(n)=O(n^2)\), vì tổng chi phí qua các mức là:

\[
2+3+\cdots+n=O(n^2)
\]

Ta sẽ chứng minh tồn tại c sao cho:

\[
T(n)\le c n^2
\]

với mọi n ≥ 1.

### 3.1. Cơ sở quy nạp

Tại n = 1:

\[
T(1)=1
\]

Ta cần:

\[
1\le c
\]

Chọn c ≥ 1 là đủ.

### 3.2. Giả thiết quy nạp

Giả sử với một n > 1:

\[
T(n-1)\le c(n-1)^2
\]

### 3.3. Bước quy nạp

Từ truy hồi:

\[
T(n)=T(n-1)+n
\]

Thay giả thiết quy nạp:

\[
\begin{aligned}
T(n)
&\le c(n-1)^2+n\\
&=c(n^2-2n+1)+n\\
&=cn^2-2cn+c+n
\end{aligned}
\]

Để chứng minh \(T(n)\le cn^2\), chỉ cần:

\[
-2cn+c+n\le0
\]

Hay:

\[
c(2n-1)\ge n
\]

Với n ≥ 1, chọn c ≥ 1 thì bất đẳng thức đúng. Do đó:

\[
T(n)\le cn^2
\]

### 3.4. Kết luận

Cơ sở và bước quy nạp đều đúng, nên:

\[
\boxed{T(n)=O(n^2)}
\]

Để kết luận Θ(n²), ta còn cần cận dưới. Từ truy hồi, T(n) chứa tổng các số hạng từ 2 đến n:

\[
T(n)=1+\sum_{i=2}^{n}i
\]

Tổng này là Θ(n²), do đó:

\[
T(n)=\Theta(n^2)
\]

Phần cận dưới là một lập luận bổ sung, không nằm trong chứng minh cận trên vừa thực hiện.

## 4. Ví dụ 2: Truy hồi giảm một nửa

Xét truy hồi:

\[
T(n)=T(\lfloor n/2\rfloor)+1,\quad n\ge2
\]

với:

\[
T(1)=1
\]

Ta đoán:

\[
T(n)=O(\log n)
\]

vì kích thước bài toán giảm gần một nửa sau mỗi lời gọi và mỗi mức chỉ thêm một đơn vị công việc.

Để tránh rắc rối về cơ số logarit, dùng \(\log_2 n\). Ta sẽ chứng minh tồn tại c ≥ 1 sao cho:

\[
T(n)\le c\log_2 n+1
\]

với mọi n ≥ 1.

### 4.1. Cơ sở

Tại n = 1:

\[
T(1)=1
\]

Vế phải là:

\[
c\log_2 1+1=1
\]

nên cơ sở đúng.

### 4.2. Giả thiết quy nạp

Giả sử bất đẳng thức đúng với mọi k < n, đặc biệt với \(k=\lfloor n/2\rfloor\):

\[
T(\lfloor n/2\rfloor)
\le
c\log_2\lfloor n/2\rfloor+1
\]

### 4.3. Bước quy nạp

Từ truy hồi:

\[
\begin{aligned}
T(n)
&=T(\lfloor n/2\rfloor)+1\\
&\le c\log_2\lfloor n/2\rfloor+2
\end{aligned}
\]

Vì:

\[
\lfloor n/2\rfloor\le n/2
\]

nên:

\[
\log_2\lfloor n/2\rfloor
\le\log_2(n/2)
=\log_2 n-1
\]

Suy ra:

\[
\begin{aligned}
T(n)
&\le c(\log_2 n-1)+2\\
&=c\log_2 n+(2-c)
\end{aligned}
\]

Để vế phải không vượt quá \(c\log_2 n+1\), chỉ cần \(2-c\le1\), tức c ≥ 1. Vì vậy chọn c = 1 là đủ:

\[
T(n)\le\log_2 n+1
\]

Bước quy nạp hoàn tất.

### 4.4. Kết luận

Ta có:

\[
T(n)\le\log_2 n+1
\]

nên:

\[
\boxed{T(n)=O(\log n)}
\]

Đường đệ quy cũng có Θ(log n) mức và mỗi mức có chi phí hằng số, nên cận dưới Ω(log n) đúng. Vì vậy nghiệm là Θ(log n).

## 5. Ví dụ 3: Chia đôi hai nhánh và chi phí tuyến tính

Xét truy hồi trên n là lũy thừa của 2:

\[
T(n)=2T(n/2)+n,\quad n\ge2
\]

với:

\[
T(1)=1
\]

Ta dự đoán:

\[
T(n)=O(n\log_2 n)
\]

Ta chứng minh tồn tại c sao cho:

\[
T(n)\le c n\log_2 n
\]

với mọi n ≥ 2 là lũy thừa của 2.

### 5.1. Cơ sở

Với n = 2:

\[
T(2)=2T(1)+2=4
\]

Ta cần:

\[
4\le2c\log_2 2=2c
\]

Vì vậy chọn c ≥ 2.

### 5.2. Giả thiết quy nạp

Giả sử với n/2:

\[
T(n/2)\le c\frac n2\log_2(n/2)
\]

### 5.3. Bước quy nạp

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\le2\left(c\frac n2\log_2(n/2)\right)+n\\
&=cn\log_2(n/2)+n\\
&=cn(\log_2 n-1)+n\\
&=cn\log_2 n-(c-1)n
\end{aligned}
\]

Vì c ≥ 2 nên \((c-1)n\ge0\). Do đó:

\[
T(n)\le cn\log_2 n
\]

Bước quy nạp hoàn tất.

### 5.4. Kết luận

\[
\boxed{T(n)=O(n\log n)}
\]

Để có cận chặt, có thể dùng cây đệ quy: mỗi mức có tổng chi phí Θ(n), và có Θ(log n) mức. Vì vậy T(n) = Ω(n log n), suy ra:

\[
T(n)=\Theta(n\log n)
\]

Ví dụ này cho thấy phương pháp thế có thể xác nhận một nghiệm đã được dự đoán từ cây đệ quy.

## 6. Khi giả thiết quy nạp quá yếu

Một trong những khó khăn thường gặp là cận dự đoán đúng về bậc nhưng dạng bất đẳng thức quá yếu để bước quy nạp khép kín.

Xét:

\[
T(n)=2T(n/2)+1
\]

với n là lũy thừa của 2 và \(T(1)=1\).

Ta đoán T(n) = O(n). Thử chứng minh trực tiếp:

\[
T(n)\le cn
\]

Giả sử:

\[
T(n/2)\le c(n/2)
\]

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\le2c(n/2)+1\\
&=cn+1
\end{aligned}
\]

Ta chỉ thu được \(T(n)\le cn+1\), chưa đủ để kết luận \(T(n)\le cn\).

Điều này không chứng minh dự đoán O(n) sai. Nó chỉ cho thấy giả thiết quy nạp hiện tại không đủ mạnh để hoàn tất bước chứng minh.

### 6.1. Tăng cường giả thiết

Thay vì đoán:

\[
T(n)\le cn
\]

ta chứng minh mệnh đề mạnh hơn:

\[
T(n)\le cn-1
\]

Chọn c = 2.

**Cơ sở:** tại n = 1:

\[
T(1)=1=2\cdot1-1
\]

**Giả thiết quy nạp:**

\[
T(n/2)\le2(n/2)-1=n-1
\]

**Bước quy nạp:**

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\le2(n-1)+1\\
&=2n-1
\end{aligned}
\]

Vậy:

\[
T(n)\le2n-1
\]

và do đó T(n) = O(n).

### 6.2. Ý nghĩa của số hạng dự phòng

Số hạng -1 tạo ra khoảng trống để hấp thụ chi phí +1 trong truy hồi. Đây là một kỹ thuật thường dùng: thay cận đơn giản bằng một cận mạnh hơn có thêm số hạng phụ, sao cho sau khi thay giả thiết quy nạp, bất đẳng thức đóng lại.

Một số dạng tăng cường thường gặp:

- \(T(n)\le cn-d\) thay cho \(T(n)\le cn\).
- \(T(n)\le cn\log n-dn\) thay cho \(T(n)\le cn\log n\).
- \(T(n)\le cn^p-dn^{p-1}\) để tạo khoảng dự phòng ở bậc thấp hơn.
- Dùng nhiều hằng số cho các loại trạng thái khác nhau.

Không phải lúc nào cũng cần thêm số hạng âm. Đôi khi chỉ cần tăng c, đổi ngưỡng \(n_0\), hoặc dùng quy nạp mạnh hơn.

## 7. Chọn hằng số c và ngưỡng n₀

Trong ký pháp O, ta được chọn cả hằng số c và ngưỡng \(n_0\). Hai tham số này có vai trò khác nhau:

- c điều chỉnh độ cao của hàm cận.
- \(n_0\) cho phép bỏ qua một số kích thước nhỏ khi phát biểu tiệm cận.

Giả sử sau khi thay giả thiết quy nạp, ta thu được:

\[
T(n)\le c f(n)-c h(n)+g(n)
\]

Để kết luận \(T(n)\le c f(n)\), chỉ cần chứng minh:

\[
c h(n)\ge g(n)
\]

Nếu h(n) tăng đủ nhanh so với g(n), ta có thể chọn c lớn để bất đẳng thức đúng.

Nếu bất đẳng thức chỉ đúng khi n đủ lớn, hãy chọn \(n_0\) sao cho nó đúng từ ngưỡng đó và kiểm tra các giá trị cơ sở cần thiết.

### 7.1. Không chọn c tùy tiện sau khi đã dùng giả thiết

Hằng số c phải được chọn sao cho đồng thời thỏa:

1. Các trường hợp cơ sở.
2. Bất đẳng thức ở bước quy nạp.
3. Những điều kiện phụ như c ≥ 1 hoặc c ≥ 2.

Một chứng minh có thể tìm được điều kiện c ≥ 3 ở bước quy nạp nhưng cơ sở lại cần c ≥ 5. Khi đó chọn c ≥ 5 là đủ.

### 7.2. Hằng số không phụ thuộc n

Trong chứng minh O, c là một hằng số cố định, không được thay đổi theo n. Nếu cần chọn c = n để bất đẳng thức đúng, ta chưa chứng minh được O(f(n)); hệ số đang tăng theo kích thước đầu vào.

Có thể chọn c phụ thuộc vào các tham số cố định của bài toán, nhưng không được phụ thuộc vào n nếu n là biến tiệm cận đang xét.

### 7.3. Dùng ngưỡng n₀ hợp lý

Nếu truy hồi chỉ được định nghĩa từ n ≥ 2, ta không cần ép công thức bước quy nạp áp dụng cho n = 1. Ta có thể:

- Xác định các giá trị cơ sở từ 1 đến 1.
- Bắt đầu bước quy nạp từ n = 2.
- Hoặc chọn một ngưỡng lớn hơn nếu bất đẳng thức phụ chỉ đúng từ ngưỡng đó.

Tuy nhiên, mọi kích thước nhỏ hơn ngưỡng phải được kiểm tra riêng nếu chúng nằm trong miền đầu vào.

## 8. Quy nạp mạnh cho truy hồi có nhiều kích thước con

Quy nạp đơn giản giả sử mệnh đề đúng tại n - 1 để chứng minh tại n. Quy nạp mạnh giả sử mệnh đề đúng với mọi kích thước nhỏ hơn n.

Cách này phù hợp với truy hồi như:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lfloor n/3\rfloor)+n
\]

Hai kích thước con khác nhau và có thể không bằng n - 1. Quy nạp mạnh cho phép thay trực tiếp cả hai giá trị bằng cận tương ứng.

Ta sẽ chứng minh một dạng cận có thêm số hạng tuyến tính:

\[
T(n)\le c n\log_2 n+d n
\]

Giả sử truy hồi áp dụng với n ≥ 6. Các giá trị T(0), T(1) là trường hợp cơ sở hữu hạn; các giá trị T(2),\ldots,T(5) được kiểm tra trực tiếp. Chọn d ≥ 6, rồi chọn c đủ lớn để mệnh đề đúng tại các kích thước từ 2 đến 5. Với mọi k thỏa \(2\le k<n\), giả thiết quy nạp mạnh là:

\[
T(k)\le c k\log_2 k+d k
\]

Áp dụng giả thiết quy nạp mạnh cho hai kích thước con:

\[
\begin{aligned}
T(n)
&\le c\lfloor n/2\rfloor\log_2\lfloor n/2\rfloor
  +d\lfloor n/2\rfloor\\
&\quad+c\lfloor n/3\rfloor\log_2\lfloor n/3\rfloor
  +d\lfloor n/3\rfloor+n
\end{aligned}
\]

Vì \(x\log_2 x\) tăng trên miền x ≥ 2 và \(\lfloor n/b\rfloor\le n/b\), ta có thể chặn từng số hạng bằng cách thay kích thước con bởi n/b. Đồng thời:

\[
\log_2(n/2)\le\log_2 n,\qquad
\log_2(n/3)\le\log_2 n
\]

Do đó:

\[
\begin{aligned}
T(n)
&\le c\left(\frac n2+\frac n3\right)\log_2 n
  +d\left(\frac n2+\frac n3\right)+n\\
&=\frac{5c}{6}n\log_2 n+\frac{5d}{6}n+n
\end{aligned}
\]

Vì d ≥ 6:

\[
\frac{5d}{6}n+n\le dn
\]

Mặt khác, \(\frac{5c}{6}n\log_2 n\le cn\log_2 n\). Do đó:

\[
T(n)\le cn\log_2 n+dn
\]

Mệnh đề được bảo toàn qua bước quy nạp. Suy ra T(n) = O(n log n), vì số hạng dn được hấp thụ vào O(n log n) khi n đủ lớn.

Ví dụ này cho thấy số hạng dự phòng tuyến tính vừa xử lý được các giá trị cơ sở, vừa hấp thụ chi phí ngoài lời gọi. Quy nạp mạnh cho phép thay cận cho cả hai kích thước con.

## 9. Xử lý floor, ceil và miền kích thước

Trong thuật toán, kích thước bài toán con thường là:

\[
\lfloor n/2\rfloor,\quad
\lceil n/2\rceil,\quad
\lfloor n/3\rfloor
\]

Không nên bỏ qua các phép làm tròn nếu chúng ảnh hưởng đến tính hợp lệ của bước quy nạp hoặc điều kiện cơ sở.

### 9.1. Dùng bất đẳng thức đơn giản

Một số quan hệ hữu ích với n dương:

\[
\lfloor n/b\rfloor\le n/b
\]

\[
\lceil n/b\rceil\le n/b+1
\]

với b là số nguyên dương.

Nếu f không giảm, có thể suy ra:

\[
f(\lfloor n/b\rfloor)\le f(n/b)
\]

khi biểu thức bên phải được xác định phù hợp. Với ceil, cần giữ thêm phần cộng 1 hoặc chọn ngưỡng để hấp thụ nó.

### 9.2. Dùng kích thước lũy thừa để đơn giản hóa

Với truy hồi chia đôi, đôi khi ta xét n = 2^k. Khi đó n/2 luôn là số nguyên và phép làm tròn biến mất.

Cách này hợp lệ để phân tích một dãy kích thước. Nhưng nếu bài toán yêu cầu cận cho mọi số nguyên n, cần bổ sung lập luận mở rộng từ lũy thừa của 2 sang các kích thước khác.

Một cách thường dùng là chọn lũy thừa 2 gần nhất lớn hơn n và chứng minh thời gian tại n được chặn bởi thời gian tại kích thước lũy thừa đó, nếu tính đơn điệu hoặc quan hệ bao đầu vào cho phép.

### 9.3. Kiểm tra miền của hàm logarit

Nếu dùng \(\log n\), phải xác định n đủ lớn và cơ số logarit. Các cơ số cố định lớn hơn 1 chỉ khác nhau bởi hệ số hằng số, nên không làm thay đổi lớp O hoặc Θ.

Nhưng trong phép chứng minh cụ thể, cơ số ảnh hưởng đến các hằng số. Chọn \(\log_2\) giúp một số phép biến đổi chia đôi trở nên trực tiếp.

## 10. Cách đoán cận trước khi chứng minh

Phương pháp thế cần một dự đoán ban đầu. Một số cách hữu ích:

### 10.1. Khai triển vài mức

Với:

\[
T(n)=T(n-1)+n
\]

khai triển tạo tổng 1 + 2 + ... + n, gợi ý n².

Với:

\[
T(n)=T(n/2)+1
\]

khai triển tạo khoảng log n số hạng hằng, gợi ý log n.

Khai triển chỉ giúp nhận ra cấu trúc; không nên dừng ở vài bước đầu.

### 10.2. Dùng cây đệ quy

Với:

\[
T(n)=2T(n/2)+n
\]

mỗi mức có tổng chi phí Θ(n), số mức Θ(log n), gợi ý n log n.

Cây đệ quy cung cấp trực giác về số hạng cần chứng minh. Phương pháp thế sau đó kiểm tra cận đã đoán.

### 10.3. So sánh với tổng quen thuộc

Một số tổng thường gặp:

\[
\sum_{i=1}^{n}1=\Theta(n)
\]

\[
\sum_{i=1}^{n}i=\Theta(n^2)
\]

\[
\sum_{i=1}^{n}i^p=\Theta(n^{p+1})
\quad\text{với }p>-1
\]

\[
\sum_{i=1}^{n}\frac1i=\Theta(\log n)
\]

Nếu khai triển truy hồi tạo ra một tổng quen thuộc, ta có thể đoán dạng cận rồi chứng minh bằng quy nạp hoặc bất đẳng thức tổng.

### 10.4. Kiểm tra bằng giá trị nhỏ

Tính T(1), T(2), T(4), T(8) hoặc một số kích thước nhỏ có thể giúp phát hiện dự đoán không hợp lý. Tuy nhiên, dữ liệu nhỏ không chứng minh một quan hệ tiệm cận.

Mục tiêu của bước này là phát hiện lỗi đoán, chẳng hạn nhầm n log n với n², chứ không thay thế chứng minh.

## 11. Chứng minh cận dưới và cận chặt bằng quy nạp

Dù trọng tâm là cận trên, phương pháp thế cũng có thể dùng để chứng minh cận dưới.

Muốn chứng minh:

\[
T(n)=\Omega(f(n))
\]

ta cần tìm c > 0 và \(n_0\) sao cho:

\[
T(n)\ge c f(n)
\]

với mọi n ≥ n₀.

Ví dụ, với:

\[
T(n)=T(n-1)+n,\quad T(1)=1
\]

ta có:

\[
T(n)\ge n
\]

và:

\[
T(n)=T(n-1)+n
\]

Lặp lại bất đẳng thức cho thấy T(n) chứa tổng các số từ một ngưỡng đến n. Có thể chứng minh trực tiếp:

\[
T(n)\ge\sum_{i=\lceil n/2\rceil}^{n}i
\]

Tổng có khoảng n/2 số hạng, mỗi số hạng ít nhất n/2, nên:

\[
T(n)\ge\frac n2\cdot\frac n2
=\frac{n^2}{4}
\]

với n đủ lớn. Do đó T(n) = Ω(n²). Kết hợp cận trên O(n²), ta có Θ(n²).

### 11.1. Vì sao cần hai chứng minh?

Một cận trên O(n²) chỉ nói thuật toán không tăng nhanh hơn một bội của n². Nó vẫn có thể là O(n log n), O(n) hoặc nhỏ hơn.

Cận dưới Ω(n²) mới cho biết chi phí ít nhất có bậc n². Khi cả hai cùng đúng, ta mới kết luận Θ(n²).

### 11.2. Cận dưới không nhất thiết dùng cùng giả thiết

Khi chứng minh cận trên, ta có thể cần một giả thiết quy nạp mạnh để hấp thụ các số hạng phụ. Khi chứng minh cận dưới, ta có thể dùng một bất đẳng thức đơn giản hơn hoặc một tập con số hạng trong tổng.

Không cần ép hai chứng minh có cùng cấu trúc. Mục tiêu là xác nhận mỗi phía độc lập.

## 12. Những lỗi thường gặp trong chứng minh quy nạp

1. **Chỉ đoán rồi khẳng định.** Một kết quả từ khai triển hoặc vài giá trị đầu chưa phải chứng minh.
2. **Quên trường hợp cơ sở.** Bước quy nạp không tự xác nhận các giá trị đầu tiên.
3. **Chọn c quá nhỏ.** Hằng số phải thỏa cả cơ sở và bước quy nạp.
4. **Cho c phụ thuộc n.** Hệ số trong định nghĩa O phải là hằng số cố định.
5. **Dùng giả thiết quy nạp không đủ mạnh.** Thử tăng cận bằng số hạng dự phòng hoặc dùng quy nạp mạnh.
6. **Không kiểm tra mọi kích thước con.** Truy hồi có thể dùng floor, ceil hoặc nhiều kích thước khác nhau.
7. **Bỏ qua chi phí ngoài lời gọi.** Số hạng g(n) phải được giữ trong phép biến đổi.
8. **Nhầm cận trên với cận chặt.** Chứng minh O(f(n)) chưa đủ để kết luận Θ(f(n)).
9. **Dùng phép log sai miền.** Logarit cần đối số dương và cơ số hợp lệ.
10. **Áp dụng tính đơn điệu khi chưa chứng minh.** Muốn thay f(floor n/2) bằng cận theo n/2, phải biết hàm cận có tính chất phù hợp.
11. **Bỏ qua các kích thước không thuộc lũy thừa của 2.** Nếu kết luận cho mọi n, phải xử lý floor, ceil hoặc mở rộng miền.
12. **Thay giả thiết nhưng không rút gọn đến bất đẳng thức cần chứng minh.** Bước quy nạp phải kết thúc bằng một điều kiện rõ ràng lên c và n.

## 13. Quy trình thực hành

Khi giải một truy hồi bằng phương pháp thế, có thể dùng mẫu sau:

**Mô hình**

- Ghi truy hồi và các điều kiện cơ sở.
- Xác định miền n và số lượng lời gọi con.
- Nêu rõ các hằng số ẩn trong chi phí nếu cần.

**Dự đoán**

- Khai triển một vài mức hoặc vẽ cây đệ quy.
- Nhận diện tổng hoặc số mức.
- Đề xuất f(n) cho cận O.

**Chứng minh**

- Phát biểu \(P(n):T(n)\le c f(n)\).
- Chọn c và ngưỡng \(n_0\).
- Kiểm tra các trường hợp cơ sở.
- Giả sử P đúng cho mọi kích thước nhỏ hơn n.
- Thay giả thiết vào truy hồi.
- Rút gọn và chứng minh bất đẳng thức còn lại.

**Kết luận**

- Nêu chính xác cận đã chứng minh.
- Nếu cần Θ, chứng minh thêm Ω.
- Ghi rõ miền kích thước và giả định về làm tròn hoặc phân phối đầu vào.

Mẫu trình bày ngắn:

\[
\begin{aligned}
T(n)&=\text{truy hồi}\\
&\le\text{thay giả thiết quy nạp}\\
&\le c f(n)
\end{aligned}
\]

Sau đó giải thích vì sao các bất đẳng thức hợp lệ và c được chọn thỏa mọi điều kiện.

## 14. Bài tập tự kiểm tra

### Bài 1: Truy hồi tuyến tính

Cho:

\[
T(n)=T(n-1)+1,\quad T(1)=1
\]

Dùng quy nạp để chứng minh \(T(n)=O(n)\).

**Đáp án:**

Đoán \(T(n)\le cn\).

Cơ sở n = 1 yêu cầu c ≥ 1.

Giả sử \(T(n-1)\le c(n-1)\). Khi đó:

\[
T(n)=T(n-1)+1
\le c(n-1)+1
=cn-c+1
\]

Nếu c ≥ 1 thì \(cn-c+1\le cn\). Vậy T(n) ≤ cn và T(n) = O(n).

### Bài 2: Truy hồi giảm một nửa

Cho:

\[
T(n)=T(\lfloor n/2\rfloor)+2,\quad T(1)=1
\]

Chứng minh \(T(n)=O(\log n)\).

**Đáp án:**

Đoán:

\[
T(n)\le c\log_2 n+d
\]

Chọn d = 1 để thỏa cơ sở n = 1. Giả sử cận đúng với mọi k < n. Khi đó:

\[
\begin{aligned}
T(n)
&\le c\log_2\lfloor n/2\rfloor+d+2\\
&\le c(\log_2 n-1)+d+2\\
&=c\log_2 n+d+(2-c)
\end{aligned}
\]

Chọn c ≥ 2 thì \(2-c\le0\), nên bước quy nạp đúng. Do đó T(n) = O(log n).

### Bài 3: Chia đôi hai nhánh

Với n là lũy thừa của 2, cho:

\[
T(n)=2T(n/2)+1,\quad T(1)=1
\]

Vì sao giả thiết \(T(n)\le cn\) không trực tiếp khép kín? Hãy tăng cường giả thiết.

**Đáp án:**

Thay giả thiết \(T(n/2)\le c n/2\) vào cho:

\[
T(n)\le cn+1
\]

không đủ để kết luận T(n) ≤ cn.

Dùng mệnh đề mạnh hơn:

\[
T(n)\le2n-1
\]

Cơ sở n = 1 đúng. Nếu \(T(n/2)\le n-1\), thì:

\[
T(n)=2T(n/2)+1
\le2(n-1)+1=2n-1
\]

Vậy T(n) ≤ 2n - 1, suy ra O(n).

### Bài 4: Tổng chi phí tuyến tính

Cho:

\[
T(n)=T(n-1)+n,\quad T(1)=1
\]

Chứng minh cận trên O(n²).

**Đáp án:**

Đặt \(P(n):T(n)\le cn^2\), chọn c ≥ 1.

Cơ sở n = 1 đúng. Giả sử \(T(n-1)\le c(n-1)^2\). Khi đó:

\[
\begin{aligned}
T(n)
&\le c(n-1)^2+n\\
&=cn^2-2cn+c+n\\
&\le cn^2
\end{aligned}
\]

vì \(c(2n-1)\ge n\) với c ≥ 1 và n ≥ 1. Suy ra T(n) = O(n²).

### Bài 5: Truy hồi có hai kích thước con

Cho:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lfloor n/3\rfloor)+n
\]

Giải thích vì sao nên dùng quy nạp mạnh khi chứng minh một cận theo n.

**Đáp án:**

Hai lời gọi con có kích thước khác nhau và đều nhỏ hơn n. Quy nạp mạnh giả sử cận đúng cho mọi k < n, nên có thể áp dụng đồng thời cho floor(n/2) và floor(n/3). Sau đó thay cả hai vào truy hồi và chọn c đủ lớn để hấp thụ số hạng n.

### Bài 6: Phân biệt O và Θ

Một chứng minh quy nạp cho thấy \(T(n)\le 10n\log n\). Có thể kết luận \(T(n)=\Theta(n\log n)\) không?

**Đáp án:**

Không. Chứng minh mới cho cận trên O(n log n). Cần thêm cận dưới Ω(n log n), chẳng hạn từ cây đệ quy hoặc một chứng minh quy nạp cận dưới, trước khi kết luận Θ(n log n).

### Bài 7: Cơ sở của cận logarit

Vì sao mệnh đề \(T(n)\le c n\log_2 n\) không phù hợp để làm cận dương tại n = 1 nếu T(1) > 0?

**Đáp án:**

Vì \(\log_2 1=0\), vế phải bằng 0 trong khi T(1) dương. Có thể bắt đầu chứng minh từ n = 2, hoặc dùng cận \(c n\log_2 n+d n\) với d đủ lớn để xử lý cơ sở.

### Bài 8: Chọn hằng số

Sau khi thay giả thiết quy nạp, một chứng minh yêu cầu c ≥ 2 ở bước quy nạp và c ≥ 5 ở trường hợp cơ sở. Nên chọn c thế nào?

**Đáp án:**

Chọn bất kỳ hằng số cố định c ≥ 5. Hằng số phải thỏa đồng thời mọi điều kiện, nên lấy điều kiện mạnh nhất.

### Bài 9: Cận dưới bổ sung

Với \(T(n)=T(n-1)+n\), hãy chỉ ra một cách chứng minh Ω(n²) bằng cách giữ lại một phần tổng.

**Đáp án:**

Khai triển cho thấy T(n) chứa tổng các số từ 1 đến n. Chỉ giữ các số hạng từ ceil(n/2) đến n. Có ít nhất khoảng n/2 số hạng, mỗi số hạng ít nhất n/2, nên tổng ít nhất một hằng số nhân n². Do đó T(n) = Ω(n²).

## 15. Kết luận về phương pháp thế

Phương pháp thế kết hợp một dự đoán về nghiệm của truy hồi với chứng minh quy nạp. Dự đoán có thể đến từ khai triển, cây đệ quy hoặc tổng quen thuộc; chứng minh phải chỉ rõ trường hợp cơ sở, hằng số, ngưỡng và cách giả thiết quy nạp dẫn đến bất đẳng thức cần thiết.

Nếu bước quy nạp không khép kín, điều đó không nhất thiết có nghĩa cận dự đoán sai. Có thể giả thiết đang quá yếu và cần thêm số hạng dự phòng, dùng quy nạp mạnh hoặc chọn một ngưỡng cơ sở phù hợp. Với truy hồi có nhiều kích thước con, quy nạp mạnh thường giúp áp dụng cận cho tất cả lời gọi nhỏ hơn.

Cuối cùng, hãy phát biểu đúng mức kết luận: chứng minh \(T(n)=O(f(n))\) chỉ xác nhận cận trên. Muốn khẳng định \(T(n)=\Theta(f(n))\), cần chứng minh thêm cận dưới cùng bậc. Việc tách rõ hai phía làm cho lời giải truy hồi chặt chẽ và có thể kiểm tra được.

