# Công thức nhân và chuỗi điều kiện

Trong nhiều tình huống, một kết quả chỉ xảy ra khi nhiều sự kiện cùng xảy ra: một linh kiện phải hoạt động, tín hiệu phải truyền thành công qua từng chặng, hoặc một chuỗi thao tác phải vượt qua tất cả bước kiểm tra. Để tính xác suất của sự kiện kết hợp, ta cần biết xác suất của một sự kiện và xác suất của sự kiện tiếp theo trong điều kiện các sự kiện trước đã xảy ra.

**Công thức nhân** liên hệ xác suất giao của hai sự kiện với xác suất có điều kiện. Mở rộng công thức này cho nhiều sự kiện tạo thành **quy tắc chuỗi** (chain rule), một công cụ nền tảng trong xác suất, thống kê, mô hình chuỗi và học máy.

Điều quan trọng là phân biệt xác suất có điều kiện với xác suất độc lập. Ta luôn có thể phân tích một giao thành các xác suất có điều kiện khi các điều kiện cần thiết được xác định; chỉ trong trường hợp độc lập mới được thay xác suất có điều kiện bằng xác suất biên tương ứng.

## 1. Giao của các sự kiện

### 1.1. Sự kiện đồng thời

Cho hai sự kiện \(A\) và \(B\). Sự kiện:

\[
A\cap B
\]

là sự kiện cả \(A\) và \(B\) cùng xảy ra.

Ví dụ, khi rút một lá bài:

- \(A\): lá bài có màu đỏ.
- \(B\): lá bài là quân Át.
- \(A\cap B\): lá bài vừa đỏ vừa là quân Át.

Với ba sự kiện:

\[
A\cap B\cap C
\]

là sự kiện cả ba cùng xảy ra. Tổng quát, giao của \(n\) sự kiện biểu diễn việc mọi điều kiện trong chuỗi đều được thỏa mãn.

### 1.2. Giao khác hợp

Hai phép toán sự kiện thường bị nhầm:

- \(A\cap B\): A và B cùng xảy ra.
- \(A\cup B\): ít nhất một trong A hoặc B xảy ra.

Công thức nhân dùng giao. Công thức cộng xác suất dùng hợp và phải xử lý phần giao để tránh đếm hai lần:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B).
\]

### 1.3. Xác suất của chuỗi thành công

Nếu một quy trình chỉ thành công khi tất cả bước đều thành công, sự kiện thành công toàn bộ là giao của các sự kiện thành công từng bước.

Ví dụ, gói dữ liệu phải đi qua ba liên kết \(A_1,A_2,A_3\). Nếu không có cơ chế gửi lại hoặc định tuyến thay thế, gói đến đích khi:

\[
A_1\cap A_2\cap A_3
\]

xảy ra. Ta cần tính xác suất của giao này, không phải xác suất của hợp.

## 2. Xác suất có điều kiện

### 2.1. Định nghĩa

Với hai sự kiện \(A,B\) và \(P(B)>0\), xác suất của A khi biết B đã xảy ra được định nghĩa:

\[
\boxed{
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
}
\]

Điều kiện B giới hạn không gian đang xét vào những kết quả thuộc B. Trong không gian mới đó, ta đo tỷ lệ kết quả đồng thời thuộc A.

### 2.2. Ví dụ bằng xúc xắc

Gieo một xúc xắc cân đối. Gọi:

- \(A\): kết quả là số chẵn, \(A=\{2,4,6\}\).
- \(B\): kết quả lớn hơn 3, \(B=\{4,5,6\}\).

Khi biết B xảy ra, không gian còn lại là \(\{4,5,6\}\). Trong đó A xảy ra tại \(\{4,6\}\). Do đó:

\[
P(A\mid B)=\frac{2}{3}.
\]

Tính theo định nghĩa:

\[
P(A\cap B)=P(\{4,6\})=\frac{2}{6},
\qquad
P(B)=\frac{3}{6},
\]

\[
P(A\mid B)=\frac{2/6}{3/6}=\frac23.
\]

### 2.3. Vai trò của điều kiện

Nói \(P(A\mid B)\) là xác suất của A sau khi đã biết B không có nghĩa B gây ra A. Điều kiện chỉ mô tả thông tin đang được biết.

Thông tin B có thể:

- Làm xác suất A tăng.
- Làm xác suất A giảm.
- Không làm xác suất A thay đổi.

Trường hợp cuối xảy ra khi A và B độc lập.

### 2.4. Khi xác suất điều kiện bằng 0

Nếu \(P(B)=0\), biểu thức:

\[
\frac{P(A\cap B)}{P(B)}
\]

không xác định. Theo định nghĩa cơ bản, \(P(A\mid B)\) không được xác định khi điều kiện B có xác suất 0.

Vì vậy, các công thức nhân viết qua \(P(A\mid B)\) cần giả thiết \(P(B)>0\). Trong bài toán rời rạc hữu hạn, điều này thường có nghĩa B chứa ít nhất một kết quả có xác suất dương.

## 3. Công thức nhân cho hai sự kiện

### 3.1. Suy ra từ định nghĩa

Từ:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
\]

với \(P(B)>0\), nhân hai vế với \(P(B)\):

\[
\boxed{
P(A\cap B)=P(B)P(A\mid B).
}
\]

Đây là công thức nhân. Đổi vai trò hai sự kiện, nếu \(P(A)>0\), ta cũng có:

\[
\boxed{
P(A\cap B)=P(A)P(B\mid A).
}
\]

Hai cách viết là tương đương vì giao \(A\cap B\) không phụ thuộc thứ tự.

### 3.2. Cách diễn giải

Để cả A và B cùng xảy ra, ta có thể:

1. Tính xác suất B xảy ra.
2. Trong những trường hợp B đã xảy ra, tính tỷ lệ mà A cũng xảy ra.
3. Nhân hai đại lượng đó.

Thứ tự có thể đảo lại: xét A trước rồi xét B trong điều kiện A.

### 3.3. Ví dụ: rút hai viên bi không hoàn lại

Một hộp có 3 bi đỏ và 2 bi xanh. Rút ngẫu nhiên hai viên liên tiếp, không hoàn lại. Gọi:

- \(R_1\): lần đầu rút được bi đỏ.
- \(X_2\): lần hai rút được bi xanh.

Ta có:

\[
P(R_1)=\frac35.
\]

Sau khi đã rút một bi đỏ, hộp còn 2 bi đỏ và 2 bi xanh trong tổng số 4 viên. Do đó:

\[
P(X_2\mid R_1)=\frac24.
\]

Theo công thức nhân:

\[
\begin{aligned}
P(R_1\cap X_2)
&=P(R_1)P(X_2\mid R_1)\\
&=\frac35\cdot\frac24\\
&=\frac{3}{10}.
\end{aligned}
\]

### 3.4. Không được nhân hai xác suất biên một cách tùy ý

Trong ví dụ trên:

\[
P(X_2)=\frac25,
\]

nhưng:

\[
P(X_2\mid R_1)=\frac12.
\]

Việc rút bi đỏ ở lần đầu làm thay đổi thành phần hộp, nên hai sự kiện không độc lập. Nếu tính:

\[
\frac35\cdot\frac25=\frac{6}{25},
\]

ta sẽ nhận kết quả sai cho xác suất rút đỏ rồi xanh.

## 4. Quy tắc chuỗi cho nhiều sự kiện

### 4.1. Ba sự kiện

Với các điều kiện xác suất có điều kiện được xác định, áp dụng công thức nhân:

\[
P(A\cap B\cap C)
=P(A\cap B)P(C\mid A\cap B).
\]

Tiếp tục phân tích giao đầu:

\[
P(A\cap B)=P(A)P(B\mid A).
\]

Kết hợp:

\[
\boxed{
P(A\cap B\cap C)
=P(A)P(B\mid A)P(C\mid A\cap B).
}
\]

### 4.2. Dạng tổng quát

Với \(n\) sự kiện \(A_1,A_2,\ldots,A_n\), ta có:

\[
\boxed{
\begin{aligned}
P\left(\bigcap_{i=1}^{n}A_i\right)
={}&P(A_1)\\
&\cdot P(A_2\mid A_1)\\
&\cdot P(A_3\mid A_1\cap A_2)\\
&\cdots\\
&\cdot P(A_n\mid A_1\cap\cdots\cap A_{n-1}).
\end{aligned}
}
\]

