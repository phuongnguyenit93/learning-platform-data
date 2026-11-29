# Đánh giá tổng bằng tích phân trong bài toán tăng trưởng

Một tổng hữu hạn có thể khó rút gọn chính xác nhưng vẫn có thể chặn bằng những tích phân dễ tính. Khi các số hạng là giá trị của một hàm đơn điệu trên lưới bước một, các hình chữ nhật nằm về một phía của đồ thị tạo ra bất đẳng thức giữa tổng và tích phân.

Công cụ này giúp xác định bậc tăng của tổng chi phí, tìm hệ số dẫn đầu, phân biệt tăng vô hạn với hội tụ và chặn phần đuôi khi cắt một chuỗi. Muốn kết luận đúng, cần theo dõi tính đơn điệu, dấu, cận lấy tổng và khoảng cách giữa các điểm lấy mẫu.

## 1. Mục tiêu: giá trị chính xác, bậc tăng hay phần dư?

Xét

\[
S_n=\sum_{k=1}^{n}f(k).
\]

Có nhiều mức thông tin khác nhau:

- Một công thức đúng cho mọi \(n\), nếu tìm được.
- Một chặn trên hoặc chặn dưới.
- Bậc tăng trưởng khi \(n\to\infty\).
- Một biểu thức xấp xỉ có sai số được kiểm soát.

Với các đại lượng dương từ một chỉ số đủ lớn:

\[
S_n=O(g(n))
\]

nghĩa là \(S_n\le Cg(n)\) khi \(n\) đủ lớn, với hằng số \(C\) không phụ thuộc \(n\).

Ký hiệu

\[
S_n=\Theta(g(n))
\]

nghĩa là có cả chặn trên lẫn chặn dưới bằng các bội dương của \(g(n)\).

Ký hiệu

\[
S_n\sim g(n)
\]

mạnh hơn: tỷ số \(S_n/g(n)\to1\). Nó xác định cả hệ số dẫn đầu trong mô hình đã chọn.

Tích phân thường cho các chặn đủ để chứng minh \(\Theta\), và đôi khi còn cho \(\sim\) hoặc sai số cộng. Không nên biến dấu “gần bằng” thành đẳng thức chính xác nếu chưa có lập luận.

## 2. Hàm không âm và giảm: hình chữ nhật nằm ở đâu?

Giả sử \(f\) liên tục, không âm và không tăng trên \([1,+\infty)\). Trên mỗi khoảng \([k,k+1]\),

\[
f(k+1)\le f(x)\le f(k).
\]

Lấy tích phân trên khoảng có độ dài \(1\):

\[
f(k+1)\le\int_k^{k+1}f(x)\,dx\le f(k).
\]

Cộng các bất đẳng thức thích hợp cho

\[
\boxed{
\int_1^{n+1}f(x)\,dx
\le\sum_{k=1}^{n}f(k)
\le f(1)+\int_1^nf(x)\,dx.}
\]

Để hiểu vế phải, tách số hạng đầu \(f(1)\). Với \(k\ge2\), giá trị \(f(k)\) nằm dưới đồ thị trên \([k-1,k]\), nên

\[
f(k)\le\int_{k-1}^{k}f(x)\,dx.
\]

Cần giữ đúng hướng. Với hàm giảm, hình chữ nhật dùng đầu trái nằm trên đồ thị, còn dùng đầu phải nằm dưới.

Một dạng chặn cùng cận cũng hữu ích:

\[
\boxed{
f(n)+\int_1^nf(x)\,dx
\le S_n
\le f(1)+\int_1^nf(x)\,dx.}
\]

Do đó, nếu \(f(1)\) là hằng số cố định,

\[
S_n=\int_1^nf(x)\,dx+O(1)
\]

trong tình huống không âm, không tăng này. Công thức là một chặn sai số cộng, không tự nói rằng tích phân và tổng có tỷ số tiến về \(1\) khi tích phân chỉ tiến về một hằng số.

## 3. Hàm không âm và tăng: chặn ở đầu cuối

Giả sử \(f\) liên tục, không âm và không giảm trên \([1,+\infty)\). Khi đó,

\[
f(k)\le\int_k^{k+1}f(x)\,dx\le f(k+1).
\]

