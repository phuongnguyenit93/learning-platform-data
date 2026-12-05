# Phân biệt hội tụ gần chắc chắn, theo xác suất và theo phân phối

## 1. Vì sao có nhiều kiểu hội tụ?

Trong xác suất, ta thường xét một dãy biến ngẫu nhiên

\[
X_1,X_2,\ldots
\]

và muốn mô tả điều gì xảy ra khi chỉ số \(n\) tăng. Chẳng hạn, \(X_n\) có thể là sai số của một thuật toán ngẫu nhiên sau \(n\) bước, trung bình mẫu sau \(n\) quan sát hoặc kết quả của một phép mô phỏng ngày càng dài.

Khái niệm “\(X_n\) tiến gần đến \(X\)” có thể mang nhiều ý nghĩa:

- Với hầu hết mọi kết quả của phép thử, giá trị \(X_n\) tiến đến giá trị \(X\).
- Xác suất \(X_n\) lệch khỏi \(X\) quá một ngưỡng nhỏ dần về 0.
- Phân phối xác suất của \(X_n\) tiến gần phân phối của \(X\), dù từng giá trị có thể không gần nhau trên cùng một phép thử.

Ba cách hiểu này tương ứng với **hội tụ gần chắc chắn**, **hội tụ theo xác suất** và **hội tụ theo phân phối**. Chúng có mức độ mạnh yếu khác nhau và phục vụ các mục tiêu phân tích khác nhau.

Khi so sánh hai biến ngẫu nhiên theo từng kết quả \(\omega\), ta cần chúng được xác định trên cùng một không gian xác suất. Hội tụ theo phân phối chỉ so sánh các phân phối, nên không đòi hỏi hai biến ngẫu nhiên phải được xây dựng trên cùng không gian.

## 2. Hội tụ gần chắc chắn

Cho \(X_n\) và \(X\) là các biến ngẫu nhiên thực trên cùng không gian xác suất \((\Omega,\mathcal F,P)\). Ta nói \(X_n\) **hội tụ gần chắc chắn** đến \(X\), ký hiệu

\[
\boxed{X_n\xrightarrow{\text{a.s.}}X,}
\]

nếu

\[
P\left(\left\{\omega:
\lim_{n\to\infty}X_n(\omega)=X(\omega)
\right\}\right)=1.
\]

Nói cách khác, với xác suất 1, dãy giá trị thực \(X_1(\omega),X_2(\omega),\ldots\) hội tụ đến \(X(\omega)\). Có thể tồn tại một tập kết quả ngoại lệ có xác suất bằng 0 mà tại đó sự hội tụ không xảy ra.

Một cách viết tương đương là: với mọi \(\varepsilon>0\),

\[
P\left(
\limsup_{n\to\infty}
\{|X_n-X|>\varepsilon\}
\right)=0.
\]

Ở đây, biến cố \(\limsup A_n\) là biến cố các sự kiện \(A_n\) xảy ra vô hạn lần. Vì vậy, điều kiện nói rằng với xác suất 1, sai lệch lớn hơn \(\varepsilon\) chỉ xuất hiện hữu hạn lần, với mọi \(\varepsilon>0\).

### 2.1. Ví dụ đơn giản

Xét một biến ngẫu nhiên \(X\) bất kỳ và đặt

\[
X_n=X+\frac1n.
\]

Với mọi kết quả \(\omega\),

\[
X_n(\omega)=X(\omega)+\frac1n
\longrightarrow X(\omega).
\]

Do sự hội tụ xảy ra tại mọi \(\omega\), ta có

\[
X_n\xrightarrow{\text{a.s.}}X.
\]

Đây là ví dụ mạnh hơn yêu cầu gần chắc chắn: không có kết quả ngoại lệ nào.

### 2.2. Ý nghĩa

Hội tụ gần chắc chắn mô tả hành vi theo từng kết quả của phép thử. Nó hữu ích khi muốn khẳng định rằng một quá trình ngẫu nhiên, sau khi cố định kết quả \(\omega\), cuối cùng sẽ tiến đến giá trị giới hạn.

Ví dụ, trong một mô phỏng, hội tụ gần chắc chắn có thể diễn giải rằng với xác suất 1, chuỗi kết quả của một lần chạy dài dần sẽ tiến tới giới hạn đã nêu. Điều này không có nghĩa mọi lần chạy đều phải hội tụ; vẫn có thể có một tập các lần chạy ngoại lệ có xác suất bằng 0.

