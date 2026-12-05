# Thế năng ban đầu, cận dưới thế năng và tổng dạng triệt tiêu

Phương pháp thế năng (potential method) phân tích chi phí khấu hao bằng cách gán cho mỗi trạng thái của cấu trúc dữ liệu một giá trị thế năng. Thế năng biểu diễn lượng công việc đã được tích lũy hoặc phần chi phí có thể dùng để bù cho các thao tác tốn kém trong tương lai. Chi phí khấu hao của một thao tác bằng chi phí thực tế cộng với độ thay đổi thế năng.

Ý tưởng cốt lõi nằm ở tổng dạng triệt tiêu (telescoping sum). Khi cộng chi phí khấu hao của nhiều thao tác liên tiếp, các thế năng ở trạng thái trung gian triệt tiêu từng cặp. Chỉ còn thế năng ban đầu và thế năng cuối cùng. Vì thế, muốn suy ra cận trên cho tổng chi phí thực tế, ta phải biết thế năng ban đầu và một cận dưới của thế năng ở trạng thái cuối.

Nếu thế năng luôn không âm, thế năng cuối không thể nhỏ hơn 0. Nếu thế năng chỉ được bảo đảm lớn hơn hoặc bằng một hằng số \(L\), ta phải giữ lại \(L\) trong phép tính. Bỏ qua thế năng ban đầu hoặc giả định thế năng cuối bằng 0 khi chưa có căn cứ đều có thể làm sai kết luận phân tích.

Bài học này thuộc chương **Phân tích khấu hao** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào thế năng ban đầu, cận dưới của hàm thế năng, công thức tổng dạng triệt tiêu và cách dùng chúng để chứng minh cận cho cả chuỗi thao tác.

## 1. Chi phí thực tế và trạng thái của cấu trúc

Xét một cấu trúc dữ liệu trải qua chuỗi \(m\) thao tác:

\[
\sigma_1,\sigma_2,\ldots,\sigma_m.
\]

Gọi:

- \(D_0\) là trạng thái ban đầu trước thao tác thứ nhất.
- \(D_i\) là trạng thái sau khi thực hiện thao tác \(\sigma_i\).
- \(c_i\) là chi phí thực tế của thao tác \(\sigma_i\), đo theo mô hình đã chọn.
- \(\Phi(D_i)\) là thế năng được gán cho trạng thái \(D_i\).

Chi phí thực tế có thể đếm số phép so sánh, phép gán, lần di chuyển phần tử, cấp phát bộ nhớ hoặc một tổ hợp các thao tác nguyên thủy. Điều quan trọng là phải định nghĩa nhất quán mô hình chi phí trước khi phân tích.

Hàm \(\Phi\) là công cụ toán học. Cấu trúc dữ liệu không nhất thiết phải lưu một biến thế năng trong chương trình. Ta có thể tính \(\Phi(D)\) từ các thuộc tính của trạng thái, chẳng hạn số phần tử trong stack, số bit 1 của bộ đếm hoặc số phần tử vượt quá dung lượng của một bảng.

## 2. Định nghĩa chi phí khấu hao bằng thế năng

Với thao tác thứ \(i\), chi phí khấu hao được định nghĩa:

\[
\boxed{
\widehat{c_i}
=c_i+\Phi(D_i)-\Phi(D_{i-1})
}
\]

Trong đó:

- \(c_i\) là chi phí thao tác thực tế.
- \(\Phi(D_{i-1})\) là thế năng trước thao tác.
- \(\Phi(D_i)\) là thế năng sau thao tác.
- \(\widehat{c_i}\) là chi phí khấu hao được dùng trong phân tích.

Nếu thao tác làm thế năng tăng, phần tăng được cộng vào chi phí khấu hao. Ta có thể hiểu thao tác đã tích lũy thêm công việc cho tương lai.

Nếu thao tác làm thế năng giảm, độ thay đổi thế năng âm và chi phí khấu hao nhỏ hơn chi phí thực tế. Phần giảm được dùng như một khoản tín dụng đã tích lũy từ các thao tác trước.

Chi phí khấu hao của một thao tác có thể âm. Điều đó không có nghĩa thao tác thực tế có chi phí âm; nó chỉ có nghĩa thao tác đang giải phóng nhiều thế năng hơn chi phí thực tế mà nó tiêu tốn.

## 3. Tổng dạng triệt tiêu

Cộng công thức chi phí khấu hao cho \(m\) thao tác:

\[
\sum_{i=1}^{m}\widehat{c_i}
=\sum_{i=1}^{m}
\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right).
\]

Tách các tổng:

\[
\sum_{i=1}^{m}\widehat{c_i}
=\sum_{i=1}^{m}c_i
+\sum_{i=1}^{m}\Phi(D_i)
-\sum_{i=1}^{m}\Phi(D_{i-1}).
\]

Viết riêng các số hạng thế năng:

\[
\begin{aligned}
&[\Phi(D_1)+\Phi(D_2)+\cdots+\Phi(D_m)]\\
-&[\Phi(D_0)+\Phi(D_1)+\cdots+\Phi(D_{m-1})].
\end{aligned}
\]

