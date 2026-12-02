# Hàm số, miền xác định, đối miền và tập ảnh

Một hàm gán cho mỗi đầu vào thuộc một miền đã xác định đúng một đầu ra thuộc một đối miền đã chỉ rõ. Điều kiện “mỗi” bảo đảm không bỏ sót đầu vào; điều kiện “đúng một” bảo đảm kết quả được xác định duy nhất.

Đối miền là nơi đầu ra được phép nằm, còn tập ảnh là những giá trị thực sự được hàm đạt tới. Chẳng hạn, hàm bình phương trên số thực có thể được khai báo nhận giá trị trong \(\mathbb R\), nhưng không bao giờ trả một số âm.

Bài mở đầu chương **Hàm số** làm rõ ba tập này và cách chúng tham gia vào một định nghĩa hàm. Đây là nền tảng để mô tả phép biến đổi dữ liệu, kiểm tra hợp đồng đầu vào–đầu ra và lập luận về chương trình trong khoa học máy tính.

## 1. Định nghĩa hàm

Cho hai tập \(A,B\). Một hàm từ \(A\) đến \(B\), ký hiệu:

\[
f:A\rightarrow B,
\]

gán cho mỗi \(a\in A\) đúng một giá trị \(f(a)\in B\).

Có thể mô tả hàm qua một quan hệ \(F\subseteq A\times B\) thỏa:

\[
\forall a\in A,\exists!b\in B,\ (a,b)\in F.
\]

Ký hiệu \(\exists!\) có nghĩa tồn tại đúng một. Nó gồm hai nghĩa vụ:

- **Tồn tại:** với mọi \(a\in A\), có ít nhất một \(b\in B\) được gán.
- **Duy nhất:** nếu \((a,b_1)\in F\) và \((a,b_2)\in F\), thì \(b_1=b_2\).

Không bắt buộc hai đầu vào khác nhau có đầu ra khác nhau. Cũng không bắt buộc mọi phần tử của \(B\) đều được sử dụng.

## 2. Ba tập phải phân biệt

Với \(f:A\rightarrow B\):

| Thành phần | Ký hiệu | Ý nghĩa |
|---|---|---|
| Miền xác định | \(A\) | Tất cả đầu vào mà hàm được khai báo xử lý |
| Đối miền | \(B\) | Tập chứa các giá trị đầu ra được phép |
| Tập ảnh | \(f(A)\) hoặc \(\operatorname{Im}f\) | Những đầu ra thực sự nhận được từ các đầu vào trong \(A\) |

Định nghĩa tập ảnh:

\[
\boxed{f(A)=\{f(a):a\in A\}.}
\]

Tương đương:

\[
f(A)=\{b\in B:\exists a\in A,\ f(a)=b\}.
\]

Luôn có:

\[
\boxed{f(A)\subseteq B.}
\]

Bao hàm có thể nghiêm ngặt. Định nghĩa hàm chỉ đòi mỗi đầu ra nằm trong \(B\), chưa đòi mọi \(b\in B\) có một đầu vào tạo ra nó.

Một số tài liệu dùng “tập giá trị” hoặc từ *range* với quy ước khác nhau. Trong bài này, “tập ảnh” luôn chỉ đúng những giá trị thực sự đạt được, còn “đối miền” là tập ghi ở phía phải mũi tên.

## 3. Ví dụ hữu hạn

Cho:

\[
A=\{a,b,c\},
\qquad B=\{1,2,3,4\},
\]

và quy tắc:

\[
f(a)=1,\qquad f(b)=2,\qquad f(c)=2.
\]

Bảng giá trị:

| Đầu vào | Đầu ra |
|---|---|
| a | 1 |
| b | 2 |
| c | 2 |

Đây là một hàm vì mỗi phần tử của \(A\) có đúng một đầu ra thuộc \(B\).

Ta có:

\[
\operatorname{Dom}(f)=A,
\qquad \operatorname{Im}f=\{1,2\}.
\]

Các giá trị 3 và 4 thuộc đối miền nhưng không thuộc tập ảnh. Giá trị 2 được tạo bởi hai đầu vào nhưng chỉ là một phần tử trong tập ảnh.

