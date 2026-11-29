# Chứng minh tính duy nhất

Tìm được một đối tượng thỏa yêu cầu mới chứng minh rằng đối tượng đó **tồn tại**. Muốn khẳng định **duy nhất**, ta còn phải chứng minh không có đối tượng khác cùng thỏa yêu cầu.

Ví dụ, $x=2$ thỏa phương trình $x^2=4$, nhưng không phải nghiệm duy nhất trên số thực vì $x=-2$ cũng thỏa. Ngược lại, phương trình $3x+2=14$ có đúng một nghiệm thực là 4.

Trong khoa học máy tính, tính duy nhất giúp xác định khi nào một đặc tả thật sự chỉ ra một kết quả: một mã có xác định đúng một bản ghi không, phép chia có một cặp thương và số dư không, hay một bài toán tối ưu có một giá trị tối ưu nhưng nhiều đối tượng cùng đạt giá trị đó?

## 1. Duy nhất nghĩa là nhiều nhất một

Với miền $D$ và tính chất $P(x)$, điều kiện duy nhất là:

$$
\forall a,b\in D\;
\bigl((P(a)\land P(b))\rightarrow a=b\bigr).
$$

Công thức nói: nếu lấy bất kỳ hai đối tượng cùng thỏa $P$, chúng phải trùng nhau.

Điều kiện này chỉ bảo đảm **nhiều nhất một** đối tượng. Nếu không có đối tượng nào thỏa $P$, công thức vẫn đúng vì không thể tìm hai đối tượng cùng thỏa điều kiện để làm phản ví dụ.

Để có **đúng một**, cần cả:

$$
\exists x\in D\;P(x)
$$

và:

$$
\forall a,b\in D\;
((P(a)\land P(b))\rightarrow a=b).
$$

Hai phần ghép lại được ký hiệu:

$$
\exists!x\in D\;P(x).
$$

| Số đối tượng thỏa yêu cầu | Tồn tại | Nhiều nhất một | Tồn tại duy nhất |
|---:|:---:|:---:|:---:|
| 0 | Sai | Đúng | Sai |
| 1 | Đúng | Đúng | Đúng |
| Từ 2 trở lên | Đúng | Sai | Sai |

Khi một định lý khẳng định “có duy nhất”, bài giải phải xác lập cả hai phần, dù chúng có thể được trình bày chung trong một lập luận.

## 2. Cách thứ nhất: lấy hai đối tượng tùy ý rồi chứng minh bằng nhau

Muốn chứng minh nhiều nhất một đối tượng thỏa $P$:

1. Lấy $a,b\in D$ tùy ý.
2. Giả sử cả $P(a)$ và $P(b)$ đều đúng.
3. Từ các tính chất đó, suy ra $a=b$.
4. Kết luận có nhiều nhất một đối tượng thỏa $P$.

Mẫu trình bày:

> Giả sử $a$ và $b$ đều thỏa điều kiện. Khi đó … Từ đó suy ra $a=b$. Vậy hai đối tượng bất kỳ thỏa điều kiện đều trùng nhau, nên đối tượng thỏa điều kiện là duy nhất nếu tồn tại.

Ở bước đầu, không cần giả sử $a$ và $b$ khác nhau. Ta cho phép chúng bằng nhau và chứng minh rằng đó là khả năng duy nhất.

Cũng không cần giả sử rằng thật sự đã có hai đối tượng khác nhau. Lập luận là một kéo theo: bất kỳ khi nào có hai ứng viên hợp lệ thì chúng phải bằng nhau.

## 3. Cách thứ hai: so sánh mọi ứng viên với một nhân chứng cố định

Nếu đã tìm được một nhân chứng $c$, có thể tổ chức chứng minh như sau:

1. Chứng minh $c\in D$ và $P(c)$.
2. Lấy $x\in D$ tùy ý thỏa $P(x)$.
3. Chứng minh $x=c$.
4. Kết luận $c$ là đối tượng duy nhất.

Mẫu:

> Đối tượng $c$ thỏa điều kiện vì … Bây giờ giả sử $x$ cũng thỏa điều kiện. Ta có …, suy ra $x=c$. Vậy $c$ tồn tại và mọi đối tượng thỏa điều kiện đều bằng $c$.

Cách này thường ngắn khi đã có một công thức xây dựng rõ ràng. Cách lấy hai ứng viên tùy ý thường thuận tiện khi muốn chứng minh tính duy nhất trước, hoặc chưa biết dạng cụ thể của đối tượng.

Hai cách có cùng mục tiêu logic. Điểm khác nhau chủ yếu là có dùng một nhân chứng cố định làm mốc hay không.