Đây là **quy tắc chuỗi xác suất**. Nó phân tích xác suất đồng thời thành một xác suất ban đầu và các xác suất có điều kiện tiếp theo.

### 4.3. Điều kiện để viết chuỗi

Theo định nghĩa cơ bản, mỗi xác suất có điều kiện trong tích phải có mẫu số dương. Vì vậy, dạng trên được viết trực tiếp khi:

\[
P(A_1)>0
\]

và với từng \(j=2,\ldots,n\):

\[
P(A_1\cap\cdots\cap A_{j-1})>0.
\]

Nếu một giao tiền tố có xác suất 0, giao của tất cả sự kiện cũng có xác suất 0. Khi đó có thể kết luận xác suất đồng thời bằng 0 mà không cần dùng xác suất có điều kiện không xác định tại bước đó.

### 4.4. Chuỗi có điều kiện trên một sự kiện khác

Nếu đã biết một sự kiện \(D\) xảy ra và \(P(D)>0\), quy tắc chuỗi có dạng:

\[
\boxed{
\begin{aligned}
P(A\cap B\cap C\mid D)
={}&P(A\mid D)\\
&\cdot P(B\mid A\cap D)\\
&\cdot P(C\mid A\cap B\cap D),
\end{aligned}
}
\]

với các xác suất điều kiện ở vế phải được xác định. Dạng này hữu ích khi toàn bộ quá trình đang được xét trong một bối cảnh đã biết, chẳng hạn hệ thống đã ở trạng thái hoạt động.

## 5. Ví dụ chuỗi ba lần rút

### 5.1. Bài toán

Một hộp có 5 bi đỏ, 3 bi xanh và 2 bi vàng. Rút liên tiếp ba viên, không hoàn lại. Tính xác suất lần lượt rút được đỏ, xanh rồi vàng.

Gọi:

- \(R_1\): lần đầu rút đỏ.
- \(X_2\): lần hai rút xanh.
- \(V_3\): lần ba rút vàng.

### 5.2. Tính từng xác suất điều kiện

Ban đầu có 10 viên:

\[
P(R_1)=\frac5{10}.
\]

Sau khi rút đỏ, còn 9 viên, trong đó có 3 viên xanh:

\[
P(X_2\mid R_1)=\frac39.
\]

Sau khi rút đỏ rồi xanh, còn 8 viên và vẫn có 2 viên vàng:

\[
P(V_3\mid R_1\cap X_2)=\frac28.
\]

### 5.3. Áp dụng quy tắc chuỗi

\[
\begin{aligned}
P(R_1\cap X_2\cap V_3)
&=\frac5{10}\cdot\frac39\cdot\frac28\\
&=\frac{30}{720}\\
&=\boxed{\frac1{24}}.
\end{aligned}
\]

Mỗi mẫu số thay đổi theo số viên còn lại. Đó là dấu hiệu cho thấy điều kiện của các lần rút phụ thuộc vào lịch sử trước đó.

## 6. Cây xác suất

### 6.1. Ý tưởng

Cây xác suất biểu diễn một quá trình theo nhiều giai đoạn:

- Mỗi nút là trạng thái hoặc lịch sử đã xảy ra.
- Mỗi nhánh là một kết quả có thể ở bước tiếp theo.
- Nhãn trên nhánh là xác suất có điều kiện của kết quả đó khi biết đường đi trước.
- Một đường từ gốc đến lá là một chuỗi kết quả.

Xác suất của một đường đi bằng tích các xác suất ghi trên những nhánh của đường đó.

### 6.2. Ví dụ: hai lần rút bi

Hộp có 2 bi đỏ và 1 bi xanh. Rút hai viên liên tiếp không hoàn lại.

~~~mermaid
flowchart TD
    S["Bắt đầu"] -->|Đỏ: 2/3| R["Lần 1: Đỏ"]
    S -->|Xanh: 1/3| B["Lần 1: Xanh"]
    R -->|Đỏ: 1/2| RR["Đỏ, Đỏ"]
    R -->|Xanh: 1/2| RB["Đỏ, Xanh"]
    B -->|Đỏ: 1| BR["Xanh, Đỏ"]
~~~

Không thể có nhánh Xanh ở lần hai sau khi lần đầu đã rút viên xanh duy nhất.