```mermaid
flowchart LR
    subgraph Domain[Miền xác định A]
        a[a]
        b[b]
        c[c]
    end
    subgraph Codomain[Đối miền B]
        y1[1]
        y2[2]
        y3[3]
        y4[4]
    end
    a --> y1
    b --> y2
    c --> y2
```

Điều kiện hàm thể hiện ở việc mỗi đỉnh phía đầu vào có đúng một mũi tên đi ra. Phía đầu ra có thể nhận nhiều mũi tên hoặc không nhận mũi tên nào.

## 4. Khi một quan hệ không tạo thành hàm đã khai báo

Vẫn dùng \(A=\{a,b,c\}\), \(B=\{1,2,3,4\}\).

### 4.1. Một đầu vào có hai đầu ra khác nhau

Quan hệ:

\[
\{(a,1),(a,2),(b,2),(c,2)\}
\]

không xác định hàm từ \(A\) đến \(B\), vì \(a\) nhận cả 1 và 2, vi phạm tính duy nhất.

### 4.2. Một đầu vào chưa có đầu ra

Quan hệ:

\[
\{(a,1),(b,2)\}
\]

chưa là hàm trên toàn bộ \(A\), vì thiếu giá trị ở \(c\). Nó có thể là một hàm với miền xác định \(\{a,b\}\).

### 4.3. Giá trị ngoài đối miền

Một quy tắc gán \(f(c)=5\) không phù hợp với khai báo đối miền \(B=\{1,2,3,4\}\). Cần thay quy tắc hoặc chọn đối miền có chứa toàn bộ các đầu ra thực tế.

Như vậy, kiểm tra một hàm không chỉ là kiểm tra “có công thức”. Phải xét cả miền đầu vào, miền đầu ra và hai nghĩa vụ tồn tại–duy nhất.

## 5. Công thức không tự xác định đầy đủ hàm

Cùng công thức \(x\mapsto x^2\) có thể đi kèm những khai báo khác nhau:

\[
f:\mathbb R\rightarrow\mathbb R,
\qquad f(x)=x^2,
\]

\[
g:\mathbb R\rightarrow[0,+\infty),
\qquad g(x)=x^2,
\]

\[
h:[-2,1]\rightarrow\mathbb R,
\qquad h(x)=x^2.
\]

Hai khai báo đầu gán cùng giá trị cho cùng đầu vào thực nhưng có đối miền khác nhau. Khai báo thứ ba thay cả miền xác định, nên tập ảnh cũng có thể thay đổi.

Khi xem hàm kèm miền và đối miền như trong bài này, các thông tin đó là một phần của khai báo cần giữ khi so sánh hoặc sử dụng hàm.

Tập ảnh của các hàm trên là:

\[
f(\mathbb R)=g(\mathbb R)=[0,+\infty),
\]

\[
h([-2,1])=[0,4].
\]

Đối miền không nhất thiết là tập nhỏ nhất chứa đầu ra. Tập ảnh là tập nhỏ nhất chứa mọi giá trị mà quy tắc gán đạt được trên miền đã chọn.

## 6. Tìm tập ảnh cần hai chiều

Để chứng minh \(f(A)=Y\), cần:

1. Mọi đầu ra của hàm đều thuộc \(Y\): \(f(A)\subseteq Y\).
2. Mọi giá trị trong \(Y\) thực sự có một đầu vào tạo ra: \(Y\subseteq f(A)\).

Chỉ chứng minh đầu ra không âm chưa đủ kết luận tập ảnh là toàn bộ các số không âm.

### Ví dụ: Bình phương trên số thực

Với \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\):

- Với mọi \(x\in\mathbb R\), \(x^2\ge0\), nên \(f(\mathbb R)\subseteq[0,+\infty)\).
- Với mọi \(y\ge0\), chọn \(x=\sqrt y\in\mathbb R\). Khi đó \(f(x)=y\), nên \([0,+\infty)\subseteq f(\mathbb R)\).

