# Mô hình hóa lựa chọn lặp bằng tích các hàm sinh

## 1. Khi một phương án được xác định bởi số lần chọn từng loại

Xét bài toán có nhiều loại vật phẩm. Mỗi loại có một trọng lượng, chi phí hoặc độ dài, và có thể được chọn nhiều lần. Ta muốn đếm số cách tạo một tổng cho trước.

Ví dụ, có các đồng xu mệnh giá 2, 3 và 5. Một phương án đổi tiền được xác định bởi bộ:

\[
(k_1,k_2,k_3),
\]

trong đó \(k_i\) là số đồng xu của loại tương ứng. Tổng giá trị là:

\[
2k_1+3k_2+5k_3.
\]

Nếu không xét thứ tự các đồng xu, mỗi bộ số lượng là đúng một phương án. Đây là tình huống đặc biệt phù hợp với **tích các hàm sinh**: mỗi thừa số mô tả số lần chọn một loại, còn hệ số của tích áp đặt điều kiện tổng.

Trong chương **Hàm sinh**, bài học này tập trung vào cách chuyển các điều kiện như “không giới hạn”, “ít nhất”, “tối đa” hoặc “chỉ được chọn số lần chẵn” thành từng thừa số. Đây là cách mô hình hóa có thể kiểm tra từng bước, hữu ích cho bài toán tổ hợp, lập kế hoạch tài nguyên và quy hoạch động trong khoa học máy tính.

## 2. Định nghĩa mô hình và các giả thiết

Có \(m\) loại được phân biệt, với trọng lượng nguyên dương:

\[
w_1,w_2,\ldots,w_m>0.
\]

Số lần chọn loại \(i\) là \(k_i\), thuộc một tập cho phép \(K_i\subseteq\{0,1,2,\ldots\}\). Tổng trọng lượng cần đạt là \(N\ge0\):

\[
\sum_{i=1}^{m}w_ik_i=N.
\]

Ta giả sử:

- Các bản sao trong cùng một loại không phân biệt với nhau.
- Các loại khác nhau vẫn được phân biệt, kể cả khi có cùng trọng lượng.
- Không xét thứ tự sắp các vật phẩm đã chọn.
- Một bộ số lượng hợp lệ tương ứng đúng một phương án.

Nếu mỗi bản sao có mã riêng, hoặc thứ tự xuất hiện có ý nghĩa, đây là một mô hình khác và cần thay đổi hàm sinh.

Trọng lượng dương bảo đảm khi tổng bằng \(N\), mỗi \(k_i\) đều bị chặn bởi \(\lfloor N/w_i\rfloor\). Vì vậy số phương án ở mỗi tổng là hữu hạn, ngay cả khi cho phép lặp không giới hạn.

## 3. Thừa số cho một loại được lặp không giới hạn

Với một loại trọng lượng \(w\), các lựa chọn số lần là:

\[
0,1,2,3,\ldots
\]

Tương ứng, đóng góp vào tổng là:

\[
0,w,2w,3w,\ldots
\]

Hàm sinh của loại đó là:

\[
1+x^w+x^{2w}+x^{3w}+\cdots
=\boxed{\frac1{1-x^w}}.
\]

Hệ số của mỗi số hạng bằng 1, vì với mỗi số lượng \(k\), có đúng một lựa chọn: lấy \(k\) bản sao không phân biệt của loại đó.

Biến \(x\) đánh dấu tổng trọng lượng. Số mũ \(wk\) không phải số vật phẩm, trừ khi \(w=1\).

## 4. Tích các thừa số và ý nghĩa của hệ số

Nếu mọi loại đều được lặp không giới hạn, hàm sinh là:

\[
\boxed{F(x)=\prod_{i=1}^{m}\frac1{1-x^{w_i}}.}
\]

Để chứng minh, khai triển từng thừa số:

\[
F(x)=\prod_{i=1}^{m}\left(\sum_{k_i\ge0}x^{w_ik_i}\right).
\]

