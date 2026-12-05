# Chi phí khấu hao trên cả chuỗi thao tác

Một thao tác riêng lẻ của cấu trúc dữ liệu có thể rất tốn kém, nhưng thao tác đó không nhất thiết xảy ra thường xuyên. Ví dụ, thêm một phần tử vào mảng động thường chỉ cần ghi vào ô trống kế tiếp. Khi mảng đầy, chương trình phải cấp phát vùng nhớ lớn hơn và sao chép toàn bộ phần tử cũ. Một lần thêm có thể tốn thời gian tuyến tính theo số phần tử hiện có, trong khi nhiều lần thêm liên tiếp vẫn có thể có tổng chi phí tuyến tính theo số thao tác.

**Phân tích khấu hao** (amortized analysis) đánh giá chi phí của cả một chuỗi thao tác để xác định một cận khấu hao trên mỗi thao tác trong chuỗi đó. Cách phân tích này giúp giải thích những cấu trúc dữ liệu có thao tác đắt tiền không thường xuyên, chẳng hạn ngăn xếp có MULTIPOP, bộ đếm nhị phân và mảng động có tăng dung lượng.

Bài học thuộc chương **Các loại bảo đảm** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Sau bài học, người học có thể:

- Phân biệt chi phí thực tế của một thao tác với chi phí khấu hao được gán cho thao tác đó.
- Giải thích vì sao phân tích khấu hao không phải là phân tích trung bình theo xác suất.
- Áp dụng phương pháp tổng hợp, phương pháp ghi công và phương pháp thế năng.
- Chứng minh tổng chi phí của một chuỗi thao tác và suy ra chi phí khấu hao trên mỗi thao tác.
- Phân tích các ví dụ ngăn xếp, bộ đếm nhị phân và mảng động.
- Nêu rõ giả định về trạng thái ban đầu, mô hình chi phí và giới hạn của kết quả.

## 1. Chi phí thực tế và chi phí khấu hao

Giả sử một cấu trúc dữ liệu nhận một chuỗi gồm \(m\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m)
\]

Gọi \(c_i\) là chi phí thực tế của thao tác thứ \(i\), đo theo một đơn vị phù hợp như số phép toán cơ bản, số phần tử được di chuyển hoặc số lần truy cập bộ nhớ. Tổng chi phí thực tế của chuỗi là:

\[
C(\sigma)=\sum_{i=1}^{m}c_i
\]

Phân tích từng thao tác riêng lẻ có thể cho một cận xấu nhất lớn. Chẳng hạn, nếu thao tác thêm vào mảng động có thể sao chép \(n\) phần tử, ta có cận xấu nhất \(O(n)\) cho một lần thêm. Nhưng cận này không nói rằng mọi lần thêm đều tốn \(O(n)\), cũng không mô tả tần suất của các lần phải sao chép.

Phân tích khấu hao gán cho mỗi thao tác một chi phí khấu hao \(\hat c_i\). Chi phí này có thể lớn hơn hoặc nhỏ hơn chi phí thực tế của thao tác tương ứng. Mục tiêu là chọn các chi phí khấu hao sao cho:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i
\]

Nếu mỗi thao tác có chi phí khấu hao không vượt quá một hằng số \(a\), thì:

\[
C(\sigma)\leq am
\]

Do đó tổng chi phí của \(m\) thao tác là \(O(m)\), và chi phí khấu hao trên mỗi thao tác là \(O(1)\).

Điều quan trọng là cận này áp dụng cho mọi chuỗi thao tác hợp lệ theo giả định đã nêu, kể cả chuỗi được chọn theo cách bất lợi nhất. Một thao tác riêng lẻ vẫn có thể tốn \(\Theta(n)\). Phân tích khấu hao bảo đảm tổng chi phí, chứ không khẳng định từng thao tác đều có thời gian hằng số.

## 2. Phân tích khấu hao không phải phân tích trung bình theo xác suất

Hai khái niệm này đều có thể nhắc đến một giá trị trung bình, nhưng chúng dựa trên những giả định khác nhau.

| Khía cạnh | Phân tích khấu hao | Phân tích trung bình theo xác suất |
|---|---|---|
| Đối tượng | Một chuỗi thao tác hợp lệ | Một phân phối xác suất trên đầu vào hoặc quá trình ngẫu nhiên |
| Nguồn bảo đảm | Cấu trúc và quy luật chuyển trạng thái | Phân phối xác suất đã xác định |
| Có cần giả định đầu vào ngẫu nhiên? | Không | Có |
| Cách diễn giải | Tổng chi phí trên chuỗi được chặn | Kỳ vọng chi phí được chặn |
| Trường hợp xấu nhất | Có thể bảo đảm trên mọi chuỗi hợp lệ | Kỳ vọng có thể che khuất một số trường hợp rất tốn kém |

