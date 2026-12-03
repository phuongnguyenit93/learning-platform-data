# Phương pháp tổng hợp và chặn tổng chi phí

Một thao tác trong cấu trúc dữ liệu có thể rất đắt nếu xét riêng lẻ, nhưng hiếm khi phải thực hiện. Ví dụ, một lệnh **multipop(k)** có thể lấy ra hàng trăm phần tử khỏi ngăn xếp; một lần tăng sức chứa của mảng động có thể phải sao chép toàn bộ phần tử đang lưu. Nếu chỉ lấy chi phí lớn nhất của một thao tác để mô tả mọi lần gọi, ta bỏ qua việc các thao tác đắt bị giới hạn bởi lịch sử của cấu trúc dữ liệu.

**Phương pháp tổng hợp** (aggregate method) trong phân tích khấu hao giải quyết vấn đề bằng cách xét một chuỗi gồm \(m\) thao tác hợp lệ và chặn trực tiếp tổng chi phí thực tế của cả chuỗi. Nếu chứng minh được:

\[
C(m)=\sum_{i=1}^{m}c_i\le am+b
\]

với các hằng số \(a,b\) không phụ thuộc vào chuỗi thao tác, thì chi phí khấu hao trung bình trên mỗi thao tác được chặn bởi:

\[
\frac{C(m)}m\le a+\frac bm=O(1).
\]

Bảo đảm này không cần giả định xác suất hoặc phân phối đầu vào. Nó đúng cho mọi chuỗi thao tác hợp lệ thỏa mãn mô hình đã nêu, dù một thao tác riêng lẻ vẫn có thể tốn \(O(n)\).

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phương pháp tổng hợp giúp chuyển từ việc phân tích một thao tác đơn lẻ sang việc đếm tổng số lần phần tử được tạo, di chuyển, đổi trạng thái hoặc loại bỏ. Bài học này trình bày mô hình chi phí, cách xây dựng cận tổng, và ba ví dụ điển hình: ngăn xếp có multipop, bộ đếm nhị phân và mảng động tăng sức chứa theo cấp số nhân.

Sau bài học, người học có thể:

- Định nghĩa tổng chi phí thực tế của một chuỗi thao tác.
- Phân biệt worst-case của một thao tác với cận khấu hao trên cả chuỗi.
- Dùng phương pháp tổng hợp để chứng minh \(C(m)=O(m)\).
- Đếm số lần một phần tử có thể được thêm, lấy ra hoặc di chuyển.
- Dùng tổng cấp số nhân để chặn số lần bit đổi hoặc số phần tử bị sao chép.
- Nêu rõ giả định về trạng thái ban đầu và mô hình tính chi phí.
- Tránh nhầm amortized cost với average-case hoặc expected cost.

## 1. Từ chi phí từng thao tác đến tổng chi phí

Giả sử cấu trúc dữ liệu bắt đầu ở trạng thái \(D_0\) và thực hiện chuỗi:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Gọi \(c_i\) là chi phí thực tế của thao tác \(op_i\). Tổng chi phí của chuỗi là:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Chi phí thực tế có thể được đo bằng số phép so sánh, số lần ghi, số lần đổi chỗ, số lần sao chép, số lần đổi bit hoặc một mô hình đơn vị khác. Cần chọn mô hình phù hợp với thao tác đang phân tích và dùng nhất quán từ đầu đến cuối.

Phương pháp tổng hợp tìm một hàm \(g(m)\) sao cho:

\[
C(\sigma)\le g(m)
\]

với **mọi** chuỗi hợp lệ \(\sigma\) có \(m\) thao tác, bắt đầu từ trạng thái đã quy định. Cận này không phụ thuộc vào cách sắp xếp cụ thể của các thao tác trong chuỗi, ngoài các ràng buộc do cấu trúc dữ liệu đặt ra.

Chi phí khấu hao trung bình trên mỗi thao tác được chặn bởi:

\[
\hat c(m)=\frac{g(m)}m.
\]

Một số trường hợp thường gặp:

