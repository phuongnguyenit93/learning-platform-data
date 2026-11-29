# Xác suất của hợp, giao và biến cố đối

Biết xác suất xảy ra lỗi A và xác suất xảy ra lỗi B chưa đủ để biết xác suất hệ thống gặp ít nhất một trong hai lỗi. Ta còn phải biết hai loại lỗi có thể cùng xảy ra bao nhiêu. Tương tự, xác suất hai điều kiện cùng đúng không phải lúc nào cũng bằng tích hai xác suất riêng lẻ.

Bài học trình bày ba phép tính nền tảng:

- **Hợp:** xác suất ít nhất một biến cố xảy ra.
- **Giao:** xác suất các biến cố cùng xảy ra.
- **Biến cố đối:** xác suất một biến cố không xảy ra.

Mục tiêu không chỉ là nhớ công thức, mà còn giải thích vì sao công thức đúng, nhận diện giả thiết và kiểm tra xem kết quả có nhất quán với mô hình hay không.

## 1. Thiết lập ngôn ngữ của bài toán

Gọi \(\Omega\) là không gian mẫu của một phép thử. Một biến cố \(A\) là tập các kết quả làm điều kiện đang xét xảy ra. Các biến cố được dùng trong cùng một phép tính phải thuộc cùng một mô hình xác suất.

Với hai biến cố \(A,B\):

| Ký hiệu | Diễn giải |
|---|---|
| \(A\cup B\) | Ít nhất một trong \(A,B\) xảy ra, có thể cả hai |
| \(A\cap B\) | Cả \(A\) và \(B\) cùng xảy ra |
| \(A^c=\Omega\setminus A\) | \(A\) không xảy ra |
| \(A\setminus B\) | \(A\) xảy ra nhưng \(B\) không xảy ra |

Xác suất \(P(A)\) là một số trong đoạn \([0,1]\). Hai tính chất cơ bản dùng xuyên suốt là:

\[
P(\Omega)=1,
\]

và nếu các biến cố rời nhau thì xác suất của hợp bằng tổng các xác suất. Ngoài ra, \(P(\varnothing)=0\).

Trong một không gian mẫu hữu hạn có các kết quả đồng khả năng:

\[
P(A)=\frac{|A|}{|\Omega|}.
\]

Công thức đếm này cần giả thiết đồng khả năng. Các công thức về hợp và biến cố đối bên dưới không cần giả thiết đó.

## 2. Biến cố đối và công thức bù

Hai biến cố \(A\) và \(A^c\) thỏa mãn:

\[
A\cap A^c=\varnothing,
\qquad
A\cup A^c=\Omega.
\]

Vì chúng rời nhau và phủ toàn bộ không gian mẫu:

\[
P(A)+P(A^c)=P(\Omega)=1.
\]

Do đó:

\[
\boxed{P(A^c)=1-P(A).}
\]

Nếu một thuật toán có xác suất trả về kết quả đúng là \(0{,}97\), và mô hình đã phân loại đầy đủ mọi kết quả thành đúng hoặc không đúng, xác suất không trả về kết quả đúng là \(0{,}03\).

Điều kiện “phân loại đầy đủ” có ý nghĩa thực tế. Nếu thuật toán còn có thể không kết thúc hoặc không trả về kết quả, phải xác định những kết quả đó thuộc nhóm nào. Không được tự coi “không đúng” chỉ là một kiểu lỗi cụ thể mà bỏ sót các khả năng còn lại.

### 2.1. Khi nào nên dùng biến cố đối?

Cách bù đặc biệt thuận tiện khi biến cố được hỏi có nhiều trường hợp, còn phần đối chỉ có ít trường hợp.

Ví dụ, chọn đều một chuỗi gồm \(n\) bit trong \(\{0,1\}^n\). Có \(2^n\) chuỗi đồng khả năng. Gọi \(A\) là biến cố “chuỗi có ít nhất một bit 1”.

Phần đối \(A^c\) chỉ chứa chuỗi toàn bit 0, nên

\[
P(A)=1-\frac{1}{2^n}.
\]

Nếu đếm trực tiếp, ta phải gộp các trường hợp có một, hai, ba hoặc nhiều bit 1. Phần đối gom tất cả điều cần loại trừ thành một trường hợp duy nhất.