## 4. Ví dụ đầy đủ: một phương trình tuyến tính

Chứng minh phương trình:

$$
3x+2=14
$$

có duy nhất một nghiệm trên $\mathbb R$.

### 4.1. Tồn tại

Chọn $x=4$. Ta có:

$$
3\cdot4+2=14.
$$

Vậy 4 là một nghiệm thực.

### 4.2. Duy nhất bằng hai ứng viên

Giả sử $a,b\in\mathbb R$ đều là nghiệm:

$$
3a+2=14,
\qquad
3b+2=14.
$$

Suy ra:

$$
3a+2=3b+2,
$$

nên $3(a-b)=0$. Vì $3\ne0$, ta được $a-b=0$, tức $a=b$.

Vậy có nhiều nhất một nghiệm. Kết hợp với việc 4 là nghiệm, phương trình có duy nhất nghiệm 4.

### 4.3. Duy nhất bằng nhân chứng cố định

Cũng có thể lấy một nghiệm $x$ bất kỳ:

$$
3x+2=14
\Rightarrow 3x=12
\Rightarrow x=4.
$$

Mọi nghiệm đều bằng 4, nên 4 là nghiệm duy nhất.

Trong ví dụ này, biến đổi đại số ngắn đã chứa cả việc xác định nghiệm và loại trừ nghiệm khác. Tuy nhiên, vẫn cần kiểm tra giá trị cuối đáp ứng phương trình ban đầu, nhất là khi phép biến đổi có điều kiện hoặc chỉ đi được theo một chiều.

## 5. Chứng minh duy nhất bằng phản chứng

Một cách tương đương là giả sử có hai đối tượng **phân biệt** cùng thỏa yêu cầu, rồi suy ra mâu thuẫn.

Cấu trúc:

1. Giả sử $P(a)$, $P(b)$ và $a\ne b$.
2. Dùng các điều kiện để suy ra $a=b$ hoặc một mâu thuẫn khác.
3. Kết luận không thể có hai đối tượng phân biệt cùng thỏa $P$.

Với phương trình tuyến tính, từ hai phương trình nghiệm ta vẫn suy ra $a=b$, trái với $a\ne b$.

Phần phản chứng này chỉ loại trừ khả năng có ít nhất hai đối tượng. Nó không tự cung cấp đối tượng nào. Nếu đề bài khẳng định tồn tại duy nhất, vẫn cần phần tồn tại.

### Một phát biểu có nhiều nhất một nghiệm nhưng không có nghiệm

Trên miền số nguyên, phương trình:

$$
2x=1
$$

không có nghiệm vì $2x$ chẵn còn 1 lẻ. Tuy nhiên, nếu $a,b$ cùng là nghiệm thì $2a=2b$, nên $a=b$. Điều kiện “nhiều nhất một” đúng nhưng không thể kết luận “có đúng một”.

## 6. Ví dụ: tính duy nhất của thương và số dư

Cho $a\in\mathbb Z$ và $b\in\mathbb Z$ với $b>0$. Một biểu diễn phép chia hợp lệ có dạng:

$$
a=bq+r,
\qquad q,r\in\mathbb Z,
\qquad 0\le r<b.
$$

Ta chứng minh: nếu có biểu diễn như vậy, cặp $(q,r)$ là duy nhất. Việc xác lập sự tồn tại của biểu diễn là một phần riêng của định lý phép chia có dư.

### 6.1. Giả sử có hai cặp hợp lệ

Giả sử:

$$
a=bq_1+r_1=bq_2+r_2,
$$

với:

$$
0\le r_1<b,
\qquad 0\le r_2<b.
$$

Trừ hai biểu diễn:

$$
b(q_1-q_2)=r_2-r_1.
$$

Từ các giới hạn của số dư:

$$
-b<r_2-r_1<b.
$$

### 6.2. Dùng cấu trúc số nguyên

Vế trái là một bội nguyên của $b$.

Nếu $q_1-q_2\ge1$, thì:

$$
b(q_1-q_2)\ge b,
$$

trái với $r_2-r_1<b$.

Nếu $q_1-q_2\le-1$, thì:

$$
b(q_1-q_2)\le-b,
$$

trái với $r_2-r_1>-b$.

Vì $q_1-q_2$ là số nguyên, chỉ còn khả năng:

$$
q_1-q_2=0.
$$

Vậy $q_1=q_2$. Thay vào đẳng thức ban đầu được $r_1=r_2$.

Cả hai thành phần trùng nhau, nên cặp thương và số dư là duy nhất.

