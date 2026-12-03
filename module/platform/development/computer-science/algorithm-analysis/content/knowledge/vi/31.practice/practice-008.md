# Chứng minh chi phí khấu hao cho cả chuỗi cập nhật

Một thao tác riêng lẻ có thể rất đắt, nhưng một chuỗi dài các thao tác vẫn có tổng chi phí nhỏ. Ví dụ, một lần thêm phần tử vào mảng động có thể phải cấp phát vùng nhớ mới và sao chép hàng nghìn phần tử; tuy nhiên, việc mở rộng dung lượng chỉ xảy ra thỉnh thoảng. Phân tích khấu hao (amortized analysis) chứng minh chi phí trung bình trên mỗi thao tác trong **mọi chuỗi thao tác hợp lệ**, kể cả khi có những bước tốn kém.

Bài học này thực hành ba cách chứng minh: phương pháp tổng hợp (aggregate method), phương pháp kế toán (accounting method) và phương pháp thế năng (potential method). Ta sẽ áp dụng chúng cho ngăn xếp có thao tác multipop và mảng động tăng dung lượng theo cấp số nhân, rồi kiểm tra cách cộng cận cho toàn bộ chuỗi cập nhật.

## 1. Chi phí trường hợp xấu nhất và chi phí khấu hao

Giả sử một cấu trúc dữ liệu nhận chuỗi \(m\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Gọi \(c_i\) là chi phí thực tế của thao tác thứ \(i\). Tổng chi phí của chuỗi là:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Phân tích trường hợp xấu nhất riêng lẻ tìm một cận cho từng \(c_i\). Nếu một thao tác có thể tốn \(\Theta(n)\), ta có thể chỉ thu được cận \(\Theta(n)\) cho thao tác đó. Nhưng cấu trúc dữ liệu có thể không cho phép nhiều thao tác đắt như vậy xảy ra liên tiếp.

Phân tích khấu hao tìm một cận \(a\) sao cho:

\[
C(\sigma)\leq a\,m
\]

với mọi chuỗi hợp lệ có \(m\) thao tác, thường giả sử trạng thái ban đầu được xác định rõ. Khi đó chi phí khấu hao trung bình trên mỗi thao tác không vượt quá \(a\).

Đây là một bảo đảm theo chuỗi, không phải kỳ vọng theo phân phối xác suất. Không cần giả sử đầu vào ngẫu nhiên hay các thao tác xuất hiện độc lập.

## 2. Phương pháp tổng hợp (aggregate method)

Phương pháp tổng hợp phân tích trực tiếp tổng chi phí của toàn chuỗi:

1. Xác định số lần mỗi loại công việc có thể xảy ra.
2. Cộng chi phí của tất cả công việc trong chuỗi.
3. Chặn tổng bằng một hàm của số thao tác \(m\).
4. Chia cho \(m\) để thu được chi phí khấu hao trung bình.

Không cần gán một mức chi phí khấu hao riêng cho từng loại thao tác. Chỉ cần chứng minh tổng chi phí bị chặn.

### 2.1. Ví dụ: ngăn xếp có multipop

Xét ngăn xếp hỗ trợ ba thao tác:

- **PUSH(x):** thêm một phần tử lên đỉnh.
- **POP():** lấy và xóa phần tử trên đỉnh nếu ngăn xếp không rỗng.
- **MULTIPOP(k):** lấy tối đa \(k\) phần tử trên đỉnh, dừng sớm nếu ngăn xếp rỗng.

Giả sử một lần thêm hoặc xóa một phần tử có chi phí \(O(1)\). PUSH và POP có chi phí \(O(1)\), nhưng MULTIPOP(k) có thể tốn \(O(k)\).

Nếu chỉ nhìn một thao tác, ta có thể kết luận MULTIPOP(k) tốn \(O(k)\). Tuy nhiên, xét một chuỗi gồm \(m\) thao tác bắt đầu từ ngăn xếp rỗng:

- Mỗi PUSH thêm đúng một phần tử.
- Một phần tử đã được thêm chỉ có thể bị xóa một lần.
- Mỗi POP hoặc MULTIPOP chỉ xóa những phần tử đang tồn tại.

Vì vậy, tổng số lần xóa phần tử trong toàn chuỗi không vượt quá tổng số lần thêm phần tử. Nếu có \(p\) lần PUSH, tổng số phần tử bị xóa không vượt quá \(p\leq m\).

Gọi \(q\) là số thao tác POP và MULTIPOP. Tổng chi phí bị chặn bởi:

\[
C(\sigma)=O(p+q)=O(m).
\]

Do đó chi phí khấu hao trung bình là:

\[
\frac{C(\sigma)}{m}=O(1).
\]

Một thao tác MULTIPOP có thể tốn nhiều thời gian, nhưng tổng số phần tử bị xóa qua cả chuỗi chỉ bị chặn bởi số phần tử từng được thêm.

## 3. Phương pháp kế toán (accounting method)

Phương pháp kế toán gán cho mỗi thao tác một khoản phí khấu hao \(\widehat c_i\). Khoản phí có thể lớn hơn hoặc nhỏ hơn chi phí thực tế \(c_i\):

- Nếu \(\widehat c_i>c_i\), phần chênh lệch được giữ lại thành **tín dụng** (credit).
- Nếu \(\widehat c_i<c_i\), thao tác dùng tín dụng đã tích lũy để trả phần chi phí còn thiếu.

Điều kiện quan trọng là số tín dụng không bao giờ âm. Nếu luôn giữ được điều kiện này, tổng chi phí thực tế không vượt tổng phí khấu hao đã thu.

### 3.1. Kế toán cho ngăn xếp

Với ngăn xếp bắt đầu rỗng, ta gán phí như sau:

| Thao tác | Chi phí thực tế | Phí khấu hao | Cách sử dụng tín dụng |
|---|---:|---:|---|
| PUSH | 1 | 2 | 1 trả cho thao tác, 1 lưu trên phần tử mới |
| POP | 1 | 0 | Dùng 1 tín dụng gắn với phần tử bị xóa |
| MULTIPOP(k) | \(t\leq k\) | 0 | Dùng 1 tín dụng cho mỗi phần tử bị xóa |

Mỗi phần tử được thêm vào mang theo một tín dụng. Phần tử đó chỉ bị xóa tối đa một lần, nên tín dụng của nó đủ trả chi phí xóa. Không thao tác nào phải dùng tín dụng của một phần tử chưa từng được thêm.

Nếu có \(m\) thao tác, tổng phí khấu hao không vượt \(2m\). Do tín dụng không âm:

\[
C(\sigma)\leq \sum_{i=1}^{m}\widehat c_i\leq2m.
\]

Suy ra chi phí khấu hao trung bình là \(O(1)\) cho mỗi thao tác.

Phương pháp kế toán giúp chỉ ra cụ thể thao tác nào đã trả trước cho công việc tương lai. Khi thiết kế chứng minh, cần nói rõ tín dụng được gắn với đối tượng nào và vì sao đối tượng đó không thể bị tiêu tiền nhiều lần.

## 4. Phương pháp thế năng (potential method)

Phương pháp thế năng mô tả tín dụng bằng một hàm số của trạng thái cấu trúc dữ liệu. Gọi \(D_i\) là trạng thái sau thao tác thứ \(i\), và:

\[
\Phi_i=\Phi(D_i)
\]

là thế năng của trạng thái đó.

Chi phí khấu hao của thao tác \(i\) được định nghĩa:

\[
\widehat c_i=c_i+\Phi_i-\Phi_{i-1}.
\]

Nếu thao tác làm thế năng tăng, chi phí khấu hao lớn hơn chi phí thực tế vì ta đang tích lũy công việc có thể trả sau. Nếu thế năng giảm, thao tác có thể dùng phần đã tích lũy để trả cho công việc hiện tại.

Cộng qua \(m\) thao tác:

\[
\begin{aligned}
\sum_{i=1}^{m}\widehat c_i
&=\sum_{i=1}^{m}c_i
+\sum_{i=1}^{m}(\Phi_i-\Phi_{i-1})\\
&=C(\sigma)+\Phi_m-\Phi_0.
\end{aligned}
\]

Các số hạng thế năng ở giữa triệt tiêu, chỉ còn thế năng cuối và đầu. Vì vậy:

\[
C(\sigma)=\sum_{i=1}^{m}\widehat c_i+\Phi_0-\Phi_m.
\]

Nếu chọn \(\Phi_0=0\) và bảo đảm \(\Phi_i\geq0\) cho mọi trạng thái, ta có:

\[
C(\sigma)\leq\sum_{i=1}^{m}\widehat c_i.
\]

Do đó, nếu mỗi chi phí khấu hao bị chặn bởi một hằng số \(a\), tổng chi phí thực tế không vượt \(am\).

## 5. Ví dụ đầy đủ: mảng động tăng gấp đôi

Xét một mảng động có dung lượng \(M\) và đang chứa \(n\) phần tử. Khi thêm một phần tử:

- Nếu \(n<M\), ghi phần tử mới vào ô kế tiếp với chi phí 1.
- Nếu \(n=M\), cấp phát mảng mới có dung lượng \(2M\), sao chép \(M\) phần tử cũ rồi ghi phần tử mới.

Theo mô hình đơn giản, một lần thêm không mở rộng tốn 1 đơn vị; một lần thêm có mở rộng tốn \(M+1\) đơn vị.

### 5.1. Phân tích tổng hợp

Giả sử bắt đầu với mảng rỗng có dung lượng 1 và thực hiện \(m\) lần thêm. Các lần mở rộng xảy ra khi dung lượng hiện tại đã đầy: từ 1 lên 2, từ 2 lên 4, từ 4 lên 8, v.v.

Nếu lần mở rộng cuối cùng sao chép \(2^j\) phần tử, tổng số phần tử được sao chép qua mọi lần mở rộng là:

\[
1+2+4+\cdots+2^j<2^{j+1}\leq2m.
\]

Ngoài chi phí sao chép, mỗi lần thêm ghi một phần tử mới, tổng cộng \(m\) đơn vị. Vì vậy:

\[
C(m)<2m+m=3m.
\]

Suy ra chi phí khấu hao trung bình của thao tác thêm là nhỏ hơn 3, tức \(O(1)\).

### 5.2. Phân tích bằng thế năng

Gọi \(n\) là số phần tử đang chứa và \(M\) là dung lượng mảng. Chọn hàm thế năng:

\[
\Phi(n,M)=\max(0,2n-M).
\]

Thế năng luôn không âm. Với mảng ban đầu rỗng, \(\Phi(0,1)=0\).

**Trường hợp 1: thêm phần tử mà không mở rộng.**

Chi phí thực tế là \(c=1\). Dung lượng \(M\) không đổi, số phần tử tăng từ \(n\) lên \(n+1\). Từ công thức thế năng, mức tăng không vượt quá 2:

\[
\Delta\Phi=\Phi(n+1,M)-\Phi(n,M)\leq2.
\]

Do đó:

\[
\widehat c=c+\Delta\Phi\leq1+2=3.
\]

**Trường hợp 2: thêm phần tử khi mảng đầy.**

Trước thao tác, \(n=M\). Ta sao chép \(M\) phần tử, ghi phần tử mới và tăng dung lượng thành \(2M\). Chi phí thực tế là:

\[
c=M+1.
\]

Thế năng trước khi thêm:

\[
\Phi_{\text{trước}}=2M-M=M.
\]

Sau khi thêm, số phần tử là \(M+1\) và dung lượng là \(2M\), nên:

\[
\Phi_{\text{sau}}=2(M+1)-2M=2.
\]

Vì vậy:

\[
\Delta\Phi=2-M.
\]

Chi phí khấu hao của lần mở rộng là:

\[
\widehat c=(M+1)+(2-M)=3.
\]

Trong cả hai trường hợp, chi phí khấu hao không vượt 3. Với \(m\) lần thêm và thế năng ban đầu bằng 0:

\[
C(m)\leq\sum_{i=1}^{m}\widehat c_i\leq3m.
\]

Vậy thao tác thêm có chi phí khấu hao \(O(1)\), dù một số lần thêm riêng lẻ phải sao chép \(\Theta(M)\) phần tử.

## 6. So sánh ba phương pháp

| Phương pháp | Cách chứng minh | Đại lượng cần giữ |
|---|---|---|
| Tổng hợp | Chặn trực tiếp tổng chi phí của chuỗi | Số lần từng loại công việc xuất hiện |
| Kế toán | Thu phí trước, giữ tín dụng để trả công việc sau | Số tín dụng không âm |
| Thế năng | Gán tín dụng bằng hàm của trạng thái | Thế năng không âm và tổng thay đổi triệt tiêu |

Ba phương pháp có thể cho cùng một kết quả nhưng phù hợp với các kiểu lập luận khác nhau:

- Dùng tổng hợp khi có thể đếm tổng số lần một phần tử bị xử lý.
- Dùng kế toán khi muốn giải thích trực quan thao tác nào trả trước cho thao tác nào.
- Dùng thế năng khi trạng thái có thể mô tả bằng một hàm số gọn và thay đổi của hàm đó dễ phân tích.

## 7. Cách chọn hàm thế năng

Một hàm thế năng tốt phải phản ánh đúng công việc có thể xảy ra trong tương lai. Có thể tìm hàm bằng cách:

1. Xác định thao tác nào có chi phí đột biến.
2. Tìm trạng thái tích lũy sau các thao tác rẻ trước đó.
3. Gán thế năng lớn hơn khi cấu trúc tiến gần điều kiện gây thao tác đắt.
4. Kiểm tra mức tăng thế năng ở thao tác rẻ.
5. Kiểm tra mức giảm thế năng ở thao tác đắt có đủ bù chi phí thực tế không.
6. Bảo đảm thế năng đầu và cuối đáp ứng điều kiện để cộng cận.

Ví dụ mảng động dùng \(\Phi(n,M)=\max(0,2n-M)\): khi mảng gần đầy, thế năng tăng; khi mở rộng, thế năng giảm mạnh và bù cho chi phí sao chép.

Không phải mọi hàm không âm đều hữu ích. Một hàm có thể quá nhỏ để bù thao tác đắt, hoặc tăng quá nhanh khiến chi phí khấu hao của thao tác rẻ không còn bị chặn.

## 8. Cách kiểm tra một chứng minh cho cả chuỗi

Khi đọc hoặc viết chứng minh khấu hao, hãy kiểm tra:

1. Trạng thái ban đầu đã được nêu rõ chưa? Ví dụ ngăn xếp rỗng hoặc mảng có dung lượng 1.
2. Chi phí thực tế của từng loại thao tác có được xác định không?
3. Tổng chi phí đã tính cả sao chép, cấp phát hoặc xử lý phần tử chưa?
4. Nếu dùng tổng hợp, số lần một phần tử có thể bị xử lý có bị chặn đúng không?
5. Nếu dùng kế toán, tín dụng có bao giờ âm hoặc bị dùng hai lần không?
6. Nếu dùng thế năng, \(\Phi_i\) có được định nghĩa trên mọi trạng thái hợp lệ và luôn không âm không?
7. Tổng \(\sum(\Phi_i-\Phi_{i-1})\) có được rút gọn chính xác thành \(\Phi_m-\Phi_0\) không?
8. Hằng số cộng do trạng thái ban đầu có được giữ lại khi cần không?
9. Kết luận là cận cho mọi chuỗi thao tác hay chỉ cho một chuỗi ví dụ?

## 9. Những lỗi thường gặp

1. **Lấy trung bình các chi phí xấu nhất riêng lẻ.** Chi phí khấu hao phải được chứng minh trên toàn chuỗi, không phải bằng cách lấy trung bình tùy ý các cận từng thao tác.
2. **Quên chi phí sao chép.** Một lần mở rộng mảng phải tính cả việc di chuyển các phần tử cũ.
3. **Đếm một phần tử bị xóa nhiều lần.** Trong ngăn xếp, mỗi phần tử chỉ có thể được thêm một lần và xóa một lần.
4. **Dùng tín dụng chưa được tạo.** Phương pháp kế toán phải chỉ rõ thao tác nào đã tích lũy tín dụng.
5. **Chọn thế năng có thể âm.** Khi đó không thể bỏ thế năng cuối một cách tùy tiện.
6. **Đảo dấu trong công thức khấu hao.** Quy ước đang dùng là \(\widehat c_i=c_i+\Phi_i-\Phi_{i-1}\).
7. **Chỉ chứng minh cho trạng thái điển hình.** Cận phải đúng với mọi trạng thái và chuỗi thao tác hợp lệ trong phạm vi bài toán.

## 10. Bài tập tự kiểm tra

**Bài 1 — Ngăn xếp.** Một chuỗi bắt đầu với ngăn xếp rỗng và có \(m\) thao tác PUSH, POP, MULTIPOP. Hãy chứng minh tổng số lần xóa phần tử không vượt số lần thêm, rồi suy ra tổng chi phí là \(O(m)\).

**Bài 2 — Kế toán.** Với ngăn xếp, gán phí khấu hao 2 cho PUSH và 0 cho POP/MULTIPOP. Chỉ rõ tín dụng còn lại trên mỗi phần tử và chứng minh không thao tác nào cần tín dụng âm.

**Bài 3 — Mảng động.** Với mảng có dung lượng tăng gấp đôi, dùng \(\Phi(n,M)=\max(0,2n-M)\). Tính chi phí khấu hao của một lần thêm không mở rộng và một lần thêm gây mở rộng.

**Bài 4 — So sánh.** Nêu một tình huống mà phương pháp tổng hợp ngắn gọn hơn phương pháp thế năng, và một tình huống mà hàm thế năng làm chứng minh dễ hơn.

## 11. Mẫu trình bày kết quả

Một lời giải hoàn chỉnh có thể theo khuôn:

- **Mô hình:** mô tả trạng thái ban đầu, các thao tác và chi phí thực tế.
- **Phương pháp:** chọn tổng hợp, kế toán hoặc thế năng.
- **Lập luận:** chứng minh cận tổng hoặc bất đẳng thức khấu hao cho từng thao tác.
- **Cộng chuỗi:** chỉ rõ cách các chi phí hoặc số hạng thế năng triệt tiêu.
- **Kết luận:** viết cận tổng \(C(\sigma)\leq am+\beta\) và chi phí khấu hao trung bình \(O(1)\), hoặc cận phù hợp khác.

Mục tiêu của phân tích khấu hao là chứng minh một giới hạn cho toàn bộ chuỗi cập nhật. Một thao tác đắt không làm hỏng cận nếu những thao tác trước đó đã tạo đủ điều kiện hoặc tín dụng để trả cho nó; điều quan trọng là tổng chi phí luôn bị chặn theo số thao tác của chuỗi.