### 2.2. Hai kiểu phủ định cần phân biệt

Theo định luật De Morgan:

\[
(A\cup B)^c=A^c\cap B^c,
\]

\[
(A\cap B)^c=A^c\cup B^c.
\]

Vì vậy:

\[
P(\text{không biến cố nào xảy ra})
=1-P(A\cup B),
\]

\[
P(\text{không phải cả hai cùng xảy ra})
=1-P(A\cap B).
\]

“Không biến cố nào” và “không phải cả hai” là hai câu khác nhau. Câu thứ hai vẫn bao gồm trường hợp chỉ một biến cố xảy ra.

## 3. Hợp của hai biến cố: công thức cộng tổng quát

Với hai biến cố bất kỳ:

\[
\boxed{
P(A\cup B)=P(A)+P(B)-P(A\cap B).
}
\]

Đây là công thức cộng xác suất có hiệu chỉnh phần chồng lấn.

### 3.1. Vì sao phải trừ phần giao?

Khi cộng \(P(A)\) và \(P(B)\):

- Kết quả chỉ thuộc \(A\) được tính một lần.
- Kết quả chỉ thuộc \(B\) được tính một lần.
- Kết quả thuộc cả \(A,B\) được tính hai lần.

Trong hợp, mỗi kết quả chỉ được tính một lần. Vì vậy phải trừ đi một lần xác suất phần giao.

Có thể chứng minh bằng cách phân chia thành các phần rời nhau:

\[
A\cup B=(A\setminus B)\cup B,
\]

\[
A=(A\setminus B)\cup(A\cap B).
\]

Từ tính cộng trên các phần rời nhau:

\[
P(A\cup B)=P(A\setminus B)+P(B),
\]

\[
P(A\setminus B)=P(A)-P(A\cap B).
\]

Thay biểu thức thứ hai vào biểu thức thứ nhất cho công thức cần chứng minh.

### 3.2. Trường hợp hai biến cố xung khắc

Nếu \(A\cap B=\varnothing\), hai biến cố không thể cùng xảy ra, nên

\[
\boxed{P(A\cup B)=P(A)+P(B).}
\]

Ví dụ, gieo một xúc xắc công bằng. Biến cố “ra 1” và “ra 6” xung khắc. Xác suất ra 1 hoặc ra 6 là

\[
\frac16+\frac16=\frac13.
\]

Không được bỏ phần giao chỉ vì tên hai biến cố khác nhau. Hai loại cảnh báo khác tên vẫn có thể xuất hiện trong cùng một lần xử lý.

## 4. Ví dụ có chồng lấn: không được cộng trực tiếp

Gieo một xúc xắc công bằng, đặt:

\[
A=\{2,4,6\}:\text{ ra số chẵn},
\]

\[
B=\{4,5,6\}:\text{ ra số ít nhất bằng 4}.
\]

Ta có:

\[
P(A)=\frac12,
\qquad
P(B)=\frac12,
\]

\[
A\cap B=\{4,6\},
\qquad
P(A\cap B)=\frac13.
\]

Vì vậy:

\[
P(A\cup B)
=\frac12+\frac12-\frac13
=\frac23.
\]

Hợp thực tế là \(\{2,4,5,6\}\), có bốn trong sáu kết quả, xác nhận đáp án \(2/3\).

Nếu cộng trực tiếp \(1/2+1/2=1\), ta đã tính thừa phần \(\{4,6\}\) một lần và kết luận sai rằng biến cố chắc chắn xảy ra.

Xác suất không biến cố nào xảy ra là

\[
P(A^c\cap B^c)
=1-\frac23
=\frac13.
\]

Hai kết quả còn lại là \(1,3\).

## 5. Giao: hai xác suất riêng chưa xác định xác suất đồng thời

Giả sử chỉ biết

\[
P(A)=0{,}6,
\qquad
P(B)=0{,}5.
\]

Ta chưa thể kết luận \(P(A\cap B)=0{,}3\). Hai biến cố có thể chồng lấn ít hoặc nhiều, tùy quan hệ giữa chúng.

Ví dụ, trên tập \(\{1,2,\ldots,10\}\) đồng khả năng, chọn

