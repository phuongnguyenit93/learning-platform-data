# Cận Chernoff và điều kiện độc lập phù hợp

Trong phân tích thuật toán ngẫu nhiên, biết kỳ vọng của một đại lượng chưa đủ để kết luận nó thường nằm gần kỳ vọng. Một thuật toán có số lần va chạm kỳ vọng nhỏ vẫn có thể gặp một lần chạy có số va chạm rất lớn. **Cận Chernoff** (*Chernoff bounds*) cho biết xác suất tổng của nhiều biến ngẫu nhiên độc lập lệch đáng kể khỏi kỳ vọng nhỏ đến mức nào.

Cận Chernoff đặc biệt hữu ích khi một đại lượng là tổng các biến chỉ báo, chẳng hạn số lần thành công trong nhiều phép thử độc lập, số phần tử rơi vào một bucket hoặc số sự kiện xảy ra trong một chuỗi bước ngẫu nhiên. Tuy nhiên, điều kiện độc lập phải phù hợp với mô hình. Không thể chỉ thấy các biến có cùng phân bố hoặc không tương quan rồi tự động áp dụng công thức Chernoff.

## 1. Mô hình tổng các biến Bernoulli

Một biến ngẫu nhiên Bernoulli nhận giá trị 1 khi một sự kiện xảy ra và 0 khi sự kiện không xảy ra. Xét các biến:

\[
X_1,X_2,\ldots,X_n\in\{0,1\}.
\]

Đặt:

\[
p_i=\Pr[X_i=1].
\]

Giả sử các biến \(X_i\) **độc lập lẫn nhau** (*mutually independent*). Tổng số sự kiện xảy ra là:

\[
X=\sum_{i=1}^{n}X_i.
\]

Kỳ vọng của tổng:

\[
\mu=\mathbb{E}[X]
=\sum_{i=1}^{n}\mathbb{E}[X_i]
=\sum_{i=1}^{n}p_i.
\]

Các biến không cần có cùng xác suất thành công. Chernoff vẫn áp dụng khi \(p_i\) khác nhau, miễn là điều kiện độc lập và miền giá trị phù hợp được đáp ứng.

## 2. Cận Chernoff cho đuôi trên

Với mọi \(\delta>0\), cận Chernoff cho tổng các biến Bernoulli độc lập là:

\[
\boxed{
\Pr[X\ge(1+\delta)\mu]
\le
\left(
\frac{e^\delta}{(1+\delta)^{1+\delta}}
\right)^\mu.
}
\]

Một dạng đơn giản hơn, thường dễ sử dụng:

\[
\boxed{
\Pr[X\ge(1+\delta)\mu]
\le
\exp\left(
-\frac{\delta^2\mu}{2+\delta}
\right).
}
\]

Đây là cận cho **đuôi trên**: tổng \(X\) lớn hơn kỳ vọng \(\mu\) một tỷ lệ \(\delta\). Khi \(\delta\) cố định dương và \(\mu\) tăng, xác suất này giảm theo hàm mũ của \(\mu\).

Với \(0<\delta\le1\), có thể dùng dạng yếu hơn nhưng gọn:

\[
\Pr[X\ge(1+\delta)\mu]
\le
\exp\left(-\frac{\delta^2\mu}{3}\right).
\]

## 3. Cận Chernoff cho đuôi dưới

Với \(0<\delta<1\), cận cho tổng nhỏ hơn kỳ vọng một tỷ lệ \(\delta\) là:

\[
\boxed{
\Pr[X\le(1-\delta)\mu]
\le
\exp\left(-\frac{\delta^2\mu}{2}\right).
}
\]

Đuôi dưới chỉ có ý nghĩa với \(0<\delta<1\), vì \(X\ge0\) và ngưỡng \((1-\delta)\mu\) sẽ âm nếu \(\delta>1\).

Ghép hai phía, với \(0<\delta\le1\):

\[
\boxed{
\Pr[|X-\mu|\ge\delta\mu]
\le
2\exp\left(-\frac{\delta^2\mu}{3}\right).
}
\]

Hệ số 2 xuất hiện do cộng xác suất của hai sự kiện đuôi trên và đuôi dưới. Cận này cho thấy nếu kỳ vọng \(\mu\) đủ lớn, tổng thường tập trung quanh kỳ vọng với xác suất sai lệch giảm theo hàm mũ.

