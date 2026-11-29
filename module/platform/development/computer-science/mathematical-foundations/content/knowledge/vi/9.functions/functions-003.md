# Hàm một biến, nhiều biến và hàm nhận giá trị có cấu trúc

Một hàm có thể nhận hai số và trả một số, nhận một danh sách và trả một bản tóm tắt, hoặc nhận một người dùng và trả tập tài liệu được phép đọc. Trong mọi trường hợp, yêu cầu cốt lõi vẫn giống nhau: mỗi đầu vào thuộc miền phải xác định đúng một giá trị đầu ra trong tập đích đã nêu.

Bài học thuộc chương **Hàm số**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là dùng tích Descartes và các kiểu dữ liệu có cấu trúc để mô tả hàm một biến, nhiều biến và nhiều thành phần kết quả. Ta sẽ phân biệt số vị trí đầu vào, cấu trúc đầu ra và tính duy nhất của giá trị, đồng thời liên hệ với hợp đồng chương trình.

## 1. Miền và tập đích quyết định kiểu của hàm

Một hàm toàn phần:

\[
f:A\to B
\]

gán cho mỗi \(a\in A\) đúng một giá trị \(f(a)\in B\).

Tập \(A\) hoặc \(B\) không nhất thiết là tập số. Chúng có thể gồm:

- Chuỗi hữu hạn.
- Bộ có thứ tự.
- Bản ghi có các trường được đặt tên.
- Danh sách hoặc tập hợp.
- Những hàm khác.

Do đó, “một đầu vào” không đồng nghĩa “một con số”, và “một giá trị đầu ra” không đồng nghĩa “một thành phần đơn giản”. Một cấu trúc hoàn chỉnh vẫn là một phần tử của tập đích tương ứng.

Ví dụ, \((3,2)\) là một giá trị trong \(\mathbb N\times\mathbb N\), dù có hai thành phần.

## 2. Hàm một biến

Một hàm một biến thường được viết:

\[
f:A\to B,
\qquad y=f(x).
\]

Nó nhận một đối tượng \(x\) từ miền \(A\).

Ví dụ:

\[
s:\mathbb R\to\mathbb R,
\qquad s(x)=x^2,
\]

\[
length:\Sigma^*\to\mathbb N,
\qquad length(w)=|w|.
\]

Hàm đầu nhận một số thực; hàm sau nhận một chuỗi hữu hạn. Một chuỗi có nhiều ký tự nhưng vẫn là một đối tượng đầu vào của hàm `length`.

Tương tự, một hàm nhận một bản ghi người dùng có thể được xem là hàm một biến trên tập các bản ghi, dù bản ghi có tên, tuổi và trạng thái. Cấu trúc bên trong đầu vào không tự quyết định số đối số được khai báo.

## 3. Hàm nhiều biến được mô hình hóa bằng miền tích

Một hàm hai biến có thể viết:

\[
f:A\times B\to C,
\qquad f(a,b).
\]

Đầu vào toán học là cặp có thứ tự \((a,b)\), với hai tọa độ thuộc hai miền tương ứng.

Tổng quát, hàm \(k\) biến có miền:

\[
f:A_1\times\cdots\times A_k\to B.
\]

Giá trị \(f(a_1,\ldots,a_k)\) phụ thuộc vào một bộ đầu vào hợp lệ.

### Ví dụ hai số thực

\[
add:\mathbb R^2\to\mathbb R,
\qquad add(x,y)=x+y.
\]

\[
d:\mathbb R^2\to[0,\infty),
\qquad d(x,y)=x^2+y^2.
\]

Hai hàm đều có hai tọa độ đầu vào và một kết quả là số. Số tọa độ đầu vào không ép kết quả phải có cùng số thành phần.

### 3.1. Nhiều biến có thể thuộc các miền khác nhau

Một hàm nối thêm một ký tự vào cuối chuỗi có kiểu:

\[
append:\Sigma^*\times\Sigma\to\Sigma^*.
\]

Vị trí đầu là chuỗi, vị trí sau là một ký tự. Không nên đổi hai đối số vì vai trò và kiểu của chúng khác nhau.

