# Bộ đếm nhị phân và tổng số lần lật bit

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Phân tích khấu hao**. Bộ đếm nhị phân là ví dụ kinh điển cho thấy một thao tác riêng lẻ có thể tốn nhiều thời gian, nhưng một chuỗi dài thao tác vẫn có chi phí trung bình khấu hao trên mỗi thao tác là hằng số.

Khi tăng bộ đếm thêm một đơn vị, bit thấp nhất luôn đổi. Nếu bit đó đang là 1, phép nhớ phải tiếp tục lan sang bit kế tiếp. Trong trường hợp xấu nhất, một lần tăng có thể lật nhiều bit, đến Θ(log n) bit khi bộ đếm đang có dạng toàn bit 1. Tuy nhiên, các bit cao chỉ đổi sau những khoảng tăng ngày càng dài. Tổng số lần lật của n phép tăng chỉ nhỏ hơn 2n.

Bài học sẽ đếm chính xác số lần lật bit, chứng minh cận tuyến tính bằng phương pháp tổng hợp, rồi dùng phương pháp ghi công và hàm thế năng để giải thích vì sao chi phí khấu hao của mỗi lần tăng là hằng số.

## 1. Mô hình bộ đếm nhị phân

Bộ đếm nhị phân lưu một số nguyên không âm bằng các bit. Bit có chỉ số 0 là bit thấp nhất (least significant bit, LSB); bit có chỉ số lớn hơn biểu diễn các lũy thừa cao hơn của 2.

Ví dụ:

| Giá trị thập phân | Biểu diễn nhị phân |
|---:|---|
| 0 | 0000 |
| 1 | 0001 |
| 2 | 0010 |
| 3 | 0011 |
| 4 | 0100 |
| 5 | 0101 |
| 6 | 0110 |
| 7 | 0111 |
| 8 | 1000 |

Ta xét thao tác INCREMENT: tăng giá trị bộ đếm lên 1. Giả sử bộ đếm có đủ bit để biểu diễn mọi giá trị từ 0 đến n; không xảy ra tràn ngoài độ rộng được cấp.

Mã giả theo mô hình lật từng bit:

~~~text
INCREMENT(bits):
    i = 0

    while bits[i] == 1:
        bits[i] = 0
        i = i + 1

    bits[i] = 1
~~~

Các bit 1 liên tiếp từ thấp lên cao được đặt về 0; bit 0 đầu tiên được đặt thành 1. Đây chính là phép cộng 1 theo hệ nhị phân.

### 1.1. Chi phí được đo bằng gì?

Trong bài học, ta dùng mô hình bit-level: mỗi bit thay đổi từ 0 sang 1 hoặc từ 1 sang 0 được tính là một lần lật bit có chi phí 1.

Nếu bộ đếm hiện có t bit 1 liên tiếp ở cuối, phép tăng sẽ:

- Lật t bit 1 thành 0.
- Lật bit 0 kế tiếp thành 1.

Tổng số bit bị lật là:

\[
c=t+1
\]

Nếu giá trị hiện tại là \(2^k-1\), biểu diễn nhị phân có k bit thấp đều bằng 1. Phép tăng chuyển nó thành \(2^k\), nên lật k bit thấp về 0 và lật bit mới ở vị trí k thành 1. Chi phí là k+1.

### 1.2. Giả định về độ rộng bộ đếm

Để phân tích n phép tăng bắt đầu từ 0, cần cấp đủ bit để lưu giá trị n. Số bit cần thiết là:

\[
w=\lfloor\log_2 n\rfloor+1
\]

với n ≥ 1. Nếu dùng bộ đếm w bit cố định và tiếp tục tăng sau giá trị \(2^w-1\), bộ đếm sẽ tràn và quay về 0 theo số học modulo \(2^w\). Khi đó chuỗi trạng thái khác với mô hình bộ đếm không tràn đang xét.

### 1.3. Bit-level và word-RAM là hai mô hình khác nhau

Trên máy tính thông thường, phép tăng một số nguyên nằm gọn trong một từ máy có thể được thực hiện bằng một lệnh phần cứng và được xem là O(1) trong mô hình word-RAM.

Phân tích lật bit ở đây dùng mô hình chi tiết hơn: ta đếm số bit thực sự thay đổi trong biểu diễn nhị phân, hoặc số bước mà thuật toán mô phỏng phép nhớ. Mô hình này hữu ích để nghiên cứu một cấu trúc dữ liệu gồm nhiều ô hoặc nhiều bit, nơi một thao tác cập nhật có thể lan qua nhiều vị trí.