| Cận tổng chi phí | Cận khấu hao trung bình |
|---|---|
| \(O(m)\) | \(O(1)\) |
| \(O(m\log m)\) | \(O(\log m)\) |
| \(O(m\sqrt m)\) | \(O(\sqrt m)\) |
| \(O(m^2)\) | \(O(m)\) |

Vì vậy, không phải mọi phân tích tổng hợp đều cho kết quả \(O(1)\). Kết quả phụ thuộc vào cận tổng mà ta chứng minh được.

## 2. Phát biểu bảo đảm khấu hao bằng phương pháp tổng hợp

Giả sử tồn tại hằng số \(a,b\ge0\) sao cho với mọi chuỗi hợp lệ dài \(m\):

\[
C(\sigma)\le am+b.
\]

Khi đó:

\[
\frac{C(\sigma)}m
\le a+\frac bm.
\]

Với \(m\ge1\), biểu thức này bị chặn bởi một hằng số độc lập với \(m\), nên chi phí khấu hao là \(O(1)\) trên mỗi thao tác.

Nếu trạng thái ban đầu đã chứa dữ liệu, cận tổng có thể phụ thuộc vào kích thước ban đầu \(s_0\):

\[
C(\sigma)\le am+bs_0+d.
\]

Khi đó cần nói rõ \(s_0\) là hằng số cố định hay là một tham số đầu vào. Nếu \(s_0\) có thể tăng theo \(m\), không được tự ý bỏ thành phần này khi kết luận cận trên.

Phương pháp tổng hợp không bắt buộc mọi \(c_i\) phải nhỏ. Nó chỉ cần tổng của chúng được chặn. Một chuỗi có thể chứa một vài thao tác đắt, miễn là số lượng hoặc tổng kích thước công việc đắt được kiểm soát bởi cấu trúc của chuỗi.

## 3. Quy trình xây dựng cận tổng

Khi phân tích một cấu trúc dữ liệu, có thể đi theo quy trình sau:

1. **Chọn mô hình chi phí.** Quy định một thao tác cơ bản là gì: một lần ghi, một lần đổi bit, một lần lấy phần tử hay một lần so sánh.
2. **Xét chuỗi tùy ý dài \(m\).** Không chỉ xét một chuỗi ví dụ thuận lợi.
3. **Tách chi phí theo loại công việc.** Chẳng hạn chi phí gọi thao tác, số phần tử bị xử lý và số lần sao chép.
4. **Tìm giới hạn vòng đời.** Một phần tử được thêm bao nhiêu lần? Một bit đổi trạng thái bao nhiêu lần? Một phần tử có thể bị sao chép qua những lần mở rộng nào?
5. **Đếm tổng số công việc.** Dùng bất đẳng thức, tổng cấp số nhân hoặc một cận đếm phù hợp.
6. **Cộng các thành phần.** Đảm bảo không bỏ sót chi phí quản lý, kiểm tra hoặc thao tác thất bại nếu mô hình yêu cầu tính chúng.
7. **Chia cho \(m\).** Chỉ sau khi có cận tổng mới kết luận chi phí khấu hao trên mỗi thao tác.
8. **Nêu rõ điều kiện.** Ghi trạng thái ban đầu, quy tắc cập nhật và loại chuỗi mà cận áp dụng.

Ý tưởng quan trọng là đếm một công việc có thể xảy ra bao nhiêu lần trong toàn bộ vòng đời, thay vì nhân chi phí lớn nhất của một lần với số lần gọi.

## 4. Ví dụ 1: ngăn xếp có push, pop và multipop

Xét ngăn xếp hỗ trợ ba thao tác:

- **push(x):** thêm một phần tử lên đỉnh.
- **pop():** lấy và xóa một phần tử ở đỉnh nếu ngăn xếp không rỗng.
- **multipop(k):** lấy tối đa \(k\) phần tử, dừng khi ngăn xếp rỗng.

Nếu ngăn xếp đang có \(n\) phần tử, một lần **multipop(n)** có thể lấy tất cả phần tử. Vì vậy chi phí worst-case của một lần multipop là \(O(n)\).