Vậy tập ảnh đúng bằng \([0,+\infty)\).

### Đổi sang miền số nguyên

Với \(p:\mathbb Z\rightarrow\mathbb N\), \(p(n)=n^2\), quy ước \(\mathbb N=\{0,1,2,\ldots\}\), tập ảnh là:

\[
p(\mathbb Z)=\{0,1,4,9,16,\ldots\}.
\]

Nó không bằng toàn bộ \(\mathbb N\), vì 2 không là bình phương của số nguyên. Phép chọn \(n=\sqrt2\) không hợp lệ trong miền \(\mathbb Z\).

Điều kiện “nhân chứng đầu vào thuộc đúng miền” quyết định chiều thứ hai có hoàn thành hay không.

## 7. Ví dụ tập ảnh khi miền bị giới hạn

Xét:

\[
h:[-2,1]\rightarrow\mathbb R,
\qquad h(x)=x^2.
\]

Ta chứng minh:

\[
h([-2,1])=[0,4].
\]

**Chiều thứ nhất.** Nếu \(-2\le x\le1\), thì \(|x|\le2\), nên \(0\le x^2\le4\). Do đó mọi đầu ra thuộc \([0,4]\).

**Chiều thứ hai.** Lấy \(y\in[0,4]\). Chọn:

\[
x=-\sqrt y.
\]

Khi đó \(x\in[-2,0]\subseteq[-2,1]\) và \(x^2=y\). Vậy mọi \(y\in[0,4]\) đều đạt được.

Hai chiều cho đẳng thức tập ảnh. \(\square\)

Nếu chỉ chọn \(x=\sqrt y\), với \(y>1\) đầu vào đó vượt cận 1 của miền. Kết luận về tập ảnh vẫn đúng, nhưng cách dựng nhân chứng cần dùng nhánh âm hoặc một cách chọn khác hợp lệ.

## 8. Miền tự nhiên của một biểu thức và miền được khai báo

Khi chỉ đưa một biểu thức, ta thường tìm miền lớn nhất trong một hệ số đã chọn để biểu thức có nghĩa. Có thể gọi đó là miền xác định tự nhiên của biểu thức.

Trên số thực:

| Biểu thức | Miền tự nhiên |
|---|---|
| \(1/x\) | \(\mathbb R\setminus\{0\}\) |
| \(\sqrt{x-2}\) | \([2,+\infty)\) |
| \(1/\sqrt{x-1}\) | \((1,+\infty)\) |

Ở dòng cuối, cần \(x-1\ge0\) để căn bậc hai có nghĩa và cần mẫu khác 0. Kết hợp hai điều kiện cho \(x>1\).

Một hàm được khai báo có thể dùng miền nhỏ hơn miền tự nhiên. Chẳng hạn, \(1/x\) có thể được xét riêng trên \([1,+\infty)\). Khi đó chỉ các đầu vào trong đoạn này thuộc hợp đồng của hàm, dù biểu thức còn có nghĩa ở nhiều giá trị khác.

Miền tự nhiên cũng phụ thuộc hệ số đang dùng. Biểu thức căn bậc hai được xét trên số thực không có cùng phạm vi với một cách định nghĩa trên số phức.

## 9. Tập ảnh của một tập con

Nếu \(D\subseteq A\), định nghĩa:

\[
f(D)=\{f(x):x\in D\}.
\]

Đây là ảnh của tập con \(D\) qua \(f\). Tập ảnh của toàn bộ hàm là trường hợp \(D=A\).

Với hàm bình phương trên \(\mathbb R\):

\[
f(\{-2,1,2\})=\{1,4\}.
\]

Có ba đầu vào được chọn nhưng chỉ hai giá trị khác nhau. Do đó số phần tử ảnh có thể nhỏ hơn số phần tử tập đầu vào.

Nếu \(D=\varnothing\), không có giá trị đầu vào nào để sinh đầu ra, nên:

\[
f(\varnothing)=\varnothing.
\]

