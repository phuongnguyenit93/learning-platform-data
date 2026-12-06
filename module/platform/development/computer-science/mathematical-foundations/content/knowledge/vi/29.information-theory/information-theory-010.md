# Khoảng cách Hamming và ý tưởng phát hiện, sửa lỗi

Khi dữ liệu được lưu trữ hoặc truyền qua một kênh không hoàn hảo, một số bit có thể bị lật: bit 0 thành 1 hoặc bit 1 thành 0. Nếu chỉ gửi chuỗi bit gốc, bên nhận thường không biết dữ liệu đã bị thay đổi ở vị trí nào. Một cách tăng độ tin cậy là thêm các bit dư theo một quy tắc có cấu trúc, để những chuỗi hợp lệ có thể phân biệt với chuỗi bị lỗi.

**Khoảng cách Hamming** đo số vị trí khác nhau giữa hai chuỗi có cùng độ dài. Trong lý thuyết mã, khoảng cách nhỏ nhất giữa hai từ mã hợp lệ quyết định hệ thống có thể phát hiện hoặc sửa được bao nhiêu lỗi bit. Từ một ý tưởng hình học đơn giản, ta xây dựng được mã chẵn lẻ, mã lặp, mã Hamming và các phương pháp giải mã.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối cấu trúc rời rạc, đại số nhị phân và xác suất lỗi với khả năng bảo đảm tính đúng đắn của dữ liệu trong máy tính và mạng truyền thông.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tính khoảng cách Hamming giữa hai chuỗi cùng độ dài.
- Giải thích khoảng cách Hamming như một metric trên không gian chuỗi.
- Định nghĩa mã, từ mã và khoảng cách Hamming tối thiểu.
- Chứng minh một mã có khoảng cách tối thiểu d phát hiện được tối đa d−1 lỗi.
- Chứng minh mã đó sửa được tối đa \(\lfloor(d-1)/2\rfloor\) lỗi.
- Phân biệt phát hiện lỗi, sửa lỗi và xử lý vị trí bị xóa (erasure).
- Giải thích giải mã láng giềng gần nhất bằng các quả cầu Hamming.
- Phân tích mã chẵn lẻ, mã lặp và mã Hamming (7,4).
- Dùng ma trận kiểm tra chẵn lẻ và syndrome để định vị một lỗi bit.
- Nhận biết sự đánh đổi giữa số bit dư, khả năng sửa lỗi và tốc độ mã.

## 1. Vì sao cần phát hiện và sửa lỗi?

Trong hệ thống số, dữ liệu thường được biểu diễn bằng chuỗi bit. Khi truyền qua kênh nhiễu hoặc lưu trên thiết bị có lỗi, một hay nhiều bit có thể thay đổi.

Ví dụ, bên gửi muốn truyền:

\[
1011001
\]

nhưng bên nhận thu được:

\[
1001001
\]

Hai chuỗi khác nhau ở vị trí thứ ba. Nếu không có thông tin dư hoặc quy tắc kiểm tra, bên nhận có thể không biết chuỗi đã bị thay đổi.

Các kỹ thuật mã hóa kiểm soát lỗi bổ sung cấu trúc vào dữ liệu:

- **Phát hiện lỗi (error detection):** nhận biết chuỗi nhận được không phải một từ mã hợp lệ.
- **Sửa lỗi (error correction):** xác định và khôi phục từ mã đã gửi, trong một giới hạn số lỗi được bảo đảm.
- **Erasure:** bên nhận biết rõ vị trí một ký hiệu bị mất hoặc không đọc được, dù không biết ký hiệu ban đầu là gì.

Phát hiện lỗi thường cần ít bit dư hơn sửa lỗi. Một hệ thống có thể chỉ phát hiện lỗi rồi yêu cầu truyền lại; hệ thống khác có thể tự sửa lỗi mà không cần truyền lại.

## 2. Khoảng cách Hamming

### 2.1. Định nghĩa

Với hai chuỗi x và y có cùng độ dài n trên cùng một bảng ký hiệu, **khoảng cách Hamming** \(d_H(x,y)\) là số vị trí mà hai chuỗi có ký hiệu khác nhau:

\[
\boxed{
d_H(x,y)=
\left|\{i:x_i\ne y_i,\ 1\leq i\leq n\}\right|
}
\]

Ví dụ:

\[
x=101101,\qquad y=100001
\]

Hai chuỗi khác nhau tại vị trí thứ ba và thứ tư, nên:

\[
d_H(x,y)=2
\]

Khoảng cách Hamming là số phép thay thế ký hiệu tối thiểu cần thực hiện để biến chuỗi này thành chuỗi kia.

### 2.2. Ví dụ tính khoảng cách

| Chuỗi x | Chuỗi y | Vị trí khác nhau | \(d_H(x,y)\) |
|---|---|---|---:|
| 0000 | 0000 | Không có | 0 |
| 0000 | 0100 | 2 | 1 |
| 10101 | 00111 | 1, 4 | 2 |
| 111000 | 000111 | 1, 2, 3, 4, 5, 6 | 6 |

Hai chuỗi giống nhau có khoảng cách 0. Mỗi vị trí khác nhau đóng góp đúng 1 vào khoảng cách, bất kể giá trị ký hiệu là gì.

