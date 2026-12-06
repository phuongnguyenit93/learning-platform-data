# Phân phối đồ vật phân biệt vào hộp phân biệt

## 1. Mô hình bài toán

Trong nhiều bài toán đếm, ta cần phân phối một tập đồ vật vào một tập hộp. Hai yếu tố quyết định cách đếm là:

- **Đồ vật phân biệt:** ta nhận biết được từng đồ vật. Chẳng hạn, năm cuốn sách có mã khác nhau là năm đồ vật phân biệt.
- **Hộp phân biệt:** ta nhận biết được từng hộp. Chẳng hạn, các ngăn tủ được đánh số hoặc các nhóm được đặt tên là những hộp phân biệt.

Giả sử có \(n\) đồ vật phân biệt và \(k\) hộp phân biệt. Mỗi đồ vật được đưa vào đúng một hộp. Nếu chưa có điều kiện nào khác, một hộp có thể nhận nhiều đồ vật hoặc không nhận đồ vật nào.

Ta có thể mô hình hóa một cách phân phối bằng một hàm

\[
f:A\to B,
\]

trong đó \(A\) là tập gồm \(n\) đồ vật, còn \(B\) là tập gồm \(k\) hộp. Với mỗi đồ vật \(a\in A\), giá trị \(f(a)\) cho biết hộp chứa đồ vật đó.

Cách biểu diễn bằng hàm giúp chuyển bài toán phân phối thành bài toán đếm số hàm thỏa mãn các điều kiện đã cho.

## 2. Không giới hạn số đồ vật trong mỗi hộp

Mỗi đồ vật có \(k\) lựa chọn độc lập: nó có thể được đặt vào bất kỳ hộp nào trong \(k\) hộp. Theo quy tắc nhân, số cách phân phối là

\[
\boxed{k^n}.
\]

Điều kiện “độc lập” ở đây có nghĩa là lựa chọn hộp cho một đồ vật không làm thay đổi các lựa chọn của đồ vật khác. Công thức đã tính cả những cách có hộp rỗng.

**Ví dụ.** Có 4 sinh viên phân biệt và 3 nhóm dự án phân biệt. Mỗi sinh viên tham gia đúng một nhóm, một nhóm có thể không có sinh viên hoặc có nhiều sinh viên. Mỗi sinh viên có 3 lựa chọn, vì vậy số cách chia là

\[
3^4=81.
\]

Không cần chia tiếp cho \(3!\), vì ba nhóm đã được phân biệt bằng tên. Việc đổi sinh viên giữa hai nhóm có tên khác nhau tạo ra một cách phân phối khác.

## 3. Mỗi hộp phải nhận ít nhất một đồ vật

Nếu mọi hộp đều phải có đồ vật, ta cần đếm các hàm **toàn ánh** từ tập đồ vật sang tập hộp. Điều kiện này đòi hỏi \(n\ge k\); nếu \(n<k\), không thể lấp đầy tất cả các hộp.

Đếm trực tiếp bằng \(k^n\) sẽ bao gồm cả những cách có hộp rỗng. Ta loại các trường hợp đó bằng nguyên lý bù trừ.

Ban đầu có \(k^n\) cách phân phối. Với một hộp được chỉ định là rỗng, mỗi đồ vật chỉ còn \(k-1\) lựa chọn, nên có \((k-1)^n\) cách. Có \(k\) cách chọn hộp rỗng, do đó ta trừ \(\binom{k}{1}(k-1)^n\). Tuy nhiên, những cách có từ hai hộp rỗng trở lên đã bị trừ nhiều lần; ta cộng lại các giao của từng cặp hộp rỗng, rồi tiếp tục luân phiên trừ và cộng.

Kết quả là số cách để cả \(k\) hộp đều không rỗng:

\[
\boxed{\sum_{j=0}^{k}(-1)^j\binom{k}{j}(k-j)^n}.
\]

Biểu thức này cũng bằng \(k!S(n,k)\), trong đó \(S(n,k)\) là số Stirling loại hai, tức số cách chia \(n\) đồ vật phân biệt thành \(k\) nhóm không rỗng và không phân biệt thứ tự các nhóm. Nhân với \(k!\) để gán \(k\) nhóm đó vào \(k\) hộp phân biệt.