### 6.3. Vì sao giới hạn số dư quan trọng?

Nếu bỏ $0\le r<b$, từ một biểu diễn:

$$
a=bq+r
$$

có thể tạo biểu diễn khác:

$$
a=b(q+1)+(r-b).
$$

Chẳng hạn:

$$
17=5\cdot3+2=5\cdot2+7.
$$

Giới hạn $0\le r<5$ chọn biểu diễn đầu và loại biểu diễn thứ hai.

Tính duy nhất thường đến từ việc kết hợp phương trình với một điều kiện chuẩn hóa. Khi đặc tả thiếu điều kiện chuẩn hóa, nhiều biểu diễn có thể cùng hợp lệ.

## 7. Ví dụ phi số học: phần tử trung hòa hai phía

Cho một tập $D$ cùng phép toán hai ngôi $\star:D\times D\to D$.

Phần tử $e\in D$ được gọi là trung hòa hai phía nếu:

$$
\forall x\in D\;(e\star x=x\land x\star e=x).
$$

Chứng minh: nếu phần tử trung hòa hai phía tồn tại thì nó duy nhất.

### 7.1. Chứng minh

Giả sử $e$ và $f$ đều là phần tử trung hòa hai phía.

Vì $e$ trung hòa ở bên trái:

$$
e\star f=f.
$$

Vì $f$ trung hòa ở bên phải:

$$
e\star f=e.
$$

Hai đẳng thức cho:

$$
e=f.
$$

Vậy có nhiều nhất một phần tử trung hòa hai phía.

Chứng minh không cần biết cụ thể $\star$ là cộng, nhân hay phép toán khác; cũng không dùng tính giao hoán hoặc kết hợp. Nó sử dụng đúng hai tính chất đã có trong định nghĩa.

### 7.2. Không được bỏ chữ hai phía

Chỉ yêu cầu trung hòa bên trái có thể không đủ để có duy nhất. Xét tập $D$ có ít nhất hai phần tử và phép toán:

$$
x\star y=y.
$$

Với mọi $e\in D$, ta có $e\star x=x$ cho mọi $x$. Vì vậy mọi phần tử đều là trung hòa bên trái.

Tính duy nhất của phần tử trung hòa hai phía không tự mở rộng sang một điều kiện yếu hơn. Trước khi áp dụng một chứng minh, phải kiểm tra đối tượng có thật sự thỏa toàn bộ định nghĩa đã dùng hay không.

## 8. Dùng tính đơn ánh để chứng minh nghiệm duy nhất

Cho hàm $f:A\to B$. Hàm $f$ đơn ánh khi:

$$
\forall x,y\in A\;
(f(x)=f(y)\rightarrow x=y).
$$

Nếu $f$ đơn ánh, thì với một giá trị $b\in B$ cố định, phương trình:

$$
f(x)=b
$$

có nhiều nhất một nghiệm trong $A$.

Thật vậy, nếu $f(x_1)=b$ và $f(x_2)=b$ thì $f(x_1)=f(x_2)$, nên $x_1=x_2$.

### 8.1. Tồn tại cần được xác định riêng

Nếu $b$ không nằm trong tập giá trị mà $f$ đạt tới, phương trình không có nghiệm. Muốn có đúng một nghiệm, cần thêm điều kiện:

$$
\exists x\in A\;f(x)=b.
$$

Nếu $f$ vừa đơn ánh vừa toàn ánh từ $A$ đến $B$, thì với mọi $b\in B$, phương trình có đúng một nghiệm.

### 8.2. Không được khử một hàm tùy ý

Từ:

$$
f(x_1)=f(x_2)
$$

không luôn suy ra $x_1=x_2$. Chẳng hạn, trên $\mathbb R$, hàm $f(x)=x^2$ cho:

$$
f(2)=f(-2)=4,
$$

nhưng $2\ne-2$.

Một chứng minh “khử hàm” phải dựa vào tính đơn ánh hoặc một tính chất cụ thể khác bảo đảm phép khử hợp lệ trên miền đang xét.

Tính đơn ánh là điều kiện đủ để mọi phương trình $f(x)=b$ có nhiều nhất một nghiệm. Một phương trình riêng vẫn có thể có nghiệm duy nhất dù $f$ không đơn ánh trên toàn miền; ví dụ $x^2=0$ trên số thực.

## 9. Giá trị lớn nhất duy nhất nhưng vị trí đạt nó có thể không duy nhất

Đây là phân biệt quan trọng trong thuật toán và dữ liệu.