### 3.2. Miền hợp lệ có thể chỉ là một tập con của tích

Phép chia số thực có thể được mô tả như hàm toàn phần:

\[
div:D\to\mathbb R,
\]

với:

\[
D=\{(a,b)\in\mathbb R^2\mid b\ne0\},
\qquad div(a,b)=a/b.
\]

Không phải mọi cặp số thực đều là đầu vào hợp lệ. Ràng buộc giữa các thành phần cần được giữ trong miền hoặc tiền điều kiện.

## 4. Một cặp đầu vào và hai đối số trong cách gọi

Về mô hình tập hợp, \(f:A\times B\to C\) nhận một phần tử của \(A\times B\), tức một cặp. Theo tọa độ, ta gọi đó là hàm hai biến.

Trong một ngôn ngữ lập trình, hai cách gọi sau có thể có giao diện khác nhau:

```text
f(a, b)
```

```text
f(pair(a, b))
```

Có thể chuyển đổi giữa hai cách đóng gói bằng một hàm bao, nhưng không nên mặc nhiên coi hai chữ ký chương trình là giống nhau.

Điểm cần phân biệt:

- **Mô hình toán học:** miền gồm các bộ đầu vào nào?
- **Giao diện gọi:** chương trình truyền các thành phần bằng bao nhiêu đối số và đóng gói ra sao?

Khi ghi rõ miền tích và ý nghĩa từng vị trí, sự khác biệt cách đóng gói không làm mơ hồ hàm đang mô tả.

## 5. Hàm nhận giá trị là bộ có thứ tự

Một hàm có tập đích là tích:

\[
f:A\to B_1\times\cdots\times B_m
\]

trả một bộ gồm \(m\) thành phần:

\[
f(a)=(f_1(a),\ldots,f_m(a)).
\]

Mỗi \(f_i\) là hàm thành phần từ \(A\) đến \(B_i\).

Ví dụ:

\[
h:\mathbb R^2\to\mathbb R^2,
\qquad h(x,y)=(x+y,x-y).
\]

Đây là hàm hai biến nhận giá trị là một cặp số thực. Với đầu vào \((5,2)\):

\[
h(5,2)=(7,3).
\]

Hàm không có hai giá trị đầu ra độc lập. Nó có một giá trị đầu ra là cặp \((7,3)\).

### 5.1. Hàm chiếu lấy từng thành phần

Với tích \(B_1\times\cdots\times B_m\), đặt:

\[
\pi_i(b_1,\ldots,b_m)=b_i.
\]

Khi đó:

\[
f_i=\pi_i\circ f.
\]

Ta có thể xem hàm trả bộ như việc gom các hàm thành phần, hoặc lấy từng hàm thành phần bằng phép chiếu.

Điều này yêu cầu các thành phần được xác định trên cùng miền đầu vào cần dùng. Nếu một thành phần chưa có giá trị tại một đầu vào, chưa thể tự tạo bộ đầy đủ ở đầu vào ấy nếu không có cách biểu diễn bổ sung.

## 6. Ví dụ: thương và số dư là một cặp kết quả

Cho:

\[
D=\{(a,b)\in\mathbb N^2\mid b>0\},
\]

với \(\mathbb N=\{0,1,2,\ldots\}\). Định nghĩa:

\[
divmod:D\to\mathbb N\times\mathbb N,
\]

\[
divmod(a,b)=(q,r),
\]

trong đó:

\[
a=bq+r,
\qquad0\le r<b.
\]

Theo tính chất chia có dư, cặp \((q,r)\) là duy nhất.

Ví dụ:

\[
divmod(17,5)=(3,2),
\]

vì \(17=5\cdot3+2\) và \(0\le2<5\).

Hợp đồng có thể viết:

```text
Đầu vào: a, b nguyên; a >= 0; b > 0.
Đầu ra: một cặp (q, r) nguyên không âm.
Bảo đảm: a = b*q + r và 0 <= r < b.
```

