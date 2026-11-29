# Đơn ánh, toàn ánh và song ánh

Một hàm gán cho mỗi đầu vào đúng một đầu ra. Nhưng điều đó chưa nói hai đầu vào khác nhau có thể trùng đầu ra hay không, hoặc mọi phần tử của tập đích có được hàm đạt tới hay không.

Ba khái niệm trả lời các câu hỏi đó là:

- **Đơn ánh:** không gộp hai đầu vào phân biệt thành cùng một đầu ra.
- **Toàn ánh:** đạt tới mọi phần tử của tập đích đã chọn.
- **Song ánh:** đồng thời đơn ánh và toàn ánh.

Chúng giúp mô tả mã định danh, phép mã hóa có thể khôi phục, quan hệ giữa số lượng phần tử và những điều kiện cần để một hàm có hàm nghịch đảo.

## 1. Luôn ghi miền xác định và tập đích

Xét một hàm:

$$
f:A\to B.
$$

Trong đó:

- $A$ là miền xác định.
- $B$ là tập đích.
- Mỗi $x\in A$ có đúng một giá trị $f(x)\in B$.

Ảnh của hàm là:

$$
f(A)=\{f(x)\mid x\in A\}.
$$

Luôn có:

$$
f(A)\subseteq B,
$$

nhưng không nhất thiết $f(A)=B$.

Ví dụ, với:

$$
f:\mathbb Z\to\mathbb Z,\qquad f(n)=2n,
$$

ảnh là tập các số nguyên chẵn. Tập đích vẫn là toàn bộ $\mathbb Z$, bao gồm những số lẻ không được đạt tới.

Một công thức như $x^2$ chưa đủ để phân loại hàm. Cần biết đầu vào được lấy ở đâu và đầu ra được yêu cầu phủ hết tập nào.

## 2. Đơn ánh: mỗi đầu ra có nhiều nhất một đầu vào

Hàm $f:A\to B$ đơn ánh nếu:

$$
\forall x_1,x_2\in A:\quad
f(x_1)=f(x_2)\rightarrow x_1=x_2.
$$

Dạng tương đương bằng phản đảo:

$$
\forall x_1,x_2\in A:\quad
x_1\ne x_2\rightarrow f(x_1)\ne f(x_2).
$$

Hai đầu vào phân biệt luôn cho hai đầu ra phân biệt.

### 2.1. Điều kiện này thêm gì vào định nghĩa hàm?

Định nghĩa hàm đã yêu cầu một đầu vào chỉ có một đầu ra. Đơn ánh yêu cầu thêm rằng hai đầu vào khác nhau cũng không được dùng chung một đầu ra.

Vì vậy:

- Một đầu vào có hai đầu ra là vi phạm việc là một hàm theo mô hình đang xét.
- Hai đầu vào khác nhau có cùng đầu ra vẫn có thể là một hàm hợp lệ, nhưng hàm đó không đơn ánh.

### 2.2. Ví dụ đơn ánh

Với:

$$
f:\mathbb Z\to\mathbb Z,\qquad f(n)=2n,
$$

nếu $f(a)=f(b)$ thì $2a=2b$, nên $a=b$. Vậy hàm đơn ánh.

Không cần mọi số nguyên đều là đầu ra để có đơn ánh. Tính chất này chỉ ngăn các đầu vào bị gộp với nhau.

### 2.3. Cách bác bỏ đơn ánh

Phủ định của đơn ánh là:

$$
\exists x_1,x_2\in A:\quad
x_1\ne x_2\land f(x_1)=f(x_2).
$$

Chỉ cần một cặp đầu vào phân biệt trùng đầu ra.

Ví dụ, $f(x)=x^2$ trên $\mathbb R$ không đơn ánh vì:

$$
1\ne-1,
\qquad f(1)=f(-1)=1.
$$

## 3. Toàn ánh: tập đích không có phần tử bị bỏ sót

Hàm $f:A\to B$ toàn ánh nếu:

$$
\forall y\in B\;\exists x\in A:\quad f(x)=y.
$$

Tương đương:

$$
f(A)=B.
$$

Mỗi phần tử của tập đích có ít nhất một đầu vào tạo ra nó. Có thể có nhiều đầu vào cùng tạo ra một phần tử; toàn ánh không yêu cầu duy nhất.

### 3.1. Ví dụ toàn ánh nhưng không đơn ánh

Xét:

$$
f:\mathbb R\to[0,+\infty),\qquad f(x)=x^2.
$$

Với $y\ge0$ tùy ý, chọn:

$$
x=\sqrt y.
$$

Khi đó $x\in\mathbb R$ và $f(x)=y$. Vậy hàm toàn ánh.

Nhưng $f(1)=f(-1)$ nên hàm không đơn ánh.

### 3.2. Cách bác bỏ toàn ánh

Phủ định của toàn ánh là:

$$
\exists y\in B\;\forall x\in A:\quad f(x)\ne y.
$$

Cần tìm một phần tử của tập đích không có đầu vào nào tạo ra nó.

Với:

$$
f:\mathbb R\to\mathbb R,\qquad f(x)=x^2,
$$

chọn $y=-1$. Bình phương số thực luôn không âm, nên không có $x\in\mathbb R$ thỏa $x^2=-1$. Hàm không toàn ánh lên $\mathbb R$.

### 3.3. Một lỗi lượng từ thường gặp

Lập luận “với mỗi $x$, ta chọn $y=f(x)$, nên hàm toàn ánh” chưa đúng. Nó chỉ nhắc lại việc mỗi đầu vào có một đầu ra.

Để chứng minh toàn ánh, phải bắt đầu bằng **một $y$ tùy ý trong tập đích**, rồi tìm $x$ tạo ra chính $y$ đó.

## 4. Song ánh: mỗi phần tử đích có đúng một đầu vào

Hàm $f:A\to B$ song ánh nếu nó vừa đơn ánh vừa toàn ánh.

Có thể gộp hai điều kiện thành:

$$
\forall y\in B\;\exists!x\in A:\quad f(x)=y.
$$

- Toàn ánh cung cấp sự tồn tại của đầu vào cho mỗi $y$.
- Đơn ánh cung cấp tính duy nhất của đầu vào đó.

Song ánh thiết lập một cách ghép đôi một một giữa các phần tử của $A$ và $B$.

Không phải mọi đầu vào phải khác mọi đầu ra: hai tập có thể trùng nhau. Điều cần kiểm tra là cách các phần tử được ghép, không phải tên hoặc loại đối tượng có khác nhau hay không.

## 5. Chứng minh một hàm tuyến tính là song ánh

Xét:

$$
f:\mathbb R\to\mathbb R,\qquad f(x)=3x-2.
$$

### 5.1. Đơn ánh

Lấy $x_1,x_2\in\mathbb R$ tùy ý và giả sử:

$$
f(x_1)=f(x_2).
$$

Suy ra:

$$
3x_1-2=3x_2-2,
$$

nên $3x_1=3x_2$. Vì $3\ne0$, ta có $x_1=x_2$.

Vậy $f$ đơn ánh.

### 5.2. Toàn ánh

Lấy $y\in\mathbb R$ tùy ý. Giải phương trình $3x-2=y$ gợi ý chọn:

$$
x=\frac{y+2}{3}.
$$

Giá trị này thuộc $\mathbb R$, và:

$$
f\left(\frac{y+2}{3}\right)
=3\cdot\frac{y+2}{3}-2
=y.
$$

Vậy mọi $y$ trong tập đích đều được đạt tới. Hàm toàn ánh.

### 5.3. Kết luận

$f$ vừa đơn ánh vừa toàn ánh, nên song ánh.

Chứng minh toàn ánh không chỉ giải ra một biểu thức cho $x$. Nó còn kiểm tra biểu thức thuộc miền xác định và thay lại để xác nhận đúng đầu ra cần tìm.

## 6. Cùng công thức nhưng khác miền hoặc tập đích

Với công thức $f(x)=x^2$:

| Miền xác định | Tập đích | Đơn ánh? | Toàn ánh? |
|---|---|:---:|:---:|
| $\mathbb R$ | $\mathbb R$ | Không | Không |
| $\mathbb R$ | $[0,+\infty)$ | Không | Có |
| $[0,+\infty)$ | $\mathbb R$ | Có | Không |
| $[0,+\infty)$ | $[0,+\infty)$ | Có | Có |

Giới hạn miền về số không âm loại cặp trùng đầu ra do hai số đối nhau. Giới hạn tập đích về số không âm loại những phần tử không thể là bình phương số thực.

### 6.1. Thay tập đích bằng ảnh

Với mọi hàm $f:A\to B$, nếu xem cùng quy tắc gán là hàm:

$$
f:A\to f(A),
$$

thì hàm toàn ánh lên tập đích mới theo định nghĩa của ảnh.

Điều này không làm hàm tự trở thành đơn ánh. Các cặp đầu vào trùng đầu ra vẫn còn nếu trước đó đã có.

### 6.2. Giới hạn miền cần được khai báo

Hàm bình phương song ánh trên miền không âm không có nghĩa nó song ánh trên toàn bộ số thực. Một chứng minh dùng $x\ge0$ phải có giả thiết đó trong miền hoặc điều kiện của bài toán.

## 7. Nhìn qua tập các đầu vào tạo cùng một đầu ra

Với $y\in B$, đặt:

$$
F_y=\{x\in A\mid f(x)=y\}.
$$

Đây là tập các đầu vào đi tới $y$, cũng là nghịch ảnh của tập một phần tử $\{y\}$.

Ba tính chất có thể đọc như sau:

| Tính chất | Điều kiện với mọi $y\in B$ |
|---|---|
| Đơn ánh | $F_y$ có nhiều nhất một phần tử |
| Toàn ánh | $F_y$ có ít nhất một phần tử |
| Song ánh | $F_y$ có đúng một phần tử |

Với hàm $x^2:\mathbb R\to\mathbb R$:

- $F_{-1}=\varnothing$.
- $F_0=\{0\}$.
- $F_4=\{-2,2\}$.

Một hàm có thể có đúng một đầu vào cho một giá trị riêng mà vẫn không đơn ánh trên toàn miền. Tính đơn ánh yêu cầu điều kiện nhiều nhất một cho **mọi** đầu ra.

Ký hiệu nghịch ảnh $f^{-1}(\{y\})$ cho tập $F_y$ vẫn có nghĩa khi $f$ không song ánh. Nó không tự khẳng định tồn tại một hàm nghịch đảo $f^{-1}:B\to A$.

## 8. Hàm nghịch đảo và khôi phục đầu vào

Nếu $f:A\to B$ song ánh, mỗi $y\in B$ có đúng một đầu vào $x$. Ta định nghĩa:

$$
f^{-1}(y)=x\quad\text{khi }f(x)=y.
$$

Khi đó:

$$
f^{-1}(f(x))=x\quad\text{với mọi }x\in A,
$$

và:

$$
f(f^{-1}(y))=y\quad\text{với mọi }y\in B.
$$

Với $f(x)=3x-2$ trên $\mathbb R$:

$$
f^{-1}(y)=\frac{y+2}{3}.
$$

### 8.1. Vì sao đơn ánh cần cho khôi phục?

Giả sử có một hàm $g:B\to A$ thỏa:

$$
g(f(x))=x\quad\text{với mọi }x\in A.
$$

Nếu $f(x_1)=f(x_2)$, áp dụng $g$ vào hai vế được:

$$
x_1=g(f(x_1))=g(f(x_2))=x_2.
$$

Vậy $f$ phải đơn ánh. Nếu hai đầu vào đã biến thành cùng một mã, một hàm chỉ nhận mã đó không thể trả lại hai đầu vào khác nhau một cách đồng thời.

### 8.2. Vì sao toàn ánh cần cho nghịch đảo trên toàn tập đích?

Nếu có $g:B\to A$ với:

$$
f(g(y))=y\quad\text{với mọi }y\in B,
$$