Ví dụ, trong một mảng động tăng gấp đôi dung lượng khi đầy, thao tác sao chép có thể xảy ra tại những thời điểm xác định bởi số phần tử. Không cần giả định người dùng chọn số lần thêm ngẫu nhiên. Ta có thể chứng minh mọi chuỗi gồm \(m\) lần thêm, bắt đầu từ mảng rỗng, đều chỉ cần \(O(m)\) công việc tổng cộng.

Ngược lại, phân tích trung bình của một thuật toán tìm kiếm có thể giả định vị trí phần tử cần tìm được chọn đều trong mảng. Kỳ vọng số phép so sánh phụ thuộc giả định phân phối đó.

Vì vậy, không nên gọi chi phí khấu hao là “thời gian trung bình của một lần chạy ngẫu nhiên”. Nó là một cách phân bổ chi phí trên chuỗi thao tác, thường cho một bảo đảm trường hợp xấu nhất đối với cả chuỗi.

## 3. Phương pháp tổng hợp

Phương pháp tổng hợp (aggregate method) tính trực tiếp tổng chi phí của \(m\) thao tác rồi chia cho \(m\) để lấy cận khấu hao.

Giả sử với mọi chuỗi hợp lệ có độ dài \(m\):

\[
C(\sigma)\leq am+b
\]

trong đó \(a,b\) là các hằng số không phụ thuộc vào \(m\). Khi đó:

\[
\frac{C(\sigma)}{m}\leq a+\frac{b}{m}=O(1)
\]

Ta có thể nói chi phí khấu hao trên mỗi thao tác là \(O(1)\). Đây là cận cho tổng chi phí, không nhất thiết là chi phí thực tế của từng thao tác.

### 3.1. Ví dụ: ngăn xếp với thao tác MULTIPOP

Xét ngăn xếp hỗ trợ ba thao tác:

- PUSH(x): thêm một phần tử lên đỉnh ngăn xếp.
- POP(): lấy và xóa phần tử ở đỉnh nếu ngăn xếp không rỗng.
- MULTIPOP(k): lấy tối đa \(k\) phần tử khỏi đỉnh, dừng khi đã lấy đủ \(k\) phần tử hoặc ngăn xếp rỗng.

Giả sử mỗi lần thêm hoặc xóa một phần tử có chi phí 1. Chi phí của PUSH là 1; chi phí của POP là 1 nếu ngăn xếp không rỗng; chi phí của MULTIPOP(k) là số phần tử thực sự bị xóa:

\[
c_{\text{MULTIPOP}}=\min(k,s)
\]

với \(s\) là kích thước ngăn xếp trước thao tác.

Một lần MULTIPOP(k) có thể xóa \(k\) phần tử, nên chi phí riêng lẻ có thể là \(O(k)\), và nếu \(k\) lớn bằng kích thước ngăn xếp thì có thể là \(O(n)\).

Tuy nhiên, giả sử ngăn xếp ban đầu rỗng và xét một chuỗi gồm \(m\) thao tác. Mỗi phần tử được thêm bởi một thao tác PUSH chỉ có thể bị xóa một lần. Một phần tử đã bị xóa không thể bị POP hoặc MULTIPOP lần nữa. Vì thế:

\[
\text{Tổng số lần xóa}\leq\text{Tổng số lần PUSH}\leq m
\]

Mỗi thao tác PUSH tốn 1; tổng chi phí của tất cả thao tác xóa cũng không vượt quá số lần PUSH. Do đó:

\[
C(\sigma)\leq
\text{số PUSH}+\text{số lần xóa}
\leq2m
\]

Vậy tổng chi phí của \(m\) thao tác là \(O(m)\), và chi phí khấu hao là \(O(1)\) trên mỗi thao tác.

Nếu ngăn xếp ban đầu có \(s_0\) phần tử, những phần tử có sẵn đó cũng có thể bị xóa. Khi ấy cận tổng quát là \(O(m+s_0)\). Nêu rõ trạng thái ban đầu giúp tránh bỏ sót công việc đã được tích lũy trước chuỗi đang phân tích.