Xác suất đường Đỏ rồi Xanh:

\[
P(R_1\cap X_2)=\frac23\cdot\frac12=\frac13.
\]

Xác suất đường Xanh rồi Đỏ:

\[
P(X_1\cap R_2)=\frac13\cdot1=\frac13.
\]

### 6.3. Cộng xác suất của nhiều đường

Nếu nhiều đường đi khác nhau dẫn đến cùng một kết quả cuối, và các đường đó loại trừ nhau, xác suất của kết quả là tổng xác suất các đường.

Ví dụ, xác suất rút được đúng một bi đỏ trong hai lần:

\[
\begin{aligned}
P(\text{đúng một đỏ})
&=P(R_1\cap X_2)+P(X_1\cap R_2)\\
&=\frac13+\frac13\\
&=\frac23.
\end{aligned}
\]

Phải cộng các đường rời nhau; nếu các đường không rời nhau, cần xử lý phần giao để tránh đếm đôi.

### 6.4. Kiểm tra tổng xác suất tại mỗi nút

Tại một nút, các nhánh tiếp theo phải bao phủ mọi kết quả có thể và loại trừ nhau. Vì vậy tổng xác suất có điều kiện của các nhánh xuất phát từ nút đó bằng 1:

\[
\sum_j P(\text{nhánh }j\mid\text{lịch sử tại nút})=1.
\]

Nếu tổng không bằng 1, có thể đã bỏ sót kết quả, đếm trùng hoặc tính sai mẫu số.

## 7. Độc lập và công thức nhân

### 7.1. Độc lập của hai sự kiện

Hai sự kiện \(A,B\) độc lập nếu:

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

Nếu \(P(A)>0\), điều này tương đương:

\[
P(B\mid A)=P(B).
\]

Nói cách khác, biết A xảy ra không làm thay đổi xác suất B.

### 7.2. Công thức nhân trong trường hợp độc lập

Với hai sự kiện độc lập:

\[
P(A\cap B)=P(A)P(B).
\]

Đây là trường hợp đặc biệt của công thức nhân. Công thức tổng quát vẫn là:

\[
P(A\cap B)=P(A)P(B\mid A).
\]

Không cần giả định độc lập để dùng công thức tổng quát.

### 7.3. Ví dụ: hai lần tung đồng xu

Tung một đồng xu cân đối hai lần. Gọi:

- \(A\): lần đầu ra ngửa.
- \(B\): lần hai ra ngửa.

Hai lần tung độc lập:

\[
P(A)=P(B)=\frac12.
\]

Do đó:

\[
P(A\cap B)=\frac12\cdot\frac12=\frac14.
\]

### 7.4. Ví dụ: rút không hoàn lại không độc lập

Nếu rút hai lá bài liên tiếp mà không trả lá đầu vào bộ bài, kết quả lần đầu thay đổi thành phần bộ bài cho lần hai. Các sự kiện thường phụ thuộc.

Nếu trả lá đầu lại và xáo đều trước lần tiếp theo, hai lần rút có thể độc lập theo mô hình rút chuẩn.

Việc có hoàn lại hay không là một giả định mô hình quan trọng, không phải chi tiết có thể bỏ qua.

### 7.5. Độc lập nhiều sự kiện

Các sự kiện \(A_1,\ldots,A_n\) độc lập lẫn nhau (mutually independent) nếu với mọi tập con chỉ số \(I\):

\[
P\left(\bigcap_{i\in I}A_i\right)
=\prod_{i\in I}P(A_i).
\]

Chỉ kiểm tra độc lập từng cặp chưa đủ để kết luận độc lập lẫn nhau khi có từ ba sự kiện trở lên.

Ví dụ, lấy hai bit ngẫu nhiên độc lập \(X,Y\), mỗi bit nhận 0 hoặc 1 với xác suất bằng nhau, và đặt \(Z=X\oplus Y\). Ba sự kiện:

- \(A=\{X=0\}\),
- \(B=\{Y=0\}\),
- \(C=\{Z=0\}\)

độc lập từng cặp, nhưng:

\[
P(A\cap B\cap C)=\frac14
\ne\frac18=P(A)P(B)P(C).
\]

Vì vậy chúng không độc lập lẫn nhau.

## 8. Độc lập có điều kiện

### 8.1. Định nghĩa