thì mỗi $y$ có đầu vào $g(y)$ tạo ra nó. Do đó $f$ toàn ánh.

Muốn một hàm nghịch đảo hai phía trên toàn bộ $B$, cần cả hai điều kiện, tức $f$ song ánh.

### 8.3. Chỉ chọn một đầu vào chưa phải nghịch đảo hai phía

Với $f:\mathbb R\to[0,+\infty)$, $f(x)=x^2$, hàm $g(y)=\sqrt y$ cho:

$$
f(g(y))=y.
$$

Nhưng:

$$
g(f(-1))=1\ne-1.
$$

Chọn một căn không âm tạo được một đầu vào cho mỗi đầu ra, nhưng không khôi phục mọi đầu vào ban đầu.

Nếu $f$ chỉ đơn ánh, có thể nghịch đảo nó trên ảnh $f(A)$; không nên tự coi mọi phần tử ngoài ảnh cũng có đầu vào tương ứng.

## 9. Tập hữu hạn: số lượng đặt ra những giới hạn

Giả sử $A,B$ hữu hạn, $|A|=m$, $|B|=n$.

| Tính chất của $f:A\to B$ | Điều kiện số lượng cần có |
|---|---|
| Đơn ánh | $m\le n$ |
| Toàn ánh | $m\ge n$ |
| Song ánh | $m=n$ |

Nếu có nhiều đầu vào hơn vị trí đầu ra, ít nhất hai đầu vào phải trùng đầu ra. Nếu có ít đầu vào hơn phần tử tập đích, không thể phủ hết tập đích.

Các bất đẳng thức là điều kiện cần, không tự chứng minh một hàm cụ thể có tính chất đó. Khi $m<n$, vẫn có thể tạo một hàm không đơn ánh bằng cách gán nhiều đầu vào về cùng một giá trị.

### 9.1. Hai tập hữu hạn cùng số phần tử

Nếu $|A|=|B|$ hữu hạn, với một hàm $f:A\to B$:

$$
\text{đơn ánh}
\quad\leftrightarrow\quad
\text{toàn ánh}
\quad\leftrightarrow\quad
\text{song ánh}.
$$

Nếu đơn ánh, $m$ đầu vào tạo $m$ đầu ra phân biệt; tập đích cũng có đúng $m$ phần tử, nên được phủ hết.

Nếu toàn ánh, mọi phần tử đích đã có đầu vào. Nếu có hai đầu vào trùng đầu ra, số đầu ra phân biệt sẽ nhỏ hơn $m$, trái với việc phủ hết $m$ phần tử đích.

### 9.2. Không chuyển kết luận này sang tập vô hạn một cách tự động

Trên $\mathbb N=\{0,1,2,\ldots\}$:

$$
f(n)=n+1
$$

đơn ánh nhưng không toàn ánh vì bỏ sót 0.

Cũng trên $\mathbb N$:

$$
g(n)=\left\lfloor\frac n2\right\rfloor
$$

toàn ánh vì $g(2k)=k$ với mọi $k\in\mathbb N$, nhưng không đơn ánh vì:

$$
g(2k)=g(2k+1)=k.
$$

Miền và tập đích là cùng một tập vô hạn mà đơn ánh và toàn ánh vẫn là hai yêu cầu khác nhau.

### 9.3. Trường hợp tập rỗng

Có đúng một hàm từ $\varnothing$ đến một tập $B$: hàm không có cặp đầu vào–đầu ra nào. Hàm này luôn đơn ánh vì không có hai đầu vào phân biệt để gây trùng.

Nó toàn ánh khi và chỉ khi $B=\varnothing$. Vì vậy hàm từ $\varnothing$ đến $\varnothing$ là song ánh.

Nếu $A\ne\varnothing$ và $B=\varnothing$, không có hàm toàn phần $A\to B$, vì một đầu vào trong $A$ không thể được gán giá trị nào thuộc $B$.

## 10. Ứng dụng trong khoa học máy tính

### 10.1. Mã định danh

Một phép gán mã:

$$
id:Users\to IDs
$$

