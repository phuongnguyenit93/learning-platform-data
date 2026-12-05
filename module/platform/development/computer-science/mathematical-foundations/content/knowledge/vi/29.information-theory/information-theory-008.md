# Mã tiền tố và bất đẳng thức Kraft

Khi nén dữ liệu, ta gán cho mỗi ký hiệu nguồn một chuỗi bit để biểu diễn nó. Một mã tốt cần vừa tiết kiệm độ dài lưu trữ, vừa cho phép khôi phục chính xác dãy ký hiệu ban đầu. Nếu một từ mã không phải là tiền tố của bất kỳ từ mã nào khác, bộ giải mã có thể nhận biết ngay khi nào một từ mã kết thúc mà không cần dấu phân cách. Cấu trúc này được gọi là **mã tiền tố** (prefix code).

**Bất đẳng thức Kraft** cho biết độ dài các từ mã phải thỏa điều kiện nào để có thể xây dựng một mã tiền tố. Với bảng mã nhị phân, điều kiện là tổng các lũy thừa \(2^{-l_i}\) không vượt quá 1. Với bảng mã có \(r\) ký hiệu trong bảng chữ cái mã, cơ số 2 được thay bằng \(r\). Bất đẳng thức này kết nối cấu trúc cây mã với khả năng thiết kế mã và giới hạn độ dài trung bình trong nén dữ liệu.

## 1. Mã hóa và từ mã

Giả sử nguồn có tập ký hiệu:

\[
\mathcal S=\{s_1,s_2,\ldots,s_n\}.
\]

Một **bộ mã** (code) gán cho mỗi ký hiệu nguồn \(s_i\) một chuỗi hữu hạn trên bảng chữ cái mã \(\mathcal A\). Nếu bảng chữ cái mã có \(r\) ký hiệu, ta có:

\[
|\mathcal A|=r.
\]

Trong mã nhị phân:

\[
\mathcal A=\{0,1\},\qquad r=2.
\]

Chuỗi được gán cho một ký hiệu nguồn gọi là **từ mã** (codeword). Độ dài từ mã \(c_i\) được ký hiệu \(l_i\).

Ví dụ:

| Ký hiệu nguồn | Từ mã | Độ dài |
|---|---|---:|
| A | 0 | 1 |
| B | 10 | 2 |
| C | 11 | 2 |

Ở đây, tập từ mã là \(\{0,10,11\}\), với các độ dài \(1,2,2\).

Khi mã hóa một dãy ký hiệu nguồn, ta nối các từ mã tương ứng lại với nhau. Ví dụ dãy ABC được mã hóa thành:

\[
0\;10\;11=01011.
\]

Vấn đề cần giải quyết là: khi nhận chuỗi bit 01011, bộ giải mã biết phải chia nó thành \(0|10|11\) như thế nào, nếu không có dấu phân cách?

## 2. Tiền tố của một chuỗi

Một chuỗi \(u\) được gọi là **tiền tố** (prefix) của chuỗi \(v\) nếu tồn tại chuỗi \(w\), có thể rỗng, sao cho:

\[
v=uw.
\]

Ví dụ:

- 0 là tiền tố của 01.
- 10 là tiền tố của 1011.
- 101 là tiền tố của 101.
- 11 không phải tiền tố của 1011.

Một chuỗi là tiền tố nghiêm ngặt của chuỗi khác nếu nó ngắn hơn chuỗi kia. Trong định nghĩa mã tiền tố, điều kiện quan trọng là không có từ mã nào là tiền tố nghiêm ngặt của một từ mã khác.

## 3. Mã tiền tố

Một bộ mã được gọi là **mã tiền tố** (prefix code) nếu không có từ mã nào là tiền tố nghiêm ngặt của một từ mã khác.

Ví dụ:

\[
\mathcal C=\{0,10,11\}
\]

là mã tiền tố:

- Từ mã 0 không phải tiền tố của 10 hoặc 11.
- Từ mã 10 và 11 có cùng độ dài nên không thể là tiền tố nghiêm ngặt của nhau.

