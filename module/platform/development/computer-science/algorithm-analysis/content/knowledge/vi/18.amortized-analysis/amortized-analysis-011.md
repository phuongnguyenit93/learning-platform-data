# Phương pháp thế năng và công thức chi phí khấu hao

Một cấu trúc dữ liệu có thể thực hiện những thao tác với chi phí rất khác nhau. Có thao tác chỉ cần vài phép gán, trong khi thao tác khác phải sao chép nhiều phần tử hoặc cập nhật một phần lớn cấu trúc. Để phân tích một chuỗi thao tác, ta cần ghi nhận rằng những thao tác rẻ trước đó có thể đã tạo ra trạng thái thuận lợi hoặc tích lũy đủ “dự trữ” cho công việc đắt về sau.

**Phương pháp thế năng** (potential method) mô hình hóa dự trữ đó bằng một hàm số gán cho mỗi trạng thái của cấu trúc dữ liệu. Khi một thao tác làm thế năng tăng, chi phí khấu hao của nó lớn hơn chi phí thực tế; phần chênh lệch được xem như khoản trả trước. Khi thao tác làm thế năng giảm, chi phí khấu hao có thể nhỏ hơn chi phí thực tế; phần chênh lệch được bù bằng dự trữ đã tích lũy.

Bài học này xây dựng công thức chi phí khấu hao từ trạng thái trước và sau thao tác, chứng minh vì sao các số hạng thế năng triệt tiêu khi cộng cả chuỗi, rồi hướng dẫn cách chọn hàm thế năng. Các ví dụ về ngăn xếp, bộ đếm nhị phân và mảng động cho thấy cách biến trực giác “thao tác đắt được trả bằng công việc đã tích lũy” thành một chứng minh định lượng. Nội dung thuộc phạm vi **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi ta đánh giá thời gian và bộ nhớ của thuật toán theo quy mô đầu vào, mô hình chi phí và chuỗi thao tác.

## 1. Mô hình một chuỗi thao tác

Xét một cấu trúc dữ liệu bắt đầu ở trạng thái \(D_0\). Sau thao tác thứ \(i\), trạng thái trở thành \(D_i\). Một chuỗi gồm \(m\) thao tác có dạng:

\[
D_0\xrightarrow{op_1}D_1
\xrightarrow{op_2}D_2
\cdots
\xrightarrow{op_m}D_m.
\]

Ký hiệu:

- \(c_i\): chi phí thực tế của thao tác \(op_i\).
- \(\Phi(D_i)\): thế năng của cấu trúc dữ liệu sau thao tác thứ \(i\).
- \(\Delta\Phi_i=\Phi(D_i)-\Phi(D_{i-1})\): độ thay đổi thế năng do thao tác thứ \(i\).
- \(\widehat{c_i}\): chi phí khấu hao của thao tác thứ \(i\).

Tổng chi phí thực tế của chuỗi là:

\[
C_m=\sum_{i=1}^{m}c_i.
\]

Mục tiêu là tìm một cận trên cho \(C_m\) theo số thao tác \(m\) và những tham số kích thước thích hợp. Khi tổng chi phí là \(O(m)\), chi phí khấu hao trên mỗi thao tác của chuỗi là \(O(1)\), dù một số \(c_i\) riêng lẻ có thể lớn.

## 2. Định nghĩa chi phí khấu hao

Với mỗi thao tác, định nghĩa:

\[
\boxed{\widehat{c_i}
=c_i+\Phi(D_i)-\Phi(D_{i-1})}
\]

hay:

\[
\widehat{c_i}=c_i+\Delta\Phi_i.
\]

Đây là công thức trung tâm của phương pháp thế năng.

- Nếu \(\Delta\Phi_i>0\), thao tác làm tăng thế năng. Khi đó \(\widehat{c_i}>c_i\): ta tính thêm một khoản vào chi phí khấu hao để ghi nhận phần dự trữ được tạo ra.
- Nếu \(\Delta\Phi_i<0\), thao tác làm giảm thế năng. Khi đó \(\widehat{c_i}<c_i\): thao tác đang sử dụng phần dự trữ đã tích lũy.
- Nếu \(\Delta\Phi_i=0\), chi phí khấu hao bằng chi phí thực tế.

Chi phí khấu hao là đại lượng dùng trong chứng minh, không nhất thiết là thời gian chương trình thực sự chạy hoặc một khoản tiền mà chương trình phải lưu trữ.

## 3. Công thức tổng trên toàn chuỗi

Thay định nghĩa chi phí khấu hao vào tổng:

\[
\begin{aligned}
\sum_{i=1}^{m}\widehat{c_i}
&=\sum_{i=1}^{m}
\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=\sum_{i=1}^{m}c_i
+\sum_{i=1}^{m}\Phi(D_i)
-\sum_{i=1}^{m}\Phi(D_{i-1}).
\end{aligned}
\]