## 3. Hội tụ theo xác suất

Ta nói \(X_n\) **hội tụ theo xác suất** đến \(X\), ký hiệu

\[
\boxed{X_n\xrightarrow{P}X,}
\]

nếu với mọi \(\varepsilon>0\),

\[
\boxed{
\lim_{n\to\infty}
P(|X_n-X|>\varepsilon)=0.
}
\]

Điều kiện này nói rằng xác suất sai lệch lớn hơn bất kỳ ngưỡng dương cố định nào đều tiến về 0.

Khác với hội tụ gần chắc chắn, ta không yêu cầu dãy \(X_n(\omega)\) phải hội tụ với từng kết quả \(\omega\). Ở mỗi chỉ số \(n\), ta chỉ kiểm soát xác suất của tập kết quả có sai lệch lớn.

### 3.1. Ví dụ

Giả sử \(X_n\) có phân phối

\[
P(X_n=1)=\frac1n,\qquad
P(X_n=0)=1-\frac1n.
\]

Đặt biến giới hạn \(X=0\). Với \(0<\varepsilon<1\),

\[
P(|X_n-X|>\varepsilon)
=P(X_n=1)
=\frac1n\longrightarrow0.
\]

Với \(\varepsilon\ge1\), xác suất sai lệch lớn hơn \(\varepsilon\) bằng 0. Vì vậy,

\[
X_n\xrightarrow{P}0.
\]

Ví dụ này mô tả một biến ngẫu nhiên ngày càng có xác suất lớn nhận giá trị 0. Tuy nhiên, chỉ từ các phân phối riêng lẻ trên chưa thể kết luận hội tụ gần chắc chắn; cần biết cách các biến \(X_n\) cùng được xây dựng trên một không gian xác suất.

### 3.2. Kiểm tra bằng xác suất sai lệch

Để chứng minh hội tụ theo xác suất, quy trình thường là:

1. Cố định một \(\varepsilon>0\) tùy ý.
2. Xác định biến cố \(|X_n-X|>\varepsilon\).
3. Tính hoặc chặn trên xác suất của biến cố đó.
4. Chứng minh cận trên tiến về 0 khi \(n\to\infty\).

Nếu có thể tìm được một dãy số \(b_n(\varepsilon)\) sao cho

\[
P(|X_n-X|>\varepsilon)
\le b_n(\varepsilon)
\quad\text{và}\quad
b_n(\varepsilon)\to0,
\]

thì kết luận được \(X_n\xrightarrow{P}X\).

Một công cụ thường dùng là bất đẳng thức Markov. Nếu \(E[|X_n-X|]\) tồn tại và tiến về 0, thì

\[
P(|X_n-X|>\varepsilon)
\le\frac{E[|X_n-X|]}{\varepsilon}
\longrightarrow0.
\]

Do đó, hội tụ trong trung bình tuyệt đối \(E[|X_n-X|]\to0\) là một điều kiện đủ để có hội tụ theo xác suất.

## 4. Hội tụ theo phân phối

Ta nói \(X_n\) **hội tụ theo phân phối** đến \(X\), ký hiệu

\[
\boxed{X_n\xrightarrow{d}X,}
\]

nếu hàm phân phối tích lũy của \(X_n\) hội tụ đến hàm phân phối tích lũy của \(X\) tại mọi điểm liên tục của hàm giới hạn:

\[
\boxed{
F_{X_n}(x)\longrightarrow F_X(x)
\quad\text{tại mọi điểm liên tục }x\text{ của }F_X.
}
\]

Đây còn được gọi là hội tụ yếu của các phân phối xác suất.

Điều kiện chỉ yêu cầu hội tụ tại các điểm liên tục của CDF giới hạn. Tại điểm có bước nhảy, không bắt buộc các giá trị CDF phải hội tụ theo công thức trên.

### 4.1. Ví dụ về điểm gián đoạn của CDF giới hạn

Đặt \(X_n=1/n\) và \(X=0\) là các biến ngẫu nhiên hằng. Khi đó, với mọi \(n\), \(X_n\) có giá trị \(1/n\), còn \(X\) có giá trị 0.

Ta có