Mọi thế năng ở trạng thái trung gian xuất hiện một lần với dấu cộng và một lần với dấu trừ. Chúng triệt tiêu, chỉ còn hai đầu mút:

\[
\Phi(D_m)-\Phi(D_0).
\]

Do đó:

\[
\boxed{
\sum_{i=1}^{m}\widehat{c_i}
=\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0)
}
\]

Chuyển vế, ta nhận được công thức quan trọng nhất:

\[
\boxed{
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m).
}
\]

Tổng chi phí thực tế bằng tổng chi phí khấu hao cộng thế năng ban đầu trừ thế năng cuối cùng.

## 4. Vì sao cần cận dưới của thế năng?

Giả sử ta đã chứng minh tổng chi phí khấu hao không vượt quá một cận \(A\):

\[
\sum_{i=1}^{m}\widehat{c_i}\leq A.
\]

Muốn chặn tổng chi phí thực tế, ta dùng:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m).
\]

Nếu biết mọi trạng thái hợp lệ đều thỏa:

\[
\Phi(D)\geq L,
\]

thì đặc biệt:

\[
\Phi(D_m)\geq L.
\]

Suy ra:

\[
\boxed{
\sum_{i=1}^{m}c_i
\leq A+\Phi(D_0)-L.
}
\]

Đây là lý do phải nêu rõ cận dưới của thế năng. Ta không cần biết chính xác thế năng cuối cùng; chỉ cần một cận dưới đủ tốt.

Trường hợp thường gặp nhất là \(\Phi(D)\geq0\). Khi đó \(L=0\) và:

\[
\boxed{
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\widehat{c_i}+\Phi(D_0).
}
\]

Nếu trạng thái ban đầu có thế năng bằng 0, công thức còn đơn giản:

\[
\sum_{i=1}^{m}c_i
\leq\sum_{i=1}^{m}\widehat{c_i}.
\]

Nhưng không được mặc định \(\Phi(D_0)=0\). Điều đó chỉ đúng khi hàm thế năng và trạng thái ban đầu thực sự cho giá trị 0.

## 5. Thế năng không âm là điều kiện đủ, không phải điều kiện bắt buộc

Một hàm thế năng có thể nhận giá trị âm. Điều cần thiết để dùng công thức khấu hao là thế năng phải có cận dưới trên mọi trạng thái có thể xuất hiện trong chuỗi đang phân tích.

Ví dụ, nếu:

\[
\Phi(D)\geq -5
\]

với mọi trạng thái hợp lệ, ta chọn \(L=-5\) và suy ra:

\[
\sum c_i
\leq
\sum\widehat{c_i}+\Phi(D_0)+5.
\]

Ta cũng có thể chuẩn hóa hàm thế năng bằng cách dịch lên:

\[
\Psi(D)=\Phi(D)-L.
\]

Khi đó \(\Psi(D)\geq0\). Đồng thời:

\[
\Psi(D_i)-\Psi(D_{i-1})
=\Phi(D_i)-\Phi(D_{i-1}),
\]

nên chi phí khấu hao không thay đổi. Thế năng ban đầu sau chuẩn hóa là:

\[
\Psi(D_0)=\Phi(D_0)-L.
\]

Vì vậy, điều kiện cốt lõi là có một cận dưới hữu hạn và ta phải đưa khoảng cách từ thế năng ban đầu đến cận dưới vào kết quả.

## 6. Phân biệt cận dưới thế năng với cận dưới độ phức tạp

Hai khái niệm có tên gần nhau nhưng ý nghĩa khác nhau:

- **Cận dưới của thế năng:** một số \(L\) sao cho \(\Phi(D)\geq L\) với mọi trạng thái hợp lệ. Nó giúp biến tổng chi phí khấu hao thành cận trên cho tổng chi phí thực tế.
- **Cận dưới độ phức tạp:** một phát biểu như \(\Omega(n)\), cho biết bài toán hoặc thuật toán cần ít nhất một lượng công việc tăng theo \(n\) trong mô hình cụ thể.

Cận dưới thế năng không nói thuật toán cần ít nhất \(L\) phép toán. Nó là giới hạn của hàm phân tích trạng thái, không phải cận độ phức tạp của bài toán.

## 7. Ví dụ số về tổng dạng triệt tiêu

Giả sử ba thao tác có chi phí thực tế:

\[
c_1=3,\qquad c_2=7,\qquad c_3=2.
\]

Thế năng tại bốn trạng thái:

\[
\Phi(D_0)=4,\quad
\Phi(D_1)=6,\quad
\Phi(D_2)=3,\quad
\Phi(D_3)=2.
\]

Tính chi phí khấu hao:

\[
\widehat{c_1}=3+(6-4)=5,
\]

\[
\widehat{c_2}=7+(3-6)=4,
\]

\[
\widehat{c_3}=2+(2-3)=1.
\]

Tổng chi phí khấu hao:

\[
5+4+1=10.
\]

Tổng chi phí thực tế:

\[
3+7+2=12.
\]