Không nên trộn hai mô hình mà không nêu giả định. Kết luận khấu hao O(1) dưới mô hình lật bit cho biết tổng số bit thay đổi là tuyến tính; nó không phủ nhận rằng một lần tăng riêng lẻ có thể lật nhiều bit.

## 2. Chi phí của một lần tăng riêng lẻ

Gọi t là số bit 1 liên tiếp ở vị trí thấp nhất của bộ đếm trước khi tăng. Bit ngay sau dãy đó phải bằng 0, nếu không bộ đếm sẽ có thêm một bit 1 liên tiếp.

Chi phí thực tế của thao tác là:

\[
c=t+1
\]

Các ví dụ:

| Giá trị trước | Nhị phân trước | Giá trị sau | Nhị phân sau | Số bit lật |
|---:|---|---:|---|---:|
| 0 | 0000 | 1 | 0001 | 1 |
| 1 | 0001 | 2 | 0010 | 2 |
| 2 | 0010 | 3 | 0011 | 1 |
| 3 | 0011 | 4 | 0100 | 3 |
| 4 | 0100 | 5 | 0101 | 1 |
| 5 | 0101 | 6 | 0110 | 2 |
| 6 | 0110 | 7 | 0111 | 1 |
| 7 | 0111 | 8 | 1000 | 4 |

Một lần tăng có thể chỉ lật 1 bit, 2 bit, 3 bit hoặc nhiều hơn.

### 2.1. Trường hợp tốt nhất

Nếu bit thấp nhất hiện tại là 0, phép tăng chỉ lật bit đó thành 1:

\[
c_{\mathrm{best}}=1=\Theta(1)
\]

Đây là tình huống xảy ra khi số bit 1 liên tiếp ở cuối bằng 0.

### 2.2. Trường hợp xấu nhất

Nếu bộ đếm hiện có k bit thấp đều bằng 1, thao tác tăng lật k bit đó về 0 và lật bit thứ k thành 1. Với bộ đếm biểu diễn giá trị không vượt quá n, k có thể là \(\lfloor\log_2 n\rfloor\).

Do đó:

\[
c_{\mathrm{worst}}(n)=\Theta(\log n)
\]

Một lần tăng từ 7 lên 8 trong ví dụ trên lật bốn bit. Với bộ đếm lớn hơn, một lần tăng từ \(2^k-1\) lên \(2^k\) lật k+1 bit.

### 2.3. Vì sao worst-case không mô tả cả chuỗi?

Các trạng thái có nhiều bit 1 liên tiếp ở cuối xuất hiện theo chu kỳ. Một bit ở vị trí cao chỉ đổi sau nhiều lần tăng hơn bit ở vị trí thấp.

Ví dụ:

- Bit 0 đổi ở mọi lần tăng.
- Bit 1 đổi sau mỗi 2 lần tăng.
- Bit 2 đổi sau mỗi 4 lần tăng.
- Bit 3 đổi sau mỗi 8 lần tăng.

Vì vậy, không thể lấy chi phí xấu nhất Θ(log n) của một lần tăng rồi nhân với n để kết luận tổng chi phí là Θ(n log n). Phải đếm tần suất lật của từng bit trên toàn chuỗi.

## 3. Đếm tổng số lần lật của từng bit

Xét n thao tác tăng liên tiếp, bắt đầu từ bộ đếm 0. Đánh số bit từ 0 ở vị trí thấp nhất.

Bit i đổi giá trị sau mỗi \(2^i\) lần tăng. Vì vậy, trong n lần tăng, số lần bit i bị lật là:

\[
F_i(n)=\left\lfloor\frac{n}{2^i}\right\rfloor
\]

Ví dụ với n = 13:

- Bit 0 lật 13 lần.
- Bit 1 lật \(\lfloor13/2\rfloor=6\) lần.
- Bit 2 lật \(\lfloor13/4\rfloor=3\) lần.
- Bit 3 lật \(\lfloor13/8\rfloor=1\) lần.
- Các bit cao hơn không lật.

Tổng số lần lật là:

\[
F(13)=13+6+3+1=23
\]

### 3.1. Công thức tổng quát

Cộng số lần lật của tất cả các bit:

\[
F(n)=\sum_{i=0}^{\lfloor\log_2 n\rfloor}
\left\lfloor\frac{n}{2^i}\right\rfloor
\]

Có thể viết tổng đến vô hạn vì các hạng tử khi \(2^i>n\) đều bằng 0:

\[
F(n)=\sum_{i=0}^{\infty}
\left\lfloor\frac{n}{2^i}\right\rfloor
\]

Bỏ dấu floor để lấy cận trên:

\[
\begin{aligned}
F(n)
&\leq\sum_{i=0}^{\infty}\frac{n}{2^i}\\
&=n\left(1+\frac12+\frac14+\frac18+\cdots\right)\\
&=2n
\end{aligned}
\]

Vì n ≥ 1, với các chỉ số i đủ lớn thì n/2^i vẫn dương nhưng phần nguyên bằng 0. Do đó, khi bỏ floor, tổng hình học có thêm các hạng tử dương không xuất hiện trong F(n), nên bất đẳng thức trên là nghiêm: F(n) < 2n.

Vì mỗi lần tăng luôn lật ít nhất bit 0 một lần, nên có ít nhất n lần lật:

\[
n\leq F(n)<2n
\]

Do đó:

\[
\boxed{F(n)=\Theta(n)}
\]

Tổng số lần lật của n phép tăng là tuyến tính, dù một phép tăng riêng lẻ có thể cần Θ(log n) lần lật.

### 3.2. Công thức chính xác qua số bit 1

Gọi \(s_2(n)\) là số bit 1 trong biểu diễn nhị phân của n, còn gọi là popcount(n).

Ta có đẳng thức:

\[
\boxed{F(n)=2n-s_2(n)}
\]

Chứng minh:

Viết n dưới dạng nhị phân:

\[
n=\sum_{j\geq0}b_j2^j
\]

trong đó \(b_j\) bằng 0 hoặc 1. Với i ≥ 1:

\[
\left\lfloor\frac{n}{2^i}\right\rfloor
=\sum_{j\geq i}b_j2^{j-i}
\]

Cộng theo i từ 1 đến vô hạn và đổi thứ tự tổng:

\[
\begin{aligned}
\sum_{i=1}^{\infty}
\left\lfloor\frac{n}{2^i}\right\rfloor
&=\sum_{j\geq1}b_j
\sum_{i=1}^{j}2^{j-i}\\
&=\sum_{j\geq1}b_j(2^j-1)\\
&=n-\sum_{j\geq0}b_j\\
&=n-s_2(n)
\end{aligned}
\]

Hạng tử i = 0 bằng n, nên:

\[
F(n)=n+(n-s_2(n))=2n-s_2(n)
\]

Vì \(1\leq s_2(n)\leq\lfloor\log_2 n\rfloor+1\) với n ≥ 1, công thức chính xác cũng cho thấy F(n) nằm giữa n và gần 2n.

### 3.3. Ví dụ với n = 13

Số 13 có biểu diễn nhị phân 1101, chứa ba bit 1:

\[
s_2(13)=3
\]

Vì vậy:

\[
F(13)=2\cdot13-3=23
\]

Kết quả khớp với phép cộng theo từng bit: 13 + 6 + 3 + 1 = 23.

### 3.4. Ví dụ với n là lũy thừa của hai

Nếu n = \(2^k\), biểu diễn nhị phân chỉ có một bit 1. Do đó:

\[
F(2^k)=2^{k+1}-1
\]

Với n = 8, tổng số lần lật trong tám phép tăng là:

\[
8+4+2+1=15
\]

Đây là một ví dụ gần đạt cận trên 2n, nhưng vẫn nhỏ hơn 2n.

## 4. Phương pháp tổng hợp (aggregate analysis)

Phương pháp tổng hợp tính trực tiếp tổng chi phí của một chuỗi n thao tác, rồi chia cho n để tìm chi phí khấu hao trung bình trên mỗi thao tác.

Gọi \(c_i\) là số bit bị lật trong lần tăng thứ i. Chi phí thực tế của chuỗi là:

\[
C_n=\sum_{i=1}^{n}c_i
\]

Từ phép đếm theo bit:

\[
C_n=F(n)<2n
\]

Do đó chi phí khấu hao trung bình trên mỗi lần tăng không vượt quá:

\[
\frac{C_n}{n}<2
\]

Suy ra:

\[
\hat c=O(1)
\]

Đây là một cận cho mọi chuỗi n phép tăng bắt đầu từ 0, không phụ thuộc chuỗi đó có chứa nhiều lần lật dài hay không.

### 4.1. Khấu hao không phải trung bình xác suất

Kết quả trên không giả định các lần tăng được chọn ngẫu nhiên. Bộ đếm thực hiện một chuỗi thao tác xác định: tăng 0 lên 1, 1 lên 2, và tiếp tục.