\[
A=\{1,2,3,4,5,6\}.
\]

Có thể chọn:

\[
B_1=\{1,2,3,4,5\},
\]

khi đó \(P(B_1)=0{,}5\), nhưng

\[
P(A\cap B_1)=0{,}5.
\]

Cũng có thể chọn:

\[
B_2=\{6,7,8,9,10\},
\]

khi đó \(P(B_2)=0{,}5\), nhưng

\[
P(A\cap B_2)=0{,}1.
\]

Cùng hai xác suất riêng \(0{,}6\) và \(0{,}5\), xác suất giao vẫn có thể khác nhau. Muốn tính giao chính xác, phải có thêm thông tin về quan hệ đồng thời.

## 6. Công thức giao bằng xác suất có điều kiện

Khi \(P(A)>0\), xác suất của \(B\) khi đã biết \(A\) xảy ra được định nghĩa bởi

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}.
\]

Chuyển vế cho ta quy tắc nhân tổng quát:

\[
\boxed{P(A\cap B)=P(A)P(B\mid A).}
\]

Nếu \(P(B)>0\), cũng có:

\[
\boxed{P(A\cap B)=P(B)P(A\mid B).}
\]

Công thức cho biết xác suất hai điều kiện cùng đúng có thể tính bằng xác suất điều kiện đầu, nhân với xác suất điều kiện tiếp theo trong phạm vi đã thỏa điều kiện đầu.

### 6.1. Ví dụ lấy mẫu không hoàn lại

Một hộp có 3 thẻ đỏ và 2 thẻ xanh. Rút lần lượt hai thẻ, không hoàn lại. Gọi:

- \(A\): thẻ thứ nhất đỏ.
- \(B\): thẻ thứ hai đỏ.

Ta có

\[
P(A)=\frac35.
\]

Khi \(A\) đã xảy ra, trong hộp còn 2 thẻ đỏ trên tổng 4 thẻ:

\[
P(B\mid A)=\frac24.
\]

Vì vậy:

\[
P(A\cap B)=\frac35\cdot\frac24=\frac3{10}.
\]

Không thể dùng \((3/5)^2\): lần rút trước đã làm thay đổi thành phần hộp, nên điều kiện cho lần sau khác đi.

### 6.2. Trường hợp xác suất điều kiện không được định nghĩa theo tỷ số

Nếu \(P(A)=0\), tỷ số định nghĩa \(P(B\mid A)\) ở trên có mẫu bằng không. Không được áp dụng công thức như một phép tính số thông thường.

Tuy nhiên, vì \(A\cap B\subseteq A\), tính đơn điệu cho ngay

\[
P(A\cap B)=0.
\]

Trong phạm vi bài học cơ sở, có thể xử lý trường hợp này trực tiếp bằng quan hệ bao hàm.

## 7. Khi nào được nhân hai xác suất riêng?

Hai biến cố \(A,B\) **độc lập** khi

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

Nếu \(P(A)>0\), điều này tương đương với

\[
P(B\mid A)=P(B).
\]

Nghĩa là việc biết \(A\) đã xảy ra không làm thay đổi xác suất của \(B\).

Ví dụ, gieo hai đồng xu công bằng và độc lập. Gọi \(A\) là đồng thứ nhất ngửa, \(B\) là đồng thứ hai ngửa. Khi đó

\[
P(A\cap B)=\frac12\cdot\frac12=\frac14.
\]

Vì giao có xác suất \(1/4\), xác suất có ít nhất một đồng ngửa là

\[
P(A\cup B)
=\frac12+\frac12-\frac14
=\frac34.
\]

Cũng có thể lấy phần bù: không đồng nào ngửa nghĩa là cả hai đều sấp, xác suất \(1/4\), nên kết quả là \(1-1/4=3/4\).

### 7.1. Xung khắc và độc lập khác nhau

| Quan hệ | Điều kiện | Ý nghĩa |
|---|---|---|
| Xung khắc | \(A\cap B=\varnothing\) | Không thể cùng xảy ra |
| Độc lập | \(P(A\cap B)=P(A)P(B)\) | Xác suất đồng thời bằng tích xác suất riêng |

