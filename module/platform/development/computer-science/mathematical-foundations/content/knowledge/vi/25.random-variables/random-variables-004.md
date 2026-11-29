# Hàm phân phối tích lũy và các tính chất

Nếu \(X\) là thời gian xử lý một yêu cầu, ta thường muốn biết xác suất yêu cầu hoàn thành trong một ngưỡng: \(P(X\le t)\). Thay vì trả lời riêng từng câu hỏi, **hàm phân phối tích lũy** gom toàn bộ các xác suất ngưỡng vào một hàm duy nhất.

Hàm này dùng được cho biến rời rạc, biến có mật độ và cả phân bố kết hợp nhiều kiểu. Nó cũng làm rõ vì sao dấu \(<\) và \(\le\) có thể cho kết quả khác nhau tại một điểm có xác suất dương.

Trong chương **Biến ngẫu nhiên**, bài học này xây dựng định nghĩa, chứng minh các tính chất nền tảng và dùng chúng để tính xác suất khoảng, xác suất đuôi và phân vị. Các ví dụ gắn với số sự cố, thời gian chờ và dữ liệu quan sát trong hệ thống máy tính.

## 1. Định nghĩa: xác suất ở bên trái một ngưỡng

Với biến ngẫu nhiên thực \(X\), **hàm phân phối tích lũy**, viết tắt CDF, là:

\[
\boxed{F_X(t)=P(X\le t),\qquad t\in\mathbb R.}
\]

Nếu không gây nhầm lẫn, ta viết \(F(t)\) thay cho \(F_X(t)\).

- Đầu vào \(t\) là một ngưỡng số.
- Đầu ra \(F_X(t)\) là xác suất \(X\) không vượt ngưỡng đó.
- Hàm được xác định trên toàn bộ \(\mathbb R\), kể cả những ngưỡng mà \(X\) không bao giờ nhận đúng bằng.

Ví dụ, nếu số yêu cầu lỗi \(X\) chỉ nhận giá trị nguyên, \(F_X(2{,}5)\) vẫn có nghĩa:

\[
F_X(2{,}5)=P(X\le2).
\]

CDF là một hàm xác định được suy ra từ phân bố của \(X\). Nó không phải một kết quả ngẫu nhiên mới trong mô hình đang xét.

## 2. Ví dụ rời rạc: tích lũy từng khối xác suất

Giả sử \(X\) là số tác vụ phải thử lại trong một mô hình có phân bố:

| Giá trị \(x\) | 0 | 1 | 3 |
|---|---:|---:|---:|
| \(P(X=x)\) | \(0{,}2\) | \(0{,}5\) | \(0{,}3\) |

Các giá trị khác có xác suất bằng 0. Khi tăng ngưỡng \(t\), ta cộng dần các khối xác suất nằm tại hoặc bên trái ngưỡng:

\[
F_X(t)=
\begin{cases}
0,&t<0,\\
0{,}2,&0\le t<1,\\
0{,}7,&1\le t<3,\\
1,&t\ge3.
\end{cases}
\]

Một số giá trị cụ thể:

| Ngưỡng \(t\) | Những giá trị được tính vào \(X\le t\) | \(F_X(t)\) |
|---:|---|---:|
| \(-1\) | Không có | 0 |
| 0 | 0 | \(0{,}2\) |
| \(0{,}5\) | 0 | \(0{,}2\) |
| 1 | 0, 1 | \(0{,}7\) |
| 2 | 0, 1 | \(0{,}7\) |
| 3 | 0, 1, 3 | 1 |

Lưu ý:

\[
F_X(2)=0{,}7,
\qquad
P(X=2)=0.
\]

CDF tích lũy mọi giá trị không vượt 2; nó không chỉ đo xác suất tại điểm 2.

Tại mỗi giá trị có khối xác suất dương, CDF nhảy lên đúng bằng khối đó. Tại điểm nhảy, giá trị của hàm đã bao gồm khối xác suất ở điểm đó vì định nghĩa dùng dấu \(\le\).

## 3. Các tính chất nền tảng

Mọi CDF của một biến ngẫu nhiên thực đều có các tính chất sau.

### 3.1. Giá trị nằm trong \([0,1]\)

Vì \(F_X(t)\) là một xác suất:

\[
0\le F_X(t)\le1.
\]

Một hàm vượt quá 1 hoặc nhận giá trị âm không thể là CDF.