Phân tích xác suất thường tính kỳ vọng theo một phân bố ngẫu nhiên của đầu vào hoặc thao tác. Phân tích khấu hao giới hạn tổng chi phí của một chuỗi thao tác hợp lệ, kể cả khi chuỗi đó được chọn theo cách bất lợi.

Vì vậy, câu “mỗi lần tăng tốn O(1) khấu hao” không có nghĩa mọi lần tăng đều thực hiện O(1) bit lật. Nó có nghĩa tổng chi phí của mọi chuỗi n lần tăng được chặn bởi O(n).

### 4.2. Tại sao không nhân worst-case với n?

Một lần tăng xấu nhất có thể lật Θ(log n) bit. Nhưng để có một lần tăng lật k bit, bộ đếm phải đi qua một khoảng giá trị trước đó; các lần tăng lật nhiều bit không xảy ra liên tục với tần suất cao.

Tổng theo từng bit đã tính chính xác tần suất đó. Bit 0 lật n lần, bit 1 lật khoảng n/2 lần, bit 2 lật khoảng n/4 lần, và cứ tiếp tục. Tổng là cấp số nhân giảm:

\[
n+\frac n2+\frac n4+\cdots<2n
\]

Đây là lý do tổng chi phí tuyến tính chứ không phải n log n.

## 5. Phương pháp ghi công (accounting method)

Phương pháp ghi công gán cho mỗi thao tác một khoản phí khấu hao. Một phần phí trả chi phí thực tế hiện tại; phần còn lại được giữ dưới dạng tín dụng để trả cho những thao tác tốn kém trong tương lai.

Với bộ đếm nhị phân, ta thu 2 đơn vị tín dụng cho mỗi lần tăng.

Quy tắc:

1. Một đơn vị trả cho việc lật bit 0 đầu tiên từ 0 thành 1.
2. Một đơn vị còn lại được đặt làm tín dụng trên bit vừa chuyển thành 1.
3. Khi một bit 1 chuyển về 0 trong một lần tăng sau này, dùng tín dụng đã lưu trên bit đó để trả chi phí lật.

Mỗi bit đang bằng 1 có đúng một đơn vị tín dụng được gắn với nó. Khi bit đó đổi từ 1 về 0, tín dụng được sử dụng và bit không còn giữ tín dụng.

### 5.1. Vì sao 2 đơn vị là đủ?

Mỗi lần tăng luôn có đúng một bit 0 được chuyển thành 1: bit 0 đầu tiên trong chuỗi bit từ thấp lên cao mà phép nhớ gặp được.

Phần lật các bit 1 thấp hơn thành 0 được trả bằng tín dụng đã lưu trên chính các bit đó từ lần chúng được chuyển thành 1 trước đây.

Do đó, khoản phí 2 cho thao tác hiện tại đủ để:

- Trả một lần lật 0 thành 1.
- Lưu một tín dụng cho bit mới thành 1.

Không cần khoản phí mới để trả các bit 1 bị xóa trong cùng thao tác, vì mỗi bit ấy đã có tín dụng từ trước.

Vì mỗi thao tác được thu 2 đơn vị, tổng phí khấu hao của n thao tác là:

\[
\widehat C_n=2n
\]

Tổng chi phí thực tế không vượt tổng phí đã thu, nên:

\[
C_n\leq2n
\]

### 5.2. Minh họa trên tám lần tăng

Bắt đầu từ 0000 và thực hiện tám lần tăng. Mỗi lần thu 2 tín dụng.

| Lần tăng | Trước | Sau | Bit lật | Tín dụng lưu mới |
|---:|---|---|---:|---|
| 1 | 0000 | 0001 | 1 | 1 trên bit 0 |
| 2 | 0001 | 0010 | 2 | 1 trên bit 1; dùng tín dụng bit 0 |
| 3 | 0010 | 0011 | 1 | 1 trên bit 0 |
| 4 | 0011 | 0100 | 3 | 1 trên bit 2; dùng tín dụng bit 0 và 1 |
| 5 | 0100 | 0101 | 1 | 1 trên bit 0 |
| 6 | 0101 | 0110 | 2 | 1 trên bit 1; dùng tín dụng bit 0 |
| 7 | 0110 | 0111 | 1 | 1 trên bit 0 |
| 8 | 0111 | 1000 | 4 | 1 trên bit 3; dùng tín dụng bit 0, 1 và 2 |