### 3.2. Khi nào phương pháp tổng hợp hữu ích?

Phương pháp tổng hợp phù hợp khi có thể đếm tổng số lần một sự kiện tốn kém xảy ra trong toàn chuỗi. Ví dụ:

- Mỗi phần tử chỉ bị lấy khỏi ngăn xếp một lần.
- Mỗi bit của bộ đếm nhị phân chỉ đổi từ 1 sang 0 một số lần bị chặn bởi số lần tăng.
- Các lần sao chép trong mảng động có kích thước tăng theo cấp số nhân, nên tổng số phần tử được sao chép là một cấp số nhân có tổng bị chặn.

Phương pháp này thường cho chứng minh ngắn gọn. Tuy nhiên, nó có thể không chỉ rõ cách phân bổ chi phí cho từng thao tác. Hai phương pháp tiếp theo cung cấp những góc nhìn khác.

## 4. Phương pháp ghi công

Phương pháp ghi công (accounting method) gán một khoản chi phí khấu hao cho mỗi thao tác. Nếu thao tác thực tế rẻ hơn khoản được gán, phần chênh lệch được lưu thành **tín dụng** (credit). Tín dụng này sẽ trả cho những thao tác đắt tiền xảy ra về sau.

Quy tắc quan trọng là số tín dụng tích lũy không được âm. Nếu một chứng minh cần dùng nhiều tín dụng hơn số đã tích lũy, cách phân bổ đó không bảo đảm tổng chi phí.

### 4.1. Ví dụ: ngăn xếp

Với ngăn xếp PUSH, POP, MULTIPOP, ta có thể gán:

| Thao tác | Chi phí thực tế | Chi phí khấu hao được gán | Thay đổi tín dụng |
|---|---:|---:|---:|
| PUSH | 1 | 2 | Tăng 1 |
| POP trên ngăn xếp không rỗng | 1 | 0 | Dùng 1 tín dụng |
| MULTIPOP xóa \(k\) phần tử | \(k\) | 0 | Dùng \(k\) tín dụng |

Khi PUSH một phần tử, ta trả 1 đơn vị cho thao tác thêm và giữ lại 1 tín dụng gắn với phần tử vừa thêm. Khi phần tử đó bị xóa, tín dụng của nó trả cho chi phí xóa.

Mỗi phần tử đang nằm trong ngăn xếp có đúng một tín dụng. Do đó luôn có đủ tín dụng để trả cho mọi phần tử bị POP hoặc MULTIPOP. Tín dụng không âm ở mọi thời điểm.

Tổng chi phí khấu hao của chuỗi không vượt quá \(2m\), nên tổng chi phí thực tế cũng không vượt quá \(2m\). Một lần MULTIPOP có thể xóa nhiều phần tử nhưng các thao tác PUSH trước đó đã tích lũy tín dụng để trả cho công việc này.

Nếu cần tính cả chi phí cố định của việc gọi hàm POP hoặc MULTIPOP, ta có thể cộng một hằng số vào chi phí khấu hao của mỗi lần gọi. Kết luận \(O(1)\) trên mỗi thao tác vẫn không thay đổi.

### 4.2. Cách xây dựng khoản ghi công

Khi dùng phương pháp này:

1. Xác định thao tác nào có chi phí thực tế cao.
2. Tìm thao tác rẻ hơn có thể tích lũy tín dụng trước đó.
3. Gán cho thao tác rẻ một khoản khấu hao lớn hơn chi phí thực tế.
4. Gắn tín dụng với phần tử, đối tượng hoặc công việc cụ thể sẽ cần trả về sau.
5. Chứng minh tín dụng không âm sau mọi tiền tố của chuỗi thao tác.

Không nhất thiết tín dụng phải gắn với từng phần tử. Nó có thể đại diện cho số công việc tương lai đã được trả trước, miễn là cách diễn giải nhất quán và chứng minh được tính không âm.

## 5. Phương pháp thế năng

Phương pháp thế năng (potential method) mô hình hóa tín dụng tích lũy bằng một hàm số của trạng thái cấu trúc dữ liệu.

Gọi \(D_i\) là trạng thái sau thao tác thứ \(i\), \(c_i\) là chi phí thực tế của thao tác đó. Chọn hàm thế năng:

\[
\Phi(D_i)\geq0
\]

Hàm thế năng thường được chọn sao cho \(\Phi(D_0)=0\) tại trạng thái ban đầu. Chi phí khấu hao của thao tác thứ \(i\) được định nghĩa:

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