Chọn một hạng tử từ mỗi thừa số tương đương với chọn một bộ số lượng \((k_1,\ldots,k_m)\). Tích các hạng tử là:

\[
x^{w_1k_1+\cdots+w_mk_m}.
\]

Vì mỗi bộ đóng góp hệ số 1, ta có:

\[
\boxed{[x^N]F(x)
=\#\{(k_1,\ldots,k_m)\in\mathbb Z_{\ge0}^{m}:
\sum_iw_ik_i=N\}.}
\]

Đây là lập luận cốt lõi của phương pháp. Mọi biến đổi đại số sau đó chỉ là cách tính hệ số của mô hình đã được xây dựng.

### Trường hợp tổng bằng 0

Nếu mọi loại đều cho phép chọn 0 lần, có đúng một phương án tổng bằng 0: không chọn gì. Vì vậy hệ số hằng của tích là 1.

Nếu có loại bắt buộc phải chọn ít nhất một lần, tổng trọng lượng tối thiểu có thể dương và hệ số hằng phải bằng 0.

## 5. Ví dụ hoàn chỉnh: đổi tổng 10 bằng các loại 2, 3 và 5

Hàm sinh là:

\[
F(x)=\frac1{(1-x^2)(1-x^3)(1-x^5)}.
\]

Cần tính \([x^{10}]F(x)\), tức số nghiệm:

\[
2u+3v+5w=10,\qquad u,v,w\ge0.
\]

Phân loại theo số đồng xu mệnh giá 5:

| \(w\) | Phương trình còn lại | Các nghiệm \((u,v)\) | Số cách |
|---:|---|---|---:|
| 0 | \(2u+3v=10\) | \((5,0),(2,2)\) | 2 |
| 1 | \(2u+3v=5\) | \((1,1)\) | 1 |
| 2 | \(2u+3v=0\) | \((0,0)\) | 1 |

Vậy:

\[
\boxed{[x^{10}]F(x)=4.}
\]

Bốn phương án là:

\[
2+2+2+2+2,\quad2+2+3+3,\quad2+3+5,\quad5+5.
\]

Việc viết \(2+3+5\) hay \(5+2+3\) không tạo phương án mới trong bài toán này.

## 6. Bảng thừa số cho các giới hạn lặp

Xét một loại trọng lượng \(w>0\). Tập số lần được phép quyết định thừa số như sau:

| Số lần chọn \(k\) được phép | Hàm sinh |
|---|---|
| \(k\ge0\) | \(1/(1-x^w)\) |
| \(k\in\{0,1\}\) | \(1+x^w\) |
| \(0\le k\le b\) | \(1+x^w+\cdots+x^{bw}=(1-x^{(b+1)w})/(1-x^w)\) |
| \(k\ge a\) | \(x^{aw}/(1-x^w)\) |
| \(a\le k\le b\) | \(x^{aw}(1-x^{(b-a+1)w})/(1-x^w)\) |
| \(k\) là bội không âm của \(d\ge1\) | \(1/(1-x^{dw})\) |
| \(k=r+dt\), \(t\ge0\), \(0\le r<d\) | \(x^{rw}/(1-x^{dw})\) |
| \(k\in K\), tập cho phép bất kỳ | \(\sum_{k\in K}x^{wk}\) |

Với các giới hạn hữu hạn, giả sử \(0\le a\le b\). Công thức thương là cách viết gọn của một đa thức; không có lựa chọn vượt quá giới hạn đã cho.

Đối với điều kiện về số lần chọn, phải nhân số lần với trọng lượng trong số mũ. Chẳng hạn, “chọn số lần chẵn” đối với loại trọng lượng 3 tạo các số mũ \(0,6,12,\ldots\), nên thừa số là \(1/(1-x^6)\).

## 7. Ví dụ kết hợp nhiều điều kiện cục bộ

Có ba loại trọng lượng 1, 2 và 3. Đặt số lượng lần lượt là \(a,b,c\), với:

\[
0\le a\le2,\qquad b\ge1,\qquad c\text{ chẵn và không âm}.
\]

Hàm sinh của từng loại:

\[
A(x)=1+x+x^2,
\]

\[
B(x)=x^2+x^4+x^6+\cdots=\frac{x^2}{1-x^2},
\]

\[
C(x)=1+x^6+x^{12}+\cdots=\frac1{1-x^6}.
\]

Tích là:

\[
\boxed{F(x)=(1+x+x^2)\frac{x^2}{1-x^2}\frac1{1-x^6}.}
\]

Hệ số của \(x^8\) đếm nghiệm \(a+2b+3c=8\) đáp ứng các điều kiện. Có ba nghiệm:

\[
(a,b,c)=(0,4,0),(2,3,0),(0,1,2).
\]

Do đó \([x^8]F(x)=3\).

Từng thừa số xử lý điều kiện của riêng một loại. Phép lấy hệ số cuối cùng liên kết chúng bằng tổng trọng lượng.

## 8. Tách trước số lượng bắt buộc

Giả sử mỗi loại \(i\) phải được chọn ít nhất \(a_i\) lần. Viết:

\[
k_i=a_i+t_i,\qquad t_i\ge0.
\]

Tổng trọng lượng bắt buộc là:

\[
L=\sum_iw_ia_i.
\]

Hàm sinh có dạng:

\[
\boxed{F(x)=x^L\prod_i\frac1{1-x^{w_i}}.}
\]

Vì vậy:

\[
[x^N]F(x)
=[x^{N-L}]\prod_i\frac1{1-x^{w_i}}.
\]

Nếu \(N<L\), số cách bằng 0. Phương pháp này chuyển một bài toán có cận dưới thành bài toán không âm bằng cách giảm tổng còn phải phân phối.

Nếu còn có cận trên \(k_i\le b_i\), biến mới thỏa \(0\le t_i\le b_i-a_i\); cần giữ cả điều kiện này trong thừa số sau khi tách.

## 9. Trọng lượng trùng nhau không nhất thiết là loại trùng nhau

Giả sử có hạt đỏ và hạt xanh, mỗi hạt đều nặng 1, mỗi màu được lặp không giới hạn. Nếu màu là một phần của phương án, ta có hai loại riêng:

\[
F(x)=\frac1{(1-x)^2}.
\]

Với tổng trọng lượng 2, có ba lựa chọn: hai đỏ, một đỏ một xanh, hai xanh. Hệ số \(x^2\) bằng 3.

Nếu chỉ quan tâm tổng số hạt và bỏ qua màu hoàn toàn, hai màu không còn là hai loại trong mô hình. Khi đó thừa số đúng là \(1/(1-x)\), có hệ số bằng 1 ở mọi tổng.

Tương tự, nếu danh sách mệnh giá tiền chứa hai lần số 2 chỉ vì dữ liệu nhập bị lặp, thường cần loại bản ghi trùng trước khi đếm cách đổi tiền. Giữ hai thừa số \(1/(1-x^2)\) chỉ đúng khi hai loại trọng lượng 2 thực sự được phân biệt.

### Nhiều biến thể trong một loại

Nếu một trọng lượng \(w\) có \(r\) biến thể phân biệt, mỗi biến thể được lặp và thứ tự không có ý nghĩa, chúng đóng góp:

\[
\frac1{(1-x^w)^r}.
\]

Số cách chọn tổng cộng \(k\) vật phẩm trong các biến thể đó là:

\[
\binom{k+r-1}{r-1}.
\]

Không dùng ngay \(r^k\): giá trị đó đếm chuỗi \(k\) lựa chọn biến thể có thứ tự, là một đối tượng khác.

## 10. Vì sao mô hình này không đếm thứ tự?

Mỗi thừa số được dành cho một loại. Khi chọn hạng tử \(x^{w_ik_i}\), ta chỉ chọn số lượng \(k_i\), không chọn vị trí các vật phẩm trong một dãy.