Nếu hai biến cố xung khắc đều có xác suất dương, chúng không độc lập. Thật vậy:

\[
P(A\cap B)=0,
\qquad
P(A)P(B)>0.
\]

Biết một biến cố xảy ra sẽ loại trừ biến cố kia, nên đây là một dạng phụ thuộc rõ rệt.

Với hai biến cố độc lập, công thức hợp trở thành:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A)P(B).}
\]

Không dùng công thức rút gọn này nếu chưa có căn cứ cho độc lập.

## 8. Bốn vùng rời nhau giúp tính và kiểm tra mọi trường hợp

Hai biến cố chia không gian mẫu thành bốn vùng:

\[
A\cap B,\quad
A\cap B^c,\quad
A^c\cap B,\quad
A^c\cap B^c.
\]

Các vùng rời nhau từng đôi và hợp bằng \(\Omega\); một số vùng có thể rỗng.

Đặt

\[
p=P(A),\qquad q=P(B),\qquad r=P(A\cap B).
\]

Ta được bảng:

| Trường hợp | Xác suất |
|---|---:|
| Cả hai xảy ra | \(r\) |
| Chỉ \(A\) xảy ra | \(p-r\) |
| Chỉ \(B\) xảy ra | \(q-r\) |
| Không biến cố nào xảy ra | \(1-p-q+r\) |

Tổng bốn giá trị bằng \(1\). Từ bảng:

\[
P(\text{ít nhất một})=p+q-r,
\]

\[
P(\text{đúng một})=p+q-2r,
\]

\[
P(\text{nhiều nhất một})=1-r.
\]

“Đúng một” không bao gồm trường hợp không có biến cố nào, còn “nhiều nhất một” thì có.

## 9. Ví dụ dữ liệu yêu cầu: xác suất trong một tập bản ghi

Giả sử chọn đều một bản ghi trong tập 1.000 yêu cầu đã được phân loại đầy đủ. Gọi:

- \(A\): trong quá trình xử lý yêu cầu có ghi nhận hết thời gian chờ.
- \(B\): yêu cầu có thực hiện thử lại.

Dữ liệu cho biết:

\[
|A|=80,\qquad |B|=150,\qquad |A\cap B|=50.
\]

Các xác suất dưới đây là xác suất khi chọn đều trong tập bản ghi này. Chúng không tự động là xác suất chính xác của mọi yêu cầu trong tương lai.

### 9.1. Ít nhất một trong hai dấu hiệu

\[
P(A\cup B)
=\frac{80+150-50}{1000}
=0{,}18.
\]

Nếu cộng trực tiếp \(80+150=230\), ta đã đếm hai lần 50 bản ghi có cả hai dấu hiệu.

### 9.2. Đúng một dấu hiệu

Chỉ có hết thời gian chờ:

\[
|A\setminus B|=80-50=30.
\]

Chỉ có thử lại:

\[
|B\setminus A|=150-50=100.
\]

Xác suất có đúng một dấu hiệu:

\[
\frac{30+100}{1000}=0{,}13.
\]

### 9.3. Không có dấu hiệu nào

\[
P(A^c\cap B^c)=1-0{,}18=0{,}82.
\]

Bảng đầy đủ:

| | Có thử lại \(B\) | Không thử lại \(B^c\) | Tổng |
|---|---:|---:|---:|
| Có hết thời gian chờ \(A\) | 50 | 30 | 80 |
| Không hết thời gian chờ \(A^c\) | 100 | 820 | 920 |
| Tổng | 150 | 850 | 1000 |

Bảng vừa giúp tính giao, hợp và phần đối, vừa cung cấp một cách kiểm tra dữ liệu: mọi ô phải không âm và tổng phải đúng.

## 10. Khi thiếu thông tin: dùng cận thay vì tự giả định độc lập

Vì giao nằm trong từng biến cố:

\[
P(A\cap B)\le\min(P(A),P(B)).
\]

Mặt khác, từ

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)\le1,
\]

suy ra

\[
P(A\cap B)\ge P(A)+P(B)-1.
\]

Kết hợp với tính không âm:

\[
\boxed{
\max(0,P(A)+P(B)-1)
\le P(A\cap B)
\le\min(P(A),P(B)).
}
\]

Tương ứng với hợp:

\[
\boxed{
\max(P(A),P(B))
\le P(A\cup B)
\le\min(1,P(A)+P(B)).
}
\]

Ví dụ, nếu chỉ biết \(P(A)=0{,}7\), \(P(B)=0{,}6\), thì:

\[
0{,}3\le P(A\cap B)\le0{,}6,
\]

\[
0{,}7\le P(A\cup B)\le1.
\]

Không có đủ dữ kiện để chọn một giá trị duy nhất. Trả lời bằng khoảng là phản ánh đúng thông tin hiện có.

Nếu ai đó đề xuất thêm \(P(A\cap B)=0{,}1\), bộ dữ liệu xác suất đó không thể cùng đúng: xác suất không biến cố nào sẽ là

\[
1-0{,}7-0{,}6+0{,}1=-0{,}2,
\]

vi phạm tính không âm.

## 11. Hợp của ba biến cố và nguyên lý bao hàm–loại trừ

Với ba biến cố:

\[
\begin{aligned}
P(A\cup B\cup C)
={}&P(A)+P(B)+P(C)\\
&-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&+P(A\cap B\cap C).
\end{aligned}
\]

Lý do các dấu luân phiên:

1. Cộng các xác suất riêng sẽ đếm trùng vùng giao.
2. Trừ các giao đôi sửa việc đếm trùng, nhưng trừ quá mức vùng thuộc cả ba.
3. Cộng lại giao ba để mỗi kết quả cuối cùng được tính đúng một lần.

Nếu một kết quả thuộc cả ba biến cố, nó được tính \(3-3+1=1\) lần.

### Ví dụ

Giả sử:

\[
P(A)=0{,}4,\quad P(B)=0{,}3,\quad P(C)=0{,}2,
\]

\[
P(A\cap B)=0{,}1,\quad
P(A\cap C)=0{,}08,\quad
P(B\cap C)=0{,}05,
\]

\[
P(A\cap B\cap C)=0{,}02.
\]

Khi đó:

\[
P(A\cup B\cup C)
=0{,}4+0{,}3+0{,}2-0{,}1-0{,}08-0{,}05+0{,}02
=0{,}69.
\]

Xác suất không biến cố nào xảy ra là \(1-0{,}69=0{,}31\).

Với nhiều biến cố, nguyên lý bao hàm–loại trừ tiếp tục bằng cách cộng các giao một biến cố, trừ các giao hai biến cố, cộng các giao ba biến cố và luân phiên như vậy. Số hạng có thể tăng nhanh; phần đối hoặc các cận có thể thuận tiện hơn khi bài toán không cho đủ thông tin giao.

## 12. Cận hợp: một đánh giá không cần độc lập

Với một họ hữu hạn biến cố \(A_1,\ldots,A_n\):

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}P(A_i).
}
\]

Cận này cũng áp dụng cho họ biến cố đếm được. Nó thường được gọi là cận hợp.

Với hai biến cố, công thức cộng cho thấy ngay:

\[
P(A\cup B)
=P(A)+P(B)-P(A\cap B)
\le P(A)+P(B).
\]

Trường hợp hữu hạn nhiều biến cố có thể suy ra bằng quy nạp theo số biến cố.

### Ví dụ trong phân tích thuật toán

Giả sử một thuật toán có \(n\) tình huống có thể gây lỗi. Với mỗi \(i\), xác suất lỗi loại \(i\) không vượt quá \(\varepsilon/n\). Khi đó:

\[
P(\text{có ít nhất một lỗi})
\le\sum_{i=1}^{n}\frac{\varepsilon}{n}
=\varepsilon.
\]

Không cần giả sử các loại lỗi độc lập. Chúng có thể cùng xảy ra hoặc phụ thuộc lẫn nhau.

Cận hợp đưa ra giới hạn trên, không nhất thiết là xác suất chính xác. Nếu tổng vượt \(1\), ta vẫn có giới hạn \(P(\text{ít nhất một})\le1\), nên dùng cận nhỏ hơn giữa \(1\) và tổng.

## 13. Biến cố đối với nhiều phép thử độc lập