Nếu chỉ yêu cầu \(a=bq+r\) mà bỏ cận của \(r\), nhiều cặp có thể thỏa. Chẳng hạn, ngoài \((3,2)\), cặp \((2,7)\) cũng cho \(17=5\cdot2+7\). Điều kiện số dư giúp chọn đúng một cặp theo đặc tả.

Đây là ví dụ cho thấy đầu ra có cấu trúc vẫn phải đáp ứng tính tồn tại và duy nhất của hàm.

## 7. Bản ghi có tên trường

Một bộ có thứ tự xác định thành phần bằng vị trí. Một bản ghi xác định thành phần bằng tên trường.

Ví dụ, với một danh sách số thực không rỗng \(v\), có thể trả:

```text
{
    count: số phần tử,
    minimum: phần tử nhỏ nhất,
    maximum: phần tử lớn nhất,
    mean: trung bình cộng
}
```

Về toán học, sau khi cố định các tên trường và kiểu của chúng, có thể mô hình hóa tập bản ghi bằng một tích tương ứng. Tên trường giúp giữ rõ ý nghĩa từng tọa độ.

Đặt \(D\) là tập các danh sách số thực hữu hạn không rỗng. Khi đó:

\[
summary:D\to
\mathbb N_{>0}\times\mathbb R\times\mathbb R\times\mathbb R.
\]

Với \(v=[2,4,9]\), kết quả là bản ghi tương ứng với:

\[
(3,2,9,5).
\]

Mỗi thành phần có định nghĩa duy nhất, nên toàn bộ bản ghi được xác định duy nhất.

### 7.1. Tại sao phải có điều kiện không rỗng?

Giá trị nhỏ nhất, lớn nhất và trung bình cộng theo các định nghĩa thông thường không được xác định cho danh sách rỗng. Nếu muốn nhận mọi danh sách, cần đổi kiểu hoặc đặc tả đầu ra, chẳng hạn biểu diễn các trường có thể không có giá trị.

Không thể chỉ thêm một cấu trúc bao bên ngoài rồi bỏ qua điều kiện xác định của từng trường.

## 8. Hàm nhận giá trị là tập hợp

Cho quan hệ quyền đọc:

\[
R\subseteq Users\times Documents.
\]

Có thể định nghĩa hàm:

\[
readable:Users\to\mathcal P(Documents),
\]

\[
readable(u)=\{d\in Documents\mid(u,d)\in R\}.
\]

Ký hiệu \(\mathcal P(Documents)\) là tập mọi tập con của \(Documents\).

Mỗi người dùng có đúng một **tập** tài liệu phù hợp. Tập đó có thể không có phần tử, có một phần tử hoặc có nhiều phần tử.

Ví dụ:

\[
readable(\text{An})=\{d_1,d_2\},
\qquad
readable(\text{Chi})=\varnothing.
\]

Hàm vẫn toàn phần trên tập người dùng nếu tập kết quả được xác định cho mọi người. Giá trị tập rỗng là một đầu ra hợp lệ trong tập đích lũy thừa.

### 8.1. Nhiều phần tử trong tập kết quả không phá tính duy nhất

Quan hệ \(R\) có thể liên hệ An với hai tài liệu. Nếu cố coi \(R\) là hàm từ người dùng đến **một tài liệu**, nó không đáp ứng tính duy nhất.

Nhưng `readable` có tập đích là **các tập tài liệu**. Đầu ra của An là một đối tượng duy nhất: tập \(\{d_1,d_2\}\).

Hai mô hình có tập đích khác nhau và trả lời hai câu hỏi khác nhau.

## 9. Tập nghiệm là một giá trị có cấu trúc

Định nghĩa:

\[
Roots:\mathbb R\to\mathcal P(\mathbb R),
\]

\[
Roots(t)=\{x\in\mathbb R\mid x^2=t\}.
\]

Khi ấy:

\[
Roots(4)=\{-2,2\},
\]

\[
Roots(0)=\{0\},
\]

\[
Roots(-1)=\varnothing.
\]

Mỗi đầu vào có đúng một tập nghiệm, nên `Roots` là một hàm toàn phần vào tập các tập con của \(\mathbb R\).

