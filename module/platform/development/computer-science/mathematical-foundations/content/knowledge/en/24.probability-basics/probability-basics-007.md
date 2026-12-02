# Công thức nhân và chuỗi điều kiện

Một yêu cầu chỉ được lưu sau khi qua kiểm tra dữ liệu và được cấp quyền. Một thuật toán chỉ đi đến bước sau nếu những lựa chọn trước đó cho phép. Một lần thử lại chỉ xuất hiện khi lần trước đã thất bại. Trong những tình huống này, xác suất của cả quá trình phải phản ánh đúng thông tin đã tích lũy trên đường đi.

**Công thức nhân** và **quy tắc chuỗi** cho phép viết xác suất một giao biến cố thành tích của các xác suất có điều kiện. Chúng không đòi hỏi các biến cố độc lập. Điều quan trọng là mỗi thừa số phải được điều kiện hóa theo đúng phần lịch sử đứng trước nó.

## 1. Từ xác suất có điều kiện đến công thức nhân

Cho hai biến cố A và B trong cùng một không gian xác suất. Khi \(P(A)>0\), định nghĩa:

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}.
\]

Vế trái đọc là “xác suất B khi biết A đã xảy ra”. Nhân hai vế với \(P(A)\), ta thu được:

\[
\boxed{P(A\cap B)=P(A)P(B\mid A).}
\]

Đây là công thức nhân cho hai biến cố. Nó tách việc “cả A và B xảy ra” thành:

1. A xảy ra với xác suất \(P(A)\).
2. Trong phạm vi A, B xảy ra với xác suất \(P(B\mid A)\).

Nếu \(P(B)>0\), cũng có thể đổi thứ tự:

\[
\boxed{P(A\cap B)=P(B)P(A\mid B).}
\]

Khi cả hai xác suất điều kiện đều xác định:

\[
P(A)P(B\mid A)=P(B)P(A\mid B).
\]

Hai tích tính cùng một xác suất chung, nhưng các thừa số có thể khác nhau. Không được đổi \(P(B\mid A)\) thành \(P(A\mid B)\) chỉ bằng cách đổi vị trí hai chữ.

### 1.1. Ví dụ lấy không hoàn lại

Một hộp có 5 thẻ đỏ và 3 thẻ xanh, các thẻ phân biệt. Lấy đều một thẻ, không hoàn lại, rồi lấy đều một thẻ từ những thẻ còn lại.

Đặt:

- A: thẻ đầu tiên màu đỏ.
- B: thẻ thứ hai màu đỏ.

Ta có:

\[
P(A)=\frac58.
\]

Nếu biết A xảy ra, hộp còn 4 thẻ đỏ trong 7 thẻ:

\[
P(B\mid A)=\frac47.
\]

Do đó:

\[
P(A\cap B)=\frac58\cdot\frac47=\frac5{14}.
\]

Không thể lấy \((5/8)^2\) cho quy trình này, vì lần lấy đầu tiên làm thay đổi thành phần hộp ở lần thứ hai. Nếu hoàn lại thẻ và trộn lại để lần chọn sau đều, độc lập với lần trước, phép tính mới là \((5/8)^2\).

## 2. Vì sao công thức nhân không cần độc lập?

Công thức:

\[
P(A\cap B)=P(A)P(B\mid A)
\]

đúng trực tiếp từ định nghĩa xác suất có điều kiện, với \(P(A)>0\). Nó cho phép B phụ thuộc vào việc A đã xảy ra.

Nếu A và B độc lập, thông tin A không làm đổi xác suất B:

\[
P(B\mid A)=P(B).
\]

Khi đó công thức mới rút gọn thành:

\[
P(A\cap B)=P(A)P(B).
\]

Vì vậy, có hai bước cần phân biệt:

| Biểu thức | Khi nào sử dụng? |
|---|---|
| \(P(A)P(B\mid A)\) | Công thức nhân tổng quát, khi \(P(A)>0\) |
| \(P(A)P(B)\) | Khi có căn cứ rằng A và B độc lập |