Tuy nhiên, hãy xét cả chuỗi \(m\) thao tác bắt đầu từ ngăn xếp rỗng. Gọi:

- \(P\): số lần push.
- \(R\): số lần pop.
- \(Q\): số lần multipop.

Ta có:

\[
P+R+Q=m.
\]

Mỗi phần tử được thêm bởi push chỉ có thể bị lấy khỏi ngăn xếp một lần. Do đó, tổng số lần lấy phần tử bởi tất cả pop và multipop không vượt quá \(P\).

Nếu tính một đơn vị cho mỗi lần thêm hoặc lấy phần tử, tổng công việc trên phần tử không vượt quá:

\[
P+P=2P.
\]

Nếu tính thêm một đơn vị chi phí gọi cho mỗi thao tác, tổng chi phí còn không vượt quá:

\[
C(\sigma)\le 2P+R+Q\le2m.
\]

Suy ra:

\[
\frac{C(\sigma)}m\le2=O(1).
\]

Như vậy, mỗi thao tác của cấu trúc có chi phí \(O(1)\) amortized trên mọi chuỗi hợp lệ, mặc dù một lần multipop có thể tốn \(O(n)\).

### Vì sao phép đếm này đúng?

Một phần tử không thể bị lấy ra hai lần nếu nó chưa được thêm lại. Khi phần tử đã bị lấy, nó không còn ở trong ngăn xếp. Để xuất hiện lần nữa, nó phải được thêm bằng một thao tác push mới; lần thêm mới đó được tính riêng trong \(P\).

Lập luận không phụ thuộc vào thứ tự xen kẽ giữa push, pop và multipop. Nó đúng cả khi chuỗi được chọn sau khi quan sát trạng thái hiện tại của ngăn xếp.

### Nếu ngăn xếp không bắt đầu rỗng

Giả sử trạng thái ban đầu có \(s_0\) phần tử. Các phần tử ban đầu cũng có thể bị lấy ra một lần, nên tổng số lần lấy khỏi stack có thể tăng thêm \(s_0\). Khi tính cả chi phí gọi:

\[
C(\sigma)\le P+(P+s_0)+R+Q
\le2m+s_0.
\]

Nếu \(s_0\) là hằng số, cận khấu hao vẫn \(O(1)\). Nếu \(s_0\) tăng theo quy mô chuỗi, phải giữ thành phần \(s_0\) trong phát biểu.

## 5. Ví dụ 2: bộ đếm nhị phân

Xét bộ đếm nhị phân bắt đầu từ 0. Mỗi thao tác increment tăng giá trị bộ đếm thêm 1. Cách thực hiện là lật các bit 1 liên tiếp từ phải sang trái thành 0, rồi lật bit 0 đầu tiên thành 1.

Ví dụ:

    0000 -> 0001
    0001 -> 0010
    0010 -> 0011
    0011 -> 0100
    0100 -> 0101
    0101 -> 0110
    0110 -> 0111
    0111 -> 1000

Một lần tăng có thể lật nhiều bit. Khi bộ đếm có dạng 0111...111, thao tác tiếp theo phải lật nhiều bit 1 thành 0 rồi lật bit cao hơn thành 1. Với bộ đếm \(w\) bit, chi phí worst-case của một lần tăng là \(O(w)\).

Ta dùng phương pháp tổng hợp để đếm tổng số lần lật bit trong \(m\) lần tăng.

Đánh số bit từ 0 ở phía phải:

- Bit 0 đổi sau mỗi lần tăng.
- Bit 1 đổi sau mỗi 2 lần tăng.
- Bit 2 đổi sau mỗi 4 lần tăng.
- Bit \(j\) đổi sau mỗi \(2^j\) lần tăng.

Vì vậy, trong \(m\) lần tăng, bit \(j\) đổi không quá:

\[
\left\lfloor\frac{m}{2^j}\right\rfloor
\]

lần. Tổng số lần lật bit bị chặn bởi:

\[
\begin{aligned}
F(m)
&\le\sum_{j=0}^{\infty}
\left\lfloor\frac{m}{2^j}\right\rfloor\\
&\le m+\frac m2+\frac m4+\frac m8+\cdots\\
&<2m.
\end{aligned}
\]

Nếu tính thêm một số thao tác kiểm tra hằng số cho mỗi lần tăng, tổng chi phí vẫn là \(O(m)\). Do đó, một lần increment có chi phí \(O(1)\) amortized, dù một lần riêng lẻ có thể lật \(w\) bit.

### Vì sao đây là tổng cấp số nhân?

Số lần bit ở vị trí cao đổi ít hơn bit thấp theo cấp số nhân. Tổng số lần lật của tất cả bit vì vậy không phải \(m\cdot w\), mà bị chặn bởi:

\[
m\left(1+\frac12+\frac14+\cdots\right)<2m.
\]

Đây là mẫu đếm hữu ích trong nhiều thuật toán: một loại công việc ở cấp \(j\) chỉ xảy ra sau mỗi \(2^j\) thao tác, nên tổng số lần xuất hiện trên toàn chuỗi có thể bị chặn tuyến tính.

## 6. Ví dụ 3: mảng động tăng sức chứa gấp đôi

Xét mảng động bắt đầu với sức chứa 1. Khi mảng đầy, cấp phát vùng mới có sức chứa gấp đôi rồi sao chép các phần tử cũ sang vùng mới.

Một lần thêm bình thường chỉ ghi phần tử vào ô kế tiếp, tốn \(O(1)\). Một lần thêm làm mảng đầy phải sao chép \(n\) phần tử cũ, nên có chi phí \(O(n)\).

Giả sử thực hiện \(m\) lần thêm. Các lần mở rộng sao chép số phần tử lần lượt là:

\[
1,\ 2,\ 4,\ 8,\ \ldots,\ 2^k
\]

trong đó \(2^k<m\) đối với lần mở rộng cuối cùng có thể xảy ra trong chuỗi \(m\) lần thêm.

Tổng số phần tử bị sao chép là:

\[
1+2+4+\cdots+2^k
=2^{k+1}-1
<2m.
\]

Ngoài việc sao chép, mỗi lần thêm còn ghi phần tử mới một lần, tổng cộng \(m\) lần ghi. Do đó:

\[
C(m)<2m+m=3m.
\]

Suy ra thêm cuối có chi phí \(O(1)\) amortized.

### Những giả định của cận này

- Sức chứa tăng theo hệ số 2 mỗi khi đầy.
- Mỗi lần mở rộng sao chép toàn bộ phần tử hiện có đúng một lần.
- Chi phí ghi một phần tử và sao chép một phần tử được tính là \(O(1)\).
- Chuỗi bắt đầu với sức chứa hằng số hoặc chi phí khởi tạo được tính riêng.

Nếu hệ số tăng là một hằng số \(\alpha>1\), tổng số phần tử sao chép vẫn là tổng cấp số nhân và có cận \(O(m)\), dù hằng số ẩn phụ thuộc vào \(\alpha\). Nếu tăng sức chứa theo từng ô một, số phần tử phải sao chép có thể là:

\[
1+2+\cdots+(m-1)=\Theta(m^2),
\]

khi đó phương pháp tổng hợp chỉ cho cận amortized \(\Theta(m)\) trên mỗi lần thêm.

## 7. So sánh ba mẫu đếm tổng chi phí

Ba ví dụ trên có cách đếm khác nhau nhưng cùng một nguyên tắc: một phần tử hoặc một đơn vị trạng thái không thể phát sinh công việc đắt tùy ý nhiều lần.

| Cấu trúc | Công việc được đếm | Cận tổng trên \(m\) thao tác |
|---|---|---|
| Stack có multipop | Mỗi phần tử được lấy ra tối đa một lần sau khi được thêm | \(O(m)\) |
| Bộ đếm nhị phân | Bit \(j\) đổi tối đa \(\lfloor m/2^j\rfloor\) lần | \(O(m)\) |
| Mảng động nhân đôi | Sao chép theo kích thước \(1,2,4,\ldots\) | \(O(m)\) |