## 4. Vì sao cần độc lập?

Ý tưởng chứng minh Chernoff thường dùng **hàm sinh mômen** (*moment-generating function*). Với \(\lambda>0\), bất đẳng thức Markov cho:

\[
\Pr[X\ge a]
=\Pr[e^{\lambda X}\ge e^{\lambda a}]
\le
\frac{\mathbb{E}[e^{\lambda X}]}{e^{\lambda a}}.
\]

Do \(X=\sum_iX_i\):

\[
e^{\lambda X}
=\prod_{i=1}^{n}e^{\lambda X_i}.
\]

Nếu các \(X_i\) độc lập lẫn nhau, kỳ vọng của tích phân tích thành tích các kỳ vọng:

\[
\mathbb{E}[e^{\lambda X}]
=\prod_{i=1}^{n}\mathbb{E}[e^{\lambda X_i}].
\]

Với biến Bernoulli:

\[
\mathbb{E}[e^{\lambda X_i}]
=1-p_i+p_ie^\lambda
=1+p_i(e^\lambda-1).
\]

Dùng bất đẳng thức \(1+u\le e^u\):

\[
\begin{aligned}
\mathbb{E}[e^{\lambda X}]
&=\prod_i(1+p_i(e^\lambda-1))\\
&\le\prod_i e^{p_i(e^\lambda-1)}\\
&=e^{\mu(e^\lambda-1)}.
\end{aligned}
\]

Thay vào bất đẳng thức Markov:

\[
\Pr[X\ge a]
\le
\exp\left(\mu(e^\lambda-1)-\lambda a\right).
\]

Chọn \(a=(1+\delta)\mu\) và \(\lambda=\ln(1+\delta)\), ta thu được:

\[
\Pr[X\ge(1+\delta)\mu]
\le
\left(
\frac{e^\delta}{(1+\delta)^{1+\delta}}
\right)^\mu.
\]

Điểm then chốt là bước phân tích tích kỳ vọng thành tích các kỳ vọng. Nếu các biến phụ thuộc, đẳng thức này nói chung không đúng. Vì thế, không thể bỏ điều kiện độc lập khỏi chứng minh.

## 5. Độc lập lẫn nhau, độc lập từng đôi và không tương quan

Các khái niệm sau không thể thay thế cho nhau:

- **Độc lập lẫn nhau:** mọi tập con các biến có phân bố chung bằng tích các phân bố biên tương ứng. Đây là giả thiết chuẩn trong cận Chernoff cơ bản.
- **Độc lập từng đôi:** mỗi cặp biến độc lập, nhưng một nhóm ba biến trở lên vẫn có thể phụ thuộc.
- **Không tương quan:** hiệp phương sai giữa từng cặp bằng 0; điều này còn yếu hơn độc lập từng đôi.

Độc lập lẫn nhau kéo theo độc lập từng đôi và không tương quan khi các kỳ vọng hữu hạn tồn tại. Chiều ngược lại không đúng nói chung.

Độc lập từng đôi thường đủ để tính phương sai của tổng bằng tổng phương sai, từ đó có thể dùng bất đẳng thức Chebyshev. Nhưng nó không tự động cho cận đuôi giảm theo hàm mũ như Chernoff.

Ví dụ, lấy hai bit ngẫu nhiên độc lập đều \(U,V\) và đặt:

\[
X_1=U,\qquad X_2=V,\qquad X_3=U\oplus V,
\]

trong đó \(\oplus\) là phép XOR. Mỗi cặp trong ba biến độc lập từng đôi, nhưng cả bộ ba không độc lập lẫn nhau vì:

\[
X_1\oplus X_2\oplus X_3=0
\]

luôn đúng. Cấu trúc phụ thuộc chung này không được phát hiện nếu chỉ kiểm tra từng cặp.

Khi mô hình chỉ có độc lập từng đôi, cần dùng một cận phù hợp với giả thiết thực sự có, chẳng hạn Chebyshev, hoặc chứng minh thêm một điều kiện phụ thuộc có cấu trúc cho phép dùng một biến thể Chernoff.

## 6. Ví dụ: số lần thành công trong các phép thử độc lập

