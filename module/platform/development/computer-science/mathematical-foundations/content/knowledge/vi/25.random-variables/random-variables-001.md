# Biến ngẫu nhiên là hàm từ kết quả phép thử đến giá trị

Khi mô tả một phép thử ngẫu nhiên, ta thường quan tâm đến một đại lượng số được tạo ra từ kết quả của phép thử. Ví dụ, khi tung hai đồng xu, ta có thể quan tâm số mặt ngửa; khi kiểm tra một gói tin, ta có thể quan tâm độ trễ truyền; khi chạy một thuật toán ngẫu nhiên, ta có thể quan tâm số phép so sánh được thực hiện.

**Biến ngẫu nhiên** là công cụ toán học biến mỗi kết quả có thể xảy ra của phép thử thành một giá trị số. Nhờ đó, ta có thể dùng các khái niệm như xác suất, phân phối và hàm phân phối để mô tả đại lượng đang quan tâm.

## 1. Từ phép thử ngẫu nhiên đến biến ngẫu nhiên

Một phép thử ngẫu nhiên được mô tả bằng **không gian mẫu** \(\Omega\), là tập hợp tất cả kết quả có thể xảy ra. Một kết quả cụ thể được ký hiệu là \(\omega\in\Omega\).

**Biến ngẫu nhiên** \(X\) là một hàm ánh xạ từ không gian mẫu đến tập số thực:

\[
\boxed{X:\Omega\longrightarrow\mathbb{R}}
\]

Với mỗi kết quả \(\omega\), hàm \(X\) gán đúng một giá trị số \(X(\omega)\). Giá trị này có thể là số nguyên, số thực hoặc một đại lượng số phù hợp với bài toán.

Điểm cần nhớ:

- \(\omega\) là kết quả của phép thử.
- \(X\) là quy tắc ánh xạ từ kết quả sang giá trị.
- \(X(\omega)\) là giá trị mà biến ngẫu nhiên nhận được khi kết quả \(\omega\) xảy ra.

Tên gọi “ngẫu nhiên” xuất phát từ việc kết quả \(\omega\) chưa biết trước khi thực hiện phép thử. Khi kết quả đã được xác định, giá trị \(X(\omega)\) cũng được xác định theo hàm \(X\).

## 2. Ví dụ: Đếm số mặt ngửa khi tung hai đồng xu

Tung hai đồng xu, mỗi đồng xu có thể xuất hiện mặt ngửa (H) hoặc mặt sấp (T). Không gian mẫu là:

\[
\Omega=\{HH,HT,TH,TT\}.
\]

Định nghĩa biến ngẫu nhiên \(X\) là số mặt ngửa xuất hiện. Khi đó:

| Kết quả \(\omega\) | Giá trị \(X(\omega)\) |
|---|---:|
| HH | 2 |
| HT | 1 |
| TH | 1 |
| TT | 0 |

Ta có thể viết:

\[
X(HH)=2,\quad X(HT)=1,\quad
X(TH)=1,\quad X(TT)=0.
\]

Biến ngẫu nhiên \(X\) chỉ có thể nhận các giá trị trong tập:

\[
\operatorname{Range}(X)=\{0,1,2\}.
\]

Hai kết quả HT và TH khác nhau trong không gian mẫu, nhưng cùng được ánh xạ thành giá trị 1. Điều này cho thấy biến ngẫu nhiên có thể gom nhiều kết quả phép thử vào cùng một giá trị số.

Nếu hai đồng xu cân đối và các lần tung độc lập, bốn kết quả đồng khả năng. Vì vậy:

\[
\begin{aligned}
P(X=0)&=P(\{TT\})=\frac14,\\
P(X=1)&=P(\{HT,TH\})=\frac24=\frac12,\\
P(X=2)&=P(\{HH\})=\frac14.
\end{aligned}
\]

Biến ngẫu nhiên đã chuyển câu hỏi về các chuỗi H/T thành câu hỏi về một đại lượng số: số mặt ngửa.

## 3. Biến ngẫu nhiên xác định các sự kiện

Với một biến ngẫu nhiên \(X\), điều kiện về giá trị của \(X\) tương ứng với một tập kết quả trong không gian mẫu. Chẳng hạn:

\[
\{X=x\}
=\{\omega\in\Omega:X(\omega)=x\}.
\]