Ý nghĩa:

- Nếu thao tác làm thế năng tăng, chi phí khấu hao lớn hơn chi phí thực tế. Phần tăng được xem như tín dụng dành cho tương lai.
- Nếu thao tác làm thế năng giảm, chi phí khấu hao nhỏ hơn chi phí thực tế. Phần giảm thế năng trả cho thao tác hiện tại.

### 5.1. Tổng các chi phí khấu hao

Cộng công thức qua \(m\) thao tác:

\[
\sum_{i=1}^{m}\hat c_i
=\sum_{i=1}^{m}c_i
+\sum_{i=1}^{m}
(\Phi(D_i)-\Phi(D_{i-1}))
\]

Các số hạng thế năng triệt tiêu theo cặp, chỉ còn:

\[
\sum_{i=1}^{m}\hat c_i
=C(\sigma)+\Phi(D_m)-\Phi(D_0)
\]

Suy ra:

\[
C(\sigma)
=\sum_{i=1}^{m}\hat c_i
+\Phi(D_0)-\Phi(D_m)
\]

Nếu \(\Phi(D_0)=0\) và \(\Phi(D_m)\geq0\), ta có:

\[
C(\sigma)\leq\sum_{i=1}^{m}\hat c_i
\]

Do đó, nếu mỗi \(\hat c_i\leq a\), tổng chi phí thực tế không vượt quá \(am\). Nếu thế năng ban đầu khác 0 nhưng vẫn không âm, ta có cận:

\[
C(\sigma)\leq\sum_{i=1}^{m}\hat c_i+\Phi(D_0)
\]

Khi \(\Phi(D_0)\) là hằng số hoặc được tính riêng, ta vẫn suy ra cận tổng tương ứng. Công thức tổng là lý do phương pháp này hoạt động: thế năng tăng ở các thao tác rẻ có thể được dùng để bù cho các thao tác đắt sau đó.

### 5.2. Chọn hàm thế năng

Hàm thế năng không có một công thức chung cho mọi cấu trúc dữ liệu. Nó cần phản ánh lượng công việc đã được tích lũy hoặc mức độ gần trạng thái có thao tác tốn kém.

Một số lựa chọn thường gặp:

- Số phần tử hiện có trong ngăn xếp.
- Số bit 1 trong bộ đếm nhị phân.
- Mức đầy của mảng động so với dung lượng hiện tại.
- Số phần tử đã được đưa vào một cấu trúc nhưng chưa được xử lý ở giai đoạn tiếp theo.

Một hàm thế năng hữu ích thường có ba tính chất: dễ tính từ trạng thái, không âm trên mọi trạng thái có thể đạt được, và làm cho chi phí khấu hao của mỗi thao tác có cận nhỏ.

## 6. Ví dụ phương pháp thế năng: ngăn xếp

Chọn thế năng bằng số phần tử trong ngăn xếp:

\[
\Phi(D)=|D|
\]

Giả sử ngăn xếp ban đầu rỗng, nên \(\Phi(D_0)=0\).

**Thao tác PUSH.** Chi phí thực tế là \(c_i=1\). Kích thước tăng một, nên \(\Delta\Phi=1\). Do đó:

\[
\hat c_{\text{PUSH}}=1+1=2
\]

**Thao tác POP khi ngăn xếp không rỗng.** Chi phí thực tế là 1. Kích thước giảm một, nên \(\Delta\Phi=-1\). Do đó:

\[
\hat c_{\text{POP}}=1-1=0
\]

**Thao tác MULTIPOP(k).** Gọi \(q=\min(k,|D|)\) là số phần tử thực sự bị xóa. Chi phí thực tế là \(q\), thế năng giảm \(q\), nên:

\[
\hat c_{\text{MULTIPOP}}=q-q=0
\]

Với mô hình chi phí đếm số phần tử được thêm hoặc xóa, mọi thao tác đều có chi phí khấu hao không quá 2. Vì thế tổng chi phí của \(m\) thao tác là \(O(m)\).

Nếu mỗi lần gọi thao tác còn tốn một chi phí điều khiển hằng số, chỉ cần cộng một hằng số vào mỗi chi phí khấu hao. Cận vẫn là \(O(1)\) trên mỗi lần gọi.

## 7. Ví dụ: bộ đếm nhị phân