### 2.3. Khoảng cách Hamming và trọng số Hamming

**Trọng số Hamming** của chuỗi nhị phân x là số bit 1 trong x, ký hiệu \(w_H(x)\).

Ví dụ:

\[
w_H(101101)=4
\]

Với chuỗi nhị phân, nếu \(0^n\) là chuỗi gồm n bit 0 thì:

\[
\boxed{d_H(x,y)=w_H(x\oplus y)}
\]

Trong đó \(\oplus\) là phép XOR theo từng bit. XOR cho kết quả 1 đúng tại các vị trí hai bit khác nhau.

Đặc biệt:

\[
d_H(x,0^n)=w_H(x)
\]

### 2.4. Khoảng cách Hamming là một metric

Khoảng cách Hamming thỏa bốn tính chất:

1. **Không âm:** \(d_H(x,y)\geq0\).
2. **Đồng nhất:** \(d_H(x,y)=0\) khi và chỉ khi \(x=y\).
3. **Đối xứng:** \(d_H(x,y)=d_H(y,x)\).
4. **Bất đẳng thức tam giác:** với mọi x, y, z cùng độ dài:

\[
d_H(x,z)\leq d_H(x,y)+d_H(y,z)
\]

Giải thích bất đẳng thức tam giác: tại mỗi vị trí mà x và z khác nhau, ít nhất một trong hai điều phải xảy ra: x khác y hoặc y khác z. Vì vậy số vị trí khác nhau giữa x và z không thể lớn hơn tổng số vị trí khác nhau ở hai cặp còn lại.

Do thỏa bốn tính chất, khoảng cách Hamming là một metric trên tập các chuỗi có cùng độ dài.

## 3. Mã và từ mã

### 3.1. Định nghĩa mã

Một **mã khối** (block code) độ dài n trên bảng ký hiệu \(\Sigma\) là một tập con:

\[
C\subseteq\Sigma^n
\]

Mỗi phần tử của C được gọi là một **từ mã** (codeword). Bên gửi chỉ được chọn các chuỗi thuộc C để truyền.

Ví dụ:

\[
C=\{000,111\}
\]

là một mã nhị phân độ dài 3. Hai từ mã hợp lệ là 000 và 111.

Nếu chuỗi nhận được là 101, bên nhận biết nó không thuộc C. Mã này có thể phát hiện một số lỗi vì mọi chuỗi bị thay đổi khỏi từ mã ban đầu có thể rơi ra ngoài tập từ mã hợp lệ.

### 3.2. Khoảng cách Hamming tối thiểu

Nếu mã có ít nhất hai từ mã, **khoảng cách Hamming tối thiểu** của mã là:

\[
\boxed{
d_{\min}(C)=
\min_{\substack{x,y\in C\\x\ne y}}d_H(x,y)
}
\]

Đây là khoảng cách nhỏ nhất giữa hai từ mã khác nhau. Khoảng cách tối thiểu càng lớn thì các từ mã càng cách xa nhau, nên càng có nhiều vùng lỗi có thể phân biệt.

Với mã chỉ có một từ mã, không có cặp từ mã khác nhau để lấy giá trị nhỏ nhất; các công thức khoảng cách tối thiểu thông thường được xét cho mã có ít nhất hai từ mã.

### 3.3. Ví dụ tìm khoảng cách tối thiểu

Xét mã:

\[
C=\{0000,\ 0011,\ 1100,\ 1111\}
\]

Mọi cặp từ mã khác nhau đều cách nhau ít nhất 2 vị trí; chẳng hạn:

\[
d_H(0000,0011)=2
\]

và:

\[
d_H(0000,1100)=2
\]

Do đó:

\[
d_{\min}(C)=2
\]

## 4. Vì sao khoảng cách tối thiểu quyết định khả năng phát hiện lỗi?

Giả sử từ mã c được gửi đi. Kênh truyền làm thay đổi tối đa t vị trí, tạo chuỗi nhận r:

\[
d_H(c,r)\leq t
\]

Nếu r vẫn là một từ mã hợp lệ khác c, gọi từ mã đó là c'. Khi ấy:

\[
d_H(c,c')=d_H(c,r)\leq t
\]

Điều này không thể xảy ra nếu \(t<d_{\min}\), vì khoảng cách giữa hai từ mã khác nhau ít nhất là \(d_{\min}\).

Vì vậy mọi lỗi làm thay đổi từ 1 đến \(d_{\min}-1\) vị trí đều khiến chuỗi nhận không thể là một từ mã hợp lệ.

\[
\boxed{
\text{Phát hiện chắc chắn tối đa }d_{\min}-1\text{ lỗi}
}
\]

### 4.1. Giới hạn của phát hiện lỗi

Nếu số lỗi bằng hoặc lớn hơn \(d_{\min}\), mã không còn bảo đảm phát hiện tất cả trường hợp. Một mẫu lỗi có thể biến một từ mã thành một từ mã hợp lệ khác.

Điều đó không có nghĩa mọi lỗi từ \(d_{\min}\) bit trở lên đều không phát hiện được. Chỉ có nghĩa không còn bảo đảm tuyệt đối cho mọi mẫu lỗi ở mức đó.

### 4.2. Ví dụ

Với mã \(C=\{000,111\}\):

\[
d_{\min}=d_H(000,111)=3
\]

Mã phát hiện chắc chắn tối đa:

\[
3-1=2\text{ lỗi bit}
\]

Nếu gửi 000 và chỉ một hoặc hai bit bị lật, chuỗi nhận sẽ khác cả 000 lẫn 111, nên bên nhận phát hiện được lỗi. Nếu cả ba bit bị lật, 000 biến thành 111, cũng là một từ mã hợp lệ; mã không thể tự nhận biết sự thay đổi đó.

## 5. Vì sao khoảng cách tối thiểu quyết định khả năng sửa lỗi?

Phát hiện lỗi chỉ cho biết chuỗi nhận không hợp lệ. Muốn sửa lỗi, bên nhận cần xác định từ mã nào có khả năng đã được gửi.

Một cách giải mã cơ bản là chọn từ mã gần chuỗi nhận nhất theo khoảng cách Hamming. Ta cần bảo đảm không có hai từ mã cùng có thể là nguồn gốc của một chuỗi nhận khi số lỗi không vượt quá t.

Giả sử một chuỗi r nằm cách hai từ mã khác nhau c và c' không quá t:

\[
d_H(c,r)\leq t,\qquad d_H(c',r)\leq t
\]

Theo bất đẳng thức tam giác:

\[
\begin{aligned}
d_H(c,c')
&\leq d_H(c,r)+d_H(r,c')\\
&\leq2t
\end{aligned}
\]

Nhưng khoảng cách giữa hai từ mã khác nhau ít nhất là \(d_{\min}\). Để mâu thuẫn với điều đó, cần:

\[
2t<d_{\min}
\]

Số lỗi nguyên lớn nhất thỏa điều kiện này là:

\[
\boxed{
t=\left\lfloor\frac{d_{\min}-1}{2}\right\rfloor
}
\]

### 5.1. Phát hiện và sửa lỗi: so sánh

| Khả năng được bảo đảm | Điều kiện theo \(d_{\min}\) |
|---|---:|
| Phát hiện tối đa t lỗi | \(d_{\min}\geq t+1\) |
| Sửa tối đa t lỗi | \(d_{\min}\geq2t+1\) |
| Sửa tối đa t lỗi và phát hiện thêm s lỗi | \(2t+s<d_{\min}\) |

Ví dụ, nếu \(d_{\min}=5\), mã phát hiện chắc chắn tối đa 4 lỗi và sửa chắc chắn tối đa:

\[
\left\lfloor\frac{5-1}{2}\right\rfloor=2
\]

lỗi bit.

## 6. Hình học của giải mã: quả cầu Hamming

Không gian tất cả chuỗi nhị phân độ dài n có \(2^n\) phần tử. Ta có thể xem mỗi từ mã là tâm của một quả cầu Hamming.

Quả cầu bán kính t quanh từ mã c là tập:

\[
B_t(c)=\{r:d_H(c,r)\leq t\}
\]

Nó chứa mọi chuỗi có thể nhận được từ c sau tối đa t lỗi bit.

### 6.1. Các quả cầu không giao nhau

Nếu:

\[
2t<d_{\min}
\]

thì các quả cầu bán kính t quanh những từ mã khác nhau không giao nhau.

Nếu một chuỗi r thuộc đồng thời \(B_t(c)\) và \(B_t(c')\), bất đẳng thức tam giác sẽ cho \(d_H(c,c')\leq2t\), trái với \(d_H(c,c')\geq d_{\min}>2t\).

Vì vậy mỗi chuỗi nhận có tối đa một từ mã nằm trong bán kính t. Đây chính là lý do giải mã sửa được t lỗi một cách duy nhất.

### 6.2. Giải mã láng giềng gần nhất

Với chuỗi nhận r, giải mã láng giềng gần nhất chọn:

\[
\hat c=\arg\min_{c\in C}d_H(r,c)
\]

Nếu khoảng cách nhỏ nhất đạt được bởi duy nhất một từ mã và lỗi nằm trong bán kính bảo đảm, \(\hat c\) là từ mã đã gửi.

Nếu có nhiều từ mã cùng gần nhất, bộ giải mã không có đủ thông tin để chọn chắc chắn. Nếu chuỗi nhận nằm ngoài mọi quả cầu sửa lỗi, giải mã gần nhất vẫn có thể chọn một từ mã, nhưng kết quả không được bảo đảm đúng.

### 6.3. Ví dụ mã lặp ba lần

Với mã \(C=\{000,111\}\), hai từ mã cách nhau 3. Mỗi quả cầu bán kính 1 có ba chuỗi:

\[
B_1(000)=\{000,001,010,100\}
\]

\[
B_1(111)=\{111,110,101,011\}
\]

Hai quả cầu không giao nhau. Mọi chuỗi nhận có tối đa một bit lỗi được gán duy nhất về từ mã gần nhất.

## 7. Mã chẵn lẻ

### 7.1. Bit chẵn lẻ

Một cách đơn giản để phát hiện lỗi là thêm một bit sao cho tổng số bit 1 trong từ mã là chẵn. Đây là **chẵn lẻ chẵn** (even parity).

Với ba bit dữ liệu \(b_1,b_2,b_3\), bit chẵn lẻ là:

\[
p=b_1\oplus b_2\oplus b_3
\]

Từ mã bốn bit:

\[
c=(b_1,b_2,b_3,p)
\]

có tổng số bit 1 chẵn.

### 7.2. Ví dụ

Nếu dữ liệu là 101 thì số bit 1 bằng 2, nên bit chẵn lẻ p = 0. Từ mã được gửi là:

\[
1010
\]

Nếu bên nhận nhận 1000, số bit 1 bằng 1, là số lẻ. Kiểm tra chẵn lẻ báo có lỗi.

### 7.3. Khoảng cách tối thiểu của mã chẵn lẻ

Hai từ mã hợp lệ có tổng số bit 1 chẵn. XOR của hai từ mã cũng có trọng số chẵn. Do đó hai từ mã khác nhau không thể chỉ khác đúng một bit:

\[
d_{\min}\geq2
\]

Mã có từ mã 0000 và 1100 cách nhau 2, nên với mã chẵn lẻ bốn bit:

\[
d_{\min}=2
\]

Mã phát hiện chắc chắn một lỗi bit, nhưng không sửa được lỗi bit bất kỳ vì:

\[
\left\lfloor\frac{2-1}{2}\right\rfloor=0
\]

### 7.4. Hạn chế của chẵn lẻ đơn

Nếu có hai bit bị lật, tính chẵn lẻ vẫn có thể giữ nguyên. Vì vậy mã chẵn lẻ đơn không bảo đảm phát hiện mọi lỗi có số bit lật chẵn.

Mã chẵn lẻ không cho biết vị trí bit sai. Nó chỉ cho biết tổng số bit 1 có vi phạm điều kiện chẵn lẻ hay không.

## 8. Mã lặp

### 8.1. Mã lặp ba lần

Mã lặp ba lần biểu diễn một bit bằng ba bản sao:

\[
0\mapsto000,\qquad1\mapsto111
\]

Mã có hai từ mã và khoảng cách tối thiểu:

\[
d_{\min}=3
\]

Do đó mã:

- Phát hiện chắc chắn tối đa 2 lỗi bit.
- Sửa chắc chắn tối đa 1 lỗi bit.

### 8.2. Giải mã theo đa số

Với chuỗi nhận gồm ba bit, chọn giá trị xuất hiện ít nhất hai lần:

| Chuỗi nhận | Giải mã |
|---|---:|
| 000 | 0 |
| 001 | 0 |
| 010 | 0 |
| 100 | 0 |
| 111 | 1 |
| 110 | 1 |
| 101 | 1 |
| 011 | 1 |

Ví dụ, gửi 111 nhưng nhận 101. Chỉ bit thứ hai bị lật; đa số vẫn là 1, nên khôi phục được dữ liệu.

Nếu gửi 000 nhưng hai bit bị lật và nhận 110, đa số lại là 1. Bộ giải mã cho kết quả sai. Điều này phù hợp với giới hạn sửa một lỗi.

### 8.3. Đánh đổi

Mã lặp ba lần dùng ba bit để truyền một bit thông tin. Tỷ lệ mã (code rate) là:

\[
R=\frac{k}{n}=\frac13
\]

Mã rất dễ hiểu và có khả năng sửa một lỗi, nhưng dùng nhiều bit dư, làm tăng dung lượng cần truyền hoặc lưu trữ.

## 9. Mã khối tuyến tính và ma trận kiểm tra

Mã chẵn lẻ và mã Hamming có thể được mô tả bằng đại số tuyến tính trên trường nhị phân:

\[
\mathbb F_2=\{0,1\}
\]

Phép cộng trong \(\mathbb F_2\) chính là XOR:

\[
1+1=0\pmod2
\]

Một mã nhị phân tuyến tính độ dài n là một không gian con của \(\mathbb F_2^n\). Nếu mã có số chiều k, mã có \(2^k\) từ mã.

### 9.1. Ma trận kiểm tra chẵn lẻ

Một mã tuyến tính có thể được mô tả bởi ma trận kiểm tra chẵn lẻ H. Một vector c là từ mã hợp lệ khi:

\[
\boxed{Hc^T=0}
\]

Mọi phép tính ma trận ở đây đều thực hiện modulo 2.

Ma trận H có n cột, mỗi cột liên quan đến một vị trí bit. Nếu một bit tại vị trí j bị lật, vector lỗi có một bit 1 tại j; phép nhân H với vector lỗi trả về cột thứ j của H.

### 9.2. Syndrome

Với vector nhận r, **syndrome** là:

\[
\boxed{s=Hr^T}
\]

Nếu r là từ mã hợp lệ thì syndrome bằng vector 0. Nếu syndrome khác 0, r không thỏa các điều kiện kiểm tra chẵn lẻ.

Giả sử:

\[
r=c+e
\]

trong đó c là từ mã đã gửi và e là vector lỗi. Do \(Hc^T=0\):

\[
\begin{aligned}
s
&=Hr^T\\
&=H(c+e)^T\\
&=Hc^T+He^T\\
&=He^T
\end{aligned}
\]

Syndrome chỉ phụ thuộc vào mẫu lỗi, không phụ thuộc từ mã gốc.

## 10. Mã Hamming (7,4)

Mã Hamming (7,4) là ví dụ kinh điển của mã nhị phân sửa được một lỗi bit. Mã dùng 7 bit để truyền 4 bit thông tin, còn 3 bit là dư để kiểm tra.

### 10.1. Ma trận kiểm tra chẵn lẻ

Chọn ma trận:

\[
H=
\begin{bmatrix}
1&0&1&0&1&0&1\\
0&1&1&0&0&1&1\\
0&0&0&1&1&1&1
\end{bmatrix}
\]

Một vector \(c=(c_1,\ldots,c_7)\) là từ mã nếu:

\[
Hc^T=0
\]

Tương đương với ba phương trình:

\[
c_1+c_3+c_5+c_7=0\pmod2
\]

\[
c_2+c_3+c_6+c_7=0\pmod2
\]

\[
c_4+c_5+c_6+c_7=0\pmod2
\]

Các bit kiểm tra nằm tại vị trí 1, 2 và 4; các bit dữ liệu nằm tại vị trí 3, 5, 6 và 7.

### 10.2. Tạo từ mã

Giả sử bốn bit dữ liệu là:

\[
(c_3,c_5,c_6,c_7)=(1,0,1,1)
\]

Từ ba phương trình kiểm tra:

\[
c_1=c_3+c_5+c_7=1+0+1=0\pmod2
\]

\[
c_2=c_3+c_6+c_7=1+1+1=1\pmod2
\]

\[
c_4=c_5+c_6+c_7=0+1+1=0\pmod2
\]

Vậy từ mã là:

\[
\boxed{c=(0,1,1,0,0,1,1)}
\]

Thay vào từng phương trình kiểm tra đều cho kết quả 0.

### 10.3. Vì sao mã Hamming (7,4) sửa được một lỗi?

Ba hàng của H có hạng 3, nên không gian nghiệm có số chiều:

\[
k=7-3=4
\]

Mã có \(2^4=16\) từ mã.

Các cột của H là bảy vector nhị phân khác 0 và đôi một khác nhau. Vì không có cột nào bằng 0, không tồn tại từ mã khác 0 có trọng số 1. Vì không có hai cột bằng nhau, tổng modulo 2 của hai cột khác nhau không thể bằng 0, nên cũng không tồn tại từ mã có trọng số 2.

Mặt khác, tổng các cột 1, 2 và 3 bằng 0, nên có một từ mã trọng số 3. Do đó:

\[
d_{\min}=3
\]

Theo công thức sửa lỗi, mã sửa được:

\[
\left\lfloor\frac{3-1}{2}\right\rfloor=1
\]

lỗi bit và phát hiện chắc chắn tối đa hai lỗi bit.

### 10.4. Dùng syndrome để tìm vị trí lỗi

Giả sử từ mã:

\[
c=(0,1,1,0,0,1,1)
\]

được truyền, nhưng bit thứ sáu bị lật. Bên nhận thu được:

\[
r=(0,1,1,0,0,0,1)
\]

Tính syndrome:

\[
s=Hr^T
=\begin{bmatrix}0\\1\\1\end{bmatrix}
\]

Vector này đúng bằng cột thứ sáu của H. Vì thế bộ giải mã xác định bit thứ sáu bị lỗi và lật nó trở lại:

\[
(0,1,1,0,0,0,1)
\longrightarrow
(0,1,1,0,0,1,1)
\]

### 10.5. Bảng diễn giải syndrome

Với ma trận H đã chọn, syndrome của một lỗi đơn tại vị trí j bằng cột j:

| Vị trí bit bị lật | Syndrome |
|---:|---|
| 1 | (1, 0, 0) |
| 2 | (0, 1, 0) |
| 3 | (1, 1, 0) |
| 4 | (0, 0, 1) |
| 5 | (1, 0, 1) |
| 6 | (0, 1, 1) |
| 7 | (1, 1, 1) |

Syndrome (0,0,0) nghĩa là mọi phép kiểm tra chẵn lẻ đều thỏa. Trong phạm vi giả định tối đa một lỗi, syndrome khác 0 xác định duy nhất vị trí bit lỗi.

Nếu có nhiều lỗi, syndrome vẫn có thể khác 0 nhưng có thể trùng với syndrome của một lỗi đơn. Khi đó bộ giải mã một lỗi có thể sửa sai. Không được diễn giải bảng syndrome đơn như một phương pháp luôn xác định đúng vị trí khi số lỗi không bị giới hạn.

Ví dụ, nếu hai bit ở vị trí 1 và 2 cùng bị lật, syndrome là tổng modulo 2 của cột 1 và cột 2:

\[
(1,0,0)^T+(0,1,0)^T=(1,1,0)^T
\]

Đây chính là cột thứ ba. Bộ giải mã chỉ sửa lỗi đơn có thể lật thêm bit thứ ba và tạo ra một từ mã hợp lệ khác. Vì thế chế độ sửa lỗi đơn của mã Hamming (7,4) không bảo đảm xử lý đúng hai lỗi đồng thời.

## 11. Lỗi bit và erasure

Lỗi bit và erasure khác nhau ở chỗ bên nhận có biết vị trí bị ảnh hưởng hay không:

- Với **lỗi bit**, bên nhận có một ký hiệu nhưng ký hiệu đó có thể sai; vị trí lỗi thường chưa biết.
- Với **erasure**, bên nhận biết chính xác vị trí ký hiệu không đọc được, nhưng không biết giá trị ban đầu.

Biết vị trí bị mất giúp phục hồi dễ hơn so với phải vừa tìm vị trí vừa tìm giá trị.

### 11.1. Sửa erasure

Một mã có khoảng cách tối thiểu d có thể sửa chắc chắn tối đa:

\[
\boxed{d-1\text{ erasure}}
\]

Lý do: nếu có hai từ mã khác nhau cùng phù hợp với mọi vị trí không bị xóa, thì chúng chỉ có thể khác nhau ở các vị trí đã xóa. Nếu có tối đa d−1 vị trí bị xóa, khoảng cách giữa hai từ mã đó không thể đạt d, mâu thuẫn với định nghĩa \(d_{\min}\).

### 11.2. Kết hợp lỗi và erasure

Nếu có e lỗi thay thế không biết vị trí và s erasure đã biết vị trí, điều kiện đủ để khôi phục duy nhất là:

\[
\boxed{2e+s<d_{\min}}
\]

Một lỗi không biết vị trí tiêu tốn hai đơn vị khoảng cách trong điều kiện bảo đảm, còn một erasure đã biết vị trí tiêu tốn một đơn vị.

Ví dụ, mã có \(d_{\min}=5\) có thể:

- Sửa tối đa 2 lỗi không biết vị trí.
- Sửa tối đa 4 erasure.
- Sửa 1 lỗi và 2 erasure vì \(2(1)+2=4<5\).

Điều kiện trên là điều kiện bảo đảm chung; một mã cụ thể có thể xử lý thêm một số mẫu lỗi đặc biệt ngoài giới hạn này.

## 12. Tốc độ mã và sự đánh đổi giữa dữ liệu với độ dư

Mã sửa lỗi thêm thông tin dư để tạo khoảng cách giữa các từ mã. Lượng dư này làm tăng độ tin cậy nhưng cũng làm tăng số bit cần truyền hoặc lưu.

Với mã nhị phân khối có n bit mã và k bit thông tin:

\[
\boxed{R=\frac{k}{n}}
\]

được gọi là **tốc độ mã** (code rate). Số bit dư là \(n-k\).

Ví dụ:

- Mã lặp ba lần có \(k=1,n=3\), nên \(R=1/3\).
- Mã Hamming (7,4) có \(k=4,n=7\), nên \(R=4/7\).

Tốc độ mã càng cao thì tỷ lệ bit hữu ích càng lớn, nhưng với cùng độ dài mã, việc tăng khoảng cách tối thiểu thường đòi hỏi giảm số từ mã hoặc tăng số bit dư.

### 12.1. Giới hạn Hamming

Với mã nhị phân có M từ mã độ dài n và khả năng sửa t lỗi, các quả cầu bán kính t quanh các từ mã phải rời nhau. Mỗi quả cầu có:

\[
V_2(n,t)=\sum_{i=0}^{t}\binom ni
\]

chuỗi, vì để tạo chuỗi cách tâm đúng i vị trí, ta chọn i vị trí trong n vị trí.

Không gian tất cả chuỗi nhị phân độ dài n có \(2^n\) phần tử. Do các quả cầu không giao nhau:

\[
\boxed{
M\sum_{i=0}^{t}\binom ni\leq2^n
}
\]

Với mã tuyến tính có số chiều k thì \(M=2^k\), nên:

\[
\boxed{
\sum_{i=0}^{t}\binom ni\leq2^{n-k}
}
\]

Đây là **giới hạn Hamming** (sphere-packing bound). Nó cho biết một mã sửa t lỗi cần đủ không gian để đặt các vùng giải mã rời nhau.

### 12.2. Giới hạn Singleton

Với mã q-ary có M từ mã, độ dài n và khoảng cách tối thiểu d, ta có:

\[
\boxed{M\leq q^{n-d+1}}
\]

Với mã tuyến tính q-ary có số chiều k, \(M=q^k\), nên:

\[
\boxed{d\leq n-k+1}
\]

Đây là giới hạn Singleton. Nó thể hiện một đánh đổi cơ bản giữa độ dài, số ký hiệu thông tin và khoảng cách tối thiểu.

### 12.3. Không phải mọi mã đều đạt giới hạn

Giới hạn Hamming và Singleton là các cận trên, không phải công thức tự động tạo ra một mã đạt cận. Thiết kế mã thực tế còn phải cân nhắc:

- Khả năng mã hóa và giải mã nhanh.
- Loại kênh lỗi thường gặp.
- Độ trễ xử lý.
- Số bit dư cho phép.
- Khả năng phát hiện lỗi vượt ngưỡng.

## 13. Ví dụ tổng hợp: chọn mã cho kênh truyền

Giả sử một cảm biến gửi một bit trạng thái qua kênh có khả năng lật bit. Ta cân nhắc hai phương án.

### 13.1. Dùng một bit chẵn lẻ

Nếu gửi một bit dữ liệu kèm một bit chẵn lẻ, mã có thể phát hiện một lỗi đơn nhưng không sửa được lỗi đó. Khi phát hiện lỗi, hệ thống có thể yêu cầu truyền lại.

### 13.2. Dùng mã lặp ba lần

Nếu gửi 0 thành 000 và 1 thành 111, mã có thể sửa một lỗi bit bằng giải mã đa số. Hệ thống không cần truyền lại trong trường hợp một bit bị lật.

### 13.3. So sánh

| Tiêu chí | Mã chẵn lẻ cho 1 bit dữ liệu | Mã lặp ba lần |
|---|---:|---:|
| Số bit truyền | 2 | 3 |
| Số bit thông tin | 1 | 1 |
| Tốc độ mã | \(1/2\) | \(1/3\) |
| Khoảng cách tối thiểu | 2 | 3 |
| Phát hiện chắc chắn | 1 lỗi | 2 lỗi |
| Sửa chắc chắn | 0 lỗi | 1 lỗi |

Nếu chi phí truyền lại thấp, mã chẵn lẻ có thể phù hợp. Nếu độ trễ do truyền lại cao và cần tự sửa một lỗi đơn, mã lặp có thể hữu ích dù tốn thêm bit. Trong hệ thống thực tế, mã mạnh hơn như mã Hamming hoặc các mã hiện đại thường đạt hiệu quả tốt hơn mã lặp đơn giản.

## 14. Quy trình phân tích một mã

Khi được cung cấp một tập từ mã hoặc ma trận kiểm tra, hãy phân tích theo các bước:

1. **Xác định bảng ký hiệu và độ dài.** Kiểm tra mọi từ mã có cùng độ dài n hay không.
2. **Liệt kê hoặc mô tả tập mã.** Xác định số từ mã và, nếu là mã tuyến tính, số chiều k.
3. **Tính khoảng cách.** Tính khoảng cách Hamming giữa các cặp từ mã hoặc tìm trọng số Hamming nhỏ nhất của từ mã khác 0.
4. **Xác định ngưỡng phát hiện.** Dùng \(d_{\min}-1\).
5. **Xác định ngưỡng sửa.** Dùng \(\lfloor(d_{\min}-1)/2\rfloor\).
6. **Mô tả bộ giải mã.** Chọn kiểm tra tính hợp lệ, láng giềng gần nhất hoặc syndrome tùy mã.
7. **Kiểm tra giới hạn.** Xem xét lỗi vượt ngưỡng, nhiều lỗi đồng thời và erasure.
8. **Đánh giá chi phí.** Tính số bit dư và tốc độ mã.
9. **Diễn giải trong ngữ cảnh.** Xác định hệ thống cần phát hiện để truyền lại hay tự sửa tại chỗ.

## 15. Những lỗi thường gặp

**So sánh hai chuỗi khác độ dài.** Khoảng cách Hamming cơ bản chỉ được định nghĩa cho các chuỗi có cùng độ dài trên cùng bảng ký hiệu.

**Dùng khoảng cách Hamming cho lỗi chèn hoặc xóa.** Khoảng cách Hamming giả định các vị trí tương ứng đã được căn chỉnh. Nếu kênh có thể chèn hoặc xóa ký hiệu làm thay đổi độ dài chuỗi, cần mô hình khác như khoảng cách chỉnh sửa (Levenshtein) hoặc mã được thiết kế riêng cho lỗi đồng bộ.

**Đếm số bit 1 thay vì số vị trí khác nhau.** Trọng số Hamming của một chuỗi là số bit 1; khoảng cách giữa hai chuỗi là số vị trí chúng khác nhau. Chỉ khi lấy XOR rồi đếm bit 1 mới chuyển được từ khoảng cách sang trọng số.

**Nhầm khoảng cách tối thiểu với độ dài mã.** \(d_{\min}\) là khoảng cách nhỏ nhất giữa hai từ mã khác nhau, không phải số bit của từ mã.

**Nói mã có d_min = d sửa được d−1 lỗi.** Mã phát hiện được tối đa d−1 lỗi; số lỗi sửa chắc chắn là \(\lfloor(d-1)/2\rfloor\).

**Cho rằng mọi lỗi vượt ngưỡng đều không phát hiện được.** Vượt ngưỡng chỉ có nghĩa không còn bảo đảm phát hiện mọi mẫu lỗi. Nhiều mẫu vẫn có thể bị phát hiện.

**Giả định giải mã gần nhất luôn đúng.** Bảo đảm đúng chỉ tồn tại khi số lỗi nằm trong bán kính sửa được. Ngoài vùng đó, bộ giải mã có thể chọn sai từ mã.

**Nhầm erasure với lỗi thay thế.** Với erasure, vị trí mất đã biết; với lỗi thay thế, vị trí thường chưa biết. Vì thế ngưỡng erasure cao hơn ngưỡng lỗi không biết vị trí.

**Dùng syndrome đơn để sửa nhiều lỗi.** Syndrome của nhiều lỗi có thể trùng với syndrome của một lỗi đơn. Bộ giải mã một lỗi khi đó có thể sửa sai.

**Cho rằng mã chẵn lẻ sửa được lỗi.** Chẵn lẻ đơn chỉ phát hiện lỗi có số bit lật lẻ; nó không xác định vị trí để sửa.

**Bỏ qua bit dư khi tính tốc độ mã.** Tốc độ mã là số bit thông tin chia cho tổng số bit mã, không phải số bit thông tin chia cho số bit dư.

**Xem giới hạn Hamming là mã cụ thể.** Đây là điều kiện cần về khả năng đóng gói các quả cầu giải mã, không phải thuật toán sinh mã.

## 16. Bài tập tự kiểm tra

### Bài 1: Tính khoảng cách Hamming

Tính khoảng cách giữa:

\[
x=110101,\qquad y=100001
\]

**Đáp án:** Hai chuỗi khác nhau ở vị trí thứ hai và thứ tư, nên \(d_H(x,y)=2\).

### Bài 2: Trọng số Hamming

Tính trọng số Hamming của 10101100.

**Đáp án:** Có bốn bit 1, nên \(w_H=4\).

### Bài 3: Tìm khoảng cách tối thiểu

Cho mã \(C=\{0000,0011,1100,1111\}\). Tìm \(d_{\min}\).

**Đáp án:** Khoảng cách nhỏ nhất giữa các cặp từ mã là 2, nên \(d_{\min}=2\).

### Bài 4: Khả năng phát hiện

Một mã có \(d_{\min}=4\). Mã phát hiện chắc chắn tối đa bao nhiêu lỗi?

**Đáp án:** \(4-1=3\) lỗi.

### Bài 5: Khả năng sửa

Một mã có \(d_{\min}=7\). Mã sửa chắc chắn tối đa bao nhiêu lỗi bit?

**Đáp án:**

\[
\left\lfloor\frac{7-1}{2}\right\rfloor=3
\]

### Bài 6: Mã lặp

Mã \(C=\{000,111\}\) có khoảng cách tối thiểu bao nhiêu và sửa được bao nhiêu lỗi?

**Đáp án:** \(d_{\min}=3\), sửa chắc chắn một lỗi bit.

### Bài 7: Mã chẵn lẻ

Vì sao mã chẵn lẻ đơn không phát hiện được mọi mẫu có hai bit bị lật?

**Đáp án:** Hai lần lật bit làm tính chẵn lẻ thay đổi hai lần, nên tổng chẵn/lẻ trở lại như ban đầu.

### Bài 8: Erasure

Một mã có \(d_{\min}=5\). Có thể sửa tối đa bao nhiêu erasure đã biết vị trí?

**Đáp án:** Tối đa \(5-1=4\) erasure.

### Bài 9: Lỗi kết hợp

Mã có \(d_{\min}=6\). Có thể bảo đảm sửa 1 lỗi không biết vị trí và 3 erasure không?

**Đáp án:** Có, vì \(2(1)+3=5<6\).

### Bài 10: Syndrome

Với ma trận Hamming (7,4) trong bài, syndrome của lỗi đơn tại vị trí 6 là gì?

**Đáp án:** Bằng cột thứ sáu của H:

\[
s=(0,1,1)^T
\]

### Bài 11: Tốc độ mã

Một mã khối dùng 8 bit để truyền 5 bit thông tin. Tính tốc độ mã và số bit dư.

**Đáp án:**

\[
R=\frac58=0,625,\qquad n-k=8-5=3
\]

### Bài 12: Giải mã gần nhất

Với mã \(C=\{000,111\}\), nhận được 101. Từ mã nào gần nhất?

**Đáp án:** \(d_H(101,111)=1\), còn \(d_H(101,000)=2\), nên giải mã gần nhất là 111.

### Bài 13: Giới hạn sửa lỗi

Một mã có \(d_{\min}=3\). Vì sao một bộ giải mã không thể bảo đảm sửa mọi mẫu hai lỗi?

**Đáp án:** Bán kính sửa t = 1. Nếu yêu cầu sửa hai lỗi thì các quả cầu bán kính 2 quanh những từ mã cách nhau 3 có thể giao nhau; một chuỗi nhận có thể phù hợp với hai từ mã khác nhau.

### Bài 14: Diễn giải syndrome

Với mã Hamming (7,4), nếu syndrome khác 0 và khớp cột thứ ba, có thể kết luận gì?

**Đáp án:** Trong giả định có tối đa một lỗi bit, bit thứ ba bị lật. Nếu có nhiều lỗi, syndrome đó chưa đủ để kết luận chỉ bit thứ ba bị lỗi.

## Kết luận

Khoảng cách Hamming đếm số vị trí khác nhau giữa hai chuỗi cùng độ dài. Với một mã có khoảng cách tối thiểu d, mã phát hiện chắc chắn tối đa d−1 lỗi và sửa chắc chắn tối đa \(\lfloor(d-1)/2\rfloor\) lỗi. Hình học quả cầu Hamming giải thích vì sao các vùng giải mã phải rời nhau; mã chẵn lẻ, mã lặp và mã Hamming minh họa các mức độ dư và khả năng khôi phục khác nhau. Syndrome giúp kiểm tra từ mã tuyến tính và định vị lỗi đơn khi các giả định được thỏa mãn. Khi thiết kế hoặc đánh giá mã, cần cân bằng khoảng cách, tốc độ mã, chi phí truyền và loại lỗi mà hệ thống cần chịu đựng.