Cần phân biệt một giá trị \(f(x)\) với tập các giá trị \(f(D)\). Trong bài, cách dùng ký hiệu được xác định bởi việc đối số đang là một phần tử của miền hay một tập con của miền.

## 10. Hàm không nhất thiết được cho bằng một công thức số học

Một hàm có thể được mô tả bằng:

- Bảng giá trị trên một miền hữu hạn.
- Sơ đồ mũi tên.
- Một công thức.
- Quy tắc từng phần.
- Một mô tả toán học bảo đảm đầu ra tồn tại và duy nhất.

Ví dụ, hàm độ dài nhận một chuỗi và trả một số tự nhiên:

\[
length:Strings\rightarrow\mathbb N.
\]

Hàm này không cần đầu vào hoặc đầu ra đều là số thực. Khái niệm hàm cũng không yêu cầu một công thức đóng ngắn gọn. Việc định nghĩa quy tắc gán và việc tìm một cách tính hiệu quả là những câu hỏi riêng.

### Đồ thị của hàm

Tập:

\[
\Gamma_f=\{(a,f(a)):a\in A\}
\]

được gọi là đồ thị của hàm theo nghĩa tập các cặp đầu vào–đầu ra.

Với hàm số thực một biến, có thể vẽ các điểm \((x,f(x))\) trong mặt phẳng. Tính duy nhất thể hiện ở việc mỗi hoành độ thuộc miền có đúng một điểm của đồ thị. Một đường thẳng đứng không được gặp hai điểm có tung độ khác nhau tại cùng đầu vào.

Tuy nhiên, không phải hàm nào cũng cần được biểu diễn bằng đường cong trên mặt phẳng.

## 11. Hàm từng phần và điều kiện bao phủ

Xét hàm giá trị tuyệt đối:

\[
f:\mathbb R\rightarrow\mathbb R,
\qquad
f(x)=
\begin{cases}
x & \text{nếu }x\ge0,\\
-x & \text{nếu }x<0.
\end{cases}
\]

Hai điều kiện bao phủ mọi số thực và rời nhau. Mỗi nhánh tạo một số thực duy nhất, nên định nghĩa hợp lệ.

Nếu thay điều kiện bằng \(x>0\) và \(x<0\), giá trị tại 0 bị bỏ sót. Quy tắc đó chưa định nghĩa hàm trên toàn \(\mathbb R\), trừ khi bổ sung trường hợp 0 hoặc đổi miền thành \(\mathbb R\setminus\{0\}\).

Nếu các điều kiện chồng nhau, các công thức phải thống nhất ở phần chồng. Chẳng hạn:

\[
f(x)=
\begin{cases}
1 & \text{nếu }x\ge0,\\
0 & \text{nếu }x\le0
\end{cases}
\]

không cho một giá trị duy nhất tại 0 theo cách định nghĩa toán học này.

Một cấu trúc `if/else if` trong chương trình có quy tắc ưu tiên nhánh theo thứ tự thực thi. Nếu muốn dùng thứ tự đó để định nghĩa hàm toán học, cần viết rõ điều kiện thực sự của từng nhánh sau khi đã loại các nhánh trước.

## 12. Một đầu ra có thể là một cấu trúc nhiều thành phần

“Đúng một đầu ra” không buộc đầu ra là một số đơn lẻ. Đầu ra có thể là một cặp, một bản ghi hoặc một tập hợp.

Ví dụ:

\[
f:\mathbb Z\times\mathbb Z\rightarrow\mathbb Z\times\mathbb Z,
\]

\[
f(a,b)=(a+b,ab).
\]

Mỗi đầu vào là một cặp \((a,b)\), và mỗi đầu ra cũng là một cặp duy nhất. Việc đầu ra có hai trường không vi phạm định nghĩa hàm.

Tương tự, một người dùng có thể được gán một tập quyền:

\[
permissions:U\rightarrow\mathcal P(P),
\]

trong đó \(\mathcal P(P)\) là tập các tập con của miền quyền \(P\). Một người có nhiều quyền nhưng vẫn có đúng một tập quyền hiện tại theo mô hình đã chọn.

