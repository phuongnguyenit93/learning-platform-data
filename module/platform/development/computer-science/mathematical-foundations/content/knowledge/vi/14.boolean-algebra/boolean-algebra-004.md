# Hàm Boolean và bảng giá trị

Trong khoa học máy tính, nhiều quyết định được biểu diễn bằng hai trạng thái: đúng hoặc sai, bật hoặc tắt, có hoặc không. Đại số Boolean mô tả các trạng thái này bằng hai giá trị \(0\) và \(1\), cùng những phép toán như AND, OR và NOT. Một **hàm Boolean** nhận một hoặc nhiều biến Boolean làm đầu vào và trả về một giá trị Boolean. **Bảng giá trị** (truth table) liệt kê đầu ra của hàm cho mọi tổ hợp đầu vào có thể có.

Hàm Boolean và bảng giá trị là nền tảng để mô tả điều kiện trong chương trình, thiết kế mạch logic, kiểm tra biểu thức và tối giản mạch số. Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối logic mệnh đề với cách mô hình hóa và phân tích các phép tính rời rạc.

## 1. Giá trị Boolean và biến Boolean

Một biến Boolean chỉ nhận một trong hai giá trị:

- \(0\): sai (false), tắt hoặc không thỏa điều kiện.
- \(1\): đúng (true), bật hoặc thỏa điều kiện.

Ta thường dùng các chữ \(A,B,C,\ldots\) để đặt tên biến Boolean. Một phép gán như \(A=1\), \(B=0\) xác định trạng thái của các biến trong một lần đánh giá biểu thức.

Trong toán học, \(0\) và \(1\) là hai giá trị của tập:

\[
\mathbb B=\{0,1\}.
\]

Trong chương trình, Boolean thường được biểu diễn bằng kiểu logic hoặc bằng bit. Cách biểu diễn có thể khác nhau giữa ngôn ngữ lập trình và phần cứng, nhưng mô hình toán học vẫn chỉ có hai giá trị.

## 2. Định nghĩa hàm Boolean

Một **hàm Boolean của \(n\) biến** là ánh xạ:

\[
f:\mathbb B^n\rightarrow\mathbb B.
\]

Nghĩa là hàm nhận một bộ \(n\) giá trị Boolean:

\[
(x_1,x_2,\ldots,x_n)
\]

và trả về đúng một giá trị \(f(x_1,\ldots,x_n)\in\mathbb B\).

Ví dụ, hàm AND hai biến:

\[
f(A,B)=A\land B
\]

chỉ trả về 1 khi cả \(A\) và \(B\) đều bằng 1.

Hàm OR hai biến:

\[
g(A,B)=A\lor B
\]

trả về 1 khi ít nhất một trong hai đầu vào bằng 1.

Hàm NOT một biến:

\[
h(A)=\neg A
\]

đảo giá trị đầu vào: 0 thành 1 và 1 thành 0.

Điều quan trọng trong định nghĩa hàm là mỗi bộ đầu vào có đúng một đầu ra. Một quy tắc để một đầu vào đôi khi cho 0, đôi khi cho 1 mà không có điều kiện phân biệt thì chưa xác định một hàm Boolean.

## 3. Bảng giá trị

**Bảng giá trị** liệt kê tất cả các tổ hợp đầu vào và đầu ra tương ứng của một hàm Boolean. Mỗi biến có hai khả năng, nên với \(n\) biến có:

\[
2^n
\]

tổ hợp đầu vào. Do đó bảng giá trị đầy đủ của hàm \(n\) biến có \(2^n\) dòng dữ liệu, chưa tính dòng tiêu đề.

### 3.1. Bảng giá trị của NOT

| \(A\) | \(\neg A\) |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

### 3.2. Bảng giá trị của AND, OR và XOR

Phép XOR (exclusive OR, OR loại trừ) trả về 1 khi hai đầu vào khác nhau.