**Ví dụ.** Có 5 cuốn sách phân biệt cần đặt lên 3 kệ phân biệt. Mỗi kệ phải có ít nhất một cuốn. Số cách là

\[
\begin{aligned}
3^5-\binom31 2^5+\binom32 1^5
&=243-96+3\\
&=150.
\end{aligned}
\]

Vì vậy có 150 cách phân phối. Ta cũng có thể tính bằng \(3!S(5,3)=6\cdot25=150\).

## 4. Chính xác một số hộp được sử dụng

Đôi khi đề bài yêu cầu có đúng \(r\) trong \(k\) hộp nhận đồ vật; các hộp còn lại phải rỗng. Ta thực hiện hai bước:

1. Chọn \(r\) hộp sẽ được sử dụng: có \(\binom{k}{r}\) cách.
2. Phân phối \(n\) đồ vật vào \(r\) hộp đã chọn sao cho không hộp nào rỗng.

Áp dụng nguyên lý bù trừ cho \(r\) hộp được chọn, số cách ở bước hai là

\[
\sum_{j=0}^{r}(-1)^j\binom{r}{j}(r-j)^n.
\]

Do đó, với \(n\ge1\) và \(1\le r\le\min(n,k)\), số cách có đúng \(r\) hộp không rỗng là

\[
\boxed{\binom{k}{r}\sum_{j=0}^{r}(-1)^j\binom{r}{j}(r-j)^n}
\]

hay tương đương

\[
\boxed{\binom{k}{r}\,r!S(n,r)}.
\]

Nếu \(r>n\), không đủ đồ vật để làm đầy \(r\) hộp; nếu \(r>k\), không có đủ hộp. Trong cả hai trường hợp, số cách bằng 0. Nếu \(n>0\) và \(r=0\), số cách cũng bằng 0.

**Ví dụ tiếp theo.** Vẫn có 5 cuốn sách phân biệt và 3 kệ phân biệt. Nếu yêu cầu chính xác 2 kệ có sách, ta chọn 2 kệ trong 3 kệ, rồi phân phối sách sao cho cả hai kệ đã chọn đều có sách:

\[
\begin{aligned}
\binom32(2^5-\binom21 1^5)
&=3(32-2)\\
&=90.
\end{aligned}
\]

Vậy có 90 cách. Hai kệ được chọn là phân biệt theo nhãn của chúng, nên việc đổi vai trò giữa hai kệ tạo ra cách phân phối khác.

## 5. Một số điều kiện phân phối thường gặp

Các điều kiện bổ sung có thể làm thay đổi công thức. Hãy chuyển từng điều kiện thành mô tả chính xác trước khi áp dụng quy tắc đếm.

| Điều kiện | Số cách |
|---|---:|
| Mỗi đồ vật vào một hộp bất kỳ; hộp có thể rỗng | \(k^n\) |
| Mỗi hộp có ít nhất một đồ vật | \(k!S(n,k)\), khi \(n\ge k\) |
| Chính xác \(r\) hộp không rỗng | \(\binom{k}{r}r!S(n,r)\) |
| Mỗi hộp nhận đúng một đồ vật, với \(n=k\) | \(k!\) |
| Mỗi hộp nhận nhiều nhất một đồ vật, với \(n\le k\) | \(\dfrac{k!}{(k-n)!}\) |

**Ví dụ: mỗi hộp nhận nhiều nhất một đồ vật.** Có 3 món quà phân biệt và 5 người nhận phân biệt. Mỗi người nhận nhiều nhất một món. Ta lần lượt chọn người nhận cho từng món: món thứ nhất có 5 lựa chọn, món thứ hai còn 4 lựa chọn, món thứ ba còn 3 lựa chọn. Số cách là

\[
5\cdot4\cdot3=\frac{5!}{(5-3)!}=60.
\]

Nếu có 6 món quà mà chỉ có 5 người nhận, điều kiện mỗi người nhận nhiều nhất một món khiến bài toán không có cách phân phối nào.

**Ví dụ: mỗi hộp nhận đúng \(q\) đồ vật.** Nếu có \(n=kq\) đồ vật phân biệt và \(k\) hộp phân biệt, mỗi hộp cần nhận đúng \(q\) đồ vật. Ta chọn \(q\) đồ vật cho hộp thứ nhất, \(q\) đồ vật trong số còn lại cho hộp thứ hai, rồi tiếp tục. Công thức rút gọn là