Việc hai biến cố diễn ra ở hai thời điểm khác nhau không tự động bảo đảm độc lập. Chúng có thể cùng chịu tác động của một đầu vào, trạng thái hệ thống hoặc nguồn lỗi chung.

## 3. Công thức nhân cho ba biến cố

Cho A, B, C, với \(P(A)>0\) và \(P(A\cap B)>0\). Áp dụng công thức nhân hai lần:

\[
P(A\cap B\cap C)
=P(A\cap B)P(C\mid A\cap B)
\]

và:

\[
P(A\cap B)=P(A)P(B\mid A).
\]

Suy ra:

\[
\boxed{
P(A\cap B\cap C)
=P(A)P(B\mid A)P(C\mid A\cap B).
}
\]

Thừa số cuối điều kiện theo **cả A và B**, không chỉ B. Đây là điểm dễ bị bỏ sót khi chuyển từ hai biến cố sang nhiều biến cố.

Ký hiệu \(P(C\mid A,B)\), nếu được sử dụng, thường viết ngắn cho \(P(C\mid A\cap B)\). Dấu phẩy trong phần điều kiện có nghĩa là đồng thời biết cả hai biến cố, không phải chọn một trong hai.

### 3.1. Ví dụ lấy ba thẻ đỏ

Vẫn với hộp 5 thẻ đỏ và 3 thẻ xanh, lấy ba thẻ không hoàn lại. Gọi \(R_i\) là biến cố thẻ thứ i màu đỏ:

\[
\begin{aligned}
P(R_1\cap R_2\cap R_3)
&=P(R_1)P(R_2\mid R_1)
  P(R_3\mid R_1\cap R_2)\\
&=\frac58\cdot\frac47\cdot\frac36\\
&=\frac5{28}.
\end{aligned}
\]

Các tử số giảm vì mỗi lần đỏ đã lấy làm mất một thẻ đỏ. Các mẫu số giảm vì tổng số thẻ còn lại giảm. Chuỗi điều kiện ghi lại chính xác sự thay đổi đó.

## 4. Quy tắc chuỗi cho n biến cố

Cho \(A_1,A_2,\ldots,A_n\). Đặt các giao tiền tố:

\[
C_k=\bigcap_{i=1}^{k}A_i,
\qquad C_0=\Omega.
\]

Giả sử \(P(C_k)>0\) với \(k=1,\ldots,n-1\), để những xác suất điều kiện cần dùng đều xác định. Khi đó:

\[
\boxed{
P\left(\bigcap_{i=1}^{n}A_i\right)
=P(A_1)
\prod_{k=2}^{n}
P\left(A_k\mid\bigcap_{i=1}^{k-1}A_i\right).
}
\]

Viết đầy đủ:

\[
\begin{aligned}
P(A_1\cap\cdots\cap A_n)
={}&P(A_1)P(A_2\mid A_1)\\
&\cdot P(A_3\mid A_1\cap A_2)\\
&\cdots P(A_n\mid A_1\cap\cdots\cap A_{n-1}).
\end{aligned}
\]

Mỗi bước có thêm một biến cố cần xảy ra, và phần điều kiện giữ lại toàn bộ tiền tố đã được chọn.

### 4.1. Chứng minh bằng tích rút gọn

Với \(k\ge2\):

\[
P(A_k\mid C_{k-1})
=\frac{P(A_k\cap C_{k-1})}{P(C_{k-1})}
=\frac{P(C_k)}{P(C_{k-1})}.
\]

Vì vậy:

\[
\begin{aligned}
P(A_1)\prod_{k=2}^{n}P(A_k\mid C_{k-1})
&=P(C_1)
\frac{P(C_2)}{P(C_1)}
\frac{P(C_3)}{P(C_2)}
\cdots
\frac{P(C_n)}{P(C_{n-1})}\\
&=P(C_n).
\end{aligned}
\]

Các mẫu số và tử số trung gian triệt tiêu. Điều kiện tiền tố có xác suất dương bảo đảm các phép chia này hợp lệ.

Cũng có thể chứng minh bằng quy nạp: ghép giao của \(n-1\) biến cố đầu thành một biến cố, áp dụng công thức nhân với biến cố cuối, rồi dùng giả thiết quy nạp.