Với \(S_n=\sum_{k=1}^{n}f(k)\), ta thu được

\[
\boxed{
f(1)+\int_1^nf(x)\,dx
\le S_n
\le f(n)+\int_1^nf(x)\,dx.}
\]

Vì vậy,

\[
\boxed{S_n=\int_1^nf(x)\,dx+O(f(n))}
\]

trong trường hợp này.

Nếu \(f\) còn được xác định, không âm và không giảm trên \([0,+\infty)\), có thể dùng dạng

\[
\boxed{
\int_0^nf(x)\,dx
\le S_n
\le\int_1^{n+1}f(x)\,dx.}
\]

Không được đưa cận về \(0\) nếu hàm không được xác định hoặc tích phân không hợp lệ ở đó. Ví dụ \(1/x\) phải được xử lý từ một cận dương.

Hai trường hợp tăng và giảm đều cho một quy tắc: so sánh từng đoạn đơn vị trước, rồi cộng lại. Cách này an toàn hơn việc ghi nhớ một bất đẳng thức mà không kiểm tra hướng hình học.

## 4. Hữu hạn số hạng đầu và tính đơn điệu về sau

Không cần hàm đơn điệu ngay từ đầu. Nếu điều kiện chỉ đúng từ một chỉ số cố định \(K\), tách

\[
S_n=\sum_{k=1}^{K-1}f(k)+\sum_{k=K}^{n}f(k).
\]

Tổng đầu là một hằng số không phụ thuộc \(n\). Đánh giá tổng sau bằng tích phân trên miền mà các giả thiết đúng.

Đối với một tổng tăng vô hạn, hằng số đầu không thay đổi bậc tăng trưởng hay hệ số dẫn đầu của một biểu thức tăng vô hạn tương đương. Tuy nhiên, nó có thể làm thay đổi giới hạn hữu hạn khi tổng hội tụ.

Chỉ được xem phần đầu là hằng số khi số lượng số hạng đầu được bỏ là cố định. Nếu cận cắt cũng tăng theo \(n\), phần bị bỏ có thể đóng góp đáng kể và phải được tính riêng.

## 5. Tổng lũy thừa: hệ số dẫn đầu từ tích phân

Xét

\[
S_n=\sum_{k=1}^{n}k^p,
\qquad p>0\text{ cố định}.
\]

Hàm \(f(x)=x^p\) không âm và tăng trên \([0,+\infty)\), nên

\[
\int_0^nx^p\,dx
\le S_n
\le\int_1^{n+1}x^p\,dx.
\]

Tính tích phân:

\[
\frac{n^{p+1}}{p+1}
\le S_n
\le\frac{(n+1)^{p+1}-1}{p+1}.
\]

Chia cho \(n^{p+1}\) rồi cho \(n\to\infty\), hai chặn cùng tiến về \(1/(p+1)\). Do đó,

\[
\boxed{
\sum_{k=1}^{n}k^p\sim\frac{n^{p+1}}{p+1}.}
\]

Đặc biệt,

\[
\sum_{k=1}^{n}k=\Theta(n^2),
\qquad
\sum_{k=1}^{n}k^2=\Theta(n^3).
\]

Chặn ở mục 3 còn cho

\[
\sum_{k=1}^{n}k^p
=\frac{n^{p+1}}{p+1}+O(n^p).
\]

Đây không phải công thức chính xác cho mọi \(n\), nhưng xác định được phần chính và bậc của sai số cộng. Trường hợp \(p=0\) được tính trực tiếp: tổng bằng \(n\).

### Ứng dụng vào vòng lặp

Nếu vòng ngoài chạy \(i=1,\ldots,n\), vòng trong thực hiện đúng \(i\) công việc có chi phí hằng số, tổng số công việc là \(\sum i=\Theta(n^2)\).

Nếu số công việc ở vòng trong là \(i^2\), tổng là \(\Theta(n^3)\). Tích phân cho bậc tăng mà không cần một công thức tổng chính xác.

## 6. Tổng điều hòa: tăng logarit

Đặt

\[
H_n=\sum_{k=1}^{n}\frac1k.
\]