\[
F_{X_n}(x)=
\begin{cases}
0,&x<1/n,\\
1,&x\ge1/n,
\end{cases}
\qquad
F_X(x)=
\begin{cases}
0,&x<0,\\
1,&x\ge0.
\end{cases}
\]

Với mọi \(x<0\), hai CDF đều bằng 0. Với mọi \(x>0\), khi \(n\) đủ lớn thì \(1/n<x\), nên cả hai CDF đều bằng 1. Do đó CDF hội tụ tại mọi điểm liên tục của \(F_X\).

Tại \(x=0\), ta có

\[
F_{X_n}(0)=0,\qquad F_X(0)=1.
\]

Hai giá trị không hội tụ bằng nhau tại đây, nhưng \(x=0\) là điểm gián đoạn của \(F_X\), nên điều đó không vi phạm định nghĩa hội tụ theo phân phối.

Trong ví dụ này, \(X_n\) còn hội tụ gần chắc chắn và theo xác suất đến \(X\), vì vậy cũng hội tụ theo phân phối.

### 4.2. Cách hiểu qua hàm thử liên tục bị chặn

Một đặc trưng tương đương của hội tụ theo phân phối là

\[
E[g(X_n)]\longrightarrow E[g(X)]
\]

với mọi hàm liên tục và bị chặn \(g:\mathbb R\to\mathbb R\).

Cách nhìn này hữu ích khi không thuận tiện tính trực tiếp CDF. Nó nói rằng mọi phép đo liên tục, bị chặn trên giá trị của biến ngẫu nhiên đều có kỳ vọng tiến tới giá trị tương ứng của biến giới hạn.

Hội tụ theo phân phối tập trung vào hình dạng của phân phối xác suất. Nó không yêu cầu \(X_n\) và \(X\) phải gần nhau trên cùng một kết quả của phép thử.

## 5. Quan hệ giữa ba kiểu hội tụ

Ba kiểu hội tụ có quan hệ kéo theo:

\[
\boxed{
X_n\xrightarrow{\text{a.s.}}X
\quad\Longrightarrow\quad
X_n\xrightarrow{P}X
\quad\Longrightarrow\quad
X_n\xrightarrow{d}X.
}
\]

Hai chiều kéo theo này đúng trong điều kiện chuẩn của các định nghĩa trên. Các chiều ngược lại nói chung không đúng.

### 5.1. Gần chắc chắn kéo theo theo xác suất

Giả sử \(X_n\to X\) gần chắc chắn. Với một \(\varepsilon>0\), đặt

\[
I_n=\mathbf 1_{\{|X_n-X|>\varepsilon\}}.
\]

Do \(X_n(\omega)\to X(\omega)\) với xác suất 1, với xác suất 1 ta có \(I_n(\omega)\to0\). Đồng thời \(0\le I_n\le1\). Theo định lý hội tụ bị chặn,

\[
\begin{aligned}
P(|X_n-X|>\varepsilon)
&=E[I_n]\\
&\longrightarrow0.
\end{aligned}
\]

Điều này đúng với mọi \(\varepsilon>0\), nên \(X_n\to X\) theo xác suất.

### 5.2. Theo xác suất kéo theo theo phân phối

Giả sử \(X_n\to X\) theo xác suất. Chọn một điểm liên tục \(x\) của \(F_X\) và một số \(\delta>0\). Ta có các chặn:

\[
\begin{aligned}
F_X(x-\delta)
-P(|X_n-X|>\delta)
&\le F_{X_n}(x),\\
F_{X_n}(x)
&\le F_X(x+\delta)
+P(|X_n-X|>\delta).
\end{aligned}
\]

Khi \(n\to\infty\), xác suất sai lệch lớn hơn \(\delta\) tiến về 0. Vì \(x\) là điểm liên tục của \(F_X\), cho \(\delta\downarrow0\) thì hai cận \(F_X(x-\delta)\) và \(F_X(x+\delta)\) cùng tiến về \(F_X(x)\).

Suy ra

\[
F_{X_n}(x)\longrightarrow F_X(x)
\]

tại mọi điểm liên tục của \(F_X\). Do đó \(X_n\to X\) theo phân phối.

### 5.3. Sơ đồ quan hệ

~~~text
Hội tụ gần chắc chắn
          |
          v
Hội tụ theo xác suất
          |
          v
Hội tụ theo phân phối
~~~

Mỗi mũi tên là một định lý kéo theo. Không được đảo chiều mũi tên nếu chưa có giả thiết bổ sung.