Xét bộ đếm nhị phân có đủ số bit để thực hiện chuỗi tăng đang xét mà không tràn. Thao tác INCREMENT tăng giá trị bộ đếm lên 1. Khi tăng, các bit 1 liên tiếp ở cuối chuyển thành 0, rồi bit 0 đầu tiên tiếp theo chuyển thành 1.

Ví dụ:

~~~text
0111
1000
~~~

Trong lần tăng này, bốn bit thay đổi: ba bit 1 chuyển thành 0 và bit 0 bên trái chuyển thành 1. Một lần tăng có thể lật nhiều bit, nên chi phí xấu nhất của một lần tăng với bộ đếm \(b\) bit là \(O(b)\).

### 7.1. Phương pháp tổng hợp

Trong \(m\) lần tăng liên tiếp bắt đầu từ 0:

- Bit thấp nhất đổi ở mọi lần tăng, nên đổi nhiều nhất \(m\) lần.
- Bit thứ hai đổi nhiều nhất \(\lfloor m/2\rfloor\) lần.
- Bit thứ ba đổi nhiều nhất \(\lfloor m/4\rfloor\) lần.
- Tổng quát, bit thứ \(j\), đánh số từ 0, đổi nhiều nhất \(\lfloor m/2^j\rfloor\) lần.

Tổng số lần lật bit bị chặn bởi:

\[
\sum_{j\geq0}\left\lfloor\frac{m}{2^j}\right\rfloor
<m\sum_{j\geq0}\frac{1}{2^j}
=2m
\]

Do đó tổng số lần lật bit là \(O(m)\), và chi phí khấu hao mỗi lần tăng là \(O(1)\). Một lần tăng riêng lẻ vẫn có thể lật \(\Theta(b)\) bit.

### 7.2. Phương pháp thế năng

Chọn thế năng bằng số bit 1 hiện tại:

\[
\Phi(D)=\text{số bit 1 trong bộ đếm}
\]

Giả sử trước lần tăng có \(t\) bit 1 liên tiếp ở cuối. Một bit 0 tiếp theo được đổi thành 1, còn \(t\) bit 1 đổi thành 0. Vì vậy:

- Chi phí thực tế: \(c_i=t+1\) lần lật bit.
- Thay đổi thế năng: \(\Delta\Phi=1-t\).

Chi phí khấu hao là:

\[
\hat c_i=(t+1)+(1-t)=2
\]

Vậy mỗi lần tăng có chi phí khấu hao đúng bằng 2 trong mô hình đếm số bit thay đổi. Vì thế năng luôn không âm và ban đầu bằng 0, tổng số lần lật bit trong \(m\) lần tăng không vượt quá \(2m\).

Kết quả này không dựa vào phân phối xác suất của giá trị bộ đếm. Nó đúng cho toàn bộ chuỗi tăng liên tiếp từ trạng thái 0, miễn là bộ đếm có đủ bit để không tràn.

## 8. Ví dụ: mảng động tăng gấp đôi dung lượng

Một mảng động có kích thước logic \(n\) và dung lượng cấp phát \(C\), với \(0\leq n\leq C\). Khi thêm phần tử:

- Nếu \(n<C\), ghi phần tử mới vào ô trống kế tiếp.
- Nếu \(n=C\), cấp phát mảng mới có dung lượng \(2C\), sao chép \(C\) phần tử cũ rồi ghi phần tử mới.

Giả sử mảng bắt đầu rỗng với dung lượng 1. Chi phí một lần thêm là:

\[
c_i=
\begin{cases}
1,&n<C,\\
C+1,&n=C.
\end{cases}
\]

Ở trường hợp đầy, \(C\) đơn vị chi phí dùng để sao chép các phần tử cũ và 1 đơn vị để ghi phần tử mới.

### 8.1. Phương pháp tổng hợp

Sau \(m\) lần thêm, dung lượng chỉ tăng tại các mức:

\[
1,2,4,8,\ldots,2^j
\]

Tổng số phần tử được sao chép trong tất cả các lần tăng dung lượng nhỏ hơn:

\[
1+2+4+\cdots+2^{j-1}<2^j
\]

Vì dung lượng cuối cùng \(2^j\) không vượt quá một hằng số nhân với \(m\), tổng số phần tử được sao chép là \(O(m)\). Ngoài ra, có đúng \(m\) lần ghi phần tử mới. Do đó:

\[
C(\sigma)=O(m)
\]

