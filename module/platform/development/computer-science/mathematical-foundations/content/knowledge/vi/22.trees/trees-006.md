# Cây có thứ tự và cây không có thứ tự

## 1. Cây gốc và quan hệ cha – con

Một **cây** trong lý thuyết đồ thị là một đồ thị vô hướng liên thông và không có chu trình. Khi chọn một đỉnh làm **gốc**, ta thu được một cây gốc. Gốc tạo ra quan hệ cha – con:

- Gốc không có cha.
- Mỗi đỉnh khác gốc có đúng một cha: đỉnh đứng ngay trước nó trên đường đi duy nhất từ gốc đến đỉnh đó.
- Các đỉnh có cùng cha được gọi là anh em.
- Một đỉnh không có con được gọi là lá.

Trong bài học này, ta xét cây gốc hữu hạn. Hai cây được xem là cùng một dạng nếu có một phép đẳng cấu bảo toàn gốc và cấu trúc cha – con. Ta chưa xét nhãn riêng trên các đỉnh; vai trò của nhãn sẽ được phân biệt ở phần sau.

Cây gốc cho phép mô tả dữ liệu phân cấp như thư mục, cấu trúc cú pháp, cây quyết định và các cấu trúc phân cấp trong thuật toán. Tuy nhiên, khi mô hình hóa, cần xác định các con của một đỉnh có vị trí cố định hay chỉ là một tập các nhánh.

## 2. Cây gốc có thứ tự

Một **cây gốc có thứ tự** (ordered rooted tree) là cây gốc trong đó các con của mỗi đỉnh được sắp xếp theo một thứ tự tuyến tính. Ta có thể gọi các con là con thứ nhất, con thứ hai, con thứ ba, v.v.

Thứ tự được xác định riêng tại từng đỉnh. Nếu một đỉnh có ba con, việc đổi chỗ con thứ nhất và con thứ ba làm thay đổi cây có thứ tự, trừ trường hợp các nhánh tương ứng không tạo ra khác biệt trong cấu trúc được xét.

Cây gốc có thứ tự còn thường được gọi là cây phẳng có gốc (rooted plane tree). Từ “phẳng” ở đây gắn với cách sắp thứ tự các nhánh quanh cấu trúc gốc; ta không dùng nó để nói về tính phẳng của một đồ thị bất kỳ trong mặt phẳng.

**Ví dụ.** Xét gốc \(r\) có hai con:

- Một con là lá \(a\).
- Con còn lại là đỉnh \(b\), và \(b\) có hai con là \(c,d\).

Nếu thứ tự con của \(r\) là \(a\) trước \(b\), ta có một cây có thứ tự. Nếu thứ tự là \(b\) trước \(a\), ta có một cây có thứ tự khác. Cấu trúc kết nối không đổi, nhưng vị trí trái – phải của hai nhánh đã đổi.

Trong biểu diễn bằng danh sách kề có thứ tự, danh sách con của mỗi đỉnh lưu đúng thứ tự này. Chẳng hạn:

~~~text
children(r) = [a, b]
children(b) = [c, d]
children(a) = []
children(c) = []
children(d) = []
~~~

Nếu đổi danh sách con của r thành [b, a], ta đã mô tả một cây có thứ tự khác.

## 3. Cây gốc không có thứ tự

Một **cây gốc không có thứ tự** (unordered rooted tree) là cây gốc trong đó các con của một đỉnh không được gán thứ tự. Các con tạo thành một tập nhánh; đổi vị trí các nhánh anh em không làm thay đổi cây.

Với ví dụ ở phần trước, hai cách viết danh sách con [a, b] và [b, a] mô tả cùng một cây gốc không có thứ tự. Ta chỉ quan tâm rằng gốc có hai nhánh: một nhánh là lá và một nhánh có hai lá con.

Đẳng cấu giữa hai cây gốc không có thứ tự phải bảo toàn gốc và quan hệ kề, nhưng được phép hoán vị các con của cùng một đỉnh. Vì vậy:

- Trong cây có thứ tự, vị trí của mỗi nhánh là một phần của cấu trúc.
- Trong cây không có thứ tự, chỉ tập hợp các dạng nhánh mới quan trọng; thứ tự liệt kê các nhánh không quan trọng.

Một cách lưu trữ cây không có thứ tự có thể dùng tập hoặc danh sách con mà thứ tự phần tử không mang ý nghĩa. Nếu dùng danh sách để thuận tiện khi cài đặt, ta không được xem hai danh sách khác thứ tự là hai cây khác nhau.

## 4. Thứ tự của nhánh khác với nhãn của đỉnh

Hai khái niệm thường bị nhầm lẫn là **thứ tự con** và **nhãn đỉnh**. Đây là hai thuộc tính độc lập.

