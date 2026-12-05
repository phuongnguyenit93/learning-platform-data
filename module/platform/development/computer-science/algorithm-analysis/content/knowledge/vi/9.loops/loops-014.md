# Vòng lặp lặp đến hội tụ và điều kiện dừng phụ thuộc dữ liệu

Nhiều thuật toán không biết trước số lần lặp cần thực hiện. Chúng tiếp tục cập nhật trạng thái cho đến khi dữ liệu đạt một điều kiện nào đó: sai số đủ nhỏ, hai đầu mút đủ gần nhau, phần dư bằng không, không còn cải thiện hoặc không còn phần tử cần xử lý. Đây là **vòng lặp lặp đến hội tụ** hoặc vòng lặp có điều kiện dừng phụ thuộc dữ liệu.

Khác với vòng lặp chạy đúng \(n\) lần, số lượt của loại vòng lặp này phụ thuộc vào giá trị đầu vào, trạng thái trung gian, ngưỡng dừng và quy tắc cập nhật. Muốn phân tích thời gian, ta phải trả lời hai câu hỏi riêng: thuật toán có chắc chắn dừng không, và nếu dừng thì cần bao nhiêu lượt?

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung phân tích tính đúng đắn, thời gian và bộ nhớ theo quy mô đầu vào. Ta sẽ mô hình hóa trạng thái qua từng lượt, phân biệt hội tụ với kết thúc hữu hạn, chứng minh điều kiện dừng bằng đại lượng tiến triển, ước lượng số vòng lặp theo sai số và phân tích các ví dụ như chia đôi khoảng, Newton và thuật toán Euclid.

Sau bài học, bạn có thể:

- Mô tả vòng lặp phụ thuộc dữ liệu bằng trạng thái và điều kiện dừng.
- Phân biệt một dãy hội tụ về giới hạn với một thuật toán thật sự kết thúc.
- Dùng hàm biến thiên hoặc đại lượng nguyên giảm để chứng minh vòng lặp dừng.
- Tính số lượt khi sai số giảm cộng hoặc giảm theo tỷ lệ.
- Phân tích vòng lặp dừng theo ngưỡng tuyệt đối, tương đối hoặc phần dư.
- Tách số lượt khỏi chi phí mỗi lượt và nêu rõ các tham số đầu vào ảnh hưởng đến độ phức tạp.

## 1. Mô hình hóa vòng lặp phụ thuộc dữ liệu

Gọi \(x_k\) là trạng thái của thuật toán sau \(k\) lần cập nhật. Trạng thái có thể là một số, một vector, một khoảng tìm kiếm, một tập ứng viên hoặc một cấu trúc dữ liệu.

Một vòng lặp tổng quát có dạng:

~~~text
state = initial_state(input)

while not stop_condition(state, input):
    state = update(state, input)

return state
~~~

Quy tắc cập nhật xác định trạng thái tiếp theo:

\[
x_{k+1}=F(x_k,\text{input}).
\]

Điều kiện dừng là một mệnh đề phụ thuộc trạng thái và có thể phụ thuộc trực tiếp vào đầu vào:

\[
P(x_k,\text{input})=\text{true}.
\]

Số lượt thực hiện thân vòng lặp là số nguyên nhỏ nhất \(N\geq0\) sao cho điều kiện dừng đúng tại trạng thái tương ứng. Nếu điều kiện dừng đúng ngay từ đầu, \(N=0\). Nếu không bao giờ đúng, thuật toán không kết thúc.

Chi phí tổng quát là:

\[
T(\text{input})
=
\sum_{k=0}^{N-1} C(x_k,\text{input})
+
C_{\text{init}}+C_{\text{final}},
\]

trong đó \(C(x_k,\text{input})\) là chi phí của một lượt cập nhật, còn hai số hạng cuối biểu diễn chi phí khởi tạo và trả kết quả.

Nếu mỗi lượt tốn \(\Theta(1)\), thời gian thường cùng bậc với \(N\). Nếu mỗi lượt quét dữ liệu, thực hiện phép toán trên số lớn hoặc cập nhật một cấu trúc dữ liệu, cần cộng chi phí từng lượt.

### Ví dụ: lặp cho đến khi phần dư đủ nhỏ

~~~text
x = initial_value
while abs(x) > epsilon:
    x = update(x)
return x
~~~

Số lượt phụ thuộc vào:

- Giá trị ban đầu của \(x\).
- Quy tắc update.
- Ngưỡng sai số \(\epsilon\).
- Cách tính abs và update trong mô hình máy.

Vì vậy, kết quả phân tích có thể là \(T(x_0,\epsilon)\), không chỉ là \(T(n)\). Nếu đầu vào còn có kích thước \(n\), ta có thể cần biểu thức nhiều tham số \(T(n,\epsilon)\).

## 2. Phân biệt hội tụ và kết thúc hữu hạn

Hai khái niệm này có liên quan nhưng không đồng nghĩa.

