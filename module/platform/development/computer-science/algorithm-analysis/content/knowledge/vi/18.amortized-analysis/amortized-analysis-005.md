# Ngăn xếp có thao tác lấy nhiều phần tử (multipop) và đếm vòng đời phần tử

Trong ngăn xếp, thao tác push thêm một phần tử lên đỉnh, còn pop lấy một phần tử ở đỉnh ra. Hai thao tác này thường có chi phí \(O(1)\). Một thao tác mở rộng là multipop(k), lấy tối đa \(k\) phần tử khỏi ngăn xếp. Nếu ngăn xếp đang có nhiều phần tử, một lần multipop có thể tốn thời gian tuyến tính theo số phần tử bị lấy ra. Vì vậy, cận xấu nhất của một thao tác riêng lẻ có thể là \(O(n)\).

Tuy nhiên, không thể thực hiện một multipop tốn \(O(n)\) lặp lại tùy ý mà không có thao tác push tạo thêm phần tử. Mỗi phần tử được push vào ngăn xếp chỉ có thể bị lấy ra một lần trong vòng đời đó. Đếm số lần một phần tử được tạo, tồn tại và bị loại bỏ cho thấy tổng chi phí của một chuỗi \(m\) thao tác là \(O(m)\), nếu ngăn xếp ban đầu rỗng. Đây là một ví dụ điển hình của phân tích khấu hao: một thao tác có thể đắt, nhưng tổng chi phí của cả chuỗi bị chặn tuyến tính.

Bài học thuộc chương **Phân tích khấu hao** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Mô hình hóa push, pop và multipop cùng chi phí thực tế của chúng.
- Giải thích vì sao cận xấu nhất của multipop không đại diện cho chi phí mỗi thao tác trong cả chuỗi.
- Chứng minh tổng chi phí bằng phương pháp tổng hợp thông qua vòng đời phần tử.
- Dùng phương pháp kế toán để gán tín dụng cho từng phần tử.
- Dùng phương pháp thế năng với thế năng bằng kích thước ngăn xếp.
- Phân biệt phân tích khấu hao với phân tích trung bình theo xác suất.
- Mở rộng lập luận khi ngăn xếp có phần tử ban đầu hoặc dùng mảng động.

## 1. Ngăn xếp và các thao tác

Ngăn xếp (stack) là cấu trúc dữ liệu theo nguyên tắc vào sau, ra trước (Last In, First Out — LIFO). Phần tử được thêm gần nhất sẽ là phần tử được lấy ra trước.

Các thao tác cơ bản:

- **push(x):** thêm phần tử \(x\) lên đỉnh ngăn xếp.
- **pop():** lấy và loại bỏ phần tử ở đỉnh.
- **top():** đọc phần tử ở đỉnh nhưng không loại bỏ.
- **multipop(k):** lấy và loại bỏ tối đa \(k\) phần tử ở đỉnh.

Giả sử mỗi lần đọc, ghi hoặc loại bỏ một phần tử có chi phí hằng số. Khi đó:

| Thao tác | Số phần tử bị loại bỏ | Chi phí thực tế |
|---|---:|---:|
| push | 0 | \(\Theta(1)\) |
| pop khi không rỗng | 1 | \(\Theta(1)\) |
| pop khi rỗng | 0 | \(\Theta(1)\) nếu trả về lỗi hoặc trạng thái rỗng |
| multipop(k) | \(t=\min(k,s)\) | \(\Theta(1+t)\) |
| top | 0 | \(\Theta(1)\) |

Trong bảng, \(s\) là số phần tử đang có trước thao tác. Ta dùng \(1+t\) cho multipop để tính cả chi phí gọi và kiểm tra điều kiện kết thúc, ngay cả khi không có phần tử nào bị lấy ra.

## 2. Mã giả của multipop

Một cài đặt đơn giản:

~~~text
MULTIPOP(S, k):
    count = 0
    while count < k and S is not empty:
        POP(S)
        count = count + 1
    return count
~~~

Nếu trước thao tác có \(s\) phần tử, số vòng lặp là:

\[
t=\min(k,s)
\]

Mỗi vòng lặp loại bỏ một phần tử, nên:

\[
T_{\text{multipop}}(s,k)=\Theta(1+\min(k,s))
\]

Nếu \(k\) lớn hơn hoặc bằng kích thước ngăn xếp, thao tác lấy hết ngăn xếp và tốn \(\Theta(s)\). Vì \(s\) có thể bằng \(n\), cận xấu nhất của một multipop là \(O(n)\).

### 2.1. Vì sao không thể luôn lấy k phần tử?

Multipop chỉ lấy tối đa \(k\) phần tử. Nếu ngăn xếp chỉ có 3 phần tử mà gọi multipop(100), thuật toán chỉ loại bỏ 3 phần tử rồi dừng. Nó không thể thực hiện 100 lần pop thành công.

Do đó, chi phí phải được tính theo số phần tử thực sự bị loại bỏ, không chỉ theo tham số \(k\):

\[
t=\min(k,s)
\]

Điều kiện này rất quan trọng khi chứng minh tổng chi phí của một chuỗi thao tác.

## 3. Phân tích từng thao tác theo trường hợp xấu nhất

Giả sử ngăn xếp có thể chứa tối đa \(n\) phần tử. Khi đó:

- push tốn \(O(1)\).
- pop tốn \(O(1)\).
- multipop có thể tốn \(O(n)\).

Nếu có \(m\) thao tác và ta chỉ nhân số thao tác với cận xấu nhất lớn nhất \(O(n)\), ta thu được cận thô:

\[
O(mn)
\]

Cận này đúng nhưng có thể rất lỏng. Nó giả định mọi thao tác đều có thể lấy ra \(n\) phần tử, trong khi mỗi lần lấy ra lại làm ngăn xếp nhỏ đi. Để một multipop sau đó lấy được nhiều phần tử, chương trình phải push thêm phần tử vào trước.

Ta cần phân tích mối quan hệ giữa các thao tác trong cả chuỗi, thay vì xem mỗi thao tác như một trường hợp độc lập.

## 4. Phương pháp tổng hợp: đếm vòng đời phần tử

Xét một chuỗi \(m\) thao tác trên ngăn xếp ban đầu rỗng. Gọi:

- \(P\): số thao tác push.
- \(Q\): số thao tác pop thông thường lấy thành công một phần tử.
- \(Q_0\): số thao tác pop được gọi khi ngăn xếp rỗng.
- \(R\): tổng số phần tử bị loại bỏ bởi tất cả các thao tác multipop.
- \(M\): số lần gọi multipop.

Mỗi phần tử được đưa vào ngăn xếp bởi một thao tác push. Sau khi bị loại bỏ, phần tử đó không còn nằm trong ngăn xếp và không thể bị pop hoặc multipop lần thứ hai. Nếu cùng một giá trị được push lại sau đó, đó là một lần đưa phần tử mới vào vòng đời ngăn xếp.

Vì ngăn xếp ban đầu rỗng:

\[
Q+R\leq P
\]

Mỗi lần push tạo ra tối đa một lần loại bỏ thành công trong tương lai. Một phần tử có thể vẫn còn trên ngăn xếp khi chuỗi kết thúc, nên bất đẳng thức có thể là nghiêm.

Giả sử:

- Mỗi push có chi phí không vượt hằng số \(c_p\).
- Mỗi pop thành công có chi phí không vượt \(c_r\).
- Mỗi lần gọi pop trên ngăn xếp rỗng có chi phí không vượt \(c_e\).
- Mỗi phần tử bị multipop loại bỏ có chi phí không vượt \(c_m\).
- Mỗi lần gọi multipop có thêm chi phí kiểm tra hằng số \(c_0\).

Tổng chi phí bị chặn bởi:

\[
T\leq c_pP+c_rQ+c_eQ_0+c_mR+c_0M
\]

Thay \(Q+R\leq P\):

\[
T\leq c_pP+\max(c_r,c_m)(Q+R)+c_eQ_0+c_0M
\]

\[
T=O(P+Q_0+M)
\]

Vì \(P,Q_0,M\leq m\):

\[
\boxed{T(m)=O(m)}
\]

Nếu mỗi thao tác push, pop hoặc multipop đều có chi phí gọi tối thiểu hằng số và có \(m\) thao tác, tổng chi phí cũng có cận dưới \(\Omega(m)\). Vì vậy, với ngăn xếp ban đầu rỗng và mô hình chi phí nêu trên:

\[
\boxed{T(m)=\Theta(m)}
\]

Đây là kết luận cho toàn bộ chuỗi thao tác. Nó không nói mỗi multipop riêng lẻ là \(O(1)\).

### 4.1. Nếu ngăn xếp ban đầu có sẵn phần tử

Giả sử trước chuỗi thao tác đã có \(n_0\) phần tử. Những phần tử này cũng có thể bị loại bỏ một lần. Khi đó:

\[
Q+R\leq n_0+P
\]

Suy ra:

\[
T(m)=O(m+n_0)
\]

Phần \(n_0\) phản ánh công việc loại bỏ các phần tử đã tồn tại trước khi bắt đầu chuỗi đang phân tích. Nếu tính cả chi phí xây dựng ngăn xếp ban đầu, cần cộng chi phí xây dựng đó riêng.

## 5. Ví dụ đếm vòng đời

Xét chuỗi thao tác:

~~~text
push(A)
push(B)
push(C)
multipop(2)
push(D)
pop()
~~~

Trạng thái ngăn xếp:

| Bước | Thao tác | Trạng thái sau thao tác | Số phần tử bị loại bỏ |
|---:|---|---|---:|
| 1 | push(A) | A | 0 |
| 2 | push(B) | A, B | 0 |
| 3 | push(C) | A, B, C | 0 |
| 4 | multipop(2) | A | 2 |
| 5 | push(D) | A, D | 0 |
| 6 | pop() | A | 1 |

Có 4 lần push, 1 lần multipop và 1 lần pop. Tổng số phần tử bị loại bỏ là 3:

\[
Q+R=1+2=3\leq4=P
\]

Phần tử A vẫn còn trong ngăn xếp ở cuối chuỗi. B, C và D mỗi phần tử chỉ bị loại bỏ một lần. Multipop đã tốn thời gian để lấy hai phần tử, nhưng không tạo ra công việc có thể lặp lại trên cùng các phần tử đã bị lấy.

## 6. Vì sao cận xấu nhất không thể lặp lại tùy ý?

Một multipop có thể lấy hết \(n\) phần tử và tốn \(\Theta(n)\). Nhưng sau thao tác đó, ngăn xếp rỗng. Muốn có thêm một multipop tốn \(\Theta(n)\), chuỗi phải thực hiện khoảng \(n\) lần push để nạp lại phần tử.

Ví dụ:

~~~text
repeat r times:
    push n elements
    multipop(n)
~~~

Mỗi vòng gồm \(n\) lần push và một multipop lấy \(n\) phần tử. Chi phí vòng là \(\Theta(n)\), nhưng số thao tác cũng là \(n+1\). Qua \(r\) vòng:

\[
T=\Theta(rn),\qquad m=r(n+1)
\]

Do đó:

\[
T=\Theta(m)
\]

Không có mâu thuẫn giữa việc một multipop tốn tuyến tính theo kích thước ngăn xếp và việc tổng chi phí của chuỗi thao tác là tuyến tính theo số thao tác.

## 7. Phương pháp kế toán: lưu tín dụng trên từng phần tử

Phương pháp kế toán (accounting method) gán một khoản phí khấu hao cho mỗi thao tác. Phí khấu hao có thể lớn hơn hoặc nhỏ hơn chi phí thực tế của thao tác. Phần chưa dùng được giữ làm tín dụng để thanh toán công việc tương lai.

Ta chọn cách tính:

- Mỗi push được tính phí khấu hao 2 đơn vị.
- Một đơn vị trả cho chi phí thực tế của push.
- Một đơn vị còn lại được lưu trên phần tử vừa push.
- Khi pop hoặc multipop loại bỏ phần tử, dùng tín dụng gắn với phần tử đó để trả chi phí loại bỏ.
- Mỗi lần gọi multipop còn có một khoản chi phí kiểm tra hằng số; có thể tính khoản này trực tiếp cho lần gọi.

Mỗi phần tử trong ngăn xếp luôn mang một tín dụng chưa dùng. Khi phần tử bị loại bỏ, tín dụng được dùng đúng một lần. Vì phần tử không thể bị loại bỏ lần thứ hai trong cùng vòng đời, tổng tín dụng không bao giờ âm.