- Thứ tự con cho biết các nhánh anh em được sắp trước – sau như thế nào.
- Nhãn đỉnh là dữ liệu gắn với từng đỉnh, chẳng hạn tên, mã định danh hoặc giá trị.

Một cây không có thứ tự vẫn có thể có nhãn. Khi nhãn có ý nghĩa, phép đẳng cấu phải bảo toàn nhãn; khi đếm cây không nhãn, các nhãn được bỏ qua.

Ví dụ, gốc có hai con mang nhãn A và B. Nếu nhãn có ý nghĩa, đổi hai nhãn làm thay đổi cấu trúc được gán nhãn, ngay cả khi cây không có thứ tự. Ngược lại, nếu bỏ qua nhãn, hai cây chỉ khác tên đỉnh có thể được xem là cùng một dạng.

| Thuộc tính | Câu hỏi cần trả lời | Khi đổi vị trí hai nhánh anh em |
|---|---|---|
| Cây có thứ tự | Nhánh nào đứng trước, nhánh nào đứng sau? | Thường tạo cây khác |
| Cây không có thứ tự | Có những nhánh con nào? | Không tạo cây khác |
| Cây có nhãn | Mỗi đỉnh mang dữ liệu gì? | Phụ thuộc nhãn có bị đổi hay không |
| Cây không nhãn | Chỉ xét hình dạng cấu trúc? | Bỏ qua tên đỉnh |

Khi một bài toán yêu cầu đếm cây, cần nói rõ cây có gốc hay không, có thứ tự con hay không, và nhãn đỉnh có được phân biệt hay không.

## 5. Đếm cây gốc có thứ tự bằng số Catalan

Gọi \(p_n\) là số dạng cây gốc có thứ tự không nhãn có đúng \(n\) cạnh. Một cây chỉ có gốc và không có cạnh được tính là một cây, nên \(p_0=1\).

Một cây gốc có thứ tự gồm gốc và một dãy có thứ tự các cây con. Mỗi cây con được nối với gốc bằng một cạnh. Nếu bỏ qua cạnh nối, phần cây con là một cây gốc có thứ tự nhỏ hơn.

Gọi \(P(x)\) là hàm sinh theo số cạnh:

\[
P(x)=\sum_{n\ge0}p_nx^n.
\]

Mỗi cây con đóng góp một hệ số \(x\) cho cạnh nối với gốc và một hệ số \(P(x)\) cho cấu trúc bên trong. Vì số cây con có thể là 0, 1, 2, ... và thứ tự của chúng được giữ lại, ta có

\[
P(x)=1+xP(x)+(xP(x))^2+\cdots
=\frac{1}{1-xP(x)}.
\]

Suy ra

\[
P(x)=1+xP(x)^2.
\]

So sánh hệ số của \(x^n\), ta thu được

\[
p_0=1,\qquad
p_n=\sum_{i=0}^{n-1}p_i p_{n-1-i}
\quad(n\ge1).
\]

Đây chính là truy hồi Catalan. Vì vậy,

\[
\boxed{p_n=C_n=\frac{1}{n+1}\binom{2n}{n}}.
\]

Số cây gốc có thứ tự có \(n\) cạnh lần lượt là:

| Số cạnh \(n\) | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Số cây gốc có thứ tự \(p_n\) | 1 | 1 | 2 | 5 | 14 |

### 5.1. Song ánh với dãy ngoặc đúng

Ta có thể mã hóa một cây gốc có thứ tự bằng dãy ngoặc đúng:

1. Bắt đầu tại gốc.
2. Mỗi khi đi từ một đỉnh xuống một con, ghi dấu mở.
3. Khi quay lại từ con đó về cha, ghi dấu đóng.
4. Duyệt các con theo thứ tự đã cho.

Mỗi cạnh được đi xuống một lần và quay lên một lần, nên dãy có \(n\) cặp ngoặc. Trong mọi tiền tố, số bước đi xuống không ít hơn số lần quay lên; khi kết thúc, hai số bằng nhau. Do đó ta thu được một dãy ngoặc đúng.

Ngược lại, có thể đọc một dãy ngoặc đúng bằng cách tạo một đỉnh con khi gặp dấu mở và quay về cha khi gặp dấu đóng. Thứ tự xuất hiện của các dấu mở xác định thứ tự các con. Hai phép biến đổi là nghịch đảo của nhau, nên đây là một song ánh.

Vì số dãy ngoặc đúng có \(n\) cặp là \(C_n\), ta cũng suy ra số cây gốc có thứ tự có \(n\) cạnh là \(C_n\).

## 6. Đếm cây gốc không có thứ tự

Gọi \(u_n\) là số dạng cây gốc không thứ tự, không nhãn, có \(n\) cạnh. Điểm khác biệt khi đếm là các cây con của gốc tạo thành một **đa tập**: có thể có nhiều cây con cùng dạng, và hoán đổi chúng không tạo ra cấu trúc mới.

