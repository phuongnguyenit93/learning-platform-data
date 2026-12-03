# Phương pháp thế năng và công thức chi phí khấu hao

Trong một cấu trúc dữ liệu, có thao tác rất rẻ ở hầu hết thời điểm nhưng thỉnh thoảng phải thực hiện một lượng công việc lớn. Ví dụ, thêm một phần tử vào mảng động thường chỉ ghi một ô, nhưng khi mảng đầy, thao tác thêm phải cấp phát mảng mới và sao chép toàn bộ phần tử cũ. Nếu chỉ nhìn vào thao tác tốn kém nhất, ta có thể kết luận mọi lần thêm đều tốn tuyến tính; nếu chỉ nhìn vào thao tác thông thường, ta lại bỏ sót chi phí mở rộng.

Phân tích khấu hao (*amortized analysis*) đánh giá tổng chi phí của một chuỗi thao tác và phân bổ chi phí của những lần tốn kém lên các thao tác trong chuỗi. **Phương pháp thế năng** (*potential method*) thực hiện việc phân bổ này bằng cách gán một giá trị thế năng cho trạng thái cấu trúc dữ liệu. Thao tác làm tăng thế năng được xem như tích lũy tín dụng cho công việc tương lai; thao tác làm giảm thế năng sử dụng phần tín dụng đã tích lũy.

## 1. Chi phí thực tế và chi phí khấu hao

Xét một chuỗi \(N\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_N).
\]

Gọi \(D_i\) là trạng thái cấu trúc dữ liệu sau khi thực hiện \(i\) thao tác, với \(D_0\) là trạng thái ban đầu. Gọi \(c_i\) là chi phí thực tế của thao tác \(op_i\). Tổng chi phí thực tế của chuỗi là:

\[
C_N=\sum_{i=1}^{N}c_i.
\]

Chi phí thực tế của một thao tác có thể thay đổi đáng kể. Một lần thêm vào mảng động có thể chỉ tốn một phép ghi, trong khi lần thêm kích hoạt mở rộng có thể sao chép hàng nghìn phần tử.

Phân tích khấu hao gán cho mỗi thao tác một **chi phí khấu hao** \(\widehat{c_i}\). Các giá trị này được thiết kế sao cho tổng chi phí khấu hao chặn trên tổng chi phí thực tế, có thể cộng thêm thế năng ban đầu:

\[
C_N\le\sum_{i=1}^{N}\widehat{c_i}+\Phi(D_0).
\]

Nếu mỗi chi phí khấu hao bị chặn bởi một hằng số \(a\), tức \(\widehat{c_i}\le a\), thì:

\[
C_N\le aN+\Phi(D_0)=O(N)
\]

khi thế năng ban đầu là hằng số. Điều này cho biết tổng chi phí thực tế chia cho số thao tác trong chuỗi bị chặn bởi một hằng số. Nó không khẳng định mọi thao tác riêng lẻ đều có chi phí \(O(1)\).

## 2. Định nghĩa phương pháp thế năng

Phương pháp thế năng gán cho mỗi trạng thái \(D\) một giá trị:

\[
\Phi(D)\ge0.
\]

Hàm \(\Phi\) được gọi là **hàm thế năng** (*potential function*). Giá trị này không nhất thiết là đại lượng vật lý; nó là công cụ toán học biểu diễn lượng công việc tương lai đã được tích lũy hoặc phần chi phí có thể dùng để thanh toán.

Với thao tác thứ \(i\), chi phí khấu hao được định nghĩa:

\[
\boxed{
\widehat{c_i}
=c_i+\Phi(D_i)-\Phi(D_{i-1}).
}
\]

Hay viết gọn:

\[
\widehat{c_i}=c_i+\Delta\Phi_i,
\]

trong đó:

\[
\Delta\Phi_i=\Phi(D_i)-\Phi(D_{i-1}).
\]

Có ba tình huống:

- Nếu thao tác làm tăng thế năng, \(\Delta\Phi_i>0\), chi phí khấu hao lớn hơn chi phí thực tế. Phần chênh lệch được xem là khoản tích lũy cho công việc tương lai.
- Nếu thao tác làm giảm thế năng, \(\Delta\Phi_i<0\), chi phí khấu hao nhỏ hơn chi phí thực tế. Phần thế năng giảm xuống bù cho công việc đang thực hiện.
- Nếu thế năng không đổi, chi phí khấu hao bằng chi phí thực tế.