Với các trọng lượng 2, 3 và 5, tổng 5 có hai bộ số lượng: một vật phẩm loại 5, hoặc một loại 2 cùng một loại 3.

Nếu thứ tự có ý nghĩa, các dãy tổng 5 là:

\[
(5),\quad(2,3),\quad(3,2),
\]

có ba phương án.

Đối với dãy tùy độ dài, một phần tử có OGF:

\[
T(x)=x^2+x^3+x^5.
\]

Hàm sinh của các dãy là:

\[
1+T(x)+T(x)^2+\cdots
=\boxed{\frac1{1-x^2-x^3-x^5}}.
\]

Trong khi đó, lựa chọn theo số lượng từng loại có OGF:

\[
\boxed{\frac1{(1-x^2)(1-x^3)(1-x^5)}}.
\]

Hai biểu thức khác nhau vì một bên lưu thứ tự của các lần chọn, bên kia lưu một bộ số lượng.

## 11. Đánh dấu thêm tổng số vật phẩm

Biến \(x\) đang đánh dấu tổng trọng lượng. Nếu cần đồng thời biết tổng số vật phẩm, dùng thêm biến \(y\).

Chọn \(k_i\) bản sao loại \(i\) đóng góp:

\[
y^{k_i}x^{w_ik_i}.
\]

Với lặp không giới hạn:

\[
\boxed{F(x,y)=\prod_{i=1}^{m}\frac1{1-yx^{w_i}}.}
\]

Khi đó:

\[
\boxed{[x^Ny^r]F(x,y)}
\]

đếm số phương án có tổng trọng lượng \(N\) và đúng \(r\) vật phẩm.

### Ví dụ

Với trọng lượng 2, 3 và 5:

\[
F(x,y)=\frac1{(1-yx^2)(1-yx^3)(1-yx^5)}.
\]

Trong bốn phương án tổng 10 đã liệt kê:

- \(5+5\) có 2 vật phẩm.
- \(2+3+5\) có 3 vật phẩm.
- \(2+2+3+3\) có 4 vật phẩm.
- \(2+2+2+2+2\) có 5 vật phẩm.

Vì vậy mỗi hệ số \([x^{10}y^r]F(x,y)\) bằng 1 với \(r=2,3,4,5\), và bằng 0 với các \(r\) khác.

Phải phân biệt “đúng \(r\) vật phẩm” với “đúng \(r\) loại được dùng”. Trong mô hình hiện tại, mỗi bản sao làm tăng số mũ của \(y\) thêm 1.

## 12. Tính hệ số bằng nhân cắt bậc

Nếu chỉ cần tổng đến \(N\), không cần giữ vô hạn số hạng:

\[
\frac1{1-x^{w_i}}
\equiv
1+x^{w_i}+\cdots+x^{\lfloor N/w_i\rfloor w_i}
\pmod{x^{N+1}}.
\]

Ký hiệu đồng dư ở đây nghĩa là các hệ số từ bậc 0 đến \(N\) giống nhau.

Có thể nhân lần lượt các đa thức cắt bậc, sau mỗi lần bỏ số hạng có bậc lớn hơn \(N\). Việc cắt là an toàn vì mọi số mũ đều không âm: những bậc đã vượt \(N\) không thể quay lại đóng góp cho bậc \(N\) khi nhân tiếp.

Cách này áp dụng cả cho tập số lần cho phép không đều, chẳng hạn \(K_i=\{0,2,5\}\), với thừa số \(1+x^{2w_i}+x^{5w_i}\).

## 13. Quy hoạch động là cách nhân các thừa số

Với các loại lặp không giới hạn, có thể tính hệ số bằng một mảng:

```text
ways[0] = 1
ways[1..N] = 0

for each distinct type with positive weight w:
    for total from w to N, in increasing order:
        ways[total] = ways[total] + ways[total - w]
```