Ngược lại:

\[
\mathcal D=\{0,01,11\}
\]

không phải mã tiền tố vì từ mã 0 là tiền tố của 01.

### 3.1. Vì sao mã tiền tố giải mã được ngay?

Xét mã \(\{0,10,11\}\). Khi đọc chuỗi bit từ trái sang phải:

1. Nếu bit đầu là 0, ta nhận ngay từ mã 0.
2. Nếu bit đầu là 1, cần đọc thêm bit tiếp theo: 10 hoặc 11.
3. Sau khi nhận một từ mã, bắt đầu đọc từ bit kế tiếp.

Không cần nhìn các bit phía sau để quyết định từ mã hiện tại đã kết thúc. Vì vậy, mã tiền tố là **mã giải mã tức thời** (instantaneous code).

### 3.2. Mã tiền tố và mã giải mã duy nhất

Mã tiền tố luôn giải mã duy nhất (uniquely decodable), nhưng chiều ngược lại không đúng: một mã có thể giải mã duy nhất mà vẫn có từ mã là tiền tố của từ mã khác.

Ví dụ:

\[
\{0,01\}
\]

không phải mã tiền tố vì 0 là tiền tố của 01. Tuy nhiên, mã này vẫn giải mã duy nhất: khi đọc chuỗi mã, nếu gặp 1 thì nó chỉ có thể là phần tiếp theo của từ mã 01; còn 0 đứng trước 1 tạo thành 01, và 0 cuối chuỗi là từ mã 0. Có thể kiểm tra mọi chuỗi mã hóa đều có một cách phân tích duy nhất.

Sự khác biệt:

- Mã tiền tố: có thể giải mã tức thời, không cần chờ thêm ký hiệu để xác định ranh giới.
- Mã giải mã duy nhất: toàn bộ chuỗi mã có một cách phân tích duy nhất, nhưng bộ giải mã có thể phải chờ thêm dữ liệu.

## 4. Biểu diễn mã bằng cây

Mã tiền tố có thể biểu diễn bằng một cây \(r\) nhánh:

- Gốc đại diện cho chuỗi rỗng.
- Mỗi cạnh được gắn một ký hiệu trong bảng chữ cái mã.
- Một đường đi từ gốc đến nút biểu diễn một chuỗi.
- Mỗi từ mã được đặt tại một nút lá được chọn làm nút kết thúc mã.

Với mã nhị phân, mỗi nút có tối đa hai nhánh, gắn nhãn 0 và 1.

Ví dụ mã \(\{0,10,11\}\):

~~~text
          (root)
          /    \
        0       1
       [A]     / \
             0   1
            [B] [C]
~~~

Các từ mã tương ứng với các lá được đánh dấu A, B, C. Không có từ mã nào là tiền tố của từ mã khác vì không có lá được chọn nào nằm trên đường đi đến một lá được chọn khác.

### 4.1. Tiền tố tương ứng với quan hệ tổ tiên

Trong cây mã:

- Nếu từ mã \(u\) là tiền tố của \(v\), nút của \(u\) là tổ tiên của nút \(v\).
- Nếu không có từ mã nào là tiền tố của từ mã khác, không nút kết thúc mã nào là tổ tiên của nút kết thúc mã khác.

Do đó, mã tiền tố tương ứng với việc chọn các nút kết thúc sao cho không nút nào là tổ tiên của nút khác. Các nút như vậy tạo thành một tập lá không giao nhau theo quan hệ tổ tiên.

## 5. Bất đẳng thức Kraft

Cho một bảng mã có \(r\) ký hiệu trong bảng chữ cái mã và các từ mã có độ dài:

\[
l_1,l_2,\ldots,l_n.
\]

Nếu tồn tại mã tiền tố với các độ dài này thì:

\[
\boxed{
\sum_{i=1}^{n}r^{-l_i}\le1.
}
\]

