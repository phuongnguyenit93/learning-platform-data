# Một thao tác đắt nhưng cả chuỗi vẫn có chi phí thấp

Một số cấu trúc dữ liệu có thao tác riêng lẻ rất tốn kém. Một lần mở rộng mảng động có thể phải cấp phát vùng nhớ mới và sao chép hàng nghìn phần tử. Một lần tăng bộ đếm nhị phân có thể lật nhiều bit. Một thao tác lấy nhiều phần tử khỏi ngăn xếp có thể xóa gần như toàn bộ cấu trúc.

Nếu chỉ nhìn vào chi phí lớn nhất của một thao tác, ta có thể đánh giá quá cao chi phí của cả thuật toán. Phân tích khấu hao (amortized analysis) xem xét một chuỗi thao tác và chứng minh tổng chi phí của chuỗi bị chặn, dù một số thao tác riêng lẻ có thể đắt.

Bài học định nghĩa chi phí thực tế và chi phí khấu hao, phân biệt phân tích khấu hao với phân tích trung bình hoặc kỳ vọng, rồi trình bày ba phương pháp: đếm tổng hợp, kế toán và thế năng. Các ví dụ mảng động, ngăn xếp có thao tác lấy nhiều phần tử và bộ đếm nhị phân cho thấy một chuỗi dài có thể có chi phí tuyến tính theo số thao tác.

## 1. Vì sao cần phân tích khấu hao?

Giả sử một cấu trúc dữ liệu hỗ trợ \(m\) thao tác. Gọi \(c_i\) là chi phí thực tế của thao tác thứ \(i\). Tổng chi phí của chuỗi là:

\[
C_m=\sum_{i=1}^{m}c_i.
\]

Nếu mọi thao tác luôn tốn \(O(1)\), ta có ngay \(C_m=O(m)\). Nhưng trong nhiều cấu trúc dữ liệu, chi phí một thao tác phụ thuộc trạng thái hiện tại:

- Phần lớn thao tác thêm phần tử vào mảng động chỉ ghi một ô.
- Khi mảng đầy, thao tác thêm phải cấp phát mảng mới và sao chép toàn bộ phần tử.
- Phần lớn lần tăng bộ đếm nhị phân chỉ lật một bit.
- Khi có nhiều bit 1 liên tiếp ở cuối, một lần tăng phải lật nhiều bit.

Vì vậy, cận worst-case cho một thao tác có thể là \(O(n)\) hoặc \(O(\log n)\), trong khi tổng chi phí của \(m\) thao tác chỉ là \(O(m)\).

### 1.1. Mục tiêu của phân tích khấu hao

Ta muốn chứng minh:

\[
\boxed{\sum_{i=1}^{m}c_i=O(m)}
\]

cho mọi chuỗi thao tác hợp lệ có độ dài \(m\).

Khi đó, chi phí trung bình trên mỗi thao tác trong chuỗi bị chặn bởi:

\[
\frac{1}{m}\sum_{i=1}^{m}c_i=O(1).
\]

Cách nói “trung bình” ở đây là tổng chi phí chia cho số thao tác của chuỗi đã được xét, không phải kỳ vọng theo một phân phối xác suất.

Một thao tác riêng lẻ vẫn có thể tốn \(O(n)\). Kết luận khấu hao \(O(1)\) không biến worst-case của từng thao tác thành \(O(1)\); nó giới hạn tổng chi phí của cả chuỗi.

## 2. Mô hình chi phí và định nghĩa

Xét cấu trúc dữ liệu có trạng thái ban đầu \(D_0\). Thực hiện chuỗi:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Sau thao tác thứ \(i\), trạng thái là \(D_i\). Chi phí thực tế:

\[
c_i=c(op_i,D_{i-1}).
\]

Tổng chi phí thực tế:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Một phân tích khấu hao gán cho mỗi thao tác chi phí khấu hao \(\hat c_i\), sao cho với mọi chuỗi hợp lệ:

\[
\boxed{
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i
}.
\]

Nếu mỗi thao tác có chi phí khấu hao không vượt một hằng số \(a\), thì:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i
\leq am
=O(m).
\]