\[
\boxed{\frac{n!}{(q!)^k}}.
\]

Nếu \(n\) không chia hết cho \(k\) khi mọi hộp phải nhận cùng số lượng, không tồn tại cách phân phối thỏa mãn điều kiện đó.

## 6. Quy trình chọn công thức

Khi gặp bài toán phân phối đồ vật phân biệt vào hộp phân biệt, có thể thực hiện lần lượt các bước sau:

1. Xác định đồ vật có phân biệt hay không và hộp có phân biệt hay không.
2. Xác định mỗi đồ vật được đưa vào đúng một hộp hay có thể không được phân phối.
3. Kiểm tra hộp có được phép rỗng không. Nếu không, cân nhắc đếm hàm toàn ánh bằng nguyên lý bù trừ.
4. Nếu đề bài chỉ yêu cầu đúng \(r\) hộp được sử dụng, chọn \(r\) hộp trước rồi phân phối vào các hộp đó sao cho mỗi hộp đều có đồ vật.
5. Kiểm tra các giới hạn như tối đa một đồ vật, đúng \(q\) đồ vật hoặc sức chứa của từng hộp. Những giới hạn này có thể yêu cầu quy tắc nhân theo thứ tự, hệ số đa thức hoặc phương pháp đếm khác.
6. Kiểm tra điều kiện biên: số đồ vật có đủ để lấp đầy số hộp bắt buộc hay không.

Một phép kiểm tra hữu ích là hỏi: nếu đổi nhãn hai hộp, kết quả có được xem là một cách phân phối mới không? Với hộp phân biệt, câu trả lời là có. Vì vậy, không tự ý chia kết quả cho \(k!\).

## 7. Phân biệt hộp phân biệt và hộp không phân biệt

Giả sử có 3 đồ vật phân biệt và 2 hộp. Nếu hai hộp có nhãn A và B, mỗi đồ vật có 2 lựa chọn, nên có \(2^3=8\) cách phân phối khi hộp được phép rỗng.

Nếu hai hộp không phân biệt, đổi toàn bộ đồ vật giữa hai hộp không tạo ra cách phân phối mới. Khi đó, cách đếm thay đổi và không thể dùng trực tiếp \(2^3\). Với \(n\) đồ vật phân biệt được chia thành đúng \(k\) nhóm không rỗng không phân biệt thứ tự, số cách là \(S(n,k)\).

Sự phân biệt này rất quan trọng: công thức \(k^n\), \(k!S(n,k)\) và \(S(n,k)\) lần lượt mô tả những mô hình có điều kiện khác nhau.

## 8. Bài tập tự kiểm tra

**Bài 1.** Có 6 học sinh phân biệt được phân vào 4 đội phân biệt. Mỗi học sinh thuộc đúng một đội và đội có thể rỗng. Có bao nhiêu cách phân đội?

*Gợi ý:* Mỗi học sinh có 4 lựa chọn độc lập.

**Bài 2.** Có 4 món quà phân biệt cần phân cho 3 người phân biệt, mỗi người phải nhận ít nhất một món. Có bao nhiêu cách?

*Gợi ý:* Đếm số hàm toàn ánh từ tập 4 món quà đến tập 3 người bằng nguyên lý bù trừ.

**Bài 3.** Có 5 đồ vật phân biệt và 4 hộp phân biệt. Có bao nhiêu cách để chính xác 2 hộp không rỗng?

*Gợi ý:* Chọn 2 hộp trong 4 hộp, sau đó đếm các cách phân phối toàn ánh vào hai hộp đã chọn.

**Đáp án kiểm tra:**

- Bài 1: \(4^6=4096\).
- Bài 2: \(3^4-\binom31 2^4+\binom32 1^4=36\).
- Bài 3: \(\binom42(2^5-2)=180\).

Điểm cốt lõi của dạng bài này là xác định đúng mô hình: mỗi đồ vật chọn một hộp, hộp có nhãn hay không, và hộp có được rỗng hay phải thỏa mãn sức chứa. Khi mô hình đã rõ, quy tắc nhân cho trường hợp không giới hạn và nguyên lý bù trừ cho trường hợp yêu cầu hộp không rỗng sẽ dẫn đến công thức phù hợp.