Đây là **bất đẳng thức Kraft** (Kraft inequality).

Với mã nhị phân \(r=2\):

\[
\boxed{
\sum_{i=1}^{n}2^{-l_i}\le1.
}
\]

Mỗi số hạng \(r^{-l_i}\) có thể hiểu là phần dung lượng của cây mã ở độ sâu \(l_i\) được chiếm bởi từ mã thứ \(i\). Tổng dung lượng các từ mã không thể vượt quá toàn bộ cây.

## 6. Chứng minh tính cần thiết của bất đẳng thức Kraft

Giả sử có một mã tiền tố trên bảng chữ cái \(r\) ký hiệu, với các từ mã có độ dài \(l_1,\ldots,l_n\).

Gọi:

\[
L=\max_i l_i.
\]

Xét cây \(r\) nhánh đến độ sâu \(L\). Tổng số nút ở mức \(L\) là:

\[
r^L.
\]

Một từ mã có độ dài \(l_i\) xác định một nút ở mức \(l_i\). Từ nút đó đến mức \(L\) có đúng:

\[
r^{L-l_i}
\]

nút hậu duệ.

Vì mã là tiền tố, không từ mã nào là tổ tiên của từ mã khác. Do đó, các tập hậu duệ ở mức \(L\) tương ứng với những từ mã khác nhau không giao nhau.

Tổng số nút ở mức \(L\) được các từ mã chiếm dụng không vượt quá \(r^L\):

\[
\sum_{i=1}^{n}r^{L-l_i}\le r^L.
\]

Chia hai vế cho \(r^L\):

\[
\boxed{
\sum_{i=1}^{n}r^{-l_i}\le1.
}
\]

Vậy bất đẳng thức Kraft là điều kiện cần đối với độ dài của mọi mã tiền tố.

### 6.1. Trực giác với mã nhị phân

Một bit đầu tiên chiếm một nửa cây mã, tương ứng \(2^{-1}=1/2\). Một từ mã dài 2 chiếm một phần tư, tương ứng \(2^{-2}=1/4\). Một từ mã dài 3 chiếm một phần tám, tương ứng \(2^{-3}=1/8\).

Các vùng được chọn không được chồng lấn nếu mã tiền tố. Tổng phần dung lượng vì vậy không thể lớn hơn 1.

## 7. Điều kiện đủ của bất đẳng thức Kraft

Định lý Kraft cho biết điều kiện trên cũng là điều kiện đủ đối với **tồn tại** một mã tiền tố:

> Với các số nguyên dương \(l_1,\ldots,l_n\), tồn tại một mã tiền tố \(r\)-ary có đúng các độ dài này khi và chỉ khi
>
> \[
> \sum_{i=1}^{n}r^{-l_i}\le1.
> \]

Điều kiện đủ có thể hiểu bằng cách xây dựng các từ mã theo độ dài không giảm. Ta có thể đặt các từ mã vào cây từ nông đến sâu, luôn chọn một nút chưa bị chiếm và không nằm dưới một nút đã được chọn.

### 7.1. Xây dựng mã canonical

Một cách xây dựng cụ thể là tạo mã canonical (mã tiền tố chuẩn tắc):

1. Sắp xếp các ký hiệu theo độ dài từ mã tăng dần; nếu bằng nhau, dùng một thứ tự ký hiệu cố định.
2. Gán từ mã đầu tiên gồm \(l_1\) chữ số 0.
3. Với từ mã tiếp theo có độ dài \(l_i\), tăng giá trị nguyên của từ mã trước lên 1 rồi dịch trái (nhân với \(r^{l_i-l_{i-1}}\)) để mở rộng độ dài.
4. Viết giá trị thu được ở cơ số \(r\), đủ đúng \(l_i\) chữ số bằng cách thêm các chữ số 0 ở đầu.

Khi tổng Kraft không vượt quá 1, các mã được tạo không vượt quá dung lượng của cây và không có mã nào là tiền tố của mã khác.