Vì vậy, chi phí khấu hao \(O(1)\) cho mỗi thao tác chứng minh tổng chi phí \(O(m)\) cho cả chuỗi.

### 2.1. Cận áp dụng cho chuỗi, không nhất thiết cho từng thao tác

Không yêu cầu \(c_i\leq\hat c_i\) ở mọi thao tác. Có thể có thao tác đắt với \(c_i>\hat c_i\), được bù bởi những thao tác rẻ có chi phí khấu hao lớn hơn chi phí thực tế.

Điều cần chứng minh là bất đẳng thức tổng trên mọi chuỗi thao tác hợp lệ.

### 2.2. Chi phí khấu hao có thể âm

Trong phương pháp thế năng, chi phí khấu hao của một thao tác đôi khi âm. Điều đó không có nghĩa thao tác thực tế có chi phí âm. Nó có nghĩa thao tác đã giải phóng một phần thế năng tích lũy từ trước, nên phần công việc thực tế của nó được bù bởi trạng thái trước đó.

Tổng chi phí khấu hao vẫn chặn trên tổng chi phí thực tế nhờ thế năng cuối không âm.

## 3. Phân biệt khấu hao, worst-case và expected cost

Ba khái niệm này thường bị nhầm lẫn vì đều có thể dẫn đến một con số “trung bình mỗi thao tác”.

**Worst-case của một thao tác** là chi phí lớn nhất của một thao tác đơn lẻ trên mọi trạng thái hợp lệ. Ví dụ, append vào mảng động có thể cần \(O(n)\) thời gian khi phải sao chép \(n\) phần tử.

**Chi phí khấu hao** xét mọi chuỗi thao tác hợp lệ. Nếu tổng chi phí của mọi chuỗi độ dài \(m\) không vượt \(O(m)\), chi phí khấu hao mỗi thao tác là \(O(1)\). Không cần giả định xác suất nào về chuỗi thao tác.

**Expected cost** lấy kỳ vọng trên một nguồn ngẫu nhiên đã xác định, chẳng hạn đầu vào ngẫu nhiên hoặc lựa chọn ngẫu nhiên bên trong thuật toán. Average-case cũng cần một phân phối đầu vào hoặc chuỗi thao tác cụ thể.

| Phân tích | Đối tượng xét | Có cần phân phối xác suất? |
|---|---|---|
| Worst-case một thao tác | Một thao tác trên trạng thái xấu nhất | Không |
| Khấu hao | Tổng chi phí của mọi chuỗi hợp lệ | Không |
| Expected cost | Kỳ vọng chi phí trên biến ngẫu nhiên | Có |
| Average-case | Chi phí trung bình theo phân phối đầu vào hoặc chuỗi | Có |

Một cấu trúc dữ liệu có thể có chi phí khấu hao \(O(1)\) dù một thao tác worst-case là \(O(n)\). Đây là kết luận về chuỗi thao tác, không phải kết luận expected time.

## 4. Phương pháp 1: Đếm tổng hợp (aggregate method)

Phương pháp tổng hợp chứng minh trực tiếp tổng chi phí của \(m\) thao tác bị chặn bởi một hàm của \(m\).

Nếu:

\[
C_m=\sum_{i=1}^{m}c_i=O(m),
\]

thì chi phí khấu hao trung bình trên mỗi thao tác là \(C_m/m=O(1)\).

Không cần gán chi phí riêng cho từng thao tác. Ta chỉ cần đếm tổng số lần các công việc đắt có thể xảy ra trong cả chuỗi.

### 4.1. Ví dụ: ngăn xếp có thao tác multipop

Xét ngăn xếp hỗ trợ ba thao tác:

- **push(x):** thêm một phần tử lên đỉnh.
- **pop():** lấy một phần tử khỏi đỉnh nếu ngăn xếp không rỗng.
- **multipop(k):** lấy tối đa \(k\) phần tử khỏi đỉnh.

Tính chi phí theo số phần tử được thêm hoặc lấy ra. Khi đó push tốn 1; pop thành công tốn 1; multipop tốn \(r\), với \(r\) là số phần tử thực sự bị lấy ra.