Chi phí khấu hao trên mỗi lần thêm là \(O(1)\), mặc dù lần thêm gây tăng dung lượng có thể tốn \(\Theta(m)\) trong một chuỗi dài \(m\) thao tác.

### 8.2. Phương pháp thế năng

Gọi \(n\) là số phần tử hiện tại và \(C\) là dung lượng. Với mảng bắt đầu rỗng có dung lượng 1 và chỉ thực hiện thao tác thêm, chọn:

\[
\Phi(n,C)=2n-C+1
\]

Thế năng ban đầu bằng 0. Trên các trạng thái đạt được sau khi bắt đầu thêm phần tử, thế năng không âm: khi mảng đầy thì \(n=C\); sau khi tăng dung lượng, \(n=C/2+1\) theo dung lượng mới \(C\), rồi \(n\) tiếp tục tăng đến khi đầy. Trong các trạng thái đó \(2n-C+1\geq0\).

**Trường hợp chưa đầy.** Một lần thêm tốn \(c_i=1\), dung lượng không đổi và kích thước tăng 1. Thế năng tăng:

\[
\Delta\Phi=
[2(n+1)-C+1]-(2n-C+1)=2
\]

Vì vậy:

\[
\hat c_i=1+2=3
\]

**Trường hợp đầy.** Trước thao tác, \(n=C\). Sau khi sao chép và thêm phần tử, kích thước mới là \(n'=C+1\), dung lượng mới là \(C'=2C\). Chi phí thực tế là \(C+1\). Thế năng thay đổi:

\[
\begin{aligned}
\Delta\Phi
&=[2(C+1)-2C+1]-[2C-C+1]\\
&=3-(C+1)\\
&=2-C
\end{aligned}
\]

Do đó:

\[
\hat c_i=(C+1)+(2-C)=3
\]

Trong cả hai trường hợp, chi phí khấu hao của một lần thêm không vượt quá 3. Theo công thức tổng thế năng, tổng chi phí thực tế của \(m\) lần thêm không vượt quá \(3m\). Như vậy, APPEND có chi phí khấu hao \(O(1)\).

Phân tích này giả định chi phí cấp phát vùng nhớ mới không lớn hơn một hằng số nhân với dung lượng mới, hoặc chi phí cấp phát được mô hình hóa riêng. Nếu hệ thống có chính sách cấp phát, khởi tạo hoặc thu hồi khác, cần đưa chi phí đó vào mô hình. Kết luận trên mô tả chi phí sao chép và ghi phần tử của mảng động theo mô hình đã nêu.

## 9. So sánh ba phương pháp

| Phương pháp | Cách lập luận | Điểm thuận tiện |
|---|---|---|
| Tổng hợp | Chặn trực tiếp tổng chi phí của cả chuỗi | Ngắn gọn khi đếm được tổng số sự kiện |
| Ghi công | Phân bổ chi phí khấu hao và tích lũy tín dụng | Dễ giải thích thao tác nào trả trước cho thao tác nào |
| Thế năng | Dùng hàm trạng thái để biểu diễn tín dụng tích lũy | Có công thức tổng rõ ràng, linh hoạt cho trạng thái phức tạp |

Ba phương pháp có thể chứng minh cùng một kết quả. Chúng khác nhau ở cách tổ chức lập luận, không phải ở loại bảo đảm cuối cùng. Khi chọn phương pháp, hãy ưu tiên cách làm cho việc kiểm tra cận tổng và trạng thái ban đầu rõ ràng nhất.

## 10. Cách xây dựng một chứng minh khấu hao

Một chứng minh hoàn chỉnh nên làm rõ các bước:

1. **Xác định chuỗi thao tác.** Nêu số thao tác \(m\), những thao tác được phép và điều kiện hợp lệ của chuỗi.
2. **Chọn mô hình chi phí.** Xác định một lần thêm, xóa, so sánh, sao chép hoặc lật bit được tính như thế nào.
3. **Nêu trạng thái ban đầu.** Ví dụ ngăn xếp rỗng, bộ đếm bằng 0 hoặc mảng rỗng có dung lượng 1.
4. **Xác định thao tác đắt tiền.** Tìm thao tác có thể có chi phí lớn trong một bước.
5. **Tìm nguồn bù chi phí.** Chỉ ra vì sao thao tác đắt không thể xảy ra thường xuyên hoặc vì sao các thao tác trước đã tích lũy tín dụng.
6. **Chứng minh cận cho mọi tiền tố.** Trong phương pháp ghi công, tín dụng phải không âm sau mọi tiền tố. Trong phương pháp thế năng, thế năng phải không âm ở mọi trạng thái đạt được.
7. **Cộng chi phí.** Sử dụng bất đẳng thức tổng để suy ra cận theo \(m\).
8. **Diễn giải đúng bảo đảm.** Nêu rõ cận tổng, chi phí khấu hao mỗi thao tác và khả năng một thao tác riêng lẻ vẫn đắt.