Ví dụ nhị phân với độ dài:

\[
(l_1,l_2,l_3)=(1,2,2).
\]

Ta nhận được:

| Ký hiệu | Độ dài | Từ mã canonical |
|---|---:|---|
| A | 1 | 0 |
| B | 2 | 10 |
| C | 2 | 11 |

Tổng Kraft:

\[
2^{-1}+2^{-2}+2^{-2}
=\frac12+\frac14+\frac14=1.
\]

Mã được xây dựng là mã tiền tố.

## 8. Ví dụ kiểm tra bất đẳng thức Kraft

### 8.1. Bộ độ dài có thể tạo mã tiền tố

Xét các độ dài nhị phân:

\[
(1,2,3,3).
\]

Ta có:

\[
\begin{aligned}
\sum_i2^{-l_i}
&=2^{-1}+2^{-2}+2^{-3}+2^{-3}\\
&=\frac12+\frac14+\frac18+\frac18\\
&=1.
\end{aligned}
\]

Vì tổng bằng 1, tồn tại mã tiền tố có các độ dài này. Một ví dụ:

\[
\{0,10,110,111\}.
\]

Không từ mã nào là tiền tố của từ mã khác.

### 8.2. Bộ độ dài có phần dung lượng chưa dùng

Xét:

\[
(2,2,2).
\]

Ta có:

\[
\sum_i2^{-l_i}
=3\cdot\frac14=\frac34\le1.
\]

Một mã tiền tố phù hợp là:

\[
\{00,01,10\}.
\]

Phần nhánh 11 chưa được sử dụng. Tổng Kraft bằng \(3/4\), nên còn dung lượng trong cây mã.

### 8.3. Bộ độ dài không thể tạo mã tiền tố

Xét:

\[
(1,1,2).
\]

Tổng Kraft:

\[
\frac12+\frac12+\frac14=\frac54>1.
\]

Không tồn tại mã tiền tố nhị phân có ba độ dài này. Hai từ mã độ dài 1 đã chiếm hết hai nhánh ở mức 1, nên không còn vị trí để đặt từ mã thứ ba.

## 9. Bất đẳng thức Kraft không kiểm tra một phép gán cụ thể

Bất đẳng thức Kraft nói về **bộ độ dài** và sự tồn tại của ít nhất một mã tiền tố có các độ dài đó. Nó không bảo đảm một tập từ mã cụ thể là tiền tố.

Ví dụ, bộ độ dài:

\[
(1,2,2)
\]

thỏa:

\[
2^{-1}+2^{-2}+2^{-2}=1.
\]

Nhưng tập từ mã:

\[
\{0,01,11\}
\]

không phải mã tiền tố vì 0 là tiền tố của 01.

Trong khi đó:

\[
\{0,10,11\}
\]

là mã tiền tố với đúng bộ độ dài trên.

Vì vậy, cần phân biệt:

- Kiểm tra tổng Kraft: xác định bộ độ dài có khả thi hay không.
- Kiểm tra quan hệ tiền tố: xác định cách gán từ mã cụ thể có phải mã tiền tố hay không.

## 10. Mã đầy đủ và tổng Kraft bằng 1

Với một mã tiền tố hữu hạn, nếu:

\[
\sum_{i=1}^{n}r^{-l_i}=1,
\]

thì mã sử dụng hết dung lượng của cây mã theo nghĩa không thể thêm một từ mã mới mà vẫn giữ tính tiền tố. Mã như vậy thường được gọi là **mã tiền tố đầy đủ** (complete prefix code).

Nếu tổng Kraft nhỏ hơn 1, cây còn vùng chưa được chiếm và có thể còn chỗ để thêm từ mã, tùy cấu trúc mã hiện tại.

Ví dụ:

- \(\{0,10,11\}\) có tổng Kraft bằng 1 và là mã đầy đủ.
- \(\{00,01,10\}\) có tổng Kraft \(3/4\), còn nhánh 11 có thể được dùng thêm.