### 4.2. Công thức với một điều kiện nền

Nếu đã biết biến cố H xảy ra và \(P(H)>0\), ta có phiên bản:

\[
\begin{aligned}
P(A_1\cap\cdots\cap A_n\mid H)
={}&P(A_1\mid H)\\
&\cdot\prod_{k=2}^{n}
P(A_k\mid H\cap A_1\cap\cdots\cap A_{k-1}),
\end{aligned}
\]

với điều kiện các giao trong mẫu số có xác suất dương. Thông tin nền H phải được giữ lại trong từng thừa số; không được chỉ đặt nó ở thừa số đầu rồi bỏ ở các bước sau.

Ví dụ, nếu đang nghiên cứu riêng các yêu cầu của một nhóm người dùng, mọi tỉ lệ điều kiện cần thuộc đúng nhóm đó.

## 5. Xử lý tiền tố có xác suất bằng 0

Theo định nghĩa cơ bản:

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)},
\]

không xác định khi \(P(A)=0\). Không nên tự gán nó bằng 0 hoặc 1 để tiếp tục nhân.

Nếu một giao tiền tố \(C_j\) có xác suất 0, thì:

\[
C_n\subseteq C_j\qquad(n\ge j).
\]

Theo tính đơn điệu:

\[
0\le P(C_n)\le P(C_j)=0,
\]

nên:

\[
\boxed{P(C_n)=0.}
\]

Như vậy, ta có thể dừng phép tính ngay khi tiền tố có xác suất 0; các điều kiện tiếp theo trên tiền tố đó không cần được tính.

Ví dụ:

\[
P(A)=0.4,\qquad P(B\mid A)=0.
\]

Khi đó \(P(A\cap B)=0\), và do đó \(P(A\cap B\cap C)=0\) với mọi C. Biểu thức \(P(C\mid A\cap B)\) không xác định theo công thức tỉ số, nhưng điều đó không ngăn ta biết xác suất giao ba bằng 0.

Không được viết một phép tính kiểu “\(0\times\text{không xác định}=0\)”. Kết luận bằng 0 đến từ quan hệ bao hàm giữa các biến cố.

## 6. Cây xác suất: nhân dọc đường, cộng các đường rời nhau

Một cây xác suất biểu diễn các quyết định hoặc kết quả theo từng bước. Mỗi cạnh được gắn xác suất của bước đó **với điều kiện đã đi đến nút cha**.

Hai quy tắc cần dùng cùng nhau:

- Nhân các xác suất có điều kiện dọc một đường để tính xác suất của lịch sử trên đường đó.
- Cộng xác suất của các đường kết thúc rời nhau để tính biến cố gồm nhiều lịch sử.

Nếu một nút có xác suất đạt tới dương, các nhánh con phải mô tả những trường hợp rời nhau, bao quát mọi khả năng từ nút đó. Tổng các xác suất điều kiện trên các nhánh con bằng 1.

### 6.1. Ví dụ quy trình xử lý yêu cầu

Một yêu cầu đi qua ba bước và dừng ngay khi một bước thất bại:

1. Kiểm tra dữ liệu, xác suất đạt là 0.95.
2. Nếu đã qua bước 1, kiểm tra quyền, xác suất đạt có điều kiện là 0.90.
3. Nếu đã qua hai bước đầu, ghi dữ liệu, xác suất thành công có điều kiện là 0.98.

Đặt V là biến cố qua kiểm tra dữ liệu, A là biến cố qua kiểm tra quyền, W là biến cố ghi dữ liệu thành công. Trong quy trình này, chỉ có thể qua bước sau nếu đã qua các bước trước.

Các số được cung cấp là:

\[
P(V)=0.95,
\qquad P(A\mid V)=0.90,
\qquad P(W\mid V\cap A)=0.98.
\]

Cây có dạng:

```mermaid
flowchart LR
    start["Bắt đầu"] -->|0.95| valid["Dữ liệu đạt"]
    start -->|0.05| invalid["Dừng: dữ liệu lỗi"]
    valid -->|0.90| auth["Quyền đạt"]
    valid -->|0.10| denied["Dừng: quyền không đạt"]
    auth -->|0.98| saved["Ghi thành công"]
    auth -->|0.02| failed["Dừng: ghi thất bại"]
```

