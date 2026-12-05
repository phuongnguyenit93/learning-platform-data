# Bản đồ Karnaugh và ý tưởng tối giản hàm

Một hàm Boolean có thể được mô tả bằng bảng chân trị, biểu thức đại số hoặc mạch logic. Cùng một hàm thường có nhiều biểu thức tương đương, nhưng số lượng biến và phép toán trong các biểu thức đó có thể rất khác nhau. **Bản đồ Karnaugh** (Karnaugh map, K-map) là một cách sắp xếp các giá trị của bảng chân trị sao cho những trường hợp đầu vào chỉ khác nhau ở một biến nằm cạnh nhau. Nhờ đó, ta nhận ra các nhóm đầu vào có thể gộp lại và loại bỏ biến không ảnh hưởng đến kết quả trong nhóm.

K-map giúp rút gọn hàm Boolean để mạch tổ hợp cần ít cổng hơn, ít đầu vào hơn hoặc có cấu trúc dễ triển khai hơn. Công cụ này đặc biệt hữu ích với hàm có khoảng hai đến bốn biến; bản đồ năm hoặc sáu biến vẫn có thể dùng nhưng khó quan sát hơn. Với số biến lớn, các phương pháp thuật toán thường phù hợp hơn.

## 1. Mục tiêu của tối giản hàm Boolean

### 1.1. Hàm Boolean

Một hàm Boolean \(F\) nhận các biến nhị phân và trả về một giá trị thuộc \(\{0,1\}\):

\[
F:\{0,1\}^n\rightarrow\{0,1\}.
\]

Với \(n\) biến đầu vào, có \(2^n\) tổ hợp đầu vào. Bảng chân trị liệt kê giá trị đầu ra cho tất cả các tổ hợp đó.

Ví dụ với ba biến \(A,B,C\), một hàm Boolean có tám dòng đầu vào:

| \(A\) | \(B\) | \(C\) | \(F\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 1 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 |

### 1.2. Vì sao cần tối giản?

Một cách viết trực tiếp từ bảng chân trị có thể chứa nhiều hạng tử. Khi triển khai thành mạch, mỗi hạng tử có thể cần nhiều cổng AND, OR và NOT. Nếu tìm được biểu thức tương đương ngắn hơn, ta có thể:

- Giảm số hạng tử hoặc số literal (biến hay biến phủ định) trong biểu thức.
- Giảm số cổng hoặc số đầu vào cổng trong một cách triển khai hai tầng.
- Giảm độ phức tạp của sơ đồ logic và giúp việc kiểm tra dễ hơn.
- Tạo điều kiện cho một số tối ưu về diện tích, công suất hoặc độ trễ.

Tuy nhiên, biểu thức có ít literal nhất không nhất thiết tạo ra mạch nhanh nhất trong mọi công nghệ. K-map chủ yếu hỗ trợ tối giản đại số, thường theo dạng tổng của tích hoặc tích của tổng. Thiết kế vật lý còn phụ thuộc thư viện cổng, tải, độ trễ và các ràng buộc khác.

### 1.3. Hai dạng biểu thức chuẩn

**Tổng của các tích** (Sum of Products, SOP) là phép OR của các hạng tử AND:

\[
F=A'B+AC'+BC.
\]

**Tích của các tổng** (Product of Sums, POS) là phép AND của các hạng tử OR:

\[
F=(A+B')(A'+C)(B+C').
\]

Trong ký hiệu Boolean:

- \(+\) biểu diễn OR.
- Phép nhân hoặc viết liền biểu diễn AND.
- Dấu phẩy trên biến, như \(A'\), biểu diễn NOT.

Một hàm có thể được rút gọn theo SOP bằng cách nhóm các ô có giá trị 1, hoặc theo POS bằng cách nhóm các ô có giá trị 0.

## 2. Minterm, maxterm và chỉ số ô

### 2.1. Minterm

Một **minterm** của \(n\) biến là phép AND chứa mỗi biến đúng một lần, ở dạng thuận hoặc phủ định. Minterm có giá trị 1 tại đúng một tổ hợp đầu vào.

Với ba biến \(A,B,C\):

| Tổ hợp \(ABC\) | Minterm |
|---|---|
| 000 | \(A'B'C'\) |
| 001 | \(A'B'C\) |
| 010 | \(A'BC'\) |
| 011 | \(A'BC\) |
| 100 | \(AB'C'\) |
| 101 | \(AB'C\) |
| 110 | \(ABC'\) |
| 111 | \(ABC\) |

Nếu xem \(ABC\) là số nhị phân với \(A\) là bit có trọng số cao nhất, các minterm được đánh chỉ số từ 0 đến 7. Ví dụ, tổ hợp 101 có chỉ số \(5\), nên minterm tương ứng là \(m_5=AB'C\).

Ký hiệu:

\[
F(A,B,C)=\Sigma m(1,3,5)
\]

có nghĩa hàm bằng 1 tại các minterm 1, 3 và 5; các tổ hợp còn lại cho giá trị 0 nếu không có trạng thái không quan tâm.

### 2.2. Maxterm

Một **maxterm** là phép OR chứa mỗi biến đúng một lần, ở dạng thuận hoặc phủ định. Maxterm có giá trị 0 tại đúng một tổ hợp đầu vào.

Ví dụ với tổ hợp \(A B C=010\), maxterm bằng 0 tại tổ hợp đó là:

\[
M_2=(A+B'+C).
\]

Quy tắc dấu trong maxterm ngược với minterm:

- Bit 0 được viết thành biến thuận trong maxterm.
- Bit 1 được viết thành biến phủ định trong maxterm.

Ký hiệu:

\[
F(A,B,C)=\Pi M(0,2,4)
\]

chỉ ra các maxterm tại đó hàm bằng 0.

### 2.3. Chọn thứ tự biến nhất quán

Chỉ số minterm và maxterm phụ thuộc thứ tự biến đã chọn. Nếu quy ước thứ tự là \(A,B,C\), thì \(A\) là bit cao nhất, \(C\) là bit thấp nhất. Nếu đổi thứ tự thành \(C,B,A\), chỉ số sẽ thay đổi.

Khi điền K-map, phải giữ cùng một thứ tự biến từ bảng chân trị đến nhãn hàng, nhãn cột và danh sách minterm/maxterm.

## 3. Cấu trúc bản đồ Karnaugh

### 3.1. Nguyên tắc sắp xếp Gray

K-map sắp các tổ hợp đầu vào theo **mã Gray**: hai nhãn liên tiếp chỉ khác nhau đúng một bit. Với hai bit, thứ tự thường dùng là:

\[
00,\quad 01,\quad 11,\quad 10.
\]

Thứ tự này khác thứ tự nhị phân thông thường \(00,01,10,11\). Việc dùng mã Gray bảo đảm hai ô cạnh nhau tương ứng với hai tổ hợp chỉ khác một biến.

### 3.2. Bản đồ hai biến

Với hai biến \(A,B\), K-map có hai hàng hoặc hai cột, mỗi chiều gồm các giá trị 0 và 1:

| \(A\backslash B\) | 0 | 1 |
|---|---:|---:|
| 0 | \(m_0\) | \(m_1\) |
| 1 | \(m_2\) | \(m_3\) |

Mỗi ô đại diện cho một tổ hợp đầu vào. Ta điền 0 hoặc 1 theo bảng chân trị.

### 3.3. Bản đồ ba biến

Với ba biến, một cách bố trí phổ biến là đặt \(A\) ở hàng và \(BC\) ở cột. Nhãn cột theo mã Gray:

| \(A\backslash BC\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 0 | \(m_0\) | \(m_1\) | \(m_3\) | \(m_2\) |
| 1 | \(m_4\) | \(m_5\) | \(m_7\) | \(m_6\) |

Các cột 00 và 10 được xem là kề nhau vì nhãn chỉ khác bit \(B\). Do đó, mép trái và mép phải của bản đồ cũng tiếp giáp.

### 3.4. Bản đồ bốn biến

Với bốn biến, thường đặt \(AB\) ở hàng và \(CD\) ở cột, cả hai đều theo mã Gray:

| \(AB\backslash CD\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 00 | \(m_0\) | \(m_1\) | \(m_3\) | \(m_2\) |
| 01 | \(m_4\) | \(m_5\) | \(m_7\) | \(m_6\) |
| 11 | \(m_{12}\) | \(m_{13}\) | \(m_{15}\) | \(m_{14}\) |
| 10 | \(m_8\) | \(m_9\) | \(m_{11}\) | \(m_{10}\) |

Thứ tự hàng là \(00,01,11,10\), và thứ tự cột cũng vậy. Hai hàng đầu và cuối kề nhau; hai cột đầu và cuối cũng kề nhau.

### 3.5. Các cạnh tiếp giáp

Hai ô được xem là kề nhau nếu nhãn đầu vào của chúng chỉ khác nhau đúng một biến. Trên K-map:

- Hai ô cạnh nhau theo chiều ngang là kề nhau.
- Hai ô cạnh nhau theo chiều dọc là kề nhau.
- Hai mép đối diện cũng kề nhau do quy tắc quấn vòng.
- Hai ô chỉ chạm nhau ở góc không được xem là kề nhau.

Với bản đồ bốn biến, bốn góc có thể tạo thành một nhóm bốn ô vì các mép đối diện được nối với nhau. Hãy tưởng tượng bản đồ được cuộn theo cả hai chiều thành một mặt có tính tuần hoàn.

## 4. Quy tắc nhóm ô

### 4.1. Kích thước nhóm hợp lệ

Khi tối giản SOP, ta nhóm các ô 1. Mỗi nhóm phải có số ô là lũy thừa của 2:

\[
1,\quad 2,\quad 4,\quad 8,\quad 16,\ldots
\]

Nhóm thường tạo thành hình chữ nhật trên bản đồ, có thể đi qua mép. Một nhóm không được chứa ô 0; ô không quan tâm có thể được dùng nếu giúp mở rộng nhóm.

Với POS, ta nhóm các ô 0 theo các kích thước tương tự.

### 4.2. Vì sao kích thước nhóm phải là lũy thừa của 2?

Một nhóm \(2^k\) ô được tạo bằng cách cho \(k\) biến thay đổi qua mọi tổ hợp, trong khi các biến còn lại giữ nguyên. Các biến thay đổi bị loại khỏi hạng tử rút gọn.

Ví dụ:

- Nhóm 1 ô trong bản đồ bốn biến giữ lại cả bốn biến.
- Nhóm 2 ô loại được một biến, còn ba literal.
- Nhóm 4 ô loại được hai biến, còn hai literal.
- Nhóm 8 ô loại được ba biến, còn một literal.
- Nhóm 16 ô loại được cả bốn biến, hàm luôn bằng 1.

Nhóm càng lớn thường tạo ra hạng tử càng ngắn.

### 4.3. Có thể chồng lấp nhóm

Các nhóm được phép dùng chung một ô 1. Việc chồng lấp có thể cần thiết để tạo các nhóm lớn hơn hoặc để phủ hết các ô 1 bằng ít hạng tử hơn.

Mục tiêu không phải chia toàn bộ các ô 1 thành các nhóm rời nhau. Mục tiêu là chọn các nhóm sao cho mọi ô 1 được phủ ít nhất một lần và biểu thức thu được có chi phí phù hợp.

### 4.4. Không bắt buộc chỉ chọn nhóm lớn nhất tại mỗi bước

Nhóm lớn thường giảm số literal, nhưng lựa chọn nhóm còn phụ thuộc vào khả năng phủ các ô 1 còn lại. Một nhóm lớn có thể không thay thế được nhiều nhóm khác nếu làm một số ô khó phủ.

Vì vậy, hãy tìm các nhóm lớn hợp lệ, xác định nhóm bắt buộc, rồi chọn tập nhóm phủ toàn bộ ô 1 với số hạng tử và literal thấp. Với K-map nhỏ, có thể so sánh trực tiếp các cách phủ.

### 4.5. Nhóm đơn và nhóm không cần thiết

Một ô 1 đơn lẻ có thể tạo thành nhóm một ô nếu không thể ghép với ô 1 hoặc ô không quan tâm khác. Nhóm một ô giữ nguyên toàn bộ biến của minterm.

Ngược lại, một nhóm có thể là hợp lệ nhưng không cần thiết nếu mọi ô của nó đã được phủ bởi những nhóm khác và bỏ nó không làm mất ô 1 nào. Nhóm thừa có thể làm biểu thức dài hơn.

## 5. Rút gọn SOP bằng cách nhóm ô 1

### 5.1. Cách đọc một nhóm

Đối với mỗi nhóm ô 1:

1. So sánh nhãn đầu vào của tất cả ô trong nhóm.
2. Giữ lại những biến có cùng giá trị trong mọi ô.
3. Bỏ những biến thay đổi giữa các ô.
4. Nếu biến cố định bằng 1, viết biến thuận.
5. Nếu biến cố định bằng 0, viết biến phủ định.
6. Kết hợp các literal còn lại bằng AND để tạo một tích.

Các tích của các nhóm được nối bằng OR để tạo biểu thức SOP.

Ví dụ, nếu một nhóm có các tổ hợp \(A=1\), \(B\) thay đổi và \(C=0\), hạng tử của nhóm là:

\[
AC'.
\]

Biến \(B\) bị loại vì trong nhóm có cả \(B=0\) và \(B=1\).

### 5.2. Minterm kề nhau loại một biến

Hai minterm chỉ khác nhau ở một biến có thể gộp bằng luật:

\[
XY+XY'=X.
\]

Ví dụ:

\[
AB'C+ABC=C(B'+B)A=AC.
\]

Biến \(B\) xuất hiện ở cả hai dạng nên bị loại. K-map thể hiện trực quan việc áp dụng luật này nhiều lần cho nhóm 2, 4, 8 hoặc nhiều ô hơn.

### 5.3. Nhóm bốn ô

Với bốn biến \(A,B,C,D\), giả sử một nhóm bốn ô có:

- \(A=1\) ở cả bốn ô.
- \(D=0\) ở cả bốn ô.
- \(B\) và \(C\) thay đổi.

Hạng tử rút gọn là:

\[
AD'.
\]

Hai biến \(B,C\) được loại bỏ. Nhóm bốn ô tương đương với bốn minterm có cùng hai biến cố định.

## 6. Ví dụ đầy đủ với ba biến

Xét hàm:

\[
F(A,B,C)=\Sigma m(0,2,5,7).
\]

Hàm bằng 1 tại các tổ hợp 000, 010, 101 và 111; các tổ hợp còn lại bằng 0.

### 6.1. Điền K-map

Dùng hàng \(A\) và cột \(BC\) theo thứ tự Gray \(00,01,11,10\):

| \(A\backslash BC\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 1 |
| 1 | 0 | 1 | 1 | 0 |

### 6.2. Tìm nhóm thứ nhất

Hai ô ở hàng \(A=0\), cột \(BC=00\) và \(BC=10\) đều bằng 1. Hai cột này nằm ở hai mép nhưng vẫn kề nhau vì mã Gray 00 và 10 chỉ khác bit \(B\).

Trong nhóm:

- \(A=0\) cố định, nên có \(A'\).
- \(C=0\) cố định, nên có \(C'\).
- \(B\) thay đổi, nên bị loại.

Hạng tử thứ nhất:

\[
A'C'.
\]

### 6.3. Tìm nhóm thứ hai

Hai ô ở hàng \(A=1\), cột \(BC=01\) và \(BC=11\) đều bằng 1 và kề nhau.

Trong nhóm:

- \(A=1\) cố định, nên có \(A\).
- \(C=1\) cố định, nên có \(C\).
- \(B\) thay đổi, nên bị loại.

Hạng tử thứ hai:

\[
AC.
\]

### 6.4. Biểu thức rút gọn

Kết hợp hai nhóm:

\[
\boxed{F=A'C'+AC.}
\]

Biến \(B\) không xuất hiện trong biểu thức rút gọn vì đầu ra không phụ thuộc vào giá trị của \(B\) đối với từng cặp đầu vào đã được ghép.

Biểu thức này là phép tương đương logic (XNOR) giữa \(A\) và \(C\): đầu ra bằng 1 khi hai biến có cùng giá trị.

### 6.5. Kiểm tra lại

Ta kiểm tra các tổ hợp:

| \(A\) | \(C\) | \(A'C'+AC\) |
|---:|---:|---:|
| 0 | 0 | 1 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

Mỗi giá trị của \(B\) đều cho cùng kết quả khi \(A,C\) cố định. Kết quả khớp với bốn minterm ban đầu.

## 7. Ví dụ bốn biến với nhóm quấn mép

Xét:

\[
F(A,B,C,D)=\Sigma m(0,2,5,7,8,10,13,15).
\]

Điền các giá trị vào K-map theo thứ tự Gray \(AB=00,01,11,10\) và \(CD=00,01,11,10\):

| \(AB\backslash CD\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 00 | 1 | 0 | 0 | 1 |
| 01 | 0 | 1 | 1 | 0 |
| 11 | 0 | 1 | 1 | 0 |
| 10 | 1 | 0 | 0 | 1 |

### 7.1. Nhóm bốn ô ở bốn góc

Bốn ô góc có các chỉ số \(m_0,m_2,m_8,m_{10}\). Chúng tạo thành một nhóm bốn ô vì hàng đầu kề hàng cuối và cột đầu kề cột cuối.

Trong bốn ô này:

- \(B=0\) luôn cố định.
- \(D=0\) luôn cố định.
- \(A\) và \(C\) thay đổi.

Hạng tử thu được:

\[
B'D'.
\]

### 7.2. Nhóm bốn ô ở vùng giữa

Bốn ô ở hai hàng \(AB=01,11\) và hai cột \(CD=01,11\) có các chỉ số \(m_5,m_7,m_{13},m_{15}\).

Trong nhóm:

- \(B=1\) cố định.
- \(D=1\) cố định.
- \(A\) và \(C\) thay đổi.

Hạng tử thu được:

\[
BD.
\]

### 7.3. Kết quả

Hai nhóm phủ hết các ô 1:

\[
\boxed{F=B'D'+BD.}
\]

Kết quả không phụ thuộc vào \(A\) và \(C\). Đây là ví dụ cho thấy một nhóm có thể đi qua cả hai cặp mép đối diện của bản đồ.

## 8. Rút gọn POS bằng cách nhóm ô 0

### 8.1. Quy tắc tạo maxterm

Nếu nhóm ô 0 để tạo POS, ta giữ các biến không đổi trong nhóm và tạo một tổng (OR) bằng các literal sao cho tổng đó bằng 0 tại mọi ô trong nhóm.

Quy tắc dấu:

- Biến cố định bằng 0 được viết ở dạng thuận.
- Biến cố định bằng 1 được viết ở dạng phủ định.
- Biến thay đổi bị loại.

Ví dụ, nếu trong nhóm ô 0 có \(A=0\), \(B=1\), còn \(C\) thay đổi, maxterm tương ứng là:

\[
(A+B').
\]

Khi \(A=0,B=1\), cả \(A\) và \(B'\) đều bằng 0, nên tổng bằng 0.

### 8.2. Kết hợp các nhóm

Mỗi nhóm 0 tạo một maxterm. Các maxterm được nối bằng AND:

\[
F=(\text{maxterm}_1)(\text{maxterm}_2)\cdots.
\]

Việc nhóm ô 0 thường hữu ích khi số ô 0 ít hơn số ô 1 hoặc khi dạng POS phù hợp hơn với cổng NAND/NOR và cấu trúc mạch đang dùng.

### 8.3. Chọn SOP hay POS

Một hàm có thể được tối giản theo cả hai dạng. Hãy so sánh:

- Số hạng tử trong SOP và số maxterm trong POS.
- Số literal của từng biểu thức.
- Cấu trúc cổng sẵn có hoặc yêu cầu triển khai.

Không có quy tắc rằng SOP luôn ngắn hơn POS hoặc ngược lại.

## 9. Prime implicant và nhóm thiết yếu

### 9.1. Implicant

Một tích các literal là **implicant** của hàm \(F\) nếu mỗi tổ hợp đầu vào làm tích đó bằng 1 đều làm \(F=1\). Trên K-map SOP, một implicant tương ứng với một nhóm ô 1 hợp lệ, có thể sử dụng thêm ô không quan tâm.

### 9.2. Prime implicant

Một **prime implicant** là implicant không thể mở rộng thành nhóm lớn hơn mà vẫn chỉ chứa các ô 1 hoặc ô không quan tâm. Nói cách khác, ta không thể loại thêm literal nào khỏi tích mà vẫn bảo đảm nó chỉ phủ các tổ hợp được phép cho giá trị 1.

Các nhóm lớn tối đa trên K-map tương ứng với các prime implicant.

### 9.3. Prime implicant thiết yếu

Một prime implicant là **thiết yếu** (essential prime implicant) nếu nó phủ ít nhất một ô 1 mà không prime implicant nào khác phủ ô đó.

Mọi biểu thức SOP tối giản phải chọn các prime implicant thiết yếu, vì nếu bỏ một nhóm như vậy thì ô 1 riêng biệt của nó sẽ không được phủ.

Sau khi chọn các nhóm thiết yếu, tiếp tục phủ các ô 1 còn lại bằng một tập nhóm phù hợp. Nếu có nhiều cách phủ, có thể so sánh số hạng tử và tổng số literal.

### 9.4. Phủ tối thiểu

Bài toán chọn nhóm là bài toán phủ các minterm:

1. Liệt kê các prime implicant.
2. Xác định minterm nào được phủ bởi từng prime implicant.
3. Chọn mọi prime implicant thiết yếu.
4. Phủ các minterm còn lại bằng số nhóm nhỏ nhất hoặc chi phí thấp nhất theo tiêu chí đã chọn.

Với K-map ít biến, ta thường giải bằng quan sát. Khi có nhiều nhóm và nhiều lựa chọn, có thể lập bảng phủ hoặc dùng thuật toán tối giản Boolean.

## 10. Ô không quan tâm (don't-care)

### 10.1. Ý nghĩa

Trong một số hệ thống, có tổ hợp đầu vào không bao giờ xảy ra hoặc đầu ra tại tổ hợp đó không được yêu cầu xác định. Các trường hợp này được gọi là **don't-care conditions**, thường ký hiệu \(X\), \(d\) hoặc liệt kê riêng trong ký hiệu hàm.

Ví dụ:

\[
F(A,B,C)=\Sigma m(1,3,7),\qquad
d(A,B,C)=\Sigma m(5).
\]

Các ô \(m_1,m_3,m_7\) bắt buộc bằng 1; ô \(m_5\) có thể được xem như 0 hoặc 1 tùy cách tối giản.

### 10.2. Cách sử dụng

Khi nhóm SOP:

- Ô 1 bắt buộc phải được phủ.
- Ô 0 không được đưa vào nhóm.
- Ô \(X\) có thể đưa vào nhóm nếu giúp tạo nhóm lớn hơn.
- Không cần đưa mọi ô \(X\) vào nhóm.

Khi nhóm POS, quy tắc tương tự áp dụng cho ô 0; ô \(X\) có thể được xem như 0 nếu giúp mở rộng nhóm 0.

### 10.3. Ví dụ dùng don't-care

Với hàm ở trên, dùng K-map ba biến:

| \(A\backslash BC\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 0 |
| 1 | 0 | \(X\) | 1 | 0 |

Ba ô 1 nằm tại \(m_1,m_3,m_7\), và ô \(m_5\) là don't-care. Ta có thể nhóm cả bốn ô có \(C=1\): \(m_1,m_3,m_5,m_7\).

Trong nhóm, \(A\) và \(B\) thay đổi, còn \(C=1\) cố định. Do đó:

\[
\boxed{F=C.}
\]

Nếu không sử dụng ô don't-care, hàm có thể cần nhiều literal hơn. Ô \(X\) chỉ được dùng theo cách giúp biểu thức tương đương với mọi trường hợp đầu ra đã xác định.

### 10.4. Cẩn thận với đầu vào không hợp lệ

Chỉ được khai báo don't-care khi đặc tả thực sự cho phép đầu ra tùy ý tại các tổ hợp đó. Nếu một tổ hợp có thể xảy ra trong hệ thống, không được tùy tiện xem nó là don't-care chỉ để rút gọn biểu thức.

## 11. Quy trình tối giản bằng K-map

Có thể thực hiện theo các bước sau:

1. **Xác định biến và thứ tự biến:** ghi rõ thứ tự bit dùng để đánh số minterm.
2. **Lập bảng chân trị hoặc danh sách minterm/maxterm:** xác định chính xác các tổ hợp cho đầu ra 1 và 0.
3. **Vẽ K-map:** sắp nhãn hàng và cột theo mã Gray.
4. **Điền giá trị:** điền 1, 0 và \(X\) vào đúng ô.
5. **Chọn dạng cần tối giản:** nhóm ô 1 cho SOP hoặc nhóm ô 0 cho POS.
6. **Tạo nhóm hợp lệ:** số ô là lũy thừa của 2, các ô kề nhau theo cạnh hoặc qua mép, không đưa giá trị đối nghịch vào nhóm.
7. **Tìm nhóm lớn và nhóm thiết yếu:** ưu tiên nhóm lớn, xác định các prime implicant và ô chỉ được một nhóm phủ.
8. **Phủ hết các ô bắt buộc:** mọi ô 1 phải được phủ trong SOP; mọi ô 0 phải được phủ trong POS.
9. **Viết biểu thức:** giữ biến cố định, loại biến thay đổi, kết hợp literal đúng dấu.
10. **Kiểm tra lại:** đối chiếu biểu thức với bảng chân trị hoặc thay các tổ hợp đại diện vào biểu thức.

Không nên bắt đầu nhóm trước khi xác định chính xác thứ tự Gray và vị trí minterm. Một ô điền sai sẽ làm toàn bộ quá trình tối giản sai theo.

## 12. Giới hạn và lựa chọn công cụ

### 12.1. Số biến

K-map thường dễ đọc với hai, ba hoặc bốn biến. Bản đồ năm biến có thể biểu diễn bằng hai bản đồ bốn biến; bản đồ sáu biến có thể dùng bốn bản đồ. Khi số biến tăng, việc theo dõi nhóm chồng lấp và quan hệ kề nhau trở nên khó hơn.

Với nhiều biến, các phương pháp như Quine–McCluskey hoặc công cụ tối giản logic có thể hệ thống hóa việc tìm implicant và phủ minterm. Một số công cụ dùng thuật toán heuristic như Espresso để xử lý hàm lớn.

### 12.2. Tối giản biểu thức và tối ưu mạch là hai mục tiêu liên quan nhưng khác nhau

K-map giúp tìm biểu thức tối giản theo một tiêu chí đại số, chẳng hạn số hạng tử hoặc số literal trong SOP/POS. Mạch thực tế còn có thể cần tối ưu:

- Số tầng logic.
- Độ trễ đường tới hạn.
- Công suất chuyển mạch.
- Số cổng và loại cổng có sẵn.
- Tải đầu ra và khả năng điều khiển tải.

Vì vậy, sau khi tối giản đại số, thiết kế mạch vẫn cần được đánh giá theo ràng buộc phần cứng.

### 12.3. Hiện tượng hazard

Trong mạch thực, các đường tín hiệu có độ trễ khác nhau. Khi đầu vào thay đổi, đầu ra có thể xuất hiện xung ngắn ngoài dự kiến dù biểu thức Boolean đúng ở trạng thái ổn định. Hiện tượng này gọi là **hazard**.

Một biểu thức SOP tối giản có thể bỏ một nhóm dư thừa vốn giúp duy trì phủ chồng giữa các trạng thái kề nhau. Trong một số mạch bất đồng bộ, người thiết kế có thể thêm nhóm dư để loại static hazard. Vì vậy, mục tiêu giảm literal tuyệt đối không phải lúc nào cũng là mục tiêu duy nhất.

## 13. Những lỗi thường gặp

- **Dùng thứ tự nhị phân thay cho Gray:** các ô đặt cạnh nhau có thể khác nhiều hơn một biến, khiến việc nhóm sai.
- **Quên mép đối diện cũng kề nhau:** hai cột đầu-cuối hoặc hàng đầu-cuối có thể thuộc cùng một nhóm.
- **Nhóm chéo:** hai ô chỉ chạm nhau ở góc không phải hai ô kề theo K-map.
- **Tạo nhóm có số ô không phải lũy thừa của 2:** nhóm ba hoặc sáu ô không hợp lệ.
- **Bỏ sót ô 1:** trong SOP, mọi ô 1 bắt buộc phải được phủ ít nhất một lần.
- **Đưa ô 0 vào nhóm SOP:** nhóm SOP chỉ chứa ô 1 và có thể thêm ô don't-care.
- **Không loại biến thay đổi:** nhóm hai, bốn hoặc tám ô phải loại các biến thay đổi trong nhóm.
- **Viết sai dấu literal:** với nhóm 1, biến cố định 1 viết thuận và biến cố định 0 viết phủ định; với nhóm 0 để tạo POS, quy tắc dấu đảo lại.
- **Cấm nhóm chồng lấp:** nhóm được phép dùng chung ô nếu giúp phủ tối thiểu.
- **Dùng tất cả ô don't-care:** chỉ dùng ô \(X\) khi nó có ích cho việc rút gọn.
- **Nhầm prime implicant với prime implicant thiết yếu:** không phải mọi nhóm tối đa đều bắt buộc được chọn.
- **Tin rằng biểu thức ít literal nhất luôn là mạch tốt nhất:** còn phải xét độ trễ, công suất, loại cổng và hazard.

## 14. Tự kiểm tra

1. K-map sắp xếp các ô theo nguyên tắc nào?
2. Vì sao thứ tự cột ba biến thường là 00, 01, 11, 10?
3. Hai ô ở hai mép đối diện có thể kề nhau không?
4. Vì sao nhóm hợp lệ phải có số ô là lũy thừa của 2?
5. Khi rút gọn SOP, biến cố định bằng 0 được viết như thế nào?
6. Khi rút gọn POS bằng nhóm ô 0, biến cố định bằng 0 được viết như thế nào?
7. Một prime implicant thiết yếu có đặc điểm gì?
8. Ô don't-care có bắt buộc phải được phủ không?
9. Có thể nhóm hai ô chỉ chạm nhau ở góc không?
10. Vì sao tính kết hợp của phép toán liên quan đến khả năng gộp dữ liệu, còn K-map lại liên quan đến rút gọn hàm?
11. Vì sao biểu thức SOP tối giản vẫn có thể cần thêm nhóm khi thiết kế mạch bất đồng bộ?

**Gợi ý trả lời:**

1. Theo mã Gray, để hai nhãn kề nhau chỉ khác đúng một bit.
2. Vì các cặp liên tiếp chỉ khác một bit; đặc biệt 00 và 10 cũng kề nhau qua mép.
3. Có. Bản đồ được xem như quấn vòng theo hàng và cột.
4. Vì nhóm \(2^k\) ô biểu diễn \(k\) biến thay đổi và có thể loại bỏ chúng một cách nhất quán.
5. Viết biến phủ định, ví dụ \(A'\).
6. Viết biến thuận, ví dụ \(A\), để tổng bằng 0 tại các ô có \(A=0\).
7. Nó phủ ít nhất một ô 1 không được prime implicant nào khác phủ.
8. Không. Có thể dùng nếu giúp mở rộng nhóm, nhưng không bắt buộc.
9. Không. Kề nhau theo cạnh hoặc qua mép mới được nhóm.
10. Tính kết hợp cho phép thay đổi cách đặt ngoặc khi gộp nhiều giá trị; K-map tận dụng các đầu vào chỉ khác một biến để loại literal khỏi biểu thức Boolean.
11. Nhóm dư có thể giữ sự phủ chồng giữa các trạng thái chuyển tiếp và loại một số static hazard do độ trễ khác nhau.

## 15. Kết nối với các chủ đề tiếp theo

Bản đồ Karnaugh biến bảng chân trị thành một bố cục hình học dựa trên mã Gray. Các ô kề nhau chỉ khác một biến, vì vậy có thể gộp chúng để loại biến đó khỏi biểu thức. Nhóm ô 1 tạo SOP; nhóm ô 0 tạo POS; nhóm lớn, prime implicant và prime implicant thiết yếu giúp tìm cách phủ ngắn gọn.

Kỹ thuật này nối đại số Boolean với thiết kế mạch số: một biểu thức tương đương có thể dẫn đến cách triển khai logic gọn hơn. Khi áp dụng, hãy kiểm tra thứ tự biến, quy tắc quấn mép, kích thước nhóm, trạng thái don't-care và bảng chân trị sau rút gọn. Kết quả đại số là cơ sở cho thiết kế, còn mạch thực tế vẫn cần được xem xét theo độ trễ, công suất và các hiện tượng tín hiệu.