Một lần multipop có thể tốn \(O(n)\) nếu ngăn xếp có \(n\) phần tử.

Tuy nhiên, trong cả chuỗi \(m\) thao tác:

- Mỗi thao tác push thêm đúng một phần tử.
- Một phần tử đã được push chỉ có thể bị lấy ra một lần.
- Tổng số lần lấy phần tử không thể vượt tổng số lần thêm phần tử.

Gọi \(P\) là số lần push và \(R\) là tổng số phần tử bị pop hoặc multipop lấy ra. Ta có:

\[
R\leq P\leq m.
\]

Tổng chi phí:

\[
C_m=P+R\leq2P\leq2m.
\]

Do đó:

\[
\boxed{C_m=O(m)}
\]

và chi phí khấu hao mỗi thao tác là \(O(1)\).

### 4.2. Vì sao không nhân m với n?

Nếu mỗi multipop có thể lấy \(n\) phần tử và có \(m\) thao tác, một cận thô có thể là \(O(mn)\). Nhưng cận này giả định mỗi multipop đều lấy được \(n\) phần tử.

Trên thực tế, một phần tử chỉ được lấy ra một lần sau khi được thêm vào. Muốn có một multipop lấy nhiều phần tử, ngăn xếp phải tích lũy các phần tử từ những thao tác push trước đó. Không thể lặp lại cùng chi phí lấy ra cho một phần tử.

### 4.3. Ví dụ: mảng động tăng gấp đôi

Một mảng động có kích thước \(s\) và sức chứa \(C\). Khi còn chỗ, append chỉ ghi phần tử mới. Khi mảng đầy, append:

1. Cấp phát vùng nhớ có sức chứa \(2C\).
2. Sao chép \(C\) phần tử cũ.
3. Ghi phần tử mới.

Một thao tác append gây resize có thể tốn \(\Theta(C)\).

Giả sử mảng bắt đầu với sức chứa 1 và tăng gấp đôi mỗi khi đầy. Sau \(m\) lần append, các lần sao chép xảy ra ở những sức chứa:

\[
1,2,4,8,\ldots,2^k
\]

với \(2^k<m\).

Tổng số phần tử được sao chép bị chặn bởi cấp số nhân:

\[
1+2+4+\cdots+2^k
=2^{k+1}-1
<2m.
\]

Ngoài sao chép, mỗi lần append ghi một phần tử mới, tổng cộng \(m\) lần ghi. Vì vậy tổng chi phí của \(m\) lần append là \(O(m)\), và:

\[
\boxed{\text{Chi phí khấu hao mỗi append}=O(1)}.
\]

Một append đúng lúc mảng đầy vẫn có thể tốn \(\Theta(m)\), nhưng các lần resize thưa dần và tổng số phần tử được sao chép trong cả chuỗi là tuyến tính.

## 5. Phương pháp 2: Kế toán (accounting method)

Phương pháp kế toán gán một khoản phí khấu hao cho từng thao tác. Một thao tác rẻ có thể trả nhiều hơn chi phí thực tế; phần dư được giữ lại dưới dạng **tín dụng** (credit) để trả cho thao tác đắt trong tương lai.

Nguyên tắc:

- Khi thao tác rẻ xảy ra, ta có thể thu phí cao hơn chi phí thực tế.
- Phần tín dụng dư được lưu lại.
- Khi thao tác đắt xảy ra, tín dụng đã tích lũy trả cho phần chi phí vượt mức.
- Số dư tín dụng không được âm.

Gọi \(credit_i\) là số tín dụng sau thao tác thứ \(i\). Phí khấu hao của thao tác \(i\) là \(\hat c_i\). Ta có:

\[
\hat c_i=c_i+credit_i-credit_{i-1}.
\]

Cộng trên chuỗi:

\[
\sum_{i=1}^{m}\hat c_i
=
\sum_{i=1}^{m}c_i+credit_m-credit_0.
\]

Nếu ban đầu \(credit_0=0\) và tín dụng luôn không âm, thì:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i.
\]

Do đó, chỉ cần chứng minh tổng phí khấu hao bị chặn là đủ.

### 5.1. Ví dụ: ngăn xếp push, pop và multipop