Theo công thức triệt tiêu:

\[
10+\Phi(D_0)-\Phi(D_3)
=10+4-2=12.
\]

Các thế năng trung gian 6 và 3 đã triệt tiêu hoàn toàn. Nếu biết thế năng luôn không âm, ta chỉ cần dùng cận:

\[
\sum c_i\leq10+4=14.
\]

Cận 14 không chặt bằng chi phí thực tế 12, nhưng vẫn là một cận trên đúng. Nếu biết thế năng luôn ít nhất 2, ta có cận tốt hơn:

\[
\sum c_i\leq10+4-2=12.
\]

## 8. Thế năng ban đầu không nhất thiết bằng 0

Trạng thái ban đầu có thể đã chứa dữ liệu hoặc công việc tích lũy từ trước. Khi đó thế năng ban đầu có thể dương.

Giả sử một cấu trúc bắt đầu với:

\[
\Phi(D_0)=p_0
\]

và thế năng luôn không âm. Nếu mỗi thao tác có chi phí khấu hao không vượt quá \(a\), thì:

\[
\sum_{i=1}^{m}\widehat{c_i}\leq ma.
\]

Suy ra:

\[
\boxed{
\sum_{i=1}^{m}c_i\leq ma+p_0.
}
\]

Số hạng \(p_0\) là tín dụng có sẵn trong trạng thái ban đầu theo mô hình phân tích. Nó có thể bù cho những thao tác thực tế đắt hơn mức khấu hao.

Nếu \(p_0=O(1)\), số hạng này không làm thay đổi bậc tiệm cận khi \(m\) lớn. Nếu \(p_0=O(n)\), không được bỏ nó khi kết luận cận theo \(n\).

### 8.1. Ví dụ stack không rỗng lúc bắt đầu

Giả sử stack ban đầu có \(s_0\) phần tử và hàm thế năng là số phần tử hiện có:

\[
\Phi(D)=|S|.
\]

Khi đó:

\[
\Phi(D_0)=s_0.
\]

Nếu thực hiện \(p\) lần push và các thao tác pop hoặc multipop, ta sẽ chứng minh chi phí khấu hao của mỗi push không quá 2, còn mỗi thao tác lấy phần tử có chi phí khấu hao không quá 0. Do thế năng cuối không âm:

\[
T_{\mathrm{total}}\leq2p+s_0.
\]

Nếu quên thế năng ban đầu, ta chỉ chứng minh được cận \(2p\) trong trường hợp stack ban đầu rỗng. Với stack đã có phần tử, cận đó có thể thiếu phần chi phí cần thiết để lấy các phần tử ban đầu ra.

### 8.2. Chi phí khởi tạo phải được hạch toán

Thế năng ban đầu không phải nguồn tài nguyên miễn phí. Nếu cấu trúc ban đầu được tạo bằng một quá trình có chi phí mà bài toán yêu cầu tính từ đầu, phải cộng chi phí xây dựng đó:

\[
T_{\mathrm{end-to-end}}
=T_{\mathrm{init}}+T_{\mathrm{operations}}.
\]

Phân tích chỉ bắt đầu tại \(D_0\) có thể xem \(D_0\) là trạng thái được cung cấp sẵn, nhưng khi đó kết luận chỉ áp dụng cho chuỗi thao tác sau thời điểm bắt đầu. Nếu thế năng \(p_0\) phản ánh công việc đã trả trong quá trình khởi tạo, không được tính tín dụng đó như thể nó xuất hiện miễn phí.

## 9. Ví dụ kinh điển: stack với multipop

Xét stack hỗ trợ ba thao tác:

- **PUSH(x):** thêm một phần tử vào đỉnh.
- **POP():** lấy một phần tử ở đỉnh nếu stack không rỗng.
- **MULTIPOP(k):** lấy tối đa \(k\) phần tử ở đỉnh, dừng khi đủ \(k\) phần tử hoặc stack rỗng.

Nếu đếm mỗi lần thêm hoặc lấy một phần tử là một đơn vị chi phí:

- PUSH có chi phí thực tế 1.
- POP có chi phí thực tế 1 nếu stack không rỗng.
- MULTIPOP(k) có chi phí thực tế bằng số phần tử thực sự bị lấy ra.

Một lần MULTIPOP(k) có thể tốn \(\Theta(k)\), nên cận xấu nhất riêng lẻ không hằng số.

Chọn hàm thế năng:

\[
\boxed{\Phi(D)=\text{số phần tử hiện có trong stack}.}
\]

Ta có:

\[
\Phi(D)\geq0
\]

và nếu stack ban đầu rỗng thì \(\Phi(D_0)=0\).

### 9.1. Phân tích PUSH

Một thao tác push:

- Tốn chi phí thực tế \(c_i=1\).
- Làm số phần tử tăng 1, nên \(\Delta\Phi=+1\).

Chi phí khấu hao:

\[
\widehat{c_i}=1+1=2.
\]

Mỗi push nạp thêm một đơn vị thế năng để có thể trả cho một lần lấy phần tử trong tương lai.

### 9.2. Phân tích POP