Viết riêng hai tổng thế năng:

\[
\begin{aligned}
\sum_{i=1}^{m}\Phi(D_i)
&=\Phi(D_1)+\Phi(D_2)+\cdots+\Phi(D_m),\\
\sum_{i=1}^{m}\Phi(D_{i-1})
&=\Phi(D_0)+\Phi(D_1)+\cdots+\Phi(D_{m-1}).
\end{aligned}
\]

Các số hạng ở giữa triệt tiêu từng cặp. Chỉ còn thế năng cuối và thế năng đầu:

\[
\boxed{
\sum_{i=1}^{m}\widehat{c_i}
=C_m+\Phi(D_m)-\Phi(D_0)
}
\]

Sắp xếp lại:

\[
\boxed{
C_m=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m)
}
\]

Đây là công thức tổng quát liên hệ tổng chi phí thực tế với tổng chi phí khấu hao. Việc các số hạng ở giữa triệt tiêu được gọi là tổng khử liên tiếp (telescoping sum).

## 4. Định lý cận tổng chi phí

Giả sử hàm thế năng thỏa mãn:

\[
\Phi(D)\ge0
\]

với mọi trạng thái có thể đạt tới, và trạng thái ban đầu có:

\[
\Phi(D_0)=0.
\]

Từ công thức tổng:

\[
C_m=\sum_{i=1}^{m}\widehat{c_i}-\Phi(D_m).
\]

Do \(\Phi(D_m)\ge0\), suy ra:

\[
\boxed{
C_m\le\sum_{i=1}^{m}\widehat{c_i}
}
\]

Nếu tiếp tục chứng minh được:

\[
\widehat{c_i}\le K
\]

cho mọi thao tác hợp lệ, với \(K\) là hằng số, thì:

\[
C_m\le Km=O(m).
\]

Vậy tổng chi phí thực tế của mọi chuỗi \(m\) thao tác là tuyến tính theo \(m\). Đây là cách phương pháp thế năng chuyển một giới hạn trên từng chi phí khấu hao thành giới hạn trên tổng chi phí thực tế.

### 4.1. Trường hợp thế năng ban đầu khác 0

Không phải cấu trúc nào cũng bắt đầu ở trạng thái có thế năng bằng 0. Nếu \(\Phi(D_0)=P_0\) và thế năng cuối vẫn không âm, ta có:

\[
C_m\le\sum_{i=1}^{m}\widehat{c_i}+P_0.
\]

Nếu \(P_0=O(1)\), hoặc được chặn bởi một tham số đầu vào đã biết, ta đưa phần đó vào cận tổng. Không được tự ý bỏ \(\Phi(D_0)\) khi trạng thái ban đầu chứa dữ liệu hoặc dự trữ đáng kể.

### 4.2. Trường hợp thế năng chỉ bị chặn dưới

Điều kiện không âm có thể được thay bằng một cận dưới cố định:

\[
\Phi(D)\ge L.
\]

Khi đó:

\[
C_m\le\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-L.
\]

Ta cũng có thể cộng cùng một hằng số vào mọi giá trị thế năng để đưa cận dưới về 0. Vì công thức chỉ dùng hiệu \(\Phi(D_i)-\Phi(D_{i-1})\), phép dịch này không làm thay đổi chi phí khấu hao.

## 5. Ý nghĩa của thế năng

Hãy hình dung thế năng như một tài khoản dự trữ:

- Thao tác rẻ có thể thu phí khấu hao cao hơn chi phí thực tế và làm tài khoản tăng.
- Thao tác đắt có thể dùng tài khoản đã tích lũy để bù chi phí.
- Tài khoản không được âm nếu ta muốn chứng minh tổng phí khấu hao luôn đủ trả tổng chi phí thực tế.

Thế năng không nhất thiết tương ứng với một vùng nhớ hay một biến trong chương trình. Nó là một hàm toán học của trạng thái cấu trúc dữ liệu. Chọn hàm phù hợp giúp bộc lộ quan hệ giữa những thao tác trong chuỗi.

Một hàm thế năng tốt thường có ba đặc điểm:

1. Có thể tính từ trạng thái hiện tại mà không cần biết toàn bộ lịch sử thao tác.
2. Tăng ở những trạng thái đã tích lũy công việc có thể khiến thao tác sau đắt.
3. Giảm khi cấu trúc thực hiện công việc đã tích lũy, và độ giảm đủ lớn để bù phần chi phí tương ứng.

## 6. Phân biệt chi phí thực tế và chi phí khấu hao