## 6. Chiều ngược không đúng: theo xác suất không kéo theo gần chắc chắn

Xét không gian xác suất \(\Omega=[0,1)\) với xác suất đều. Với mỗi số nguyên \(k\ge0\) và \(j=0,1,\ldots,2^k-1\), đặt chỉ số

\[
n=2^k+j
\]

và định nghĩa

\[
X_n(\omega)=
\begin{cases}
1,&\dfrac{j}{2^k}\le\omega<
\dfrac{j+1}{2^k},\\
0,&\text{trường hợp còn lại}.
\end{cases}
\]

Các khối chỉ số liên tiếp lần lượt có độ dài \(1,2,4,8,\ldots\). Với mỗi \(n\) thuộc khối \(k\), biến \(X_n\) bằng 1 trên một khoảng có độ dài \(2^{-k}\). Vì vậy,

\[
P(X_n=1)=2^{-k}\longrightarrow0.
\]

Đặt \(X=0\). Với mọi \(0<\varepsilon<1\),

\[
P(|X_n-X|>\varepsilon)=2^{-k}\to0.
\]

Do đó \(X_n\to0\) theo xác suất.

Tuy nhiên, với mỗi \(\omega\in[0,1)\), trong mỗi khối \(k\) có đúng một khoảng chứa \(\omega\). Vì vậy, trong mỗi khối có đúng một chỉ số \(n\) sao cho \(X_n(\omega)=1\). Khi \(k\) tăng, các khối tiếp tục xuất hiện, nên \(X_n(\omega)=1\) vô hạn lần. Đồng thời, từ các khối có độ dài ít nhất 2, cũng có vô hạn chỉ số cho giá trị 0.

Vì thế, với mọi \(\omega\in[0,1)\), dãy \(X_n(\omega)\) không hội tụ đến 0. Ta có hội tụ theo xác suất nhưng không hội tụ gần chắc chắn.

Ví dụ này cho thấy xác suất sai lệch tại từng chỉ số có thể nhỏ dần, trong khi một kết quả \(\omega\) cụ thể vẫn có thể gặp sai lệch lớn vô hạn lần.

## 7. Chiều ngược không đúng: theo phân phối không kéo theo theo xác suất

Lấy \(\Omega=[0,1]\) với phân phối đều và đặt

\[
U(\omega)=\omega,\qquad
X(\omega)=U(\omega),\qquad
X_n(\omega)=1-U(\omega)
\]

cho mọi \(n\).

Vì \(U\) và \(1-U\) đều có phân phối đều trên \([0,1]\), nên \(X_n\) có cùng phân phối với \(X\) ở mọi \(n\). Do đó,

\[
X_n\xrightarrow{d}X.
\]

Nhưng

\[
|X_n-X|=|1-2U|
\]

không phụ thuộc \(n\). Chẳng hạn,

\[
P(|X_n-X|>1/2)=1/2
\]

với mọi \(n\), nên xác suất này không tiến về 0. Vì vậy \(X_n\) không hội tụ theo xác suất đến \(X\), và cũng không hội tụ gần chắc chắn đến \(X\).

Ví dụ này cho thấy hai biến ngẫu nhiên có thể có phân phối giống hệt nhau nhưng giá trị của chúng trên cùng một kết quả vẫn khác nhau đáng kể.

## 8. Định lý dãy con

Một kết quả quan trọng giúp hiểu rõ hơn quan hệ giữa hội tụ theo xác suất và hội tụ gần chắc chắn là **định lý dãy con**:

\[
\boxed{
X_n\xrightarrow{P}X
\quad\Longleftrightarrow\quad
\text{mọi dãy con của }(X_n)
\text{ đều có một dãy con nữa hội tụ a.s. đến }X.
}
\]

Ý nghĩa của định lý:

- Nếu \(X_n\) hội tụ theo xác suất, ta có thể chọn từ bất kỳ dãy con nào một dãy con nhỏ hơn hội tụ gần chắc chắn.
- Ngược lại, nếu mọi dãy con đều chứa một dãy con hội tụ gần chắc chắn đến \(X\), thì dãy ban đầu phải hội tụ theo xác suất.

### 8.1. Vì sao có thể chọn dãy con hội tụ gần chắc chắn?