**Hội tụ** là tính chất của một dãy trạng thái. Chẳng hạn, \(x_k\to L\) có nghĩa là các trạng thái tiến gần đến giới hạn \(L\) khi \(k\) tăng không giới hạn.

**Kết thúc hữu hạn** có nghĩa là sau một số hữu hạn lượt, điều kiện dừng của chương trình trở thành đúng và thuật toán thoát khỏi vòng lặp.

Một dãy có thể hội tụ mà không bao giờ đạt chính xác giới hạn. Ví dụ:

\[
x_{k+1}=\frac{x_k}{2},\qquad x_0=1.
\]

Ta có:

\[
x_k=\frac{1}{2^k}.
\]

Dãy hội tụ về \(0\), nhưng \(x_k>0\) với mọi \(k\) hữu hạn. Vì thế, vòng lặp:

~~~text
x = 1
while x != 0:
    x = x / 2
~~~

không kết thúc trong số học thực chính xác.

Nếu thay điều kiện bằng:

~~~text
while x > epsilon:
    x = x / 2
~~~

với \(\epsilon>0\), vòng lặp sẽ kết thúc sau một số hữu hạn lượt, vì \(x_k\) cuối cùng nhỏ hơn hoặc bằng \(\epsilon\).

### Ba câu hỏi phải tách riêng

1. **Có tiến triển không?** Trạng thái có thay đổi theo hướng mong muốn hay có thể bị kẹt?
2. **Có hội tụ không?** Dãy trạng thái hoặc sai số có tiến đến một giới hạn không?
3. **Có dừng hữu hạn không?** Điều kiện dừng có được thỏa mãn sau hữu hạn lượt không?

Chỉ chứng minh sai số tiến về \(0\) chưa đủ để chứng minh vòng lặp kết thúc nếu điều kiện dừng yêu cầu sai số bằng đúng \(0\). Ngược lại, một thuật toán có thể dừng hữu hạn mà không có quá trình hội tụ, chẳng hạn vòng lặp tìm phần tử kết thúc khi tìm thấy hoặc hết mảng.

## 3. Chứng minh vòng lặp kết thúc bằng đại lượng tiến triển

Để chứng minh một vòng lặp dừng, ta thường tìm một đại lượng đo tiến triển, còn gọi là *variant* hoặc hàm xếp hạng.

Một hàm xếp hạng hữu ích thường thỏa mãn:

- Giá trị nằm trong một tập có thứ tự tốt, chẳng hạn các số nguyên không âm.
- Mỗi lượt thực hiện làm giá trị giảm nghiêm ngặt.
- Khi vòng lặp tiếp tục, giá trị vẫn thuộc miền hợp lệ.

Vì không tồn tại một dãy vô hạn các số nguyên không âm giảm nghiêm ngặt, vòng lặp phải kết thúc.

### Ví dụ: chia đôi một số nguyên dương

~~~text
x = n
while x > 0:
    x = floor(x / 2)
~~~

Chọn hàm xếp hạng:

\[
V(x)=x.
\]

Nếu \(x>0\), sau cập nhật:

\[
x'=\left\lfloor\frac{x}{2}\right\rfloor<x.
\]