Hai sự kiện \(A,B\) độc lập có điều kiện theo \(C\), với \(P(C)>0\), nếu:

\[
\boxed{
P(A\cap B\mid C)=P(A\mid C)P(B\mid C).
}
\]

Khi các xác suất điều kiện cần thiết dương, có thể viết tương đương:

\[
P(A\mid B\cap C)=P(A\mid C).
\]

Điều này có nghĩa sau khi đã biết C, thông tin B không làm thay đổi xác suất A.

### 8.2. Độc lập có điều kiện khác độc lập thông thường

Hai sự kiện có thể phụ thuộc khi xét toàn bộ dữ liệu nhưng trở nên độc lập sau khi đã biết một biến hoặc trạng thái khác.

Ví dụ, kết quả của hai phép kiểm tra y tế có thể cùng chịu ảnh hưởng bởi tình trạng bệnh \(D\). Nếu biết chắc người được xét nghiệm có bệnh hoặc không bệnh, hai kết quả có thể được mô hình hóa là độc lập có điều kiện theo D. Khi chưa biết D, chúng có thể tương quan vì cùng phụ thuộc vào tình trạng bệnh.

### 8.3. Chuỗi có điều kiện

Với ba sự kiện:

\[
\begin{aligned}
P(A\cap B\cap C\mid D)
={}&P(A\mid D)\\
&\cdot P(B\mid A\cap D)\\
&\cdot P(C\mid A\cap B\cap D).
\end{aligned}
\]

Nếu B và C độc lập có điều kiện theo A và D, ta có thể đơn giản hóa:

\[
P(B\cap C\mid A\cap D)
=P(B\mid A\cap D)P(C\mid A\cap D).
\]

Phải nêu đúng điều kiện mà sự độc lập được giả định.

## 9. Quy tắc chuỗi trong mô hình dữ liệu

### 9.1. Phân rã phân phối đồng thời

Với các biến ngẫu nhiên rời rạc \(X_1,\ldots,X_n\), quy tắc chuỗi có dạng:

\[
\boxed{
\begin{aligned}
&P(X_1=x_1,\ldots,X_n=x_n)\\
&=P(X_1=x_1)
P(X_2=x_2\mid X_1=x_1)\\
&\quad\cdots
P(X_n=x_n\mid X_1=x_1,\ldots,X_{n-1}=x_{n-1}).
\end{aligned}
}
\]

Đây là phân rã tổng quát của phân phối đồng thời. Nó không đòi hỏi các biến độc lập.

### 9.2. Giả định Markov

Nếu dãy biến có tính chất Markov bậc một, trạng thái kế tiếp chỉ phụ thuộc trạng thái hiện tại khi đã biết toàn bộ quá khứ:

\[
P(X_i\mid X_1,\ldots,X_{i-1})
=P(X_i\mid X_{i-1}).
\]

Khi đó quy tắc chuỗi rút gọn:

\[
P(X_1,\ldots,X_n)
=P(X_1)\prod_{i=2}^{n}P(X_i\mid X_{i-1}).
\]

Đây là giả định bổ sung về cấu trúc phụ thuộc, không phải hệ quả tự động của quy tắc chuỗi.

### 9.3. Ví dụ chuỗi trạng thái

Một máy có hai trạng thái: Hoạt động (H) và Lỗi (L). Mô hình Markov có thể quy định:

\[
P(X_{i+1}=H\mid X_i=H)=0.98,
\]

\[
P(X_{i+1}=H\mid X_i=L)=0.30.
\]

Nếu biết máy bắt đầu ở H, xác suất chuỗi H, H, L, H là:

\[
P(H)\cdot P(H\mid H)\cdot P(L\mid H)\cdot P(H\mid L),
\]

trong đó \(P(H)\) là xác suất trạng thái ban đầu theo mô hình. Nếu trạng thái ban đầu được cố định là H, thừa số đầu bằng 1.

### 9.4. Mô hình ngôn ngữ và Naive Bayes

Trong mô hình chuỗi, quy tắc chuỗi phân rã xác suất của một dãy từ thành các xác suất điều kiện. Một mô hình ngôn ngữ có thể xấp xỉ:

\[
P(w_1,\ldots,w_n)
\approx
\prod_{i=1}^{n}P(w_i\mid w_1,\ldots,w_{i-1}).
\]