| Đại lượng | Cách xác định | Vai trò |
|---|---|---|
| \(c_i\) | Đếm thao tác thực tế trong lần gọi thứ \(i\) | Mô tả công việc chương trình đã làm |
| \(\Delta\Phi_i\) | Thế năng sau trừ thế năng trước | Đo lượng dự trữ được tạo hoặc sử dụng |
| \(\widehat{c_i}\) | \(c_i+\Delta\Phi_i\) | Phân bổ chi phí cho thao tác trong chứng minh |
| \(C_m\) | \(\sum c_i\) | Tổng chi phí thực tế của chuỗi |
| \(\sum\widehat{c_i}\) | Tổng các chi phí khấu hao | Cận trên cho \(C_m\) khi thế năng đầu/cuối thỏa điều kiện |

Chi phí khấu hao của một thao tác có thể bằng 0 hoặc thậm chí âm trong một số mô hình. Điều đó không có nghĩa thao tác chạy miễn phí hoặc tạo ra thời gian âm. Nó chỉ có nghĩa thao tác đang tiêu thụ nhiều thế năng đã tích lũy hơn chi phí thực tế của riêng nó.

## 7. Ví dụ 1: ngăn xếp với PUSH, POP và MULTIPOP

Xét ngăn xếp bắt đầu rỗng, hỗ trợ:

- PUSH(x): thêm một phần tử, chi phí thực tế 1.
- POP(): lấy một phần tử nếu ngăn xếp không rỗng, chi phí thực tế 1.
- MULTIPOP(k): lấy tối đa \(k\) phần tử; nếu lấy được \(r\) phần tử thì chi phí thực tế là \(r\).

Ta chọn hàm thế năng:

\[
\Phi(D)=\text{số phần tử hiện có trong ngăn xếp}.
\]

Thế năng ban đầu bằng 0 và không bao giờ âm.

### 7.1. PUSH

Một phần tử được thêm vào, nên:

\[
c_i=1,\qquad \Delta\Phi_i=+1.
\]

Chi phí khấu hao:

\[
\widehat{c_i}=1+1=2.
\]

Thao tác PUSH thu 2 đơn vị: một đơn vị trả cho việc thêm phần tử, một đơn vị làm tăng thế năng.

### 7.2. POP

Nếu ngăn xếp không rỗng, một phần tử bị lấy ra:

\[
c_i=1,\qquad \Delta\Phi_i=-1.
\]

Do đó:

\[
\widehat{c_i}=1-1=0.
\]

Nếu ngăn xếp rỗng, thao tác chỉ kiểm tra điều kiện và có chi phí điều khiển hằng số; thế năng không đổi. Phần chi phí này vẫn là \(O(1)\).

### 7.3. MULTIPOP

Giả sử thao tác lấy ra \(r\) phần tử. Khi đó:

\[
c_i=r,\qquad \Delta\Phi_i=-r.
\]

Suy ra:

\[
\widehat{c_i}=r-r=0.
\]

Nếu tính thêm chi phí kiểm tra vòng lặp và trả về, mỗi lời gọi có một khoản \(O(1)\); tổng khoản này trên \(m\) lời gọi là \(O(m)\). Phần chi phí tỷ lệ với số phần tử được lấy ra đã được bù bởi độ giảm thế năng.

### 7.4. Một chuỗi cụ thể

Xét chuỗi:

~~~text
PUSH(a), PUSH(b), PUSH(c), MULTIPOP(2), POP()
~~~

Bỏ qua chi phí điều khiển hằng số và tính chi phí theo số phần tử được thêm/lấy:

| Thao tác | Chi phí thực tế \(c_i\) | Thế năng trước | Thế năng sau | \(\Delta\Phi_i\) | Chi phí khấu hao |
|---|---:|---:|---:|---:|---:|
| PUSH(a) | 1 | 0 | 1 | +1 | 2 |
| PUSH(b) | 1 | 1 | 2 | +1 | 2 |
| PUSH(c) | 1 | 2 | 3 | +1 | 2 |
| MULTIPOP(2) | 2 | 3 | 1 | -2 | 0 |
| POP() | 1 | 1 | 0 | -1 | 0 |
| **Tổng** | **6** |  |  | **-1** | **6** |

Ta có:

\[
C_5=6,\qquad
\sum_{i=1}^{5}\widehat{c_i}=6.
\]

Vì thế năng đầu và cuối đều bằng 0, hai tổng bằng nhau. Trong chuỗi khác, nếu kết thúc khi ngăn xếp còn phần tử, tổng chi phí khấu hao sẽ lớn hơn tổng chi phí thực tế đúng bằng thế năng còn lại.

## 8. Ví dụ 2: bộ đếm nhị phân

Xét bộ đếm nhị phân bắt đầu từ 0. Mỗi thao tác INCREMENT tăng bộ đếm thêm 1. Chi phí thực tế là số bit bị lật.

Ví dụ:

~~~text
0111
  +1
----
1000
~~~

Thao tác này lật bốn bit. Nếu bộ đếm có nhiều bit 1 liên tiếp ở cuối, một lần tăng có thể tốn \(\Theta(\log n)\).

Chọn thế năng:

\[
\Phi(D)=\text{số bit 1 trong biểu diễn nhị phân của }D.
\]

Thế năng luôn không âm và bằng 0 ở trạng thái ban đầu.

Giả sử một lần tăng có \(t\) bit 1 liên tiếp ở cuối. Các bit đó chuyển từ 1 thành 0, còn bit 0 kế tiếp chuyển thành 1. Khi chưa xét trường hợp tràn của bộ đếm độ rộng cố định:

\[
c_i=t+1.
\]

Thế năng giảm \(t\) đơn vị do các bit 1 bị xóa và tăng 1 đơn vị do bit mới thành 1:

\[
\Delta\Phi_i=1-t.
\]

Vì vậy:

\[
\widehat{c_i}
=(t+1)+(1-t)=2.
\]

Mỗi lần tăng có chi phí khấu hao bằng 2 trong mô hình đếm số bit lật. Với \(m\) lần tăng:

\[
C_m\le2m.
\]

Do đó tổng số lần lật bit là \(O(m)\), mặc dù một thao tác riêng lẻ có thể lật nhiều bit.

Nếu dùng bộ đếm độ rộng cố định theo modulo và một thao tác làm tràn từ toàn bit 1 về toàn bit 0, tất cả bit 1 bị xóa và không có bit 0 nào được bật. Khi đó \(c_i=w\), \(\Delta\Phi_i=-w\), nên \(\widehat{c_i}=0\). Cận khấu hao vẫn đúng. Nếu bộ đếm bão hòa ở giá trị cực đại, thao tác tiếp theo không thay đổi bit và có chi phí hằng số theo mô hình.

## 9. Ví dụ 3: mảng động có sức chứa nhân đôi

Xét mảng động bắt đầu với sức chứa \(C=1\), không thực hiện thao tác xóa. Gọi:

- \(n\): số phần tử hiện có.
- \(C\): sức chứa hiện tại.

Khi mảng đầy, cấp phát mảng mới có sức chứa \(2C\), sao chép \(C\) phần tử và ghi phần tử mới. Ta tính chi phí sao chép một phần tử và ghi một phần tử là 1; chi phí cấp phát và đổi tham chiếu được xem là hằng số.

Chọn hàm thế năng:

\[
\boxed{\Phi(D)=2n-C+1.}
\]

Ở trạng thái ban đầu \(n=0,C=1\), ta có \(\Phi=0\). Sau khi mảng được mở rộng, số phần tử ít nhất bằng khoảng một nửa sức chứa mới; trong các trạng thái đạt được, hàm thế năng không âm.

### 9.1. Thêm phần tử không cần mở rộng

Khi \(n<C\), thao tác chỉ ghi phần tử mới:

\[
c_i=1.
\]

Sức chứa không đổi, số phần tử tăng 1:

\[
\Delta\Phi_i
=\left(2(n+1)-C+1\right)
-(2n-C+1)=2.
\]

Do đó:

\[
\widehat{c_i}=1+2=3.
\]

### 9.2. Thêm phần tử làm mảng mở rộng

Trước thao tác, mảng đầy nên \(n=C\). Chi phí sao chép và ghi là:

\[
c_i=C+1.
\]

Sau thao tác, số phần tử là \(C+1\), sức chứa mới là \(2C\). Thế năng mới:

\[
\Phi(D_i)=2(C+1)-2C+1=3.
\]

Thế năng trước thao tác:

\[
\Phi(D_{i-1})=2C-C+1=C+1.
\]

Vì thế:

\[
\Delta\Phi_i=3-(C+1)=2-C.
\]

Chi phí khấu hao:

\[
\widehat{c_i}
=(C+1)+(2-C)=3.
\]

Hai trường hợp đều có chi phí khấu hao không quá 3. Suy ra \(m\) lần thêm có tổng chi phí thực tế \(O(m)\), tức chi phí khấu hao mỗi lần thêm là \(O(1)\). Một lần mở rộng vẫn có worst-case \(\Theta(n)\).

## 10. Cách thiết kế hàm thế năng

Khó khăn chính của phương pháp thế năng thường không nằm ở phép cộng, mà ở việc tìm một hàm \(\Phi\) phù hợp. Có thể bắt đầu bằng cách xác định thao tác đắt và trạng thái nào khiến thao tác đó xảy ra.

### Bước 1: Xác định sự kiện gây chi phí lớn

Ví dụ:

- Mảng đầy khiến phải sao chép phần tử.
- Ngăn xếp có nhiều phần tử khiến MULTIPOP phải lấy ra nhiều nút.
- Bộ đếm có nhiều bit 1 cuối khiến INCREMENT lật nhiều bit.
- Cấu trúc mất cân bằng khiến một thao tác phải đi qua nhiều nút.

### Bước 2: Tìm đại lượng tích lũy trước sự kiện

Hỏi điều gì trong trạng thái cho biết đã có bao nhiêu công việc có thể được trả trước:

- Số phần tử đang có trong ngăn xếp.
- Số bit 1 trong bộ đếm.
- Khoảng chênh giữa số phần tử và sức chứa của mảng.
- Số phần tử nằm ở vị trí chưa thuận lợi hoặc số nút có chiều cao lớn.

### Bước 3: Chọn hướng thay đổi

Thế năng nên tăng sau các thao tác rẻ có khả năng tích lũy công việc tương lai. Nó nên giảm khi thao tác đắt thực hiện công việc đó.

Nếu thao tác đắt không làm thế năng giảm, hàm đang chọn có thể chưa mô tả đúng dự trữ cần thiết.

### Bước 4: Kiểm tra tính bị chặn dưới

Chứng minh:

\[
\Phi(D)\ge0
\]

cho mọi trạng thái hợp lệ, hoặc xác định một cận dưới \(L\). Không chỉ kiểm tra các trạng thái trong ví dụ minh họa; cần kiểm tra mọi trạng thái có thể đạt tới theo quy tắc thao tác.

### Bước 5: Tính chi phí khấu hao từng loại thao tác

Với mỗi loại thao tác, tính:

\[
\widehat{c_i}=c_i+\Delta\Phi_i.
\]

Nếu một loại thao tác vẫn có chi phí khấu hao tăng theo kích thước, hãy xem lại hàm thế năng hoặc chấp nhận rằng cận khấu hao của loại thao tác đó không phải hằng số.

### Bước 6: Cộng và kết luận

Dùng công thức tổng:

\[
C_m=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m).
\]

Thay các cận đã chứng minh và xử lý đúng thế năng đầu-cuối. Đây là bước biến các tính toán cục bộ thành bảo đảm cho cả chuỗi.

## 11. Bảng kiểm tra một hàm thế năng

| Điều cần kiểm tra | Câu hỏi | Hệ quả nếu không đạt |
|---|---|---|
| Phụ thuộc trạng thái | Có tính được từ trạng thái hiện tại không? | Không phải hàm thế năng trạng thái theo mô hình đang dùng |
| Giá trị ban đầu | \(\Phi(D_0)\) bằng bao nhiêu? | Phải giữ khoản này trong cận tổng |
| Cận dưới | Có \(\Phi(D)\ge L\) với mọi trạng thái không? | Không thể bỏ thế năng cuối nếu chưa có cận thay thế |
| Thao tác rẻ | Thao tác nào làm thế năng tăng? | Có thể chưa tích lũy đủ dự trữ |
| Thao tác đắt | Thao tác đắt làm thế năng giảm bao nhiêu? | Cần kiểm tra lại khả năng bù chi phí |
| Chi phí khấu hao | Mỗi loại thao tác có cận nào? | Cận tổng có thể vẫn phụ thuộc kích thước |
| Mô hình chi phí | Đã tính sao chép, cập nhật và điều khiển chưa? | Kết quả chỉ đúng cho mô hình chi phí đã nêu |

## 12. Thế năng có thể được chọn theo nhiều cách

Không có một hàm thế năng duy nhất cho mọi cấu trúc. Cùng một cấu trúc đôi khi có nhiều hàm khác nhau cùng chứng minh được một cận.

Một số mẫu thường gặp:

| Trạng thái cấu trúc | Ứng viên thế năng | Trực giác |
|---|---|---|
| Ngăn xếp | Số phần tử | Mỗi phần tử được thêm trước khi bị lấy ra |
| Bộ đếm nhị phân | Số bit 1 | Các bit 1 cuối có thể bị xóa ở lần tăng sau |
| Mảng động | Hàm của số phần tử và sức chứa | Phần dung lượng đã sử dụng tích lũy dự trữ cho lần mở rộng |
| Hàng đợi dùng hai ngăn xếp | Số phần tử ở ngăn xếp đầu vào | Phần tử được chuyển sang ngăn xếp đầu ra tối đa một lần trong mỗi chu kỳ sống |
| Cây tìm kiếm tự điều chỉnh | Hàm của cấu trúc và kích thước cây con | Trạng thái cấu trúc phản ánh chi phí đi qua các nút |

Các dòng trong bảng là gợi ý để tìm hàm, không thay thế chứng minh. Với từng cấu trúc, cần định nghĩa chính xác trạng thái, thao tác và mô hình chi phí trước khi kết luận.

## 13. Phương pháp thế năng và phương pháp kế toán

Hai phương pháp mô tả cùng một ý tưởng bằng hai góc nhìn:

- Phương pháp kế toán gắn tín dụng với thao tác hoặc phần tử cụ thể.
- Phương pháp thế năng gộp tín dụng thành một giá trị của toàn trạng thái.

Trong ví dụ ngăn xếp, phương pháp kế toán gắn một đơn vị tín dụng với mỗi phần tử được PUSH. Phương pháp thế năng dùng số phần tử trong ngăn xếp làm tổng tín dụng. Mỗi lần lấy phần tử ra sẽ tiêu thụ một đơn vị dự trữ.