Cho mảng số thực hữu hạn không rỗng $A$. Một giá trị lớn nhất $m$ phải đáp ứng:

1. $m$ là một giá trị xuất hiện trong mảng.
2. Mọi phần tử của mảng đều không lớn hơn $m$.

### 9.1. Chứng minh giá trị lớn nhất là duy nhất

Giả sử $u$ và $v$ đều là giá trị lớn nhất.

Vì $u$ xuất hiện trong mảng và $v$ lớn hơn hoặc bằng mọi phần tử:

$$
u\le v.
$$

Tương tự:

$$
v\le u.
$$

Tính phản đối xứng của thứ tự trên số thực cho $u=v$.

Vậy giá trị lớn nhất, nếu có, là duy nhất. Với mảng hữu hạn không rỗng, có thể xác lập tồn tại bằng cách bắt đầu từ phần tử đầu tiên và lần lượt giữ giá trị lớn hơn giữa ứng viên hiện tại với phần tử tiếp theo.

### 9.2. Chỉ số đạt giá trị lớn nhất có thể có nhiều

Xét mảng:

```text
[7, 2, 7]
```

Giá trị lớn nhất là 7, nhưng cả chỉ số 0 và chỉ số 2 đều đạt giá trị đó.

Nếu đặc tả yêu cầu “trả một chỉ số có giá trị lớn nhất”, có nhiều kết quả hợp lệ. Một cài đặt luôn chọn chỉ số 0 không chứng minh rằng chỉ số đạt cực đại là duy nhất; nó chỉ cho biết cài đặt đã chọn một trong các kết quả hợp lệ.

Nếu muốn đặc tả xác định một chỉ số duy nhất, có thể thêm quy tắc:

> Trả chỉ số nhỏ nhất trong các vị trí đạt giá trị lớn nhất.

Giả sử $i,j$ đều thỏa quy tắc. Vì $i$ là nhỏ nhất trong tập chỉ số đạt cực đại, $i\le j$. Vì $j$ cũng nhỏ nhất trong cùng tập, $j\le i$. Suy ra $i=j$.

### 9.3. Điều kiện thuộc tập không thể bỏ

Nếu chỉ yêu cầu một số $m$ lớn hơn hoặc bằng mọi phần tử, ta mới có một chặn trên. Với mảng `[2, 5]`, cả 5, 6 và 100 đều là chặn trên.

Điều kiện “$m$ xuất hiện trong mảng” giúp phân biệt giá trị lớn nhất với một chặn trên bất kỳ. Khi chứng minh duy nhất, phải dùng đúng định nghĩa đối tượng mà đặc tả đang yêu cầu.

## 10. Miền và tiêu chuẩn bằng nhau

Tính duy nhất luôn được xét trong một miền cụ thể.

Ví dụ:

$$
x^2=4
$$

có hai nghiệm trên $\mathbb R$ là 2 và $-2$, nhưng có duy nhất một nghiệm trên $[0,+\infty)$ là 2.

Tương tự:

$$
2x=1
$$

có duy nhất nghiệm $\tfrac12$ trên $\mathbb R$, nhưng không có nghiệm trên $\mathbb Z$.

Với dữ liệu, còn phải xác định khi nào hai đối tượng được coi là bằng nhau:

- Hai bản ghi có cùng tên hiển thị chưa chắc là cùng bản ghi.
- Hai danh sách có cùng tập phần tử nhưng khác thứ tự chưa chắc bằng nhau theo đặc tả danh sách.
- Hai đồ thị có cùng tính chất chưa chắc có cùng tập cạnh.

Một bài toán trả đối tượng có thể cho phép nhiều biểu diễn của cùng một ý nghĩa. Khi đó cần nói rõ đang chứng minh duy nhất của biểu diễn, của giá trị hay của một lớp đối tượng được xem là tương đương.

## 11. Các lỗi thường gặp