Dùng lại ngăn xếp ở mục trước. Ta gán phí:

| Thao tác | Chi phí thực tế | Phí khấu hao |
|---|---:|---:|
| push | 1 | 2 |
| pop thành công | 1 | 0 |
| pop trên ngăn xếp rỗng | 0 | 0 |
| multipop lấy \(k\) phần tử | \(k\) | 0 |

Khi push một phần tử:

- Một đơn vị phí trả cho thao tác thêm phần tử.
- Một đơn vị còn lại được lưu làm tín dụng gắn với phần tử đó.

Khi pop hoặc multipop lấy phần tử ra, tín dụng của phần tử được dùng để trả chi phí lấy nó ra. Mỗi phần tử chỉ được push một lần và lấy ra tối đa một lần, nên một tín dụng trên mỗi phần tử là đủ.

Tín dụng không bao giờ âm. Nếu có \(P\) thao tác push, tổng phí khấu hao là:

\[
\sum_i\hat c_i=2P\leq2m.
\]

Suy ra tổng chi phí thực tế không vượt \(2m\), và chi phí khấu hao mỗi thao tác là \(O(1)\).

### 5.2. Diễn giải tín dụng

~~~text
push(x):
    trả 1 đồng cho việc thêm x
    lưu 1 đồng cùng x

pop hoặc multipop:
    lấy phần tử ra
    dùng đồng tín dụng của phần tử để trả chi phí
~~~

Cách gán phí này làm rõ vì sao một thao tác multipop có thể lấy nhiều phần tử mà không cần thu phí lớn ngay tại thời điểm đó: chi phí đã được thanh toán trước khi các phần tử được push vào.

## 6. Phương pháp 3: Thế năng (potential method)

Phương pháp thế năng gán một giá trị không âm cho trạng thái của cấu trúc dữ liệu. Giá trị này biểu diễn lượng công việc đã được tích lũy hoặc phần ngân sách có thể dùng để trả cho thao tác đắt trong tương lai.

Gọi \(D_i\) là trạng thái sau thao tác thứ \(i\), \(\Phi(D_i)\) là thế năng của trạng thái đó và \(c_i\) là chi phí thực tế của thao tác thứ \(i\).

Định nghĩa chi phí khấu hao:

\[
\boxed{
\hat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1})
}
\]

Tức là chi phí khấu hao bằng chi phí thực tế cộng mức tăng thế năng.

Nếu thao tác làm thế năng tăng, ta tính thêm phần tích lũy đó vào phí khấu hao. Nếu thao tác làm thế năng giảm, chi phí khấu hao được giảm vì thao tác đã dùng phần tích lũy trước đó.

### 6.1. Tổng có dạng telescoping

Cộng chi phí khấu hao của \(m\) thao tác:

\[
\begin{aligned}
\sum_{i=1}^{m}\hat c_i
&=
\sum_{i=1}^{m}
\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=
\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
\end{aligned}
\]

Suy ra:

\[
\boxed{
\sum_{i=1}^{m}c_i
=
\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-\Phi(D_m)
}.
\]

Nếu chọn thế năng ban đầu bằng 0 và thế năng luôn không âm:

\[
\Phi(D_0)=0,\qquad \Phi(D_m)\geq0,
\]

thì:

\[
\boxed{
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i
}.
\]

Vì thế, nếu mỗi chi phí khấu hao không vượt một hằng số, tổng chi phí thực tế là \(O(m)\).

### 6.2. Chọn hàm thế năng

Một hàm thế năng tốt cần:

- Không âm trên mọi trạng thái có thể đạt tới.
- Bằng 0 hoặc bị chặn tại trạng thái ban đầu.
- Tăng khi thao tác rẻ tích lũy khả năng trả chi phí tương lai.
- Giảm khi thao tác đắt tiêu thụ phần tích lũy.
- Làm cho chi phí khấu hao của từng thao tác dễ bị chặn.

Không có một hàm thế năng duy nhất cho mọi cấu trúc dữ liệu. Việc chọn hàm phù hợp là phần quan trọng nhất của phương pháp này.