Hàm \(f(x)=1/x\) dương, giảm trên \([1,+\infty)\). Các chặn ở mục 2 cho

\[
\int_1^{n+1}\frac{dx}{x}
\le H_n
\le1+\int_1^n\frac{dx}{x}.
\]

Vì vậy,

\[
\boxed{\ln(n+1)\le H_n\le1+\ln n.}
\]

Suy ra

\[
H_n=\ln n+O(1),
\qquad H_n\sim\ln n,
\qquad H_n=\Theta(\ln n).
\]

Đây là ba mức thông tin liên quan, nhưng không hoàn toàn đồng nghĩa về độ chính xác. Chặn sai số cộng \(O(1)\) mạnh hơn việc chỉ biết cùng bậc logarit.

Tổng tăng vô hạn dù số hạng tiến về không. Tuy vậy, tăng trưởng logarit chậm hơn mọi lũy thừa dương \(n^\alpha\), với \(\alpha>0\).

## 7. Phân loại tổng nghịch đảo lũy thừa

Xét

\[
H_n^{(q)}=\sum_{k=1}^{n}\frac1{k^q},
\qquad q\in\mathbb R\text{ cố định}.
\]

Tích phân \(\int x^{-q}dx\) tạo ba miền hành vi:

| Điều kiện | Hành vi của tổng |
|---|---|
| \(q<1\) | \(H_n^{(q)}\sim n^{1-q}/(1-q)\) |
| \(q=1\) | \(H_n^{(1)}\sim\ln n\) |
| \(q>1\) | Tổng tiến đến một giới hạn dương hữu hạn, nên là \(\Theta(1)\) |

Với \(0<q<1\), dùng hàm giảm và tích phân

\[
\int_1^n x^{-q}\,dx=\frac{n^{1-q}-1}{1-q}.
\]

Sai số cộng giữa tổng và tích phân bị chặn, nên không làm đổi phần chính tăng vô hạn. Với \(q<0\), hàm \(x^{-q}\) tăng và kết quả theo đánh giá tổng lũy thừa. Với \(q=0\), tổng bằng \(n\).

Ví dụ,

\[
\sum_{k=1}^{n}\frac1{\sqrt{k}}\sim2\sqrt n,
\qquad
\sum_{k=1}^{n}\frac1{k^2}=\Theta(1).
\]

Không nên viết tổng thứ hai là \(\Theta(1/n)\). Đại lượng giảm theo bậc \(1/n\) là **phần đuôi chưa cộng**, không phải tổng từ \(1\) đến \(n\).

## 8. Phần đuôi của chuỗi hội tụ

Với \(f\) liên tục, không âm, không tăng và có tích phân suy rộng hội tụ, đặt

\[
R_n=\sum_{k=n+1}^{\infty}f(k).
\]

So sánh các hình chữ nhật ở phần đuôi cho

\[
\boxed{
\int_{n+1}^{\infty}f(x)\,dx
\le R_n
\le\int_n^{\infty}f(x)\,dx.}
\]

Với \(f(x)=x^{-q}\), \(q>1\),

\[
\frac{(n+1)^{1-q}}{q-1}
\le R_n
\le\frac{n^{1-q}}{q-1}.
\]

Do đó,

\[
\boxed{R_n\sim\frac{n^{1-q}}{q-1}.}
\]

Điều này đồng thời mô tả tốc độ tiến đến giới hạn và cho quy tắc chọn số số hạng. Muốn \(R_n\le\varepsilon\), đủ chọn

\[
n\ge
\left(\frac1{(q-1)\varepsilon}\right)^{1/(q-1)}.
\]

Sau đó làm tròn lên số nguyên phù hợp.

Ví dụ, với \(q=2\), đủ chọn \(n\ge1/\varepsilon\). Với \(q=3\), chỉ cần \(n\ge(1/(2\varepsilon))^{1/2}\) theo chặn này. Hai chuỗi đều hội tụ, nhưng tốc độ giảm của phần đuôi khác nhau đáng kể.

## 9. Tổng logarit và tăng trưởng của giai thừa

Vì

\[
\ln(n!)=\sum_{k=1}^{n}\ln k,
\]

đánh giá tổng logarit cũng cho thông tin về giai thừa.