cần đơn ánh nếu hai người dùng khác nhau phải có mã khác nhau.

Không cần toàn ánh lên toàn bộ không gian mã có thể có. Mã chưa được dùng không vi phạm tính duy nhất.

Nếu tập đích được chọn là chính các mã đã được dùng, phép gán lại toàn ánh lên tập đích đó. Cách chọn tập đích ảnh hưởng đúng tính chất đang xét.

### 10.2. Mã hóa có thể giải mã chính xác

Gọi $encode:X\to C$ là phép mã hóa và $decode$ là phép giải mã trên các mã hợp lệ.

Yêu cầu khôi phục:

$$
decode(encode(x))=x\quad\text{với mọi }x\in X
$$

buộc $encode$ đơn ánh, theo lập luận ở phần trước.

Có thể chọn $C=encode(X)$ là tập mã hợp lệ. Khi đó $encode:X\to C$ song ánh và giải mã là hàm nghịch đảo trên $C$.

Nếu nhận mọi chuỗi byte làm đầu vào giải mã, những chuỗi không hợp lệ cần có hành vi được mô tả riêng; chúng không tự là phần tử trong ảnh của phép mã hóa.

### 10.3. Hàm băm hữu hạn và va chạm

Nếu miền đầu vào có nhiều phần tử hơn tập mã băm hữu hạn, hàm băm không thể đơn ánh trên toàn miền. Theo nguyên lý đếm, phải có hai đầu vào khác nhau cùng mã.

Chẳng hạn, 10 đối tượng được gán vào 8 mã thì không thể có mã khác nhau cho mọi đối tượng.

Kết luận này xác lập sự tồn tại của va chạm. Nó chưa xác định cặp nào va chạm hoặc cách tìm cặp đó hiệu quả đến mức nào.

## 11. Kiểm tra trên miền hữu hạn

Giả sử $A,B$ hữu hạn và đã có một hàm hợp lệ $f:A\to B$. Liệt kê mỗi phần tử của $A$ đúng một lần:

```text
image = empty set
injective = true

for x in A:
    y = f(x)
    require y is in B

    if y is already in image:
        injective = false
    add y to image

surjective = (image equals B)
bijective = injective AND surjective
```

Nếu một đầu ra đã xuất hiện ở một đầu vào trước đó, có hai đầu vào phân biệt trùng đầu ra, nên không đơn ánh.

Sau khi duyệt hết, `image` chính là $f(A)$. So sánh với $B$ kiểm tra toàn ánh.

Cần duyệt mỗi đầu vào một lần. Nếu danh sách đầu vào lặp lại cùng một phần tử, việc gặp lại cùng đầu ra không chứng minh có hai đầu vào phân biệt.

Chi phí phụ thuộc việc tính $f$, so sánh phần tử và kiểm tra tập. Nếu các thao tác này có chi phí trung bình hằng số bằng cấu trúc dữ liệu phù hợp, có thể kiểm tra với số thao tác bậc $O(|A|+|B|)$, cùng vùng lưu ảnh theo số đầu ra phân biệt.

Với miền vô hạn, không thể mặc nhiên kết luận bằng cách duyệt một số mẫu hữu hạn. Khi đó cần lập luận tổng quát hoặc những giả thiết cấu trúc thích hợp.