Xác suất hoàn thành toàn bộ quy trình:

\[
P(V\cap A\cap W)
=0.95\cdot0.90\cdot0.98
=0.8379.
\]

Các lịch sử kết thúc là:

| Lịch sử | Phép tính | Xác suất |
|---|---|---:|
| Không qua kiểm tra dữ liệu | \(1-0.95\) | 0.05 |
| Qua dữ liệu, không qua quyền | \(0.95\cdot0.10\) | 0.095 |
| Qua dữ liệu và quyền, ghi thất bại | \(0.95\cdot0.90\cdot0.02\) | 0.0171 |
| Hoàn thành cả ba bước | \(0.95\cdot0.90\cdot0.98\) | 0.8379 |

Bốn lịch sử rời nhau và bao quát toàn bộ mô hình:

\[
0.05+0.095+0.0171+0.8379=1.
\]

Xác suất thất bại ở đâu đó là:

\[
0.05+0.095+0.0171=0.1621
=1-0.8379.
\]

Những số 0.90 và 0.98 là xác suất theo các điều kiện đã nêu. Không nên gọi chúng là xác suất vô điều kiện của bước 2 và bước 3.

### 6.2. Phân biệt xác suất nhánh và xác suất đạt tới nút

Trong ví dụ:

\[
P(V\cap A)=0.95\cdot0.90=0.855.
\]

Đó là xác suất đi tới bước ghi dữ liệu. Còn 0.98 là xác suất ghi thành công **trong số các yêu cầu đã đi tới bước này**.

Nếu chỉ xét những yêu cầu đã qua kiểm tra dữ liệu:

\[
P(A\cap W\mid V)=0.90\cdot0.98=0.882.
\]

Giá trị 0.882 khác 0.8379 vì hai phép tính dùng hai điều kiện nền khác nhau. Mẫu số của tỉ lệ phải được xác định trước khi so sánh các con số.

## 7. Quy trình thử lại và lịch sử thất bại

Giả sử một yêu cầu được thử tối đa ba lần, dừng ngay khi thành công. Gọi \(F_i\) là biến cố lần thứ i thất bại khi lần đó được thực hiện.

Để tính xác suất thất bại toàn bộ ba lần, cần:

\[
\boxed{
P(F_1\cap F_2\cap F_3)
=P(F_1)P(F_2\mid F_1)P(F_3\mid F_1\cap F_2).
}
\]

Các lần thử sau chỉ nằm trên lịch sử mà mọi lần trước đã thất bại.

### 7.1. Các lần thử có điều kiện khác nhau

Giả sử:

\[
P(F_1)=0.2,
\quad P(F_2\mid F_1)=0.5,
\quad P(F_3\mid F_1\cap F_2)=0.8.
\]

Khi đó:

\[
P(\text{thất bại cả ba})=0.2\cdot0.5\cdot0.8=0.08.
\]

Xác suất thành công trong tối đa ba lần:

\[
P(\text{thành công trong ba lần})=1-0.08=0.92.
\]

Ta cũng có thể cộng các thời điểm thành công đầu tiên:

\[
\begin{aligned}
P(\text{thành công lần 1})&=0.8,\\
P(\text{thành công lần 2})&=0.2\cdot0.5=0.1,\\
P(\text{thành công lần 3})&=0.2\cdot0.5\cdot0.2=0.02.
\end{aligned}
\]

Tổng bằng \(0.8+0.1+0.02=0.92\), phù hợp với cách lấy phần bù.

Dùng \(0.2^3=0.008\) cho xác suất thất bại toàn bộ sẽ sai với dữ kiện này. Nó thay hai xác suất thất bại có điều kiện bằng 0.2 dù đề bài không cho phép. Lịch sử thất bại có thể mang thông tin rằng yêu cầu đang gặp một vấn đề dai dẳng.

### 7.2. Trường hợp các lần thử độc lập, cùng xác suất thành công

Nếu mô hình bảo đảm các lần thử độc lập và mỗi lần thành công với xác suất p, thì:

\[
P(\text{thất bại cả }m\text{ lần})=(1-p)^m.
\]

Do đó:

\[
P(\text{thành công trong tối đa }m\text{ lần})
=1-(1-p)^m.
\]

Xác suất thành công lần đầu đúng ở lần k là:

\[
P(\text{thành công đầu tiên ở lần }k)
=(1-p)^{k-1}p.
\]

Đây là những trường hợp rút gọn của quy tắc chuỗi dưới giả định cụ thể. Sự tồn tại của cơ chế retry không tự nó chứng minh các lần thử độc lập hoặc cùng xác suất thành công.

## 8. Có thể đổi thứ tự, nhưng phải đổi đúng các điều kiện

Vì phép giao có tính giao hoán, xác suất chung không phụ thuộc cách liệt kê biến cố. Với các tiền tố cần thiết có xác suất dương:

\[
\begin{aligned}
P(A\cap B\cap C)
&=P(A)P(B\mid A)P(C\mid A\cap B)\\
&=P(C)P(A\mid C)P(B\mid C\cap A).
\end{aligned}
\]

Có thể chọn thứ tự làm cho các xác suất điều kiện dễ biết hoặc dễ tính hơn. Nhưng khi đổi thứ tự, phải thay toàn bộ phần điều kiện tương ứng; không chỉ hoán đổi những thừa số cũ.

Ví dụ, nếu:

\[
P(A)=0.5,\qquad P(B\mid A)=0.6,
\]

thì \(P(A\cap B)=0.3\). Nếu đồng thời biết \(P(B)=0.4\), ta suy ra:

\[
P(A\mid B)=\frac{0.3}{0.4}=0.75.
\]

Hai hướng phân tích cho:

\[
0.5\cdot0.6=0.4\cdot0.75=0.3.
\]

Thứ tự trong công thức không nhất thiết là thứ tự thời gian hoặc quan hệ nguyên nhân. Việc điều kiện hóa theo một kết quả quan sát được chỉ thể hiện thông tin đang biết; nó không tự chứng minh một biến cố gây ra biến cố khác.

## 9. Độc lập từng đôi chưa đủ để bỏ cả chuỗi điều kiện

Với nhiều biến cố, độc lập đồng thời là một điều kiện đủ để rút gọn:

\[
P(A_1\cap\cdots\cap A_n)=\prod_{i=1}^{n}P(A_i).
\]

Tuy nhiên, chỉ biết mọi cặp độc lập chưa đủ.

Xét hai lần tung đồng xu cân bằng và độc lập, với bốn kết quả đồng khả năng:

\[
\Omega=\{NN,NS,SN,SS\}.
\]

Đặt:

- A: lần đầu ngửa, \(A=\{NN,NS\}\).
- B: lần sau ngửa, \(B=\{NN,SN\}\).
- C: hai lần giống nhau, \(C=\{NN,SS\}\).

Mỗi biến cố có xác suất \(1/2\). Mỗi giao đôi là \(\{NN\}\), có xác suất \(1/4\), nên các biến cố độc lập từng đôi.

Nhưng:

\[
P(A\cap B\cap C)=P(\{NN\})=\frac14,
\]

trong khi:

\[
P(A)P(B)P(C)=\frac18.
\]

Quy tắc chuỗi vẫn cho kết quả đúng:

\[
P(A\cap B\cap C)
=\frac12\cdot\frac12\cdot1
=\frac14,
\]

vì:

\[
P(C\mid A\cap B)=1.
\]

Biết riêng A hoặc riêng B chưa thay đổi xác suất C, nhưng biết đồng thời A và B xác định chắc chắn C. Đây là lý do phải giữ cả tiền tố trong thừa số cuối.

## 10. Quy tắc chuỗi cho các giá trị rời rạc

Nếu \(X_1,\ldots,X_n\) là các đại lượng ngẫu nhiên rời rạc và \(x_1,\ldots,x_n\) là các giá trị cụ thể, đặt:

\[
A_i=\{X_i=x_i\}.
\]

Quy tắc chuỗi trở thành:

\[
\begin{aligned}
&P(X_1=x_1,\ldots,X_n=x_n)\\
&\quad=P(X_1=x_1)
\prod_{k=2}^{n}
P(X_k=x_k\mid X_1=x_1,\ldots,X_{k-1}=x_{k-1}),
\end{aligned}
\]

khi các tiền tố trong điều kiện có xác suất dương. Nếu gặp tiền tố có xác suất 0, xác suất của cả dãy bằng 0 như đã giải thích.

Cách viết này hữu ích khi mô hình hóa:

- Chuỗi trạng thái hoặc chuỗi lựa chọn trong thuật toán.
- Một dãy ký tự hay token được sinh lần lượt.
- Các kết quả kiểm tra theo thứ tự.

Ví dụ, xác suất một dãy token cụ thể được sinh ra là tích các xác suất của từng token khi biết toàn bộ tiền tố đã có. Đây là một phân tích xác suất chung; không cần giả sử các token độc lập.

Muốn rút gọn điều kiện từ toàn bộ tiền tố xuống chỉ một trạng thái gần nhất, cần một giả định bổ sung thích hợp, chẳng hạn tính chất Markov trong mô hình chuỗi trạng thái. Quy tắc chuỗi tự nó không cho phép bỏ lịch sử.

Nếu chỉ quan tâm một phần đầu ra, có thể cần cộng xác suất của nhiều dãy hoàn chỉnh khác nhau. Nhân theo chuỗi tính xác suất **một lịch sử cụ thể**; biến cố gồm nhiều lịch sử thường còn cần phép cộng trên những lịch sử rời nhau.

## 11. Lưu ý khi tính bằng chương trình

Trong một chuỗi dài, tích nhiều số nhỏ có thể vượt quá khả năng biểu diễn chính xác của kiểu số đang dùng và bị làm tròn thành 0. Với các thừa số dương \(q_1,\ldots,q_n\), có thể lưu log-xác suất:

\[
\log P=\sum_{i=1}^{n}\log q_i.
\]

Trong đó:

\[
q_1=P(A_1),\qquad
q_k=P(A_k\mid A_1\cap\cdots\cap A_{k-1}).
\]

Nếu một thừa số xác định bằng 0, xác suất của lịch sử bằng 0; log-xác suất được biểu diễn theo quy ước bằng \(-\infty\). Cần xử lý trường hợp này trước khi cố tính các điều kiện trên một tiền tố xác suất 0.

Kỹ thuật số học không thay thế việc chọn đúng mô hình. Tính tích rất chính xác vẫn cho kết quả sai nếu đầu vào là các xác suất vô điều kiện bị dùng nhầm thành xác suất có điều kiện.

## 12. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Nhân các xác suất riêng khi chưa có độc lập | Bỏ qua sự phụ thuộc | Dùng xác suất có điều kiện theo tiền tố |
| Viết thừa số thứ ba chỉ điều kiện theo biến cố thứ hai | Bỏ mất thông tin của biến cố thứ nhất | Giữ toàn bộ tiền tố, trừ khi có giả định cho phép rút gọn |
| Đổi \(P(B\mid A)\) thành \(P(A\mid B)\) | Hai phạm vi điều kiện khác nhau | Tính xác suất chung rồi chia theo đúng điều kiện |
| Tiếp tục chia cho một tiền tố có xác suất 0 | Xác suất điều kiện không xác định theo tỉ số | Dùng bao hàm để kết luận xác suất giao đầy đủ bằng 0 |
| Cộng các nhánh ở nhiều tầng khác nhau | Có thể trộn biến cố bao hàm hoặc chồng lấn | Cộng những lịch sử kết thúc rời nhau |
| Coi xác suất nhánh là xác suất đạt tới nút | Thiếu xác suất của tiền tố | Nhân toàn bộ các cạnh trên đường từ gốc |
| Coi độc lập từng đôi là độc lập đồng thời | Bỏ sót phụ thuộc nhiều biến | Kiểm tra điều kiện của cả họ biến cố |
| Coi thứ tự phân tích là quan hệ nhân quả | Quy tắc chuỗi chỉ là đẳng thức xác suất | Phân biệt thông tin điều kiện với nguyên nhân |