Hàm \(\ln x\) không âm và tăng trên \([1,+\infty)\). Từ mục 3,

\[
\int_1^n\ln x\,dx
\le\ln(n!)
\le\ln n+\int_1^n\ln x\,dx.
\]

Dùng nguyên hàm \(x\ln x-x\), ta được

\[
\boxed{
n\ln n-n+1
\le\ln(n!)
\le n\ln n-n+1+\ln n.}
\]

Suy ra

\[
\ln(n!)=n\ln n-n+O(\ln n),
\]

và đặc biệt \(\ln(n!)\sim n\ln n\).

Nếu mỗi bước thứ \(k\) của một quá trình có chi phí được chặn trên và dưới bởi các bội dương của \(\log k\), từ một chỉ số cố định trở đi, tổng chi phí có bậc \(\Theta(n\log n)\).

Đổi cơ số logarit cố định chỉ nhân với một hằng số, nên không đổi kết luận \(\Theta\). Tuy nhiên, khi cần hệ số dẫn đầu cụ thể, phải giữ đúng cơ số: \(\log_b n=\ln n/\ln b\).

## 10. Một biên tăng trưởng chậm hơn: logarit lặp

Xét

\[
S_n=\sum_{k=2}^{n}\frac1{k\ln k}.
\]

Bắt đầu từ \(2\) vì \(\ln1=0\). Hàm

\[
f(x)=\frac1{x\ln x}
\]

dương, giảm trên \([2,+\infty)\). Nguyên hàm là \(\ln(\ln x)\), nên

\[
\int_2^n\frac{dx}{x\ln x}
=\ln(\ln n)-\ln(\ln2).
\]

Chặn tổng bằng tích phân cho

\[
\boxed{S_n=\ln(\ln n)+O(1).}
\]

Do đó tổng vẫn tăng vô hạn, nhưng chỉ theo bậc \(\Theta(\ln\ln n)\) khi \(n\) đủ lớn.

Tổng này minh họa vì sao nhìn vài giá trị số có thể gây nhầm tưởng hội tụ: tăng trưởng vô hạn có thể rất chậm. Kết luận cần đến từ chặn hoặc giới hạn, không chỉ từ một đoạn quan sát hữu hạn.

### Mở rộng bằng một tham số

Với

\[
\sum_{k=2}^{n}\frac1{k(\ln k)^p},
\]

đặt \(u=\ln x\) trong tích phân:

\[
\int\frac{dx}{x(\ln x)^p}=\int u^{-p}\,du.
\]

Hàm số hạng không tăng từ một điểm đủ lớn với mỗi \(p\) thực cố định. Ta có:

| Điều kiện | Hành vi tổng khi \(n\to\infty\) |
|---|---|
| \(p<1\) | Tương đương \((\ln n)^{1-p}/(1-p)\) |
| \(p=1\) | Tương đương \(\ln\ln n\) |
| \(p>1\) | Hội tụ đến giới hạn hữu hạn |

Một nhân tử logarit ở mẫu có thể làm đổi tính hội tụ tại biên của chuỗi điều hòa. Không thể chỉ bỏ qua logarit khi phần lũy thừa đang ở đúng trường hợp tới hạn.

## 11. Vòng lặp có cận n/i và vai trò của phép lấy phần nguyên

Xét một đoạn mã giả:

```text
for i = 1, ..., n:
    for j = 1, ..., floor(n / i):
        thực hiện một công việc chi phí hằng số
```

Tổng số công việc là

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor.
\]

Không được thay phần nguyên bằng \(n/i\) như một đẳng thức. Dùng

\[
\frac ni-1<\left\lfloor\frac ni\right\rfloor\le\frac ni,
\]

rồi cộng qua \(n\) số hạng:

\[
nH_n-n<T(n)\le nH_n.
\]

Vì \(H_n=\ln n+O(1)\), suy ra

\[
\boxed{T(n)=n\ln n+O(n)=\Theta(n\ln n).}
\]

Mỗi phép lấy phần nguyên tạo sai lệch nhỏ hơn \(1\), nhưng có \(n\) số hạng, nên tổng sai lệch có thể là bậc \(n\). Trong ví dụ này sai lệch ấy nhỏ hơn phần chính \(n\ln n\), nhưng ở bài toán khác nó có thể cùng bậc với phần chính và phải được giữ lại.