| Khía cạnh | Kế toán | Thế năng |
|---|---|---|
| Đối tượng lưu dự trữ trong chứng minh | Tín dụng gắn với phần tử hoặc thao tác | Giá trị \(\Phi(D)\) của trạng thái |
| Điều kiện quan trọng | Ngân quỹ không âm | Thế năng bị chặn dưới |
| Cách cộng chuỗi | Tổng phí thu đủ trả tổng chi phí | Các hiệu thế năng triệt tiêu |
| Điểm thuận tiện | Dễ giải thích ai trả cho công việc nào | Dễ viết công thức tổng quát và chứng minh đại số |

Nếu một hàm thế năng không thuận tiện, ta có thể thử diễn đạt cùng lập luận bằng tín dụng kế toán. Ngược lại, nếu tín dụng khó gắn cho từng phần tử, một hàm thế năng có thể mô tả toàn bộ dự trữ gọn hơn.

## 14. Nhiều loại thao tác trong cùng một chuỗi

Một chuỗi thường chứa nhiều loại thao tác với cận khấu hao khác nhau. Giả sử có \(q\) loại thao tác. Với loại \(j\), chứng minh:

\[
\widehat{c_i}\le K_j
\]

cho mọi lần thực hiện loại đó. Gọi \(m_j\) là số lần thực hiện loại \(j\), khi đó:

\[
\sum_{i=1}^{m}\widehat{c_i}
\le\sum_{j=1}^{q}K_jm_j.
\]

Nếu thế năng ban đầu bằng 0 và thế năng cuối không âm:

\[
C_m\le\sum_{j=1}^{q}K_jm_j.
\]

Ví dụ với ngăn xếp, PUSH có chi phí khấu hao 2, còn POP và MULTIPOP có chi phí khấu hao 0 theo mô hình đếm số phần tử. Nếu cộng thêm chi phí điều khiển hằng số cho từng lời gọi, ta cộng một khoản \(O(m)\) vào cận tổng.

Không bắt buộc mọi thao tác có cùng một \(K\). Điều quan trọng là tổng các khoản phí khấu hao phải chặn được tổng chi phí thực tế.

## 15. Xử lý thế năng cuối chuỗi

Trong công thức:

\[
C_m=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m),
\]

thế năng cuối có dấu trừ. Vì thế năng cuối càng lớn, tổng chi phí thực tế càng nhỏ so với tổng chi phí khấu hao. Điều này hợp lý: cấu trúc còn giữ lại một phần dự trữ chưa sử dụng.

Ví dụ, nếu một chuỗi chỉ thực hiện nhiều lần PUSH và kết thúc khi ngăn xếp còn đầy, tổng phí khấu hao đã thu lớn hơn tổng chi phí thực tế vì mỗi phần tử còn giữ một đơn vị tín dụng. Phần chênh lệch đúng bằng số phần tử còn trong ngăn xếp.

Nếu thế năng cuối không có cận dưới, không thể bỏ nó để kết luận một cận chỉ theo \(m\). Vì vậy, việc chứng minh \(\Phi(D)\ge0\) hoặc một cận dưới cố định là phần bắt buộc của lập luận.

## 16. Trạng thái ban đầu và tiền xử lý

Một chứng minh chỉ áp dụng cho trạng thái ban đầu đã xác định. Cần trả lời:

- Cấu trúc bắt đầu rỗng hay đã chứa dữ liệu?
- Chi phí xây dựng trạng thái ban đầu có nằm trong chuỗi thao tác không?
- Thế năng ban đầu có được tính vào ngân sách?
- Có thao tác nào được thực hiện trước thời điểm bắt đầu đo mà vẫn tạo ra dự trữ không?

Nếu cấu trúc bắt đầu với \(n_0\) phần tử, một cận tổng có thể chứa thêm \(O(n_0)\) hoặc \(\Phi(D_0)\). Nếu bỏ qua chi phí xây dựng cấu trúc ban đầu, cần nói rõ đó là tiền xử lý ngoài phạm vi phân tích.

Ví dụ ngăn xếp có sẵn \(n_0\) phần tử mà không tính các lần PUSH trước đó: thế năng ban đầu là \(n_0\). Một MULTIPOP lấy hết có thể tốn \(\Theta(n_0)\), nên không thể chứng minh tổng chi phí chỉ là \(O(m)\) nếu \(m=1\) mà không tính \(n_0\) hoặc thế năng ban đầu.

## 17. Chi phí khấu hao có thể âm không?

Theo định nghĩa:

\[
\widehat{c_i}=c_i+\Delta\Phi_i.
\]

Nếu thế năng giảm nhiều hơn chi phí thực tế, \(\widehat{c_i}\) có thể âm. Điều này không làm hỏng công thức tổng, miễn là thế năng được định nghĩa nhất quán và có cận dưới phù hợp.