### 3.2. Không giảm

Nếu \(a<b\), thì:

\[
\{X\le a\}\subseteq\{X\le b\}.
\]

Do tính đơn điệu của xác suất:

\[
\boxed{a<b\implies F_X(a)\le F_X(b).}
\]

Khi tăng ngưỡng, ta chỉ có thể bổ sung các kết quả, không thể bỏ bớt kết quả đã tính vào.

“Không giảm” cho phép có đoạn nằm ngang. Nó không có nghĩa là hàm luôn tăng nghiêm ngặt.

### 3.3. Hai giới hạn ở vô cực

Với biến ngẫu nhiên nhận giá trị thực hữu hạn:

\[
\boxed{\lim_{t\to-\infty}F_X(t)=0,}
\]

\[
\boxed{\lim_{t\to+\infty}F_X(t)=1.}
\]

Ngưỡng đi rất xa về bên trái loại dần mọi giá trị. Ngưỡng đi rất xa về bên phải bao gồm dần toàn bộ khối xác suất.

CDF không nhất thiết đạt đúng 1 tại một ngưỡng hữu hạn. Một phân bố có thể có đuôi kéo dài không giới hạn, khiến \(F_X(t)<1\) với mọi \(t\) hữu hạn nhưng vẫn tiến tới 1.

Tương tự, không bắt buộc tồn tại một ngưỡng hữu hạn mà từ đó về trái CDF luôn bằng 0.

### 3.4. Liên tục bên phải

Với mọi \(t\in\mathbb R\):

\[
\boxed{\lim_{h\downarrow0}F_X(t+h)=F_X(t).}
\]

Đây là tính **liên tục bên phải**. Nó không đòi hỏi hàm liên tục từ cả hai phía.

Để thấy lý do, lấy một dãy \(t_n>t\) giảm dần về \(t\). Các biến cố:

\[
\{X\le t_n\}
\]

giảm dần và giao của chúng bằng \(\{X\le t\}\). Tính liên tục của xác suất theo dãy biến cố giảm cho:

\[
\lim_nP(X\le t_n)=P(X\le t).
\]

Trong ví dụ rời rạc, \(F_X(1)=0{,}7\), bằng giới hạn khi ngưỡng tiến về 1 từ bên phải. Giới hạn bên trái lại là \(0{,}2\). Bước nhảy đó không vi phạm tính liên tục bên phải.

## 4. Giới hạn bên trái và xác suất tại một điểm

Vì CDF không giảm, giới hạn bên trái tồn tại tại mọi điểm. Ký hiệu:

\[
F_X(t^-)=\lim_{u\uparrow t}F_X(u).
\]

Các ngưỡng trong giới hạn luôn nhỏ hơn \(t\). Ta có:

\[
\boxed{F_X(t^-)=P(X<t).}
\]

Mặt khác:

\[
\{X\le t\}=\{X<t\}\mathbin{\dot\cup}\{X=t\}.
\]

Vì vậy:

\[
\boxed{P(X=t)=F_X(t)-F_X(t^-).}
\]

Độ lớn bước nhảy tại \(t\) chính là xác suất đặt tại điểm \(t\).

### 4.1. Áp dụng vào ví dụ

Tại \(t=1\):

\[
F_X(1^-)=0{,}2,
\qquad
F_X(1)=0{,}7,
\]

nên:

\[
P(X=1)=0{,}7-0{,}2=0{,}5.
\]

Tại \(t=2\), hàm không nhảy:

\[
F_X(2^-)=F_X(2)=0{,}7,
\]

nên \(P(X=2)=0\).

### 4.2. Liên tục tại điểm tương đương không có khối xác suất ở điểm

Do CDF luôn liên tục bên phải, nó liên tục tại \(t\) khi và chỉ khi không có bước nhảy từ bên trái:

\[
F_X\text{ liên tục tại }t
\iff P(X=t)=0.
\]

Một CDF có thể vừa có các đoạn liên tục vừa có các bước nhảy. Không cần ép mọi phân bố vào duy nhất kiểu rời rạc hoặc kiểu có mật độ.

## 5. Tính xác suất khoảng: dấu ở biên rất quan trọng

Với \(a<b\), ta có các công thức:

| Biến cố | Xác suất theo CDF |
|---|---|
| \(a<X\le b\) | \(F_X(b)-F_X(a)\) |
| \(a\le X\le b\) | \(F_X(b)-F_X(a^-)\) |
| \(a<X<b\) | \(F_X(b^-)-F_X(a)\) |
| \(a\le X<b\) | \(F_X(b^-)-F_X(a^-)\) |

Ví dụ, để tính \(P(a<X\le b)\), ta bắt đầu từ mọi giá trị không vượt \(b\), rồi bỏ mọi giá trị không vượt \(a\). Việc trừ \(F_X(a)\) loại luôn khối xác suất tại \(a\), đúng với dấu \(<\) ở biên trái.

Nếu muốn giữ giá trị \(a\), chỉ được trừ xác suất \(X<a\), tức \(F_X(a^-)\).

### 5.1. Ví dụ phân biệt bốn loại khoảng

Dùng phân bố \(X\in\{0,1,3\}\) ở trên:

\[
P(1<X\le3)=1-0{,}7=0{,}3,
\]

\[
P(1\le X\le3)=1-0{,}2=0{,}8,
\]

\[
P(1<X<3)=0{,}7-0{,}7=0,
\]

\[
P(1\le X<3)=0{,}7-0{,}2=0{,}5.
\]

Các giá trị khác nhau hoàn toàn do có khối xác suất tại hai biên 1 và 3.

### 5.2. Khi nào có thể bỏ qua dấu bằng?

Nếu \(P(X=a)=P(X=b)=0\), bốn xác suất khoảng trên bằng nhau.

Điều này thường xảy ra với các phân bố có mật độ, nhưng không nên mặc định cho mọi biến ngẫu nhiên. Với số lần thử, số lỗi hoặc dữ liệu đã làm tròn, các điểm có thể mang xác suất dương.

## 6. Xác suất đuôi và biến nguyên

Từ phép lấy biến cố bù:

\[
\boxed{P(X>t)=1-F_X(t),}
\]

\[
\boxed{P(X\ge t)=1-F_X(t^-).}
\]

Trong ví dụ:

\[
P(X>1)=1-0{,}7=0{,}3,
\]

nhưng:

\[
P(X\ge1)=1-0{,}2=0{,}8.
\]

Nếu \(X\) chỉ nhận giá trị nguyên và \(k\in\mathbb Z\), không có giá trị nào nằm giữa \(k-1\) và \(k\), nên:

\[
P(X\ge k)=1-F_X(k-1),
\]

\[
P(X=k)=F_X(k)-F_X(k-1).
\]

Các công thức này đặc biệt tiện khi phân tích ngưỡng số lỗi hoặc số vòng lặp.

## 7. Ví dụ có mật độ: thời gian đều trên một khoảng

Giả sử thời gian chờ \(T\) có phân bố đều trên \([0,4]\), với đơn vị giây. Khi đó:

\[
F_T(t)=
\begin{cases}
0,&t<0,\\
\dfrac t4,&0\le t\le4,\\
1,&t>4.
\end{cases}
\]

Hàm tăng liên tục từ 0 lên 1. Không có bước nhảy nên với mọi \(t\):

\[
P(T=t)=0.
\]

Điều này không có nghĩa là thời gian chờ không nhận giá trị nào. Nó có nghĩa mỗi điểm riêng lẻ mang xác suất 0; xác suất dương được gán cho các khoảng.

Ví dụ:

\[
P(1<T\le3)=F_T(3)-F_T(1)
=\frac34-\frac14=\frac12.
\]

Vì các biên có xác suất 0, thay \(<\) bằng \(\le\) ở 1 hoặc 3 không làm đổi kết quả.

### Liên hệ với mật độ

Nếu \(X\) có mật độ \(f_X\), thì:

\[
F_X(t)=\int_{-\infty}^{t}f_X(u)\,du.
\]