## 12. Cả hai cận cùng thay đổi: một khối điều hòa có tổng hữu hạn

Xét

\[
B_n=\sum_{k=n+1}^{2n}\frac1k.
\]

Có \(n\) số hạng, mỗi số có độ lớn cỡ \(1/n\), nên dự kiến tổng có độ lớn hằng số. Chặn tích phân cho một kết luận chính xác hơn:

\[
\int_{n+1}^{2n+1}\frac{dx}{x}
\le B_n
\le\int_n^{2n}\frac{dx}{x}.
\]

Tức là

\[
\ln\frac{2n+1}{n+1}\le B_n\le\ln2.
\]

Hai chặn cùng tiến về \(\ln2\), nên

\[
\boxed{B_n\to\ln2.}
\]

Không thể coi phần từ \(1\) đến \(n\) là một tiền tố hằng số rồi bỏ qua, vì độ dài của phần đó tăng theo \(n\). Khi cận dưới thay đổi, hãy đánh giá trực tiếp đúng đoạn lấy tổng hoặc theo dõi cả hai cận trong các biểu thức.

## 13. Khoảng cách lấy mẫu quyết định hệ số và bậc

Các chặn theo hình chữ nhật đơn vị ở trên áp dụng cho các điểm \(1,2,\ldots,n\), có bước bằng \(1\). Nếu điểm lấy mẫu thay đổi, phải xét lại trọng số.

### 13.1. Lưới bước 1/n

Với \(f\) liên tục trên \([0,1]\), tổng Riemann cho

\[
\frac1n\sum_{k=1}^{n}f(k/n)
\to\int_0^1f(x)\,dx.
\]

Vì vậy, chính tổng chưa nhân \(1/n\) thường có độ lớn bậc \(n\) nếu tích phân là một số dương. Ví dụ,

\[
\sum_{k=1}^{n}(k/n)^2\sim\frac n3,
\]

không phải tiến về \(1/3\).

### 13.2. Điểm lấy mẫu theo cấp số nhân

Tổng

\[
\sum_{k=0}^{\lfloor\log_2n\rfloor}2^k
\]

có bậc \(\Theta(n)\) theo công thức hình học. Nếu thay nó bằng \(\int_1^n x\,dx\), sẽ nhận nhầm bậc \(n^2\), vì các điểm \(1,2,4,8,\ldots\) không nằm trên lưới bước một theo biến \(x\).

Nếu muốn dùng tích phân, cần xét hàm theo chỉ số \(k\), chẳng hạn \(g(t)=2^t\), rồi tích phân theo \(t\) trên khoảng có độ dài bậc \(\log n\). Khi đổi biến \(x=2^t\), yếu tố \(dt=dx/(x\ln2)\) phản ánh mật độ lấy mẫu.

Tích phân cần mô tả đúng biến đếm của tổng, không chỉ hình thức của giá trị số hạng.

## 14. Vì sao tính liên tục riêng lẻ chưa đủ để thay tổng bằng tích phân?

Xét

\[
f(x)=\sin^2(\pi x).
\]

Hàm liên tục và không âm. Nhưng tại mọi số nguyên \(k\), \(f(k)=0\), nên

\[
\sum_{k=1}^{n}f(k)=0.
\]

Trong khi đó,

\[
\int_1^nf(x)\,dx=\frac{n-1}{2}.
\]

Tổng và tích phân có hành vi hoàn toàn khác. Các điểm lấy mẫu đều rơi đúng vào những điểm bằng không, còn hàm vẫn dương giữa chúng.

Tính đơn điệu trong các tiêu chuẩn trước giúp tránh hiện tượng này bằng cách kiểm soát toàn bộ mỗi đoạn đơn vị từ hai giá trị đầu đoạn. Nếu không có tính đơn điệu, có thể dùng thông tin khác về độ dao động hoặc đạo hàm để chặn sai số, nhưng phải có một lập luận bổ sung.