Giả sử thực hiện \(n=10.000\) phép thử độc lập, mỗi phép thử thành công với xác suất \(p=0{,}2\). Gọi \(X_i\) là biến chỉ báo thành công ở phép thử thứ \(i\). Khi đó:

\[
X=\sum_{i=1}^{10.000}X_i,
\qquad
\mu=np=2.000.
\]

Ta muốn chặn xác suất số lần thành công vượt quá 10% so với kỳ vọng:

\[
X\ge1{,}1\mu=2.200.
\]

Ở đây \(\delta=0{,}1\). Dùng cận đuôi trên dạng đơn giản:

\[
\begin{aligned}
\Pr[X\ge2.200]
&\le
\exp\left(
-\frac{0{,}1^2\cdot2.000}{2+0{,}1}
\right)\\
&=\exp(-9{,}5238\ldots)\\
&\approx7{,}3\times10^{-5}.
\end{aligned}
\]

Cận trên này có thể không bằng xác suất thực tế, nhưng nó bảo đảm xác suất vượt ngưỡng không lớn hơn giá trị vừa tính. Ta không cần liệt kê mọi tổ hợp kết quả của 10.000 phép thử.

## 7. Ví dụ: số phần tử rơi vào một bucket

Có \(n\) phần tử được phân phối độc lập vào \(m\) bucket. Giả sử mỗi phần tử có xác suất \(1/m\) rơi vào một bucket cụ thể \(b\). Đặt:

\[
X_i=
\begin{cases}
1,&\text{nếu phần tử }i\text{ vào bucket }b,\\
0,&\text{nếu không.}
\end{cases}
\]

Nếu vị trí của từng phần tử được chọn độc lập, các biến chỉ báo \(X_i\) độc lập lẫn nhau. Số phần tử trong bucket \(b\) là:

\[
X_b=\sum_{i=1}^{n}X_i,
\qquad
\mu=\frac nm.
\]

Với \(\delta>0\):

\[
\Pr\left[
X_b\ge(1+\delta)\frac nm
\right]
\le
\exp\left(
-\frac{\delta^2(n/m)}{2+\delta}
\right).
\]

Đây là cận cho một bucket đã chọn trước. Nếu muốn bảo đảm đồng thời cho tất cả \(m\) bucket, dùng cận hợp (*union bound*):

\[
\Pr[\exists b:\ X_b\ge(1+\delta)n/m]
\le
m\exp\left(
-\frac{\delta^2(n/m)}{2+\delta}
\right).
\]

Để cận này nhỏ, kỳ vọng \(n/m\) phải đủ lớn so với \(\log m\) và mức sai lệch cần kiểm soát. Cận cho một bucket riêng lẻ không tự động là cận đồng thời cho mọi bucket.

## 8. Cận cộng và cách chọn tham số

Cận Chernoff thường được viết theo sai lệch tương đối \(\delta\). Đôi khi bài toán yêu cầu một ngưỡng cộng \(t\), chẳng hạn:

\[
X\ge\mu+t.
\]

Ta có thể đặt:

\[
\delta=\frac{t}{\mu}
\]

khi \(\mu>0\), rồi dùng:

\[
\Pr[X\ge\mu+t]
\le
\exp\left(
-\frac{t^2}{2\mu+t}
\right).
\]

Với \(0<t\le\mu\), dạng đơn giản hơn là:

\[
\Pr[X\ge\mu+t]
\le
\exp\left(-\frac{t^2}{3\mu}\right).
\]

Khi chọn \(\delta\) hoặc \(t\), cần bảo đảm ngưỡng đang xét đúng với câu hỏi. Cận đuôi trên, đuôi dưới và cận hai phía có miền áp dụng khác nhau.

## 9. Khi các biến không độc lập

Nếu các biến phụ thuộc, không nên áp dụng trực tiếp cận Chernoff cơ bản. Trước tiên hãy xác định dạng phụ thuộc:

- Các biến chỉ độc lập từng đôi?
- Các biến có quan hệ phụ thuộc âm (*negative association*)?
- Có thể chia thành các nhóm độc lập không?
- Có thể xây dựng một martingale và dùng bất đẳng thức tập trung như Azuma–Hoeffding không?
- Có một phép ghép (*coupling*) với các biến độc lập để so sánh xác suất không?