## 7. Ví dụ thế năng: bộ đếm nhị phân

Xét bộ đếm nhị phân bắt đầu từ 0. Mỗi thao tác increment tăng giá trị bộ đếm thêm 1.

Một lần tăng có thể lật nhiều bit:

~~~text
0111 + 1 = 1000
~~~

Thao tác này lật bốn bit. Nếu bộ đếm có \(n\) bit, một lần increment có thể tốn \(O(n)\) trong trường hợp xấu nhất.

### 7.1. Chi phí thực tế của một lần increment

Giả sử có \(t\) bit 1 liên tiếp ở cuối và bit tiếp theo là 0. Một lần increment:

- Lật \(t\) bit 1 thành 0.
- Lật thêm một bit 0 thành 1.

Vì vậy chi phí thực tế theo số bit bị lật là:

\[
c_i=t+1.
\]

### 7.2. Chọn thế năng là số bit 1

Đặt:

\[
\Phi(D)=\text{số bit 1 trong bộ đếm}.
\]

Trước thao tác có \(t\) bit 1 ở cuối. Sau thao tác, \(t\) bit 1 biến thành 0, làm thế năng giảm \(t\); một bit 0 biến thành 1, làm thế năng tăng 1. Do đó:

\[
\Phi(D_i)-\Phi(D_{i-1})=1-t.
\]

Chi phí khấu hao:

\[
\begin{aligned}
\hat c_i
&=c_i+\Phi(D_i)-\Phi(D_{i-1})\\
&=(t+1)+(1-t)\\
&=2.
\end{aligned}
\]

Vậy mỗi lần increment có chi phí khấu hao đúng bằng 2 theo mô hình đếm số bit bị lật:

\[
\boxed{\hat c_i=2=O(1)}.
\]

### 7.3. Kết luận cho cả chuỗi

Sau \(m\) lần increment, tổng chi phí thực tế không vượt tổng chi phí khấu hao cộng thế năng ban đầu trừ thế năng cuối:

\[
C_m\leq2m.
\]

Vì vậy:

\[
\boxed{C_m=O(m)}.
\]

Một lần increment riêng lẻ vẫn có thể lật \(O(\log m)\) bit, nhưng tổng số bit bị lật trong \(m\) lần tăng chỉ là \(O(m)\).

Ví dụ này cho thấy vai trò của thế năng: các bit 1 được tích lũy qua những lần tăng trước, rồi được tiêu thụ khi một lần tăng sau lật chúng về 0.

Giả sử bộ đếm có đủ bit để biểu diễn tất cả giá trị trong chuỗi đang xét. Nếu dùng bộ đếm có độ rộng cố định và cho phép tràn, cần nêu rõ quy ước tràn và tính thao tác tràn theo mô hình bit đã chọn.

## 8. So sánh ba phương pháp

Ba phương pháp chứng minh cùng một loại kết luận nhưng dùng cách nhìn khác nhau.

| Phương pháp | Cách làm | Câu hỏi chính |
|---|---|---|
| Tổng hợp | Đếm trực tiếp tổng chi phí của cả chuỗi | Mỗi phần việc đắt xuất hiện tối đa bao nhiêu lần? |
| Kế toán | Thu phí khấu hao và giữ tín dụng | Thao tác rẻ nào trả trước cho thao tác đắt? |
| Thế năng | Gán giá trị cho trạng thái và tính mức thay đổi | Trạng thái tích lũy hoặc giải phóng bao nhiêu công việc? |

### 8.1. Khi nào nên dùng phương pháp tổng hợp?

Dùng khi có thể đếm trực tiếp tổng số lần một sự kiện xảy ra.

Ví dụ:

- Mỗi phần tử trong ngăn xếp được push một lần và pop tối đa một lần.
- Mảng động chỉ sao chép các phần tử tại các lần tăng sức chứa theo cấp số nhân.
- Một con trỏ đơn điệu chỉ đi qua mỗi vị trí tối đa một lần.

Phương pháp này thường ngắn và trực quan nếu có một cách đếm toàn cục rõ ràng.

### 8.2. Khi nào nên dùng phương pháp kế toán?