Ký hiệu \(\{X=x\}\) là sự kiện biến ngẫu nhiên nhận giá trị \(x\). Tương tự:

\[
\{X\leq x\}
=\{\omega\in\Omega:X(\omega)\leq x\}.
\]

Với ví dụ tung hai đồng xu:

- \(\{X=0\}=\{TT\}\).
- \(\{X=1\}=\{HT,TH\}\).
- \(\{X\geq1\}=\{HH,HT,TH\}\).

Do đó:

\[
P(X\geq1)=P(\{HH,HT,TH\})=\frac34.
\]

Tổng quát, nếu \(S\subseteq\mathbb{R}\), ta có thể xét sự kiện:

\[
\{X\in S\}
=\{\omega\in\Omega:X(\omega)\in S\}.
\]

Đây là cách đưa một tập giá trị của biến ngẫu nhiên trở lại thành một sự kiện của phép thử. Trong xác suất, việc lấy ngược các giá trị thuộc \(S\) như vậy được gọi là ảnh ngược của tập \(S\) qua hàm \(X\).

## 4. Phân phối xác suất của biến ngẫu nhiên

Biến ngẫu nhiên cho biết cách gán giá trị cho kết quả; **phân phối xác suất** cho biết các giá trị đó xuất hiện với xác suất bao nhiêu.

Với một giá trị \(x\), xác suất biến ngẫu nhiên nhận đúng giá trị đó là:

\[
\boxed{P(X=x)=P(\{\omega\in\Omega:X(\omega)=x\})}.
\]

Trong ví dụ hai đồng xu:

| Giá trị \(x\) | \(P(X=x)\) |
|---:|---:|
| 0 | \(1/4\) |
| 1 | \(1/2\) |
| 2 | \(1/4\) |

Các xác suất này không âm và tổng bằng 1:

\[
\sum_{x\in\{0,1,2\}}P(X=x)
=\frac14+\frac12+\frac14=1.
\]

Với biến ngẫu nhiên rời rạc có tập giá trị hữu hạn hoặc đếm được, hàm:

\[
p_X(x)=P(X=x)
\]

được gọi là **hàm khối xác suất** (probability mass function, PMF). Nó thỏa mãn:

\[
p_X(x)\geq0,\qquad
\sum_{x\in\operatorname{Range}(X)}p_X(x)=1.
\]

Nếu một giá trị không thể xảy ra, xác suất của giá trị đó bằng 0. Ta cũng có thể định nghĩa \(p_X(x)=0\) cho mọi giá trị thực không thuộc tập giá trị có thể nhận.

## 5. Một ví dụ khác: Biến chỉ báo

Một biến ngẫu nhiên thường được dùng để ghi nhận một sự kiện có xảy ra hay không. Với sự kiện \(A\), **biến chỉ báo** của A được định nghĩa:

\[
\mathbf{1}_A(\omega)=
\begin{cases}
1,&\omega\in A,\\
0,&\omega\notin A.
\end{cases}
\]

Biến chỉ báo chỉ nhận hai giá trị 0 và 1. Xác suất nhận giá trị 1 chính là xác suất sự kiện A:

\[
P(\mathbf{1}_A=1)=P(A),
\qquad
P(\mathbf{1}_A=0)=1-P(A).
\]

Ví dụ, gieo một xúc xắc cân đối và đặt:

\[
X=
\begin{cases}
1,&\text{nếu số chấm lớn hơn 4},\\
0,&\text{nếu số chấm không lớn hơn 4}.
\end{cases}
\]

Khi đó:

\[
P(X=1)=\frac{2}{6}=\frac13,\qquad
P(X=0)=\frac{4}{6}=\frac23.
\]

Biến chỉ báo hữu ích trong thuật toán và phân tích dữ liệu, chẳng hạn ghi nhận một phép kiểm tra thành công, một yêu cầu bị lỗi hoặc một phần tử có thỏa điều kiện hay không.

## 6. Các loại biến ngẫu nhiên cơ bản

Phân loại phổ biến dựa trên tập giá trị mà biến ngẫu nhiên có thể nhận.

### Biến ngẫu nhiên rời rạc

Biến ngẫu nhiên \(X\) là **rời rạc** nếu tập giá trị có thể nhận là hữu hạn hoặc đếm được. Ví dụ:

- Số mặt ngửa trong một số lần tung đồng xu.
- Số yêu cầu đến máy chủ trong một khoảng thời gian.
- Số lỗi xuất hiện trong một lô sản phẩm.
- Số phép so sánh của một thuật toán trên đầu vào được chọn ngẫu nhiên.

Với biến rời rạc, ta có thể liệt kê các giá trị và xác suất tương ứng bằng PMF.

### Biến ngẫu nhiên liên tục

Một mô hình liên tục thường dùng để biểu diễn đại lượng đo được như thời gian, khoảng cách, nhiệt độ hoặc dung lượng. Trong trường hợp có hàm mật độ \(f_X\), xác suất biến nhận giá trị trong một khoảng được tính bằng tích phân:

\[
P(a\leq X\leq b)=\int_a^b f_X(x)\,dx.
\]

Với biến ngẫu nhiên có mật độ, xác suất nhận đúng một giá trị riêng lẻ bằng 0:

\[
P(X=x)=0.
\]

Vì vậy, với biến liên tục, ta thường hỏi xác suất X nằm trong một khoảng thay vì xác suất X bằng đúng một số thực cụ thể. Không phải mọi biến ngẫu nhiên có vô hạn giá trị đều có mật độ; có những phân phối hỗn hợp hoặc các trường hợp khác cần mô hình nâng cao hơn.

### So sánh

| Đặc điểm | Rời rạc | Liên tục có mật độ |
|---|---|---|
| Tập giá trị | Hữu hạn hoặc đếm được | Thường là một khoảng hoặc tập không đếm được |
| Mô tả xác suất | PMF \(p_X(x)\) | Mật độ \(f_X(x)\) |
| Xác suất tại một điểm | Có thể dương | Bằng 0 |
| Xác suất trên khoảng | Cộng các xác suất điểm trong khoảng | Tích phân mật độ trên khoảng |
| Ví dụ | Số gói tin lỗi | Thời gian truyền một gói tin |

Việc chọn mô hình rời rạc hay liên tục phụ thuộc vào đại lượng và độ chính xác cần mô tả. Số lượng đối tượng thường là rời rạc; thời gian đo được thường được mô hình hóa liên tục.

## 7. Hàm phân phối tích lũy

Với mọi biến ngẫu nhiên thực \(X\), ta định nghĩa **hàm phân phối tích lũy** (cumulative distribution function, CDF):

\[
\boxed{F_X(x)=P(X\leq x)}.
\]

Hàm này cho biết xác suất giá trị của X không vượt quá ngưỡng \(x\). Khác với PMF chỉ áp dụng trực tiếp cho biến rời rạc, CDF được định nghĩa cho cả biến rời rạc và liên tục.

Các tính chất cơ bản của CDF:

1. \(0\leq F_X(x)\leq1\).
2. \(F_X(x)\) không giảm: nếu \(a\leq b\), thì \(F_X(a)\leq F_X(b)\).
3. \(\lim_{x\to-\infty}F_X(x)=0\).
4. \(\lim_{x\to+\infty}F_X(x)=1\).
5. \(F_X\) liên tục bên phải.

Với \(a<b\), xác suất trên khoảng nửa kín được tính:

\[
P(a<X\leq b)=F_X(b)-F_X(a).
\]

### CDF của số mặt ngửa khi tung hai đồng xu

Ta đã có:

\[
P(X=0)=\frac14,\quad
P(X=1)=\frac12,\quad
P(X=2)=\frac14.
\]

Do đó:

\[
F_X(x)=
\begin{cases}
0,&x<0,\\
\frac14,&0\leq x<1,\\
\frac34,&1\leq x<2,\\
1,&x\geq2.
\end{cases}
\]

Ví dụ:

\[
P(0<X\leq1)=F_X(1)-F_X(0)
=\frac34-\frac14=\frac12.
\]

Đây chính là xác suất có đúng một mặt ngửa.

## 8. Phân phối của biến ngẫu nhiên phụ thuộc vào phép ánh xạ

Trên cùng một không gian mẫu, ta có thể định nghĩa nhiều biến ngẫu nhiên khác nhau. Mỗi biến quan tâm một đặc trưng khác nhau của cùng kết quả phép thử.