Trong nhiều ví dụ cơ bản, chi phí khấu hao không âm:

- PUSH: bằng 2.
- POP: bằng 0.
- MULTIPOP: bằng 0 theo mô hình đếm số phần tử.
- INCREMENT: bằng 2 trong ví dụ bộ đếm.

Nhưng tính không âm của từng \(\widehat{c_i}\) không phải điều kiện bắt buộc của phương pháp. Điều kiện cần để có cận tổng là cận trên cho tổng chi phí khấu hao và cận dưới cho thế năng cuối.

## 18. Độ chính xác của mô hình chi phí

Khi áp dụng công thức, phải định nghĩa rõ một đơn vị chi phí:

- Một phép gán hay một lần sao chép phần tử?
- Một lần đọc bit hay một lần ghi bit?
- Một lần đi qua nút hay một lần cập nhật con trỏ?
- Có tính chi phí kiểm tra điều kiện, cấp phát bộ nhớ và trả về hàm không?

Ví dụ MULTIPOP lấy \(r\) phần tử có \(r\) lần lấy phần tử, nhưng cũng có chi phí điều khiển hằng số cho lời gọi. Ta có thể dùng mô hình \(c_i=r\) để phân tích phần công việc tỷ lệ với số phần tử, rồi cộng \(O(1)\) cho mỗi lời gọi. Hoặc dùng \(c_i=r+1\) ngay từ đầu; khi đó chi phí khấu hao là 1 thay vì 0. Cả hai cách đều cho tổng \(O(m)\), miễn là mô hình được áp dụng nhất quán.

Nếu mỗi phần tử có kích thước \(s\) byte và sao chép tốn \(O(s)\), không thể xem chi phí sao chép là hằng số khi \(s\) tăng theo đầu vào. Khi đó phải đưa \(s\) vào mô hình hoặc phân tích tổng số byte được sao chép.

## 19. Phân biệt khấu hao với kỳ vọng

Phương pháp thế năng không cần giả định ngẫu nhiên. Chứng minh thường đúng với mọi chuỗi thao tác hợp lệ, kể cả chuỗi được chọn để làm cấu trúc dữ liệu tốn kém nhất trong phạm vi mô hình.

Phân tích kỳ vọng cần một phân phối xác suất và tính trung bình theo phân phối đó. Hai cách phân tích có thể cùng xuất hiện trong một hệ thống, nhưng không thay thế nhau.

| Câu hỏi | Công cụ phù hợp |
|---|---|
| Một thao tác riêng lẻ có thể đắt đến mức nào? | Worst-case |
| Mọi chuỗi \(m\) thao tác có tổng chi phí tối đa bao nhiêu? | Khấu hao |
| Với phân phối đầu vào cụ thể, chi phí trung bình là bao nhiêu? | Kỳ vọng |
| Thao tác đắt được bù bởi trạng thái tích lũy nào? | Hàm thế năng |

Ví dụ, một cấu trúc có thể có chi phí khấu hao \(O(1)\) cho thao tác thêm, đồng thời một thao tác tìm kiếm có chi phí kỳ vọng \(O(1)\) dưới giả định băm. Khi báo cáo, cần ghi riêng hai bảo đảm và giả định của từng bảo đảm.

## 20. Những lỗi thường gặp khi dùng phương pháp thế năng

- **Đảo dấu hiệu thế năng.** Phải dùng thế năng sau trừ thế năng trước: \(\Phi(D_i)-\Phi(D_{i-1})\).
- **Cộng sai công thức tổng.** Hạng còn lại là \(\Phi(D_m)-\Phi(D_0)\), vì các số hạng giữa triệt tiêu.
- **Bỏ thế năng đầu.** Nếu trạng thái ban đầu không có thế năng 0, phải giữ \(\Phi(D_0)\) trong cận.
- **Bỏ qua cận dưới của thế năng.** Không thể kết luận tổng thực tế bị chặn nếu thế năng cuối có thể giảm không giới hạn.
- **Chọn hàm không phản ánh thao tác đắt.** Nếu thao tác đắt không làm giảm thế năng, cần kiểm tra xem hàm có mô tả đúng dự trữ hay không.
- **Chỉ kiểm tra vài trạng thái.** Hàm phải thỏa điều kiện trên mọi trạng thái có thể đạt tới.
- **Nhầm chi phí khấu hao với thời gian thực thi.** Đây là công cụ phân bổ trong chứng minh, không phải phép đo runtime.
- **Bắt buộc từng chi phí khấu hao phải không âm.** Điều kiện đó không cần thiết; điều quan trọng là cận tổng và cận dưới của thế năng.
- **Bỏ qua chi phí điều khiển.** Nếu mô hình chỉ đếm phần tử được xử lý, cần cộng phần hằng số trên mỗi lời gọi.
- **Trộn nhiều mô hình chi phí.** Phải dùng cùng quy ước khi tính \(c_i\) ở mọi thao tác.
- **Kết luận worst-case của một thao tác từ cận khấu hao.** Cận khấu hao là bảo đảm trên chuỗi, không làm thao tác đắt biến thành thao tác worst-case hằng số.