Dùng khi có thể gắn một khoản tín dụng cụ thể với phần tử hoặc trạng thái.

Ví dụ, mỗi phần tử trong ngăn xếp giữ một tín dụng để trả cho lần bị lấy ra. Phương pháp kế toán giúp người đọc thấy công việc được thanh toán vào thời điểm nào và vì sao không thể chi tiêu cùng một tín dụng hai lần.

### 8.3. Khi nào nên dùng phương pháp thế năng?

Dùng khi trạng thái có một đại lượng tự nhiên phản ánh lượng công việc đã tích lũy.

Ví dụ:

- Số phần tử trong ngăn xếp.
- Số bit 1 trong bộ đếm nhị phân.
- Mức chênh lệch giữa kích thước và sức chứa của mảng động.
- Số phần tử đang nằm ở một phía của cấu trúc dữ liệu.

Thế năng thường tạo ra công thức gọn cho từng thao tác và chứng minh tổng bằng phép triệt tiêu các thay đổi trạng thái.

## 9. Mảng động: nhìn bằng ba phương pháp

Với mảng động tăng gấp đôi, một lần append gây resize có thể phải sao chép \(n\) phần tử.

**Tổng hợp:** Các lần sao chép có kích thước 1, 2, 4, 8, ... Tổng cấp số nhân nhỏ hơn \(2m\) sau \(m\) lần append. Cộng \(m\) lần ghi mới, tổng chi phí là \(O(m)\).

**Kế toán:** Thu một khoản phí cố định lớn hơn chi phí append thông thường. Phần dư tích lũy để thanh toán việc sao chép khi sức chứa tăng gấp đôi. Có thể gán tín dụng cho các phần tử hoặc lưu trong một tài khoản chung, miễn chứng minh số dư không âm tại mọi thời điểm resize.

**Thế năng:** Gọi \(s\) là số phần tử và \(C\) là sức chứa. Với cách tăng gấp đôi và trạng thái bắt đầu sức chứa 1, một lựa chọn là:

\[
\Phi(D)=2s-C+1.
\]

Trên các trạng thái có thể đạt tới của quy tắc tăng gấp đôi này, thế năng không âm. Khi append không resize, chi phí thực tế là 1 và thế năng tăng 2, nên chi phí khấu hao là 3.

Khi append làm resize từ sức chứa \(C\) lên \(2C\), có \(C\) phần tử cũ cần sao chép và một phần tử mới được ghi. Chi phí thực tế là \(C+1\). Trước thao tác, \(s=C\), nên thế năng cũ là \(C+1\). Sau thao tác, \(s=C+1\) và sức chứa là \(2C\), nên thế năng mới là 3. Mức thay đổi thế năng là \(2-C\). Do đó:

\[
\hat c=(C+1)+(2-C)=3.
\]

Như vậy chi phí khấu hao mỗi append bị chặn bởi 3. Ví dụ này cho thấy cùng một kết quả \(O(1)\) có thể được chứng minh bằng tổng hợp, kế toán hoặc thế năng. Khi dùng thế năng, cần kiểm tra hàm đã chọn không âm trên mọi trạng thái có thể đạt tới và tính đúng mức thay đổi ở cả thao tác resize lẫn không resize.

## 10. Cách viết một chứng minh khấu hao

Một lời giải đầy đủ nên xác định rõ mô hình trước khi kết luận.

1. **Xác định thao tác:** liệt kê các loại thao tác và điều kiện thực hiện.
2. **Định nghĩa chi phí thực tế:** đếm phép ghi, phép so sánh, số phần tử di chuyển hoặc đơn vị công việc phù hợp.
3. **Nêu chuỗi:** xét một chuỗi bất kỳ gồm \(m\) thao tác hợp lệ.
4. **Chọn phương pháp:** tổng hợp, kế toán hoặc thế năng.
5. **Chứng minh cận tổng:** cho thấy tổng chi phí không vượt \(O(m)\) hoặc một hàm cần thiết khác.
6. **Kết luận chi phí khấu hao:** chia cận tổng cho \(m\) nếu muốn diễn giải theo mỗi thao tác.
7. **Giữ riêng worst-case:** nêu rõ thao tác riêng lẻ vẫn có thể đắt đến mức nào.