Cần phân biệt “nhiều giá trị đầu ra cạnh tranh cho cùng một đầu vào” với “một đầu ra có cấu trúc chứa nhiều thành phần”.

## 13. Các trường hợp đặc biệt và miền rỗng

### Hàm đồng nhất

Với tập \(A\), hàm:

\[
id_A:A\rightarrow A,
\qquad id_A(a)=a
\]

có tập ảnh bằng \(A\).

### Hàm hằng

Nếu \(b_0\in B\), có thể định nghĩa \(f:A\rightarrow B\) bằng \(f(a)=b_0\) với mọi \(a\in A\).

Nếu \(A\ne\varnothing\), tập ảnh là \(\{b_0\}\). Nếu \(A=\varnothing\), tập ảnh vẫn là rỗng vì không có đầu vào.

### Hàm có miền rỗng

Từ \(\varnothing\) đến bất kỳ tập \(B\), có đúng một hàm: hàm có đồ thị rỗng. Điều kiện mỗi đầu vào có đúng một đầu ra không bị vi phạm vì không có đầu vào nào.

Tập ảnh của nó là \(\varnothing\). Đặc biệt, có một hàm \(\varnothing\rightarrow\varnothing\).

### Đối miền rỗng với miền không rỗng

Nếu \(A\ne\varnothing\) và \(B=\varnothing\), không tồn tại hàm \(A\rightarrow B\), vì một đầu vào của \(A\) không thể được gán một phần tử của đối miền rỗng.

## 14. Hàm toán học và hàm trong chương trình

Một hàm toán học toàn phần trên \(A\) phải có đầu ra xác định cho mọi phần tử của \(A\). Một đoạn chương trình nhận tham số có thể cần thêm các điều kiện để có cùng ý nghĩa đó.

Ví dụ, thủ tục lấy phần tử đầu của một danh sách cần được xét trên miền danh sách không rỗng, hoặc phải có một kết quả quy định riêng cho trường hợp rỗng.

Nếu một thủ tục có thể không kết thúc hoặc không có kết quả trên một số đầu vào, có thể mô hình hóa nó như một hàm bộ phận, hoặc thu hẹp miền, tùy mục tiêu. Muốn xem nó là hàm toàn phần trên một miền, cần bảo đảm kết thúc và đầu ra thuộc đối miền cho mọi đầu vào của miền ấy.

Nếu kết quả phụ thuộc trạng thái ẩn, thời gian hoặc nguồn ngẫu nhiên, chỉ ghi các tham số hiển thị có thể chưa xác định một giá trị duy nhất. Một mô hình phù hợp có thể đưa trạng thái hoặc thông tin nguồn chọn vào đầu vào và đưa trạng thái mới vào đầu ra.

Kiểu dữ liệu của chương trình cũng có giới hạn biểu diễn riêng. Một phép toán trên kiểu nguyên hữu hạn cần được mô hình hóa theo đúng hành vi thực thi nếu muốn so sánh với một hàm trên \(\mathbb Z\). Ký hiệu toán học không tự thay đổi quy tắc số học của ngôn ngữ.

## 15. Những lỗi thường gặp

### Gọi đối miền là toàn bộ đầu ra thực tế

Đối miền là tập được khai báo. Tập ảnh mới là các giá trị thực sự đạt được. Có thể có nhiều phần tử đối miền không nằm trong ảnh.

### Nghĩ rằng hai đầu vào khác nhau phải có kết quả khác nhau

Đó là một điều kiện thêm về tính đơn ánh, không phải định nghĩa chung của hàm. Ví dụ, \((-2)^2=2^2\) vẫn hoàn toàn phù hợp với một hàm bình phương.

### Quên một đầu vào của miền

Một bảng thiếu dòng cho một phần tử hoặc một định nghĩa từng phần bỏ sót biên chưa cung cấp hàm toàn phần trên miền đã khai báo.

### Cho đầu ra vượt đối miền

Một quy tắc gán đúng một kết quả vẫn không phù hợp với \(f:A\rightarrow B\) nếu kết quả nằm ngoài \(B\).