Chi phí khấu hao của một thao tác có thể lớn hơn, nhỏ hơn hoặc thậm chí âm so với chi phí thực tế. Điều quan trọng là tổng của chúng phải cung cấp cận trên hợp lệ cho tổng chi phí thực tế.

## 3. Chứng minh công thức bằng tổng rút gọn

Thay định nghĩa chi phí khấu hao vào tổng \(N\) thao tác:

\[
\begin{aligned}
\sum_{i=1}^{N}\widehat{c_i}
&=\sum_{i=1}^{N}
\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=\sum_{i=1}^{N}c_i
+\sum_{i=1}^{N}\left(\Phi(D_i)-\Phi(D_{i-1})\right).
\end{aligned}
\]

Khai triển tổng thế năng:

\[
\begin{aligned}
&(\Phi(D_1)-\Phi(D_0))\\
&+(\Phi(D_2)-\Phi(D_1))\\
&+\cdots\\
&+(\Phi(D_N)-\Phi(D_{N-1})).
\end{aligned}
\]

Các số hạng ở giữa triệt tiêu từng cặp. Chỉ còn:

\[
\Phi(D_N)-\Phi(D_0).
\]

Vì vậy:

\[
\boxed{
\sum_{i=1}^{N}\widehat{c_i}
=C_N+\Phi(D_N)-\Phi(D_0).
}
\]

Biến đổi lại:

\[
C_N
=\sum_{i=1}^{N}\widehat{c_i}
+\Phi(D_0)-\Phi(D_N).
\]

Do \(\Phi(D_N)\ge0\):

\[
\boxed{
C_N\le
\sum_{i=1}^{N}\widehat{c_i}+\Phi(D_0).
}
\]

Nếu trạng thái ban đầu có thế năng bằng 0, tổng chi phí thực tế không vượt tổng chi phí khấu hao:

\[
C_N\le\sum_{i=1}^{N}\widehat{c_i}.
\]

Đây là cơ sở của phương pháp thế năng. Điều kiện thế năng không âm bảo đảm ta không kết luận thiếu chi phí ở cuối chuỗi. Nếu chọn một hàm thế năng chỉ bị chặn dưới bởi hằng số \(-K\), vẫn có thể dùng chứng minh tương tự và cộng thêm \(K\) vào cận.

## 4. Cách thiết kế hàm thế năng

Hàm thế năng tốt cần phản ánh được công việc có thể phát sinh trong tương lai. Có thể bắt đầu bằng các câu hỏi:

1. Trạng thái nào khiến một thao tác tương lai trở nên tốn kém?
2. Thao tác rẻ nào tạo ra trạng thái đó?
3. Đại lượng nào trong cấu trúc tăng khi công việc tương lai tích lũy?
4. Khi thao tác tốn kém xảy ra, đại lượng đó giảm bao nhiêu?
5. Có thể chứng minh thế năng luôn không âm trên mọi trạng thái đạt tới không?

Một hàm thế năng hữu ích thường có các đặc điểm:

- Dễ tính từ trạng thái hiện tại.
- Không âm hoặc có một cận dưới đã biết.
- Tăng khi cấu trúc tích lũy công việc tương lai.
- Giảm khi thao tác tiêu thụ phần công việc đã tích lũy.
- Giúp biểu thức chi phí khấu hao của từng loại thao tác có một cận đơn giản.

Không có một hàm thế năng duy nhất đúng cho mọi bài toán. Một bài toán có thể có nhiều lựa chọn; mục tiêu là tìm hàm vừa đúng vừa giúp phép tính ngắn gọn.

## 5. Ví dụ 1: ngăn xếp với MULTIPOP

Xét ngăn xếp hỗ trợ ba thao tác:

- **PUSH(x):** thêm một phần tử vào đỉnh.
- **POP():** lấy và xóa phần tử ở đỉnh.
- **MULTIPOP(k):** lấy tối đa \(k\) phần tử ở đỉnh, dừng khi ngăn xếp rỗng.

Giả sử chi phí thực tế được tính theo số phần tử được thêm hoặc lấy ra. Một PUSH tốn 1; POP tốn 1; MULTIPOP(k) lấy \(t=\min(k,s)\) phần tử thì tốn \(t\), trong đó \(s\) là kích thước ngăn xếp trước thao tác.

### Chọn hàm thế năng

Chọn thế năng bằng số phần tử hiện có trong ngăn xếp:

\[
\boxed{\Phi(D)=s.}
\]