Trong Naive Bayes, giả định các đặc trưng độc lập có điều kiện theo nhãn \(Y\) cho phép viết:

\[
P(X_1,\ldots,X_m\mid Y)
=\prod_{j=1}^{m}P(X_j\mid Y).
\]

Đây là một giả định mô hình có thể đơn giản hóa tính toán; dữ liệu thực tế không nhất thiết thỏa mãn hoàn toàn.

## 10. Kết hợp công thức nhân với xác suất toàn phần

### 10.1. Phân hoạch không gian mẫu

Giả sử \(B_1,\ldots,B_k\) là một phân hoạch của không gian mẫu:

- Các sự kiện đôi một rời nhau.
- Hợp của chúng là toàn bộ không gian mẫu.
- Mỗi sự kiện có xác suất dương nếu cần dùng xác suất điều kiện tương ứng.

Với một sự kiện A:

\[
A=(A\cap B_1)\cup\cdots\cup(A\cap B_k).
\]

Các giao này đôi một rời nhau. Theo công thức cộng và công thức nhân:

\[
\boxed{
P(A)=\sum_{i=1}^{k}P(B_i)P(A\mid B_i).
}
\]

Đây là công thức xác suất toàn phần.

### 10.2. Ví dụ: sản phẩm từ hai dây chuyền

Một nhà máy có hai dây chuyền:

- Dây chuyền 1 sản xuất 60% sản lượng, tỷ lệ lỗi 2%.
- Dây chuyền 2 sản xuất 40% sản lượng, tỷ lệ lỗi 5%.

Gọi \(D_1,D_2\) là sự kiện sản phẩm đến từ từng dây chuyền, \(L\) là sự kiện sản phẩm bị lỗi.

\[
\begin{aligned}
P(L)
&=P(D_1)P(L\mid D_1)
+P(D_2)P(L\mid D_2)\\
&=0.6\cdot0.02+0.4\cdot0.05\\
&=0.032.
\end{aligned}
\]

Tỷ lệ lỗi chung là 3,2%.

### 10.3. Định lý Bayes

Từ công thức nhân:

\[
P(A\cap B)=P(A)P(B\mid A)
=P(B)P(A\mid B).
\]

Nếu \(P(B)>0\), ta có:

\[
\boxed{
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}.
}
\]

Kết hợp với xác suất toàn phần, nếu \(B_1,\ldots,B_k\) là phân hoạch:

\[
\boxed{
P(B_j\mid A)
=\frac{P(A\mid B_j)P(B_j)}
{\sum_{i=1}^{k}P(A\mid B_i)P(B_i)}.
}
\]

Bayes đảo chiều điều kiện: từ xác suất quan sát A khi biết nguyên nhân \(B_j\), ta suy ra xác suất nguyên nhân sau khi quan sát A.

## 11. Ví dụ kiểm tra nhiều bước

### 11.1. Quy trình xử lý yêu cầu

Một yêu cầu được xử lý qua ba bước:

- \(A\): yêu cầu vượt qua xác thực.
- \(B\): yêu cầu vượt qua kiểm tra dữ liệu, trong điều kiện đã xác thực.
- \(C\): yêu cầu được xử lý thành công, trong điều kiện đã vượt qua hai bước trước.

Giả sử:

\[
P(A)=0.95,\quad
P(B\mid A)=0.90,\quad
P(C\mid A\cap B)=0.98.
\]

Xác suất yêu cầu đi qua toàn bộ quy trình:

\[
\begin{aligned}
P(A\cap B\cap C)
&=0.95\cdot0.90\cdot0.98\\
&=0.8379.
\end{aligned}
\]

Tỷ lệ thành công toàn bộ là 83,79%.

### 11.2. Vì sao không nhân các xác suất không điều kiện?

Thông tin \(P(B\mid A)\) và \(P(C\mid A\cap B)\) đã phản ánh trạng thái quy trình ở những bước trước. Nếu thay bằng \(P(B)\) hoặc \(P(C)\), ta đang dùng một mô hình khác và có thể bỏ qua sự phụ thuộc giữa các bước.

### 11.3. Cải thiện bước nào?

Nếu xác suất từng bước là:

\[
0.95,\quad0.90,\quad0.98,
\]