Giả sử \(A_i\) là biến cố thành phần thứ \(i\) bị hỏng. Muốn tính xác suất ít nhất một thành phần bị hỏng:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
=1-P\left(\bigcap_{i=1}^{n}A_i^c\right).
\]

Đẳng thức này luôn đúng. Nếu các biến cố \(A_1,\ldots,A_n\) **độc lập đồng thời**, và \(P(A_i)=q_i\), ta có thêm:

\[
P\left(\bigcap_{i=1}^{n}A_i^c\right)
=\prod_{i=1}^{n}(1-q_i),
\]

nên

\[
\boxed{
P(\text{ít nhất một thành phần hỏng})
=1-\prod_{i=1}^{n}(1-q_i).
}
\]

Nếu mọi thành phần có cùng xác suất hỏng \(q\), công thức trở thành

\[
1-(1-q)^n.
\]

Ví dụ, ba thành phần độc lập, mỗi thành phần có xác suất hỏng \(0{,}02\):

\[
P(\text{ít nhất một hỏng})
=1-0{,}98^3
=0{,}058808.
\]

Cận hợp cho \(3\times0{,}02=0{,}06\), hơi lớn hơn giá trị chính xác.

Nếu các thành phần dùng chung nguồn điện hoặc phụ thuộc cùng một điều kiện môi trường, giả thiết độc lập phải được xem xét theo mô hình. Khi chưa có thông tin phụ thuộc, cận hợp vẫn dùng được nhưng công thức tích không được tự động áp dụng.

Với từ ba biến cố trở lên, độc lập từng đôi không đủ để kết luận xác suất giao của tất cả bằng tích. Công thức tích cho cả họ đòi hỏi dạng độc lập phù hợp cho toàn bộ các biến cố đang kết hợp.

## 14. Một quy trình giải bài có thể kiểm tra

### Bước 1: xác định phép thử và cùng một không gian mẫu

Đang chọn một yêu cầu, một người dùng, một chuỗi bit hay một lần chạy thuật toán? Nếu hai xác suất được tính trên hai đối tượng lấy mẫu khác nhau, không được đưa thẳng vào công thức hợp và giao như thể chúng cùng một mô hình.

### Bước 2: chuyển câu hỏi thành ký hiệu

- “Ít nhất một”: hợp.
- “Cả hai”: giao.
- “Không”: phần đối.
- “Đúng một”: hai phần riêng, loại bỏ giao.

### Bước 3: ghi dữ kiện và giả thiết riêng biệt

Phân biệt số xác suất đã biết với giả thiết như công bằng, độc lập, không hoàn lại hoặc xung khắc. Không dùng một giả thiết chỉ vì nó giúp phép tính thuận tiện.

### Bước 4: chọn công thức

Hợp dùng công thức cộng; giao dùng dữ liệu đồng thời, xác suất có điều kiện hoặc tính độc lập khi đã có căn cứ; phần đối dùng công thức bù. Khi thiếu dữ kiện, dùng cận hoặc nêu rõ chưa xác định được một giá trị duy nhất.

### Bước 5: kiểm tra kết quả

Mọi xác suất phải nằm trong \([0,1]\). Giao không vượt từng biến cố; hợp không nhỏ hơn từng biến cố; bốn vùng của hai biến cố phải có xác suất không âm và tổng bằng \(1\).

Các phép kiểm tra này không thay thế chứng minh, nhưng có thể phát hiện nhanh lỗi số học hoặc một bộ dữ kiện mâu thuẫn.

## 15. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách sửa |
|---|---|---|
| \(P(A\cup B)=P(A)+P(B)\) với mọi \(A,B\) | Bỏ qua chồng lấn | Trừ \(P(A\cap B)\); chỉ rút gọn khi phần giao có xác suất bằng 0 |
| \(P(A\cap B)=P(A)P(B)\) trong mọi tình huống | Tự giả sử độc lập | Dùng dữ liệu giao hoặc xác suất có điều kiện |
| Nhầm xung khắc với độc lập | Trộn tính chất tập hợp với quan hệ xác suất | Viết rõ \(A\cap B=\varnothing\) hay \(P(A\cap B)=P(A)P(B)\) |
| “Không cả hai” được hiểu thành “không cái nào” | Phủ định sai phép kết hợp | Dùng De Morgan trước khi tính |
| Lấy số kết quả thuận lợi chia tổng kết quả khi không đồng khả năng | Bỏ sót mô hình xác suất | Cộng xác suất từng kết quả hoặc dùng thông tin phân phối |
| Tính ra xác suất âm hoặc lớn hơn 1 | Số học sai hoặc dữ kiện mâu thuẫn | Kiểm tra cận và các ô trong bảng hai biến cố |
| Coi một cận trên là giá trị chính xác | Đồng nhất đánh giá với đẳng thức | Giữ dấu bất đẳng thức trong kết luận |