Tổng số lần lật là 15. Tổng phí thu là 16. Sau lần tăng thứ tám, bộ đếm 1000 có một bit 1 và còn một tín dụng được lưu trên bit 3.

Một đơn vị chênh lệch chính là tín dụng còn lại. Nó sẽ được dùng khi bit 3 chuyển về 0 trong một lần tăng sau này.

### 5.3. Điều kiện để phương pháp ghi công hợp lệ

Tổng tín dụng đang lưu phải luôn không âm. Không được “vay” tín dụng từ tương lai để trả một thao tác hiện tại.

Trong ví dụ này, mỗi bit 1 luôn có tín dụng riêng, nên khi cần lật bit 1 về 0, ta biết chắc tín dụng đã được tạo từ lần bit đó chuyển thành 1 trước đó.

## 6. Phương pháp thế năng (potential method)

Phương pháp thế năng mô hình hóa tín dụng tích lũy bằng một hàm số trên trạng thái cấu trúc dữ liệu.

Gọi:

- \(D_i\) là trạng thái bộ đếm sau i lần tăng.
- \(c_i\) là chi phí thực tế của lần tăng thứ i.
- \(\Phi(D_i)\) là thế năng của trạng thái sau lần tăng thứ i.

Chi phí khấu hao của thao tác i được định nghĩa:

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

Nếu thế năng tăng, thao tác hiện tại bị tính thêm chi phí khấu hao để tích lũy tín dụng. Nếu thế năng giảm, thao tác có thể có chi phí thực tế cao nhưng được bù bởi tín dụng đã tích lũy trước đó.

### 6.1. Chọn hàm thế năng cho bộ đếm

Chọn thế năng bằng số bit 1 hiện tại:

\[
\Phi(D)=\text{popcount}(D)
\]

Hàm này luôn không âm:

\[
\Phi(D)\geq0
\]

Ban đầu bộ đếm bằng 0 nên:

\[
\Phi(D_0)=0
\]

Giả sử trước một lần tăng có t bit 1 liên tiếp ở cuối. Thao tác lật t bit đó từ 1 thành 0 và lật bit kế tiếp từ 0 thành 1.

Chi phí thực tế:

\[
c_i=t+1
\]

Số bit 1 thay đổi:

- Mất t bit 1 ở phần đuôi.
- Có thêm một bit 1 ở vị trí cao hơn.

Vì vậy:

\[
\Phi(D_i)-\Phi(D_{i-1})=1-t
\]

Thay vào công thức khấu hao:

\[
\begin{aligned}
\hat c_i
&=(t+1)+(1-t)\\
&=2
\end{aligned}
\]

Như vậy, mỗi lần tăng có chi phí khấu hao chính xác bằng 2 theo hàm thế năng này.

### 6.2. Cộng chi phí khấu hao trên cả chuỗi

Cộng từ lần 1 đến lần n:

\[
\sum_{i=1}^{n}\hat c_i
=
\sum_{i=1}^{n}c_i+
\Phi(D_n)-\Phi(D_0)
\]

Do mỗi \(\hat c_i=2\), ta có:

\[
2n=C_n+\Phi(D_n)
\]

Vì \(\Phi(D_0)=0\). Suy ra:

\[
C_n=2n-\Phi(D_n)
\]

Mà thế năng cuối chính là số bit 1 của n:

\[
\Phi(D_n)=s_2(n)
\]

Do đó:

\[
C_n=2n-s_2(n)
\]

Ta thu lại đúng công thức tổng số lần lật đã chứng minh bằng phương pháp đếm theo bit.

### 6.3. Vì sao cần thế năng không âm?

Từ tổng quát:

\[
C_n=\sum_{i=1}^{n}\hat c_i+\Phi(D_0)-\Phi(D_n)
\]

Nếu \(\Phi(D_0)=0\) và \(\Phi(D_n)\geq0\), thì:

\[
C_n\leq\sum_{i=1}^{n}\hat c_i
\]

Vì vậy, tổng chi phí thực tế không vượt tổng chi phí khấu hao.

Nếu hàm thế năng có thể âm không giới hạn, kết luận này không còn tự động đúng. Khi chọn hàm thế năng, cần kiểm tra giá trị ban đầu và bảo đảm thế năng luôn có cận dưới phù hợp.

### 6.4. So sánh ba phương pháp