thì bước thứ hai có tỷ lệ vượt qua thấp nhất. Tuy nhiên, ưu tiên cải thiện không chỉ dựa vào con số này: cần xét chi phí sửa lỗi, tác động của bước đến các bước sau và mục tiêu nghiệp vụ.

## 12. Mô hình độ tin cậy của hệ thống

### 12.1. Hệ thống nối tiếp

Một hệ thống có ba linh kiện mắc nối tiếp chỉ hoạt động nếu cả ba linh kiện hoạt động. Gọi \(A_i\) là sự kiện linh kiện i hoạt động:

\[
S=A_1\cap A_2\cap A_3.
\]

Nếu các linh kiện hoạt động độc lập và có độ tin cậy \(p_1,p_2,p_3\), thì:

\[
\boxed{P(S)=p_1p_2p_3.}
\]

Nếu các linh kiện phụ thuộc, phải dùng chuỗi điều kiện:

\[
P(S)=P(A_1)P(A_2\mid A_1)
P(A_3\mid A_1\cap A_2).
\]

### 12.2. Hệ thống song song

Một hệ thống song song hoạt động nếu ít nhất một trong các linh kiện hoạt động:

\[
S=A_1\cup A_2\cup A_3.
\]

Nếu các linh kiện độc lập, xác suất hệ thống hỏng là xác suất tất cả đều hỏng:

\[
P(S^c)=\prod_{i=1}^{3}(1-p_i).
\]

Do đó:

\[
\boxed{
P(S)=1-\prod_{i=1}^{3}(1-p_i).
}
\]

Không được dùng công thức của hệ thống nối tiếp cho hệ thống song song; điều kiện thành công của hai cấu trúc khác nhau.

### 12.3. Phụ thuộc do nguyên nhân chung

Nếu nhiều linh kiện cùng chịu ảnh hưởng của một nguồn điện hoặc môi trường, sự kiện hỏng có thể phụ thuộc. Giả định độc lập có thể đánh giá quá cao độ tin cậy của hệ thống.

Khi đó cần mô hình hóa biến nguyên nhân chung hoặc dùng xác suất có điều kiện theo trạng thái nguồn.

## 13. Chiến lược giải bài toán bằng công thức nhân

Khi gặp bài toán nhiều sự kiện đồng thời, hãy thực hiện:

1. **Định nghĩa sự kiện:** ghi rõ \(A_i\) đại diện cho điều gì.
2. **Xác định giao cần tính:** sự kiện nào phải xảy ra đồng thời?
3. **Chọn thứ tự:** chọn một thứ tự phân tích giúp xác suất điều kiện dễ tính nhất.
4. **Viết chuỗi trước khi thay số:** tránh nhầm xác suất biên với xác suất có điều kiện.
5. **Xác định thông tin đã biết:** sau mỗi bước, cập nhật không gian hoặc trạng thái.
6. **Kiểm tra mẫu số:** mỗi xác suất điều kiện phải có điều kiện xảy ra với xác suất dương.
7. **Dùng độc lập khi có căn cứ:** chỉ thay \(P(B\mid A)\) bằng \(P(B)\) nếu đã biết hoặc giả định A và B độc lập.
8. **Cộng các đường nếu cần:** nếu kết quả có thể xảy ra qua nhiều chuỗi loại trừ nhau, cộng xác suất từng chuỗi.
9. **Kiểm tra kết quả:** xác suất phải nằm trong \([0,1]\) và phù hợp với trường hợp biên.

## 14. Những lỗi thường gặp