## 21. Quy trình trình bày một chứng minh hoàn chỉnh

Một lời giải rõ ràng có thể đi theo thứ tự sau:

1. Mô tả trạng thái của cấu trúc dữ liệu và các thao tác được phép.
2. Chọn mô hình chi phí thực tế \(c_i\).
3. Định nghĩa hàm thế năng \(\Phi(D)\).
4. Chứng minh giá trị ban đầu và cận dưới của thế năng.
5. Với từng loại thao tác, tính \(c_i\) và \(\Delta\Phi_i\).
6. Suy ra \(\widehat{c_i}=c_i+\Delta\Phi_i\).
7. Chứng minh cận trên cho từng chi phí khấu hao.
8. Cộng các chi phí khấu hao trên \(m\) thao tác.
9. Dùng công thức tổng để suy ra cận cho tổng chi phí thực tế.
10. Nêu rõ worst-case mỗi thao tác, chi phí khấu hao và các giả định về trạng thái ban đầu.

Không cần trình bày dài dòng mọi phép biến đổi nếu chúng đơn giản, nhưng phải đủ thông tin để người đọc kiểm tra dấu, điều kiện thế năng và kết luận.

## 22. Bài tập tự kiểm tra

**Câu 1.** Công thức chi phí khấu hao của thao tác thứ \(i\) là gì?

**Đáp án:** \(\widehat{c_i}=c_i+\Phi(D_i)-\Phi(D_{i-1})\), trong đó \(D_{i-1}\) và \(D_i\) là trạng thái trước và sau thao tác.

**Câu 2.** Khi cộng chi phí khấu hao của \(m\) thao tác, những số hạng thế năng nào còn lại?

**Đáp án:** Chỉ còn \(\Phi(D_m)-\Phi(D_0)\), vì các số hạng ở trạng thái trung gian triệt tiêu theo cặp.

**Câu 3.** Điều kiện nào cho phép kết luận tổng chi phí thực tế không vượt tổng chi phí khấu hao?

**Đáp án:** Thế năng ban đầu bằng 0 và thế năng cuối không âm; tổng quát hơn, cần một cận dưới cho thế năng cuối và phải giữ thế năng ban đầu trong công thức.

**Câu 4.** Vì sao chọn số phần tử làm thế năng cho ngăn xếp?

**Đáp án:** Mỗi lần PUSH tăng thế năng một đơn vị, còn mỗi lần POP hoặc MULTIPOP lấy một phần tử làm thế năng giảm đúng một đơn vị. Dự trữ tạo ra trước đó bù cho công việc lấy phần tử ra.

**Câu 5.** Vì sao số bit 1 là thế năng phù hợp cho bộ đếm nhị phân?

**Đáp án:** Một lần tăng xóa các bit 1 cuối và bật một bit 0 tiếp theo. Chi phí thực tế \(t+1\) được bù bởi độ thay đổi thế năng \(1-t\), nên chi phí khấu hao bằng 2.

**Câu 6.** Chi phí khấu hao âm có làm công thức tổng mất hiệu lực không?

**Đáp án:** Không. Chi phí khấu hao âm có thể xuất hiện khi thế năng giảm nhiều. Công thức tổng vẫn đúng nếu hàm thế năng được xác định nhất quán và có cận dưới cần thiết.

**Câu 7.** Nếu cấu trúc bắt đầu với thế năng \(P_0>0\), phải xử lý thế nào?

**Đáp án:** Giữ hạng \(P_0\) trong cận: \(C_m\le\sum_i\widehat{c_i}+P_0\), khi thế năng cuối không âm.

---

Phương pháp thế năng định nghĩa chi phí khấu hao bằng chi phí thực tế cộng với độ thay đổi thế năng của cấu trúc dữ liệu. Khi cộng trên toàn chuỗi, các hạng thế năng trung gian triệt tiêu, để lại quan hệ \(C_m=\sum_i\widehat{c_i}+\Phi(D_0)-\Phi(D_m)\). Nếu thế năng ban đầu được kiểm soát và thế năng cuối bị chặn dưới, cận trên cho chi phí khấu hao trở thành cận trên cho tổng chi phí thực tế. Chọn hàm thế năng phù hợp là bước quyết định: nó phải phản ánh dự trữ được tích lũy bởi thao tác rẻ và được sử dụng khi thao tác đắt xảy ra. Cách làm này cho phép phân tích chính xác chuỗi thao tác mà không nhầm chi phí khấu hao với worst-case của một thao tác hay chi phí kỳ vọng.