Tại những điểm đạo hàm phù hợp, có thể lấy \(F_X'(t)=f_X(t)\). Trong ví dụ đều, mật độ bằng \(1/4\) bên trong khoảng \((0,4)\).

CDF và mật độ là hai hàm khác nhau. CDF luôn nằm trong \([0,1]\); mật độ không phải xác suất tại một điểm và có thể lớn hơn 1.

Trong lý thuyết tổng quát, CDF liên tục chưa tự bảo đảm tồn tại một mật độ thông thường. Công thức tích phân trên áp dụng khi đã biết phân bố có mật độ.

## 8. Ví dụ hỗn hợp: có kết quả tức thì và thời gian chờ liên tục

Một mô hình phản hồi có:

- Xác suất \(0{,}3\) trả kết quả ngay từ bộ nhớ đệm, thời gian \(T=0\).
- Xác suất \(0{,}7\) phải chờ; trong nhánh này thời gian phân bố đều trên \([0,10]\) mili giây.

Khi đó:

\[
F_T(t)=
\begin{cases}
0,&t<0,\\
0{,}3+0{,}07t,&0\le t<10,\\
1,&t\ge10.
\end{cases}
\]

Tại 0:

\[
F_T(0^-)=0,
\qquad
F_T(0)=0{,}3,
\]

nên \(P(T=0)=0{,}3\).

Trên \((0,10)\), hàm tăng liên tục với độ dốc \(0{,}07\). Phần liên tục chỉ chứa tổng khối xác suất \(0{,}7\), không phải toàn bộ xác suất.

Ví dụ:

\[
P(T\le5)=0{,}3+0{,}07\cdot5=0{,}65,
\]

trong khi:

\[
P(0<T\le5)=F_T(5)-F_T(0)=0{,}35.
\]

Nếu chỉ lấy đạo hàm CDF rồi tích phân phần độ dốc, ta sẽ bỏ mất bước nhảy 0,3 tại 0. CDF xử lý đồng thời cả hai phần mà không cần đổi định nghĩa.

## 9. Điều kiện nhận biết một CDF hợp lệ

Một hàm \(F:\mathbb R\to[0,1]\) là CDF của một phân bố xác suất trên \(\mathbb R\) khi nó:

1. Không giảm.
2. Liên tục bên phải.
3. Có giới hạn 0 khi ngưỡng tiến tới \(-\infty\).
4. Có giới hạn 1 khi ngưỡng tiến tới \(+\infty\).

Các điều kiện vừa cần, vừa đủ. Khi kiểm tra một công thức từng đoạn, cần chú ý các điểm nối.

### Ví dụ sai vì giảm

Một hàm nhận giá trị 0,6 ngay trước một ngưỡng nhưng 0,4 ngay sau ngưỡng đó không thể là CDF. Tăng ngưỡng không thể làm mất xác suất đã tích lũy.

### Ví dụ sai vì không liên tục bên phải

Xét:

\[
F(t)=
\begin{cases}
0,&t\le0,\\
1,&t>0.
\end{cases}
\]

Hàm không giảm và có hai giới hạn vô cực đúng, nhưng:

\[
F(0)=0\ne\lim_{h\downarrow0}F(h)=1.
\]

Nó không là CDF theo định nghĩa \(P(X\le t)\). Với biến hằng \(X=0\), CDF đúng phải nhận giá trị 1 ngay tại \(t=0\).

## 10. Phân vị: tìm ngưỡng từ xác suất mục tiêu

CDF trả lời: với ngưỡng \(t\), xác suất tích lũy là bao nhiêu?

**Phân vị** đi theo hướng ngược: với mức xác suất \(p\in(0,1)\), cần ngưỡng nào để tích lũy ít nhất \(p\)? Một định nghĩa phổ biến là:

\[
\boxed{Q_X(p)=\inf\{t\in\mathbb R:F_X(t)\ge p\}.}
\]

Đây là nghịch đảo tổng quát, không đòi hỏi CDF tăng nghiêm ngặt hoặc có nghịch đảo thông thường.

### 10.1. Ví dụ rời rạc

Với phân bố \(0,1,3\):

\[
Q_X(0{,}5)=1,
\qquad
Q_X(0{,}9)=3.
\]

Tại phân vị 50%, CDF bằng 0,7 chứ không phải đúng 0,5. Một bước nhảy có thể vượt qua xác suất mục tiêu, nên không phải lúc nào cũng giải được phương trình \(F_X(t)=p\).

### 10.2. Ví dụ liên tục

Nếu \(T\) đều trên \([0,4]\), thì:

\[
Q_T(p)=4p.
\]

Phân vị 90% là \(3{,}6\) giây, vì \(F_T(3{,}6)=0{,}9\).

### 10.3. Liên hệ sinh mẫu

Nếu \(U\) đều trên \((0,1)\), biến:

\[
X=Q_X(U)
\]

có CDF đã cho. Lý do là sự kiện \(Q_X(U)\le t\) tương ứng với \(U\le F_X(t)\), nên có xác suất \(F_X(t)\).

Đây là nền tảng của phương pháp sinh mẫu bằng nghịch đảo, và cũng cho thấy một CDF hợp lệ mô tả được một phân bố đầy đủ.

## 11. Hàm phân phối thực nghiệm từ dữ liệu

Với \(n\ge1\) quan sát \(x_1,\ldots,x_n\), hàm phân phối thực nghiệm là:

\[
\boxed{\widehat F_n(t)=\frac1n\sum_{i=1}^{n}\mathbf1_{\{x_i\le t\}}.}
\]

Nó đếm tỷ lệ quan sát không vượt ngưỡng. Với dữ liệu:

\[
0,0,1,3,3,
\]

có:

\[
\widehat F_n(0)=\frac25,
\qquad
\widehat F_n(1)=\frac35,
\qquad
\widehat F_n(2)=\frac35,
\qquad
\widehat F_n(3)=1.
\]

Hàm thực nghiệm là CDF của mô hình chọn đều một quan sát trong tập dữ liệu. Nó có bước nhảy bằng số lần lặp của giá trị chia cho \(n\).

### 11.1. Phân bố dữ liệu và phân bố của hệ thống

CDF thực nghiệm mô tả chính xác tập dữ liệu đã có. Nếu dữ liệu là mẫu từ một hệ thống lớn hơn, nó còn được dùng để ước lượng CDF của hệ thống, nhưng hai hàm không tự động bằng nhau.

Mức độ đại diện phụ thuộc cách lấy mẫu, số quan sát và sự thay đổi của hệ thống. Không thấy giá trị lớn trong dữ liệu chưa chứng minh xác suất đuôi của hệ thống bằng 0.

### 11.2. Tính nhanh khi đã sắp thứ tự

Nếu dữ liệu tăng dần, số phần tử \(\le t\) có thể tìm bằng tìm kiếm nhị phân:

```text
function empiricalCdf(sortedValues, t):
    n = length(sortedValues)
    if n == 0:
        return UNDEFINED

    left = 0
    right = n

    while left < right:
        mid = floor((left + right) / 2)
        if sortedValues[mid] <= t:
            left = mid + 1
        else:
            right = mid

    return left / n  // chia theo số thực
```

Khi vòng lặp kết thúc, `left` là số giá trị không vượt \(t\). Một truy vấn tốn \(O(\log n)\) sau khi dữ liệu đã sắp thứ tự; bước sắp xếp thông thường tốn \(O(n\log n)\).

Dấu `<=` trong giả mã thể hiện đúng tính bao gồm biên của CDF. Dùng `<` sẽ tính tỷ lệ quan sát nhỏ hơn ngưỡng, tức giới hạn bên trái của CDF thực nghiệm.

Phần mềm có thể dùng những quy tắc nội suy phân vị khác nhau. Khi so sánh số liệu, cần biết phân vị được định nghĩa theo quy tắc nào, thay vì chỉ nhìn tên “p90” hoặc “trung vị”.

## 12. CDF xác định phân bố, không xác định quan hệ giữa các biến

Nếu hai biến \(X,Y\) có:

\[
F_X(t)=F_Y(t)\quad\text{với mọi }t\in\mathbb R,
\]

thì chúng có cùng phân bố. CDF cho đủ thông tin để tính xác suất các khoảng và từ đó xác định phân bố xác suất trên đường số.

Nhưng điều đó không có nghĩa \(X\) và \(Y\) luôn nhận cùng giá trị hoặc độc lập.

Ví dụ, hai bit độc lập cân bằng có cùng CDF. Một bit và bản sao của chính nó cũng có cùng CDF. Quan hệ giữa hai biến trong hai trường hợp rất khác nhau. Muốn nghiên cứu sự phụ thuộc, cần phân bố chung hoặc thông tin tương đương.

## 13. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Đồng nhất \(F_X(t)\) với \(P(X=t)\) | CDF là \(P(X\le t)\); xác suất điểm bằng độ lớn bước nhảy. |
| Cho rằng CDF phải liên tục mọi nơi | CDF luôn liên tục bên phải nhưng có thể nhảy từ bên trái. |
| Dùng \(F(b)-F(a)\) cho mọi loại khoảng | Công thức này dành cho \(a<X\le b\); các dấu biên khác cần giới hạn trái tương ứng. |
| Viết \(P(X\ge t)=1-F(t)\) | Vế phải là \(P(X>t)\). Với \(\ge\), cần \(F(t^-)\). |
| Cho rằng hàm không giảm là đủ để làm CDF | Còn cần liên tục bên phải và hai giới hạn vô cực đúng. |
| Lấy đạo hàm rồi bỏ mọi bước nhảy | Đạo hàm thông thường không ghi lại khối xác suất tại điểm nhảy. |
| Bắt buộc phân vị phải thỏa \(F(t)=p\) | Với bước nhảy, CDF có thể vượt qua \(p\); dùng nghịch đảo tổng quát. |
| Xem CDF thực nghiệm là chính xác cho mọi yêu cầu tương lai | Nó mô tả tập dữ liệu; suy ra phân bố hệ thống cần giả thiết lấy mẫu. |

## 14. Bài tập tự kiểm tra

### Bài 1: Xây CDF

Cho \(P(X=-1)=0{,}25\), \(P(X=2)=0{,}5\), \(P(X=4)=0{,}25\). Viết CDF theo từng khoảng.

**Gợi ý đối chiếu:** CDF bằng 0 khi \(t<-1\), bằng 0,25 khi \(-1\le t<2\), bằng 0,75 khi \(2\le t<4\), và bằng 1 khi \(t\ge4\).

### Bài 2: Đọc bước nhảy

Một CDF có \(F(3^-)=0{,}6\), \(F(3)=0{,}85\). Tính \(P(X=3)\), \(P(X>3)\), \(P(X\ge3)\).

**Gợi ý đối chiếu:** Các giá trị lần lượt là 0,25; 0,15; 0,4.

### Bài 3: Biên khoảng

Với phân bố ở Bài 1, tính \(P(-1<X\le2)\) và \(P(-1\le X<2)\).

**Gợi ý đối chiếu:** Biến cố đầu chỉ chứa giá trị 2 nên xác suất 0,5. Biến cố sau chỉ chứa giá trị -1 nên xác suất 0,25.

### Bài 4: Kiểm tra hàm ứng viên

Một hàm không giảm, liên tục bên phải, có giới hạn bên trái vô cực bằng 0 nhưng giới hạn bên phải vô cực bằng 0,8. Nó có là CDF của một biến ngẫu nhiên thực hữu hạn không?

**Gợi ý đối chiếu:** Không. Tổng khối xác suất của một phân bố trên \(\mathbb R\) phải bằng 1.

### Bài 5: CDF thực nghiệm

Dữ liệu gồm \(1,2,2,4\). Tính \(\widehat F(2)\), \(\widehat F(2^-)\) và xác suất tại 2 trong phân bố thực nghiệm.

**Gợi ý đối chiếu:** Các giá trị lần lượt là \(3/4\), \(1/4\), \(1/2\). Hai lần xuất hiện của giá trị 2 tạo bước nhảy \(2/4\).

### Bài 6: Phân vị qua bước nhảy

Với CDF ở ví dụ \(X\in\{0,1,3\}\), xác định \(Q(0{,}6)\) và \(Q(0{,}8)\) theo định nghĩa nghịch đảo tổng quát.

**Gợi ý đối chiếu:** \(Q(0{,}6)=1\), \(Q(0{,}8)=3\). Không cần tồn tại ngưỡng có CDF đúng bằng 0,6 hoặc 0,8.

## 15. Những điều cần nắm vững

CDF là \(F_X(t)=P(X\le t)\). Nó không giảm, liên tục bên phải và tiến từ 0 đến 1 khi ngưỡng đi từ \(-\infty\) tới \(+\infty\). Bước nhảy tại một điểm bằng xác suất nhận đúng giá trị đó.

Các xác suất khoảng và đuôi được tính bằng hiệu CDF, nhưng cần giữ chính xác dấu ở biên. Giới hạn bên trái tương ứng với dấu \(<\), còn giá trị CDF tại điểm tương ứng với dấu \(\le\).

Một CDF dùng chung được cho phân bố rời rạc, có mật độ và hỗn hợp. Phân vị đọc ngược từ xác suất sang ngưỡng, còn CDF thực nghiệm tích lũy dữ liệu quan sát. Những công cụ này giúp mô tả và so sánh phân bố đầy đủ hơn việc chỉ nhìn một giá trị trung bình hoặc một ngưỡng đơn lẻ.