Với \(P\) lần push, \(M\) lần multipop và \(Q_0\) lần pop trên ngăn xếp rỗng, tổng phí khấu hao không vượt:

\[
2P+M+Q_0
\]

Vì tất cả các số lượng này đều không vượt \(m\):

\[
T(m)=O(m)
\]

### 7.1. Trực giác về tín dụng

Một thao tác push trả trước một phần chi phí của lần loại bỏ trong tương lai. Khi multipop lấy nhiều phần tử, nó không cần thu một khoản lớn mới cho từng phần tử; mỗi phần tử đã có tín dụng riêng.

Tín dụng là công cụ chứng minh, không phải yêu cầu chương trình phải lưu một số dư tiền thật. Điều cần bảo đảm là tổng phí đã thu luôn đủ thanh toán tổng chi phí thực tế.

## 8. Phương pháp thế năng

Phương pháp thế năng (potential method) gán cho cấu trúc dữ liệu một giá trị không âm, gọi là thế năng. Thế năng biểu diễn lượng công việc tiềm tàng đã được tích lũy và có thể dùng để thanh toán thao tác tương lai.

Với ngăn xếp, lựa chọn tự nhiên là kích thước hiện tại:

\[
\Phi(D)=|D|
\]

Trong đó \(D\) là trạng thái ngăn xếp. Thế năng luôn không âm:

\[
\Phi(D)\geq0
\]

Gọi:

- \(c_i\): chi phí thực tế của thao tác thứ \(i\).
- \(\Phi_i\): thế năng sau thao tác thứ \(i\).
- \(\Phi_{i-1}\): thế năng trước thao tác thứ \(i\).

Chi phí khấu hao của thao tác:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

Nếu thao tác làm ngăn xếp lớn hơn, thế năng tăng và chi phí khấu hao cao hơn chi phí thực tế. Nếu thao tác làm ngăn xếp nhỏ đi, thế năng giảm và có thể bù cho chi phí thực tế.

### 8.1. Push

Giả sử push có chi phí thực tế \(c_i=1\). Kích thước ngăn xếp tăng một:

\[
\Delta\Phi=+1
\]

Do đó:

\[
\hat c_{\text{push}}=1+1=2
\]

Chi phí khấu hao là hằng số.

### 8.2. Pop

Khi ngăn xếp không rỗng, pop có chi phí thực tế \(c_i=1\) và làm kích thước giảm một:

\[
\Delta\Phi=-1
\]

Vì vậy:

\[
\hat c_{\text{pop}}=1-1=0
\]

Nếu pop trên ngăn xếp rỗng chỉ kiểm tra rồi trả về trạng thái rỗng, thế năng không đổi và chi phí khấu hao bằng chi phí kiểm tra hằng số.

### 8.3. Multipop

Giả sử multipop lấy \(t\) phần tử, với:

\[
t=\min(k,|D|)
\]

Chi phí thực tế gồm chi phí gọi và kiểm tra hằng số cộng chi phí loại bỏ từng phần tử:

\[
c_{\text{multipop}}=1+t
\]

Thế năng giảm đúng \(t\):

\[
\Delta\Phi=-t
\]

Do đó:

\[
\hat c_{\text{multipop}}
=(1+t)-t=1
\]

Chi phí khấu hao của multipop là hằng số, bất kể nó lấy 0, 1 hay nhiều phần tử. Phần chi phí loại bỏ \(t\) phần tử được bù bằng lượng thế năng đã tích lũy khi các phần tử đó được push vào.

### 8.4. Tổng chi phí của chuỗi

Cộng chi phí khấu hao của \(m\) thao tác:

\[
\sum_{i=1}^{m}\hat c_i
=\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0
\]

Sắp xếp lại:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i+\Phi_0-\Phi_m
\]

Vì \(\Phi_m\geq0\):

\[
\sum_{i=1}^{m}c_i
\leq\sum_{i=1}^{m}\hat c_i+\Phi_0
\]

Nếu ngăn xếp ban đầu rỗng thì \(\Phi_0=0\). Mỗi thao tác có chi phí khấu hao không quá hằng số, nên:

\[
\boxed{\sum_{i=1}^{m}c_i=O(m)}
\]

Nếu ngăn xếp ban đầu có \(n_0\) phần tử, \(\Phi_0=n_0\), và cận trở thành \(O(m+n_0)\).

## 9. Ba cách nhìn về cùng một chứng minh

| Phương pháp | Cách đếm | Điều làm tổng chi phí bị chặn |
|---|---|---|
| Tổng hợp | Đếm số lần push và số phần tử bị loại bỏ | Mỗi phần tử được loại bỏ tối đa một lần |
| Kế toán | Thu phí trước và giữ tín dụng trên phần tử | Tín dụng của phần tử trả cho lần loại bỏ |
| Thế năng | Dùng kích thước ngăn xếp làm thế năng | Push tích lũy thế năng, multipop giải phóng thế năng |

Ba phương pháp cho cùng kết luận \(O(m)\), nhưng nhấn mạnh các khía cạnh khác nhau. Phương pháp tổng hợp thường ngắn nhất cho bài toán đếm vòng đời. Phương pháp kế toán làm rõ cách phân bổ chi phí tương lai. Phương pháp thế năng cho một công thức tổng quát để tính chi phí khấu hao từng thao tác.

## 10. Khấu hao không phải trung bình theo xác suất

Phân tích khấu hao và phân tích trung bình (average-case) đều có thể cho kết luận rằng chi phí mỗi thao tác trong một chuỗi là nhỏ. Nhưng cơ sở của hai kết luận khác nhau.

**Phân tích trung bình theo xác suất** cần một phân bố xác suất trên đầu vào hoặc trạng thái. Ta tính kỳ vọng:

\[
\mathbb{E}[T]
\]

Kết quả phụ thuộc mô hình xác suất đã chọn.

**Phân tích khấu hao** không cần giả định đầu vào ngẫu nhiên. Ta chứng minh rằng với mọi chuỗi thao tác hợp lệ có độ dài \(m\), tổng chi phí bị chặn:

\[
T_{\text{sequence}}=O(m)
\]

Chuỗi thao tác có thể do đối thủ chọn, miễn là tuân theo quy tắc của cấu trúc dữ liệu. Multipop có thể luôn lấy hết ngăn xếp, nhưng để làm điều đó nhiều lần, chuỗi phải có đủ push để tạo lại phần tử.

Vì vậy, cận khấu hao là bảo đảm cho mọi chuỗi thao tác hợp lệ, không phải kết quả trung bình dựa trên việc giả định người dùng thường gọi multipop với tham số nhỏ.

## 11. Chi phí xấu nhất, khấu hao và chi phí của cả chuỗi

Với multipop trên ngăn xếp có tối đa \(n\) phần tử:

| Đại lượng | Cận |
|---|---|
| Một push | \(O(1)\) |
| Một pop | \(O(1)\) |
| Một multipop riêng lẻ | \(O(n)\) |
| Tổng \(m\) thao tác, ngăn xếp ban đầu rỗng | \(O(m)\) |
| Chi phí khấu hao trên mỗi thao tác | \(O(1)\) |

Không nên thay thế cận của một thao tác bằng cận khấu hao khi ứng dụng cần giới hạn độ trễ tối đa cho từng lời gọi. Một multipop vẫn có thể dừng chương trình trong thời gian tỷ lệ với số phần tử bị lấy ra.

Nếu yêu cầu mỗi thao tác đều phải hoàn thành trong thời gian hằng số, có thể thiết kế API khác, chẳng hạn giới hạn số phần tử lấy ra trong mỗi lần gọi, chia multipop thành các bước nhỏ hoặc xử lý công việc nền. Khi đó ngữ nghĩa và tổng số lần gọi thay đổi, nên cần phân tích lại.

## 12. Vòng đời phần tử và điều kiện áp dụng

Chứng minh dựa trên các điều kiện:

1. Phần tử chỉ vào ngăn xếp qua thao tác push.
2. Một lần loại bỏ lấy phần tử ở đỉnh và loại nó khỏi ngăn xếp.
3. Phần tử đã bị loại bỏ không thể bị loại bỏ lần nữa nếu chưa được push trở lại.
4. Mỗi lần push và mỗi lần loại bỏ một phần tử có chi phí hằng số.
5. Multipop không loại bỏ quá số phần tử hiện có.