Điều này không có nghĩa phương trình \(x^2=4\) có một nghiệm duy nhất. Nó có hai nghiệm, nhưng **tập gồm tất cả nghiệm** là duy nhất.

Nếu muốn chọn một nghiệm làm kết quả số thực, cần một quy tắc khác, chẳng hạn chọn căn không âm và giới hạn miền đầu vào phù hợp.

## 10. Danh sách và bộ độ dài cố định là các kiểu khác nhau

Một bộ cố định \(m\) thành phần lấy giá trị trong:

\[
B^m=B\times\cdots\times B.
\]

Một danh sách hữu hạn có thể có độ dài thay đổi. Tập các danh sách hữu hạn trên \(B\) có thể mô tả:

\[
B^*=\bigcup_{n\ge0}B^n,
\]

với quy ước \(B^0\) chứa đúng bộ rỗng. Mỗi dãy được hiểu có kèm số vị trí của nó.

Một hàm lọc danh sách có thể có kiểu:

\[
filter:B^*\to B^*.
\]

Độ dài đầu ra tùy đầu vào, nhưng vẫn là một danh sách duy nhất theo quy tắc lọc.

Tập hợp và danh sách cũng khác nhau:

- Danh sách giữ thứ tự và số lần xuất hiện.
- Tập hợp chỉ giữ tư cách thành viên.

Đầu ra `[a, a, b]` không chứa cùng lượng thông tin như tập \(\{a,b\}\). Kiểu kết quả phải phản ánh điều bài toán cần giữ.

## 11. Kết quả theo nhiều nhánh khác với một bộ chứa đủ mọi trường

Một kiểu tích \(B\times C\) nghĩa là kết quả có **cả** thành phần thuộc \(B\) và thành phần thuộc \(C\).

Một kiểu có lựa chọn có thể viết:

\[
Result(B,E)
=\{Success(b)\mid b\in B\}
\cup\{Error(e)\mid e\in E\}.
\]

Đầu ra là một trong hai dạng được gắn nhãn:

- Kết quả thành công chứa \(b\).
- Kết quả lỗi chứa \(e\).

Đây không phải cặp \((b,e)\) chứa đồng thời cả hai.

Tương tự:

\[
Option(B)=\{None\}\cup\{Some(b)\mid b\in B\}
\]

biểu diễn kết quả có thể không có giá trị thuộc \(B\).

Ví dụ, hàm tìm kiếm có thể trả `Some(index)` hoặc `None`. Nó trả đúng một giá trị trong kiểu lựa chọn, không phải nhiều giá trị không xác định. Nếu dùng kiểu này để mô tả hàm toàn phần của chương trình, còn cần chương trình kết thúc với mọi đầu vào thuộc miền.

## 12. Hàm cũng có thể là một giá trị đầu ra

Tập các hàm từ \(B\) đến \(C\) được ký hiệu ở đây là \(C^B\). Một hàm:

\[
F:A\to C^B
\]

nhận \(a\in A\) và trả một hàm \(B\to C\).

Ví dụ:

\[
F:\mathbb R\to(\mathbb R\to\mathbb R),
\]

\[
F(a)(x)=a+x.
\]

Với \(a=3\), kết quả \(F(3)\) là hàm cộng \(3\):

\[
F(3)(4)=7.
\]

Giá trị \(F(3)\) chưa phải một số thực. Nó là một hàm, có thể được áp dụng tiếp cho một số thực.

### 12.1. Liên hệ với hàm hai biến

Từ:

\[
f:A\times B\to C,
\]

có thể định nghĩa:

\[
F:A\to C^B,
\qquad
F(a)(b)=f(a,b).
\]

Ngược lại, từ \(F\) có thể lấy lại \(f(a,b)=F(a)(b)\). Cách chuyển từ nhận một cặp sang trả một hàm được gọi là *currying*.

Hai cách mô tả chứa cùng thông tin trong mô hình các hàm toàn phần, nhưng có kiểu trung gian khác nhau. Với \(f\), cần cặp \((a,b)\) để nhận kết quả thuộc \(C\); với \(F\), sau bước đầu ta nhận một hàm \(B\to C\).