Không nên chỉ nói “thao tác đắt hiếm khi xảy ra”. Cần chứng minh số lần xảy ra hoặc lượng công việc đắt được giới hạn như thế nào trong mọi chuỗi hợp lệ.

## 11. Quan hệ với cận xấu nhất và cận trung bình

Giả sử một thao tác có cận xấu nhất \(O(n)\), nhưng phân tích khấu hao cho thấy tổng chi phí của mọi chuỗi \(m\) thao tác từ trạng thái ban đầu đã xác định là \(O(m)\). Hai kết luận không mâu thuẫn:

- Cận xấu nhất của một thao tác trả lời chi phí tối đa của một bước riêng lẻ.
- Cận khấu hao trả lời tổng chi phí của một chuỗi thao tác và mức phân bổ trên mỗi bước.

Một thao tác có thể tốn \(O(n)\) nhưng chỉ xảy ra sau một số lượng thao tác rẻ đã tích lũy đủ điều kiện. Ví dụ, mảng động có thể phải sao chép toàn bộ \(n\) phần tử tại một lần thêm, nhưng các lần tăng dung lượng tiếp theo cần số lần thêm tăng theo cấp số nhân.

Chi phí khấu hao không phải cận trung bình theo xác suất. Nếu mọi chuỗi hợp lệ có tổng chi phí \(O(m)\), ta đã có bảo đảm mạnh mà không cần mô hình xác suất. Ngược lại, nếu chỉ chứng minh kỳ vọng \(O(m)\) dưới một phân phối ngẫu nhiên, không thể tự động kết luận cận khấu hao cho mọi chuỗi.

## 12. Giới hạn và giả định cần công bố

Kết quả phân tích khấu hao phụ thuộc vào mô hình và trạng thái ban đầu. Khi trình bày, cần nêu:

- Cấu trúc dữ liệu bắt đầu ở trạng thái nào và có bao nhiêu phần tử sẵn có.
- Chuỗi thao tác có được phép xóa, đặt lại hoặc thực hiện thao tác đặc biệt nào không.
- Chi phí một thao tác được đo theo phép toán, số phần tử di chuyển, số bit hay tài nguyên khác.
- Dung lượng có tăng gấp đôi, tăng theo hệ số khác hay theo chính sách không cố định.
- Có tính chi phí cấp phát, khởi tạo, giải phóng bộ nhớ hoặc I/O hay không.
- Cận được bảo đảm cho mọi chuỗi hợp lệ hay chỉ cho một loại chuỗi được mô tả.

Ví dụ, chứng minh mảng động chỉ có thao tác thêm không tự động áp dụng cho cấu trúc vừa thêm vừa xóa nếu việc xóa có thể kích hoạt thu nhỏ dung lượng. Muốn hỗ trợ xóa, cần phân tích quy tắc thu nhỏ và chọn hàm thế năng phù hợp để tránh cấp phát và sao chép quá thường xuyên.

Tương tự, nếu một thao tác xử lý phần tử có độ dài biến đổi, chi phí sao chép hoặc so sánh không nhất thiết là hằng số. Phân tích khấu hao có thể vẫn áp dụng, nhưng đơn vị chi phí phải phản ánh kích thước nội dung hoặc cần thêm tham số độ dài.

## 13. Những lỗi thường gặp

