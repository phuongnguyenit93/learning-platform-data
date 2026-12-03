# Chi phí khấu hao trên cả chuỗi thao tác

Một cấu trúc dữ liệu có thể thực hiện phần lớn thao tác rất nhanh nhưng thỉnh thoảng phải làm một công việc lớn. Ví dụ, thêm một phần tử vào cuối mảng động thường chỉ ghi vào ô kế tiếp, nhưng khi mảng đầy, chương trình phải cấp phát vùng nhớ mới và sao chép toàn bộ phần tử cũ. Nếu chỉ nhìn lần thêm đắt nhất, ta có thể đánh giá quá bi quan; nếu chỉ nhìn thao tác thông thường, ta có thể đánh giá quá lạc quan.

**Phân tích khấu hao** (amortized analysis) giải quyết vấn đề này bằng cách xét tổng chi phí của cả một chuỗi thao tác. Ta chứng minh rằng dù một vài thao tác riêng lẻ có thể đắt, tổng chi phí của mọi chuỗi hợp lệ có độ dài \(m\) vẫn bị chặn bởi một hàm đủ nhỏ, chẳng hạn \(O(m)\). Khi đó chi phí khấu hao trên mỗi thao tác là \(O(1)\).

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, các loại bảo đảm giúp mô tả chính xác thuật toán hoạt động ra sao khi đầu vào và chuỗi thao tác thay đổi. Bài này trình bày ba phương pháp phân tích khấu hao: phương pháp tổng hợp, phương pháp kế toán và phương pháp thế năng; sau đó áp dụng vào mảng động, ngăn xếp và hàng đợi dùng hai ngăn xếp. Bài cũng phân biệt bảo đảm khấu hao với chi phí trung bình theo xác suất.

Sau bài học, người học có thể:

- Giải thích vì sao cần xét tổng chi phí của một chuỗi thao tác.
- Định nghĩa chi phí khấu hao và phân biệt nó với chi phí của một thao tác riêng lẻ.
- Dùng phương pháp tổng hợp để chặn tổng số thao tác.
- Dùng phương pháp kế toán để phân bổ tín dụng giữa các thao tác.
- Dùng hàm thế năng để chứng minh cận khấu hao.
- Chứng minh thao tác thêm cuối của mảng động có chi phí \(O(1)\) amortized dù có lần tốn \(O(n)\).
- Phân biệt phân tích khấu hao với phân tích average-case và expected cost.

## 1. Chi phí của một thao tác và chi phí của cả chuỗi