| Phương pháp | Cách lập luận | Kết quả cho bộ đếm |
|---|---|---|
| Tổng hợp | Đếm tổng số lần từng bit lật | \(C_n<2n\) |
| Ghi công | Thu 2 tín dụng mỗi lần tăng, lưu tín dụng trên bit 1 | \(C_n\leq2n\) |
| Thế năng | Chọn \(\Phi=\) số bit 1, tính chi phí khấu hao | \(\hat c_i=2\) |

Ba phương pháp mô tả cùng một cơ chế bằng ba góc nhìn. Tổng hợp đếm trực tiếp; ghi công theo dõi tín dụng cụ thể; thế năng mã hóa tín dụng thành một hàm trên trạng thái.

## 7. Cận thời gian và bộ nhớ của bộ đếm

Trong mô hình lật bit:

- Một lần tăng riêng lẻ có chi phí xấu nhất O(log n).
- n lần tăng liên tiếp có tổng chi phí Θ(n).
- Chi phí khấu hao trên mỗi lần tăng là O(1).
- Bộ đếm cần O(log n) bit để lưu giá trị đến n.

Cần phân biệt tổng số lần lật với số bit được cấp phát. Số bit lưu trữ tăng theo log n, nhưng mỗi bit được lật với tần suất khác nhau. Bit thấp được lật thường xuyên; bit cao được lật ít hơn.

### 7.1. Nếu chỉ cần giá trị hiện tại

Bộ đếm lưu một số nguyên từ 0 đến n. Số bit cần thiết là:

\[
\lfloor\log_2 n\rfloor+1
\]

Vì vậy, bộ nhớ biểu diễn là O(log n) bit. Nếu máy dùng một từ máy cố định đủ chứa n, thao tác tăng có thể được xem là O(1) trong mô hình word-RAM; kết quả khấu hao bit-level đang xét mô tả chi tiết số bit thay đổi.

### 7.2. Nếu ghi lại mọi trạng thái

Nếu chương trình lưu toàn bộ n+1 giá trị bộ đếm trong một mảng, bộ nhớ sẽ lớn hơn nhiều so với chỉ giữ trạng thái hiện tại. Nếu mỗi giá trị được lưu bằng số bit vừa đủ, tổng số bit lưu có thể là:

\[
\sum_{i=0}^{n}\Theta(\log(i+1))
=\Theta(n\log n)
\]

Đây là chi phí lưu lịch sử, không phải bộ nhớ cần thiết của bộ đếm đang hoạt động. Khi phân tích không gian, phải nói rõ có lưu các trạng thái cũ hay không.

### 7.3. Nếu có thao tác đặt lại

Kết quả O(1) khấu hao được chứng minh cho chuỗi chỉ gồm thao tác tăng bắt đầu từ 0. Nếu chương trình xen kẽ đặt lại về 0, gán giá trị tùy ý hoặc thay đổi bit trực tiếp, phải phân tích chuỗi thao tác mới.

Một thao tác đặt lại có thể làm nhiều bit đổi cùng lúc. Nếu thao tác đó được tính là một phép toán, chi phí thực tế của nó có thể là Θ(log n). Không được tự động áp dụng cận của chuỗi chỉ tăng cho một API có thêm các thao tác khác.

## 8. Mở rộng: bộ đếm nhiều chữ số và cấu trúc tương tự

Lập luận tần suất bit là ví dụ của một mẫu chung: các vị trí thấp thay đổi thường xuyên, các vị trí cao thay đổi ít hơn theo cấp số nhân.

Một bộ đếm cơ số b có các chữ số từ 0 đến b−1. Khi tăng 1:

- Chữ số thấp nhất luôn tăng.
- Nếu chữ số đó đạt b−1, nó trở về 0 và nhớ sang chữ số kế tiếp.
- Quá trình tiếp tục cho đến chữ số chưa đạt giá trị tối đa.

Nếu đếm số lần thay đổi chữ số theo cùng mô hình, chữ số ở vị trí i thay đổi theo chu kỳ b^i. Trong n lần tăng, số lần thay đổi của vị trí i bị chặn bởi:

\[
\left\lfloor\frac{n}{b^i}\right\rfloor
\]

Tổng số lần thay đổi:

\[
\sum_{i\geq0}\left\lfloor\frac{n}{b^i}\right\rfloor
\leq n\sum_{i\geq0}\frac1{b^i}
=\frac{b}{b-1}n
\]

Với b là hằng số lớn hơn 1, tổng là O(n). Vì mỗi lần tăng thay đổi ít nhất một chữ số, tổng cũng là Ω(n), nên là Θ(n).

### 8.1. Ý nghĩa của chu kỳ giảm dần