Sau khi xử lý một số loại đầu, `ways[s]` là số cách tạo tổng `s` bằng những loại đó.

### Vì sao vòng tổng đi tăng dần?

Gọi `old[s]` là hệ số trước khi thêm loại trọng lượng \(w\), và `new[s]` là hệ số sau khi nhân với \(1/(1-x^w)\). Ta có:

\[
\boxed{new[s]=old[s]+new[s-w],}
\]

với `new[t] = 0` khi \(t<0\).

- `old[s]` đếm những phương án không dùng loại mới.
- `new[s-w]` đếm những phương án dùng ít nhất một bản sao: bỏ một bản sao loại mới sẽ giảm tổng đi \(w\), và vẫn cho phép dùng tiếp loại đó.

Khi cập nhật tại chỗ theo tổng tăng dần, `ways[total - w]` đã là giá trị của hàng mới, nên cho phép lặp không giới hạn.

### Nếu mỗi loại chỉ được dùng một lần

Thừa số là \(1+x^w\), và cần hệ thức:

\[
new[s]=old[s]+old[s-w].
\]

Cập nhật tại chỗ phải đi tổng **giảm dần**, để `ways[total - w]` vẫn là giá trị trước khi dùng loại mới. Nếu đi tăng dần, một vật phẩm có thể bị dùng lại nhiều lần.

### Nếu đổi thứ tự hai vòng lặp

Với vòng ngoài chạy theo tổng và vòng trong thử từng trọng lượng, truy hồi thường phân loại theo vật phẩm cuối cùng và đếm các dãy có thứ tự. Vì vậy thứ tự vòng lặp thể hiện một lựa chọn mô hình toán học, không chỉ là chi tiết cài đặt.

Với \(m\) loại và tổng tối đa \(N\), cách tính cho lặp không giới hạn dùng \(O(mN)\) phép cộng và \(O(N)\) ô nhớ. Nếu cần số lượng chính xác lớn, phải dùng kiểu số nguyên đủ lớn; chi phí số học còn phụ thuộc vào độ dài các số.

## 14. Tích vô hạn và phân hoạch số nguyên

Nếu cho phép mọi trọng lượng nguyên dương \(1,2,3,\ldots\), mỗi trọng lượng được lặp không giới hạn và không xét thứ tự, ta có:

\[
\boxed{P(x)=\prod_{j=1}^{\infty}\frac1{1-x^j}.}
\]

Hệ số \([x^N]P(x)\) đếm số phân hoạch của số nguyên \(N\): các cách viết \(N\) thành tổng các số nguyên dương, không xét thứ tự.

Ví dụ, với \(N=4\), có:

\[
4,\quad3+1,\quad2+2,\quad2+1+1,\quad1+1+1+1,
\]

nên hệ số bằng 5.

Tích vô hạn này hợp lệ theo nghĩa hình thức vì để lấy hệ số bậc \(N\), các thừa số có \(j>N\) chỉ đóng góp lựa chọn hằng 1. Do đó chỉ cần tích hữu hạn:

\[
\prod_{j=1}^{N}\frac1{1-x^j}.
\]

Đây là phân hoạch của **số nguyên**, khác với phân hoạch của một **tập có nhãn** được đếm bằng số Bell.

## 15. Những điểm dễ làm mô hình sai