Hàm này không âm vì kích thước ngăn xếp luôn không âm. Mỗi phần tử được đẩy vào làm thế năng tăng một đơn vị; mỗi phần tử bị lấy ra làm thế năng giảm một đơn vị.

### Tính chi phí khấu hao

| Thao tác | Chi phí thực tế | Thay đổi thế năng | Chi phí khấu hao |
|---|---:|---:|---:|
| PUSH | \(1\) | \(+1\) | \(2\) |
| POP trên ngăn xếp không rỗng | \(1\) | \(-1\) | \(0\) |
| MULTIPOP(k) lấy \(t\) phần tử | \(t\) | \(-t\) | \(0\) |

Với PUSH:

\[
\widehat c_{\mathrm{push}}=1+(s+1-s)=2.
\]

Với POP:

\[
\widehat c_{\mathrm{pop}}=1+(s-1-s)=0.
\]

Với MULTIPOP(k), kích thước giảm \(t\), nên:

\[
\widehat c_{\mathrm{multipop}}=t-t=0.
\]

Nếu một chuỗi có \(N\) thao tác bắt đầu từ ngăn xếp rỗng, tổng chi phí khấu hao không vượt quá \(2\) lần số thao tác PUSH, và do đó không vượt quá \(2N\). Theo chứng minh tổng rút gọn:

\[
\boxed{C_N\le2N.}
\]

Vì vậy, chi phí khấu hao của mỗi thao tác bị chặn bởi hằng số, kể cả khi một lần MULTIPOP riêng lẻ có thể lấy ra \(\Theta(n)\) phần tử.

### Trực giác

Mỗi lần PUSH trả trước 2 đơn vị: một đơn vị cho thao tác thêm hiện tại và một đơn vị được giữ dưới dạng thế năng của phần tử trong ngăn xếp. Khi phần tử bị POP hoặc MULTIPOP lấy ra, thế năng giảm và thanh toán cho chi phí lấy phần tử đó. Một phần tử không thể bị lấy ra nhiều hơn một lần sau khi được thêm, nên khoản tích lũy này đủ để trả cho mọi lần lấy.

## 6. Ví dụ 2: mảng động tăng gấp đôi dung lượng

Xét một mảng động có:

- \(n\): số phần tử đang lưu.
- \(m\): dung lượng hiện tại.
- \(0\le n\le m\).

Thao tác APPEND(x) thêm một phần tử vào cuối mảng. Nếu \(n<m\), chỉ cần ghi phần tử mới. Nếu \(n=m\), mảng đầy và phải:

1. Cấp phát mảng mới có dung lượng \(2m\).
2. Sao chép \(m\) phần tử cũ.
3. Ghi phần tử mới.

Nếu đếm một lần ghi hoặc sao chép là một đơn vị chi phí, thao tác thông thường tốn 1; thao tác mở rộng tốn \(m+1\).

Một thao tác mở rộng có chi phí tuyến tính, nhưng nó không xảy ra sau mỗi lần thêm. Ta dùng thế năng để chứng minh chuỗi \(N\) lần thêm có tổng chi phí tuyến tính.

### Chọn hàm thế năng

Giả sử dung lượng ban đầu là \(m=2\), và sau mỗi lần mở rộng dung lượng được nhân đôi. Chọn:

\[
\boxed{
\Phi(n,m)=
\begin{cases}
\dfrac m2-n,& n<\dfrac m2,\\[6pt]
2n-m,& n\ge\dfrac m2.
\end{cases}
}
\]

Hàm này không âm trên mọi trạng thái hợp lệ:

- Nếu \(n<m/2\), thì \(m/2-n>0\).
- Nếu \(n\ge m/2\), thì \(2n-m\ge0\).

Ở trạng thái ban đầu \(n=0,m=2\), ta có \(\Phi(0,2)=1\), là một hằng số.

### Trường hợp không cần mở rộng

Nếu \(n<m\), thao tác thêm chỉ ghi một phần tử, nên chi phí thực tế là:

\[
c_i=1.
\]

Nếu trước thao tác \(n<m/2\), thế năng giảm một đơn vị khi thêm phần tử cho đến khi đạt nửa dung lượng. Khi đó:

\[
\widehat c_i=1-1=0.
\]

Nếu trước thao tác \(n\ge m/2\) và \(n<m\), thế năng tăng hai đơn vị:

\[
\widehat c_i=1+2=3.
\]

Vì vậy, mọi lần thêm không mở rộng đều có chi phí khấu hao không vượt quá 3.

### Trường hợp phải mở rộng