### 12.2. Cố định một đối số

Với \(a_0\) cố định, đặt:

\[
f_{a_0}:B\to C,
\qquad f_{a_0}(b)=f(a_0,b).
\]

Đây là một hàm một biến được tạo từ hàm hai biến bằng cách giữ một tọa độ không đổi. Nó không có nghĩa hàm ban đầu chỉ có một biến.

## 13. Cấu trúc đầu vào và đầu ra trong đồ thị của hàm

Nếu:

\[
f:A\times B\to C\times D,
\]

đồ thị của hàm là tập con:

\[
G_f\subseteq(A\times B)\times(C\times D).
\]

Một phần tử đồ thị có dạng:

\[
((a,b),(c,d)).
\]

Có thể chuyển cách biểu diễn thành bộ bốn \((a,b,c,d)\) nếu đã thống nhất vai trò. Nhưng không được coi bốn vị trí là bốn đầu vào độc lập. Hai vị trí đầu xác định đầu vào, hai vị trí sau tạo một giá trị kết quả.

Điều kiện hàm vẫn là:

> Với mỗi cặp đầu vào hợp lệ \((a,b)\), tồn tại đúng một cặp đầu ra \((c,d)\).

Một tập bộ bốn bất kỳ chưa chắc đáp ứng điều kiện này. Kiểu và hướng diễn giải giúp xác định thuộc tính nào cần chứng minh.

## 14. Cách viết hợp đồng cho hàm có cấu trúc

Một hợp đồng hữu ích thường nêu:

1. Miền của từng thành phần đầu vào.
2. Các ràng buộc kết hợp giữa chúng.
3. Kiểu của toàn bộ giá trị đầu ra.
4. Ý nghĩa từng thành phần hoặc từng nhánh kết quả.
5. Quan hệ giữa đầu vào và đầu ra.

Ví dụ cho hàm tóm tắt danh sách:

```text
Đầu vào:
    Một danh sách số thực hữu hạn, không rỗng.

Đầu ra:
    Một bản ghi với count, minimum, maximum, mean.

Bảo đảm:
    count bằng độ dài đầu vào.
    minimum và maximum là các giá trị cực trị của đầu vào.
    mean bằng tổng chia cho count.
```

Tính duy nhất đến từ việc các trường đều được định nghĩa duy nhất. Điều kiện không rỗng bảo đảm các trường cực trị và trung bình có nghĩa.

Số lượng đối số hoặc thành phần kết quả không tự cho biết độ phức tạp thuật toán. Một giá trị kết quả là danh sách dài vẫn có thể cần nhiều bước để tạo. Khi phân tích tăng trưởng, cần nêu kích thước dữ liệu và mô hình chi phí riêng.

## 15. Những nhầm lẫn thường gặp

### 15.1. Cho rằng hàm nhiều biến có nhiều kết quả không duy nhất

Nhiều tọa độ đầu vào không thay đổi yêu cầu một giá trị đầu ra cho mỗi bộ đầu vào.

### 15.2. Coi một bộ kết quả là nhiều giá trị cạnh tranh

\((q,r)\) là một phần tử của tập đích tích. Nó khác việc một đầu vào được gán hai đầu ra riêng rẽ mà chưa có quy tắc chọn.

### 15.3. Nhầm tập nghiệm duy nhất với nghiệm duy nhất

Tập \(\{-2,2\}\) là một tập nghiệm duy nhất, nhưng chứa hai nghiệm. Hàm trả tập và hàm chọn một số có tập đích khác nhau.

### 15.4. Bỏ điều kiện miền của một trường

Trả bản ghi có nhiều trường không làm các phép tính như trung bình hoặc giá trị nhỏ nhất tự xác định trên dữ liệu rỗng.

### 15.5. Nhầm kiểu tích và kiểu lựa chọn

Một bộ chứa đủ các thành phần; một kết quả có nhãn chọn một nhánh. Cần mô hình đúng sự xuất hiện đồng thời hay thay thế của thông tin.