Một vị trí cao không đổi trong mọi thao tác. Nó chỉ đổi sau khi các vị trí thấp hơn quay đủ một chu kỳ.

Với cơ số 2, bit i đổi mỗi \(2^i\) lần tăng. Với cơ số b, chữ số i đổi mỗi \(b^i\) lần tăng. Tổng các tần suất là một cấp số nhân hội tụ khi b > 1.

Đây là nguồn gốc của cận khấu hao hằng số.

## 9. Những lỗi thường gặp

**Lấy chi phí xấu nhất của một thao tác nhân với số thao tác.** Một lần tăng có thể lật log n bit, nhưng những lần tăng như vậy thưa dần. Cần cộng chi phí thực tế của cả chuỗi.

**Nói mỗi lần tăng luôn lật O(1) bit.** Điều này sai trong worst case. Phát biểu đúng là mỗi lần tăng có chi phí khấu hao O(1) trên chuỗi chỉ tăng.

**Nhầm khấu hao với kỳ vọng xác suất.** Chứng minh tổng hợp không cần giả định vị trí bit hay thao tác được chọn ngẫu nhiên.

**Quên bit 0 lật ở mọi lần tăng.** Bit thấp nhất đóng góp đúng n lần lật trong n lần tăng.

**Đếm bit i đổi mỗi \(2^{i+1}\) lần.** Bit i đổi mỗi \(2^i\) lần tăng theo mô hình bắt đầu từ 0; bit 0 đổi mỗi lần.

**Bỏ qua các bit mới được mở rộng.** Khi tăng từ \(2^k-1\) lên \(2^k\), bit k mới được dùng và cũng bị lật từ 0 thành 1.

**Dùng công thức tổng cho chuỗi bắt đầu ở một giá trị tùy ý mà không điều chỉnh.** Công thức \(F(n)=2n-s_2(n)\) giả định bắt đầu từ 0 và thực hiện n lần tăng liên tiếp.

**Dùng thế năng không có cận dưới.** Muốn suy ra tổng chi phí thực tế bị chặn bởi tổng chi phí khấu hao, thế năng cuối phải không thấp hơn một cận đã biết.

**Nhầm số bit lưu với số lần lật.** Bộ đếm chỉ cần O(log n) bit để lưu giá trị n, nhưng tổng số lần lật trong n lần tăng là Θ(n).

**Bỏ qua tràn số.** Phân tích giả định có đủ bit. Bộ đếm độ rộng cố định sẽ quay vòng khi vượt giá trị lớn nhất.

**Đánh đồng mô hình bit-level với lệnh tăng số nguyên.** Một lệnh máy có thể được xem là O(1) nếu số nguyên nằm trong một từ máy. Phân tích lật bit mô tả chi phí chi tiết của biểu diễn và cập nhật.

## 10. Quy trình phân tích một cấu trúc dữ liệu bằng khấu hao

Khi một thao tác có chi phí thay đổi theo trạng thái, hãy phân tích theo trình tự:

1. **Xác định chuỗi thao tác hợp lệ:** chỉ tăng hay còn đặt lại, xóa hoặc cập nhật tùy ý?
2. **Chọn mô hình chi phí:** đếm bit lật, phép ghi, phép so sánh, cấp phát hay thao tác từ máy?
3. **Tìm trạng thái gây worst case:** với bộ đếm, đó là trạng thái có nhiều bit 1 ở cuối.
4. **Tìm chu kỳ thay đổi:** xác định mỗi vị trí hoặc thành phần thay đổi sau bao nhiêu thao tác.
5. **Đếm tổng theo thành phần:** cộng số lần bit 0, bit 1, bit 2... thay đổi.
6. **Dùng tổng hình học hoặc công thức chính xác:** suy ra cận tổng.
7. **Tính chi phí khấu hao:** chia tổng cận cho số thao tác.
8. **Nếu dùng ghi công:** xác định tín dụng được thu, lưu và tiêu ở đâu; bảo đảm không âm.
9. **Nếu dùng thế năng:** chọn hàm thế năng không âm, tính độ thay đổi qua một thao tác.
10. **Nêu giới hạn kết luận:** cận chỉ áp dụng cho loại chuỗi thao tác và mô hình chi phí đã giả định.

### 10.1. Cách trình bày kết luận

Một kết luận đầy đủ cho bộ đếm nhị phân nên nêu:

- Worst-case một lần tăng: O(log n) bit lật.
- Tổng n lần tăng từ 0: \(2n-s_2(n)\) bit lật.
- Tổng thời gian: Θ(n).
- Chi phí khấu hao mỗi lần tăng: O(1).
- Bộ nhớ bộ đếm: O(log n) bit.
- Giả định: đủ độ rộng, không tràn và chuỗi chỉ gồm thao tác tăng.

## 11. Bài tập tự kiểm tra

**Bài 1.** Một bộ đếm nhị phân bắt đầu từ 0 và thực hiện n lần tăng. Bit 0 bị lật bao nhiêu lần?

**Bài 2.** Bit i bị lật bao nhiêu lần trong n lần tăng liên tiếp?

**Bài 3.** Viết tổng số lần lật bit theo n bằng một tổng các số nguyên lấy phần nguyên.

**Bài 4.** Dùng cấp số nhân để chứng minh tổng số lần lật nhỏ hơn 2n.

**Bài 5.** Với n = 13, hãy tính tổng số lần lật theo từng bit và bằng công thức popcount.

**Bài 6.** Vì sao một lần tăng có thể tốn Θ(log n) bit lật nhưng chi phí khấu hao vẫn là O(1)?

**Bài 7.** Chọn hàm thế năng phù hợp cho bộ đếm nhị phân và tính chi phí khấu hao của một lần tăng có t bit 1 ở cuối.

**Bài 8.** Trong phương pháp ghi công, tín dụng được lưu ở đâu và được dùng khi nào?

**Bài 9.** Vì sao kết luận khấu hao O(1) không phải là kết luận trung bình theo một phân bố xác suất?

**Bài 10.** Một bộ đếm có độ rộng w cố định và thực hiện tăng vượt \(2^w-1\). Giả định nào của bài học không còn đúng?

### Gợi ý đáp án

1. n lần, vì bit thấp nhất đổi ở mọi phép tăng.
2. \(\lfloor n/2^i\rfloor\) lần, vì bit i đổi sau mỗi \(2^i\) lần tăng.
3. \(F(n)=\sum_{i=0}^{\infty}\lfloor n/2^i\rfloor\).
4. Bỏ floor để được \(F(n)\leq n(1+1/2+1/4+\cdots)=2n\). Vì mỗi lần tăng còn lật bit 0, tổng ít nhất n; do đó F(n)=Θ(n).
5. Bit 0: 13; bit 1: 6; bit 2: 3; bit 3: 1; tổng 23. Số 13 là 1101, có popcount bằng 3, nên \(2\cdot13-3=23\).
6. Những lần lật nhiều bit xảy ra không thường xuyên. Tổng tần suất của bit i là \(n/2^i\), và tổng theo mọi bit nhỏ hơn 2n.
7. Chọn \(\Phi=\) số bit 1. Chi phí thực tế là t+1, độ thay đổi thế năng là 1−t, nên chi phí khấu hao bằng 2.
8. Mỗi bit đang bằng 1 giữ một tín dụng. Khi bit đó chuyển từ 1 về 0, dùng tín dụng của chính nó để trả chi phí lật.
9. Chứng minh khấu hao giới hạn tổng chi phí cho mọi chuỗi thao tác tăng hợp lệ; không cần giả định ngẫu nhiên hoặc phân bố đầu vào.
10. Giả định bộ đếm có đủ bit để biểu diễn mọi giá trị không còn đúng. Bộ đếm sẽ tràn và quay về 0 theo modulo \(2^w\).

## Kết luận

Một lần tăng bộ đếm nhị phân có thể lật Θ(log n) bit trong trường hợp xấu nhất, nhưng n lần tăng liên tiếp từ 0 chỉ tạo tổng cộng:

\[
F(n)=\sum_{i\geq0}\left\lfloor\frac{n}{2^i}\right\rfloor
=2n-s_2(n)=\Theta(n)
\]

Vì vậy, chi phí khấu hao trên mỗi lần tăng là O(1). Phương pháp tổng hợp chứng minh điều này bằng cách đếm tần suất của từng bit; phương pháp ghi công lưu một tín dụng trên mỗi bit 1; phương pháp thế năng dùng số bit 1 làm hàm thế năng và cho chi phí khấu hao đúng bằng 2.

Kết luận chỉ áp dụng cho chuỗi tăng liên tiếp trong mô hình đủ độ rộng và chi phí lật từng bit. Hãy phân biệt worst-case của một thao tác với tổng chi phí của cả chuỗi, đồng thời phân biệt phân tích khấu hao với kỳ vọng xác suất và mô hình lệnh từ máy.