- **Nhầm giao với hợp:** công thức nhân dùng cho các sự kiện cùng xảy ra.
- **Nhân các xác suất biên khi sự kiện phụ thuộc:** phải dùng xác suất có điều kiện.
- **Đảo điều kiện:** \(P(A\mid B)\) thường khác \(P(B\mid A)\).
- **Bỏ qua mẫu số bằng 0:** xác suất có điều kiện cơ bản không xác định nếu sự kiện điều kiện có xác suất 0.
- **Quên cập nhật thành phần sau khi rút không hoàn lại:** xác suất ở bước sau phải dựa trên số lượng còn lại.
- **Dùng độc lập từng cặp thay cho độc lập lẫn nhau:** ba sự kiện có thể độc lập từng cặp nhưng không độc lập đồng thời.
- **Nhầm độc lập có điều kiện với độc lập thông thường:** điều kiện bổ sung có thể làm thay đổi quan hệ phụ thuộc.
- **Cộng các đường không rời nhau:** phải tránh đếm một kết quả nhiều lần.
- **Quên xác suất của nhánh trong cây:** xác suất đường đi là tích các xác suất nhánh, không phải tổng.
- **Giả định Markov không có căn cứ:** rút gọn điều kiện về trạng thái trước chỉ hợp lệ khi mô hình thỏa tính Markov.
- **Bỏ qua nguyên nhân chung:** các thành phần cùng chịu một tác động có thể phụ thuộc.
- **Không định nghĩa thứ tự các bước:** công thức điều kiện phụ thuộc vào lịch sử đã xảy ra.

## 15. Tự kiểm tra

1. Xác suất có điều kiện \(P(A\mid B)\) được định nghĩa như thế nào?
2. Phát biểu công thức nhân cho hai sự kiện.
3. Viết quy tắc chuỗi cho ba sự kiện \(A,B,C\).
4. Quy tắc chuỗi cho \(n\) sự kiện cần giả thiết gì để các xác suất điều kiện được xác định?
5. Vì sao rút không hoàn lại tạo ra các xác suất có điều kiện khác nhau?
6. Khi nào có thể thay \(P(B\mid A)\) bằng \(P(B)\)?
7. Độc lập từng cặp có bảo đảm độc lập lẫn nhau không?
8. Độc lập có điều kiện nghĩa là gì?
9. Trong cây xác suất, xác suất của một đường đi được tính như thế nào?
10. Khi nhiều đường rời nhau dẫn đến cùng kết quả, cần làm gì?
11. Quy tắc chuỗi của một dãy Markov bậc một được rút gọn ra sao?
12. Hệ thống nối tiếp và song song có điều kiện thành công khác nhau như thế nào?

**Gợi ý trả lời:**

1. \(P(A\mid B)=P(A\cap B)/P(B)\), với \(P(B)>0\).
2. \(P(A\cap B)=P(A)P(B\mid A)\), nếu \(P(A)>0\); cũng có thể đổi vai trò A và B.
3. \(P(A\cap B\cap C)=P(A)P(B\mid A)P(C\mid A\cap B)\), khi các điều kiện cần thiết có xác suất dương.
4. Các sự kiện điều kiện tiền tố trong mẫu số phải có xác suất dương.
5. Vì kết quả lần trước làm thay đổi thành phần của tập còn lại.
6. Khi A và B độc lập và xác suất điều kiện được xác định.
7. Không. Cần kiểm tra mọi tập con để có độc lập lẫn nhau.
8. Sau khi biết C, thông tin B không làm thay đổi xác suất A; \(P(A\cap B\mid C)=P(A\mid C)P(B\mid C)\).
9. Nhân các xác suất có điều kiện ghi trên từng nhánh của đường.
10. Cộng xác suất của các đường nếu chúng loại trừ nhau.
11. \(P(X_1,\ldots,X_n)=P(X_1)\prod_{i=2}^{n}P(X_i\mid X_{i-1})\).
12. Nối tiếp cần mọi linh kiện hoạt động; song song cần ít nhất một linh kiện hoạt động.

## 16. Kết nối với các chủ đề tiếp theo

Công thức nhân cho biết cách tính xác suất các sự kiện đồng thời. Quy tắc chuỗi mở rộng cách tính đó cho một dãy nhiều bước bằng cách điều kiện hóa mỗi bước trên toàn bộ lịch sử trước đó. Cây xác suất biến phép phân tích đại số thành hình ảnh các nhánh, giúp nhìn rõ đường đi và cập nhật xác suất sau từng kết quả.

Độc lập là giả định đặc biệt giúp rút gọn tích các xác suất có điều kiện thành tích các xác suất biên. Độc lập có điều kiện, xác suất toàn phần, định lý Bayes và tính Markov mở rộng công cụ này sang mô hình dữ liệu, hệ thống nhiều giai đoạn và dự đoán. Khi giải bài toán, luôn viết đúng điều kiện trước khi thay số và nêu rõ giả định độc lập nếu sử dụng.