Trong stack, ta đếm theo vòng đời phần tử. Trong bộ đếm nhị phân, ta đếm theo tần suất đổi trạng thái của từng bit. Trong mảng động, ta cộng kích thước các lần sao chép bằng tổng cấp số nhân.

Khi gặp một cấu trúc mới, hãy tìm một trong các đại lượng có thể đếm tương tự: số lần một đối tượng được di chuyển, số lần một mục được xóa, số cấp độ mà nó đi qua, hoặc tần suất một sự kiện xảy ra.

## 8. Tổng chi phí theo từng loại thao tác

Một chuỗi thao tác thường chứa nhiều loại lệnh với chi phí khác nhau. Khi đó, có thể tách:

\[
C(\sigma)=C_1(\sigma)+C_2(\sigma)+\cdots+C_t(\sigma),
\]

trong đó \(C_j\) là tổng chi phí của loại công việc thứ \(j\).

Ví dụ với stack:

\[
C(\sigma)
=
C_{\text{push}}
+
C_{\text{remove}}
+
C_{\text{call}}.
\]

Ta chặn riêng từng thành phần:

\[
C_{\text{push}}\le P,\qquad
C_{\text{remove}}\le P,\qquad
C_{\text{call}}\le m.
\]

Cộng lại được \(C(\sigma)\le2P+m\le3m\). Cận này vẫn là \(O(m)\); hệ số cụ thể phụ thuộc mô hình có tính riêng chi phí gọi hay không.

Cách tách thành phần giúp tránh bỏ sót chi phí. Chẳng hạn, nếu một thao tác có thể quét \(n\) phần tử nhưng mỗi phần tử chỉ bị quét một số lần giới hạn, ta nên đếm tổng số lần quét theo phần tử thay vì chỉ đếm số lời gọi hàm.

## 9. Phương pháp tổng hợp và các loại bảo đảm khác

Phương pháp tổng hợp thuộc phân tích khấu hao. Cần phân biệt nó với worst-case của một thao tác và với trung bình xác suất.

| Loại phân tích | Đối tượng lấy trung bình hoặc cực đại | Cần giả định xác suất? |
|---|---|---|
| Worst-case của một thao tác | Chi phí lớn nhất của một lần gọi | Không |
| Average-case | Chi phí trung bình theo phân phối đầu vào | Có, cần nêu phân phối |
| Expected cost | Kỳ vọng của chi phí trong mô hình ngẫu nhiên | Có, cần nêu biến ngẫu nhiên |
| Amortized bằng phương pháp tổng hợp | Tổng chi phí trên mọi chuỗi thao tác hợp lệ | Không |

Ví dụ, một lần multipop có thể tốn \(O(n)\) worst-case. Tuy nhiên, trên mọi chuỗi \(m\) thao tác bắt đầu từ stack rỗng, tổng chi phí bị chặn bởi \(O(m)\), nên amortized cost là \(O(1)\).

Không có bước nào trong chứng minh cần giả định xác suất để multipop lấy ít phần tử hoặc các thao tác rẻ xuất hiện thường xuyên hơn. Ràng buộc đến từ việc một phần tử chỉ có thể bị lấy ra sau khi được thêm và chỉ có thể bị lấy ra một lần.

## 10. Chọn độ dài chuỗi và trạng thái ban đầu

Một chứng minh tổng hợp cần xác định rõ chuỗi đang được xét.

**Chuỗi bắt đầu từ trạng thái rỗng.** Đây là trường hợp đơn giản trong ví dụ stack: mọi phần tử bị lấy ra đều phải đến từ một thao tác push trong chuỗi.

**Chuỗi bắt đầu từ trạng thái có sẵn dữ liệu.** Phải cộng phần dữ liệu ban đầu có thể bị xử lý. Nếu có \(s_0\) phần tử ban đầu, tổng số lần lấy khỏi stack có thể tăng thêm \(s_0\).