Với số hạng đổi dấu, sự triệt tiêu cũng có thể quyết định tăng trưởng. Các chặn dành cho hàm không âm không được áp dụng trực tiếp theo cùng kết luận cho một tổng có dấu mà chưa xử lý phần dương, phần âm hoặc trị tuyệt đối.

## 15. Quy trình đánh giá một tổng tăng trưởng

Có thể tổ chức lập luận theo các bước sau:

1. **Viết đúng tổng.** Xác định chỉ số, cận, phần nguyên và số lượng công việc mà mỗi số hạng biểu diễn.
2. **Chọn hàm mở rộng.** Dùng \(f(k)\) khớp số hạng, kiểm tra miền và đơn vị bước lấy mẫu.
3. **Kiểm tra dấu và đơn điệu.** Nếu chỉ đúng từ một chỉ số cố định, tách tiền tố trước.
4. **Lập bất đẳng thức trên một đoạn con.** Từ đó cộng để có hai chặn cho tổng.
5. **Tính tích phân hoặc đánh giá cận của nó.** Giữ các phần ở hai đầu mút.
6. **So sánh sai lệch với phần chính.** Quyết định kết luận là \(O\), \(\Theta\), \(\sim\) hay một biểu thức có sai số cộng.
7. **Nếu cần độ chính xác hữu hạn, chặn phần dư.** Bậc tăng trưởng một mình chưa cho số số hạng cần tính.

```mermaid
flowchart TD
    A["Tổng rời rạc đúng theo bài toán"] --> B["Hàm mở rộng và bước lấy mẫu"]
    B --> C["Kiểm tra dấu, miền, tính đơn điệu"]
    C --> D["Chặn bằng tích phân ở hai phía"]
    D --> E["Tính phần chính và sai lệch ở biên"]
    E --> F["Kết luận tăng trưởng hoặc chặn phần đuôi"]
```

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Tổng luôn bằng tích phân cùng cận | Cần bất đẳng thức hoặc chặn sai số, không phải đẳng thức chung |
| Hàm liên tục là đủ cho mọi xấp xỉ tổng trên lưới số nguyên | Cần kiểm soát thêm, chẳng hạn tính đơn điệu |
| Dùng cùng hướng chặn cho hàm tăng và giảm | Phải xác định hình chữ nhật nằm trên hay dưới đồ thị |
| Một chặn trên đã chứng minh \(\Theta\) | Còn cần chặn dưới cùng bậc |
| Tổng hội tụ thì tổng riêng có bậc giảm về không | Tổng riêng tiến đến hằng số; phần đuôi mới giảm |
| Có thể bỏ mọi phần đầu | Chỉ tiền tố có số lượng cố định mới đóng góp hằng số |
| Phần nguyên luôn có sai số tổng \(O(1)\) | Mỗi số hạng sai lệch nhỏ hơn \(1\); cộng nhiều số hạng có thể cho sai lệch lớn hơn |
| Logarit không ảnh hưởng tại mọi biên hội tụ | Nhân tử logarit có thể quyết định trường hợp tới hạn |
| Lưới không đều vẫn dùng tích phân theo x như lưới bước một | Phải tính mật độ và trọng số lấy mẫu |
| Cùng bậc là đã biết đúng hệ số dẫn đầu | \(\Theta\) không xác định tỷ số tiến về \(1\) |
| Kết quả tiệm cận tự cho sai số nhỏ ở mọi n | Cần chặn định lượng cho mức \(n\) đang dùng |

## 17. Bài tập tự kiểm tra

### Bài 1: Tổng căn bậc hai

Dùng tích phân để xác định phần chính của \(\sum_{k=1}^{n}\sqrt{k}\).

**Lời giải:** Với \(p=1/2\), kết quả tổng lũy thừa cho

\[
\sum_{k=1}^{n}\sqrt{k}\sim\frac23n^{3/2}.
\]

Chặn ở biên còn cho sai số cộng \(O(\sqrt n)\).

### Bài 2: Tổng nghịch đảo căn

Xác định bậc tăng trưởng của \(\sum_{k=1}^{n}1/\sqrt{k}\).

**Lời giải:** Hàm \(x^{-1/2}\) dương, giảm. Tích phân từ \(1\) đến \(n\) bằng \(2\sqrt n-2\), sai lệch giữa tổng và tích phân bị chặn. Vì vậy tổng tương đương \(2\sqrt n\) và có bậc \(\Theta(\sqrt n)\).

