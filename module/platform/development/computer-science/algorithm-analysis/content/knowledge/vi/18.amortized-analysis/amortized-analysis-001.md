# Một thao tác đắt nhưng cả chuỗi vẫn có chi phí thấp

Trong nhiều cấu trúc dữ liệu, một thao tác riêng lẻ có thể rất tốn kém, nhưng thao tác đắt đó chỉ xảy ra thỉnh thoảng. Nếu xét cả một chuỗi thao tác, tổng chi phí có thể nhỏ hơn nhiều so với việc lấy chi phí xấu nhất của một thao tác nhân với số lần gọi. **Phân tích khấu hao** (amortized analysis) cung cấp cách chứng minh giới hạn tổng chi phí của mọi chuỗi thao tác hợp lệ.

Ví dụ quen thuộc là thêm phần tử vào mảng động. Phần lớn lần thêm chỉ ghi phần tử vào ô kế tiếp và tốn \(O(1)\). Khi mảng đầy, chương trình phải cấp phát vùng nhớ lớn hơn và sao chép toàn bộ phần tử cũ; riêng lần thêm đó tốn \(O(n)\). Tuy nhiên, nếu sức chứa được nhân đôi mỗi khi đầy, những lần sao chép lớn cách nhau ngày càng xa. Với \(m\) lần thêm, tổng chi phí sao chép chỉ là \(O(m)\), nên chi phí khấu hao mỗi lần thêm là \(O(1)\).

Phân tích khấu hao không dựa vào xác suất và cũng không khẳng định mọi thao tác đều rẻ. Nó chứng minh rằng tổng chi phí của cả chuỗi bị chặn, kể cả khi chuỗi chứa một số thao tác đắt. Bài học này trình bày ba phương pháp phổ biến: phương pháp tổng hợp (aggregate), phương pháp kế toán (accounting) và phương pháp thế năng (potential). Ta dùng mảng động, ngăn xếp có thao tác nhiều phần tử và bộ đếm nhị phân để thấy cách áp dụng từng phương pháp, rồi phân biệt chi phí khấu hao với chi phí kỳ vọng.

## 1. Chi phí của một thao tác và chi phí của cả chuỗi