Tập rỗng luôn có xác suất \(0\), nhưng một biến cố xác suất \(0\) không nhất thiết rỗng trong mọi mô hình. Tương tự, xác suất bằng \(1\) không luôn đồng nghĩa biến cố bằng toàn bộ \(\Omega\). Trong mô hình hữu hạn mà mọi kết quả có xác suất dương, hai sự tương ứng đó đúng; cần chú ý phạm vi khi khái quát.

## 16. Bài tập tự kiểm tra

### Bài 1: công thức hợp và phần đối

Cho \(P(A)=0{,}45\), \(P(B)=0{,}35\), \(P(A\cap B)=0{,}15\). Tính xác suất ít nhất một xảy ra và không biến cố nào xảy ra.

**Gợi ý lời giải:** Hợp bằng \(0{,}45+0{,}35-0{,}15=0{,}65\). Không biến cố nào bằng \(1-0{,}65=0{,}35\).

### Bài 2: đúng một khác ít nhất một

Với dữ kiện Bài 1, xác suất đúng một biến cố xảy ra bằng bao nhiêu?

**Gợi ý lời giải:** \(0{,}45+0{,}35-2\times0{,}15=0{,}50\). Có thể kiểm tra bằng cách cộng hai vùng riêng \(0{,}30+0{,}20\).

### Bài 3: nhận diện thiếu dữ kiện

Chỉ biết \(P(A)=0{,}8\), \(P(B)=0{,}7\). Có thể khẳng định xác suất cả hai bằng \(0{,}56\) không? Hãy tìm khoảng giá trị có thể có của giao.

**Gợi ý lời giải:** Không thể khẳng định nếu chưa biết độc lập. Giao nằm trong đoạn \([0{,}5,0{,}7]\).

### Bài 4: rút thẻ không hoàn lại

Có 4 thẻ đỏ và 3 thẻ xanh. Rút hai thẻ không hoàn lại. Tính xác suất cả hai đều xanh.

**Gợi ý lời giải:** \((3/7)(2/6)=1/7\). Xác suất xanh ở lượt thứ hai khi lượt đầu đã xanh là \(2/6\), không phải \(3/7\).

### Bài 5: dùng biến cố đối

Gieo độc lập một đồng xu công bằng bốn lần. Tính xác suất có ít nhất một lần ngửa.

**Gợi ý lời giải:** Phần đối là cả bốn lần đều sấp, có xác suất \((1/2)^4=1/16\). Đáp án là \(15/16\).

### Bài 6: cận lỗi không cần độc lập

Một quá trình có năm bước. Mỗi bước có xác suất lỗi không vượt quá \(0{,}01\), nhưng chưa biết quan hệ phụ thuộc giữa các lỗi. Có thể bảo đảm xác suất có ít nhất một lỗi không vượt quá bao nhiêu?

**Gợi ý lời giải:** Cận hợp cho \(5\times0{,}01=0{,}05\). Không có căn cứ để khẳng định giá trị chính xác là \(1-0{,}99^5\).

## 17. Những điều cần nắm vững

Biến cố đối cho công thức \(1-P(A)\). Hợp hai biến cố đòi hỏi cộng các xác suất riêng rồi trừ phần giao. Giao cần thông tin đồng thời; quy tắc nhân tổng quát dùng xác suất có điều kiện, còn tích các xác suất riêng cần độc lập.

Một cách giải đáng tin cậy phải gắn mỗi công thức với giả thiết của nó. Khi dữ kiện chưa đủ, các cận và bảng phân chia không gian mẫu giúp đưa ra kết luận đúng mức, đồng thời làm rõ thông tin nào còn thiếu để tính chính xác.