- **Gọi chi phí khấu hao là chi phí xấu nhất của từng thao tác.** Một thao tác riêng lẻ vẫn có thể tốn kém.
- **Nhầm khấu hao với kỳ vọng.** Không có phép lấy trung bình theo phân phối xác suất trong định nghĩa cơ bản.
- **Không nêu trạng thái ban đầu.** Các phần tử đã có sẵn có thể tạo ra công việc xóa hoặc xử lý trong chuỗi.
- **Dùng tín dụng âm trong phương pháp ghi công.** Khi tín dụng âm, chứng minh không còn nguồn trả cho thao tác đắt.
- **Chọn thế năng âm ở một trạng thái có thể đạt được.** Khi đó bất đẳng thức tổng có thể không cho cận mong muốn.
- **Cộng các cận xấu nhất riêng lẻ một cách quá lỏng.** Nếu mỗi lần thêm có cận \(O(n)\), cộng trực tiếp có thể cho \(O(m^2)\) dù tổng chi phí thực tế chỉ là \(O(m)\).
- **Quên chi phí thao tác thông thường.** Chỉ đếm phần sao chép mà quên ghi phần tử mới hoặc chi phí điều khiển.
- **Không kiểm tra mọi loại thao tác.** Chứng minh cho PUSH và POP không tự động bao gồm một thao tác khác làm thay đổi trạng thái.
- **Mở rộng kết quả ngoài giả định.** Mảng chỉ thêm phần tử không đại diện cho mảng có cả thêm, xóa và thu nhỏ.

## 14. Bài tập tự luyện

**Bài 1.** Một ngăn xếp bắt đầu rỗng nhận \(m\) thao tác PUSH, POP và MULTIPOP. Mỗi phần tử được thêm chỉ có thể bị xóa một lần. Hãy chứng minh tổng số lần xóa không vượt quá số lần thêm.

**Gợi ý đáp án:** Ghép mỗi lần xóa với phần tử cụ thể đang bị xóa. Phần tử đó phải được thêm trước khi bị xóa và sau khi xóa không còn nằm trong ngăn xếp. Không phần tử nào được ghép với hai lần xóa. Vì vậy số lần xóa không vượt số lần PUSH, và tổng chi phí là \(O(m)\).

**Bài 2.** Với bộ đếm nhị phân, chọn thế năng bằng số bit 1. Nếu một lần tăng làm \(t\) bit 1 ở cuối chuyển thành 0 và một bit 0 chuyển thành 1, hãy tính chi phí thực tế, thay đổi thế năng và chi phí khấu hao.

**Gợi ý đáp án:** Chi phí thực tế là \(t+1\); thay đổi thế năng là \(1-t\). Do đó chi phí khấu hao bằng \((t+1)+(1-t)=2\).

**Bài 3.** Một mảng động bắt đầu rỗng với dung lượng 1 và tăng gấp đôi khi đầy. Vì sao không thể kết luận tổng số phần tử được sao chép sau \(m\) lần thêm là \(O(m^2)\) chỉ bằng cách nhân cận \(O(m)\) của một lần sao chép với \(m\)?

**Gợi ý đáp án:** Cận \(O(m)\) là cận xấu nhất của một lần thêm ở thời điểm gần cuối chuỗi, không phải chi phí của mọi lần thêm. Các lần sao chép xảy ra ở dung lượng 1, 2, 4, 8, ... nên tổng số phần tử được sao chép là một cấp số nhân có tổng nhỏ hơn một hằng số nhân với \(m\). Tổng chi phí sao chép là \(O(m)\).

**Bài 4.** Một hàm thế năng \(\Phi\) thỏa mãn \(\Phi(D)\geq0\) với mọi trạng thái đạt được và \(\Phi(D_0)=0\). Nếu chi phí khấu hao mỗi thao tác không vượt quá 5, hãy suy ra cận tổng chi phí thực tế của \(m\) thao tác.

**Gợi ý đáp án:** Từ công thức tổng:

\[
C(\sigma)=\sum_{i=1}^{m}\hat c_i-\Phi(D_m)
\]

Do \(\Phi(D_m)\geq0\) và mỗi \(\hat c_i\leq5\), ta có \(C(\sigma)\leq5m\). Tổng chi phí thực tế là \(O(m)\), tương ứng chi phí khấu hao \(O(1)\) trên mỗi thao tác.

## Kết luận

Phân tích khấu hao đánh giá một chuỗi thao tác bằng cách kiểm soát tổng chi phí, nhờ đó xử lý được các cấu trúc có một số thao tác riêng lẻ rất đắt nhưng không thể xảy ra thường xuyên. Phương pháp tổng hợp đếm trực tiếp công việc của cả chuỗi; phương pháp ghi công tích lũy tín dụng từ thao tác rẻ; phương pháp thế năng biểu diễn tín dụng bằng một hàm của trạng thái. Cả ba đều cần nêu rõ mô hình chi phí, trạng thái ban đầu và chứng minh cận cho mọi chuỗi hợp lệ. Kết quả khấu hao cung cấp bảo đảm tổng thể, trong khi vẫn cho phép một thao tác riêng lẻ có chi phí xấu nhất lớn.