### Chỉ tìm cận của ảnh rồi kết luận đã biết ảnh

Từ \(f(x)\ge0\) mới có ảnh nằm trong tập không âm. Cần chứng minh mọi giá trị được tuyên bố thuộc ảnh đều có nhân chứng đầu vào hợp lệ.

### Đổi miền nhưng giữ nguyên kết luận về tập ảnh

Bình phương trên \(\mathbb R\), \(\mathbb Z\) và \([-2,1]\) cho các tập ảnh khác nhau. Miền là một phần của dữ kiện, không phải chi tiết có thể bỏ qua.

## 16. Bài tập có lời giải

### Bài 1: Đối miền và ảnh

Cho \(f:\{a,b,c\}\rightarrow\{0,1,2,3\}\), với \(f(a)=0,f(b)=1,f(c)=1\). Tìm tập ảnh.

**Lời giải:** \(f(A)=\{0,1\}\). Đối miền có bốn phần tử nhưng chỉ hai phần tử thực sự đạt được. Hai đầu vào \(b,c\) cùng cho 1 không làm mất tính hàm.

### Bài 2: Căn bậc hai

Quy tắc \(f(x)=\sqrt x\) có định nghĩa một hàm \(\mathbb R\rightarrow\mathbb R\) theo căn thực không?

**Lời giải:** Không, vì không có căn thực cho các đầu vào âm. Có thể chọn miền \([0,+\infty)\). Khi dùng ký hiệu \(\sqrt x\), đầu ra là căn không âm duy nhất; nó không có nghĩa đồng thời trả cả hai nghiệm của phương trình \(y^2=x\).

### Bài 3: Tập ảnh trên đoạn

Tìm tập ảnh của \(g:[-1,2]\rightarrow\mathbb R\), \(g(x)=x^2\).

**Lời giải:** Ảnh là \([0,4]\). Mọi bình phương trong đoạn nằm giữa 0 và 4. Với \(y\in[0,4]\), chọn \(x=\sqrt y\in[0,2]\subseteq[-1,2]\), nên mọi giá trị trong khoảng đó đạt được.

### Bài 4: Thiếu tính duy nhất

Một quan hệ trên đầu vào \(\{a,b\}\) gồm \((a,1),(a,2),(b,3)\). Nó có là hàm với các đầu ra số nguyên không?

**Lời giải:** Không. Đầu vào \(a\) được gán hai số nguyên khác nhau. Dù mọi đầu vào đều có kết quả, điều kiện duy nhất bị vi phạm.

### Bài 5: Đầu ra là một tập

Một người dùng được gán tập quyền \(\{read,write\}\). Điều này có nghĩa hàm gán quyền có hai đầu ra và vi phạm định nghĩa không?

**Lời giải:** Không nếu đối miền là \(\mathcal P(P)\). Đầu ra là một tập duy nhất có hai phần tử. Chỉ khi cùng một đầu vào bị gán hai tập quyền khác nhau mà không có quy tắc xác định thì tính duy nhất mới gặp vấn đề.

### Bài 6: Miền rỗng

Có bao nhiêu hàm từ \(\varnothing\) đến \(\{1,2\}\)? Có hàm từ \(\{a\}\) đến \(\varnothing\) không?

**Lời giải:** Có đúng một hàm trong trường hợp đầu, với đồ thị và tập ảnh đều rỗng. Trường hợp thứ hai không có hàm, vì đầu vào \(a\) không có đầu ra nào để nhận.

## 17. Cách kiểm tra một khai báo hàm

Khi gặp \(f:A\rightarrow B\), hãy xác định mỗi đầu vào của \(A\) có một kết quả hay không, kết quả có duy nhất không và có thuộc \(B\) không. Sau đó, nếu cần biết tập ảnh, tìm các giá trị thực sự đạt được và kiểm tra bằng cả hai chiều bao hàm.

Giữ riêng miền xác định, đối miền và tập ảnh giúp mô tả chính xác điều một phép biến đổi dữ liệu cam kết xử lý, nơi kết quả được phép nằm và những kết quả nào thực sự có thể xuất hiện.