Nếu thao tác có thể sao chép, di chuyển hoặc tái chèn nhiều phần tử trong một bước, phải tính chi phí và vòng đời mới. Nếu hủy một phần tử kích hoạt công việc phụ đắt đỏ, chẳng hạn giải phóng một cấu trúc con lớn, chi phí loại bỏ không còn là hằng số và cần được phân tích riêng.

Một phần tử có thể có cùng giá trị nhiều lần trong ngăn xếp. Điều được đếm là từng lần push cụ thể, không phải giá trị logic. Hai lần push giá trị A tạo ra hai lần xuất hiện độc lập và mỗi lần có thể bị loại bỏ một lần.

## 13. Ngăn xếp cài bằng mảng động

Trong thực tế, ngăn xếp thường được cài bằng mảng động. Push có thể cần mở rộng mảng khi đầy; một lần mở rộng sao chép \(O(n)\) phần tử. Nếu chỉ phân tích thao tác push theo cận xấu nhất, có thể thấy một push tốn tuyến tính.

Với chiến lược tăng dung lượng theo cấp số nhân, tổng chi phí mở rộng qua \(P\) lần push là \(O(P)\), nên chi phí push khấu hao là \(O(1)\). Đây là một chứng minh khấu hao riêng cho cơ chế tăng dung lượng.

Nếu kết hợp với multipop, cần tính cả hai nguồn chi phí:

- Chi phí loại bỏ từng phần tử trong multipop.
- Chi phí sao chép khi mảng mở rộng hoặc thu nhỏ.

Không nên dùng riêng thế năng kích thước ngăn xếp \(\Phi=|S|\) để chứng minh chi phí mở rộng mảng động. Thế năng đó thanh toán chi phí loại bỏ phần tử, nhưng không nhất thiết tích lũy đủ tín dụng để trả cho việc sao chép toàn bộ mảng khi tăng dung lượng. Cần một hàm thế năng hoặc phân tích kế toán khác cho dung lượng và số phần tử đang lưu.

Nếu mảng động còn tự thu nhỏ sau khi multipop làm số phần tử giảm, việc chọn ngưỡng thu nhỏ phải tránh tăng giảm dung lượng liên tục quanh cùng một ngưỡng. Một chính sách có khoảng cách giữa ngưỡng tăng và ngưỡng giảm (hysteresis) thường được dùng để chứng minh chi phí tái cấp phát khấu hao hằng số.

## 14. Biến thể: multipop có giới hạn

Một API có thể giới hạn mỗi lần chỉ lấy tối đa \(K\) phần tử, với \(K\) là hằng số:

\[
t=\min(K,|S|)
\]

Khi đó một thao tác riêng lẻ có chi phí \(O(K)=O(1)\). Tuy nhiên, nếu \(K\) là tham số đầu vào và không bị chặn bởi hằng số, cận vẫn phụ thuộc \(K\).

Giới hạn này có thể hữu ích trong hệ thống tương tác hoặc xử lý theo từng lát thời gian, nơi cần giới hạn độ trễ của một lần gọi. Phân tích khấu hao vẫn có ích để chặn tổng công việc qua nhiều lần gọi, nhưng giờ đây cận xấu nhất từng thao tác cũng đã được giới hạn theo \(K\).

## 15. Ví dụ tính chi phí bằng thế năng

Xét chuỗi:

~~~text
push(A)
push(B)
push(C)
multipop(2)
push(D)
pop()
~~~

Chọn \(\Phi=|S|\), chi phí thực tế của push và pop là 1, chi phí multipop lấy \(t\) phần tử là \(1+t\).

| Thao tác | Kích thước trước | Kích thước sau | Chi phí thực tế \(c_i\) | \(\Delta\Phi\) | Chi phí khấu hao \(\hat c_i\) |
|---|---:|---:|---:|---:|---:|
| push(A) | 0 | 1 | 1 | +1 | 2 |
| push(B) | 1 | 2 | 1 | +1 | 2 |
| push(C) | 2 | 3 | 1 | +1 | 2 |
| multipop(2) | 3 | 1 | 3 | -2 | 1 |
| push(D) | 1 | 2 | 1 | +1 | 2 |
| pop() | 2 | 1 | 1 | -1 | 0 |