### Bài 3: Tổng riêng và phần đuôi

Với \(S_n=\sum_{k=1}^{n}1/k^2\), đại lượng nào có bậc \(\Theta(1/n)\): \(S_n\) hay phần đuôi \(R_n\)?

**Lời giải:** \(S_n\) tiến đến một giới hạn dương hữu hạn nên là \(\Theta(1)\). Phần đuôi có chặn \(1/(n+1)\le R_n\le1/n\), nên \(R_n=\Theta(1/n)\), thậm chí \(R_n\sim1/n\).

### Bài 4: Cận vòng lặp thay đổi

Đếm bậc số công việc của hai vòng lặp với vòng ngoài \(i=1,\ldots,n\), vòng trong chạy \(\lfloor n/i\rfloor\) lần.

**Lời giải:** Tổng là \(T(n)=\sum_i\lfloor n/i\rfloor\), nằm giữa \(nH_n-n\) và \(nH_n\). Suy ra \(T(n)=n\ln n+O(n)=\Theta(n\ln n)\).

### Bài 5: Logarit ở mẫu

Chuỗi \(\sum_{k=2}^{\infty}1/(k(\ln k)^2)\) hội tụ hay phân kỳ? Phần đuôi được chặn trên thế nào bằng tích phân?

**Lời giải:** Đặt \(u=\ln x\), tích phân trở thành \(\int u^{-2}du\), có đuôi hữu hạn. Chuỗi hội tụ, và với \(n\ge2\),

\[
R_n\le\int_n^{\infty}\frac{dx}{x(\ln x)^2}
=\frac1{\ln n}.
\]

Chuỗi hội tụ nhưng phần đuôi có thể giảm chậm.

### Bài 6: Bước lấy mẫu

Cho \(S_n=\sum_{k=1}^{n}(k/n)^2\). Vì sao không thể kết luận \(S_n\to\int_0^1x^2dx\)?

**Lời giải:** Tổng Riemann cần hệ số bước \(1/n\). Đúng là \(S_n/n\to1/3\), nên \(S_n\sim n/3\).

### Bài 7: Một khối ở xa đầu dãy

Tìm giới hạn của \(\sum_{k=n+1}^{3n}1/k\).

**Lời giải:** Với hàm giảm,

\[
\ln\frac{3n+1}{n+1}
\le\sum_{k=n+1}^{3n}\frac1k
\le\ln3.
\]

Hai chặn cùng tiến về \(\ln3\), nên tổng tiến về \(\ln3\).

### Bài 8: Phát hiện giả thiết thiếu

Một người thay \(\sum_{k=1}^{n}\sin^2(\pi k)\) bằng \(\int_1^n\sin^2(\pi x)dx\) để suy bậc tuyến tính. Lập luận sai ở đâu?

**Lời giải:** Hàm không đơn điệu trên các khoảng đang xét và không có chặn sai số lấy mẫu phù hợp. Mọi số hạng tại số nguyên đều bằng không, trong khi tích phân bằng \((n-1)/2\). Tính liên tục riêng lẻ không bảo đảm phép thay này.

## 18. Những điểm cần ghi nhớ

Đánh giá tổng bằng tích phân bắt đầu từ chặn trên từng khoảng lấy mẫu. Với hàm không âm đơn điệu và lưới bước một, các chặn hình chữ nhật cho thông tin về cả phần chính lẫn sai lệch ở biên.

Tích phân nhận diện những họ tăng trưởng quan trọng: tổng lũy thừa, logarit từ chuỗi điều hòa, logarit lặp ở các trường hợp tới hạn và giới hạn hữu hạn khi phần đuôi đủ nhỏ. Nó cũng hỗ trợ phân tích tổng chi phí trong các vòng lặp có cận phụ thuộc chỉ số.

Khi kết luận, cần phân biệt chặn trên với cùng bậc, cùng bậc với tương đương, tổng riêng với phần đuôi, và lưới bước một với những cách lấy mẫu khác. Những phân biệt này quyết định một lập luận tăng trưởng có đủ cơ sở hay không.