Ví dụ, với hai lần tung đồng xu:

- \(X\): số mặt ngửa.
- \(Y\): số mặt sấp.
- \(Z\): biến chỉ báo cho sự kiện hai lần tung cho cùng mặt.

Ta có:

| Kết quả | \(X\): số mặt ngửa | \(Y\): số mặt sấp | \(Z\): cùng mặt |
|---|---:|---:|---:|
| HH | 2 | 0 | 1 |
| HT | 1 | 1 | 0 |
| TH | 1 | 1 | 0 |
| TT | 0 | 2 | 1 |

Các biến có liên hệ:

\[
X+Y=2.
\]

Nhưng chúng mô tả các đại lượng khác nhau. Xác định đúng hàm ánh xạ là bước đầu tiên trước khi tính phân phối hoặc xác suất.

## 9. Biến ngẫu nhiên trong mô hình tính toán

Trong khoa học máy tính, phép thử ngẫu nhiên có thể là lựa chọn đầu vào, sinh số ngẫu nhiên, lấy mẫu dữ liệu hoặc quan sát một hệ thống có hành vi không chắc chắn. Biến ngẫu nhiên chuyển kết quả phức tạp thành đại lượng có thể phân tích.

Ví dụ, một thuật toán chọn ngẫu nhiên một phần tử làm pivot. Gọi \(\Omega\) là tập các lựa chọn pivot có thể xảy ra, và định nghĩa \(X(\omega)\) là số phép so sánh cần thực hiện khi chọn pivot \(\omega\). Khi đó X là biến ngẫu nhiên biểu diễn chi phí của bước phân hoạch.

Tương tự:

- Số lần thử cho đến khi một yêu cầu thành công.
- Thời gian phản hồi của một truy vấn.
- Số nút được thăm trong một thuật toán tìm kiếm.
- Số lỗi trong một tập dữ liệu được lấy mẫu.

Khi đã có biến ngẫu nhiên, ta có thể nghiên cứu phân phối của chi phí hoặc kết quả thay vì chỉ xét một lần chạy cụ thể. Các khái niệm kỳ vọng, phương sai và phân phối chung sẽ giúp phân tích sâu hơn ở các chủ đề tiếp theo.

## 10. Biểu diễn một biến ngẫu nhiên bằng chương trình

Với không gian mẫu hữu hạn, ta có thể biểu diễn biến ngẫu nhiên như một hàm từ từng kết quả sang giá trị số. Ví dụ sau minh họa phép tung hai đồng xu với các kết quả đồng khả năng:

~~~python
from collections import Counter

sample_space = ["HH", "HT", "TH", "TT"]

def number_of_heads(outcome):
    return outcome.count("H")

values = {
    outcome: number_of_heads(outcome)
    for outcome in sample_space
}

counts = Counter(values.values())
distribution = {
    value: count / len(sample_space)
    for value, count in counts.items()
}

print(values)
print(distribution)
~~~

Kết quả phân phối là:

~~~text
{0: 0.25, 1: 0.5, 2: 0.25}
~~~

Đoạn mã dùng tần suất trên không gian mẫu hữu hạn đồng khả năng. Nếu các kết quả không đồng khả năng, không thể chia số trường hợp cho tổng số trường hợp; cần cộng xác suất của các kết quả được ánh xạ thành cùng giá trị:

\[
P(X=x)=\sum_{\omega:X(\omega)=x}P(\{\omega\}).
\]

Với không gian mẫu vô hạn hoặc biến liên tục, thường cần mô tả phân phối bằng công thức xác suất, PMF, mật độ hoặc CDF thay vì liệt kê mọi kết quả.

## 11. Quy trình xây dựng biến ngẫu nhiên

Khi mô hình hóa một đại lượng ngẫu nhiên, hãy thực hiện:

1. Xác định phép thử và không gian mẫu \(\Omega\).
2. Nêu rõ đại lượng cần quan sát hoặc đếm.
3. Định nghĩa hàm \(X:\Omega\to\mathbb{R}\) và giải thích \(X(\omega)\) cho một kết quả cụ thể.
4. Xác định tập giá trị có thể nhận của X.
5. Tìm các kết quả được ánh xạ vào từng giá trị hoặc từng khoảng giá trị.
6. Dùng xác suất của các kết quả để xây dựng phân phối của X.
7. Kiểm tra tổng xác suất bằng 1 và các xác suất đều không âm.