Khi mảng đầy, trạng thái trước thao tác có \(n=m\). Thế năng trước thao tác:

\[
\Phi_{\mathrm{before}}=2m-m=m.
\]

Sau khi mở rộng, dung lượng mới là \(2m\) và số phần tử là \(m+1\). Thế năng mới:

\[
\Phi_{\mathrm{after}}
=2(m+1)-2m=2.
\]

Do đó:

\[
\Delta\Phi=2-m.
\]

Chi phí thực tế của thao tác là \(m+1\), nên chi phí khấu hao:

\[
\begin{aligned}
\widehat c_i
&=(m+1)+(2-m)\\
&=3.
\end{aligned}
\]

Như vậy, cả thao tác thông thường và thao tác mở rộng đều có chi phí khấu hao không vượt quá 3. Với \(N\) lần thêm:

\[
C_N\le3N+\Phi(D_0)
=3N+1.
\]

Suy ra:

\[
\boxed{C_N\in O(N).}
\]

Tổng chi phí thực tế chia cho số lần thêm là \(O(1)\), dù riêng lần kích hoạt mở rộng vẫn có chi phí thực tế \(O(n)\).

## 7. Diễn giải thế năng như khoản tín dụng

Có thể hình dung thế năng là số tín dụng đang được giữ trong cấu trúc dữ liệu:

- Một thao tác làm thế năng tăng đã nạp thêm tín dụng.
- Một thao tác làm thế năng giảm đã sử dụng tín dụng để thanh toán công việc.
- Thế năng cuối cùng không âm, nên tổng số tín dụng đã sử dụng không thể vượt quá lượng tín dụng ban đầu cộng với lượng được nạp trong chuỗi.

Trong ví dụ ngăn xếp, mỗi phần tử đang nằm trong ngăn xếp tương ứng với một đơn vị thế năng. Trong mảng động, thế năng biểu diễn phần công việc sao chép đã được tích lũy trước những lần mở rộng tiếp theo.

Đây là trực giác để chọn hàm thế năng, nhưng chứng minh vẫn phải dựa trên công thức:

\[
\widehat c_i=c_i+\Delta\Phi_i
\]

và điều kiện thế năng bị chặn dưới.

## 8. So sánh ba phương pháp phân tích khấu hao

Ba cách tiếp cận thường gặp là phương pháp tổng hợp (*aggregate method*), phương pháp kế toán (*accounting method*) và phương pháp thế năng (*potential method*).

| Phương pháp | Cách lập luận | Đại lượng chính |
|---|---|---|
| Tổng hợp | Tính trực tiếp tổng chi phí của \(N\) thao tác | \(\sum c_i\) |
| Kế toán | Thu phí khấu hao cho từng thao tác và giữ tín dụng | Tín dụng còn lại |
| Thế năng | Gán tín dụng cho trạng thái và đo mức thay đổi qua thao tác | \(\Phi(D_i)-\Phi(D_{i-1})\) |

Phương pháp thế năng đặc biệt thuận tiện khi có thể mô tả trạng thái bằng một vài đại lượng như kích thước ngăn xếp, số phần tử, dung lượng mảng hoặc số phần tử đã được đánh dấu. Nó cũng cho phép một công thức thống nhất để tính chi phí khấu hao cho từng thao tác.

## 9. Phân biệt khấu hao với thời gian kỳ vọng

Phân tích khấu hao không cần giả thiết xác suất. Cận khấu hao phải đúng với mọi chuỗi thao tác hợp lệ theo mô hình đã chọn.

Ví dụ, nếu chứng minh mỗi thao tác thêm vào mảng động có chi phí khấu hao không quá 3, ta có cận tổng \(3N+1\) cho bất kỳ chuỗi \(N\) lần thêm nào, bất kể chuỗi đó được chọn ngẫu nhiên hay do một đối thủ tạo ra.

Ngược lại, thời gian kỳ vọng lấy trung bình theo một phân bố xác suất cụ thể. Một thuật toán có thời gian kỳ vọng nhỏ có thể vẫn có chuỗi thao tác rất tốn kém; phân tích khấu hao giải quyết vấn đề bằng cách chặn tổng chi phí của cả chuỗi.

Hai kỹ thuật có thể được dùng cùng nhau. Chẳng hạn, một cấu trúc dữ liệu ngẫu nhiên có thể có chi phí kỳ vọng cho mỗi thao tác và đồng thời có chi phí tái cấp phát được phân tích khấu hao. Khi báo cáo kết quả, cần nêu rõ cận nào đến từ xác suất và cận nào đến từ khấu hao.