| Vấn đề | Cách xử lý |
|---|---|
| Cho rằng mỗi lần chọn tạo một vị trí mới trong dãy | Tích theo loại chỉ ghi số lượng; muốn đếm thứ tự phải đổi mô hình |
| Trộn số lượng và trọng lượng | Chọn \(k\) lần loại trọng lượng \(w\) tạo số mũ \(wk\) |
| Thêm hai loại cùng trọng lượng dù chúng không được phân biệt | Xác định rõ loại thực sự trước khi lập tích |
| Bỏ một loại có cùng trọng lượng nhưng nhãn khác | Nếu nhãn quan trọng, phải giữ các thừa số riêng |
| Lặp không giới hạn một loại trọng lượng 0 | Có thể tạo vô hạn phương án cùng tổng; mô hình hữu hạn theo kích thước thất bại |
| Dùng vòng tổng tăng dần cho vật phẩm chỉ dùng một lần | Sẽ cho phép dùng lại; cần cập nhật giảm dần |
| Chỉ xét ước chung mà kết luận luôn có nghiệm | Điều kiện chia hết là cần, nhưng chưa đủ với tổng nhỏ |
| Tính số lượng bằng kiểu số dễ tràn | Dùng số nguyên lớn hoặc phạm vi số phù hợp yêu cầu |

Nếu mọi trọng lượng đều chia hết cho \(d\), tổng đạt được cũng phải chia hết cho \(d\). Tuy nhiên, \(d=\gcd(w_1,\ldots,w_m)\) chia hết \(N\) chưa bảo đảm có nghiệm không âm. Ví dụ, trọng lượng 4 và 6 có ước chung lớn nhất 2, nhưng không thể tạo tổng 2.

Nếu loại trọng lượng 0 chỉ được chọn hữu hạn lần, mô hình vẫn có thể hợp lệ: cho phép từ 0 đến \(b\) lần tạo thừa số hằng \(b+1\), vì có \(b+1\) số lượng khác nhau cùng đóng góp trọng lượng 0. Trường hợp gây vấn đề là lặp không giới hạn.

## 16. Bài tập tự kiểm tra

### Bài 1 — Lập tích cơ bản

Có các loại trọng lượng 1, 3 và 4, lặp không giới hạn, không xét thứ tự. Viết hàm sinh đếm số cách tạo tổng \(N\).

**Lời giải.**

\[
F(x)=\frac1{(1-x)(1-x^3)(1-x^4)},
\]

và đáp án là \([x^N]F(x)\).

### Bài 2 — Lặp có giới hạn

Loại trọng lượng 2 dùng tối đa ba lần; loại trọng lượng 5 dùng ít nhất một lần. Viết hàm sinh.

**Lời giải.**

\[
F(x)=(1+x^2+x^4+x^6)\frac{x^5}{1-x^5}.
\]

Hệ số ở các bậc nhỏ hơn 5 đều bằng 0.

### Bài 3 — Số lần chọn lẻ

Một loại trọng lượng 3 chỉ được chọn số lần lẻ. Tìm thừa số hàm sinh.

**Lời giải.** Các số lần là \(1,3,5,\ldots\), nên:

\[
x^3+x^9+x^{15}+\cdots=\frac{x^3}{1-x^6}.
\]

### Bài 4 — Đếm và kiểm tra trực tiếp

Có các loại trọng lượng 2 và 3, lặp không giới hạn. Có bao nhiêu cách tạo tổng 12?

**Lời giải.** Cần nghiệm \(2u+3v=12\). Giá trị \(v\) phải chẵn và không vượt 4, nên có ba nghiệm \((u,v)=(6,0),(3,2),(0,4)\). Do đó:

\[
[x^{12}]\frac1{(1-x^2)(1-x^3)}=3.
\]

### Bài 5 — Đúng số vật phẩm

Với trọng lượng 1 và 2, lặp không giới hạn, có bao nhiêu cách tạo tổng 7 bằng đúng bốn vật phẩm?

**Lời giải.** Cần \(u+2v=7\) và \(u+v=4\). Suy ra \(v=3,u=1\), có một phương án. Đây là hệ số:

\[
[x^7y^4]\frac1{(1-yx)(1-yx^2)}=1.
\]

Tích hàm sinh mô tả lựa chọn lặp bằng cách dành một thừa số cho mỗi loại. Khi số mũ biểu diễn đúng đóng góp vào tổng và mỗi bộ số lượng xác định duy nhất một phương án, việc lấy hệ số sẽ kết hợp chính xác mọi điều kiện cục bộ thành phép đếm toàn cục.