### 15.6. Coi số đối số trong mã là định nghĩa duy nhất của số biến toán học

Đóng gói một cặp trong một tham số là lựa chọn giao diện. Miền tích và ý nghĩa các tọa độ mới thể hiện đầy đủ mô hình.

## 16. Bài tập có lời giải

### Bài 1: Xác định kiểu

Hàm \(f(x,y)=(x+y,x-y)\) trên số thực có miền và tập đích tự nhiên nào?

**Lời giải:** \(f:\mathbb R^2\to\mathbb R^2\). Nó có hai tọa độ đầu vào và trả một cặp số thực.

### Bài 2: Một chuỗi có phải nhiều đối số không?

Hàm `length` nhận chuỗi `"Java"`. Vì chuỗi có bốn ký tự, có phải đây là hàm bốn biến không?

**Lời giải:** không. Miền là tập chuỗi, mỗi chuỗi là một đối tượng đầu vào. Hàm một biến có thể nhận đối tượng có cấu trúc bên trong.

### Bài 3: Thương và số dư

Tính \(divmod(23,4)\) theo điều kiện \(23=4q+r\), \(0\le r<4\).

**Lời giải:** \((q,r)=(5,3)\). Cặp \((4,7)\) cũng thỏa phương trình nhưng không thỏa cận số dư, nên không là kết quả theo đặc tả.

### Bài 4: Tập kết quả rỗng

Một hàm \(F:A\to\mathcal P(B)\) nhận đầu vào \(a\) và trả \(\varnothing\). Có phải \(F\) không có giá trị tại \(a\) không?

**Lời giải:** không. Giá trị tại \(a\) là tập rỗng, một phần tử hợp lệ của \(\mathcal P(B)\). Điều đó khác với hàm chưa xác định tại \(a\).

### Bài 5: Số nghiệm và tập nghiệm

Với \(Roots(t)=\{x\in\mathbb R:x^2=t\}\), xác định \(Roots(9)\), \(Roots(0)\), \(Roots(-4)\).

**Lời giải:** lần lượt là \(\{-3,3\}\), \(\{0\}\), \(\varnothing\). Mỗi đầu vào có một tập nghiệm duy nhất.

### Bài 6: Lấy hàm thành phần

Nếu \(h(x)=(x,x^2)\), hàm lấy thành phần thứ hai là gì?

**Lời giải:** \(h_2=\pi_2\circ h\), nên \(h_2(x)=x^2\). Hàm chiếu lấy đúng vị trí trong bộ kết quả.

### Bài 7: Hàm trả hàm

Cho \(F(a)(b)=a+b\). \(F(2)\) là số hay hàm? \(F(2)(5)\) bằng bao nhiêu?

**Lời giải:** \(F(2)\) là hàm \(b\mapsto2+b\). Áp dụng tiếp cho \(5\) cho giá trị \(7\).

### Bài 8: Tìm điều kiện miền còn thiếu

Một hàm trả bản ghi gồm số phần tử, nhỏ nhất, lớn nhất và trung bình của danh sách số thực. Nếu giữ các định nghĩa thông thường cho mọi trường, cần điều kiện đầu vào nào?

**Lời giải:** danh sách hữu hạn phải không rỗng. Nếu muốn nhận danh sách rỗng, cần đổi đặc tả hoặc kiểu của những trường chưa có giá trị trong trường hợp đó.

## 17. Điều cần giữ khi mô hình hóa hàm

Số biến mô tả các tọa độ đầu vào; cấu trúc tập đích mô tả loại giá trị đầu ra. Một hàm có thể trả bộ, bản ghi, tập, danh sách hoặc một hàm khác mà vẫn gán đúng một giá trị cho mỗi đầu vào hợp lệ.

Hãy ghi rõ miền, ràng buộc giữa các thành phần và kiểu của toàn bộ kết quả. Khi những phần này được phân biệt, ta có thể nối mô hình toán học với chữ ký chương trình mà không nhầm nhiều thành phần dữ liệu với nhiều kết quả không duy nhất.