## 12. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Chỉ nhìn công thức mà bỏ miền và tập đích | Cùng công thức có thể đổi tính chất | Ghi đầy đủ $f:A\to B$ |
| Hiểu đơn ánh là mỗi đầu vào có một đầu ra | Đó là điều kiện cơ bản của hàm | Kiểm tra hai đầu vào phân biệt có thể trùng đầu ra không |
| Chứng minh toàn ánh bằng cách chọn $y=f(x)$ | Chưa bắt đầu từ một đích tùy ý | Lấy $y\in B$ tùy ý rồi tìm $x$ |
| Tìm một cặp trùng mà hai đầu vào thực ra bằng nhau | Chưa có phản ví dụ cho đơn ánh | Nêu rõ $x_1\ne x_2$ |
| Tìm giá trị không đạt được nhưng nằm ngoài tập đích | Không liên quan yêu cầu toàn ánh | Chọn $y\in B$ |
| Có công thức nghịch đảo nhưng bỏ điều kiện miền | Có thể không xác định hoặc không khôi phục mọi đầu vào | Kiểm tra hai đẳng thức hợp thành trên đúng miền |
| Dùng số lượng bằng nhau để suy ra mọi hàm đều song ánh | Một hàm cụ thể vẫn có thể gộp đầu vào | Với tập hữu hạn cùng cỡ, cần chứng minh đơn ánh hoặc toàn ánh |
| Áp dụng kết quả hữu hạn cho tập vô hạn | Đơn ánh và toàn ánh có thể tách nhau | Giữ giả thiết hữu hạn của lập luận đếm |

## 13. Bài tập tự kiểm tra

### Bài 1: Hàm cộng một hằng số

Phân loại $f:\mathbb Z\to\mathbb Z$, $f(n)=n+5$.

**Gợi ý đáp án:** song ánh. Hai đầu ra bằng nhau suy ra hai đầu vào bằng nhau. Với $y\in\mathbb Z$ tùy ý, chọn $n=y-5$ để có $f(n)=y$.

### Bài 2: Hàm nhân đôi trên số nguyên

Phân loại $f:\mathbb Z\to\mathbb Z$, $f(n)=2n$.

**Gợi ý đáp án:** đơn ánh nhưng không toàn ánh. Các số lẻ, chẳng hạn 1, không thuộc ảnh. Nếu đổi tập đích thành tập số nguyên chẵn, hàm trở thành song ánh.

### Bài 3: Giá trị tuyệt đối

Phân loại $f:\mathbb Z\to\mathbb N$, $f(n)=|n|$, với $\mathbb N=\{0,1,2,\ldots\}$.

**Gợi ý đáp án:** toàn ánh vì mỗi $k\in\mathbb N$ được tạo bởi đầu vào $n=k$. Không đơn ánh vì $f(1)=f(-1)$.

### Bài 4: Tập hữu hạn cùng kích thước

Một hàm giữa hai tập cùng có 6 phần tử đã được chứng minh đơn ánh. Có cần chứng minh riêng toàn ánh để kết luận song ánh không?

**Gợi ý đáp án:** có thể dùng định lý cho hai tập hữu hạn cùng số phần tử: 6 đầu ra phân biệt phải phủ hết 6 phần tử đích. Do đó hàm toàn ánh và song ánh.

### Bài 5: Bằng chứng khôi phục

Cho $encode:X\to C$ và một hàm $decode:C\to X$ thỏa $decode(encode(x))=x$ với mọi $x\in X$. Hãy chứng minh $encode$ đơn ánh.

**Gợi ý đáp án:** nếu $encode(x_1)=encode(x_2)$, áp dụng $decode$ vào hai vế để được $x_1=x_2$.

## 14. Quy trình phân loại một hàm

Có thể thực hiện theo thứ tự:

1. Ghi đúng miền xác định, tập đích và quy tắc gán.
2. Kiểm tra quy tắc thật sự cho một hàm từ miền vào tập đích.
3. Muốn đơn ánh, bắt đầu từ $f(x_1)=f(x_2)$ hoặc chứng minh đầu vào khác nhau cho đầu ra khác nhau.
4. Muốn toàn ánh, lấy một phần tử đích tùy ý rồi xây dựng đầu vào tương ứng.
5. Muốn bác bỏ, đưa ra đúng cặp trùng hoặc đúng phần tử đích bị bỏ sót.
6. Kết luận song ánh khi cả hai nghĩa vụ đã hoàn tất.
7. Nếu có hàm nghịch đảo, kiểm tra các đẳng thức khôi phục trên đúng miền.

Đơn ánh nói về việc giữ phân biệt giữa các đầu vào. Toàn ánh nói về việc phủ hết tập đích. Song ánh kết hợp hai điều đó thành một phép ghép đôi mà mỗi phần tử đích có đúng một đầu vào tương ứng.