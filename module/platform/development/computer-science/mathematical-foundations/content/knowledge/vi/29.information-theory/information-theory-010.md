# Khoảng cách Hamming và ý tưởng phát hiện, sửa lỗi

Một bit lưu trong bộ nhớ hoặc truyền qua kênh có thể bị đổi từ `0` thành `1`, hoặc ngược lại. Nếu mọi chuỗi bit đều được coi là dữ liệu hợp lệ, người nhận không có dấu hiệu nào để nhận ra sự thay đổi đó. Muốn phát hiện hay sửa lỗi, ta cần thêm cấu trúc: chỉ một số chuỗi được phép là từ mã, và các từ mã phải cách nhau đủ xa.

Khoảng cách Hamming đếm số vị trí khác nhau giữa hai chuỗi có cùng độ dài. Từ định nghĩa đơn giản này, ta có thể chứng minh các giới hạn chính xác về số lỗi mà một bộ mã phát hiện hoặc sửa được. Bài học sử dụng phép đếm, đại số trên bit và lập luận về tính duy nhất để giải thích các giới hạn đó.

## 1. Mô hình lỗi đang xét

Xét một khối gồm \(n\) bit:

\[
x=(x_1,\ldots,x_n)\in\{0,1\}^n.
\]

Trong mô hình thay thế bit, kênh truyền giữ nguyên số vị trí nhưng có thể đảo một số bit. Nếu \(e\in\{0,1\}^n\) biểu diễn các vị trí bị đảo, chuỗi nhận được là:

\[
y=x\oplus e,
\]

trong đó \(\oplus\) là XOR theo từng vị trí, tức phép cộng modulo 2. Vị trí có \(e_i=1\) bị đảo; vị trí có \(e_i=0\) giữ nguyên.

Ví dụ:

```text
Chuỗi gửi:    1 0 1 1 0 1
Mẫu lỗi:      0 0 1 1 1 0
Chuỗi nhận:   1 0 0 0 1 1
```

Có ba vị trí bị đổi. Mô hình này không bao gồm việc chèn hoặc xóa bit làm lệch vị trí. Khi độ dài và căn chỉnh thay đổi, chỉ dùng khoảng cách Hamming không đủ mô tả vấn đề; cần thêm mô hình đồng bộ hoặc một loại khoảng cách thích hợp.

## 2. Định nghĩa khoảng cách và trọng số Hamming

Với hai chuỗi \(x,y\) cùng độ dài \(n\), khoảng cách Hamming là:

\[
d_H(x,y)=\left|\{i\in\{1,\ldots,n\}:x_i\ne y_i\}\right|.
\]

Tương đương, dùng hàm chỉ báo:

\[
d_H(x,y)=\sum_{i=1}^n\mathbf 1[x_i\ne y_i].
\]

Với ví dụ trên:

\[
d_H(101101,100011)=3.
\]

Trọng số Hamming của chuỗi nhị phân \(x\), ký hiệu \(w_H(x)\), là số bit `1` trong chuỗi. Khi đó:

\[
d_H(x,y)=w_H(x\oplus y).
\]

Do đó, trong mô hình \(y=x\oplus e\):

\[
d_H(x,y)=w_H(e).
\]

Khoảng cách chính là số bit lỗi. Nếu chia cho \(n\), ta có khoảng cách Hamming chuẩn hóa; chẳng hạn 3 lỗi trên 6 bit cho giá trị \(1/2\). Khi xét số lỗi có thể sửa, bài này dùng khoảng cách nguyên chưa chuẩn hóa.

Định nghĩa đếm vị trí khác nhau cũng áp dụng cho bảng chữ cái lớn hơn hai phần tử. Tuy nhiên, một ký hiệu khác nhau khi đó không nhất thiết tương ứng với đúng một bit khác nhau trong biểu diễn máy.

## 3. Vì sao đây là một khoảng cách toán học?

Trên tập \(\{0,1\}^n\), khoảng cách Hamming thỏa các tính chất của một metric:

1. \(d_H(x,y)\ge0\).
2. \(d_H(x,y)=0\) khi và chỉ khi \(x=y\).
3. \(d_H(x,y)=d_H(y,x)\).
4. \(d_H(x,z)\le d_H(x,y)+d_H(y,z)\).

Ba tính chất đầu đi trực tiếp từ phép đếm. Để chứng minh bất đẳng thức tam giác, xét từng vị trí \(i\). Nếu \(x_i\ne z_i\), không thể đồng thời có \(x_i=y_i\) và \(y_i=z_i\). Vì vậy:

\[
\mathbf1[x_i\ne z_i]
\le\mathbf1[x_i\ne y_i]+\mathbf1[y_i\ne z_i].
\]

Cộng theo mọi vị trí thu được bất đẳng thức tam giác.