Với cây có thứ tự, ta đếm các dãy cây con. Với cây không có thứ tự, ta đếm các đa tập cây con. Do đó, không thể dùng trực tiếp truy hồi Catalan ở phần trước.

Một cách mô tả bằng hàm sinh là đếm theo số đỉnh. Gọi \(t_m\) là số dạng cây gốc không thứ tự có \(m\) đỉnh và đặt

\[
T(x)=\sum_{m\ge1}t_mx^m.
\]

Mỗi cây gồm một gốc, cùng với một đa tập các cây gốc không thứ tự làm nhánh con. Với mỗi dạng cây con có \(j\) đỉnh, ta có thể chọn số bản sao là 0, 1, 2, ...; phần đóng góp tương ứng là

\[
1+x^j+x^{2j}+\cdots=\frac{1}{1-x^j}.
\]

Có \(t_j\) dạng cây con với \(j\) đỉnh. Nhân các lựa chọn cho mọi kích thước và mọi dạng cây con, rồi nhân thêm \(x\) cho gốc, ta được

\[
\boxed{
T(x)=x\prod_{j\ge1}(1-x^j)^{-t_j}
}.
\]

Đây là một đẳng thức hàm sinh hình thức: để tìm hệ số của một bậc cố định, chỉ cần xét hữu hạn các kích thước cây con có thể xuất hiện.

Một vài giá trị đầu tiên:

| Số đỉnh \(m\) | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Số cây gốc không thứ tự \(t_m\) | 1 | 1 | 2 | 4 | 9 |

Vì cây có \(m\) đỉnh có \(m-1\) cạnh, ta có \(u_n=t_{n+1}\). Do đó:

| Số cạnh \(n\) | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Số cây gốc không thứ tự \(u_n\) | 1 | 1 | 2 | 4 | 9 |

Dãy này khác dãy Catalan. Không có công thức Catalan đơn giản cho số cây gốc không thứ tự; việc đếm phải xử lý các nhánh lặp và phép đối xứng giữa các nhánh.

## 7. Ví dụ trực quan: vì sao số lượng khác nhau?

Với 3 cạnh, có 5 dạng cây gốc có thứ tự nhưng chỉ có 4 dạng cây gốc không thứ tự.

Bốn dạng cấu trúc không thứ tự có thể mô tả như sau:

1. Một đường đi gồm 3 cạnh bắt đầu từ gốc.
2. Gốc có một con, và con đó có hai con lá.
3. Gốc có ba con đều là lá.
4. Gốc có hai con: một con là lá, con còn lại có một con lá.

Ở dạng thứ tư, cây có thứ tự phân biệt hai trường hợp: nhánh lá đứng trước nhánh có một con, hoặc đứng sau nhánh đó. Hai trường hợp này nhập thành một dạng khi bỏ thứ tự. Ba dạng còn lại không tạo thêm sự khác biệt do hoán đổi các con.

Vì vậy,

\[
5\text{ cây có thứ tự}\quad\longrightarrow\quad
4\text{ cây không có thứ tự}.
\]

Đây là lý do số cây không thứ tự không thể được tính bằng cách lấy số cây có thứ tự rồi chia cho giai thừa của số con. Số nhánh của các đỉnh có thể khác nhau, và nhiều nhánh còn có hình dạng giống hệt nhau.

## 8. Biểu diễn và so sánh trong khoa học máy tính

Cách chọn mô hình cây ảnh hưởng trực tiếp đến cách lưu trữ, so sánh và xử lý dữ liệu.

### 8.1. Cấu trúc mà thứ tự có ý nghĩa

Trong cây cú pháp trừu tượng (AST), các con của một nút thường tương ứng với các thành phần có vị trí xác định. Ví dụ, nút phép trừ có toán hạng trái và toán hạng phải:

Hai biểu thức \(a-b\) và \(b-a\) có cấu trúc cú pháp khác nhau và nói chung cho kết quả khác nhau. Vì vậy, đổi hai con của nút phép trừ tạo ra một cây cú pháp khác.

Tương tự, trong cây biểu diễn danh sách hoặc cây quyết định có nhánh trái – phải, thứ tự con là một phần của dữ liệu.

### 8.2. Cấu trúc mà thứ tự không có ý nghĩa

Trong một mô hình phân cấp mà các nhánh anh em chỉ là tập các nhóm con, thứ tự liệt kê không làm thay đổi cấu trúc. Chẳng hạn, nếu một nút biểu diễn tập các thành phần trực thuộc mà không gán vị trí, hai cách liệt kê cùng các thành phần là tương đương.