Nếu stack không rỗng:

- Chi phí thực tế \(c_i=1\).
- Số phần tử giảm 1, nên \(\Delta\Phi=-1\).

Chi phí khấu hao:

\[
\widehat{c_i}=1-1=0.
\]

Thao tác pop dùng một đơn vị thế năng đã tích lũy khi phần tử được đưa vào.

Nếu stack rỗng và thao tác được định nghĩa là trả về ngay, chi phí thực tế bằng 0, thế năng không đổi và chi phí khấu hao cũng bằng 0.

### 9.3. Phân tích MULTIPOP

Giả sử thao tác lấy thực sự \(r\) phần tử, với:

\[
r=\min(k,|S|).
\]

Khi đó:

- Chi phí thực tế \(c_i=r\).
- Số phần tử trong stack giảm \(r\), nên \(\Delta\Phi=-r\).

Chi phí khấu hao:

\[
\widehat{c_i}=r-r=0.
\]

Một lần multipop có thể tốn nhiều thời gian thực tế, nhưng nó tiêu thụ đúng lượng thế năng đã tích lũy từ các lần push trước đó.

### 9.4. Cận cho cả chuỗi

Gọi \(p\) là số lần push. Tổng chi phí khấu hao không vượt quá \(2p\). Với stack ban đầu rỗng:

\[
\sum c_i
\leq\sum\widehat{c_i}
\leq2p.
\]

Nếu stack ban đầu có \(s_0\) phần tử, thế năng ban đầu là \(s_0\), nên:

\[
T(m)\leq2p+s_0.
\]

Kết quả cho thấy một chuỗi push, pop và multipop có tổng chi phí tuyến tính theo số thao tác cộng số phần tử ban đầu, dù một thao tác multipop riêng lẻ có thể tốn tuyến tính theo số phần tử bị lấy.

## 10. Ví dụ: bộ đếm nhị phân

Xét bộ đếm nhị phân tăng dần một đơn vị. Mỗi lần tăng, các bit 1 ở cuối được đổi thành 0, rồi bit 0 đầu tiên phía trái được đổi thành 1.

Ví dụ:

~~~text
0111
1000
~~~

Lần tăng này lật bốn bit: ba bit 1 thành 0 và một bit 0 thành 1.

Nếu phân tích từng lần tăng độc lập, một lần tăng có thể lật nhiều bit. Với bộ đếm \(b\) bit, một lần tăng có thể tốn \(O(b)\) thao tác.

Chọn thế năng:

\[
\boxed{\Phi(D)=\text{số bit 1 trong bộ đếm}.}
\]

Thế năng không âm và bằng 0 khi bộ đếm ban đầu là 0.

### 10.1. Chi phí thực tế và thay đổi thế năng

Giả sử một lần tăng có \(t\) bit 1 liên tiếp ở cuối, sau đó là một bit 0 được đổi thành 1:

- Có \(t\) bit bị đổi từ 1 thành 0.
- Có một bit bị đổi từ 0 thành 1.
- Số bit bị lật là \(t+1\).
- Số bit 1 giảm \(t\), rồi tăng 1.

Vì vậy:

\[
c_i=t+1,
\]

\[
\Delta\Phi=1-t.
\]

Chi phí khấu hao:

\[
\widehat{c_i}
=(t+1)+(1-t)=2.
\]

Mỗi lần tăng có chi phí khấu hao đúng bằng 2 trong mô hình đếm số bit lật, miễn là bộ đếm không tràn khỏi số bit được cấp.

### 10.2. Cận cho nhiều lần tăng

Với \(m\) lần tăng và bộ đếm bắt đầu từ 0:

\[
\sum_{i=1}^{m}\widehat{c_i}=2m.
\]

Thế năng cuối không âm, nên:

\[
\sum_{i=1}^{m}c_i
=2m-\Phi(D_m)
\leq2m.
\]

Do đó tổng số bit lật trong \(m\) lần tăng là \(O(m)\), mặc dù một lần tăng riêng lẻ có thể lật \(O(\log m)\) bit.

Nếu bộ đếm bắt đầu ở một giá trị có \(q_0\) bit 1:

\[
\Phi(D_0)=q_0,
\]

và:

\[
\sum c_i\leq2m+q_0.
\]

Số bit 1 ban đầu là phần thế năng có sẵn; nó phải được giữ lại trong cận.

## 11. Một thế năng có thể tăng rồi giảm

Thế năng không cần giảm đơn điệu theo thời gian. Nó có thể tăng ở các thao tác rẻ để tích lũy tín dụng và giảm ở các thao tác đắt để giải phóng tín dụng.

Ví dụ với stack:

- Push làm thế năng tăng 1.
- Pop làm thế năng giảm 1.
- Multipop làm thế năng giảm theo số phần tử lấy ra.

Một chuỗi có thể có dạng:

\[
0\to1\to2\to3\to1\to2\to0.
\]

Các đoạn tăng và giảm đều hợp lệ. Điều kiện cần cho cận tổng là thế năng không đi xuống dưới cận dưới đã chọn.