Giả sử một cấu trúc dữ liệu bắt đầu ở trạng thái ban đầu \(D_0\), rồi nhận chuỗi \(m\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Gọi \(c_i\) là chi phí thực tế của thao tác \(op_i\), đo bằng số phép toán cơ bản hoặc một mô hình chi phí đã xác định. Tổng chi phí thực tế của chuỗi là:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Nếu mỗi thao tác có worst-case \(O(n)\), nhân trực tiếp với \(m\) cho cận \(O(mn)\). Cận này có thể rất lỏng nếu thao tác đắt chỉ xuất hiện khi cấu trúc ở một số trạng thái đặc biệt.

Phân tích khấu hao tìm một cận dạng:

\[
C(\sigma)\le K m
\]

cho mọi chuỗi thao tác hợp lệ có độ dài \(m\), với \(K\) là hằng số độc lập với \(m\). Khi đó chi phí khấu hao trung bình trên mỗi thao tác không vượt quá \(K\):

\[
\frac{C(\sigma)}{m}\le K.
\]

Đây là một bảo đảm trên toàn chuỗi. Một thao tác riêng lẻ vẫn có thể tốn \(\Theta(n)\).

## 2. Phân tích khấu hao khác phân tích kỳ vọng

Hai khái niệm thường bị nhầm:

- **Phân tích khấu hao:** xét mọi chuỗi thao tác hợp lệ và chứng minh tổng chi phí của chuỗi bị chặn. Không cần giả định thao tác được chọn ngẫu nhiên.
- **Phân tích kỳ vọng:** xác định một phân phối xác suất trên đầu vào hoặc thao tác, rồi tính chi phí trung bình theo phân phối đó.

Ví dụ, thêm phần tử vào mảng động có sức chứa nhân đôi có chi phí khấu hao \(O(1)\) trên mỗi lần thêm, ngay cả khi người dùng chọn trước một chuỗi thao tác đối kháng. Lập luận không cần biết xác suất mảng đầy ở một thời điểm.

Ngược lại, tra cứu bảng băm thường được mô tả có thời gian kỳ vọng \(O(1)\) dưới giả định phân bố hàm băm phù hợp. Đó là một kết quả dựa trên mô hình xác suất, không tự động là bảo đảm khấu hao.

| Khái niệm | Đối tượng phân tích | Cần giả định xác suất? | Có thao tác riêng lẻ đắt? |
|---|---|---|---|
| Worst-case mỗi thao tác | Một thao tác | Không | Có thể |
| Expected cost | Kỳ vọng theo phân phối | Có | Có |
| Amortized cost | Tổng chi phí của chuỗi | Không | Có |

## 3. Ba phương pháp chứng minh chi phí khấu hao

Ba phương pháp thường dùng là:

1. **Tổng hợp:** tính trực tiếp tổng chi phí của \(m\) thao tác rồi chia cho \(m\).
2. **Kế toán:** gán cho mỗi thao tác một khoản phí khấu hao; phần phí chưa dùng được giữ lại dưới dạng tín dụng để trả cho thao tác đắt trong tương lai.
3. **Thế năng:** gán một giá trị thế năng cho trạng thái cấu trúc dữ liệu. Thao tác rẻ có thể làm tăng thế năng, còn thao tác đắt dùng phần thế năng đã tích lũy.

Các phương pháp này là những cách tổ chức cùng một lập luận. Kết quả cuối cùng phải bảo đảm tổng chi phí khấu hao không nhỏ hơn tổng chi phí thực tế của chuỗi.

## 4. Ví dụ trung tâm: thêm phần tử vào mảng động

Giả sử mảng động có sức chứa \(C\), đang chứa \(n\) phần tử với \(0\le n\le C\). Khi thêm một phần tử:

- Nếu \(n<C\), ghi phần tử vào ô tiếp theo, tăng kích thước lên 1.
- Nếu \(n=C\), cấp phát mảng mới có sức chứa \(2C\), sao chép \(C\) phần tử cũ, rồi ghi phần tử mới.

Giả sử sức chứa ban đầu là 1. Ta tính chi phí sao chép một phần tử là 1 và chi phí ghi phần tử mới là 1. Việc cấp phát vùng nhớ được mô hình hóa bằng chi phí hằng số hoặc được tính riêng; phần chi phối là sao chép các phần tử cũ.

~~~text
append(x):
    if size == capacity:
        newCapacity = max(1, 2 * capacity)
        newArray = allocate(newCapacity)
        for i = 0 to size - 1:
            newArray[i] = array[i]
        array = newArray
        capacity = newCapacity

    array[size] = x
    size = size + 1
~~~

Một lần thêm không kích hoạt mở rộng có chi phí hằng số. Một lần thêm kích hoạt mở rộng khi mảng có \(C\) phần tử phải sao chép \(C\) phần tử, nên chi phí riêng của lần đó là \(\Theta(C)\).

## 5. Phương pháp tổng hợp cho mảng động

Xét \(m\) lần thêm liên tiếp bắt đầu từ mảng rỗng có sức chứa ban đầu 1. Các lần mở rộng xảy ra khi sức chứa hiện tại đã đầy:

\[
1,2,4,8,\ldots,2^k.
\]

Nếu lần mở rộng cuối cùng sao chép \(2^k\) phần tử, thì \(2^k<m\), vì phải có ít nhất \(2^k\) lần thêm trước khi sức chứa đó đầy và lần thêm kế tiếp mới kích hoạt sao chép. Tổng số phần tử được sao chép bị chặn bởi cấp số nhân:

\[
1+2+4+\cdots+2^k
=2^{k+1}-1
<2m.
\]

Ngoài sao chép, mỗi lần thêm còn ghi đúng một phần tử mới, nên có \(m\) lần ghi. Tổng chi phí:

\[
C(m)<2m+m=3m.
\]

Do đó:

\[
C(m)=O(m).
\]

Chi phí khấu hao trung bình mỗi lần thêm:

\[
\widehat{c}(m)=\frac{C(m)}{m}=O(1).
\]

Kết luận này không nói mỗi lần append đều \(O(1)\). Lần mở rộng vẫn có thể sao chép \(\Theta(m)\) phần tử; nhưng tổng số phần tử phải sao chép qua \(m\) lần thêm là tuyến tính.

### 5.1. Vì sao nhân đôi sức chứa quan trọng?

Nếu mỗi lần đầy chỉ tăng sức chứa thêm 1, lần thêm thứ \(i\) có thể phải sao chép \(i-1\) phần tử. Tổng số lần sao chép sau \(m\) lần thêm là:

\[
0+1+2+\cdots+(m-1)
=\frac{m(m-1)}{2}
=\Theta(m^2).
\]

Chi phí khấu hao mỗi lần thêm khi đó là \(\Theta(m)\), không còn \(O(1)\). Tăng sức chứa theo cấp số nhân tạo ra khoảng cách ngày càng lớn giữa các lần mở rộng và làm tổng chi phí sao chép thành cấp số nhân bị chặn bởi \(O(m)\).

## 6. Phương pháp kế toán: trả trước bằng tín dụng

Trong phương pháp kế toán, ta gán một khoản phí khấu hao \(\widehat{c_i}\) cho mỗi thao tác. Khoản này có thể lớn hơn hoặc nhỏ hơn chi phí thực tế \(c_i\).

- Nếu \(\widehat{c_i}>c_i\), phần dư được gửi vào ngân quỹ dưới dạng tín dụng.
- Nếu \(\widehat{c_i}<c_i\), thao tác dùng tín dụng đã tích lũy để bù phần thiếu.

Điều kiện quan trọng là ngân quỹ không được âm ở bất kỳ thời điểm nào. Khi đó, tổng phí đã thu đủ để trả cho mọi chi phí thực tế đã phát sinh:

\[
\sum_{i=1}^{m}c_i
\le
\sum_{i=1}^{m}\widehat{c_i}.
\]

Nếu mỗi thao tác được tính phí khấu hao không quá \(K\), ta có:

\[
C(\sigma)\le Km=O(m).
\]

Tín dụng không phải tiền thật hay dữ liệu bắt buộc phải lưu trong chương trình. Đây là công cụ chứng minh rằng các thao tác rẻ trước đó đã dự trữ đủ chi phí cho thao tác đắt về sau.

## 7. Kế toán cho ngăn xếp với thao tác nhiều phần tử

Xét ngăn xếp hỗ trợ ba thao tác:

- PUSH: thêm một phần tử lên đỉnh, chi phí thực tế 1.
- POP: bỏ phần tử trên đỉnh, chi phí thực tế 1 nếu ngăn xếp không rỗng.
- MULTIPOP(k): bỏ tối đa \(k\) phần tử trên đỉnh; chi phí thực tế bằng số phần tử thực sự bị bỏ.

Giả sử ngăn xếp ban đầu rỗng, để mọi phần tử có thể bị lấy ra trong chuỗi đều đã được một thao tác PUSH trước đó tạo ra và gắn tín dụng.

Một lời gọi MULTIPOP(k) có thể tốn \(\Theta(n)\) nếu ngăn xếp đang có \(n\) phần tử. Vì vậy worst-case của một lời gọi riêng lẻ không phải \(O(1)\).

Ta gán phí khấu hao:

- PUSH: thu 2 đơn vị.
- POP: thu 0 đơn vị.
- MULTIPOP: thu 0 đơn vị.

Ở đây ta đếm chi phí theo số phần tử được đẩy hoặc lấy ra. Mỗi lời gọi còn có chi phí điều khiển hằng số như kiểm tra điều kiện và trả về; cộng phần này cho tối đa \(m\) lời gọi chỉ thêm \(O(m)\), nên không ảnh hưởng kết luận.

Khi PUSH, một đơn vị trả cho thao tác đẩy thực tế, một đơn vị được gắn làm tín dụng với phần tử vừa thêm. Mỗi phần tử chỉ được thêm một lần và bị lấy ra tối đa một lần. Khi POP hoặc MULTIPOP bỏ phần tử, dùng tín dụng gắn với phần tử đó để trả chi phí lấy ra.

Ngân quỹ không âm vì không thể lấy một phần tử chưa được đẩy vào ngăn xếp. Nếu chuỗi có \(p\) thao tác PUSH, tổng phí khấu hao là \(2p\le2m\), trong đó \(m\) là tổng số lời gọi. Do đó tổng chi phí thực tế của mọi chuỗi \(m\) thao tác là \(O(m)\).

Một lời gọi MULTIPOP có thể vẫn tốn \(O(n)\), nhưng không thể có nhiều lời gọi như vậy mà mỗi lần lại bỏ đi cùng những phần tử đã bị lấy trước đó. Mỗi phần tử chỉ trả chi phí lấy ra một lần trong toàn bộ chuỗi.

## 8. Phương pháp tổng hợp cho ngăn xếp

Ta cũng có thể chứng minh trực tiếp mà không cần gán tín dụng.

Trong một chuỗi \(m\) thao tác:

- Mỗi PUSH thêm đúng một phần tử.
- Mỗi phần tử được thêm chỉ có thể bị POP hoặc MULTIPOP lấy ra tối đa một lần.
- Vì vậy tổng số lần lấy phần tử ra không vượt quá tổng số lần thêm phần tử vào.

Gọi \(P\) là số lần đẩy phần tử và \(R\) là tổng số phần tử thực sự bị lấy ra. Ta có:

\[
R\le P\le m.
\]

Chi phí của tất cả thao tác lấy ra là \(O(R)=O(m)\). Chi phí của các thao tác PUSH là \(O(P)=O(m)\). Các lời gọi kiểm tra ngăn xếp rỗng hoặc kết thúc vòng lặp có thêm chi phí hằng số mỗi lời gọi, tổng \(O(m)\).

Suy ra:

\[
C(\sigma)=O(m).
\]

Do đó chi phí khấu hao của mỗi lời gọi trong chuỗi là \(O(1)\), mặc dù MULTIPOP riêng lẻ có thể là \(O(n)\).

## 9. Phương pháp thế năng

Phương pháp thế năng gán cho mỗi trạng thái của cấu trúc dữ liệu một số không âm \(\Phi(D)\), gọi là thế năng. Thế năng đại diện cho lượng công việc tương lai đã được tích lũy hoặc có thể được dùng để trả chi phí.

Giả sử trạng thái trước thao tác \(i\) là \(D_{i-1}\), trạng thái sau thao tác là \(D_i\), và chi phí thực tế là \(c_i\). Định nghĩa chi phí khấu hao:

\[
\widehat{c_i}
=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Nếu thao tác làm tăng thế năng, chi phí khấu hao lớn hơn chi phí thực tế: ta đang dành trước tín dụng cho tương lai. Nếu thao tác làm giảm thế năng, chi phí khấu hao có thể nhỏ hơn chi phí thực tế: phần thiếu được bù bằng thế năng đã tích lũy.

Cộng trên \(m\) thao tác:

\[
\begin{aligned}
\sum_{i=1}^{m}\widehat{c_i}
&=\sum_{i=1}^{m}c_i
+\sum_{i=1}^{m}\left(\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=C(\sigma)+\Phi(D_m)-\Phi(D_0).
\end{aligned}
\]

Các số hạng thế năng ở giữa triệt tiêu nhau; đây là tổng dạng khử liên tiếp (telescoping sum).

Nếu:

\[
\Phi(D_0)=0,\qquad \Phi(D_i)\ge0
\]

cho mọi trạng thái có thể đạt tới, thì:

\[
C(\sigma)
\le\sum_{i=1}^{m}\widehat{c_i}.
\]

Vì thế, nếu chứng minh mỗi \(\widehat{c_i}\le K\), tổng chi phí thực tế không vượt \(Km\).

## 10. Thế năng cho ngăn xếp

Chọn thế năng của ngăn xếp bằng số phần tử hiện có:

\[
\Phi(D)=|D|.
\]

Thế năng luôn không âm và bằng 0 khi ngăn xếp rỗng.

### 10.1. Thao tác PUSH

Chi phí thực tế là \(c=1\). Kích thước ngăn xếp tăng 1, nên:

\[
\Delta\Phi=+1.
\]

Chi phí khấu hao:

\[
\widehat{c}=1+1=2.
\]

### 10.2. Thao tác POP

Nếu ngăn xếp không rỗng, chi phí thực tế là \(c=1\), kích thước giảm 1:

\[
\Delta\Phi=-1.
\]

Do đó:

\[
\widehat{c}=1-1=0.
\]

Nếu ngăn xếp rỗng, thao tác chỉ kiểm tra và trả về trạng thái rỗng. Chi phí thực tế hằng số và thế năng không đổi, nên chi phí khấu hao vẫn là \(O(1)\).

### 10.3. Thao tác MULTIPOP(k)

Giả sử thao tác lấy ra \(r=\min(k,|D|)\) phần tử. Chi phí thực tế là \(c=r\), còn thế năng giảm \(r\):

\[
\Delta\Phi=-r.
\]

Vì vậy:

\[
\widehat{c}=r-r=0.
\]

Mọi thao tác đều có chi phí khấu hao không quá một hằng số. Với \(m\) thao tác, tổng chi phí thực tế là \(O(m)\).

Điểm đáng chú ý: một MULTIPOP có thể lấy ra hàng nghìn phần tử và có chi phí thực tế lớn, nhưng nó cũng làm giảm thế năng đúng bằng số phần tử đã lấy. Thế năng được tích lũy từ những lần PUSH trước đó trả cho công việc này. Chi phí kiểm tra vòng lặp và gọi hàm vẫn là \(O(1)\) cho mỗi lời gọi, nên tổng phần điều khiển là \(O(m)\).

## 11. Thế năng cho bộ đếm nhị phân

Xét bộ đếm nhị phân bắt đầu ở 0. Mỗi thao tác INCREMENT tăng giá trị bộ đếm thêm 1. Chi phí thực tế được tính bằng số bit bị lật.

Ví dụ:

~~~text
0111
  +1
----
1000
~~~

Lần tăng này lật bốn bit: ba bit 1 thấp nhất thành 0 và bit 0 tiếp theo thành 1. Một thao tác riêng lẻ có thể tốn \(\Theta(\log n)\) nếu bộ đếm có nhiều bit 1 liên tiếp ở cuối.

Chọn thế năng:

\[
\Phi(D)=\text{số bit 1 trong biểu diễn nhị phân của }D.
\]

Thế năng không âm và bằng 0 ở trạng thái ban đầu là số 0.

Giả sử một lần tăng có \(t\) bit 1 liên tiếp ở cuối. Các bit đó bị lật từ 1 thành 0; bit 0 tiếp theo bị lật thành 1. Chi phí thực tế:

\[
c=t+1.
\]

Thế năng giảm \(t\) do các bit 1 bị xóa, rồi tăng 1 do bit 0 mới thành 1:

\[
\Delta\Phi=1-t.
\]

Chi phí khấu hao:

\[
\widehat{c}
=(t+1)+(1-t)=2.
\]

Mỗi lần tăng có chi phí khấu hao đúng bằng 2 trong mô hình đếm số bit lật. Vì vậy \(m\) lần tăng có tổng chi phí thực tế \(O(m)\), dù một số lần tăng riêng lẻ lật nhiều bit.

## 12. Phương pháp tổng hợp cho bộ đếm nhị phân

Có thể chứng minh cùng kết quả bằng cách đếm số lần mỗi bit thay đổi.

Đánh số bit từ 0 ở bên phải. Trong \(m\) lần tăng từ 0, bit 0 lật không quá \(m\) lần; bit 1 lật không quá \(\lfloor m/2\rfloor\) lần; bit 2 lật không quá \(\lfloor m/4\rfloor\) lần; nói chung bit \(i\) lật không quá:

\[
\left\lfloor\frac{m}{2^i}\right\rfloor
\]

lần.

Tổng số lần lật bit:

\[
\begin{aligned}
C(m)
&\le \sum_{i=0}^{\lfloor\log_2 m\rfloor}
\left\lfloor\frac{m}{2^i}\right\rfloor\\
&\le m\sum_{i=0}^{\infty}\frac{1}{2^i}\\
&=2m.
\end{aligned}
\]

Do đó \(C(m)=O(m)\), và chi phí khấu hao mỗi lần tăng là \(O(1)\).

Kết quả này giả định bộ đếm có đủ bit để biểu diễn các giá trị sau \(m\) lần tăng, hoặc dùng số bit mở rộng phù hợp. Nếu bộ đếm có độ rộng cố định và tràn số, cần xác định rõ hành vi khi tràn trong mô hình thao tác.

## 13. So sánh ba phương pháp

| Phương pháp | Cách lập luận | Câu hỏi chính |
|---|---|---|
| Tổng hợp | Cộng trực tiếp chi phí mọi thao tác | Tổng số công việc trong \(m\) thao tác là bao nhiêu? |
| Kế toán | Thu phí khấu hao và giữ tín dụng | Thao tác rẻ nào trả trước cho thao tác đắt? |
| Thế năng | Gán giá trị cho trạng thái và xét độ thay đổi | Trạng thái tích lũy hoặc giải phóng bao nhiêu công việc? |

**Tổng hợp** thường ngắn gọn khi có thể đếm trực tiếp tổng số lần sao chép, lật bit hoặc lấy phần tử ra.

**Kế toán** hữu ích khi có cách gắn tín dụng cụ thể với phần tử hoặc công việc tương lai. Cần bảo đảm không dùng cùng một tín dụng hai lần và ngân quỹ không âm.

**Thế năng** hữu ích khi trạng thái có một đại lượng tự nhiên như số phần tử trong ngăn xếp, số bit 1, số phần tử chưa được di chuyển hoặc độ mất cân bằng. Công thức tổng khử liên tiếp giúp chuyển giới hạn từng thao tác thành giới hạn toàn chuỗi.

Không có phương pháp nào luôn tốt nhất. Hãy chọn phương pháp làm rõ nhất lý do các thao tác đắt không thể xảy ra quá thường xuyên.

## 14. Cách chọn hàm thế năng

Một hàm thế năng tốt cần đáp ứng:

1. Được xác định từ trạng thái hiện tại của cấu trúc dữ liệu.
2. Có giá trị ban đầu dễ tính, thường chọn \(\Phi(D_0)=0\).
3. Không âm trên mọi trạng thái có thể đạt tới, nếu dùng lập luận chuẩn để suy ra cận trên cho chi phí thực tế.
4. Tăng khi thao tác rẻ tích lũy công việc tiềm ẩn.
5. Giảm khi thao tác đắt thực hiện công việc đã được tích lũy.
6. Khi cộng chi phí khấu hao, các hạng thế năng triệt tiêu để chỉ còn chênh lệch đầu-cuối.

Không nhất thiết thế năng phải bằng đúng số phép toán sẽ thực hiện trong tương lai. Nó chỉ cần là một đại lượng toán học giúp chứng minh cận tổng.

Ví dụ:

- Ngăn xếp: số phần tử hiện có.
- Bộ đếm nhị phân: số bit 1.
- Mảng động: lượng dự trữ liên quan đến mức sử dụng so với sức chứa.
- Cấu trúc hợp nhất tập hợp: một đại lượng phản ánh mức độ cân bằng hoặc cấu trúc cây, tùy thuật toán và chứng minh.

Nếu chọn hàm thế năng quá nhỏ, nó không đủ bù chi phí thao tác đắt. Nếu chọn không phù hợp, chi phí khấu hao có thể khó chặn hoặc không cho kết quả hữu ích.

## 15. Thế năng cho mảng động khi sức chứa nhân đôi

Ta có thể xây dựng một hàm thế năng cụ thể cho mảng động. Giả sử sức chứa ban đầu là 1 và luôn nhân đôi khi đầy. Gọi \(n\) là số phần tử hiện có và \(C\) là sức chứa. Chọn:

\[
\Phi(D)=2n-C+1.
\]

Với trạng thái ban đầu \(n=0,C=1\), ta có \(\Phi=0\). Trong các trạng thái có thể đạt tới, sau khi mảng được mở rộng, \(n\) ít nhất xấp xỉ một nửa sức chứa; trước khi mở rộng, \(n=C\). Vì vậy thế năng không âm.

Ta xét hai trường hợp.

### 15.1. Thêm không cần mở rộng

Chi phí thực tế là \(c=1\). Sức chứa giữ nguyên, kích thước tăng 1:

\[
\Delta\Phi=2.
\]

Do đó:

\[
\widehat{c}=1+2=3.
\]

### 15.2. Thêm có mở rộng

Trước thao tác, mảng đầy: \(n=C\). Ta sao chép \(C\) phần tử và ghi phần tử mới, nên:

\[
c=C+1.
\]

Sau thao tác, kích thước mới là \(C+1\), sức chứa mới là \(2C\). Thế năng mới:

\[
\Phi_{\mathrm{new}}=2(C+1)-2C+1=3.
\]

Thế năng cũ:

\[
\Phi_{\mathrm{old}}=2C-C+1=C+1.
\]

Vì vậy:

\[
\Delta\Phi=3-(C+1)=2-C.
\]

Chi phí khấu hao:

\[
\widehat{c}
=(C+1)+(2-C)=3.
\]

Cả thêm thường và thêm có mở rộng đều có chi phí khấu hao không quá 3. Do đó \(m\) lần thêm có tổng chi phí thực tế \(O(m)\).

Hàm thế năng này phụ thuộc quy ước chi phí và sức chứa ban đầu. Nếu cài đặt dùng sức chứa ban đầu khác hoặc quy tắc tăng trưởng khác, cần điều chỉnh hàm và chứng minh lại tính không âm.

## 16. Từ cận khấu hao đến giới hạn tổng thời gian

Giả sử đã chứng minh với mọi trạng thái trước thao tác \(i\):

\[
\widehat{c_i}\le K.
\]

Khi đó:

\[
\sum_{i=1}^{m}c_i
\le\sum_{i=1}^{m}\widehat{c_i}
\le Km.
\]

Nếu mỗi thao tác còn có chi phí nền \(O(1)\), phần đó cũng được tính trong \(K\). Nếu một thao tác có nhiều thành phần, chẳng hạn sao chép phần tử, cập nhật con trỏ và cấp phát, cần đưa các thành phần vào \(c_i\) hoặc dùng một mô hình chi phí thống nhất.

Từ tổng chi phí \(O(m)\), ta có chi phí khấu hao \(O(1)\) trên mỗi thao tác của chuỗi. Nếu chuỗi gồm nhiều loại thao tác, có thể gán cận khác nhau cho từng loại, ví dụ PUSH có phí khấu hao 2 còn MULTIPOP có phí 0 trong mô hình ngăn xếp ở trên.

## 17. Không phải lúc nào chi phí khấu hao cũng là hằng số

Phân tích khấu hao không mặc định kết quả phải là \(O(1)\). Nó có thể chứng minh cận \(O(\log n)\), \(O(\alpha(n))\) hoặc một hàm khác tùy cấu trúc.

Ví dụ, một chuỗi thao tác trên cấu trúc dữ liệu có thể có:

\[
C(m,n)=O(m\log n).
\]

Khi đó chi phí khấu hao trên mỗi thao tác là \(O(\log n)\). Mục tiêu của phương pháp là tìm cận đúng cho chuỗi, không phải luôn biến mọi thao tác thành hằng số.

Nếu một thao tác có thể tạo ra lượng công việc lớn mà không có thao tác trước đó tích lũy đủ tín dụng hoặc thế năng, chi phí khấu hao của thao tác đó có thể vẫn lớn. Một chứng minh hợp lệ phải bao quát mọi chuỗi thao tác hợp lệ, không chỉ một chuỗi thuận tiện.

## 18. Chuỗi thao tác và trạng thái ban đầu

Kết quả khấu hao phụ thuộc vào trạng thái ban đầu và loại chuỗi được phép:

- Mảng động bắt đầu rỗng hay đã có nhiều phần tử?
- Ngăn xếp có được chứa sẵn phần tử trước chuỗi thao tác không?
- Bộ đếm bắt đầu từ 0 hay một giá trị bất kỳ?
- Có cho phép thao tác xóa, giảm hoặc hoàn tác không?

Trong phương pháp thế năng, công thức tổng là:

\[
C(\sigma)
=\sum_{i=1}^{m}\widehat{c_i}
-\Phi(D_m)+\Phi(D_0).
\]

Nếu \(\Phi(D_0)\ne0\), phải giữ hạng đầu-cuối này. Một thế năng ban đầu lớn có thể đại diện cho tín dụng đã tích lũy trước chuỗi được phân tích; không được tự ý bỏ nó.

Nếu trạng thái ban đầu không bị giới hạn, một cận chỉ phụ thuộc \(m\) có thể không đúng. Chẳng hạn, MULTIPOP có thể lấy ra nhiều phần tử đã có từ trước chuỗi; khi đó phải tính kích thước ban đầu hoặc tính phí khấu hao cho việc xây dựng trạng thái ban đầu.

## 19. Cận khấu hao không xóa bỏ độ phức tạp worst-case của thao tác

Khi báo cáo một cấu trúc dữ liệu, nên phân biệt:

| Đại lượng | Ý nghĩa |
|---|---|
| Worst-case của một thao tác | Chi phí lớn nhất của một lần gọi |
| Tổng worst-case của chuỗi | Cận trên cho tổng chi phí mọi chuỗi độ dài \(m\) |
| Amortized cost | Cận phân bổ cho mỗi thao tác sao cho tổng phí khấu hao bao phủ tổng thực tế |
| Expected cost | Chi phí kỳ vọng theo phân phối xác suất |

Với mảng động nhân đôi:

- Worst-case của một lần append: \(O(n)\) khi mở rộng.
- Amortized cost của append: \(O(1)\).
- Tổng chi phí của \(m\) lần append: \(O(m)\).

Với ngăn xếp:

- Worst-case của MULTIPOP(k): \(O(k)\), tối đa \(O(n)\).
- Amortized cost của lời gọi trong chuỗi: \(O(1)\) theo chứng minh đã nêu.

Không nên ghi “append worst-case \(O(1)\)” chỉ vì chi phí khấu hao là \(O(1)\).

## 20. Ảnh hưởng của hệ số tăng trưởng mảng động

Không nhất thiết sức chứa phải nhân đôi. Giả sử mỗi lần đầy, sức chứa mới bằng \(rC\), với hằng số \(r>1\). Các kích thước được sao chép tạo thành:

\[
C_0,\ rC_0,\ r^2C_0,\ldots,r^kC_0.
\]

Tổng số phần tử được sao chép:

\[
C_0(1+r+r^2+\cdots+r^k).
\]

Đây là cấp số nhân có tổng:

\[
C_0\frac{r^{k+1}-1}{r-1}.
\]

Vì \(r^kC_0\) không vượt quá quy mô số phần tử đã thêm (theo một hằng số), tổng sao chép là \(O(m)\) khi \(r\) là hằng số lớn hơn 1. Do đó chi phí khấu hao mỗi lần thêm vẫn \(O(1)\).

Tuy nhiên, hệ số \(r\) ảnh hưởng đánh đổi:

- \(r\) lớn hơn làm số lần mở rộng ít hơn nhưng có thể để dư nhiều bộ nhớ.
- \(r\) gần 1 giảm phần bộ nhớ dư nhưng có thể tăng số lần sao chép và hằng số thời gian.

Phân tích tiệm cận cho biết bậc \(O(1)\), còn lựa chọn hệ số thực tế cần cân nhắc giới hạn bộ nhớ và workload.

## 21. Xóa phần tử và co mảng

Một số mảng động giảm sức chứa khi số phần tử xuống quá thấp. Nếu co mảng ngay khi đầy một nửa, chuỗi thêm và xóa luân phiên có thể liên tục mở rộng rồi thu nhỏ, gây sao chép nhiều lần.

Một chính sách phổ biến là:

- Mở rộng khi mảng đầy.
- Thu nhỏ khi số phần tử không vượt quá một phần tư sức chứa.
- Khi thu nhỏ, giảm sức chứa còn một nửa nhưng vẫn bảo đảm đủ chỗ cho các phần tử hiện tại.

Khoảng cách giữa ngưỡng mở rộng và ngưỡng thu nhỏ tạo vùng đệm, tránh việc một thao tác đơn lẻ làm cấu trúc đổi kích thước liên tục. Có thể dùng phương pháp thế năng để chứng minh chuỗi thêm/xóa có chi phí khấu hao hằng số.

Nếu mở rộng ở tải đầy và thu nhỏ ngay khi tải giảm dưới một nửa, một lần thêm hoặc xóa có thể khiến thao tác kế tiếp đảo chiều và lại phải sao chép. Khi phân tích chính sách co giãn, phải xét chuỗi thao tác đối kháng, không chỉ xét riêng chuỗi toàn thêm.

## 22. Những giả định trong mô hình chi phí

Các chứng minh ở trên dùng mô hình đơn giản:

- Sao chép một phần tử có chi phí \(O(1)\).
- Ghi hoặc đọc một ô có chi phí \(O(1)\).
- Phép lật một bit có chi phí \(O(1)\).
- Thao tác trên một nút ngăn xếp có chi phí \(O(1)\).

Trong chương trình thực tế, nếu phần tử có kích thước thay đổi, việc sao chép một phần tử có thể không hằng số. Nếu cấp phát bộ nhớ có chi phí phụ thuộc kích thước vùng, cần đưa chi phí đó vào mô hình. Nếu dữ liệu nằm ngoài bộ nhớ chính, sao chép có thể chịu chi phí I/O theo số khối.

Phân tích khấu hao vẫn áp dụng được khi chi phí thao tác không hằng số, miễn là ta mô hình hóa đúng \(c_i\) và chứng minh tổng chi phí khấu hao bị chặn.

## 23. Quy trình thực hiện một chứng minh khấu hao

Khi một thao tác riêng lẻ có thể đắt nhưng có vẻ hiếm gặp, hãy làm theo các bước:

1. **Xác định chuỗi thao tác.** Có bao nhiêu thao tác và trạng thái ban đầu là gì?
2. **Định nghĩa chi phí thực tế.** Đếm sao chép, so sánh, lật bit, cập nhật nút hoặc I/O.
3. **Tìm sự kiện gây chi phí lớn.** Ví dụ mảng đầy, ngăn xếp bỏ nhiều phần tử hoặc bộ đếm có nhiều bit 1 cuối.
4. **Xác định điều gì ngăn sự kiện lặp quá thường xuyên.** Có thể là sức chứa tăng theo cấp số nhân, mỗi phần tử chỉ bị lấy ra một lần, hoặc bit cao chỉ lật sau nhiều lần tăng.
5. **Chọn phương pháp.** Dùng tổng hợp nếu đếm trực tiếp được; kế toán nếu có thể gắn tín dụng; thế năng nếu trạng thái có đại lượng tích lũy tự nhiên.
6. **Chứng minh điều kiện tín dụng hoặc thế năng.** Ngân quỹ không âm hoặc \(\Phi(D)\ge0\).
7. **Tính phí khấu hao từng loại thao tác.** Không bỏ qua chi phí nền.
8. **Cộng trên toàn chuỗi.** Dùng tổng phí hoặc tổng khử liên tiếp.
9. **Suy ra cận mỗi thao tác.** Chia tổng cận cho \(m\) khi phù hợp.
10. **Nêu rõ phạm vi bảo đảm.** Worst-case của một thao tác, amortized trên chuỗi, expected hay một giả định riêng.

## 24. Những lỗi thường gặp

- **Gọi chi phí khấu hao là chi phí trung bình theo xác suất.** Khấu hao là bảo đảm trên chuỗi, không cần phân phối ngẫu nhiên.
- **Cho rằng mọi thao tác đều có chi phí khấu hao bằng chi phí thực tế.** Phí khấu hao có thể lớn hơn hoặc nhỏ hơn chi phí thực tế.
- **Dùng tín dụng âm trong phương pháp kế toán.** Nếu ngân quỹ âm, chứng minh chưa bảo đảm đủ tiền trả cho thao tác đã xảy ra.
- **Chọn thế năng âm nhưng vẫn bỏ qua hạng cuối.** Muốn suy ra tổng thực tế không vượt tổng khấu hao theo lập luận chuẩn, phải kiểm soát \(\Phi(D_m)\) và \(\Phi(D_0)\).
- **Quên thế năng ban đầu.** Công thức tổng luôn có chênh lệch \(\Phi(D_m)-\Phi(D_0)\).
- **Tính số lần sao chép của mảng động thành \(O(m^2)\).** Khi sức chứa nhân đôi, các lần sao chép có kích thước theo cấp số nhân và tổng là \(O(m)\).
- **Cho rằng một lần mở rộng mảng là \(O(1)\).** Một lần mở rộng vẫn có thể sao chép \(\Theta(n)\) phần tử.
- **Nhầm số lần MULTIPOP với số phần tử bị lấy ra.** Một lời gọi có thể lấy nhiều phần tử, nhưng mỗi phần tử chỉ được lấy ra tối đa một lần sau khi được đẩy vào.
- **Dùng thế năng không phản ánh trạng thái.** Hàm thế năng phải được xác định nhất quán cho mọi trạng thái và giúp chặn chi phí.
- **Bỏ qua trạng thái ban đầu hoặc thao tác khởi tạo.** Nếu cấu trúc đã chứa dữ liệu, cần tính hoặc giới hạn chi phí ban đầu.
- **Kết luận khấu hao \(O(1)\) từ một vài ví dụ.** Cần chứng minh cho mọi chuỗi thao tác hợp lệ.
- **Không nêu mô hình chi phí.** Nếu sao chép phần tử lớn hoặc thao tác I/O đắt, giả định chi phí hằng số có thể không đúng.

## 25. Tự kiểm tra

**Câu 1.** Một thao tác có worst-case \(O(n)\) có thể có chi phí khấu hao \(O(1)\) không?

**Đáp án:** Có. Điều đó xảy ra khi thao tác đắt chỉ có thể xuất hiện đủ thưa trong mọi chuỗi hợp lệ để tổng chi phí của chuỗi là tuyến tính theo số thao tác.

**Câu 2.** Vì sao thêm \(m\) phần tử vào mảng động nhân đôi có tổng chi phí sao chép \(O(m)\)?

**Đáp án:** Các lần sao chép có kích thước \(1,2,4,\ldots,2^k\). Tổng cấp số nhân nhỏ hơn \(2m\), nên tổng sao chép là \(O(m)\); cộng \(m\) lần ghi vẫn là \(O(m)\).

**Câu 3.** Trong phương pháp kế toán, điều kiện nào bảo đảm phí khấu hao đủ trả chi phí thực tế?

**Đáp án:** Ngân quỹ tín dụng phải không âm ở mọi thời điểm; tổng phí đã thu phải ít nhất bằng tổng chi phí thực tế đã phát sinh.

**Câu 4.** Với ngăn xếp có PUSH, POP và MULTIPOP, nên chọn thế năng nào?

**Đáp án:** Số phần tử hiện có trong ngăn xếp. PUSH làm tăng thế năng một đơn vị; POP và MULTIPOP làm giảm đúng số phần tử bị lấy ra.

**Câu 5.** Với bộ đếm nhị phân, vì sao thế năng bằng số bit 1 cho chi phí khấu hao hằng số?

**Đáp án:** Nếu có \(t\) bit 1 cuối bị lật về 0 và một bit 0 được lật thành 1, chi phí thực tế là \(t+1\), độ thay đổi thế năng là \(1-t\), nên chi phí khấu hao bằng 2.

**Câu 6.** Chi phí khấu hao \(O(1)\) của append có nghĩa mọi lần thêm đều chạy trong \(O(1)\) không?

**Đáp án:** Không. Lần thêm kích hoạt mở rộng vẫn có thể tốn \(O(n)\); \(O(1)\) khấu hao là cận phân bổ trên cả chuỗi thao tác.

---

Phân tích khấu hao giải thích vì sao một cấu trúc dữ liệu có thể chứa thao tác đắt nhưng vẫn xử lý hiệu quả một chuỗi dài. Phương pháp tổng hợp đếm trực tiếp tổng công việc; phương pháp kế toán dùng tín dụng thu từ thao tác rẻ để trả cho thao tác đắt; phương pháp thế năng dùng chênh lệch trạng thái để tạo cùng một lập luận dưới dạng công thức. Với mảng động nhân đôi, ngăn xếp có MULTIPOP và bộ đếm nhị phân, tổng chi phí của \(m\) thao tác là \(O(m)\), nên chi phí khấu hao mỗi thao tác là \(O(1)\). Kết luận này không xóa bỏ worst-case của từng thao tác và không dựa vào xác suất.