Một số biến thể của cận Chernoff vẫn đúng dưới các điều kiện phụ thuộc đặc biệt, chẳng hạn một số họ biến có phụ thuộc âm. Tuy nhiên, cần phát biểu và chứng minh đúng điều kiện của biến thể đó; không thể suy ra chỉ từ việc các biến có kỳ vọng giống nhau.

Nếu chỉ biết kỳ vọng và không có thông tin phụ thuộc, cận Markov là lựa chọn tổng quát:

\[
\Pr[X\ge a]\le\frac{\mathbb{E}[X]}{a}
\qquad(X\ge0,\ a>0).
\]

Nếu biết thêm phương sai hữu hạn, có thể dùng Chebyshev:

\[
\Pr[|X-\mu|\ge t]
\le\frac{\operatorname{Var}(X)}{t^2}.
\]

Các cận này thường yếu hơn Chernoff nhưng cần ít giả thiết hơn.

## 10. Cách áp dụng cận Chernoff trong phân tích thuật toán

Khi muốn dùng Chernoff, hãy làm theo trình tự:

1. Xác định đại lượng cần kiểm soát, chẳng hạn số lần thành công hoặc số phần tử trong bucket.
2. Viết đại lượng đó thành tổng \(X=\sum_iX_i\) của các biến chỉ báo.
3. Kiểm tra mỗi \(X_i\) nằm trong \(\{0,1\}\) hoặc miền bị chặn phù hợp.
4. Chứng minh các biến độc lập lẫn nhau, hoặc nêu rõ biến thể cận dùng cho cấu trúc phụ thuộc.
5. Tính kỳ vọng \(\mu=\sum_i\mathbb{E}[X_i]\).
6. Chuyển ngưỡng cần xét thành \((1+\delta)\mu\), \((1-\delta)\mu\) hoặc \(\mu+t\).
7. Chọn cận đuôi trên, đuôi dưới hoặc hai phía đúng với ngưỡng.
8. Nếu cần bảo đảm cho nhiều sự kiện, áp dụng union bound sau khi đã có cận cho từng sự kiện.
9. Kiểm tra cận cuối có đủ nhỏ theo kích thước đầu vào và mục tiêu xác suất hay không.

## 11. Những lỗi thường gặp

- **Chỉ biết kỳ vọng rồi áp dụng Chernoff:** cần giả thiết độc lập hoặc một điều kiện phụ thuộc được hỗ trợ bởi biến thể phù hợp.
- **Nhầm độc lập từng đôi với độc lập lẫn nhau:** độc lập từng đôi không đủ cho cận mũ tổng quát.
- **Cho rằng các biến có cùng phân bố là độc lập:** cùng phân bố không nói lên quan hệ phụ thuộc.
- **Dùng cận đuôi dưới với \(\delta\ge1\):** miền chuẩn của cận đuôi dưới là \(0<\delta<1\).
- **Quên xác suất theo từng sự kiện khi xét nhiều bucket:** cận cho một bucket cần được kết hợp bằng union bound nếu muốn bảo đảm đồng thời.
- **Nhầm cận trên với xác suất chính xác:** Chernoff cho một giới hạn trên, không nhất thiết bằng xác suất thật.
- **Bỏ qua hệ số kỳ vọng \(\mu\):** độ tập trung mạnh phụ thuộc vào quy mô kỳ vọng, không chỉ vào số biến.
- **Giả định độc lập qua các bước có dùng chung trạng thái:** cần kiểm tra cách sinh ngẫu nhiên thực sự tạo ra các biến, thay vì suy ra độc lập từ mô tả bề ngoài.

Cận Chernoff biến kỳ vọng thành bảo đảm xác suất về mức dao động của tổng biến ngẫu nhiên. Sức mạnh của cận đến từ khả năng phân tích hàm sinh mômen, trong đó độc lập cho phép tách kỳ vọng của tích. Khi áp dụng vào thuật toán, phải xác định rõ biến ngẫu nhiên, kỳ vọng, điều kiện độc lập và ngưỡng sai lệch; nếu các biến phụ thuộc, hãy chọn một cận khác hoặc chứng minh điều kiện cho một biến thể phù hợp.