## 13. Bài tập tự kiểm tra

### Bài 1: Một chuỗi ba điều kiện

Biết \(P(A)=0.6\), \(P(B\mid A)=0.4\), \(P(C\mid A\cap B)=0.5\). Tính xác suất cả ba biến cố.

**Lời giải:**

\[
P(A\cap B\cap C)=0.6\cdot0.4\cdot0.5=0.12.
\]

### Bài 2: Lấy không hoàn lại

Có 6 thẻ phân biệt, gồm 3 thẻ chẵn và 3 thẻ lẻ. Lấy đều hai thẻ theo thứ tự, không hoàn lại. Tính xác suất cả hai thẻ chẵn.

**Lời giải:**

\[
P(\text{cả hai chẵn})=\frac36\cdot\frac25=\frac15.
\]

Sau khi đã lấy một thẻ chẵn, chỉ còn 2 thẻ chẵn trong tổng số 5 thẻ.

### Bài 3: Tiền tố bằng 0

Biết \(P(A)=0.5\), \(P(B\mid A)=0\). Có cần biết \(P(C\mid A\cap B)\) để tính \(P(A\cap B\cap C)\) không?

**Lời giải:** Không. \(P(A\cap B)=0\), nên giao ba là tập con của một biến cố xác suất 0 và cũng có xác suất 0. Xác suất điều kiện được hỏi không xác định theo công thức tỉ số.

### Bài 4: Một quy trình dừng sớm

Ba bước có xác suất đạt lần lượt là 0.9, 0.8 khi đã qua bước đầu, và 0.95 khi đã qua hai bước đầu. Tính xác suất hoàn thành và xác suất thất bại ở từng bước.

**Lời giải:** Xác suất hoàn thành là:

\[
0.9\cdot0.8\cdot0.95=0.684.
\]

Xác suất thất bại ở bước 1, 2, 3 lần lượt là:

\[
0.1,\qquad0.9\cdot0.2=0.18,
\qquad0.9\cdot0.8\cdot0.05=0.036.
\]

Tổng thất bại là 0.316, bằng \(1-0.684\).

### Bài 5: Đổi hướng điều kiện

Cho \(P(A)=0.5\), \(P(B\mid A)=0.6\), \(P(B)=0.4\). Tính \(P(A\mid B)\).

**Lời giải:** Trước hết \(P(A\cap B)=0.5\cdot0.6=0.3\). Sau đó:

\[
P(A\mid B)=\frac{0.3}{0.4}=0.75.
\]

### Bài 6: Có được bỏ lịch sử không?

Một người viết:

\[
P(A\cap B\cap C)=P(A)P(B\mid A)P(C\mid B).
\]

Công thức này có luôn đúng không?

**Lời giải:** Không. Thừa số tổng quát phải là \(P(C\mid A\cap B)\). Trong ví dụ hai lần tung đồng xu với A là lần đầu ngửa, B là lần sau ngửa, C là hai lần giống nhau, ta có \(P(C\mid B)=1/2\) nhưng \(P(C\mid A\cap B)=1\). Công thức viết sai sẽ cho \(1/8\) thay vì \(1/4\).

## 14. Các điểm cần ghi nhớ

Công thức nhân xuất phát từ định nghĩa xác suất có điều kiện. Quy tắc chuỗi mở rộng nó bằng cách nhân xác suất của từng bước với điều kiện toàn bộ tiền tố đã xảy ra. Sự phụ thuộc được giữ trong những điều kiện đó, nên không cần giả định độc lập để dùng công thức tổng quát.

Trên cây xác suất, nhân dọc một đường và cộng các đường kết thúc rời nhau. Khi một tiền tố có xác suất 0, toàn bộ lịch sử chứa tiền tố đó có xác suất 0; không tiếp tục dùng công thức chia cho 0.

Việc rút gọn các điều kiện cần một căn cứ riêng như độc lập đồng thời hoặc giả định về cấu trúc phụ thuộc. Giữ rõ những điều kiện này giúp lập luận đúng về quy trình nhiều bước, thử lại, chuỗi dữ liệu và hành vi của thuật toán ngẫu nhiên.