Đồng thời \(x'\) vẫn là số nguyên không âm. Vì \(V(x)\) giảm nghiêm ngặt trong các số nguyên không âm, vòng lặp kết thúc.

Ta còn có thể tính số lượt. Sau \(k\) lượt:

\[
x_k=\left\lfloor\frac{n}{2^k}\right\rfloor.
\]

Vòng lặp tiếp tục khi \(x_k>0\), tức \(2^k\leq n\). Số lượt là:

\[
N(n)=\lfloor\log_2 n\rfloor+1
\]

với \(n\geq1\). Do đó:

\[
N(n)=\Theta(\log n).
\]

Hàm xếp hạng chứng minh kết thúc; công thức dãy giúp định lượng thời gian. Hai bước có mục tiêu khác nhau.

### Giảm nghiêm ngặt nhưng chưa đủ

Nếu trạng thái là số thực dương và mỗi lượt chia đôi:

\[
x_{k+1}=x_k/2,
\]

thì \(x_k\) giảm nghiêm ngặt và bị chặn dưới bởi \(0\), nhưng vòng lặp không nhất thiết kết thúc nếu điều kiện yêu cầu \(x=0\). Tính chất “giảm và bị chặn dưới” có thể chứng minh hội tụ, nhưng không bảo đảm đạt giá trị dừng trong hữu hạn bước.

Với số thực, cần thêm một điều kiện như ngưỡng dương \(\epsilon\), một chứng minh rằng trạng thái đạt chính xác giá trị dừng, hoặc một lập luận hữu hạn khác.

## 4. Điều kiện dừng theo sai số tuyệt đối

Trong các thuật toán số, ta thường có một ước lượng hiện tại \(x_k\) và muốn sai số nhỏ hơn ngưỡng \(\epsilon\).

Nếu nghiệm thật là \(x^*\), sai số tuyệt đối là:

\[
e_k=|x_k-x^*|.
\]

Một điều kiện dừng lý tưởng có thể là:

\[
e_k\leq\epsilon.
\]

Trong thực tế, thuật toán thường không biết \(x^*\), nên có thể dùng phần dư, độ rộng khoảng hoặc thay đổi giữa hai ước lượng liên tiếp làm tiêu chí thay thế. Mối liên hệ giữa đại lượng kiểm tra và sai số thật cần được chứng minh riêng.

### Sai số giảm theo tỷ lệ cố định

Giả sử tồn tại \(q\) với \(0<q<1\) sao cho:

\[
e_{k+1}\leq q e_k.
\]

Áp dụng lặp lại:

\[
e_k\leq q^k e_0.
\]

Muốn bảo đảm \(e_k\leq\epsilon\), chỉ cần:

\[
q^k e_0\leq\epsilon.
\]

Nếu \(e_0>\epsilon>0\), lấy logarit:

\[
k\ln q\leq\ln(\epsilon/e_0).
\]

Vì \(\ln q<0\), khi chia hai vế cho \(\ln q\), chiều bất đẳng thức đổi:

\[
k\geq
\frac{\ln(e_0/\epsilon)}{\ln(1/q)}.
\]

Do đó, số lượt cần thiết có cận:

\[
\boxed{
N=O\left(\log\frac{e_0}{\epsilon}\right)
}
\]

khi \(q\) là hằng số nhỏ hơn \(1\). Nếu mỗi lượt thật sự chỉ giảm sai số theo tỷ lệ cố định và không dừng sớm, số lượt thường là \(\Theta(\log(e_0/\epsilon))\).

### Ví dụ: giảm sai số một nửa

Nếu:

\[
e_{k+1}=\frac{e_k}{2},
\]

thì:

\[
e_k=\frac{e_0}{2^k}.
\]

Điều kiện \(e_k\leq\epsilon\) tương đương:

\[
k\geq\log_2\frac{e_0}{\epsilon}.
\]

Số lượt cần thiết là:

\[
N=
\max\left(
0,\left\lceil\log_2\frac{e_0}{\epsilon}\right\rceil
\right).
\]

Kết quả cho thấy độ chính xác mong muốn cũng là một phần của kích thước bài toán. Nếu giảm \(\epsilon\) xuống mười lần, số lượt chỉ tăng thêm một lượng tỷ lệ với \(\log 10\), không tăng gấp mười.

## 5. Điều kiện dừng theo sai số tương đối

Sai số tuyệt đối không phải lúc nào cũng phù hợp. Một sai số \(10^{-4}\) có thể rất nhỏ khi nghiệm có độ lớn \(10^3\), nhưng rất lớn khi nghiệm có độ lớn \(10^{-8}\).

Sai số tương đối thường có dạng:

\[
e_{\mathrm{rel}}
=
\frac{|x_k-x^*|}{|x^*|}
\]

khi \(x^*\neq0\). Nếu nghiệm có thể bằng hoặc gần \(0\), công thức này không ổn định; một dạng thực dụng là chuẩn hóa bằng một thang đo dương:

\[
e_{\mathrm{scaled}}
=
\frac{|x_k-x^*|}{\max(1,|x_k|,|x^*|)}.
\]

Điều kiện dừng có thể yêu cầu sai số tương đối không vượt quá \(\epsilon\).

Khi sai số giảm theo tỷ lệ \(q\), số lượt vẫn có dạng logarit theo tỷ số giữa sai số ban đầu và ngưỡng. Tuy nhiên, phải xác định đúng đại lượng đang giảm: sai số tuyệt đối, sai số tương đối hay phần dư. Không thể thay thế chúng cho nhau nếu chưa chứng minh quan hệ.

### Tiêu chí kết hợp tuyệt đối và tương đối

Một tiêu chí thường gặp trong tính toán số là:

\[
|x_{k+1}-x_k|
\leq
\epsilon_{\mathrm{abs}}
+
\epsilon_{\mathrm{rel}}|x_{k+1}|.
\]

Trong đó:

- \(\epsilon_{\mathrm{abs}}\) là dung sai tuyệt đối.
- \(\epsilon_{\mathrm{rel}}\) là dung sai tương đối.
- Vế trái đo thay đổi giữa hai ước lượng liên tiếp.

Tiêu chí này hữu ích trong thực hành, nhưng thay đổi nhỏ giữa hai lần lặp không tự động chứng minh nghiệm gần đúng. Thuật toán có thể tiến rất chậm, bị kẹt do làm tròn hoặc hội tụ đến một điểm không phải nghiệm cần tìm. Cần có lập luận toán học liên hệ tiêu chí dừng với sai số thật.

## 6. Ví dụ: phương pháp chia đôi khoảng

Giả sử hàm liên tục \(f\) trên đoạn \([a,b]\), với:

\[
f(a)f(b)<0.
\]

Theo định lý giá trị trung gian, tồn tại ít nhất một nghiệm trong đoạn. Phương pháp chia đôi lấy trung điểm:

\[
m=\frac{a+b}{2},
\]

rồi chọn nửa đoạn vẫn có hai đầu mút trái dấu.

Sau mỗi lượt, độ rộng đoạn giảm một nửa.

~~~text
left = a
right = b

while right - left > epsilon:
    mid = (left + right) / 2

    if f(left) * f(mid) <= 0:
        right = mid
    else:
        left = mid

return (left + right) / 2
~~~

Ở đây, bất biến là đoạn hiện tại vẫn chứa ít nhất một nghiệm, theo giả thiết và quy tắc cập nhật. Độ rộng đoạn sau \(k\) lượt là:

\[
L_k=\frac{b-a}{2^k}.
\]

Điều kiện dừng:

\[
L_k\leq\epsilon.
\]

Suy ra:

\[
\frac{b-a}{2^k}\leq\epsilon
\quad\Longrightarrow\quad
k\geq\log_2\frac{b-a}{\epsilon}.
\]

Số lượt cần thiết là:

\[
\boxed{
N=
\max\left(
0,\left\lceil\log_2\frac{b-a}{\epsilon}\right\rceil
\right)
}
\]

và:

\[
N=O\left(\log\frac{b-a}{\epsilon}\right).
\]

Nếu mỗi lượt tính \(f(m)\) với chi phí \(C_f\), tổng thời gian có dạng:

\[
T=
O\left(
C_f\log\frac{b-a}{\epsilon}
\right).
\]

Nếu \(C_f\) phụ thuộc kích thước dữ liệu hoặc độ dài bit của số, phải giữ chi phí đó trong mô hình.

### Hội tụ không đồng nghĩa với tìm được nghiệm chính xác

Chia đôi tạo ra các đoạn lồng nhau có độ rộng tiến về \(0\). Nếu dừng theo \(\epsilon>0\), thuật toán kết thúc hữu hạn và trả về một xấp xỉ có thể kiểm soát sai số vị trí. Nó không nhất thiết trả về nghiệm chính xác, trừ khi phép tính hoặc dữ liệu có cấu trúc đặc biệt.

Trong số học dấu phẩy động, cần kiểm tra trường hợp trung điểm được làm tròn thành một đầu mút. Khi đó, cập nhật có thể không làm đoạn ngắn lại. Một cài đặt vững chắc phải phát hiện trạng thái không còn tiến triển hoặc dùng tiêu chí dừng phù hợp với độ chính xác máy.

## 7. Ví dụ: phương pháp Newton và hội tụ bậc hai

Phương pháp Newton tìm nghiệm của \(f(x)=0\) bằng cập nhật:

\[
x_{k+1}
=
x_k-\frac{f(x_k)}{f'(x_k)}
\]

khi đạo hàm tồn tại và khác \(0\).

Vòng lặp có thể dừng khi phần dư đủ nhỏ:

\[
|f(x_k)|\leq\epsilon,
\]

hoặc khi hai ước lượng liên tiếp đủ gần:

\[
|x_{k+1}-x_k|\leq\epsilon.
\]

Đây là các tiêu chí thực dụng. Chúng không luôn tương đương với sai số nghiệm \(|x_k-x^*|\); mối quan hệ còn phụ thuộc vào đạo hàm và điều kiện của bài toán.

### Hội tụ bậc hai gần nghiệm

Nếu nghiệm \(x^*\) là nghiệm đơn, \(f\) đủ trơn và giá trị khởi tạo đủ gần nghiệm, Newton thường có tính chất sai số:

\[
e_{k+1}\leq C e_k^2
\]

với một hằng số \(C>0\) trong vùng hội tụ thích hợp.

Lấy logarit của sai số:

\[
\ln\frac1{e_{k+1}}
\geq
2\ln\frac1{e_k}-\ln C.
\]

Bỏ qua phần hằng số sau khi đã vào vùng hội tụ, độ chính xác theo số chữ số đúng có thể tăng gần gấp đôi qua mỗi lượt. Vì vậy, số lượt để đạt sai số \(\epsilon\) có bậc:

\[
N=O\left(\log\log\frac1\epsilon\right)
\]

sau giai đoạn khởi đầu và dưới các giả thiết hội tụ đã nêu.

Đây là tốc độ rất nhanh so với hội tụ tuyến tính, nhưng không phải bảo đảm toàn cục cho mọi hàm và mọi điểm khởi tạo. Newton có thể phân kỳ, đi vào chu trình, gặp đạo hàm bằng \(0\), hoặc tiến đến một nghiệm không mong muốn nếu điều kiện không phù hợp.

### Vì sao phải nêu giả thiết?

Nếu chỉ viết “Newton có thời gian \(O(\log\log(1/\epsilon))\)” mà không nêu điều kiện ban đầu và vùng hội tụ, phát biểu đó quá rộng. Cần xác định:

- Nghiệm có phải nghiệm đơn không?
- Đạo hàm có tồn tại và không bằng \(0\) trong vùng xét không?
- Điểm khởi tạo có đủ gần nghiệm không?
- Chi phí tính \(f\) và \(f'\) là bao nhiêu?
- Tiêu chí dừng dựa trên sai số thật hay phần dư?

Tổng thời gian là số lượt nhân với chi phí một lượt, cộng chi phí khởi tạo và kiểm tra. Nếu tính \(f\) và \(f'\) tốn \(C_f(n)\) và \(C_{f'}(n)\), chi phí mỗi lượt có thể là:

\[
C_{\mathrm{iter}}(n)
=
\Theta(C_f(n)+C_{f'}(n)).
\]

## 8. Ví dụ: thuật toán Euclid tìm ước chung lớn nhất

Thuật toán Euclid tính \(\gcd(a,b)\) với hai số nguyên không âm. Khi \(b>0\), cập nhật:

\[
(a,b)\leftarrow(b,a\bmod b).
\]

~~~text
while b != 0:
    r = a mod b
    a = b
    b = r

return a
~~~

Mỗi lượt thay cặp hiện tại bằng cặp có số thứ hai là phần dư. Ta có:

\[
0\leq a\bmod b<b
\]

khi \(b>0\). Vì thế, số thứ hai là số nguyên không âm và giảm nghiêm ngặt. Vòng lặp kết thúc khi phần dư bằng \(0\).

### Cận số lượt

Trong dãy phần dư, mỗi hai bước làm giá trị giảm ít nhất một nửa. Do đó, số bước là:

\[
O(\log\min(a,b))
\]

với đầu vào dương, theo cận số lượt phép chia Euclid.

Cận này có thể thấy qua việc các cặp đầu vào tạo ra số lượt lớn nhất liên quan đến các số Fibonacci liên tiếp. Số Fibonacci thứ \(k\) tăng theo hàm mũ theo \(k\), nên chỉ cần \(O(\log \min(a,b))\) bước để chạm đến giá trị nhỏ nhất.

Nếu phân tích theo mô hình bit, phép chia số nguyên không nhất thiết có chi phí hằng số. Khi \(a,b\) có tối đa \(B\) bit, cần tính thêm chi phí của phép chia và phép lấy phần dư trên các số \(B\) bit. Cận số lượt không tự động là cận thời gian bit.

Ví dụ này có hai điểm đáng chú ý:

- Hàm xếp hạng nguyên giảm chứng minh thuật toán kết thúc.
- Quy luật giảm của phần dư cho cận logarit về số lượt.

## 9. Vòng lặp dừng theo dữ liệu và phân tích trường hợp

Một vòng lặp có điều kiện phụ thuộc dữ liệu thường có số lượt khác nhau giữa các đầu vào cùng kích thước.

Xét tìm kiếm tuyến tính:

~~~text
i = 0
while i < n and A[i] != target:
    i = i + 1
~~~

Nếu tìm thấy mục tiêu ở vị trí đầu, vòng lặp chạy rất ít lượt. Nếu mục tiêu ở cuối hoặc không tồn tại, vòng lặp có thể quét cả mảng.

Với \(n\) phần tử:

- Trường hợp tốt nhất: \(\Theta(1)\).
- Trường hợp xấu nhất: \(\Theta(n)\).
- Trung bình: phụ thuộc phân phối vị trí của mục tiêu.

Nếu vị trí xuất hiện phân bố đều và mục tiêu chắc chắn có mặt, số phép so sánh kỳ vọng là:

\[
\frac{n+1}{2}=\Theta(n).
\]

Nếu dữ liệu thường chứa mục tiêu ở gần đầu, kỳ vọng có thể nhỏ hơn. Không được suy ra thời gian trung bình chỉ từ điều kiện dừng; phải nêu phân phối đầu vào.

### Điều kiện dừng theo cấu trúc dữ liệu

Một số vòng lặp kết thúc khi:

- Hàng đợi rỗng trong BFS.
- Ngăn xếp không còn phần tử cần xử lý.
- Không còn cạnh hoặc phần tử thỏa điều kiện.
- Không còn phép thư giãn nào làm thay đổi khoảng cách.
- Tập ứng viên không còn thay đổi.

Trong các trường hợp này, số lượt phụ thuộc vào dữ liệu và cấu trúc trạng thái. Có thể dùng số phần tử còn lại, số cạnh chưa xét hoặc một hàm thế năng để chứng minh kết thúc và giới hạn tổng công việc.

### Khi trạng thái có thể quay lại

Nếu cập nhật có thể đưa thuật toán về trạng thái đã gặp, vòng lặp có thể chạy mãi. Một thuật toán lặp cần có cách ngăn chu trình, chẳng hạn đánh dấu trạng thái đã thăm, giảm một đại lượng xếp hạng hoặc chứng minh hàm mục tiêu cải thiện theo một thứ tự không thể quay lại.

Không phải mọi đại lượng “có vẻ tiến triển” đều là chứng minh kết thúc. Cần chỉ rõ nó giảm nghiêm ngặt hoặc có một cấu trúc hữu hạn bảo đảm không lặp vô hạn.

## 10. Phân tích tổng thời gian khi chi phí mỗi lượt thay đổi

Số lượt chỉ là một phần của độ phức tạp. Nếu chi phí lượt thứ \(k\) là \(C_k\), tổng chi phí là:

\[
T(n)=\sum_{k=0}^{N(n)-1}C_k.
\]

Một vài tình huống thường gặp:

| Số lượt | Chi phí mỗi lượt | Tổng thời gian |
|---|---|---|
| \(\Theta(\log n)\) | \(\Theta(1)\) | \(\Theta(\log n)\) |
| \(\Theta(\log n)\) | \(\Theta(n)\) | \(\Theta(n\log n)\) |
| \(\Theta(\log n)\) | Tỷ lệ với \(2^k\) | Có thể là \(\Theta(n)\) nếu tổng hình học dừng gần \(n\) |
| \(\Theta(\log\log n)\) | \(\Theta(n)\) | \(\Theta(n\log\log n)\) |
| Phụ thuộc dữ liệu \(N(x)\) | \(\Theta(1)\) | \(\Theta(N(x))\) |

Ví dụ, vòng lặp lặp đến khi sai số giảm dưới \(\epsilon\) có thể cần \(O(\log(1/\epsilon))\) lượt. Nếu mỗi lượt thực hiện một phép quét \(n\) phần tử, tổng thời gian là:

\[
O\left(n\log\frac1\epsilon\right).
\]

Nếu mỗi lượt thực hiện một phép toán trên số có \(B\) bit, cần thêm chi phí số học theo \(B\) trong mô hình bit.

## 11. Chọn tiêu chí dừng phù hợp

Một tiêu chí dừng tốt phải vừa phản ánh yêu cầu chính xác của bài toán, vừa bảo đảm thuật toán có thể kiểm tra được trong thực tế.

### 11.1. Dừng theo độ rộng khoảng

Dùng khi thuật toán duy trì một khoảng chứa nghiệm hoặc chứa đáp án:

\[
b_k-a_k\leq\epsilon.
\]

Cần chứng minh khoảng vẫn chứa nghiệm qua mỗi lần cập nhật và độ rộng giảm theo một quy luật đủ nhanh.

### 11.2. Dừng theo phần dư

Dùng khi có phương trình hoặc điều kiện cần thỏa:

\[
\|F(x_k)\|\leq\epsilon.
\]

Phần dư nhỏ có thể là dấu hiệu nghiệm gần đúng, nhưng mức sai số nghiệm còn phụ thuộc tính điều kiện của \(F\). Nếu đạo hàm gần \(0\) hoặc bài toán kém điều kiện, phần dư nhỏ chưa chắc đồng nghĩa nghiệm gần.

### 11.3. Dừng theo thay đổi trạng thái

Một tiêu chí phổ biến là:

\[
\|x_{k+1}-x_k\|\leq\epsilon.
\]

Tiêu chí này dễ tính nhưng có thể dừng sớm nếu thuật toán tiến rất chậm. Nó cũng có thể báo thay đổi nhỏ do sai số làm tròn trong khi trạng thái chưa đạt nghiệm.

### 11.4. Dừng theo số lượt tối đa

Trong hệ thống thực tế, có thể đặt giới hạn \(N_{\max}\) để tránh chạy vô hạn:

~~~text
iteration = 0
while not converged() and iteration < max_iterations:
    update()
    iteration = iteration + 1

if not converged():
    report_non_convergence()
~~~

Giới hạn này bảo đảm chương trình thoát khỏi vòng lặp sau nhiều nhất \(N_{\max}\) lượt, nhưng không chứng minh đã hội tụ. Kết quả cần phân biệt “đã hội tụ” với “dừng do đạt giới hạn”.

## 12. Độ chính xác máy và trạng thái không còn tiến triển

Trong số học thực chính xác, một đại lượng có thể tiếp tục thay đổi vô hạn lần với bước nhỏ dần. Trên máy tính, số dấu phẩy động có độ chính xác hữu hạn.

Một số tình huống có thể xảy ra:

- Cập nhật nhỏ hơn khoảng cách giữa hai số biểu diễn được, khiến giá trị mới bằng giá trị cũ.
- Trung điểm của khoảng chia đôi bị làm tròn thành một đầu mút.
- Phần dư tính được bằng \(0\) do làm tròn dù nghiệm chưa chính xác tuyệt đối.
- Sai số đo được giảm rồi tăng nhẹ do tích lũy sai số số học.

Vì vậy, một vòng lặp số cần xem xét độ chính xác máy và tiêu chí dừng. Có thể dùng dung sai tuyệt đối và tương đối, phát hiện trạng thái không thay đổi, hoặc giới hạn số lượt. Tuy nhiên, khi dừng do không còn tiến triển hay đạt giới hạn, chương trình phải báo đúng trạng thái để người gọi không nhầm với hội tụ thành công.

## 13. Quy trình phân tích vòng lặp phụ thuộc dữ liệu

Khi đọc một vòng lặp không có số lượt cố định, hãy làm theo trình tự:

1. **Xác định trạng thái:** những biến nào quyết định bước tiếp theo và điều kiện dừng?
2. **Viết điều kiện tiếp tục:** phủ định điều kiện dừng để biết vòng lặp còn chạy khi nào.
3. **Mô hình hóa cập nhật:** viết \(x_{k+1}=F(x_k,\text{input})\).
4. **Tìm đại lượng tiến triển:** chọn số nguyên không âm giảm nghiêm ngặt hoặc sai số giảm theo một quy luật đã chứng minh.
5. **Chứng minh kết thúc:** xác nhận điều kiện dừng đạt được sau hữu hạn bước; nếu chỉ chứng minh hội tụ, hãy kiểm tra liệu ngưỡng dừng có dương hay không.
6. **Tính số lượt:** giải bất đẳng thức theo \(k\), hoặc dùng cận cho số bước.
7. **Tính chi phí mỗi lượt:** bao gồm thao tác dữ liệu, số học, truy cập bộ nhớ và I/O nếu có.
8. **Chọn loại phân tích:** tốt nhất, xấu nhất, trung bình theo đầu vào hoặc kỳ vọng theo lựa chọn ngẫu nhiên.
9. **Nêu tham số đầy đủ:** có thể cần \(T(n,\epsilon)\), \(T(a,b)\) hoặc \(T(n,B)\), không chỉ một biến.
10. **Kiểm tra triển khai:** xem tràn số, sai số dấu phẩy động, điểm bất động và giới hạn số lượt có ảnh hưởng không.

### Mẫu báo cáo

Một kết luận rõ ràng có thể viết như sau:

“Với đầu vào có kích thước \(n\), sai số ban đầu \(e_0\) và ngưỡng \(\epsilon>0\), nếu mỗi lượt thỏa \(e_{k+1}\leq q e_k\) với hằng số \(0<q<1\), thì số lượt không vượt quá \(O(\log(e_0/\epsilon))\). Nếu chi phí mỗi lượt là \(C(n)\), tổng thời gian là \(O(C(n)\log(e_0/\epsilon))\). Kết luận giả định phép cập nhật được thực hiện chính xác và điều kiện sai số đã được chứng minh là hợp lệ.”

Cách viết này nêu cả điều kiện hội tụ, ngưỡng dừng, chi phí mỗi lượt và giả thiết.

## 14. Những lỗi thường gặp

**Đồng nhất hội tụ với kết thúc.** Dãy có thể tiến đến giới hạn mà không bao giờ đạt chính xác giới hạn trong số hữu hạn lượt. Hãy kiểm tra điều kiện dừng thực tế.

**Chỉ chứng minh đại lượng giảm.** Một đại lượng thực dương giảm nghiêm ngặt vẫn có thể giảm vô hạn lần. Muốn chứng minh kết thúc hữu hạn, dùng đại lượng nguyên không âm giảm nghiêm ngặt hoặc một lập luận hữu hạn tương đương.

**Bỏ qua ngưỡng \(\epsilon\).** Số lượt thường phụ thuộc vào độ chính xác yêu cầu. Nếu \(\epsilon\) thay đổi theo đầu vào, phải giữ nó trong hàm thời gian.

**Dùng phần dư như sai số mà không chứng minh.** Phần dư nhỏ không luôn bảo đảm nghiệm gần. Cần điều kiện về đạo hàm, tính điều kiện hoặc một định lý sai số thích hợp.

**Nhầm số lượt với tổng thời gian.** Mỗi lượt có thể quét dữ liệu, thực hiện phép chia số lớn hoặc cập nhật cấu trúc phức tạp. Phải cộng chi phí theo lượt.

**Khẳng định Newton luôn hội tụ bậc hai.** Hội tụ bậc hai chỉ có trong vùng và dưới các giả thiết thích hợp. Điểm khởi tạo xấu hoặc đạo hàm bằng \(0\) có thể làm thuật toán thất bại.

**Không phân biệt dừng thành công với dừng do giới hạn.** Đạt ngưỡng sai số và chạm số lượt tối đa là hai trạng thái khác nhau.

**Bỏ qua sai số dấu phẩy động.** Cập nhật có thể bị làm tròn thành trạng thái không đổi. Một vòng lặp lý thuyết có thể không còn tiến triển trên máy.

**Không nêu nguồn dữ liệu.** Nếu số lượt phụ thuộc vị trí phần tử, cấu trúc đồ thị hoặc phân phối đầu vào, kết quả trung bình cần giả thiết tương ứng.

## 15. Bài tập tự kiểm tra

### Bài 1 — Chia đôi số nguyên

~~~text
x = n
while x > 0:
    x = floor(x / 2)
~~~

Chứng minh vòng lặp kết thúc và xác định số lượt theo \(n\).

**Gợi ý:** Chọn \(V(x)=x\) làm hàm xếp hạng. Sau \(k\) lượt, \(x_k=\lfloor n/2^k\rfloor\).

### Bài 2 — Sai số giảm theo tỷ lệ

Một thuật toán có sai số thỏa:

\[
e_{k+1}\leq 0.8e_k.
\]

Nếu sai số ban đầu là \(e_0\) và cần \(e_k\leq\epsilon\), hãy tìm cận số lượt.

**Gợi ý:**

\[
0.8^k e_0\leq\epsilon
\quad\Longrightarrow\quad
k\geq
\frac{\ln(e_0/\epsilon)}{\ln(1/0.8)}.
\]

### Bài 3 — Chia đôi khoảng

Một đoạn ban đầu có độ rộng \(L_0=20\). Mỗi lượt chia đôi đoạn. Cần độ rộng không vượt \(10^{-3}\). Viết bất đẳng thức xác định số lượt tối thiểu.

**Gợi ý:**

\[
\frac{20}{2^k}\leq10^{-3}.
\]

Suy ra \(k\geq\lceil\log_2(20000)\rceil\).

### Bài 4 — Hội tụ nhưng không dừng chính xác

Xét \(x_0=1\), \(x_{k+1}=x_k/3\). Dãy có hội tụ về \(0\) không? Vòng lặp với điều kiện \(x\neq0\) có kết thúc trong số học thực chính xác không?

**Đáp án:** Dãy hội tụ về \(0\), nhưng \(x_k=3^{-k}>0\) với mọi \(k\) hữu hạn, nên vòng lặp không kết thúc.

### Bài 5 — Chi phí mỗi lượt

Một vòng lặp có số lượt \(\Theta(\log(1/\epsilon))\). Mỗi lượt quét mảng \(n\) phần tử. Hãy viết tổng thời gian theo \(n\) và \(\epsilon\).

**Đáp án:**

\[
T(n,\epsilon)=\Theta\left(n\log\frac1\epsilon\right)
\]

nếu chi phí quét mỗi lượt là \(\Theta(n)\) và các giả thiết về số lượt là đúng.

### Bài 6 — Newton

Nêu ít nhất ba giả thiết cần kiểm tra trước khi dùng kết luận hội tụ bậc hai của Newton để ước lượng số lượt.

**Gợi ý:** Nghiệm đơn, hàm đủ trơn, đạo hàm không bằng \(0\) trong vùng xét, điểm khởi tạo đủ gần nghiệm và thuật toán đã vào vùng hội tụ.

### Bài 7 — Euclid

Với \(a,b\) là số nguyên dương, thuật toán Euclid cập nhật \((a,b)\leftarrow(b,a\bmod b)\). Chọn đại lượng nào để chứng minh thuật toán kết thúc?

**Đáp án:** Số thứ hai \(b\), là số nguyên không âm và giảm nghiêm ngặt mỗi lượt khi \(b>0\).

### Bài 8 — Dừng do giới hạn

Một thuật toán dừng khi sai số đủ nhỏ hoặc khi đã chạy 100 lượt. Nếu thoát ở lượt thứ 100 nhưng sai số vẫn lớn hơn ngưỡng, có thể kết luận thuật toán đã hội tụ không?

**Đáp án:** Không. Nó dừng do đạt giới hạn lượt; cần báo trạng thái chưa hội tụ.

## 16. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách phân tích vòng lặp lặp đến hội tụ và điều kiện dừng phụ thuộc dữ liệu khi có thể:

- Viết trạng thái qua các lượt và biểu diễn quy tắc cập nhật.
- Phân biệt hội tụ của dãy với kết thúc hữu hạn của chương trình.
- Chọn hàm xếp hạng nguyên không âm để chứng minh vòng lặp dừng.
- Tính số lượt khi sai số giảm theo tỷ lệ cố định.
- Phân tích điều kiện dừng theo sai số tuyệt đối, tương đối, phần dư hoặc độ rộng khoảng.
- Giải thích số lượt của phương pháp chia đôi và các giả thiết của nó.
- Nêu điều kiện để Newton có hội tụ bậc hai và không khái quát quá mức.
- Chứng minh thuật toán Euclid kết thúc và có số lượt logarit.
- Tách chi phí mỗi lượt khỏi số lượt để lập tổng thời gian.
- Phân biệt kết thúc do hội tụ với kết thúc do chạm giới hạn lượt.
- Nhận biết ảnh hưởng của sai số dấu phẩy động, tràn số và phân phối đầu vào.

Vòng lặp phụ thuộc dữ liệu đòi hỏi phân tích cả trạng thái, điều kiện dừng và chi phí của từng lượt. Một chứng minh hội tụ chưa đủ nếu chương trình yêu cầu đạt chính xác giới hạn; một chứng minh kết thúc cũng chưa cho biết số lượt nếu chưa có cận tiến triển. Khi mô hình hóa rõ ngưỡng sai số, quy luật giảm và chi phí cập nhật, ta có thể đánh giá thời gian theo cả kích thước đầu vào lẫn độ chính xác cần đạt.
