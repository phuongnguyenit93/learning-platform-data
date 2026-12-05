# Phép hội, tuyển, phủ định và nguyên lý đối ngẫu

Đại số Boolean là hệ đại số mô tả các giá trị đúng/sai và những phép kết hợp chúng. Ba phép toán cơ bản là **phép hội** (AND), **phép tuyển** (OR) và **phép phủ định** (NOT). Chúng xuất hiện trong logic mệnh đề, điều kiện của chương trình, truy vấn dữ liệu, mạch số và thao tác trên bit.

Ngoài việc tính giá trị của biểu thức, đại số Boolean cung cấp các luật để biến đổi và rút gọn biểu thức mà vẫn giữ nguyên ý nghĩa. Một nguyên tắc hữu ích là **nguyên lý đối ngẫu**: từ một đẳng thức Boolean đúng, ta có thể tạo ra một đẳng thức đúng khác bằng cách hoán đổi phép hội với phép tuyển, đồng thời hoán đổi 0 với 1.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. Các phép toán và luật Boolean giúp biểu diễn điều kiện chính xác, chứng minh hai biểu thức tương đương và đơn giản hóa cấu trúc logic trong phần mềm cũng như phần cứng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Diễn giải miền giá trị Boolean và ba phép hội, tuyển, phủ định.
- Tính giá trị biểu thức bằng bảng chân trị.
- Phân biệt phép tuyển bao hàm với phép XOR.
- Áp dụng các luật đồng nhất, thống trị, lũy đẳng, bù, giao hoán, kết hợp, phân phối và hấp thụ.
- Phát biểu và sử dụng các định luật De Morgan.
- Tạo biểu thức đối ngẫu bằng cách đổi AND/OR và 0/1.
- Giải thích vì sao nguyên lý đối ngẫu bảo toàn tính đúng của đẳng thức.
- Biến đổi biểu thức logic và liên hệ với tập hợp, mạch số và điều kiện chương trình.

## 1. Miền Boolean và ba phép toán cơ bản

Đại số Boolean làm việc với tập hai giá trị:

\[
\mathbb B=\{0,1\}
\]

Ta có thể đọc 1 là đúng (true) và 0 là sai (false). Trong mạch số, 1 và 0 thường biểu diễn hai mức logic; trong chương trình, chúng có thể tương ứng với giá trị Boolean.

Một biểu thức Boolean được xây dựng từ các biến nhận giá trị trong \(\mathbb B\), các hằng 0 và 1, cùng các phép toán Boolean.

Ở đây, ta bắt đầu với đại số Boolean hai phần tử dùng trong logic mệnh đề. Theo nghĩa trừu tượng, một đại số Boolean có thể có nhiều hơn hai phần tử; chẳng hạn \(\mathcal P(U)\) với các phép giao, hợp và phần bù cũng tạo thành một đại số Boolean. Các cấu trúc này cùng tuân theo những luật đại số được trình bày dưới đây.

### 1.1. Phép hội (AND)

Phép hội của x và y, ký hiệu \(x\land y\), có giá trị 1 khi cả x và y đều bằng 1. Trong các biểu thức đại số, phép hội cũng thường được viết là \(xy\).

\[
x\land y=1
\quad\Longleftrightarrow\quad
x=1\text{ và }y=1
\]

Ví dụ: điều kiện “người dùng đã đăng nhập **và** có quyền quản trị” chỉ đúng khi cả hai điều kiện thành phần đều đúng.

### 1.2. Phép tuyển (OR)

Phép tuyển của x và y, ký hiệu \(x\lor y\), có giá trị 1 khi ít nhất một trong hai giá trị bằng 1. Trong đại số Boolean, phép này thường được viết là \(x+y\).

\[
x\lor y=1
\quad\Longleftrightarrow\quad
x=1\text{ hoặc }y=1
\]

Ở đây OR là phép tuyển bao hàm: nếu cả x và y cùng bằng 1 thì kết quả vẫn là 1. Nó khác với XOR, phép tuyển loại trừ chỉ đúng khi hai đầu vào khác nhau.

Ví dụ: điều kiện “người dùng là quản trị viên **hoặc** là chủ sở hữu tài nguyên” đúng nếu ít nhất một vai trò được thỏa mãn; người dùng có cả hai vai trò vẫn thỏa điều kiện.

### 1.3. Phép phủ định (NOT)

Phép phủ định của x, ký hiệu \(\neg x\), đảo giá trị Boolean:

\[
\neg0=1,\qquad\neg1=0
\]

Trong ký hiệu đại số, phủ định còn được viết là \(\overline{x}\) hoặc \(x'\).

Ví dụ: nếu x biểu diễn “tài khoản bị khóa”, thì \(\neg x\) biểu diễn “tài khoản không bị khóa”, theo đúng phạm vi định nghĩa của biến.

### 1.4. Bảng chân trị

Bảng chân trị liệt kê kết quả của phép toán cho mọi tổ hợp đầu vào.

| x | y | \(x\land y\) | \(x\lor y\) | \(x\oplus y\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

Với phủ định:

| x | \(\neg x\) |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

Bảng cho thấy OR và XOR chỉ khác nhau ở trường hợp cả hai đầu vào đều bằng 1. Không được thay OR bằng XOR nếu bài toán yêu cầu “ít nhất một điều kiện đúng”.

### 1.5. Thứ tự ưu tiên và dấu ngoặc

Một quy ước thường dùng là phủ định được thực hiện trước hội, rồi đến tuyển. Tuy nhiên, khi biểu thức dài hoặc có nhiều phép toán, nên dùng dấu ngoặc để làm rõ cách nhóm.

Ví dụ:

\[
\neg x\land y
\]

thường được hiểu là \((\neg x)\land y\), còn:

\[
\neg(x\land y)
\]

là phủ định của cả phép hội. Hai biểu thức này không tương đương nói chung.

## 2. Các luật đại số Boolean

Các luật Boolean cho phép biến đổi biểu thức mà không cần liệt kê lại mọi trường hợp đầu vào. Trong bảng dưới đây, x, y, z là các biến Boolean.

| Luật | Phép hội | Phép tuyển |
|---|---|---|
| Đồng nhất | \(x\land1=x\) | \(x\lor0=x\) |
| Thống trị | \(x\land0=0\) | \(x\lor1=1\) |
| Lũy đẳng | \(x\land x=x\) | \(x\lor x=x\) |
| Bù | \(x\land\neg x=0\) | \(x\lor\neg x=1\) |
| Giao hoán | \(x\land y=y\land x\) | \(x\lor y=y\lor x\) |
| Kết hợp | \((x\land y)\land z=x\land(y\land z)\) | \((x\lor y)\lor z=x\lor(y\lor z)\) |

### 2.1. Luật đồng nhất và thống trị

Phép hội với 1 giữ nguyên giá trị x:

\[
x\land1=x
\]

Vì x AND 1 chỉ đúng khi x đúng.

Phép tuyển với 0 cũng giữ nguyên x:

\[
x\lor0=x
\]

Ngược lại, 0 là phần tử thống trị của phép hội và 1 là phần tử thống trị của phép tuyển:

\[
x\land0=0,\qquad x\lor1=1
\]

Chỉ cần một đầu vào AND bằng 0 thì kết quả sai; chỉ cần một đầu vào OR bằng 1 thì kết quả đúng.

### 2.2. Luật lũy đẳng và bù

Một mệnh đề AND với chính nó không thay đổi:

\[
x\land x=x
\]

Điều tương tự đúng với OR:

\[
x\lor x=x
\]

Hai biểu thức này gọi là luật lũy đẳng. Chúng cho biết lặp lại cùng một điều kiện không làm thay đổi kết quả.

Một giá trị và phủ định của nó không thể cùng đúng:

\[
x\land\neg x=0
\]

Nhưng ít nhất một trong hai phải đúng:

\[
x\lor\neg x=1
\]

Hai đẳng thức này là luật bù.

### 2.3. Luật giao hoán và kết hợp

Thứ tự hai toán hạng không làm thay đổi kết quả:

\[
x\land y=y\land x
\]

\[
x\lor y=y\lor x
\]

Khi có nhiều toán hạng, cách đặt dấu ngoặc không làm thay đổi kết quả:

\[
(x\land y)\land z=x\land(y\land z)
\]

\[
(x\lor y)\lor z=x\lor(y\lor z)
\]

Do đó, có thể nhóm các điều kiện AND hoặc các điều kiện OR theo cách thuận tiện.

### 2.4. Luật phân phối

Phép hội phân phối đối với phép tuyển:

\[
x\land(y\lor z)
=(x\land y)\lor(x\land z)
\]

Phép tuyển cũng phân phối đối với phép hội:

\[
x\lor(y\land z)
=(x\lor y)\land(x\lor z)
\]

Đây là điểm khác với đại số số học thông thường, nơi phép nhân phân phối qua phép cộng nhưng phép cộng không phân phối qua phép nhân theo cùng cách.

### 2.5. Luật hấp thụ

Hai luật hấp thụ:

\[
x\land(x\lor y)=x
\]

\[
x\lor(x\land y)=x
\]

Ví dụ, \(x\land(x\lor y)\) đòi hỏi x đúng, đồng thời x hoặc y đúng. Khi x đã đúng, điều kiện thứ hai tự động đúng; vì vậy toàn biểu thức chỉ còn phụ thuộc x.

### 2.6. Luật phủ định kép

Phủ định hai lần trở về giá trị ban đầu:

\[
\neg(\neg x)=x
\]

Luật này thường được dùng để loại bỏ dấu phủ định lồng nhau trong biểu thức.

## 3. Định luật De Morgan

Định luật De Morgan mô tả cách phủ định phân phối qua phép hội và phép tuyển:

\[
\boxed{\neg(x\land y)=\neg x\lor\neg y}
\]

\[
\boxed{\neg(x\lor y)=\neg x\land\neg y}
\]

Nói bằng lời:

- “Không phải cả x và y cùng đúng” tương đương “x sai hoặc y sai”.
- “Không có x hoặc y nào đúng” tương đương “x sai và y sai”.

### 3.1. Kiểm chứng bằng bảng chân trị

| x | y | \(\neg(x\land y)\) | \(\neg x\lor\neg y\) |
|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |

Hai cột kết quả giống nhau ở mọi trường hợp, nên hai biểu thức tương đương.

Tương tự:

| x | y | \(\neg(x\lor y)\) | \(\neg x\land\neg y\) |
|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 |
| 0 | 1 | 0 | 0 |
| 1 | 0 | 0 | 0 |
| 1 | 1 | 0 | 0 |

### 3.2. Ví dụ với điều kiện chương trình

Giả sử:

- A: người dùng đã đăng nhập.
- B: người dùng có quyền quản trị.

Biểu thức \(A\land B\) nghĩa là người dùng vừa đăng nhập vừa có quyền quản trị.

Phủ định của điều kiện này là:

\[
\neg(A\land B)=\neg A\lor\neg B
\]

Nghĩa là người dùng chưa đăng nhập **hoặc** không có quyền quản trị (có thể đồng thời cả hai).

Đối với điều kiện OR:

\[
\neg(A\lor B)=\neg A\land\neg B
\]

“Không có A hoặc B nào đúng” có nghĩa cả A lẫn B đều sai.

### 3.3. Mở rộng cho nhiều điều kiện

Với một danh sách hữu hạn các điều kiện:

\[
\neg(x_1\land x_2\land\cdots\land x_n)
=\neg x_1\lor\neg x_2\lor\cdots\lor\neg x_n
\]

và:

\[
\neg(x_1\lor x_2\lor\cdots\lor x_n)
=\neg x_1\land\neg x_2\land\cdots\land\neg x_n
\]

Quy tắc này giúp chuyển phủ định của một điều kiện phức hợp thành phủ định của từng điều kiện thành phần và đổi AND thành OR hoặc ngược lại.

## 4. Nguyên lý đối ngẫu

Một đặc điểm quan trọng của đại số Boolean là tính đối xứng giữa phép hội và phép tuyển, cũng như giữa hai hằng 0 và 1.

**Đối ngẫu** của một biểu thức Boolean được tạo bằng các thay thế:

- Đổi mọi phép hội \(\land\) thành phép tuyển \(\lor\).
- Đổi mọi phép tuyển \(\lor\) thành phép hội \(\land\).
- Đổi hằng 0 thành hằng 1 và hằng 1 thành hằng 0.
- Giữ nguyên biến, dấu phủ định và cấu trúc dấu ngoặc.

**Nguyên lý đối ngẫu:** nếu một đẳng thức Boolean đúng với mọi giá trị của các biến, thì đẳng thức đối ngẫu của nó cũng đúng với mọi giá trị.

### 4.1. Ví dụ tạo biểu thức đối ngẫu

Xét luật đồng nhất của phép hội:

\[
x\land1=x
\]

Đổi \(\land\) thành \(\lor\), và 1 thành 0, ta thu được:

\[
x\lor0=x
\]

Đó chính là luật đồng nhất của phép tuyển.

Từ luật bù:

\[
x\lor\neg x=1
\]

ta đổi OR thành AND và 1 thành 0:

\[
x\land\neg x=0
\]

Từ luật phân phối:

\[
x\land(y\lor z)
=(x\land y)\lor(x\land z)
\]

ta thu được đẳng thức đối ngẫu:

\[
x\lor(y\land z)
=(x\lor y)\land(x\lor z)
\]

Đây là lý do cả hai dạng phân phối đều đúng trong đại số Boolean.

### 4.2. Đối ngẫu của định luật De Morgan

Hai định luật De Morgan cũng tạo thành một cặp đối ngẫu:

\[
\neg(x\land y)=\neg x\lor\neg y
\]

Đổi hội với tuyển ở hai vế:

\[
\neg(x\lor y)=\neg x\land\neg y
\]

Dấu phủ định không bị đổi trong phép tạo đối ngẫu. Chỉ hai phép toán nhị phân và hai hằng 0, 1 được hoán đổi.

### 4.3. Vì sao nguyên lý đối ngẫu đúng?

Một cách nhìn đại số là các tiên đề của đại số Boolean đối xứng khi hoán đổi:

\[
\land\longleftrightarrow\lor,\qquad
0\longleftrightarrow1
\]

Chẳng hạn, luật giao hoán của AND có đối ngẫu là luật giao hoán của OR; luật kết hợp của AND có đối ngẫu là luật kết hợp của OR; hai luật phân phối là đối ngẫu của nhau. Các luật đồng nhất và bù cũng xuất hiện theo cặp.

Vì hệ tiên đề không thay đổi về cấu trúc sau phép hoán đổi này, mọi đẳng thức được suy ra từ các tiên đề có một đẳng thức đối ngẫu cũng được suy ra từ hệ tiên đề. Do đó, tính đúng của một đẳng thức kéo theo tính đúng của đẳng thức đối ngẫu.

Một cách kiểm tra trực tiếp khác là lập bảng chân trị cho đẳng thức đối ngẫu. Cách này phù hợp với biểu thức có ít biến; nguyên lý đối ngẫu giúp suy ra kết quả mà không cần lập lại bảng cho từng luật.

### 4.4. Những điều không được đổi khi lấy đối ngẫu

Không đổi biến x, y, z thành biến khác; không bỏ hoặc thêm dấu phủ định; không đảo thứ tự các toán hạng; không thay dấu bằng bằng dấu khác. Chỉ thực hiện đúng ba nhóm thay thế đã nêu.

Ví dụ, đối ngẫu của:

\[
\neg x\land(y\lor0)=\neg x\land y
\]

là:

\[
\neg x\lor(y\land1)=\neg x\lor y
\]

Biểu thức đối ngẫu vẫn giữ nguyên dấu phủ định trên x.

## 5. Mô hình tập hợp của đại số Boolean

Các phép toán Boolean có thể được minh họa bằng phép toán trên tập hợp. Cho một tập nền U và xét tập lũy thừa \(\mathcal P(U)\).

Ta gán:

| Đại số Boolean | Tập hợp |
|---|---|
| 0 | \(\varnothing\) |
| 1 | U |
| \(A\land B\) | \(A\cap B\) |
| \(A\lor B\) | \(A\cup B\) |
| \(\neg A\) | \(U\setminus A\) |

Ở đây, A và B là các tập con của U. Phép hội tương ứng với giao vì một phần tử thuộc \(A\cap B\) khi và chỉ khi nó thuộc cả A và B. Phép tuyển tương ứng với hợp vì một phần tử thuộc \(A\cup B\) khi nó thuộc ít nhất một trong hai tập.

Phủ định tương ứng với phần bù tương đối trong U: \(U\setminus A\) gồm các phần tử của U không thuộc A.

### 5.1. Ví dụ De Morgan trên tập hợp

Hai định luật De Morgan trở thành:

\[
U\setminus(A\cap B)
=(U\setminus A)\cup(U\setminus B)
\]

\[
U\setminus(A\cup B)
=(U\setminus A)\cap(U\setminus B)
\]

Đẳng thức thứ nhất nói rằng một phần tử không nằm trong cả A lẫn B khi nó thiếu ít nhất một trong hai tập. Đẳng thức thứ hai nói rằng một phần tử không nằm trong hợp A và B khi nó không thuộc A và cũng không thuộc B.

### 5.2. Ví dụ với một tập nền hữu hạn

Cho:

\[
U=\{1,2,3,4,5\},\quad
A=\{1,2,3\},\quad
B=\{3,4\}
\]

Ta có:

\[
A\cap B=\{3\},\qquad A\cup B=\{1,2,3,4\}
\]

Phần bù:

\[
U\setminus A=\{4,5\},\qquad
U\setminus B=\{1,2,5\}
\]

Kiểm tra luật De Morgan thứ nhất:

\[
U\setminus(A\cap B)=\{1,2,4,5\}
\]

và:

\[
(U\setminus A)\cup(U\setminus B)
=\{1,2,4,5\}
\]

Hai vế bằng nhau.

### 5.3. Quan hệ thứ tự

Trong đại số Boolean, có thể định nghĩa thứ tự:

\[
x\leq y\quad\Longleftrightarrow\quad x\land y=x
\]

Với mô hình tập hợp, điều này tương ứng với:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
A\cap B=A
\]

Theo thứ tự này, phép hội là cận dưới lớn nhất (meet), phép tuyển là cận trên nhỏ nhất (join), 0 là phần tử nhỏ nhất và 1 là phần tử lớn nhất. Cách nhìn này liên hệ đại số Boolean với poset và dàn.

## 6. Rút gọn và biến đổi biểu thức Boolean

Các luật Boolean được dùng để rút gọn điều kiện, giảm số phép toán hoặc chuyển biểu thức sang dạng phù hợp với cách triển khai.

### 6.1. Ví dụ dùng luật hấp thụ

Rút gọn:

\[
x\lor(x\land y)
\]

Theo luật hấp thụ:

\[
x\lor(x\land y)=x
\]

Không cần biết giá trị của y vì khi x đã đúng, cả biểu thức OR chắc chắn đúng; khi x sai, nhánh \(x\land y\) cũng sai.

### 6.2. Ví dụ dùng De Morgan và phủ định kép

Rút gọn:

\[
\neg(\neg a\lor b)
\]

Áp dụng De Morgan:

\[
\neg(\neg a\lor b)
=\neg(\neg a)\land\neg b
\]

Áp dụng phủ định kép:

\[
=a\land\neg b
\]

Vậy biểu thức tương đương \(a\land\neg b\).

### 6.3. Ví dụ dùng phân phối

Biến đổi:

\[
(a\land b)\lor(a\land c)
\]

Đặt nhân tử chung theo luật phân phối:

\[
=a\land(b\lor c)
\]

Biểu thức sau có thể được hiểu là điều kiện a đúng, đồng thời ít nhất một trong b hoặc c đúng.

### 6.4. Chứng minh hai biểu thức tương đương

Hai biểu thức Boolean tương đương nếu chúng có cùng giá trị với mọi cách gán biến. Có hai cách phổ biến:

- Dùng các luật đại số để biến đổi biểu thức thứ nhất thành biểu thức thứ hai.
- Lập bảng chân trị và so sánh hai cột kết quả.

Ví dụ, chứng minh:

\[
\neg(a\land b)=\neg a\lor\neg b
\]

có thể dùng bảng chân trị ở phần De Morgan. Với biểu thức nhiều biến, biến đổi đại số thường ngắn gọn hơn vì bảng chân trị có \(2^n\) dòng cho n biến.

### 6.5. Dạng tổng của tích và tích của tổng

Hai dạng biểu diễn thường dùng:

- **Tổng của tích (sum of products, SOP):** OR của các hạng tử AND, ví dụ \((a\land b)\lor(\neg a\land c)\).
- **Tích của tổng (product of sums, POS):** AND của các hạng tử OR, ví dụ \((a\lor b)\land(\neg a\lor c)\).

Luật phân phối và De Morgan cho phép chuyển đổi giữa các dạng. Trong thiết kế mạch, dạng biểu thức có thể ảnh hưởng đến loại cổng cần dùng và số tầng logic.

## 7. Liên hệ với mạch logic

Trong mạch số, giá trị Boolean thường được biểu diễn bằng hai mức logic. Các cổng logic thực hiện trực tiếp ba phép toán:

| Cổng logic | Phép toán | Hành vi |
|---|---|---|
| AND | \(a\land b\) | Đầu ra 1 khi mọi đầu vào đều 1 |
| OR | \(a\lor b\) | Đầu ra 1 khi có ít nhất một đầu vào 1 |
| NOT | \(\neg a\) | Đảo giá trị đầu vào |

### 7.1. Biểu thức và sơ đồ cổng

Xét biểu thức:

\[
F=(a\land b)\lor c
\]

Ta thực hiện AND trên a và b trước, sau đó OR kết quả với c:

~~~mermaid
flowchart LR
    A["a"] --> AND["AND"]
    B["b"] --> AND
    AND --> OR["OR"]
    C["c"] --> OR
    OR --> F["F"]
~~~

Đầu ra F bằng 1 nếu c bằng 1, hoặc cả a và b đều bằng 1.

### 7.2. Định luật De Morgan trong mạch

Một cổng NAND cho đầu ra:

\[
\operatorname{NAND}(a,b)=\neg(a\land b)
\]

Theo De Morgan:

\[
\operatorname{NAND}(a,b)=\neg a\lor\neg b
\]

Tương tự, cổng NOR:

\[
\operatorname{NOR}(a,b)=\neg(a\lor b)
=\neg a\land\neg b
\]

Vì vậy, một biểu thức có thể được thực hiện bằng các tổ hợp cổng khác nhau nhưng cho cùng bảng chân trị. Đây là cơ sở để biến đổi mạch và giảm chi phí phần cứng.

### 7.3. Tối giản không chỉ là rút ngắn ký hiệu

Một biểu thức ít ký hiệu hơn chưa chắc luôn tạo ra mạch nhanh hoặc nhỏ hơn trong mọi công nghệ. Chi phí thực tế còn phụ thuộc loại cổng sẵn có, độ trễ, số tầng, tải và cách bố trí. Đại số Boolean cung cấp phép biến đổi tương đương; quyết định triển khai cần xét thêm mô hình phần cứng.

## 8. Ứng dụng trong điều kiện chương trình và truy vấn

### 8.1. Điều kiện rẽ nhánh

Một điều kiện chương trình:

~~~text
if loggedIn and (isAdmin or isOwner):
    allow()
~~~

có thể biểu diễn:

\[
L\land(A\lor O)
\]

Trong đó L là trạng thái đăng nhập, A là quyền quản trị và O là quyền sở hữu. Luật phân phối cho biểu thức tương đương:

\[
(L\land A)\lor(L\land O)
\]

Hai cách viết cho cùng kết quả Boolean. Cách thứ nhất thể hiện một điều kiện chung L; cách thứ hai thể hiện hai nhánh quyền riêng.

### 8.2. Phủ định điều kiện phức hợp

Giả sử chương trình chỉ cho phép truy cập khi:

\[
L\land(A\lor O)
\]

Điều kiện từ chối là:

\[
\neg(L\land(A\lor O))
\]

Áp dụng De Morgan:

\[
\neg L\lor\neg(A\lor O)
\]

Tiếp tục:

\[
\neg L\lor(\neg A\land\neg O)
\]

Nghĩa là người dùng chưa đăng nhập, hoặc không có cả quyền quản trị lẫn quyền sở hữu.

### 8.3. Truy vấn dữ liệu

Điều kiện lọc:

~~~sql
WHERE active = TRUE
  AND (role = 'admin' OR owner_id = current_user)
~~~

tương ứng với:

\[
Active\land(Admin\lor Owner)
\]

Khi phủ định điều kiện này, phải áp dụng De Morgan và giữ đúng nhóm dấu ngoặc. Nếu bỏ ngoặc hoặc đổi AND/OR sai vị trí, truy vấn có thể trả về tập bản ghi khác.

Mô hình Boolean hai giá trị giả định mỗi điều kiện chỉ là TRUE hoặc FALSE. Trong SQL, phép so sánh với NULL có thể cho kết quả UNKNOWN và hệ thống dùng logic ba giá trị; khi đó không thể áp dụng máy móc mọi bảng chân trị hai giá trị cho truy vấn có NULL. Cần xét rõ cách xử lý NULL trong điều kiện thực tế.

Tương tự, biến đổi đại số bảo toàn giá trị logic của các biểu thức thuần. Nếu điều kiện trong chương trình có tác dụng phụ, phát sinh ngoại lệ hoặc phụ thuộc thứ tự đánh giá, việc đổi thứ tự hay nhóm điều kiện có thể làm thay đổi hành vi thực thi dù biểu thức Boolean tương đương.

### 8.4. Tối giản điều kiện

Xét:

\[
(A\land B)\lor(A\land\neg B)
\]

Đặt A làm nhân tử chung:

\[
=A\land(B\lor\neg B)
\]

Theo luật bù:

\[
=A\land1=A
\]

Vậy toàn bộ biểu thức chỉ tương đương với A. Điều kiện B không ảnh hưởng đến kết quả cuối cùng.