Giả sử \(X_n\to X\) theo xác suất. Ta chọn lần lượt các chỉ số \(n_k\) đủ lớn sao cho

\[
P(|X_{n_k}-X|>2^{-k})<2^{-k}.
\]

Khi đó,

\[
\sum_{k=1}^{\infty}
P(|X_{n_k}-X|>2^{-k})
<\infty.
\]

Theo bổ đề Borel–Cantelli thứ nhất, xác suất các biến cố \(|X_{n_k}-X|>2^{-k}\) xảy ra vô hạn lần bằng 0. Vì vậy, với xác suất 1, từ một chỉ số đủ lớn trở đi ta có

\[
|X_{n_k}-X|\le2^{-k}.
\]

Vế phải tiến về 0, nên \(X_{n_k}\to X\) gần chắc chắn.

Kết quả này rất hữu ích khi cần trích ra một dãy con có hành vi hội tụ mạnh hơn từ một dãy chỉ biết hội tụ theo xác suất.

## 9. Bảng so sánh ba kiểu hội tụ

| Tiêu chí | Gần chắc chắn | Theo xác suất | Theo phân phối |
|---|---|---|---|
| Ký hiệu | \(X_n\to X\) a.s. | \(X_n\to X\) in probability | \(X_n\to X\) in distribution |
| Điều kiện chính | Hội tụ theo từng \(\omega\), trừ tập xác suất 0 | \(P(|X_n-X|>\varepsilon)\to0\) với mọi \(\varepsilon>0\) | CDF hội tụ tại điểm liên tục của CDF giới hạn |
| So sánh giá trị trên cùng không gian | Có | Có | Không cần |
| Mô tả | Hành vi của hầu hết quỹ đạo | Xác suất sai lệch lớn | Hình dạng phân phối |
| Mức độ | Mạnh nhất trong ba loại | Trung gian | Yếu nhất trong ba loại |
| Kéo theo | Theo xác suất, theo phân phối | Theo phân phối | Không kéo theo hai loại mạnh hơn |

## 10. Chọn kiểu hội tụ trong bài toán thực tế

Việc chọn khái niệm phụ thuộc vào câu hỏi cần trả lời.

**Khi quan tâm hành vi của từng lần chạy:** dùng hội tụ gần chắc chắn. Ví dụ, muốn khẳng định một thuật toán mô phỏng cho kết quả tiến tới giá trị giới hạn với xác suất 1 khi số bước tăng.

**Khi quan tâm xác suất sai lệch:** dùng hội tụ theo xác suất. Ví dụ, muốn chứng minh xác suất sai số của một bộ ước lượng vượt quá ngưỡng \(\varepsilon\) tiến về 0 khi số quan sát tăng.

**Khi quan tâm phân phối giới hạn:** dùng hội tụ theo phân phối. Ví dụ, muốn chứng minh phân phối của một thống kê chuẩn hóa tiến tới phân phối chuẩn, như trong định lý giới hạn trung tâm. Kết luận này mô tả phân phối của thống kê khi kích thước mẫu lớn; nó không tự động khẳng định các giá trị của thống kê trên từng kết quả tiến gần một biến ngẫu nhiên cố định.

Trong phân tích thuật toán ngẫu nhiên, các câu hỏi khác nhau đòi hỏi các kiểu hội tụ khác nhau. Sai số nhỏ với xác suất cao là phát biểu theo xác suất; phân phối của thời gian chạy chuẩn hóa tiến tới một luật giới hạn là phát biểu theo phân phối; hành vi ổn định trên hầu hết các lần chạy vô hạn là phát biểu gần chắc chắn.

## 11. Những nhầm lẫn thường gặp

- **Đảo chiều các mũi tên kéo theo:** gần chắc chắn kéo theo theo xác suất, và theo xác suất kéo theo theo phân phối. Các chiều ngược lại không đúng nói chung.
- **Cho rằng hội tụ theo phân phối so sánh từng giá trị:** hội tụ theo phân phối chỉ so sánh luật xác suất, không yêu cầu \(X_n(\omega)\) gần \(X(\omega)\).
- **Kiểm tra một ngưỡng \(\varepsilon\) duy nhất:** hội tụ theo xác suất yêu cầu điều kiện đúng với mọi \(\varepsilon>0\).
- **Đòi CDF hội tụ tại mọi điểm:** chỉ cần hội tụ tại các điểm liên tục của CDF giới hạn.
- **Nhầm xác suất sai lệch nhỏ với sai lệch chỉ xảy ra hữu hạn lần:** hội tụ theo xác suất xét từng chỉ số; hội tụ gần chắc chắn kiểm soát việc sai lệch xảy ra vô hạn lần trên quỹ đạo.
- **Tự giả sử độc lập:** các định nghĩa và hai định lý kéo theo cơ bản không yêu cầu dãy biến ngẫu nhiên độc lập.
- **Bỏ qua không gian xác suất:** hội tụ gần chắc chắn và theo xác suất so sánh các biến trên cùng không gian; hội tụ theo phân phối chỉ cần so sánh phân phối của chúng.