Không nên suy luận rằng mọi mã có tổng Kraft nhỏ hơn 1 đều có thể thêm một từ mã với độ dài tùy ý; độ dài mới còn phải phù hợp với dung lượng còn lại.

## 11. Liên hệ với bất đẳng thức Kraft–McMillan

Bất đẳng thức Kraft ban đầu mô tả độ dài của mã tiền tố. Một kết quả mạnh hơn, gọi là **bất đẳng thức Kraft–McMillan**, phát biểu rằng mọi mã giải mã duy nhất trên bảng chữ cái \(r\) ký hiệu cũng phải thỏa:

\[
\boxed{
\sum_{i=1}^{n}r^{-l_i}\le1.
}
\]

Điểm khác nhau:

- Kraft: điều kiện cần và đủ để tồn tại mã tiền tố với bộ độ dài cho trước.
- Kraft–McMillan: điều kiện cần cho một mã giải mã duy nhất; nếu bất đẳng thức thỏa, luôn có thể xây dựng một mã tiền tố với cùng bộ độ dài.

Do đó, nếu một bộ độ dài vi phạm bất đẳng thức Kraft, không chỉ mã tiền tố mà cả mã giải mã duy nhất cũng không thể có các độ dài đó.

## 12. Độ dài trung bình và entropy nguồn

Giả sử ký hiệu nguồn \(s_i\) xuất hiện với xác suất \(p_i\), trong đó:

\[
\sum_{i=1}^{n}p_i=1.
\]

Nếu từ mã tương ứng có độ dài \(l_i\), độ dài mã trung bình là:

\[
\boxed{\overline L=\sum_{i=1}^{n}p_i l_i}.
\]

Entropy của nguồn trên bảng chữ cái mã cơ số \(r\):

\[
\boxed{
H_r(S)=-\sum_{i=1}^{n}p_i\log_r p_i.
}
\]

Với mã giải mã duy nhất, bất đẳng thức Kraft–McMillan dẫn đến giới hạn:

\[
\boxed{H_r(S)\le\overline L}.
\]

Nghĩa là độ dài mã trung bình không thể nhỏ hơn entropy của nguồn khi dùng mã không mất dữ liệu theo từng ký hiệu.

Với mã nhị phân, entropy được đo bằng bit. Với bảng chữ cái mã có \(r\) ký hiệu, entropy được đo bằng đơn vị chữ số cơ số \(r\).

### 12.1. Ví dụ

Giả sử nguồn có ba ký hiệu:

| Ký hiệu | Xác suất | Từ mã | Độ dài |
|---|---:|---|---:|
| A | 0.5 | 0 | 1 |
| B | 0.25 | 10 | 2 |
| C | 0.25 | 11 | 2 |

Độ dài trung bình:

\[
\overline L=0.5\cdot1+0.25\cdot2+0.25\cdot2=1.5
\]

bit/ký hiệu.

Entropy:

\[
\begin{aligned}
H(S)
&=-0.5\log_2 0.5\\
&\quad-0.25\log_2 0.25
-0.25\log_2 0.25\\
&=0.5+0.5+0.5\\
&=1.5\text{ bit}.
\end{aligned}
\]

Trong ví dụ này:

\[
\overline L=H(S)=1.5.
\]

Mã đạt đúng cận entropy.

## 13. Ứng dụng trong nén dữ liệu

### 13.1. Mã hóa độ dài biến thiên

Nếu các ký hiệu nguồn có xác suất khác nhau, ta có thể gán từ mã ngắn hơn cho ký hiệu thường xuất hiện và từ mã dài hơn cho ký hiệu hiếm. Mã tiền tố cho phép nối các từ mã mà vẫn giải mã tức thời.

Ví dụ, trong mã:

\[
A\mapsto0,\quad B\mapsto10,\quad C\mapsto11,
\]

nếu A xuất hiện thường xuyên hơn B và C, mã có thể tiết kiệm độ dài trung bình so với mã độ dài cố định.