Khi lưu bằng danh sách, thứ tự có thể thay đổi do cách đọc dữ liệu hoặc cách duyệt. Nếu bài toán coi cây là không thứ tự, thuật toán so sánh không được dựa vào vị trí phần tử trong danh sách.

### 8.3. Mã hóa chuẩn để so sánh cây

Với cây gốc có thứ tự, có thể mã hóa đệ quy bằng cách giữ nguyên thứ tự mã hóa của các con. Với cây gốc không thứ tự, ta mã hóa từng cây con, sắp xếp các mã hóa rồi ghép lại.

Một dạng mã hóa đơn giản cho cây không nhãn:

~~~text
Canonical(node):
    childCodes = []
    for child in children(node):
        childCodes.append(Canonical(child))
    sort(childCodes)
    return "(" + concatenate(childCodes) + ")"
~~~

Với cây có thứ tự, bỏ thao tác sort(childCodes) để giữ nguyên thứ tự ban đầu.

Mã hóa này cho cùng một chuỗi đối với các cây gốc không thứ tự đẳng cấu. Nếu đỉnh có nhãn và nhãn cần được bảo toàn, đưa nhãn vào mã hóa tại mỗi nút. Khi triển khai thực tế, có thể dùng chuỗi, mã băm hoặc số nguyên định danh cho chữ ký cấu trúc; nếu dùng mã băm, cần xử lý khả năng va chạm theo yêu cầu chính xác của ứng dụng.

## 9. Những nhầm lẫn thường gặp

- **Nhầm cây có thứ tự với cây có nhãn:** thứ tự con mô tả vị trí tương đối của các nhánh; nhãn mô tả dữ liệu của đỉnh. Cây không thứ tự vẫn có thể có nhãn.
- **Nhầm danh sách lưu trữ với ý nghĩa toán học:** một cây không thứ tự có thể được cài đặt bằng danh sách, nhưng thứ tự phần tử trong danh sách không được dùng để phân biệt cấu trúc.
- **Chia số cây có thứ tự cho \(k!\):** phép chia này không loại bỏ đúng các đối xứng trong mọi trường hợp. Các đỉnh có số con khác nhau và các nhánh giống nhau khiến số hoán vị tương đương thay đổi.
- **Bỏ qua gốc:** cây gốc và cây không gốc là hai mô hình khác nhau. Các công thức đếm ở bài này xét cây gốc.
- **Dùng công thức Catalan cho cây không thứ tự:** số Catalan đếm cây gốc có thứ tự theo số cạnh. Cây gốc không thứ tự được đếm bằng một dãy số khác.

## 10. Bài tập tự kiểm tra

**Bài 1.** Một gốc có hai con: một con là lá, con còn lại có hai con lá. Có bao nhiêu dạng cây nếu các con có thứ tự? Có bao nhiêu dạng nếu không có thứ tự?

**Bài 2.** Tính số cây gốc có thứ tự có đúng 4 cạnh. Giải thích công thức được dùng.

**Bài 3.** Vì sao hai cây gốc không thứ tự có cùng các nhánh con nhưng lưu các nhánh theo hai thứ tự khác nhau vẫn được xem là đẳng cấu?

**Bài 4.** Phân biệt cây cú pháp của biểu thức \(a-b\) với \(b-a\) theo khái niệm cây có thứ tự.

**Bài 5.** Có thể lấy số cây gốc có thứ tự có 3 cạnh là 5 rồi chia cho \(3!\) để thu được số cây gốc không thứ tự không? Giải thích.

**Đáp án kiểm tra:**

- Bài 1: Có 2 dạng có thứ tự (nhánh lá đứng trước hoặc sau nhánh có hai lá); có 1 dạng không thứ tự.
- Bài 2: \(C_4=\frac{1}{5}\binom84=14\).
- Bài 3: Đẳng cấu cây không thứ tự bảo toàn gốc và quan hệ cha – con, nhưng cho phép hoán vị các con của cùng một đỉnh.
- Bài 4: Nút phép trừ có hai vị trí toán hạng trái và phải. Đổi hai toán hạng làm thay đổi cây có thứ tự và biểu thức được biểu diễn.
- Bài 5: Không. Phép hoán vị các nhánh không tác động tự do như nhau ở mọi cây; các nhánh giống nhau có thể tạo đối xứng, còn các đỉnh có số con khác nhau. Với 3 cạnh, số cây gốc không thứ tự là 4, không phải \(5/3!\).

Khi mô hình hóa một cấu trúc phân cấp, hãy xác định trước việc thứ tự các nhánh có mang ý nghĩa hay không, gốc có được phân biệt hay không và nhãn đỉnh có được tính hay không. Những lựa chọn này quyết định phép đẳng cấu nào được chấp nhận, cách lưu trữ dữ liệu và công thức đếm phù hợp.