## 10. Những điều kiện và giới hạn cần nêu

Khi dùng phương pháp thế năng, cần kiểm tra:

1. **Trạng thái được xác định rõ:** \(D_i\) phải chứa đủ thông tin để tính chi phí tương lai mà hàm thế năng muốn đại diện.
2. **Thế năng bị chặn dưới:** thường chọn \(\Phi(D)\ge0\) cho mọi trạng thái hợp lệ.
3. **Chi phí thực tế được định nghĩa nhất quán:** cần nói rõ đang đếm phép ghi, phép sao chép, phép so sánh hay một mô hình chi phí khác.
4. **Chi phí khấu hao được chặn:** phải chứng minh \(\widehat c_i\le a\) hoặc một cận phù hợp cho từng loại thao tác.
5. **Thế năng ban đầu được tính:** nếu \(\Phi(D_0)\ne0\), phải giữ số hạng này trong cận tổng.
6. **Miền chuỗi thao tác được nêu rõ:** cận chỉ áp dụng cho các thao tác và trạng thái được mô hình hóa.

Thế năng không tự làm một thao tác tốn kém trở nên rẻ hơn. Nó chỉ chứng minh rằng chi phí lớn của một số thao tác được bù bởi phần thế năng đã tích lũy từ các thao tác trước.

## 11. Những lỗi thường gặp

- **Quên hiệu thế năng:** công thức đúng là \(c_i+\Phi(D_i)-\Phi(D_{i-1})\), không phải chỉ cộng thế năng mới.
- **Đảo dấu:** khi thế năng giảm, chi phí khấu hao phải giảm so với chi phí thực tế.
- **Không chứng minh thế năng bị chặn dưới:** nếu thế năng có thể giảm không giới hạn, tổng chi phí khấu hao có thể không chặn được tổng chi phí thực tế.
- **Bỏ thế năng ban đầu:** khi \(\Phi(D_0)\ne0\), cận tổng phải cộng số hạng này.
- **Đồng nhất chi phí khấu hao với chi phí thực tế:** một thao tác có thể có chi phí thực tế lớn nhưng chi phí khấu hao nhỏ nhờ đã tích lũy thế năng.
- **Cho rằng mỗi thao tác đều có worst-case \(O(1)\):** cận khấu hao \(O(1)\) giới hạn tổng chi phí của chuỗi, không phải cận cho từng thao tác riêng.
- **Nhầm khấu hao với kỳ vọng:** phương pháp thế năng không cần phân bố xác suất.
- **Chọn thế năng khó tính hoặc không phản ánh công việc tương lai:** hàm quá phức tạp có thể khiến việc chứng minh không tạo ra cận hữu ích.

## 12. Quy trình áp dụng phương pháp thế năng

Khi phân tích một cấu trúc dữ liệu, có thể làm theo trình tự:

1. Liệt kê các loại thao tác và định nghĩa chi phí thực tế \(c_i\) của từng loại.
2. Mô tả trạng thái \(D_i\) trước và sau mỗi thao tác.
3. Xác định công việc tương lai có thể phát sinh và đại lượng trạng thái đại diện cho công việc đó.
4. Đề xuất hàm thế năng \(\Phi(D)\), ưu tiên hàm dễ tính và bị chặn dưới.
5. Tính \(\Delta\Phi_i=\Phi(D_i)-\Phi(D_{i-1})\) cho từng loại thao tác.
6. Tính chi phí khấu hao \(\widehat c_i=c_i+\Delta\Phi_i\).
7. Chứng minh chi phí khấu hao có cận trên phù hợp.
8. Cộng các chi phí khấu hao và dùng tổng rút gọn để suy ra cận cho tổng chi phí thực tế.
9. Nêu rõ cận là cho chuỗi thao tác nào, điều kiện ban đầu và mô hình chi phí được dùng.

Phương pháp thế năng biến việc phân tích một chuỗi thao tác thành việc tìm một hàm trạng thái phù hợp. Khi thế năng không âm và chi phí khấu hao của từng thao tác được chặn, công thức tổng rút gọn bảo đảm tổng chi phí thực tế được kiểm soát. Đây là công cụ quan trọng để giải thích vì sao cấu trúc dữ liệu có thể có một vài thao tác rất tốn kém nhưng vẫn đạt chi phí khấu hao hằng số trên mỗi thao tác trong cả chuỗi.