### 13.2. Thuật toán Huffman

Thuật toán Huffman xây dựng một mã tiền tố có độ dài trung bình tối ưu cho phân phối xác suất ký hiệu đã biết, trong lớp mã tiền tố nhị phân. Ý tưởng là ghép hai ký hiệu có xác suất nhỏ nhất thành một nút mới, lặp lại cho đến khi tạo được cây mã.

Sau khi có cây, độ sâu của lá tương ứng với độ dài từ mã. Vì các ký hiệu được đặt ở lá nên mã thu được là mã tiền tố. Bất đẳng thức Kraft bảo đảm bộ độ dài của cây hợp lệ.

### 13.3. Truyền dữ liệu và giải mã luồng

Với mã tiền tố, bộ giải mã có thể xử lý luồng bit từ trái sang phải và phát ra ký hiệu ngay khi chạm đến một nút lá. Điều này hữu ích trong truyền dữ liệu, đọc luồng và giải mã tuần tự.

Nếu dùng mã chỉ giải mã duy nhất nhưng không tiền tố, bộ giải mã có thể cần nhìn trước thêm bit hoặc cần biết điểm kết thúc của toàn bộ thông điệp.

## 14. Quy trình kiểm tra và thiết kế mã tiền tố

Khi được cho một bộ độ dài hoặc một tập từ mã:

1. Xác định bảng chữ cái mã có \(r\) ký hiệu.
2. Ghi độ dài \(l_i\) của từng từ mã.
3. Tính tổng Kraft:
   \[
   K=\sum_i r^{-l_i}.
   \]
4. Nếu \(K>1\), bộ độ dài không thể tạo mã tiền tố.
5. Nếu \(K\le1\), có thể xây dựng một mã tiền tố có các độ dài đó.
6. Nếu đã có tập từ mã cụ thể, kiểm tra riêng xem có từ mã nào là tiền tố của từ mã khác không.
7. Nếu có xác suất nguồn, tính độ dài trung bình \(\overline L\) và so sánh với entropy.

Với mã canonical, sắp xếp các ký hiệu theo độ dài rồi sinh từ mã theo thứ tự cố định. Cách này giúp lưu trữ bảng mã gọn: bộ giải mã có thể tái tạo từ mã từ danh sách độ dài và thứ tự ký hiệu mà không cần lưu toàn bộ chuỗi bit.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Nghĩ mã tiền tố chỉ cần giải mã duy nhất | Giải mã duy nhất không nhất thiết giải mã tức thời | Kiểm tra không từ mã nào là tiền tố nghiêm ngặt của từ mã khác |
| Dùng \(2^{-l_i}\) cho bảng chữ cái có \(r\) ký hiệu | Cơ số phải bằng kích thước bảng chữ cái mã | Dùng \(r^{-l_i}\) |
| Coi tổng Kraft nhỏ hơn 1 là mã không hợp lệ | Đây là bộ độ dài khả thi, chỉ còn dung lượng chưa dùng | Dùng điều kiện \(\le1\) |
| Cho rằng tổng Kraft thỏa là tập từ mã cụ thể chắc chắn tiền tố | Bất đẳng thức chỉ kiểm tra bộ độ dài | Kiểm tra quan hệ tiền tố riêng |
| Cho rằng tổng Kraft lớn hơn 1 vẫn có thể sắp xếp lại từ mã | Không cách gán nào khắc phục được thiếu dung lượng | Chọn bộ độ dài khác |
| Nhầm độ dài mã với xác suất ký hiệu | \(l_i\) là số ký hiệu mã, \(p_i\) là xác suất nguồn | Phân biệt hai đại lượng trong công thức |
| Cho rằng mã có độ dài trung bình nhỏ nhất luôn có từng từ mã ngắn nhất | Tối ưu là tổng có trọng số theo xác suất | Xem xét cả \(p_i\) và \(l_i\) |
| Áp dụng entropy theo cơ số 2 cho mã \(r\)-ary mà không đổi đơn vị | Đơn vị entropy phụ thuộc cơ số logarit | Dùng \(\log_r\) cho độ dài tính theo chữ số cơ số \(r\) |
| Quên rằng từ mã nằm ở lá của cây | Nút trung gian có hậu duệ và tạo quan hệ tiền tố | Chỉ chọn các nút kết thúc không có quan hệ tổ tiên |
| Dùng bất đẳng thức Kraft như chứng minh mã giải mã duy nhất cụ thể | Kraft–McMillan là điều kiện về độ dài, không thay thế kiểm tra cách giải mã | Phân biệt tính khả thi độ dài với tính chất của phép gán |