Giả sử cấu trúc dữ liệu bắt đầu ở trạng thái ban đầu \(D_0\), rồi thực hiện một chuỗi \(m\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Gọi \(c_i\) là chi phí thực tế (actual cost) của thao tác thứ \(i\). Tổng chi phí của chuỗi là:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Chi phí thực tế có thể đo bằng số phép ghi, số lần sao chép, số phép so sánh, số lần cập nhật con trỏ hoặc một mô hình đơn vị phù hợp. Điều quan trọng là dùng cùng một mô hình nhất quán cho cả chuỗi.

Ta muốn tìm một cận \(C(\sigma)\le g(m)\) đúng với mọi chuỗi thao tác hợp lệ có độ dài \(m\). Chi phí khấu hao trung bình trên mỗi thao tác được chặn bởi:

\[
\frac{C(\sigma)}{m}\le\frac{g(m)}{m}.
\]

Nếu \(g(m)=O(m)\), chi phí khấu hao trên mỗi thao tác là \(O(1)\).

Một thao tác riêng lẻ vẫn có thể tốn \(O(n)\). Bảo đảm khấu hao nói rằng các thao tác đắt không xảy ra quá thường xuyên so với các thao tác rẻ trong bất kỳ chuỗi hợp lệ nào. Ta phân tích sự cân bằng này thay vì giả định mọi thao tác có cùng chi phí.

## 2. Khái niệm chi phí khấu hao

Gọi \(\hat c_i\) là chi phí khấu hao được gán cho thao tác \(op_i\). Một cách chứng minh hợp lệ cần bảo đảm:

\[
\sum_{i=1}^{m}\hat c_i
\ge
\sum_{i=1}^{m}c_i
\]

cho mọi chuỗi thao tác hợp lệ. Nếu mỗi \(\hat c_i\) được chặn bởi một hằng số \(k\), ta có:

\[
C(\sigma)\le\sum_{i=1}^{m}\hat c_i
\le km=O(m).
\]

Do đó, chi phí khấu hao trên mỗi thao tác là \(O(1)\).

Chi phí khấu hao không nhất thiết bằng chi phí thực tế của từng thao tác. Một thao tác rẻ có thể được gán chi phí khấu hao lớn hơn chi phí thực tế; phần chênh lệch được tích lũy để trả cho một thao tác đắt trong tương lai. Tổng số tiền khấu hao phải đủ trả cho tổng chi phí thực tế.

Có ba cách phổ biến để xây dựng chứng minh:

1. **Phương pháp tổng hợp (aggregate method):** trực tiếp chặn tổng chi phí của mọi chuỗi \(m\) thao tác.
2. **Phương pháp kế toán (accounting method):** thu một khoản phí khấu hao ở mỗi thao tác và lưu phần dư thành tín dụng.
3. **Phương pháp thế năng (potential method):** dùng một hàm thế năng mô tả lượng công việc hoặc tín dụng tích lũy trong trạng thái cấu trúc dữ liệu.

Ba phương pháp là các cách nhìn khác nhau về cùng một mục tiêu: chứng minh tổng chi phí của chuỗi được chặn.

## 3. Phương pháp tổng hợp

Phương pháp tổng hợp không cần gán chi phí riêng cho từng thao tác. Ta đếm trực tiếp tổng số công việc trong chuỗi.

Các bước:

1. Chọn một chuỗi gồm \(m\) thao tác hợp lệ.
2. Xác định số lần mỗi loại công việc có thể xuất hiện.
3. Chứng minh tổng chi phí không vượt quá \(g(m)\).
4. Chia cho \(m\) để có cận khấu hao trên mỗi thao tác.

### Ví dụ: ngăn xếp có thao tác multipop

Xét ngăn xếp hỗ trợ:

- **push(x):** thêm một phần tử lên đỉnh.
- **pop():** lấy và xóa phần tử trên đỉnh nếu ngăn xếp không rỗng.
- **multipop(k):** lấy tối đa \(k\) phần tử từ đỉnh, dừng khi ngăn xếp rỗng.

Một lời gọi **multipop(k)** có thể lấy \(k\) phần tử, nên chi phí riêng lẻ là \(O(k)\), có thể là \(O(n)\) nếu ngăn xếp đang chứa \(n\) phần tử.

Tuy nhiên, xét cả chuỗi \(m\) thao tác bắt đầu từ ngăn xếp rỗng:

- Mỗi **push** thêm đúng một phần tử.
- Mỗi phần tử được thêm chỉ có thể bị lấy ra một lần.
- Vì vậy tổng số lần lấy phần tử bởi tất cả **pop** và **multipop** không vượt quá tổng số lần **push**.

Nếu có \(P\) lần **push**, tổng số lần lấy phần tử không vượt quá \(P\). Chi phí của toàn bộ chuỗi bị chặn bởi:

\[
C(\sigma)=O(P+m)=O(m).
\]

Suy ra chi phí khấu hao trên mỗi thao tác là:

\[
\frac{C(\sigma)}m=O(1).
\]

Kết quả không nói rằng mỗi **multipop** đều \(O(1)\). Một lần **multipop** vẫn có thể lấy \(n\) phần tử; nó chỉ được bảo đảm \(O(1)\) amortized khi xét cả chuỗi thao tác.

### Khi nào phương pháp tổng hợp hữu ích?

Phương pháp này đặc biệt tiện khi có thể đếm số lần một phần tử được tạo, di chuyển hoặc xóa. Ví dụ, một phần tử trong cấu trúc dữ liệu có thể được chuyển qua nhiều giai đoạn, nhưng mỗi lần chuyển chỉ xảy ra một số hữu hạn lần. Ta đếm tổng số lần chuyển trên mọi phần tử thay vì phân tích riêng từng thao tác.

## 4. Phương pháp kế toán

Phương pháp kế toán gán một khoản phí khấu hao \(\hat c_i\) cho mỗi thao tác. Phần phí lớn hơn chi phí thực tế được giữ lại dưới dạng **tín dụng** (credit) để thanh toán cho các thao tác đắt trong tương lai.

Quy tắc quan trọng là số tín dụng không được âm ở bất kỳ thời điểm nào. Nếu cấu trúc dữ liệu đang thiếu tín dụng, ta chưa chứng minh được rằng các khoản phí đã thu đủ để trả cho chi phí thực tế.

Có thể hình dung mỗi phần tử hoặc mỗi vùng dữ liệu mang theo một số tín dụng. Khi một thao tác đắt xảy ra, ta dùng tín dụng đã tích lũy để trả cho công việc bổ sung.

### Ví dụ: thêm phần tử vào mảng động

Giả sử mảng động bắt đầu với sức chứa 1 và tăng gấp đôi khi đầy. Khi thêm một phần tử:

- Nếu còn chỗ, chi phí thực tế là 1 lần ghi.
- Nếu mảng đầy, phải cấp phát vùng có sức chứa gấp đôi, sao chép \(C\) phần tử cũ và ghi phần tử mới. Chi phí thực tế là \(C+1\).

Ta gán phí khấu hao bằng 3 cho mỗi lần thêm:

- 1 đơn vị trả cho thao tác ghi phần tử mới.
- 2 đơn vị được lưu lại làm tín dụng gắn với phần tử mới.

Khi mảng đầy với \(C\) phần tử, tổng tín dụng đã thu từ \(C\) lần thêm là \(2C\). Các lần mở rộng trước đã dùng tổng cộng \(1+2+4+\cdots+C/2=C-1\) tín dụng. Vì vậy còn \(C+1\) tín dụng, đủ trả \(C\) đơn vị sao chép ở lần mở rộng hiện tại; phần còn lại không âm.

Như vậy, mỗi lần thêm thu phí khấu hao không quá 3 đơn vị, kể cả khi chi phí thực tế của lần đó là \(C+1\). Với \(m\) lần thêm:

\[
C(\sigma)\le3m=O(m).
\]

Do đó, thêm cuối có chi phí \(O(1)\) amortized.

### Tín dụng cần được theo dõi như thế nào?

Một chứng minh kế toán nên trả lời ba câu hỏi:

- Mỗi thao tác thu bao nhiêu phí khấu hao?
- Phần phí dư được lưu ở đâu và trạng thái nào giữ nó?
- Khi thao tác đắt xảy ra, tín dụng nào được dùng và có đủ để trả không?

Nếu không chỉ ra được nguồn tín dụng cụ thể, việc nói “các thao tác trước đã trả trước” chưa phải là một chứng minh hoàn chỉnh.

## 5. Phương pháp thế năng

Phương pháp thế năng gán cho mỗi trạng thái \(D_i\) của cấu trúc dữ liệu một giá trị:

\[
\Phi(D_i),
\]

gọi là thế năng (potential). Thế năng mô tả lượng công việc hoặc tín dụng đã tích lũy trong trạng thái đó.

Chi phí khấu hao của thao tác thứ \(i\) được định nghĩa:

\[
\boxed{
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
}
\]

trong đó:

- \(c_i\) là chi phí thực tế.
- \(\Phi(D_{i-1})\) là thế năng trước thao tác.
- \(\Phi(D_i)\) là thế năng sau thao tác.

Nếu thao tác làm tăng thế năng, chi phí khấu hao lớn hơn chi phí thực tế: ta đang tích lũy tín dụng. Nếu thao tác làm giảm thế năng, chi phí khấu hao nhỏ hơn chi phí thực tế: ta đang dùng phần tích lũy trước đó.

Cộng qua \(m\) thao tác:

\[
\begin{aligned}
\sum_{i=1}^{m}\hat c_i
&=\sum_{i=1}^{m}c_i+
\sum_{i=1}^{m}\left(\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=C(\sigma)+\Phi(D_m)-\Phi(D_0).
\end{aligned}
\]

Các số hạng thế năng ở giữa triệt tiêu nhau. Nếu chọn \(\Phi(D_0)=0\) và bảo đảm \(\Phi(D_i)\ge0\) với mọi trạng thái có thể đạt tới, ta có:

\[
C(\sigma)\le\sum_{i=1}^{m}\hat c_i.
\]

Vì vậy, nếu mỗi chi phí khấu hao được chặn bởi một hằng số, tổng chi phí thực tế là \(O(m)\).

### Ví dụ: ngăn xếp với push, pop và multipop

Chọn thế năng của ngăn xếp là số phần tử đang có:

\[
\Phi(D)=s,
\]

với \(s\) là kích thước ngăn xếp. Thế năng ban đầu bằng 0 và luôn không âm.

Giả sử mỗi lần thêm hoặc lấy một phần tử tốn một đơn vị:

- **push:** chi phí thực tế \(c_i=1\), kích thước tăng 1 nên \(\Delta\Phi=+1\). Chi phí khấu hao là \(2\).
- **pop:** chi phí thực tế \(c_i=1\), kích thước giảm 1 nên \(\Delta\Phi=-1\). Chi phí khấu hao là \(0\).
- **multipop(k):** nếu thực tế lấy \(t\) phần tử, chi phí là \(t\), thế năng giảm \(t\), nên chi phí khấu hao là \(t-t=0\) trong mô hình đếm mỗi lần lấy một phần tử.

Mỗi thao tác có chi phí khấu hao bị chặn bởi hằng số, nên tổng chi phí của chuỗi là \(O(m)\). Một **multipop** có thể tốn nhiều thời gian thực tế, nhưng nó làm giảm thế năng đã tích lũy bởi các lần **push** trước đó.

Nếu mô hình tính thêm một đơn vị cho kiểm tra điều kiện hoặc lời gọi hàm, chi phí khấu hao thay đổi một hằng số; kết luận tiệm cận vẫn giữ nguyên.

## 6. Chứng minh mảng động có thêm cuối O(1) amortized

Xét mảng động có sức chứa \(C\), kích thước logic \(n\), ban đầu \(C=1\), \(n=0\). Khi mảng đầy, sức chứa tăng gấp đôi. Ta dùng phương pháp thế năng để chứng minh.

Chọn:

\[
\Phi(D)=2n-C+1.
\]

Với trạng thái ban đầu \(n=0,C=1\), ta có \(\Phi(D_0)=0\). Với các trạng thái có thể đạt tới trong quá trình chỉ thêm phần tử, thế năng này không âm.

### Trường hợp 1: thêm phần tử khi còn chỗ

Chi phí thực tế là \(c_i=1\). Kích thước tăng từ \(n\) lên \(n+1\), còn sức chứa không đổi:

\[
\Delta\Phi=2(n+1)-C+1-(2n-C+1)=2.
\]

Vì vậy:

\[
\hat c_i=1+2=3.
\]

### Trường hợp 2: mảng đầy và phải mở rộng

Trước thao tác, \(n=C\). Ta sao chép \(C\) phần tử cũ và ghi phần tử mới, nên:

\[
c_i=C+1.
\]

Sau thao tác, kích thước là \(C+1\), sức chứa mới là \(2C\). Thế năng trước và sau:

\[
\Phi_{\text{before}}=2C-C+1=C+1,
\]

\[
\Phi_{\text{after}}=2(C+1)-2C+1=3.
\]

Do đó:

\[
\Delta\Phi=3-(C+1)=2-C.
\]

Chi phí khấu hao:

\[
\hat c_i=(C+1)+(2-C)=3.
\]

Cả hai trường hợp đều có chi phí khấu hao bằng 3. Vì thế, với \(m\) lần thêm:

\[
\sum_{i=1}^{m}\hat c_i=3m.
\]

Thế năng ban đầu bằng 0 và thế năng cuối không âm, nên tổng chi phí thực tế không vượt quá \(3m\). Kết luận:

\[
\boxed{\text{append có chi phí }O(1)\text{ amortized}.}
\]

Một lần thêm gây mở rộng vẫn có thể tốn \(\Theta(n)\) worst-case. Chứng minh khấu hao bảo đảm tổng chi phí của mọi chuỗi \(m\) lần thêm là \(O(m)\), chứ không biến từng lần mở rộng thành hằng số.

## 7. Ví dụ khác: hàng đợi dùng hai ngăn xếp

Có thể cài đặt hàng đợi FIFO bằng hai ngăn xếp:

- **in:** nhận phần tử mới bằng **push**.
- **out:** cung cấp phần tử cũ nhất bằng **pop**.

Khi gọi **dequeue** mà **out** rỗng, chuyển lần lượt mọi phần tử từ **in** sang **out**. Thứ tự bị đảo ngược, nên phần tử được thêm sớm nhất sẽ nằm trên đỉnh **out**.

Một lần chuyển có thể tốn \(O(n)\), vì phải lấy và thêm lại nhiều phần tử. Nhưng mỗi phần tử:

1. Được **push** vào **in** đúng một lần.
2. Được chuyển từ **in** sang **out** nhiều nhất một lần.
3. Được **pop** khỏi **out** đúng một lần nếu được lấy ra.

Vì vậy, trong chuỗi \(m\) thao tác hàng đợi, tổng số lần đẩy và lấy phần tử qua cả hai ngăn xếp là \(O(m)\). Mỗi thao tác hàng đợi có chi phí \(O(1)\) amortized, dù một lần **dequeue** có thể phải chuyển nhiều phần tử và tốn \(O(n)\).

Ví dụ này cho thấy phân tích khấu hao áp dụng cho cả chuỗi thao tác có trạng thái phụ thuộc lẫn nhau, không chỉ cho việc mở rộng mảng.

## 8. Khấu hao khác với average-case và expected cost

Ba khái niệm thường bị nhầm:

| Khái niệm | Cơ sở phân tích | Bảo đảm nói về điều gì? |
|---|---|---|
| Worst-case của một thao tác | Đầu vào hoặc trạng thái bất lợi nhất cho một thao tác | Chi phí lớn nhất của một thao tác riêng lẻ |
| Average-case | Trung bình theo một phân phối đầu vào được chỉ rõ | Chi phí trung bình theo phân phối đó |
| Expected cost | Kỳ vọng của chi phí, thường do thuật toán hoặc đầu vào ngẫu nhiên | Giá trị kỳ vọng dưới mô hình xác suất |
| Amortized cost | Tổng chi phí trên mọi chuỗi thao tác hợp lệ | Chi phí trung bình được bảo đảm trên một chuỗi, không cần giả định xác suất |

Ví dụ, thêm cuối mảng động có:

- Worst-case \(O(n)\) cho một lần thêm khi phải mở rộng.
- Amortized \(O(1)\) trên mọi chuỗi thêm với chiến lược tăng gấp đôi.
- Không cần giả định rằng các lần mở rộng xảy ra ngẫu nhiên hoặc đầu vào có phân phối xác suất nào.

Một bảo đảm amortized có thể áp dụng cho một chuỗi do đối thủ lựa chọn, miễn là chuỗi đó tuân theo các quy tắc của cấu trúc dữ liệu. Đây là điểm khác biệt quan trọng so với average-case dựa trên phân phối đầu vào.

Cũng có thể phân tích expected amortized cost cho thuật toán ngẫu nhiên, nhưng khi đó cần nêu rõ cả mô hình xác suất và cách cộng chi phí qua chuỗi. Không nên dùng từ “trung bình” một cách mơ hồ để thay thế cho các giả định này.

## 9. Chọn phương pháp phân tích nào?

| Phương pháp | Cần xây dựng | Phù hợp khi |
|---|---|---|
| Tổng hợp | Cận cho tổng chi phí của chuỗi | Có thể đếm số lần mỗi phần tử được xử lý hoặc di chuyển |
| Kế toán | Phí khấu hao và quy tắc lưu tín dụng | Có thể gắn chi phí trả trước với phần tử hoặc thao tác |
| Thế năng | Hàm thế năng trên trạng thái và độ biến thiên | Trạng thái có đại lượng đo được như số phần tử, số bit hoặc số mục chưa xử lý |

Các phương pháp có thể cho cùng một kết quả nhưng mức độ thuận tiện khác nhau. Với **multipop**, phương pháp tổng hợp rất trực tiếp vì mỗi phần tử chỉ bị lấy ra một lần. Với mảng động, phương pháp kế toán giải thích rõ tín dụng trả cho sao chép; phương pháp thế năng cho một công thức tổng quát để tính chi phí khấu hao của từng lần thêm.

Khi chọn phương pháp, hãy ưu tiên đại lượng trạng thái có ý nghĩa và dễ chứng minh không âm. Một hàm thế năng quá phức tạp có thể làm chứng minh khó hơn mà không đem lại lợi ích.

## 10. Quy trình chứng minh một cận khấu hao

Khi phân tích một cấu trúc dữ liệu có thao tác đắt xảy ra không thường xuyên, hãy làm theo các bước:

1. **Xác định trạng thái ban đầu.** Cấu trúc rỗng hay đã chứa dữ liệu? Có sức chứa hoặc tín dụng ban đầu không?
2. **Liệt kê thao tác và chi phí thực tế.** Đặc biệt nhận diện thao tác có thể tốn \(O(n)\).
3. **Chọn chuỗi dài \(m\).** Xác định các ràng buộc giữa các thao tác và trạng thái.
4. **Tìm nguyên nhân thao tác đắt hiếm xảy ra.** Ví dụ, mảng chỉ mở rộng khi đầy; một phần tử chỉ được chuyển một lần.
5. **Chọn phương pháp.** Tổng hợp, kế toán hoặc thế năng.
6. **Thiết lập cận.** Chứng minh tổng thực tế không vượt quá tổng phí khấu hao hoặc một hàm \(O(m)\).
7. **Kiểm tra mọi tiền tố của chuỗi nếu dùng tín dụng.** Tín dụng không được âm trước khi thao tác đắt cần sử dụng nó.
8. **Kết luận đúng phạm vi.** Nêu rõ đây là amortized bound; không suy ra mọi thao tác riêng lẻ đều có cùng cận worst-case.
9. **Kiểm tra giả định triển khai.** Hệ số tăng sức chứa, cách thu nhỏ, chi phí sao chép và mô hình thao tác phải khớp với chứng minh.

## 11. Các lỗi thường gặp

**Nói mỗi thao tác đều có chi phí amortized bằng chi phí thực tế.** Một thao tác rẻ có thể được gán phí cao hơn để tích lũy tín dụng; thao tác đắt sau đó dùng phần tích lũy.

**Dùng trung bình xác suất để giải thích amortized.** Phân tích khấu hao không cần phân phối xác suất. Nó chặn tổng chi phí trên mọi chuỗi thao tác hợp lệ.

**Chỉ chứng minh tổng chi phí nhỏ ở một chuỗi ví dụ.** Cần chứng minh cho mọi chuỗi hợp lệ có độ dài \(m\), hoặc cho lớp chuỗi được nêu rõ.

**Để tín dụng âm trong phương pháp kế toán.** Nếu tín dụng âm, chứng minh đã dùng khoản phí chưa thu để trả chi phí. Cần sửa cách phân bổ hoặc tăng phí khấu hao.

**Chọn thế năng âm mà không kiểm soát.** Cách chứng minh chuẩn cần thế năng ban đầu và cận dưới của thế năng được kiểm soát; thường chọn \(\Phi(D_0)=0\) và \(\Phi(D)\ge0\).

**Cho rằng thêm cuối mảng động worst-case là \(O(1)\).** Khi mảng đầy, sao chép có thể tốn \(\Theta(n)\). Bảo đảm \(O(1)\) là amortized trên chuỗi thao tác.

**Quên trạng thái ban đầu.** Một cấu trúc có sẵn phần tử hoặc tín dụng ban đầu có thể làm thay đổi tổng chi phí. Phải tính chi phí khởi tạo hoặc nêu rõ nó được bỏ qua theo mô hình nào.

**Bỏ qua thao tác thu nhỏ.** Nếu mảng động vừa tăng vừa giảm sức chứa, cần phân tích cả hai ngưỡng để tránh hiện tượng cấp phát qua lại liên tục.

## 12. Tự kiểm tra cách hiểu

**Tình huống 1.** Một lần **multipop(k)** lấy 100 phần tử có thể tốn \(O(100)\). Vì sao vẫn có thể nói **multipop** là \(O(1)\) amortized? Vì mỗi phần tử chỉ được **push** một lần và **pop** tối đa một lần, nên tổng số lần lấy phần tử trên cả chuỗi bị chặn bởi số lần **push**.

**Tình huống 2.** Một mảng động tăng gấp đôi. Vì sao tổng số phần tử sao chép sau \(m\) lần thêm là \(O(m)\)? Vì các lần sao chép có kích thước \(1,2,4,\ldots,2^k\); tổng cấp số nhân nhỏ hơn \(2m\).

**Tình huống 3.** Chi phí thực tế của lần thêm làm đầy mảng có thể là bao nhiêu? \(\Theta(n)\), do phải sao chép \(n\) phần tử cũ và ghi phần tử mới.

**Tình huống 4.** Phương pháp kế toán yêu cầu điều gì đối với tín dụng? Tổng tín dụng không được âm tại bất kỳ thời điểm nào; tín dụng tích lũy phải đủ trả cho thao tác đắt khi nó xảy ra.

**Tình huống 5.** Trong phương pháp thế năng, vì sao tổng các biến thiên thế năng triệt tiêu? Vì mỗi trạng thái trung gian xuất hiện một lần với dấu cộng và một lần với dấu trừ khi cộng các thao tác liên tiếp.

**Tình huống 6.** Amortized \(O(1)\) có nghĩa là trung bình theo xác suất không? Không. Đây là bảo đảm trên chuỗi thao tác hợp lệ, không cần giả định phân phối xác suất.

**Tình huống 7.** Hàng đợi dùng hai ngăn xếp có lần **dequeue** nào đó tốn \(O(n)\). Vì sao chi phí amortized vẫn \(O(1)\)? Vì mỗi phần tử chỉ được chuyển từ ngăn xếp nhập sang ngăn xếp xuất tối đa một lần trong toàn bộ vòng đời của nó.

## Kết luận

Phân tích khấu hao đánh giá tổng chi phí của một chuỗi thao tác và phân bổ chi phí đó để tìm cận trên trên mỗi thao tác. Phương pháp tổng hợp đếm trực tiếp tổng công việc; phương pháp kế toán lưu tín dụng từ các thao tác rẻ; phương pháp thế năng đo lượng công việc tích lũy qua trạng thái cấu trúc dữ liệu. Nhờ đó, ta có thể chứng minh thêm cuối mảng động là \(O(1)\) amortized dù một lần resize tốn \(O(n)\), hoặc hàng đợi dùng hai ngăn xếp có lần chuyển nhiều phần tử nhưng vẫn \(O(1)\) amortized. Bảo đảm này áp dụng cho cả chuỗi thao tác hợp lệ và không dựa vào giả định xác suất như average-case.