Không cần chứng minh thế năng luôn tăng hoặc luôn giảm. Cần chứng minh nó được chặn dưới trên mọi trạng thái có thể xuất hiện.

## 12. Tổng dạng triệt tiêu theo từng đoạn

Đôi khi ta chỉ phân tích một đoạn thao tác từ thời điểm \(a+1\) đến \(b\), thay vì từ đầu toàn bộ quá trình. Khi đó:

\[
\sum_{i=a+1}^{b}\widehat{c_i}
=\sum_{i=a+1}^{b}c_i
+\Phi(D_b)-\Phi(D_a).
\]

Suy ra:

\[
\sum_{i=a+1}^{b}c_i
=\sum_{i=a+1}^{b}\widehat{c_i}
+\Phi(D_a)-\Phi(D_b).
\]

Nếu \(\Phi(D)\geq L\), ta được:

\[
\sum_{i=a+1}^{b}c_i
\leq
\sum_{i=a+1}^{b}\widehat{c_i}
+\Phi(D_a)-L.
\]

Vì vậy, một phân tích có thể được bắt đầu tại bất kỳ trạng thái nào, miễn là thế năng của trạng thái bắt đầu được tính đúng. Không được lấy thế năng ban đầu của toàn hệ thống thay cho thế năng tại điểm bắt đầu của đoạn đang xét.

## 13. Cận thế năng phụ thuộc kích thước đầu vào

Cận dưới có thể phụ thuộc tham số bài toán. Ví dụ, với mỗi kích thước \(n\), hàm thế năng có thể thỏa:

\[
\Phi_n(D)\geq L(n).
\]

Khi đó:

\[
\sum c_i
\leq
\sum\widehat{c_i}+\Phi_n(D_0)-L(n).
\]

Để kết luận tổng chi phí là \(O(f(n))\), cần kiểm tra cả ba thành phần:

- Tổng chi phí khấu hao có cận \(O(f(n))\) hay không.
- Thế năng ban đầu có bậc bao nhiêu.
- Cận dưới \(L(n)\) làm thay đổi số hạng hiệu chỉnh thế nào.

Nếu \(\Phi_n(D_0)-L(n)=O(f(n))\), số hạng hiệu chỉnh không làm tăng bậc vượt quá cận mục tiêu. Nếu nó lớn hơn, phải giữ số hạng đó trong kết luận.

## 14. Dùng dịch hằng số để chuẩn hóa thế năng

Giả sử hàm thế năng \(\Phi\) có cận dưới \(L\), có thể định nghĩa:

\[
\Psi(D)=\Phi(D)-L.
\]

Khi đó \(\Psi(D)\geq0\) và:

\[
\begin{aligned}
\widehat{c_i}^{\,\Psi}
&=c_i+\Psi(D_i)-\Psi(D_{i-1})\\
&=c_i+[\Phi(D_i)-L]-[\Phi(D_{i-1})-L]\\
&=c_i+\Phi(D_i)-\Phi(D_{i-1})\\
&=\widehat{c_i}^{\,\Phi}.
\end{aligned}
\]

Mọi chi phí khấu hao giữ nguyên. Chỉ giá trị thế năng tuyệt đối được dịch đi; các hiệu thế năng không đổi.

Vì vậy, nếu một hàm thế năng dễ tính nhưng có giá trị âm, ta không nhất thiết phải thiết kế lại toàn bộ hàm. Có thể tìm cận dưới rồi dịch hàm lên để áp dụng dạng chuẩn không âm.

## 15. Liên hệ với phương pháp kế toán

Phương pháp kế toán (accounting method) gán cho mỗi loại thao tác một khoản phí khấu hao. Phần phí khấu hao lớn hơn chi phí thực tế được xem như tín dụng lưu lại để trả cho thao tác đắt trong tương lai.

Phương pháp thế năng mô tả tín dụng đó bằng một hàm của trạng thái:

- Phương pháp kế toán theo dõi tín dụng được gán cho từng đối tượng hoặc từng phần tử.
- Phương pháp thế năng gộp tín dụng thành một đại lượng \(\Phi(D)\) của toàn trạng thái.

Nếu mỗi phần tử trong stack mang một đơn vị tín dụng, tổng tín dụng chính là số phần tử trong stack. Khi đó thế năng của stack và tổng tín dụng trong cách kế toán có cùng giá trị.

Phương pháp thế năng thường thuận tiện khi trạng thái có một đại lượng tổng hợp tự nhiên, chẳng hạn số bit 1 hoặc số phần tử đang lưu. Phương pháp kế toán có thể trực quan hơn khi muốn chỉ rõ tín dụng nằm ở từng đối tượng nào.

## 16. Liên hệ với phương pháp tổng hợp

Phương pháp tổng hợp (aggregate method) chặn trực tiếp tổng chi phí của \(m\) thao tác:

\[
\sum_{i=1}^{m}c_i\leq A(m).
\]

Phương pháp thế năng thường tạo ra một chứng minh tổng hợp có cấu trúc:

1. Chọn một hàm \(\Phi(D)\).
2. Tính chi phí khấu hao từng thao tác.
3. Chặn tổng chi phí khấu hao.
4. Dùng cận dưới thế năng cuối và thế năng ban đầu để suy ra tổng chi phí thực tế.

Ba phương pháp phân tích khấu hao có thể chứng minh cùng một kết quả nhưng tổ chức lập luận khác nhau. Phương pháp thế năng hữu ích khi một thao tác đắt làm giảm một đại lượng trạng thái đã tích lũy qua nhiều thao tác rẻ.

## 17. Cách thiết kế hàm thế năng

Một hàm thế năng hữu ích thường có các đặc điểm:

1. **Phụ thuộc trạng thái:** giá trị được xác định từ cấu trúc hiện tại, không cần biết tương lai.
2. **Có cận dưới:** thường chọn \(\Phi(D)\geq0\), hoặc xác định một cận \(L\) hữu hạn.
3. **Phản ánh công việc tích lũy:** trạng thái có nhiều phần tử chờ xử lý hoặc nhiều bit 1 có thể mang thế năng lớn.
4. **Giảm khi thao tác đắt xảy ra:** thao tác tốn nhiều chi phí nên giải phóng thế năng để chi phí khấu hao không quá lớn.
5. **Tăng có kiểm soát khi thao tác rẻ xảy ra:** thao tác rẻ có thể tích lũy tín dụng cho tương lai.
6. **Dễ tính độ thay đổi:** cần tính được \(\Phi(D_i)-\Phi(D_{i-1})\) theo loại thao tác.

Một quy trình thực tế:

- Liệt kê các thao tác và xác định thao tác nào có thể đắt.
- Tìm đại lượng trạng thái giảm khi thao tác đắt thực hiện.
- Định nghĩa thế năng theo đại lượng đó.
- Kiểm tra giá trị nhỏ nhất có thể đạt.
- Tính chi phí khấu hao cho từng loại thao tác.
- Cộng các cận và kiểm tra số hạng ban đầu/cuối.

Không nên chọn một hàm chỉ vì nó luôn không âm. Hàm còn phải làm cho chi phí khấu hao đủ nhỏ để chứng minh cận mong muốn.

## 18. Ví dụ thiết kế hàm thế năng sai

Xét stack với PUSH và MULTIPOP. Nếu chọn:

\[
\Phi(D)=-|S|,
\]

thì thế năng giảm khi push và tăng khi multipop. Một thao tác multipop đắt có thể làm thế năng tăng, khiến chi phí khấu hao còn lớn hơn chi phí thực tế.

Hàm này vẫn có cận dưới nếu số phần tử stack bị giới hạn, nhưng không hỗ trợ mục tiêu phân tích mong muốn. Nếu stack không giới hạn kích thước, hàm \(-|S|\) còn không có cận dưới trên mọi trạng thái.

Hàm:

\[
\Phi(D)=|S|
\]

phù hợp hơn: push tích lũy một đơn vị thế năng, pop và multipop giải phóng đúng số đơn vị tương ứng.

Ví dụ cho thấy hai điều kiện cần được xem riêng:

- Hàm có cận dưới để phép biến đổi tổng hợp hợp lệ.
- Độ thay đổi hàm phải giúp chặn chi phí khấu hao của các thao tác.

## 19. Khi chi phí khấu hao âm

Không có yêu cầu mọi \(\widehat{c_i}\) phải không âm. Chẳng hạn, một thao tác có thể tốn chi phí thực tế 1 nhưng làm thế năng giảm 3:

\[
\widehat{c_i}=1-3=-2.
\]

Điều này có nghĩa thao tác đã giải phóng ba đơn vị thế năng, trong đó một đơn vị trả cho chính thao tác và hai đơn vị còn lại làm giảm tổng chi phí khấu hao.

Một chi phí khấu hao âm riêng lẻ không gây mâu thuẫn. Điều cần kiểm tra là tổng thế năng không thể giảm mãi dưới cận \(L\). Cận dưới ngăn hệ thống sử dụng tín dụng vô hạn không có nguồn gốc.

## 20. Chứng minh cận cho mọi tiền tố của chuỗi

Không chỉ toàn bộ chuỗi, ta có thể áp dụng công thức cho mọi tiền tố gồm \(j\) thao tác:

\[
\sum_{i=1}^{j}c_i
=\sum_{i=1}^{j}\widehat{c_i}
+\Phi(D_0)-\Phi(D_j).
\]

Nếu \(\Phi(D_j)\geq L\) với mọi \(j\), thì:

\[
\sum_{i=1}^{j}c_i
\leq
\sum_{i=1}^{j}\widehat{c_i}+\Phi(D_0)-L.
\]

Điều này hữu ích khi cần chứng minh một giới hạn cho mọi thời điểm, chẳng hạn tổng số lần di chuyển phần tử sau bất kỳ số thao tác nào cũng không vượt quá một hàm đã cho.

## 21. Chi phí thực tế cần được định nghĩa nhất quán

Một chứng minh thế năng chỉ có ý nghĩa trong mô hình chi phí cụ thể. Với một cấu trúc dữ liệu, có thể chọn:

- Một đơn vị cho mỗi lần đọc hoặc ghi phần tử.
- Một đơn vị cho mỗi phép so sánh.
- Một đơn vị cho mỗi lần cấp phát hoặc giải phóng.
- Một đơn vị cho mỗi lần di chuyển phần tử.
- Chi phí có trọng số cho các thao tác khác nhau.

Nếu một lần multipop lấy \(r\) phần tử, ta phải đếm đủ \(r\) lần lấy nếu mô hình chi phí tính theo số phần tử. Nếu chỉ đếm một lời gọi hàm, ta sẽ che mất công việc bên trong.

Tương tự, nếu thao tác có thể cấp phát mảng mới hoặc sao chép dữ liệu, các bước đó phải nằm trong \(c_i\). Thế năng không thể bù cho một chi phí đã bị bỏ khỏi mô hình.

## 22. Thế năng và bộ nhớ

Thế năng là công cụ phân tích thời gian khấu hao, không tự động là lượng bộ nhớ đang sử dụng. Một hàm như số bit 1 có thể liên quan đến trạng thái nhưng không phải số byte được cấp phát.

Nếu muốn phân tích cả thời gian và bộ nhớ:

- Dùng một hàm thế năng để phân tích chi phí thời gian nếu phù hợp.
- Phân tích riêng dung lượng lưu trữ, bộ nhớ phụ và đỉnh sử dụng bộ nhớ.
- Nếu thế năng được diễn giải như tín dụng lưu trữ, cần chỉ rõ mỗi đơn vị tương ứng với tài nguyên nào.

Không được kết luận bộ nhớ \(O(m)\) chỉ vì thế năng có giá trị \(O(m)\). Hai đại lượng có thể liên hệ trong một mô hình cụ thể nhưng không đồng nhất theo định nghĩa.

## 23. Đo thực nghiệm và đối chiếu mô hình

Khi kiểm tra một phân tích khấu hao bằng thực nghiệm, có thể ghi:

- Chi phí thực tế của từng thao tác.
- Giá trị thế năng trước và sau thao tác.
- Chi phí khấu hao tính từ công thức.
- Tổng chi phí thực tế và tổng chi phí khấu hao.
- Thế năng ban đầu, thế năng cuối và cận dưới đã chọn.

Sau một chuỗi, kiểm tra đẳng thức:

\[
\sum c_i
=\sum\widehat{c_i}+\Phi(D_0)-\Phi(D_m).
\]

Nếu hai vế không bằng nhau trong mô hình đếm đã chọn, có thể đã tính sai chi phí thao tác hoặc độ thay đổi thế năng.

Thực nghiệm chỉ kiểm tra các chuỗi đã chạy. Chứng minh cận dưới của thế năng và cận trên chi phí khấu hao mới bảo đảm kết quả cho mọi chuỗi hợp lệ trong mô hình.

## 24. Quy trình áp dụng phương pháp thế năng

Khi phân tích một cấu trúc dữ liệu:

1. **Mô tả trạng thái:** xác định \(D_i\) sau mỗi thao tác.
2. **Định nghĩa chi phí thực tế:** ghi rõ các thao tác nguyên thủy được tính.
3. **Chọn hàm thế năng:** biểu diễn công việc hoặc tín dụng đã tích lũy.
4. **Chứng minh cận dưới:** tìm \(L\) sao cho \(\Phi(D)\geq L\) với mọi trạng thái hợp lệ.
5. **Tính thế năng ban đầu:** xác định chính xác \(\Phi(D_0)\), không mặc định bằng 0.
6. **Tính chi phí khấu hao:** dùng \(\widehat{c_i}=c_i+\Phi(D_i)-\Phi(D_{i-1})\).
7. **Chặn từng loại thao tác:** tìm cận trên phù hợp cho \(\widehat{c_i}\).
8. **Cộng cả chuỗi:** dùng tổng dạng triệt tiêu để bỏ các thế năng trung gian.
9. **Thế cận đầu mút:** suy ra \(\sum c_i\leq\sum\widehat{c_i}+\Phi(D_0)-L\).
10. **Giữ số hạng phụ thuộc đầu vào:** nếu thế năng ban đầu hoặc \(L\) phụ thuộc \(n\), không bỏ qua khi xác định bậc tiệm cận.
11. **Tách chi phí khởi tạo:** cộng riêng nếu bài toán yêu cầu tính từ lúc cấu trúc chưa được tạo.
12. **Kiểm tra bằng chuỗi ví dụ:** đối chiếu đẳng thức tổng để phát hiện sai lệch trong mô hình đếm.

## 25. Những lỗi thường gặp