Tổng chi phí thực tế:

\[
1+1+1+3+1+1=8
\]

Tổng chi phí khấu hao:

\[
2+2+2+1+2+0=9
\]

Thế năng ban đầu bằng 0, thế năng cuối bằng 1. Theo đẳng thức:

\[
\sum c_i=\sum\hat c_i+\Phi_0-\Phi_m=9+0-1=8
\]

Tổng chi phí thực tế bằng 8, không vượt tổng chi phí khấu hao. Một phần chi phí đã được tính trước khi phần tử bị loại bỏ.

## 16. Mở rộng sang hàng đợi hoặc cấu trúc có vòng đời phần tử

Ý tưởng đếm vòng đời không chỉ áp dụng cho ngăn xếp:

- Trong hàng đợi, mỗi phần tử được enqueue một lần và dequeue tối đa một lần.
- Trong hàng đợi hai đầu, mỗi lần thêm tạo ra một phần tử có thể bị loại khỏi một đầu.
- Trong thuật toán duyệt đồ thị, một đỉnh được đánh dấu để tránh đưa vào hàng đợi nhiều lần.
- Trong bộ đệm sự kiện, mỗi sự kiện được tạo, xử lý và loại bỏ theo vòng đời xác định.

Khi có thể chứng minh mỗi đối tượng chỉ chịu một số lần thao tác đắt bị chặn bởi hằng số, tổng chi phí của chuỗi có thể được chặn bằng số đối tượng được tạo cộng số thao tác cơ bản.

Tuy nhiên, không phải mọi cấu trúc đều có quy tắc “mỗi phần tử bị xóa tối đa một lần”. Một phần tử có thể được di chuyển hoặc cập nhật nhiều lần. Khi đó cần tìm một đại lượng khác để đo công việc tích lũy, chẳng hạn số lần thay đổi trạng thái, chiều cao cây, dung lượng chưa dùng hoặc số mục được lưu.

## 17. Cách xây dựng chứng minh khấu hao cho thao tác nhiều phần tử

Khi gặp một thao tác có thể xử lý nhiều phần tử, hãy làm theo quy trình:

1. Viết chi phí thực tế theo số phần tử được xử lý, ví dụ \(c_i=1+t_i\).
2. Xác định điều kiện làm số phần tử có thể bị xử lý ở lần sau.
3. Chọn đơn vị được đếm: phần tử, nút, cạnh, tín dụng hoặc dung lượng.
4. Tìm giới hạn số lần mỗi đơn vị có thể chịu chi phí đắt.
5. Cộng tổng chi phí qua chuỗi thao tác.
6. Nếu dùng phương pháp kế toán, chứng minh tín dụng không âm.
7. Nếu dùng phương pháp thế năng, chọn hàm không âm và tính \(\Delta\Phi\) cho từng loại thao tác.
8. Phân biệt cận tổng chuỗi với cận xấu nhất của một thao tác.
9. Kiểm tra các giả định về trạng thái ban đầu và chi phí xử lý một phần tử.
10. Nếu cấu trúc có cấp phát hoặc tái cấp phát, phân tích nguồn chi phí đó riêng.

Với multipop, đơn vị tự nhiên là từng lần push: mỗi lần push tạo một phần tử có thể bị loại bỏ tối đa một lần. Đây là lý do phương pháp tổng hợp rất ngắn gọn cho bài toán này.

## 18. Những lỗi thường gặp