Nếu dùng thế năng, cần viết rõ:

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

và chứng minh thế năng ban đầu bằng 0, đồng thời thế năng luôn không âm.

Nếu dùng kế toán, cần chỉ ra tín dụng được tạo ở thao tác nào, dùng ở thao tác nào và vì sao số dư không bao giờ âm.

## 11. Những lỗi thường gặp

- **Cho rằng amortized \(O(1)\) nghĩa là mọi thao tác worst-case \(O(1)\).** Một thao tác resize vẫn có thể tốn \(O(n)\).
- **Đồng nhất khấu hao với expected cost.** Khấu hao không cần phân phối xác suất.
- **Chỉ phân tích một thao tác đắt mà không xét các thao tác trước đó.** Cần chứng minh thao tác đắt không thể xảy ra quá thường xuyên.
- **Đếm cùng một phần tử được lấy ra nhiều lần.** Trong ngăn xếp, một phần tử chỉ có thể bị pop sau khi được push và chỉ bị lấy ra một lần.
- **Dùng tín dụng âm trong phương pháp kế toán.** Nếu tài khoản âm, chứng minh không còn bảo đảm tổng phí đã thu đủ trả chi phí thực tế.
- **Chọn thế năng có thể âm.** Cần một cận dưới phù hợp; cách đơn giản nhất thường là chọn thế năng không âm và bằng 0 lúc đầu.
- **Đổi dấu trong công thức thế năng.** Công thức đúng là chi phí thực tế cộng thế năng mới trừ thế năng cũ.
- **Quên trạng thái cuối.** Tổng chi phí thực tế bằng tổng chi phí khấu hao cộng thế năng đầu trừ thế năng cuối.
- **Bỏ qua chi phí khởi tạo hoặc cấp phát.** Cần nêu rõ mô hình chi phí đang đếm thao tác nào.
- **Kết luận trung bình khấu hao cho một chuỗi rồi áp dụng cho mọi mô hình đầu vào.** Phải xác định chuỗi thao tác nào được phép và cận có đúng với mọi chuỗi đó không.

## 12. Câu hỏi tự kiểm tra

1. Vì sao một thao tác có worst-case \(O(n)\) vẫn có thể có chi phí khấu hao \(O(1)\)?
2. Phân tích khấu hao xét tổng chi phí của đối tượng nào?
3. Vì sao chi phí khấu hao không phải expected cost?
4. Trong phương pháp tổng hợp, cần chứng minh điều gì về tổng chi phí của \(m\) thao tác?
5. Vì sao tổng số phần tử bị lấy khỏi ngăn xếp không vượt tổng số phần tử đã push?
6. Trong phương pháp kế toán, tín dụng được dùng để làm gì?
7. Vì sao số dư tín dụng phải luôn không âm?
8. Công thức chi phí khấu hao theo phương pháp thế năng là gì?
9. Vì sao tổng các thay đổi thế năng triệt tiêu thành thế năng cuối trừ thế năng đầu?
10. Với bộ đếm nhị phân, vì sao chọn số bit 1 làm thế năng?
11. Một lần increment lật \(t\) bit 1 ở cuối và một bit 0 tiếp theo. Chi phí thực tế và thay đổi thế năng là bao nhiêu?
12. Với mảng động tăng gấp đôi, vì sao tổng số phần tử được sao chép sau \(m\) lần append là \(O(m)\)?
13. Ba phương pháp tổng hợp, kế toán và thế năng khác nhau ở cách lập luận nào?
14. Khi báo cáo amortized \(O(1)\), cần nêu thêm worst-case của một thao tác như thế nào?

Phân tích khấu hao cho phép đánh giá cấu trúc dữ liệu theo toàn bộ chuỗi thao tác. Khi một thao tác đắt chỉ có thể xảy ra sau khi chuỗi đã tích lũy đủ điều kiện hoặc tín dụng để trả cho nó, tổng chi phí vẫn có thể thấp. Ba phương pháp tổng hợp, kế toán và thế năng cung cấp các cách chứng minh khác nhau cho cùng nguyên tắc đó.