| \(A\) | \(B\) | \(A\land B\) | \(A\lor B\) | \(A\oplus B\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

Từ bảng này có thể đọc trực tiếp:

- AND chỉ đúng khi cả hai đầu vào đúng.
- OR đúng khi có ít nhất một đầu vào đúng.
- XOR đúng khi hai đầu vào khác nhau.

### 3.3. Các phép NAND và NOR

NAND là phủ định của AND, còn NOR là phủ định của OR:

\[
A\operatorname{NAND}B=\neg(A\land B),
\]

\[
A\operatorname{NOR}B=\neg(A\lor B).
\]

| \(A\) | \(B\) | NAND | NOR |
|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 0 |

NAND và NOR được gọi là các cổng phổ dụng vì có thể xây dựng mọi hàm Boolean hữu hạn từ riêng NAND hoặc riêng NOR.

## 4. Cách lập bảng giá trị cho nhiều biến

Với \(n\) biến, cần liệt kê đủ \(2^n\) bộ đầu vào. Một cách có hệ thống là xem mỗi bộ là biểu diễn nhị phân của một số từ 0 đến \(2^n-1\), theo thứ tự từ điển.

Với ba biến \(A,B,C\), thứ tự thường dùng là:

| Dòng | \(A\) | \(B\) | \(C\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 1 | 0 | 0 | 1 |
| 2 | 0 | 1 | 0 |
| 3 | 0 | 1 | 1 |
| 4 | 1 | 0 | 0 |
| 5 | 1 | 0 | 1 |
| 6 | 1 | 1 | 0 |
| 7 | 1 | 1 | 1 |

Khi lập bảng cho biểu thức:

1. Viết các cột đầu vào theo thứ tự cố định.
2. Liệt kê đủ mọi tổ hợp đầu vào, không bỏ sót dòng.
3. Tạo cột trung gian cho các biểu thức con nếu cần.
4. Tính các phép toán theo thứ tự ưu tiên hoặc theo dấu ngoặc.
5. Ghi cột kết quả cuối cùng.
6. Kiểm tra lại các dòng đặc biệt như tất cả đầu vào bằng 0 hoặc tất cả bằng 1.

Ví dụ, xét:

\[
f(A,B,C)=(A\land B)\lor\neg C.
\]

Ta có bảng:

| \(A\) | \(B\) | \(C\) | \(A\land B\) | \(\neg C\) | \(f\) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 1 | 1 |
| 0 | 0 | 1 | 0 | 0 | 0 |
| 0 | 1 | 0 | 0 | 1 | 1 |
| 0 | 1 | 1 | 0 | 0 | 0 |
| 1 | 0 | 0 | 0 | 1 | 1 |
| 1 | 0 | 1 | 0 | 0 | 0 |
| 1 | 1 | 0 | 1 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 | 1 |

Ở mỗi dòng, cột \(f\) là OR của hai cột trung gian. Chẳng hạn tại \(A=1,B=1,C=0\), ta có \(A\land B=1\), \(\neg C=1\), nên \(f=1\).

## 5. Số lượng hàm Boolean

Với \(n\) biến, có \(2^n\) bộ đầu vào. Tại mỗi bộ, đầu ra có thể được chọn độc lập là 0 hoặc 1. Vì vậy số hàm Boolean khác nhau của \(n\) biến là:

\[
2^{2^n}.
\]

Ví dụ:

| Số biến \(n\) | Số bộ đầu vào | Số hàm Boolean |
|---:|---:|---:|
| 0 | 1 | 2 |
| 1 | 2 | 4 |
| 2 | 4 | 16 |
| 3 | 8 | 256 |
| 4 | 16 | 65.536 |

Số lượng tăng rất nhanh. Với bốn biến đã có 65.536 hàm khác nhau. Đây là một lý do bảng giá trị phù hợp cho hàm có ít biến, còn với hàm nhiều biến ta thường cần biểu diễn cô đọng hơn bằng biểu thức, sơ đồ hoặc cấu trúc dữ liệu.

## 6. Các hàm Boolean thường gặp

### 6.1. Hàm hằng

Hai hàm hằng là:

\[
f_0(x_1,\ldots,x_n)=0,\qquad
f_1(x_1,\ldots,x_n)=1.
\]

Đầu ra không phụ thuộc vào các biến đầu vào.

### 6.2. Hàm chiếu

Hàm chiếu lấy một biến đầu vào làm đầu ra:

\[
f(A,B,C)=B.
\]

Hàm này bỏ qua các biến \(A,C\).

### 6.3. Hàm XOR và parity

Với hai biến:

\[
A\oplus B=1
\]

khi và chỉ khi đúng một trong hai biến bằng 1.

Với nhiều biến, phép XOR lặp:

\[
f(x_1,\ldots,x_n)=x_1\oplus\cdots\oplus x_n
\]

trả về 1 khi số lượng đầu vào bằng 1 là số lẻ. Hàm này được gọi là hàm parity lẻ. Nếu số lượng đầu vào bằng 1 là chẵn, kết quả bằng 0.

### 6.4. Hàm đa số

Hàm đa số của ba biến trả về 1 khi ít nhất hai trong ba đầu vào bằng 1:

\[
Maj(A,B,C)=1
\]

khi ít nhất hai biến trong \(A,B,C\) có giá trị 1.

| \(A\) | \(B\) | \(C\) | \(Maj(A,B,C)\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 0 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 1 |
| 1 | 1 | 1 | 1 |

Hàm này có biểu thức:

\[
Maj(A,B,C)=(A\land B)\lor(A\land C)\lor(B\land C).
\]

Mỗi tích biểu thị một cặp đầu vào cùng bằng 1. Nếu có ít nhất hai đầu vào bằng 1 thì ít nhất một trong ba tích bằng 1.

## 7. Biểu diễn hàm Boolean bằng minterm

Một **minterm** của \(n\) biến là phép AND chứa đúng một lần mỗi biến, ở dạng trực tiếp hoặc phủ định. Minterm bằng 1 tại đúng một bộ đầu vào và bằng 0 ở mọi bộ còn lại.

Ví dụ với ba biến:

\[
m_0=\neg A\land\neg B\land\neg C,
\]

\[
m_5=A\land\neg B\land C.
\]

Chỉ số minterm được xác định bằng cách xem bộ đầu vào tương ứng như một số nhị phân theo thứ tự biến đã chọn. Với thứ tự \(A,B,C\), bộ \(101\) có chỉ số 5.

### 7.1. Dạng tổng các minterm

Với mọi hàm Boolean, có thể lấy tất cả các dòng mà đầu ra bằng 1, tạo minterm tương ứng, rồi OR chúng lại. Dạng này gọi là **sum of minterms** hoặc dạng tổng các tích chuẩn:

\[
f=\sum m(i),
\]

trong đó \(i\) chạy qua các chỉ số của dòng có đầu ra bằng 1. Ký hiệu tổng ở đây biểu thị phép OR, không phải phép cộng số học.

Với hàm đa số ở phần trước, đầu ra bằng 1 tại các dòng \(011,101,110,111\), nên:

\[
\begin{aligned}
Maj(A,B,C)={}&
(\neg A\land B\land C)\\
&\lor(A\land\neg B\land C)\\
&\lor(A\land B\land\neg C)\\
&\lor(A\land B\land C).
\end{aligned}
\]

Rút gọn biểu thức này bằng luật đại số Boolean thu được:

\[
Maj(A,B,C)=(A\land B)\lor(A\land C)\lor(B\land C).
\]

Dạng minterm chuẩn có ích khi cần chuyển trực tiếp từ bảng giá trị sang biểu thức logic.

## 8. Biểu diễn hàm Boolean bằng maxterm

Một **maxterm** của \(n\) biến là phép OR chứa đúng một lần mỗi biến, ở dạng trực tiếp hoặc phủ định. Maxterm bằng 0 tại đúng một bộ đầu vào và bằng 1 ở mọi bộ còn lại.

Với một dòng đầu vào, maxterm được lập sao cho từng literal bằng 0 tại dòng đó:

- Nếu biến có giá trị 0 ở dòng, dùng biến ở dạng trực tiếp.
- Nếu biến có giá trị 1 ở dòng, dùng biến ở dạng phủ định.

Ví dụ dòng \(A=0,B=1,C=0\) cho maxterm:

\[
M_2=A\lor\neg B\lor C.
\]

### 8.1. Dạng tích các maxterm

Lấy tất cả các dòng mà hàm bằng 0, tạo maxterm tương ứng rồi AND chúng lại. Dạng này gọi là **product of maxterms** hoặc dạng tích các tổng chuẩn:

\[
f=\prod M(i),
\]

trong đó \(i\) chạy qua các dòng có đầu ra bằng 0. Ký hiệu tích ở đây biểu thị phép AND.

Với hàm đa số, đầu ra bằng 0 tại các dòng \(000,001,010,100\), do đó:

\[
\begin{aligned}
Maj(A,B,C)={}&
(A\lor B\lor C)\\
&\land(A\lor B\lor\neg C)\\
&\land(A\lor\neg B\lor C)\\
&\land(\neg A\lor B\lor C).
\end{aligned}
\]

Dạng maxterm là cách biểu diễn chuẩn khác được suy ra trực tiếp từ các dòng đầu ra bằng 0.

## 9. Từ biểu thức sang bảng và từ bảng sang biểu thức

Có hai hướng chuyển đổi thường gặp:

**Biểu thức sang bảng giá trị**

1. Xác định các biến xuất hiện trong biểu thức.
2. Liệt kê tất cả tổ hợp đầu vào.
3. Tính lần lượt các biểu thức con.
4. Tính đầu ra cuối cùng cho từng dòng.

**Bảng giá trị sang biểu thức**

1. Đọc các dòng có đầu ra bằng 1.
2. Tạo minterm tương ứng với mỗi dòng.
3. OR các minterm để có dạng tổng chuẩn.
4. Hoặc đọc các dòng có đầu ra bằng 0, tạo maxterm rồi AND chúng để có dạng tích chuẩn.
5. Rút gọn biểu thức nếu mục tiêu là mạch có ít cổng hơn.

Nếu hai biểu thức có cùng cột đầu ra trên mọi bộ đầu vào, chúng biểu diễn cùng một hàm Boolean. Đây là một cách kiểm tra tương đương logic rất trực tiếp.

## 10. Tương đương hàm Boolean

Hai biểu thức Boolean \(f\) và \(g\) tương đương nếu:

\[
\forall x\in\mathbb B^n,\quad f(x)=g(x).
\]

Ký hiệu thường dùng:

\[
f\equiv g.
\]

Có thể kiểm tra tương đương bằng cách lập bảng giá trị của cả hai biểu thức và so sánh hai cột kết quả.

Ví dụ, luật De Morgan:

\[
\neg(A\land B)\equiv(\neg A)\lor(\neg B),
\]

\[
\neg(A\lor B)\equiv(\neg A)\land(\neg B).
\]

Bảng giá trị của hai vế mỗi đẳng thức sẽ giống nhau ở mọi dòng.

Một cách khác là chứng minh bằng các luật đại số Boolean. Bảng giá trị thích hợp với số biến ít; chứng minh đại số hoặc các thuật toán rút gọn phù hợp hơn khi biểu thức có nhiều biến.

## 11. Ứng dụng trong khoa học máy tính

### 11.1. Điều kiện trong chương trình

Một điều kiện như:

~~~text
isAllowed = isAuthenticated AND hasPermission
~~~

có thể được mô hình hóa bởi hàm:

\[
Allowed(A,P)=A\land P.
\]

Chỉ khi người dùng đã xác thực và có quyền thì kết quả mới là 1. Bảng giá trị giúp kiểm tra mọi tình huống của hai điều kiện.

### 11.2. Bộ chọn dữ liệu (multiplexer)

Một bộ chọn hai ngõ vào có biến điều khiển \(S\), hai dữ liệu \(D_0,D_1\), và đầu ra:

\[
Y=(\neg S\land D_0)\lor(S\land D_1).
\]

Khi \(S=0\), đầu ra là \(D_0\); khi \(S=1\), đầu ra là \(D_1\). Hàm Boolean mô tả chính xác hành vi chọn dữ liệu của mạch.

### 11.3. Mạch số

Mỗi cổng logic thực hiện một hàm Boolean cơ bản. Ghép nhiều cổng tạo thành mạch tổ hợp, trong đó đầu ra tại một thời điểm chỉ phụ thuộc vào các đầu vào hiện tại. Bảng giá trị của mạch cho phép xác định hành vi của toàn bộ mạch với mọi tổ hợp đầu vào.

Mạch tuần tự còn có trạng thái lưu trữ, nên cần mô hình hóa cả trạng thái hiện tại và đầu vào để xác định trạng thái kế tiếp. Hàm Boolean vẫn được dùng cho các phương trình đầu ra và chuyển trạng thái.

### 11.4. Kiểm thử điều kiện

Nếu một hàm quyết định có ít biến, bảng giá trị cung cấp tập trường hợp kiểm thử đầy đủ. Ví dụ hàm kiểm tra quyền với hai biến có bốn tổ hợp, nên có thể kiểm tra hết các trường hợp.

Khi số biến tăng, số trường hợp tăng theo \(2^n\). Kiểm thử vét cạn có thể không khả thi, nhưng bảng giá trị vẫn là công cụ định nghĩa và suy luận chính xác về hàm.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Bỏ sót tổ hợp đầu vào | Bảng không còn mô tả toàn bộ hàm | Đếm đủ \(2^n\) dòng |
| Nhầm OR với XOR | OR cũng bằng 1 khi cả hai đầu vào bằng 1, XOR thì bằng 0 | Kiểm tra dòng \(A=B=1\) |
| Đọc sai thứ tự biến khi đánh chỉ số minterm | Chỉ số nhị phân phụ thuộc thứ tự cột | Ghi rõ thứ tự biến trước khi đánh số |
| Lập maxterm giống minterm | Minterm bằng 1 tại một dòng, maxterm bằng 0 tại một dòng | Kiểm tra literal trực tiếp và phủ định theo giá trị dòng |
| Dùng ký hiệu tổng như phép cộng số học | Trong dạng tổng minterm, tổng biểu thị OR | Ghi rõ phép toán Boolean |
| Kết luận hai biểu thức tương đương từ vài ví dụ | Cần đúng trên mọi bộ đầu vào | So sánh toàn bộ bảng hoặc chứng minh đại số |
| Quên dấu ngoặc hoặc thứ tự phép toán | Có thể làm thay đổi hàm được mô tả | Dùng ngoặc và cột trung gian |
| Cho rằng bảng giá trị luôn thực tế với nhiều biến | Số dòng tăng theo hàm mũ | Chuyển sang biểu thức rút gọn hoặc cấu trúc mạch |

## 13. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa hàm Boolean \(n\) biến và cho biết số dòng dữ liệu trong bảng giá trị đầy đủ.

**Câu 2.** Lập bảng giá trị của \(f(A,B)=\neg A\lor B\).

**Câu 3.** Với ba biến, có bao nhiêu hàm Boolean khác nhau? Giải thích công thức.

**Câu 4.** Viết biểu thức minterm của hàm đa số ba biến từ các dòng đầu ra bằng 1.

**Câu 5.** Nêu điểm khác nhau giữa minterm và maxterm tại một dòng đầu vào.

**Câu 6.** Chứng minh hai biểu thức \(\neg(A\land B)\) và \((\neg A)\lor(\neg B)\) tương đương bằng bảng giá trị.

**Câu 7.** Viết hàm Boolean mô tả bộ chọn hai ngõ vào với biến điều khiển \(S\).

### Gợi ý đáp án

1. \(f:\mathbb B^n\rightarrow\mathbb B\); bảng có \(2^n\) dòng dữ liệu.
2. Bảng theo thứ tự \(00,01,10,11\) có đầu ra lần lượt \(1,1,0,1\).
3. Có \(2^3=8\) bộ đầu vào, mỗi bộ có hai lựa chọn đầu ra độc lập, nên có \(2^8=256\) hàm.
4. \(f=(\neg A\land B\land C)\lor(A\land\neg B\land C)\lor(A\land B\land\neg C)\lor(A\land B\land C)\).
5. Minterm là AND các literal và bằng 1 tại đúng dòng đang xét; maxterm là OR các literal và bằng 0 tại đúng dòng đó.
6. Bảng hai vế có cùng giá trị: với các dòng \(00,01,10,11\), cả hai cùng cho \(1,1,1,0\).
7. \(Y=(\neg S\land D_0)\lor(S\land D_1)\).

## Kết luận

Hàm Boolean là ánh xạ từ các bộ giá trị 0/1 sang một giá trị 0/1. Bảng giá trị mô tả đầy đủ hàm bằng cách liệt kê \(2^n\) tổ hợp đầu vào. Từ bảng, ta có thể đọc hành vi của AND, OR, XOR, NAND, NOR, xây dựng dạng tổng minterm hoặc tích maxterm, và kiểm tra hai biểu thức có tương đương hay không. Đây là công cụ cơ bản để mô hình hóa điều kiện chương trình, thiết kế mạch số và phân tích các quyết định logic trong khoa học máy tính.