Một mô hình tốt phải nói rõ đơn vị và ý nghĩa của giá trị. Chẳng hạn, “thời gian phản hồi tính bằng mili giây” là một biến ngẫu nhiên khác với “số yêu cầu hoàn tất trong một giây”, dù cả hai cùng được quan sát từ một hệ thống.

## 12. Lỗi thường gặp

- **Nhầm biến ngẫu nhiên với kết quả phép thử:** \(\omega\) là kết quả; \(X(\omega)\) là giá trị số do hàm gán.
- **Cho rằng biến ngẫu nhiên luôn nhận giá trị ngẫu nhiên sau khi phép thử đã xong:** khi kết quả cụ thể đã biết, giá trị của hàm được xác định.
- **Giả sử mỗi kết quả tạo ra một giá trị khác nhau:** nhiều kết quả khác nhau có thể được ánh xạ vào cùng một giá trị.
- **Nhầm tập giá trị với không gian mẫu:** tập giá trị của X là ảnh của \(\Omega\) qua X và thường nhỏ hơn hoặc có kiểu phần tử khác.
- **Tính \(P(X=x)\) bằng cách đếm sai số kết quả:** phải gom tất cả kết quả \(\omega\) thỏa \(X(\omega)=x\), rồi cộng xác suất của chúng.
- **Coi biến liên tục có xác suất dương tại một điểm:** với biến có mật độ, xác suất tại một điểm bằng 0; xác suất được tính trên khoảng.
- **Nhầm PMF với CDF:** PMF cho xác suất tại từng giá trị rời rạc; CDF cho xác suất tích lũy \(P(X\leq x)\).
- **Không nêu đơn vị:** đại lượng thời gian, dung lượng hoặc chi phí cần có đơn vị rõ ràng để diễn giải đúng.

## 13. Bài tập tự kiểm tra

**Bài 1.** Tung một đồng xu ba lần. Định nghĩa X là số mặt ngửa. X có thể nhận những giá trị nào?

**Đáp án:** \(X\in\{0,1,2,3\}\).

**Bài 2.** Tung hai đồng xu cân đối. Tính xác suất \(X=1\), với X là số mặt ngửa.

**Đáp án:** Hai kết quả HT và TH cho đúng một mặt ngửa:

\[
P(X=1)=\frac{2}{4}=\frac12.
\]

**Bài 3.** Gieo một xúc xắc cân đối và đặt X bằng 1 nếu kết quả là số chẵn, bằng 0 nếu kết quả là số lẻ. Hãy tìm phân phối của X.

**Đáp án:**

\[
P(X=1)=\frac{3}{6}=\frac12,\qquad
P(X=0)=\frac{3}{6}=\frac12.
\]

**Bài 4.** Với X là số mặt ngửa khi tung hai đồng xu cân đối, tính \(P(X\leq1)\).

**Đáp án:**

\[
P(X\leq1)=P(X=0)+P(X=1)
=\frac14+\frac12=\frac34.
\]

**Bài 5.** Một phép thử có ba kết quả \(\omega_1,\omega_2,\omega_3\) với xác suất lần lượt là \(0.2,0.5,0.3\). Biến ngẫu nhiên X được định nghĩa bởi \(X(\omega_1)=1\), \(X(\omega_2)=1\), \(X(\omega_3)=2\). Tìm phân phối của X.

**Đáp án:** Hai kết quả đầu cùng được ánh xạ thành 1, nên:

\[
P(X=1)=0.2+0.5=0.7,\qquad
P(X=2)=0.3.
\]

**Bài 6.** Nếu \(F_X(2)=0.8\), điều đó có nghĩa gì?

**Đáp án:** Xác suất biến ngẫu nhiên X nhận giá trị không vượt quá 2 là 0.8, tức \(P(X\leq2)=0.8\).

Biến ngẫu nhiên là hàm kết nối kết quả của phép thử với đại lượng số cần nghiên cứu. Khi xác định được hàm ánh xạ và phân phối của nó, ta có nền tảng để mô tả, so sánh và phân tích các hiện tượng ngẫu nhiên trong toán học cũng như khoa học máy tính.