## 12. Bài tập tự kiểm tra

**Bài 1.** Phát biểu định nghĩa hội tụ gần chắc chắn, hội tụ theo xác suất và hội tụ theo phân phối. Trong định nghĩa hội tụ theo phân phối, vì sao chỉ xét các điểm liên tục của CDF giới hạn?

**Bài 2.** Cho \(X_n=X+1/n\), trong đó \(X\) là một biến ngẫu nhiên thực. Chứng minh \(X_n\) hội tụ gần chắc chắn, theo xác suất và theo phân phối đến \(X\).

**Bài 3.** Cho \(P(X_n=1)=1/n\), \(P(X_n=0)=1-1/n\), và \(X=0\). Chứng minh \(X_n\to X\) theo xác suất.

**Bài 4.** Trên \([0,1]\) với phân phối đều, đặt \(X=U\) và \(X_n=1-U\) cho mọi \(n\). Chứng minh \(X_n\to X\) theo phân phối nhưng không theo xác suất.

**Bài 5.** Giải thích bằng lời sự khác nhau giữa “xác suất sai lệch lớn tại chỉ số \(n\) tiến về 0” và “với xác suất 1, sai lệch lớn chỉ xảy ra hữu hạn lần”.

**Bài 6.** Nếu \(X_n\to X\) theo xác suất, định lý dãy con cho phép kết luận điều gì về các dãy con của \((X_n)\)?

**Đáp án kiểm tra:**

- Bài 1:
  - Gần chắc chắn: \(P(\lim_n X_n=X)=1\).
  - Theo xác suất: \(P(|X_n-X|>\varepsilon)\to0\) với mọi \(\varepsilon>0\).
  - Theo phân phối: \(F_{X_n}(x)\to F_X(x)\) tại mọi điểm liên tục của \(F_X\). Tại điểm gián đoạn, CDF giới hạn có bước nhảy nên các giá trị tại đúng điểm đó không cần hội tụ theo yêu cầu của định nghĩa.

- Bài 2: Với mọi \(\omega\), \(X_n(\omega)-X(\omega)=1/n\to0\), nên hội tụ gần chắc chắn. Hội tụ gần chắc chắn kéo theo hội tụ theo xác suất và theo phân phối.

- Bài 3: Với \(0<\varepsilon<1\),

\[
P(|X_n-X|>\varepsilon)=P(X_n=1)=\frac1n\to0.
\]

Với \(\varepsilon\ge1\), xác suất bằng 0. Do đó hội tụ theo xác suất.

- Bài 4: \(1-U\) và \(U\) đều có phân phối đều trên \([0,1]\), nên các CDF giống nhau và hội tụ theo phân phối. Nhưng \(P(|X_n-X|>1/2)=P(|1-2U|>1/2)=1/2\) với mọi \(n\), nên không hội tụ theo xác suất.

- Bài 5: Hội tụ theo xác suất kiểm soát xác suất sai lệch ở từng chỉ số riêng lẻ. Hội tụ gần chắc chắn kiểm soát toàn bộ dãy trên từng kết quả, yêu cầu với xác suất 1 không còn sai lệch vượt ngưỡng sau một thời điểm đủ lớn.

- Bài 6: Mọi dãy con của \((X_n)\) đều có một dãy con nữa hội tụ gần chắc chắn đến \(X\).

Ba kiểu hội tụ mô tả ba mức độ kiểm soát khác nhau đối với dãy biến ngẫu nhiên. Nắm vững định nghĩa, quan hệ kéo theo và các phản ví dụ giúp chọn đúng công cụ khi nghiên cứu giới hạn của bộ ước lượng, mô phỏng và thuật toán ngẫu nhiên.