| Lỗi | Điều còn thiếu hoặc sai | Cách sửa |
|---|---|---|
| Tìm được một nghiệm rồi kết luận duy nhất | Chưa loại trừ nghiệm khác | Lấy nghiệm bất kỳ và chứng minh nó bằng nghiệm đã tìm |
| Chỉ chứng minh nhiều nhất một rồi khẳng định có đúng một | Có thể không có đối tượng nào | Bổ sung phần tồn tại |
| Chỉ kiểm tra vài ứng viên khác không thỏa | Chưa xét mọi ứng viên trong miền | Dùng đối tượng tùy ý và lập luận tổng quát |
| Giả sử hai ứng viên khác nhau rồi không tạo được mâu thuẫn | Chưa hoàn tất phản chứng | Chỉ ra rõ mâu thuẫn với điều kiện nào |
| Khử biểu thức mà không kiểm tra điều kiện | Có thể dùng phép biến đổi sai | Kiểm tra khác 0, tính đơn ánh hoặc miền xác định |
| Với một cặp, chỉ chứng minh một thành phần bằng nhau | Hai cặp vẫn có thể khác thành phần còn lại | Chứng minh bằng nhau ở mọi thành phần |
| Dùng tính chất không có trong định nghĩa | Chứng minh một mệnh đề có giả thiết mạnh hơn | Nêu giả thiết bổ sung hoặc bỏ bước không được phép |
| Nhầm kết quả cài đặt cố định với nghiệm duy nhất của đặc tả | Cài đặt có thể chọn một trong nhiều nghiệm | Phân biệt quy tắc lựa chọn với tính duy nhất toán học |

Một dấu hiệu hữu ích là hỏi: “Nếu có một đối tượng khác cũng đáp ứng mọi điều kiện, lập luận nào buộc nó phải trùng với đối tượng tôi đã chọn?” Nếu chưa trả lời được, phần duy nhất có thể còn thiếu.

## 12. Bài tập tự kiểm tra

### Bài 1: Một nghiệm thực duy nhất

Chứng minh phương trình $5x-3=12$ có duy nhất một nghiệm thực.

**Gợi ý đáp án:** $x=3$ là nghiệm. Nếu $a$ là một nghiệm bất kỳ, $5a-3=12$ suy ra $5a=15$, nên $a=3$. Vậy nghiệm tồn tại và duy nhất.

### Bài 2: Nhiều nhất một nhưng không tồn tại

Trên miền số nguyên, phương trình $4x=3$ có đúng một nghiệm không? Phần “nhiều nhất một” có đúng không?

**Gợi ý đáp án:** không có nghiệm vì $4x$ chia hết cho 4 còn 3 không chia hết cho 4. Nhưng nếu $a,b$ cùng là nghiệm, $4a=4b$ suy ra $a=b$. Vậy nhiều nhất một đúng, tồn tại duy nhất sai.

### Bài 3: Số dư cần được chuẩn hóa

Chỉ với điều kiện $a=bq+r$, hãy tạo hai cặp $(q,r)$ khác nhau cho $a=23$, $b=7$.

**Gợi ý đáp án:** $(q,r)=(3,2)$ và $(2,9)$. Khi thêm $0\le r<7$, cặp thứ hai bị loại.

### Bài 4: Vị trí nhỏ nhất

Cho một mảng hữu hạn và giả sử giá trị $t$ xuất hiện trong mảng. Chứng minh chỉ số nhỏ nhất có giá trị bằng $t$ là duy nhất.

**Gợi ý đáp án:** nếu $i,j$ đều là chỉ số nhỏ nhất trong cùng tập vị trí có giá trị $t$, thì $i\le j$ và $j\le i$, nên $i=j$. Phần tồn tại đến từ việc tập chỉ số đó hữu hạn và không rỗng.

### Bài 5: Điều kiện khử hàm

Một người viết: “Vì $f(a)=f(b)$ nên $a=b$; do đó phương trình có nghiệm duy nhất.” Cần hỏi thêm những gì?

**Gợi ý đáp án:** cần biết vì sao được suy ra $a=b$, chẳng hạn $f$ có đơn ánh trên miền đang xét hay không. Còn phải kiểm tra đã có nghiệm chưa, vì phép khử chỉ giúp chứng minh nhiều nhất một.

## 13. Quy trình chứng minh tính duy nhất

Có thể tổ chức bài giải theo thứ tự:

1. Xác định miền và toàn bộ tính chất đối tượng phải thỏa.
2. Phân biệt đề bài yêu cầu nhiều nhất một hay tồn tại duy nhất.
3. Nếu cần tồn tại, đưa ra nhân chứng hoặc viện dẫn một kết quả đã xác lập.
4. Chọn hai ứng viên tùy ý, hoặc so sánh một ứng viên tùy ý với nhân chứng đã có.
5. Dùng đúng các điều kiện để suy ra hai đối tượng bằng nhau.
6. Nếu đối tượng có nhiều thành phần, kiểm tra mọi thành phần.
7. Kết luận riêng phần duy nhất và ghép với phần tồn tại khi cần.

Chứng minh tính duy nhất xác lập rằng đặc tả không cho phép hai đáp án phân biệt. Khi đi cùng chứng minh tồn tại, nó bảo đảm đối tượng được mô tả có mặt và được xác định một cách duy nhất trong miền đã chọn.