- **Mặc định thế năng ban đầu bằng 0:** chỉ đúng nếu trạng thái và hàm thế năng cho giá trị đó.
- **Bỏ thế năng cuối mà không có cận dưới:** muốn bỏ \(-\Phi(D_m)\) phải biết thế năng cuối không nhỏ hơn một giá trị xác định.
- **Cho rằng thế năng bắt buộc không âm:** thế năng có thể âm nếu có cận dưới hữu hạn; có thể dịch hàm lên để chuẩn hóa.
- **Nhầm cận dưới thế năng với cận dưới độ phức tạp:** một bên chặn giá trị hàm trạng thái, bên kia chặn số công việc cần thiết.
- **Cộng thế năng trung gian nhiều lần:** các số hạng trung gian triệt tiêu; chỉ còn hai đầu mút.
- **Yêu cầu mọi chi phí khấu hao đều không âm:** một số thao tác có thể có chi phí khấu hao âm.
- **Bỏ qua chi phí khởi tạo:** thế năng ban đầu có thể đại diện cho công việc đã được trả trước; nếu tính toàn bộ quá trình, phải cộng chi phí tạo trạng thái.
- **Dùng hàm thế năng không phản ánh thao tác đắt:** hàm có cận dưới nhưng vẫn có thể làm chi phí khấu hao quá lớn.
- **Tính thiếu chi phí thao tác:** phải đếm các lần lấy, so sánh, di chuyển hoặc cấp phát theo đúng mô hình.
- **Kết luận cận cho từng thao tác từ cận cả chuỗi:** phân tích khấu hao chặn tổng hoặc trung bình theo chuỗi, không nhất thiết chặn chi phí thực tế của mỗi thao tác riêng lẻ.
- **Bỏ số hạng phụ thuộc \(n\):** nếu \(\Phi(D_0)-L(n)\) tăng theo \(n\), phải giữ nó trong cận tổng.
- **Coi thế năng là bộ nhớ thực tế:** đây là đại lượng phân tích, trừ khi mô hình cụ thể gắn nó với một tài nguyên lưu trữ.

## 26. Tự kiểm tra

**Câu 1.** Chi phí khấu hao của thao tác thứ \(i\) được định nghĩa thế nào?

**Đáp án:** \(\widehat{c_i}=c_i+\Phi(D_i)-\Phi(D_{i-1})\), bằng chi phí thực tế cộng độ thay đổi thế năng.

**Câu 2.** Vì sao tổng các độ thay đổi thế năng triệt tiêu?

**Đáp án:** Mỗi trạng thái trung gian xuất hiện một lần với dấu cộng ở thao tác trước và một lần với dấu trừ ở thao tác sau; chỉ còn thế năng cuối trừ thế năng đầu.

**Câu 3.** Công thức tổng chi phí thực tế theo tổng chi phí khấu hao là gì?

**Đáp án:** \(\sum c_i=\sum\widehat{c_i}+\Phi(D_0)-\Phi(D_m)\).

**Câu 4.** Nếu thế năng luôn không nhỏ hơn \(L\), cận trên cho tổng chi phí thực tế là gì?

**Đáp án:** \(\sum c_i\leq\sum\widehat{c_i}+\Phi(D_0)-L\).

**Câu 5.** Vì sao không được mặc định thế năng ban đầu bằng 0?

**Đáp án:** Cấu trúc có thể bắt đầu với dữ liệu hoặc công việc đã tích lũy; khi đó \(\Phi(D_0)\) có thể dương và phải được giữ trong cận.

**Câu 6.** Thế năng có thể nhận giá trị âm không?

**Đáp án:** Có, miễn là có cận dưới hữu hạn trên mọi trạng thái hợp lệ. Có thể dịch hàm lên bằng cách trừ cận dưới để thu được hàm không âm mà không đổi chi phí khấu hao.

**Câu 7.** Vì sao multipop có thể có chi phí thực tế lớn nhưng chi phí khấu hao bằng 0?

**Đáp án:** Nó lấy \(r\) phần tử với chi phí \(r\), đồng thời làm thế năng giảm \(r\); phần giảm bù đúng chi phí thực tế.

**Câu 8.** Thế năng ban đầu lớn có phải tài nguyên miễn phí không?

**Đáp án:** Không. Nếu trạng thái ban đầu được tạo trong phạm vi bài toán, chi phí tạo nó phải được tính riêng. Thế năng ban đầu chỉ là tín dụng phân tích cho chuỗi bắt đầu từ trạng thái đó.

## Kết luận

Phương pháp thế năng định nghĩa chi phí khấu hao bằng chi phí thực tế cộng độ thay đổi thế năng. Khi cộng trên một chuỗi, mọi thế năng trung gian triệt tiêu và chỉ còn thế năng ban đầu cùng thế năng cuối. Nếu thế năng luôn ít nhất \(L\), tổng chi phí thực tế không vượt quá tổng chi phí khấu hao cộng \(\Phi(D_0)-L\). Trường hợp thế năng không âm là trường hợp riêng với \(L=0\), còn thế năng ban đầu chỉ bằng 0 khi trạng thái ban đầu thực sự thỏa điều đó. Ví dụ stack và bộ đếm nhị phân cho thấy thao tác đắt có thể được trả bằng thế năng tích lũy từ các thao tác trước. Một chứng minh đầy đủ phải xác định mô hình chi phí, chứng minh cận dưới của thế năng, tính đúng giá trị ban đầu và không bỏ số hạng đầu mút trong tổng dạng triệt tiêu.