**Chuỗi có thao tác không làm thay đổi trạng thái.** Ví dụ pop trên stack rỗng hoặc multipop(0). Những lệnh này vẫn có thể tốn chi phí kiểm tra và trả kết quả; cần tính chi phí gọi nếu mô hình yêu cầu.

**Chuỗi có giới hạn dung lượng.** Với bộ đếm \(w\) bit, cần nói rõ khi đạt giá trị lớn nhất thì bộ đếm báo tràn, dừng hay quay vòng. Quy tắc này ảnh hưởng trạng thái sau thao tác nhưng không làm mất nguyên tắc đếm số lần bit đổi.

Một cận tổng chỉ đúng trong phạm vi các điều kiện đã chứng minh. Khi thay đổi trạng thái ban đầu hoặc quy tắc thao tác, hãy kiểm tra lại phần đếm.

## 11. Vì sao không thể chỉ lấy chi phí lớn nhất nhân số thao tác?

Nếu một thao tác có worst-case \(O(n)\), nhân cận này với \(m\) lần gọi có thể cho \(O(mn)\). Cách làm đó có thể đúng nhưng quá lỏng nếu thao tác đắt chỉ xảy ra khi cấu trúc đã tích lũy đủ trạng thái.

Ví dụ:

- **multipop** có thể lấy \(n\) phần tử, nhưng tổng số phần tử được lấy không vượt quá số phần tử đã push cộng dữ liệu ban đầu.
- Một lần tăng bộ đếm có thể lật \(w\) bit, nhưng bit cao chỉ đổi sau nhiều lần tăng.
- Một lần resize có thể sao chép \(n\) phần tử, nhưng các lần resize có sức chứa tăng theo cấp số nhân.

Phương pháp tổng hợp khai thác ràng buộc giữa các thao tác để cho cận chặt hơn. Cận amortized không thay thế worst-case của từng thao tác; hai cận trả lời hai câu hỏi khác nhau.

## 12. Các lỗi thường gặp khi chặn tổng chi phí

**Chỉ xét một chuỗi ví dụ.** Cần chứng minh cho mọi chuỗi hợp lệ dài \(m\), không chỉ chuỗi đã quan sát.

**Quên trạng thái ban đầu.** Nếu cấu trúc đã chứa phần tử hoặc bộ đếm bắt đầu ở giá trị khác 0, tổng công việc có thể có thêm thành phần ban đầu.

**Đếm một phần tử nhiều lần hoặc bỏ sót lần xử lý.** Hãy xác định rõ một lần thêm, một lần lấy và một lần di chuyển được tính như thế nào.

**Bỏ qua chi phí kiểm tra.** Một thao tác thất bại hoặc không đổi trạng thái vẫn có thể tốn thời gian gọi, kiểm tra điều kiện và trả kết quả.

**Dùng tổng cấp số nhân sai chiều.** Với mảng động nhân đôi, số phần tử sao chép là \(1+2+4+\cdots\), không phải \(m+m/2+m/4+\cdots\) nếu đang liệt kê kích thước các vùng cũ tại thời điểm resize. Cả hai dạng có thể xuất hiện trong các mô hình khác nhau, nên cần giải thích đúng đại lượng đang cộng.

**Kết luận mọi thao tác riêng lẻ đều \(O(1)\).** Cận tổng \(O(m)\) chỉ cho amortized \(O(1)\). Một thao tác vẫn có thể tốn \(O(n)\).

**Gọi amortized là trung bình xác suất.** Phân tích tổng hợp không lấy kỳ vọng theo phân phối ngẫu nhiên; nó chặn mọi chuỗi hợp lệ.

**Không nêu rõ hệ số tăng của mảng động.** Cận sao chép phụ thuộc quy tắc resize. Tăng gấp đôi cho tổng cấp số nhân có cận tuyến tính; tăng từng ô một có thể dẫn tới tổng bậc hai.

## 13. Quy trình tự kiểm tra một chứng minh tổng hợp

Trước khi kết luận, hãy tự hỏi:

1. Chuỗi có bao nhiêu thao tác và được phép chứa những loại lệnh nào?
2. Trạng thái ban đầu có rỗng không? Nếu không, kích thước ban đầu là bao nhiêu?
3. Đơn vị chi phí được tính là gì?
4. Thành phần nào có thể làm một thao tác riêng lẻ trở nên đắt?
5. Mỗi phần tử, bit hoặc vùng nhớ có thể chịu loại công việc đó tối đa bao nhiêu lần?
6. Tổng công việc được chặn bởi tổng tuyến tính, cấp số nhân hay một hàm khác?
7. Cận có đúng cho mọi chuỗi hợp lệ hay chỉ cho một chuỗi cụ thể?
8. Sau khi có cận tổng, chia cho \(m\) có cho đúng kết luận amortized mong muốn không?
9. Có cần giữ thêm thành phần của trạng thái ban đầu hoặc chi phí khởi tạo không?
10. Đã phân biệt rõ cận khấu hao với worst-case từng thao tác và expected cost chưa?

Nếu chưa trả lời được một trong các câu hỏi này, chứng minh có thể đang thiếu một giả định hoặc một thành phần chi phí.

## 14. Tự kiểm tra cách hiểu

**Tình huống 1.** Phương pháp tổng hợp bắt đầu từ chi phí nào? Bắt đầu từ chi phí thực tế của từng thao tác rồi cộng thành tổng chi phí của cả chuỗi.

**Tình huống 2.** Muốn chứng minh amortized \(O(1)\) cho \(m\) thao tác, cần chặn tổng chi phí thế nào? Cần chứng minh \(C(m)=O(m)\) cho mọi chuỗi hợp lệ.

**Tình huống 3.** Một lần multipop lấy 100 phần tử có thể đắt. Vì sao tổng số lần lấy vẫn bị chặn bởi số lần push? Vì mỗi phần tử phải được thêm trước khi bị lấy và sau khi bị lấy nó rời khỏi stack; một lần push chỉ tạo ra một lượt lấy.

**Tình huống 4.** Trong \(m\) lần tăng bộ đếm nhị phân, bit \(j\) đổi tối đa bao nhiêu lần? Không quá \(\lfloor m/2^j\rfloor\) lần.

**Tình huống 5.** Vì sao tổng số lần lật bit nhỏ hơn \(2m\)? Vì tổng \(m+m/2+m/4+\cdots\) là một cấp số nhân có tổng nhỏ hơn \(2m\).

**Tình huống 6.** Mảng động tăng gấp đôi có tổng số phần tử sao chép lớn hơn \(O(m)\) không? Không. Các lần sao chép có kích thước \(1,2,4,\ldots\), tổng nhỏ hơn \(2m\).

**Tình huống 7.** Cận amortized \(O(1)\) có loại bỏ khả năng một thao tác riêng lẻ tốn \(O(n)\) không? Không. Nó chỉ chặn tổng chi phí của chuỗi.

**Tình huống 8.** Phương pháp tổng hợp có cần phân phối xác suất của thao tác không? Không. Cận được chứng minh cho mọi chuỗi thao tác hợp lệ trong điều kiện đã nêu.

## Kết luận

Phương pháp tổng hợp chứng minh cận khấu hao bằng cách chặn trực tiếp tổng chi phí của một chuỗi thao tác. Nếu mọi chuỗi hợp lệ dài \(m\) có tổng chi phí \(O(m)\), chi phí khấu hao trên mỗi thao tác là \(O(1)\), dù một số thao tác riêng lẻ có thể tốn \(O(n)\). Với stack, mỗi phần tử chỉ được lấy sau khi thêm và tối đa một lần; với bộ đếm nhị phân, bit cao đổi ít thường xuyên theo cấp số nhân; với mảng động nhân đôi, tổng số phần tử sao chép là một cấp số nhân có tổng tuyến tính. Chìa khóa của chứng minh là nêu đúng trạng thái ban đầu, mô hình chi phí và giới hạn số lần mỗi đơn vị dữ liệu có thể phát sinh công việc.