Tính chất này là nền tảng của sửa lỗi. Nếu một chuỗi nhận được cùng gần hai từ mã, khoảng cách giữa hai từ mã đó không thể lớn hơn tổng hai khoảng cách đến chuỗi nhận.

## 4. Bộ mã khối và khoảng cách tối thiểu

Một bộ mã khối nhị phân độ dài \(n\) là một tập:

\[
C\subseteq\{0,1\}^n.
\]

Các phần tử của \(C\) gọi là từ mã hợp lệ. Bộ mã hóa ánh xạ các thông điệp nguồn vào những từ mã khác nhau. Nếu có \(2^k\) thông điệp gồm \(k\) bit dữ liệu và ánh xạ là đơn ánh, ta có \(|C|=2^k\).

Tỷ lệ mã là:

\[
R=\frac{k}{n}.
\]

Hiệu \(n-k\) là số bit dư thừa trong mô hình này. Chúng không nhất thiết đều nằm ở cuối khối, nhưng góp phần tạo ràng buộc giữa các vị trí.

Với ít nhất hai từ mã, khoảng cách tối thiểu là:

\[
d_{\min}(C)=\min_{c\ne c',\;c,c'\in C}d_H(c,c').
\]

Ví dụ:

\[
C=\{000,111\}
\quad\Rightarrow\quad d_{\min}=3.
\]

Nếu mọi chuỗi dài \(n\) đều là từ mã, khoảng cách tối thiểu bằng 1. Đảo một bit sẽ đưa một từ mã hợp lệ sang một từ mã hợp lệ khác, nên không có khả năng phát hiện mọi lỗi một bit.

Khoảng cách tối thiểu là một tính chất của toàn bộ bộ mã, không phải chỉ của một từ mã hoặc một mẫu dữ liệu thử nghiệm.

## 5. Phát hiện lỗi nghĩa là gì?

Trong chế độ chỉ phát hiện lỗi, người nhận kiểm tra chuỗi nhận \(y\) có thuộc \(C\) hay không:

- Nếu \(y\notin C\), chắc chắn đã xảy ra sai lệch so với một từ mã hợp lệ được gửi.
- Nếu \(y\in C\), bộ kiểm tra chấp nhận; có thể không có lỗi, nhưng cũng có thể lỗi đã biến từ mã ban đầu thành một từ mã khác.

Một mã có khoảng cách tối thiểu \(d\) phát hiện được mọi mẫu lỗi có từ 1 đến \(d-1\) bit bị đảo.

### Chứng minh

Giả sử gửi \(c\in C\), nhận \(y\ne c\) với:

\[
d_H(c,y)\le d-1.
\]

Nếu \(y\) cũng thuộc \(C\), hai từ mã khác nhau \(c,y\) có khoảng cách nhỏ hơn \(d\), trái với định nghĩa khoảng cách tối thiểu. Vậy \(y\notin C\), nên lỗi được phát hiện.

Mặt khác, luôn tồn tại một cặp từ mã có khoảng cách đúng bằng \(d\). Đảo đúng các vị trí khác nhau của cặp đó sẽ biến từ mã thứ nhất thành từ mã thứ hai. Mẫu lỗi \(d\) bit này không được phát hiện bằng phép kiểm tra thuộc bộ mã.

Vì thế:

\[
\boxed{\text{Số lỗi phát hiện được bảo đảm}=d_{\min}-1.}
\]

Đây là bảo đảm cho mọi mẫu lỗi trong giới hạn. Một số mẫu lỗi nhiều hơn vẫn có thể được phát hiện.

## 6. Sửa lỗi nghĩa là tìm lại từ mã đã gửi

Sửa lỗi đòi hỏi nhiều hơn việc biết có sai lệch. Từ chuỗi nhận \(y\), bộ giải mã phải xác định đúng từ mã ban đầu \(c\).

Một quy tắc tự nhiên là tìm từ mã gần \(y\) nhất theo khoảng cách Hamming. Nếu biết có không quá \(t\) lỗi, ta cần bảo đảm chỉ có một từ mã nằm trong khoảng cách \(t\) từ \(y\).

Định nghĩa quả cầu Hamming bán kính \(t\) quanh \(c\):

\[
B_t(c)=\{y\in\{0,1\}^n:d_H(c,y)\le t\}.
\]

Mọi mẫu lỗi không quá \(t\) bit khi gửi \(c\) đều đưa chuỗi nhận vào \(B_t(c)\). Để sửa được mọi lỗi trong giới hạn này, các quả cầu quanh những từ mã khác nhau phải không giao nhau.

Hình dung mỗi từ mã là một tâm. Không gian chứa nhiều chuỗi nhận có thể bị nhiễu; việc sửa lỗi là gán từng chuỗi nhận gần tâm về đúng tâm của nó.

## 7. Vì sao cần khoảng cách ít nhất \(2t+1\)?

Nếu tồn tại \(y\) cách hai từ mã \(c,c'\) không quá \(t\), bất đẳng thức tam giác cho:

\[
d_H(c,c')\le d_H(c,y)+d_H(y,c')\le2t.
\]

Do đó, điều kiện:

\[
d_{\min}\ge2t+1
\]

đảm bảo hai quả cầu bán kính \(t\) không thể giao nhau. Bộ giải mã tìm từ mã trong bán kính \(t\) sẽ có một đáp án duy nhất khi số lỗi thực tế không vượt quá \(t\).

Chiều ngược lại cũng quan trọng. Nếu hai từ mã cách nhau \(d\le2t\), hãy chia các vị trí chúng khác nhau thành hai phần sao cho mỗi phần có nhiều nhất \(t\) vị trí. Tạo \(y\) lấy bit của từ mã thứ nhất trên một phần, bit của từ mã thứ hai trên phần còn lại. Khi đó \(y\) cách cả hai từ mã không quá \(t\).

Người nhận không thể phân biệt: từ mã thứ nhất bị một mẫu lỗi, hay từ mã thứ hai bị một mẫu lỗi khác. Không bộ giải mã nào có thể luôn trả lời đúng trong cả hai khả năng nếu chỉ biết giới hạn \(t\).

Vì vậy:

\[
\boxed{t_{\max}=\left\lfloor\frac{d_{\min}-1}{2}\right\rfloor.}
\]

| Khoảng cách tối thiểu | Phát hiện mọi lỗi đến | Sửa mọi lỗi đến |
|---:|---:|---:|
| 1 | 0 | 0 |
| 2 | 1 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 4 | 2 |

Hai cột là các bảo đảm với chế độ xử lý thích hợp. Chúng không nói rằng một bộ giải mã luôn sửa khi có thể rồi vẫn phát hiện được mọi mẫu lỗi thuộc cột phát hiện; hành vi kết hợp cần phân tích riêng.

## 8. Ví dụ đơn giản: mã lặp ba lần

Mã hóa một bit dữ liệu bằng cách lặp ba lần:

```text
0 → 000
1 → 111
```

Bộ mã có \(n=3\), \(k=1\), \(R=1/3\) và \(d_{\min}=3\). Khi giả sử có nhiều nhất một lỗi, giải mã bằng đa số:

```text
Nhận 001 → gần 000 hơn → dữ liệu 0
Nhận 101 → gần 111 hơn → dữ liệu 1
```

Nếu gửi `000` nhưng hai bit bị đảo thành `110`, bộ giải mã đa số sẽ chọn `111`, tức sửa sai sang dữ liệu `1`. Chuỗi `110` vốn không phải từ mã, nên một bộ kiểm tra chỉ phát hiện lỗi vẫn nhận ra sự bất thường. Chính quyết định sửa theo giả thiết “không quá một lỗi” gây ra kết quả sai khi giả thiết bị vi phạm.

Nếu ba bit đều bị đảo, `000` thành `111`; ngay cả phép kiểm tra từ mã hợp lệ cũng không phát hiện được.

Với kênh đảo bit độc lập, mỗi bit có xác suất lỗi \(p\), xác suất đa số sai là:

\[
P_{\text{sai}}=3p^2(1-p)+p^3=3p^2-2p^3.
\]

Với \(p=0{,}01\), kết quả là \(0{,}000298\). Tuy nhiên mỗi bit dữ liệu đã dùng ba lần truyền. Muốn so sánh các thiết kế một cách đầy đủ phải xét cả tỷ lệ mã, chi phí truyền và mô hình lỗi; công thức trên dựa vào giả thiết độc lập.

## 9. Bit chẵn lẻ: phát hiện được nhưng chưa xác định vị trí lỗi

Cho ba bit dữ liệu \(a,b,c\). Thêm bit:

\[
p=a\oplus b\oplus c.
\]

Từ mã \((a,b,c,p)\) có tổng số bit `1` chẵn, tức:

\[
a\oplus b\oplus c\oplus p=0.
\]

Ví dụ dữ liệu `101` nhận bit chẵn lẻ `0`, tạo `1010`. Nếu đúng một bit bị đảo, tính chẵn lẻ thay đổi nên lỗi được phát hiện.

Nhưng phép kiểm tra không cho biết bit nào sai: mọi lỗi một bit đều làm cùng một phương trình kiểm tra có kết quả `1`. Bộ mã này có \(d_{\min}=2\), phát hiện được một lỗi nhưng không bảo đảm sửa được một lỗi.

Hai bit bị đảo giữ nguyên tính chẵn lẻ. Chẳng hạn `0000` thành `1100`, vẫn là từ mã hợp lệ. Một bit dư thừa tạo được một ràng buộc phát hiện, nhưng chưa tạo đủ thông tin để phân biệt mọi vị trí lỗi.

## 10. Mã tuyến tính và ma trận kiểm tra

Xét phép cộng modulo 2 trên các vector bit. Một bộ mã tuyến tính là một không gian con của \(\mathbb F_2^n\), trong đó \(\mathbb F_2=\{0,1\}\) với phép cộng và nhân modulo 2.

Nếu \(c,c'\in C\), thì \(c\oplus c'\in C\). Vì:

\[
d_H(c,c')=w_H(c\oplus c'),
\]

khoảng cách tối thiểu của mã tuyến tính bằng trọng số nhỏ nhất của một từ mã khác không:

\[
d_{\min}=\min_{c\in C\setminus\{0\}}w_H(c).
\]

Thay vì liệt kê mọi cặp từ mã, có thể nghiên cứu những từ mã khác không hoặc cấu trúc các phương trình kiểm tra.

Một ma trận kiểm tra chẵn lẻ \(H\) mô tả bộ mã bằng:

\[
C=\{c:Hc^{\mathsf T}=0\}.
\]

Mọi phép toán trong biểu thức này đều thực hiện trên \(\mathbb F_2\). Với chuỗi nhận \(y\), vector:

\[
s=Hy^{\mathsf T}
\]

gọi là **syndrome**. Nếu \(y=c\oplus e\), do \(Hc^{\mathsf T}=0\):

\[
s=He^{\mathsf T}.
\]

Syndrome phụ thuộc vào mẫu lỗi. Syndrome khác không chứng minh chuỗi nhận không thuộc bộ mã. Syndrome bằng không chỉ chứng minh chuỗi nhận là một từ mã hợp lệ; nó không chứng minh không có lỗi.

## 11. Xây dựng mã Hamming (7,4)

Mã Hamming nhị phân \((7,4)\) dùng 7 bit để biểu diễn 4 bit dữ liệu. Đánh số vị trí từ 1 đến 7. Đặt bit kiểm tra ở các vị trí 1, 2, 4; dữ liệu ở 3, 5, 6, 7.

Chọn ma trận kiểm tra:

\[
H=
\begin{pmatrix}
1&0&1&0&1&0&1\\
0&1&1&0&0&1&1\\
0&0&0&1&1&1&1
\end{pmatrix}.
\]

Cột thứ \(j\) biểu diễn số \(j\) bằng ba bit, với bit có trọng số 1 ở hàng đầu, trọng số 2 ở hàng thứ hai và trọng số 4 ở hàng thứ ba.

Các phương trình chẵn lẻ là:

\[
\begin{aligned}
c_1\oplus c_3\oplus c_5\oplus c_7&=0,\\
c_2\oplus c_3\oplus c_6\oplus c_7&=0,\\
c_4\oplus c_5\oplus c_6\oplus c_7&=0.
\end{aligned}
\]

Vì vậy, sau khi đặt dữ liệu vào các vị trí 3, 5, 6, 7, tính:

\[
\begin{aligned}
c_1&=c_3\oplus c_5\oplus c_7,\\
c_2&=c_3\oplus c_6\oplus c_7,\\
c_4&=c_5\oplus c_6\oplus c_7.
\end{aligned}
\]

Mỗi lựa chọn 4 bit dữ liệu xác định duy nhất 3 bit kiểm tra, nên có \(2^4=16\) từ mã. Tỷ lệ mã là \(4/7\).

### Mã hóa một ví dụ

Với dữ liệu `1011`:

```text
Vị trí:       1 2 3 4 5 6 7
Vai trò:      p p d p d d d
Dữ liệu:          1   0 1 1
Từ mã:        0 1 1 0 0 1 1
```

Ta thu được từ mã `0110011`. Thay vào ba phương trình kiểm tra đều cho kết quả 0.

## 12. Syndrome xác định một lỗi đơn như thế nào?

Nếu chỉ bit thứ \(j\) bị đảo, vector lỗi chỉ có một bit `1` ở vị trí \(j\). Khi đó:

\[
s=He^{\mathsf T}=H_{\cdot j},
\]

tức syndrome bằng đúng cột thứ \(j\) của \(H\).

Các cột đều khác không và khác nhau, nên mỗi lỗi một bit có một syndrome riêng. Nếu viết syndrome theo thứ tự các hàng là \((s_1,s_2,s_4)\), vị trí lỗi là:

\[
j=s_1+2s_2+4s_4.
\]

Giả sử `0110011` bị lỗi ở vị trí 6:

```text
Gửi:         0 1 1 0 0 1 1
Nhận:        0 1 1 0 0 0 1
Syndrome:    (0, 1, 1)
Vị trí lỗi:  0 + 2 + 4 = 6
```

Đảo lại bit thứ 6 khôi phục từ mã ban đầu.

Cách diễn giải vị trí chỉ đúng dưới giả thiết không quá một lỗi. Với nhiều lỗi, syndrome là XOR của nhiều cột, và kết quả có thể trùng syndrome của một lỗi khác.

## 13. Chứng minh khoảng cách tối thiểu của Hamming (7,4) bằng 3

Vì mã tuyến tính, chỉ cần xét trọng số của các từ mã khác không.

- Không có từ mã trọng số 1: nếu chỉ vị trí \(j\) bằng 1, syndrome là một cột khác không của \(H\).
- Không có từ mã trọng số 2: syndrome sẽ là XOR của hai cột khác nhau; nó không thể bằng không.
- Có từ mã trọng số 3: cột 1 XOR cột 2 bằng cột 3, nên vector `1110000` có syndrome bằng không.

Vậy:

\[
d_{\min}=3.
\]

Mã bảo đảm sửa được một lỗi. Nếu chỉ kiểm tra syndrome khác không để phát hiện rồi yêu cầu truyền lại, nó phát hiện được mọi lỗi một bit và hai bit.

Nhưng nếu luôn dùng syndrome để sửa một bit, hai lỗi có thể bị sửa sai. Ví dụ lỗi ở vị trí 1 và 2 có syndrome bằng cột 3. Bộ giải mã cho rằng bit 3 sai và đảo bit đó. Kết quả khác từ mã đã gửi ở ba vị trí 1, 2, 3, nhưng lại là một từ mã hợp lệ.

Đây là lý do phải mô tả cả bộ mã lẫn chính sách giải mã khi tuyên bố khả năng phát hiện và sửa lỗi.

## 14. Mã minh họa cho khoảng cách và sửa một lỗi

Đoạn Python sau dùng đúng thứ tự vị trí và ma trận kiểm tra ở trên:

```python
def hamming_distance(left: str, right: str) -> int:
    if len(left) != len(right):
        raise ValueError("Hai chuoi phai co cung do dai")
    if set(left + right) - {"0", "1"}:
        raise ValueError("Chi chap nhan chuoi nhi phan")
    return sum(a != b for a, b in zip(left, right))


def syndrome_74(word: str) -> int:
    if len(word) != 7 or set(word) - {"0", "1"}:
        raise ValueError("Can dung 7 bit")
    bits = [int(bit) for bit in word]
    s1 = bits[0] ^ bits[2] ^ bits[4] ^ bits[6]
    s2 = bits[1] ^ bits[2] ^ bits[5] ^ bits[6]
    s4 = bits[3] ^ bits[4] ^ bits[5] ^ bits[6]
    return s1 + 2 * s2 + 4 * s4


def correct_assuming_at_most_one_error(word: str) -> str:
    position = syndrome_74(word)
    bits = list(word)
    if position != 0:
        index = position - 1  # Vi tri toan hoc bat dau tu 1.
        bits[index] = "1" if bits[index] == "0" else "0"
    return "".join(bits)


print(hamming_distance("101101", "100011"))  # 3
print(syndrome_74("0110001"))                 # 6
print(correct_assuming_at_most_one_error("0110001"))
# 0110011
```

Tên hàm sửa lỗi nêu rõ giả thiết mà thuật toán sử dụng. Hàm không thể tự xác nhận rằng mẫu lỗi thực tế có nhiều nhất một bit. Trả về một từ mã hợp lệ không đồng nghĩa đã tìm đúng dữ liệu ban đầu nếu kênh tạo nhiều lỗi hơn khả năng bảo đảm.

Khi triển khai trên chuỗi dài, có thể tính trọng số XOR bằng thao tác trên từ máy và lệnh đếm bit. Cách biểu diễn cần giữ chính xác độ dài khối và vị trí bit; chẳng hạn biểu diễn số nguyên có thể làm mất các bit `0` ở đầu nếu không lưu độ dài riêng.

## 15. Thêm một bit chẵn lẻ: mã Hamming mở rộng (8,4)

Thêm bit thứ 8 sao cho tổng chẵn lẻ trên cả 8 bit bằng 0. Mã mới vẫn biểu diễn 4 bit dữ liệu, nhưng dùng 8 bit và có khoảng cách tối thiểu bằng 4.

Lý do: từ mã Hamming khác không có trọng số ít nhất 3. Nếu trọng số trên 7 bit là lẻ, thêm bit chẵn lẻ bằng 1, nên trọng số tăng ít nhất thành 4. Nếu trọng số là chẵn, nó đã ít nhất bằng 4. Từ mã trọng số 3 của mã cũ mở rộng thành trọng số 4, nên cận này đạt được.

Gọi \(s\) là syndrome trên 7 bit đầu, còn \(P\) là XOR của toàn bộ 8 bit nhận được. Dưới giả thiết có nhiều nhất hai lỗi, ta có:

| Syndrome 7 bit đầu | Chẵn lẻ toàn khối | Diễn giải |
|---|---:|---|
| \(s=0\) | \(P=0\) | Không có lỗi |
| \(s\ne0\) | \(P=1\) | Một lỗi trong 7 bit đầu; sửa vị trí do syndrome chỉ ra |
| \(s=0\) | \(P=1\) | Một lỗi ở bit thứ 8; đảo bit này |
| \(s\ne0\) | \(P=0\) | Hai lỗi; báo lỗi, không sửa theo syndrome đơn |

Cách dùng này thường được gọi là SECDED: sửa một lỗi và phát hiện hai lỗi. Nếu có ba lỗi hoặc nhiều hơn, các diễn giải trong bảng có thể không đúng; một số mẫu sẽ bị sửa nhầm.

Mặt khác, vì \(d_{\min}=4\), nếu chỉ kiểm tra dữ liệu có thuộc bộ mã hay không thì mọi mẫu lỗi đến ba bit đều bị phát hiện. Hai phát biểu không mâu thuẫn: chế độ chỉ phát hiện và chế độ chủ động sửa lỗi có hành vi khác nhau.

## 16. Bảo đảm kết hợp sửa và phát hiện

Giả sử bộ giải mã làm như sau: nếu có một từ mã cách chuỗi nhận không quá \(t\), nó trả về từ mã đó; nếu không có, nó báo không sửa được.

Muốn vừa sửa mọi lỗi đến \(t\) bit, vừa báo lỗi cho mọi mẫu có từ \(t+1\) đến \(t+r\) bit lỗi, một điều kiện đủ là:

\[
d_{\min}\ge2t+r+1.
\]

Thật vậy, nếu gửi \(c\), có \(e\le t+r\) lỗi, nhưng chuỗi nhận lại cách một từ mã khác \(c'\) không quá \(t\), thì:

\[
d_H(c,c')\le e+t\le2t+r,
\]

trái với điều kiện khoảng cách. Vì vậy, ngoài bán kính sửa của từ mã đúng, chuỗi nhận cũng không lọt vào bán kính sửa của từ mã sai trong phạm vi lỗi cần phát hiện.

Với \(t=1,r=1\), cần \(d_{\min}\ge4\): sửa một lỗi và phát hiện hai lỗi. Mã Hamming mở rộng đáp ứng điều kiện này. Mã Hamming \((7,4)\) có khoảng cách 3 nên không cung cấp cùng bảo đảm kết hợp.

## 17. Lỗi xóa: biết vị trí bị thiếu giúp ích ra sao?

Trong mô hình lỗi xóa, người nhận biết một số vị trí không đáng tin và đánh dấu chúng là `?`. Khác với lỗi đảo bit, vị trí sai đã được xác định, chỉ còn thiếu giá trị đúng.

Nếu có \(s\) vị trí bị xóa và không có lỗi ở các vị trí còn lại, mã có khoảng cách tối thiểu \(d\) khôi phục duy nhất được khi:

\[
s<d.
\]

Nếu hai từ mã cùng phù hợp với tất cả vị trí chưa xóa, chúng chỉ có thể khác nhau trong \(s\) vị trí bị xóa, nên khoảng cách của chúng không quá \(s\), trái với \(d>s\).

Với đồng thời không quá \(t\) lỗi đảo bit ở những vị trí chưa xóa và \(s\) vị trí bị xóa, điều kiện bảo đảm giải mã duy nhất là:

\[
2t+s<d_{\min}.
\]

Hai ứng viên phù hợp có thể khác nhau tối đa \(2t\) vị trí chưa xóa và \(s\) vị trí đã xóa. Nếu tổng đó nhỏ hơn khoảng cách tối thiểu, không thể tồn tại hai ứng viên.

Một lỗi đảo bit tiêu tốn hai đơn vị khoảng cách trong điều kiện này, còn một vị trí xóa tiêu tốn một đơn vị. Thông tin về vị trí không đáng tin có giá trị toán học cụ thể.

## 18. Đếm quả cầu và cận Hamming

Trong không gian nhị phân độ dài \(n\), số chuỗi cách một từ mã đúng \(i\) vị trí là:

\[
\binom ni.
\]

Ta chỉ cần chọn \(i\) vị trí để đảo; ở mỗi vị trí nhị phân, giá trị sau khi đảo được xác định. Vì vậy, thể tích quả cầu bán kính \(t\) là:

\[
V_2(n,t)=\sum_{i=0}^t\binom ni.
\]

Nếu bộ mã có \(M\) từ mã và sửa được mọi lỗi đến \(t\), các quả cầu bán kính \(t\) phải rời nhau trong không gian có \(2^n\) chuỗi. Do đó:

\[
\boxed{M\sum_{i=0}^t\binom ni\le2^n.}
\]

Đây là cận Hamming, hay cận đóng gói quả cầu. Nó là điều kiện cần về số từ mã, độ dài và bán kính sửa lỗi; chỉ thỏa bất đẳng thức chưa bảo đảm tồn tại một bộ mã đạt các tham số mong muốn.

Với mã Hamming \((7,4)\), \(M=16\), \(t=1\):

\[
16\left(\binom70+\binom71\right)
=16(1+7)=128=2^7.
\]

Các quả cầu bán kính 1 phủ vừa khít toàn bộ không gian. Mã này được gọi là mã hoàn hảo với bán kính sửa 1. Hệ quả đáng chú ý là mọi chuỗi 7 bit đều nằm gần đúng một từ mã trong khoảng cách 1. Một bộ giải mã luôn chọn tâm gần đó sẽ không có chuỗi nhận nào để tuyên bố “nằm ngoài mọi quả cầu”, kể cả khi thực tế đã có hai lỗi.

## 19. Một cận khác: xóa tọa độ và cận Singleton

Giả sử một mã nhị phân độ dài \(n\) có \(M=2^k\) từ mã và khoảng cách tối thiểu \(d\). Xóa cùng \(d-1\) vị trí khỏi mọi từ mã.

Hai từ mã khác nhau không thể trở thành cùng một chuỗi sau phép xóa này. Nếu có, trước đó chúng chỉ khác ở những vị trí đã xóa, nên khoảng cách không vượt quá \(d-1\), trái với khoảng cách tối thiểu.

Sau khi xóa còn \(n-d+1\) vị trí, chỉ có \(2^{n-d+1}\) chuỗi nhị phân. Vì các từ mã rút gọn vẫn khác nhau:

\[
2^k\le2^{n-d+1}.
\]

Suy ra:

\[
d\le n-k+1.
\]

Hay \(n-k\ge d-1\): khoảng cách lớn đòi hỏi dư thừa. Cận này không nói mọi bộ tham số thỏa nó đều đạt được, nhưng cho thấy không thể tăng khả năng bảo vệ miễn phí trong khi giữ nguyên số bit dữ liệu và độ dài khối.

## 20. Giới hạn của những bảo đảm theo khoảng cách

Các mệnh đề “phát hiện mọi lỗi đến \(s\)” hoặc “sửa mọi lỗi đến \(t\)” là bảo đảm trong trường hợp xấu nhất. Chúng không cần giả thiết các bit lỗi độc lập hay có cùng xác suất.

Ngược lại, để tính xác suất hỏng của cả khối, cần mô hình xác suất của lỗi. Một mã có thể có bảo đảm cùng mức với mã khác nhưng xác suất lỗi khác nhau dưới một kênh cụ thể, do cấu trúc các mẫu lỗi nhiều bit và chiến lược giải mã.

Một số điều kiện hệ thống cũng cần được nêu rõ:

- Lỗi theo cụm có thể làm nhiều bit trong cùng một từ mã bị đổi. Ghép xen kẽ có thể phân tán một cụm lỗi qua nhiều khối, nhưng không tự làm tăng khoảng cách tối thiểu của bộ mã gốc.
- Lỗi chèn, xóa hoặc mất căn chỉnh không thuộc mô hình đảo bit cố định vị trí.
- Một bộ giải mã có thể dùng thêm độ tin cậy của từng bit; khi đó nó khai thác thông tin phong phú hơn chuỗi bit đã quyết định cứng.
- Bảo vệ trước sai lệch ngẫu nhiên và xác thực trước việc cố ý thay dữ liệu là hai mục tiêu khác nhau. Kiểm tra chẵn lẻ đơn thuần không chứng minh nguồn gốc hay tính xác thực của thông điệp.

Khi mô tả một cơ chế thực tế, cần gắn tuyên bố bảo đảm với mô hình lỗi, giới hạn số lỗi và chính sách của bộ giải mã.

## 21. Quy trình phân tích một thiết kế

Có thể phân tích một bộ mã theo các bước:

1. Xác định bảng chữ cái, độ dài khối và loại lỗi: đảo bit, xóa có đánh dấu hay mất đồng bộ.
2. Viết tập từ mã hoặc các phương trình kiểm tra; xác nhận ánh xạ dữ liệu sang từ mã là đơn ánh.
3. Tính hoặc chứng minh một cận cho khoảng cách tối thiểu.
4. Suy ra số lỗi phát hiện, số lỗi sửa và điều kiện kết hợp cần có.
5. Mô tả cách bộ giải mã xử lý syndrome, trường hợp không có ứng viên, nhiều ứng viên và lỗi ngoài giới hạn.
6. Tính tỷ lệ mã, chi phí dư thừa và độ phức tạp thực hiện.
7. Nếu cần xác suất lỗi, bổ sung mô hình kênh thay vì suy ra xác suất chỉ từ khoảng cách tối thiểu.

Trong một chứng minh bảo đảm, lượng từ là điều quyết định: với mọi từ mã được gửi và với mọi mẫu lỗi trong giới hạn, bộ giải mã phải trả về đúng hoặc báo lỗi theo yêu cầu. Một vài ví dụ thành công chưa đủ chứng minh mệnh đề phổ quát; một phản ví dụ là đủ bác bỏ nó.

## 22. Bài tập tự kiểm tra

### Bài 1: tính khoảng cách

Tính \(d_H(101101,100011)\) và viết vector lỗi.

**Gợi ý lời giải:** XOR là `001110`, có trọng số 3, nên khoảng cách bằng 3.

### Bài 2: từ khoảng cách đến khả năng bảo vệ

Một mã có \(d_{\min}=5\). Nó bảo đảm phát hiện bao nhiêu lỗi trong chế độ chỉ kiểm tra hợp lệ? Sửa được bao nhiêu lỗi?

**Gợi ý lời giải:** Phát hiện mọi lỗi đến 4 bit; sửa mọi lỗi đến 2 bit. Nếu vừa sửa đến 2 bit vừa muốn báo mọi mẫu 3 bit lỗi, cần khoảng cách ít nhất 6 theo điều kiện kết hợp đã nêu.

### Bài 3: phân biệt phát hiện và sửa sai

Gửi `000` bằng mã lặp ba lần nhưng nhận `110`. Bộ kiểm tra thuộc bộ mã và bộ giải mã đa số đưa ra kết quả gì?

**Gợi ý lời giải:** `110` không thuộc \(\{000,111\}\), nên bộ chỉ phát hiện báo lỗi. Bộ đa số chọn `111`, làm sai dữ liệu gốc vì đã có hai lỗi, vượt khả năng sửa một lỗi.

### Bài 4: đọc syndrome

Với ma trận Hamming trong bài, syndrome theo thứ tự ba hàng là \((1,0,1)\). Nếu biết có đúng một lỗi, vị trí lỗi là đâu?

**Gợi ý lời giải:** \(1+2\cdot0+4\cdot1=5\). Nếu không có giới hạn một lỗi, syndrome này có thể đến từ các mẫu lỗi khác, nên không đủ để kết luận chắc chắn vị trí 5 sai.

### Bài 5: lỗi đảo bit và lỗi xóa

Một mã có khoảng cách tối thiểu 5. Nó có bảo đảm khôi phục khi có một lỗi đảo bit và hai vị trí xóa không?

**Gợi ý lời giải:** Có, vì \(2\cdot1+2=4<5\). Với một lỗi đảo bit và ba vị trí xóa, tổng bằng 5 nên điều kiện bảo đảm không còn thỏa; không được tự kết luận mọi trường hợp đều khôi phục duy nhất.

### Bài 6: áp dụng cận Hamming

Có thể có một bộ mã nhị phân dài 5 bit với 8 từ mã, sửa mọi lỗi một bit không?

**Gợi ý lời giải:** Không. Mỗi quả cầu bán kính 1 có \(1+5=6\) chuỗi. Tám quả cầu rời nhau cần 48 chuỗi, trong khi không gian chỉ có \(2^5=32\) chuỗi.

### Bài 7: giới hạn của mã Hamming mở rộng

Mã \((8,4)\) có khoảng cách 4. Vì sao chế độ chỉ phát hiện nhận ra mọi lỗi ba bit, nhưng chế độ SECDED không được bảo đảm xử lý đúng mọi lỗi ba bit?

**Gợi ý lời giải:** Phép kiểm tra thuộc bộ mã sẽ từ chối mọi chuỗi cách từ mã đã gửi 1, 2 hoặc 3 vị trí. Bộ SECDED có thể thấy syndrome và chẵn lẻ giống trường hợp một lỗi rồi chủ động sửa, dẫn đến một từ mã khác. Bảo đảm kết hợp của nó chỉ bao gồm sửa một lỗi và phát hiện hai lỗi.

## 23. Những điểm cần ghi nhớ

Khoảng cách Hamming đếm số vị trí khác nhau và bằng trọng số XOR của hai chuỗi nhị phân. Khoảng cách tối thiểu làm cho những vùng nhiễu quanh các từ mã tách biệt, qua đó tạo khả năng phát hiện và sửa lỗi.

Mã có khoảng cách tối thiểu \(d\) phát hiện được mọi lỗi đến \(d-1\) bit trong chế độ kiểm tra hợp lệ, và sửa được mọi lỗi đến \(\lfloor(d-1)/2\rfloor\) bit. Với cả lỗi đảo bit và lỗi xóa, điều kiện \(2t+s<d\) bảo đảm tính duy nhất.

Mã Hamming \((7,4)\) dùng các syndrome khác nhau để định vị một lỗi, còn mã mở rộng \((8,4)\) hỗ trợ sửa một lỗi và phát hiện hai lỗi. Mọi tuyên bố về bảo vệ dữ liệu phải đi cùng giả thiết về kênh và hành vi giải mã; nhận được một từ mã hợp lệ sau khi sửa chưa đủ chứng minh đó là dữ liệu ban đầu.