## 16. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa mã tiền tố. Vì sao mã tiền tố có thể giải mã tức thời?

**Câu 2.** Tập từ mã \(\{0,10,11\}\) có phải mã tiền tố không? Giải thích.

**Câu 3.** Tập từ mã \(\{0,01,11\}\) có phải mã tiền tố không? Bất đẳng thức Kraft của bộ độ dài có thỏa không?

**Câu 4.** Kiểm tra bộ độ dài nhị phân \((2,2,2,3)\) có thể tạo mã tiền tố không.

**Câu 5.** Một mã nhị phân có các độ dài \((1,1,2)\). Chứng minh không tồn tại mã tiền tố với bộ độ dài này.

**Câu 6.** Viết bất đẳng thức Kraft cho bảng chữ cái mã có 4 ký hiệu.

**Câu 7.** Phân biệt bất đẳng thức Kraft và Kraft–McMillan.

**Câu 8.** Một nguồn có xác suất \((0.5,0.25,0.25)\) và mã có độ dài \((1,2,2)\). Tính độ dài trung bình và entropy nhị phân.

### Gợi ý đáp án

1. Không từ mã nào là tiền tố nghiêm ngặt của từ mã khác. Khi đọc từ trái sang phải, ngay khi một từ mã kết thúc thì không cần nhìn thêm bit để xác định ranh giới.
2. Có. Không từ mã nào là tiền tố của từ mã khác.
3. Không, vì 0 là tiền tố của 01. Tuy nhiên bộ độ dài \((1,2,2)\) thỏa Kraft với tổng bằng 1; một cách gán khác như \(\{0,10,11\}\) là mã tiền tố.
4. \(2^{-2}+2^{-2}+2^{-2}+2^{-3}=3/4+1/8=7/8\le1\), nên tồn tại mã tiền tố.
5. \(2^{-1}+2^{-1}+2^{-2}=5/4>1\), vi phạm Kraft.
6. \(\sum_i4^{-l_i}\le1\).
7. Kraft cho điều kiện cần và đủ để tồn tại mã tiền tố với bộ độ dài; Kraft–McMillan cho điều kiện cần đối với mọi mã giải mã duy nhất.
8. \(\overline L=0.5(1)+0.25(2)+0.25(2)=1.5\) bit; \(H=-0.5\log_2 0.5-2(0.25\log_2 0.25)=1.5\) bit.

## Kết luận

Mã tiền tố là bộ mã trong đó không từ mã nào là tiền tố nghiêm ngặt của từ mã khác, nhờ vậy có thể giải mã tức thời. Với bảng chữ cái mã \(r\)-ary và độ dài từ mã \(l_i\), bất đẳng thức Kraft \(\sum_i r^{-l_i}\le1\) là điều kiện cần và đủ để tồn tại một mã tiền tố có các độ dài đó. Cây mã giải thích trực quan tổng Kraft như phần dung lượng được sử dụng; mã canonical cung cấp cách xây dựng cụ thể. Kraft–McMillan mở rộng điều kiện cần sang mã giải mã duy nhất, còn entropy đặt giới hạn dưới cho độ dài trung bình. Những kết quả này là nền tảng toán học cho nén dữ liệu không mất mát và thiết kế mã hiệu quả.