- **Nhân số thao tác với cận xấu nhất của multipop.** Cận \(O(mn)\) bỏ qua việc mỗi lần lấy phần tử làm ngăn xếp nhỏ đi.
- **Dùng tham số \(k\) thay cho số phần tử thực sự bị lấy.** Chi phí phụ thuộc \(t=\min(k,|S|)\).
- **Quên các phần tử ban đầu.** Nếu ngăn xếp không rỗng lúc bắt đầu, tổng số phần tử có thể bị loại bỏ còn phụ thuộc kích thước ban đầu.
- **Cho rằng một giá trị chỉ được push một lần.** Điều cần thiết là mỗi lần push cụ thể tạo một lần xuất hiện có vòng đời riêng.
- **Nhầm cận khấu hao với cận xấu nhất từng thao tác.** Một multipop vẫn có thể tốn \(O(n)\).
- **Gọi khấu hao là trung bình xác suất.** Chứng minh khấu hao không cần phân bố xác suất trên chuỗi thao tác.
- **Chọn thế năng không phù hợp.** Kích thước ngăn xếp thanh toán chi phí loại bỏ phần tử, nhưng không tự động thanh toán mọi chi phí tái cấp phát mảng.
- **Bỏ qua chi phí kiểm tra khi ngăn xếp rỗng.** Mỗi lần gọi vẫn có thể tốn hằng số dù không lấy được phần tử.
- **Giả định hủy phần tử luôn hằng số.** Nếu hủy đối tượng kích hoạt công việc phụ, cần cộng chi phí đó.
- **Không nêu trạng thái ban đầu.** Cận \(O(m)\) cần ngăn xếp rỗng hoặc phải cộng thêm \(O(n_0)\).

## 19. Bài tập tự luyện

**Bài 1.** Một chuỗi có \(m\) thao tác trên ngăn xếp ban đầu rỗng. Có \(P\) lần push và tổng cộng \(R\) phần tử bị loại bởi mọi lần pop và multipop. Hãy chứng minh \(R\leq P\).

**Gợi ý đáp án:** Mỗi phần tử bị loại phải được tạo bởi một lần push trước đó. Một lần push chỉ tạo một lần xuất hiện trong ngăn xếp, và lần xuất hiện đó chỉ có thể bị loại một lần. Ghép mỗi lần loại bỏ với lần push đã tạo phần tử tương ứng, ta được một ánh xạ một-một vào tập các lần push; do đó \(R\leq P\).

**Bài 2.** Nếu ngăn xếp ban đầu có \(n_0\) phần tử, cận tổng chi phí của \(m\) thao tác push, pop và multipop thay đổi thế nào?

**Gợi ý đáp án:** Tổng số phần tử bị loại bỏ không vượt \(n_0+P\), vì mỗi phần tử ban đầu hoặc được push trong chuỗi chỉ bị loại một lần. Cộng chi phí gọi của tối đa \(m\) thao tác, tổng là \(O(m+n_0)\).

**Bài 3.** Dùng thế năng \(\Phi(S)=|S|\) để tính chi phí khấu hao của multipop lấy \(t\) phần tử, nếu chi phí thực tế là \(1+t\).

**Gợi ý đáp án:** Thế năng giảm \(t\), nên \(\Delta\Phi=-t\). Chi phí khấu hao là \(\hat c=(1+t)-t=1=O(1)\).

**Bài 4.** Vì sao chứng minh \(\Phi(S)=|S|\) chưa đủ để kết luận push trên mảng động luôn có chi phí khấu hao \(O(1)\)?

**Gợi ý đáp án:** Push có thể làm mảng đầy và kích hoạt cấp phát vùng lớn hơn cùng sao chép nhiều phần tử. Thế năng chỉ bằng kích thước ngăn xếp không nhất thiết tích lũy đủ để trả chi phí sao chép. Cần một hàm thế năng khác có xét dung lượng và số ô đã dùng, hoặc một phân tích khấu hao riêng cho chiến lược tăng dung lượng.

## Kết luận

Multipop có thể tốn \(O(n)\) trong một lần gọi vì nó lấy nhiều phần tử, nhưng mỗi phần tử chỉ có thể bị loại bỏ một lần sau khi được push. Đếm vòng đời phần tử cho thấy tổng số lần loại bỏ không vượt số lần push cộng kích thước ngăn xếp ban đầu, nên chuỗi \(m\) thao tác có tổng chi phí \(O(m+n_0)\). Phương pháp kế toán lưu tín dụng trên từng phần tử; phương pháp thế năng dùng kích thước ngăn xếp để giải thích cách push tích lũy và multipop tiêu thụ công việc đã trả trước. Kết luận khấu hao áp dụng cho tổng chuỗi thao tác hợp lệ, còn cận xấu nhất của một multipop riêng lẻ vẫn có thể tuyến tính.
