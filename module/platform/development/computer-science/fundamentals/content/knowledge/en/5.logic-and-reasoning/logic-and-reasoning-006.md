# Phủ định biểu thức có lượng từ và tránh nhầm thứ tự lượng từ

Phủ định một phát biểu có lượng từ không đơn giản là thêm chữ “không” vào đầu câu. Chẳng hạn, phủ định của “**Mọi sinh viên đều học ít nhất một môn**” phải là “**Có ít nhất một sinh viên không học môn nào**”. Nó **không** phải là “Không sinh viên nào học môn nào”. Sai khác này có thể khiến ta hiểu nhầm một yêu cầu hệ thống, kiểm tra sai tính đúng đắn của thuật toán hoặc viết truy vấn cơ sở dữ liệu sai.

Trong chương **Logic và suy luận** thuộc học phần **COMPUTER_SCIENCE_FUNDAMENTALS**, bài học này xây dựng cách phủ định chính xác những phát biểu chứa “mọi”, “tồn tại”, “ít nhất một”, “không có”, đặc biệt là những câu có **nhiều lượng từ lồng nhau**. Ta sẽ liên hệ các quy tắc logic với tư duy tính toán, đặc tả chương trình, thuật toán, cấu trúc dữ liệu, hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Nhận diện lượng từ phổ quát \(\forall\), lượng từ tồn tại \(\exists\), vị từ và miền xét.
2. Phủ định một hoặc nhiều lượng từ bằng quy tắc **đổi loại lượng từ, phủ định mệnh đề bên trong**.
3. Giữ đúng **thứ tự và phạm vi** lượng từ khi phủ định; phân biệt phủ định với việc tự ý đổi vị trí lượng từ.
4. Chuyển qua lại giữa câu tiếng Việt, ký hiệu logic và điều kiện trong chương trình.
5. Xác định một **phản ví dụ** để bác bỏ phát biểu phổ quát, hoặc một **nhân chứng** để chứng minh phát biểu tồn tại.
6. Xử lý các trường hợp dễ nhầm: “nếu… thì…”, điều kiện miền, tập rỗng, biến tự do và lượng từ phụ thuộc.
7. Áp dụng tư duy phủ định vào kiểm thử, xác minh thuật toán và truy vấn SQL dùng `EXISTS`/`NOT EXISTS`.

## 2. Vị từ, miền xét và lượng từ

### 2.1. Vị từ là gì?

**Vị từ** (*predicate*) là một phát biểu có chứa biến, chỉ trở thành mệnh đề đúng hoặc sai khi các biến nhận giá trị cụ thể trong một miền đã xác định.

Ví dụ, với miền \(D=\mathbb{Z}\) (các số nguyên), đặt:

\[
P(x):\quad x^2\ge 0.
\]

Khi \(x=3\), \(P(3)\) là đúng. Khi \(x=-2\), \(P(-2)\) cũng đúng. Ta có thể phát biểu tính chất cho cả miền:

\[
\forall x\in\mathbb{Z},\quad x^2\ge 0.
\]

Dấu \(\forall\) đọc là “**với mọi**”; dấu \(\exists\) đọc là “**tồn tại ít nhất một**”.

| Ký hiệu | Cách đọc | Điều kiện để đúng |
|---|---|---|
| \(\forall x\in D,\ P(x)\) | Mọi \(x\) trong \(D\) đều thỏa \(P\) | Không có phần tử nào trong \(D\) làm \(P\) sai |
| \(\exists x\in D,\ P(x)\) | Có ít nhất một \(x\) trong \(D\) thỏa \(P\) | Tìm được một phần tử thuộc \(D\) làm \(P\) đúng |
| \(\neg P\) | Không phải \(P\) | \(P\) sai |
| \(P\land Q\) | \(P\) và \(Q\) | Cả hai đều đúng |
| \(P\lor Q\) | \(P\) hoặc \(Q\) | Ít nhất một đúng; “hoặc” bao hàm |
| \(P\Rightarrow Q\) | Nếu \(P\) thì \(Q\) | Chỉ sai khi \(P\) đúng nhưng \(Q\) sai |

**Miền xét là một phần của ý nghĩa.** Câu \(\exists x,\ x^2=2\) sai nếu \(x\) chỉ được chọn từ các số nguyên, nhưng đúng nếu miền là các số thực. Không thể phủ định hay chứng minh đúng một phát biểu khi chưa làm rõ các biến được chọn từ đâu.

### 2.2. Một và nhiều lượng từ

Với một biến:

\[
A:\quad \forall x\in\mathbb{Z},\quad x+0=x.
\]

Với hai biến:

\[
B:\quad \forall x\in\mathbb{Z}\ \exists y\in\mathbb{Z},\quad x+y=0.
\]

Ở \(B\), ý nghĩa là: “Với **mỗi** số nguyên \(x\), ta có thể chọn **một** số nguyên \(y\) sao cho \(x+y=0\).” Giá trị \(y\) có thể **phụ thuộc vào \(x\)**; cụ thể chọn \(y=-x\).

Trong khi đó:

\[
C:\quad \exists y\in\mathbb{Z}\ \forall x\in\mathbb{Z},\quad x+y=0
\]

đòi **một giá trị \(y\) duy nhất** thỏa cho mọi \(x\). Điều này sai vì cùng một \(y\) không thể đồng thời là \(0\) khi \(x=0\) và \(-1\) khi \(x=1\).

Cùng một vị từ \(x+y=0\) và cùng hai loại lượng từ, nhưng **thứ tự khác** khiến \(B\) đúng, \(C\) sai.

### 2.3. Phạm vi của lượng từ

Trong biểu thức:

\[
\forall x\in D,\quad \bigl(P(x)\Rightarrow\exists y\in E,\ R(x,y)\bigr),
\]

lượng từ \(\forall x\) chi phối toàn bộ phần trong ngoặc; lượng từ \(\exists y\) chỉ chi phối \(R(x,y)\). Khi dịch sang lời nói, ta cần giữ nguyên phạm vi này.

Các biến được một lượng từ chi phối gọi là **biến bị ràng buộc** (*bound variables*). Biến xuất hiện ngoài phạm vi mọi lượng từ tương ứng là **biến tự do** (*free variables*). Một công thức có biến tự do thường chưa có một giá trị chân lý độc lập cho đến khi xác định giá trị các biến đó.

## 3. Quy tắc phủ định một lượng từ

Hai quy tắc cốt lõi là:

\[
\boxed{\neg\bigl(\forall x\in D,\ P(x)\bigr)
\ \equiv\ \exists x\in D,\ \neg P(x)}
\]

\[
\boxed{\neg\bigl(\exists x\in D,\ P(x)\bigr)
\ \equiv\ \forall x\in D,\ \neg P(x)}
\]

Ký hiệu \(\equiv\) nghĩa là **tương đương logic**: hai công thức có cùng giá trị đúng/sai trong mọi cách diễn giải hợp lệ.

### 3.1. Vì sao phủ định “mọi” thành “tồn tại”?

Giả sử câu:

> Mọi tệp trong thư mục đều có quyền đọc.

Đặt \(P(f)\) là “tệp \(f\) có quyền đọc”, miền \(F\) là các tệp trong thư mục:

\[
\forall f\in F,\ P(f).
\]

Để chứng minh câu ấy **sai**, chỉ cần tìm **một tệp** không có quyền đọc. Vì vậy:

\[
\neg(\forall f\in F,\ P(f))
\equiv \exists f\in F,\ \neg P(f).
\]

Phủ định là “**Có ít nhất một tệp không có quyền đọc**”, không phải “**Mọi tệp đều không có quyền đọc**”.

### 3.2. Vì sao phủ định “tồn tại” thành “mọi”?

Giả sử câu:

> Có ít nhất một máy chủ đang lỗi.

Đặt \(E(s)\) là “máy chủ \(s\) đang lỗi”:

\[
\exists s\in S,\ E(s).
\]

Để bác bỏ, ta phải khẳng định **không một máy chủ nào** đang lỗi:

\[
\neg(\exists s\in S,\ E(s))
\equiv \forall s\in S,\ \neg E(s).
\]

Đây là “**Mọi máy chủ đều không lỗi**”, tương đương “**Không có máy chủ nào đang lỗi**”.

### 3.3. Bảng dịch nhanh

| Phát biểu | Phủ định chính xác |
|---|---|
| Mọi bản ghi đều hợp lệ. | Có ít nhất một bản ghi không hợp lệ. |
| Có một tài khoản đang bị khóa. | Mọi tài khoản đều không bị khóa. |
| Không có truy vấn nào thất bại. | Có ít nhất một truy vấn thất bại. |
| Ít nhất một bài kiểm thử thành công. | Không có bài kiểm thử nào thành công. |
| Mọi kết nối đều mã hóa. | Tồn tại một kết nối không mã hóa. |
| Có người đạt điểm tối đa. | Không ai đạt điểm tối đa. |

**Mẹo kiểm tra:** Muốn bác bỏ “tất cả”, chỉ cần **một phản ví dụ**. Muốn bác bỏ “có ít nhất một”, phải loại trừ **mọi khả năng**.

## 4. Phủ định nhiều lượng từ: đổi loại, giữ thứ tự

Với biểu thức có nhiều lượng từ, phủ định đi **từ ngoài vào trong**, đổi \(\forall\leftrightarrow\exists\), rồi phủ định vị từ cuối cùng. **Không đảo vị trí của các biến hoặc thứ tự lượng từ.**

\[
\neg\Bigl(\forall x\in X\ \exists y\in Y,\ P(x,y)\Bigr)
\equiv
\exists x\in X\ \forall y\in Y,\ \neg P(x,y).
\]

Và:

\[
\neg\Bigl(\exists x\in X\ \forall y\in Y,\ P(x,y)\Bigr)
\equiv
\forall x\in X\ \exists y\in Y,\ \neg P(x,y).
\]

Lưu ý vế phải vẫn liệt kê **\(x\) trước \(y\)**. Chỉ có **loại lượng từ** đã đổi.

### 4.1. Bốn cấu trúc hai lượng từ

| Phát biểu ban đầu | Phủ định tương đương |
|---|---|
| \(\forall x\,\forall y\,P(x,y)\) | \(\exists x\,\exists y\,\neg P(x,y)\) |
| \(\forall x\,\exists y\,P(x,y)\) | \(\exists x\,\forall y\,\neg P(x,y)\) |
| \(\exists x\,\forall y\,P(x,y)\) | \(\forall x\,\exists y\,\neg P(x,y)\) |
| \(\exists x\,\exists y\,P(x,y)\) | \(\forall x\,\forall y\,\neg P(x,y)\) |

Các bảng trên giả định miền xét được giữ nguyên khi phủ định. Nếu hai biến thuộc hai miền khác nhau, tiếp tục giữ đúng miền của từng biến.

### 4.2. Ví dụ lớp học: “mỗi sinh viên học một môn”

Đặt:

- \(S\): tập sinh viên.
- \(C\): tập môn học.
- \(H(s,c)\): “sinh viên \(s\) có học môn \(c\)”.

Phát biểu:

\[
A:\quad \forall s\in S\ \exists c\in C,\ H(s,c).
\]

Nghĩa là **mỗi sinh viên đều học ít nhất một môn**, nhưng không cần cùng một môn.

Phủ định:

\[
\neg A:\quad \exists s\in S\ \forall c\in C,\ \neg H(s,c).
\]

Nghĩa là **có một sinh viên không học bất kỳ môn nào**.

Sai lầm thường gặp là viết:

\[
\forall s\in S\ \forall c\in C,\ \neg H(s,c).
\]

Công thức sai này nói “không sinh viên nào học môn nào”, mạnh hơn rất nhiều so với điều đủ để phủ định \(A\).

### 4.3. Ví dụ hệ thống: “một bộ giám sát quan sát mọi máy chủ”

Đặt \(M\) là tập bộ giám sát, \(S\) là tập máy chủ, \(G(m,s)\) là “\(m\) giám sát \(s\)”.

\[
B:\quad \exists m\in M\ \forall s\in S,\ G(m,s).
\]

Nghĩa là “có một bộ giám sát theo dõi được **tất cả** máy chủ”.

Phủ định:

\[
\neg B:\quad \forall m\in M\ \exists s\in S,\ \neg G(m,s).
\]

Nghĩa là “**với mỗi** bộ giám sát, có **ít nhất một** máy chủ nó không theo dõi được”. Máy chủ bị bỏ sót **có thể khác nhau** giữa các bộ giám sát.

Không được thay bằng “có một máy chủ mà mọi bộ giám sát đều không theo dõi được”, tức \(\exists s\forall m\,\neg G(m,s)\). Phát biểu này mạnh hơn và có thể sai dù \(B\) sai.

### 4.4. Ba lượng từ và thứ tự phụ thuộc

Xét:

\[
A:\quad \forall x\in X\ \exists y\in Y\ \forall z\in Z,\ P(x,y,z).
\]

Phủ định từng bước:

\[
\begin{aligned}
\neg A
&\equiv \exists x\in X\ \neg\bigl(\exists y\in Y\ \forall z\in Z,\ P(x,y,z)\bigr)\\
&\equiv \exists x\in X\ \forall y\in Y\ \neg\bigl(\forall z\in Z,\ P(x,y,z)\bigr)\\
&\equiv \exists x\in X\ \forall y\in Y\ \exists z\in Z,\ \neg P(x,y,z).
\end{aligned}
\]

Cách đọc: “**Có một \(x\)** sao cho **với mọi \(y\)** đều có **một \(z\)** khiến \(P(x,y,z)\) sai.” \(z\) có thể được chọn tùy theo \(x,y\) đã xuất hiện trước nó.

Ví dụ về kiểm thử: “Với mọi cấu hình \(x\), tồn tại một bản sửa \(y\) hoạt động đúng trên mọi bộ dữ liệu \(z\)”. Phủ định là “Tồn tại một cấu hình \(x\) mà với bất kỳ bản sửa \(y\) nào cũng tìm được ít nhất một bộ dữ liệu \(z\) khiến bản sửa đó thất bại.”

## 5. Vì sao không được tự ý đổi thứ tự lượng từ?

So sánh hai phát biểu:

\[
A:\quad \forall x\in X\ \exists y\in Y,\ P(x,y)
\]

\[
B:\quad \exists y\in Y\ \forall x\in X,\ P(x,y).
\]

- Với \(A\), ta được chọn \(y\) **sau khi biết** \(x\): mỗi \(x\) có thể có \(y\) riêng.
- Với \(B\), phải chọn **một \(y\) cố định từ trước** để dùng cho mọi \(x\).

### 5.1. Phản ví dụ số nguyên

Chọn \(X=Y=\mathbb{Z}\) và \(P(x,y)\) là \(x+y=0\).

\[
\forall x\in\mathbb{Z}\ \exists y\in\mathbb{Z},\ x+y=0
\]

là **đúng** vì với mỗi \(x\), ta chọn \(y=-x\).

Nhưng:

\[
\exists y\in\mathbb{Z}\ \forall x\in\mathbb{Z},\ x+y=0
\]

là **sai**: nếu \(x=0\) thì phải chọn \(y=0\); nếu \(x=1\) thì phải chọn \(y=-1\). Không có một giá trị \(y\) thỏa cho cả hai.

Vì vậy:

\[
\forall x\exists y\,P(x,y)
\quad\not\equiv\quad
\exists y\forall x\,P(x,y).
\]

### 5.2. Hai loại cam kết khác nhau

| Dạng | Ý nghĩa | Ví dụ |
|---|---|---|
| \(\forall x\exists y\,P(x,y)\) | Mỗi yêu cầu có thể có một cách xử lý riêng | Mỗi lỗi mạng có ít nhất một biện pháp khắc phục |
| \(\exists y\forall x\,P(x,y)\) | Một cách xử lý chung cho mọi yêu cầu | Có một biện pháp khắc phục được mọi lỗi mạng |
| \(\forall s\exists c\,H(s,c)\) | Mỗi sinh viên học một môn nào đó | Các sinh viên có thể chọn môn khác nhau |
| \(\exists c\forall s\,H(s,c)\) | Có một môn mọi sinh viên đều học | Cùng một môn cho cả lớp |

Khi các miền liên quan không rỗng, một lời giải chung kiểu \(\exists y\forall x\) cho phép suy ra lời giải riêng cho từng \(x\), nhưng chiều ngược lại **không đúng nói chung**.

### 5.3. Hình dung như một trò chơi lựa chọn

Với \(\forall x\exists y\,P(x,y)\), người đối diện đưa ra \(x\) trước; sau đó ta được chọn \(y\) để đáp lại. Với \(\exists y\forall x\,P(x,y)\), ta phải công bố \(y\) trước khi đối diện chọn \(x\).

~~~text
Mỗi x có một y                  Một y cho tất cả x
────────────────────           ─────────────────────
Đối phương chọn x              Ta chọn y
        ↓                              ↓
Ta chọn y theo x                Đối phương chọn x bất kỳ
        ↓                              ↓
Kiểm tra P(x, y)                Kiểm tra P(x, y)
~~~

Thứ tự này diễn tả **sự phụ thuộc của nhân chứng** (*witness dependency*). Khi phủ định, ta thay ai cần đưa phản ví dụ, nhưng **không đổi thời điểm chọn biến** trong công thức đã được chuyển đổi.

### 5.4. Những lượng từ nào được đổi thứ tự an toàn?

Với cùng một phạm vi miền và không có vấn đề phạm vi biến:

\[
\forall x\,\forall y\,P(x,y)
\equiv \forall y\,\forall x\,P(x,y),
\]

\[
\exists x\,\exists y\,P(x,y)
\equiv \exists y\,\exists x\,P(x,y).
\]

Hai lượng từ **cùng loại** có thể giao hoán theo điều kiện thông thường. Hai lượng từ **khác loại** không được hoán đổi nếu chưa chứng minh được sự tương đương trong bài toán cụ thể.

Khi đổi tên biến, phải tránh **bắt nhầm biến** (*variable capture*). Ví dụ, thay \(x\) bằng \(y\) trong phạm vi một \(\exists y\) có thể làm thay đổi ý nghĩa vì biến tự do vô tình trở thành biến bị ràng buộc. Phủ định theo các quy tắc trên không yêu cầu đổi tên biến và không được làm thay đổi phạm vi của chúng.

## 6. Phủ định vị từ bên trong: kéo dấu “không” đến đúng chỗ

Đổi \(\forall\) thành \(\exists\) mới chỉ là **một nửa** công việc. Phải tiếp tục phủ định **toàn bộ mệnh đề trong phạm vi** cho đến khi đạt những vị từ cơ bản.

### 6.1. Luật De Morgan

\[
\neg(P\land Q)\equiv \neg P\lor\neg Q,
\]

\[
\neg(P\lor Q)\equiv \neg P\land\neg Q.
\]

Ví dụ:

> Mọi giao dịch đều có mã và có thời điểm tạo.

\[
\forall t\in T,\ \bigl(Code(t)\land Time(t)\bigr).
\]

Phủ định:

\[
\exists t\in T,\ \bigl(\neg Code(t)\lor\neg Time(t)\bigr).
\]

Đọc là “Có một giao dịch **thiếu mã hoặc thiếu thời điểm tạo, hoặc thiếu cả hai**”. Phủ định **không** đòi giao dịch ấy đồng thời thiếu cả mã **và** thời điểm.

### 6.2. Phủ định mệnh đề kéo theo

Với “nếu \(P\) thì \(Q\)”:

\[
P\Rightarrow Q\equiv \neg P\lor Q.
\]

Do đó:

\[
\boxed{\neg(P\Rightarrow Q)\equiv P\land\neg Q.}
\]

**Một mệnh đề kéo theo bị bác bỏ bằng trường hợp tiền đề đúng nhưng kết luận sai.**

Ví dụ đặc tả:

> Với mọi yêu cầu, nếu dữ liệu đầu vào hợp lệ thì hệ thống trả kết quả đúng.

Đặt \(V(r)\) là “yêu cầu \(r\) hợp lệ” và \(C(r)\) là “hệ thống trả kết quả đúng cho \(r\)”:

\[
\forall r\in R,\ \bigl(V(r)\Rightarrow C(r)\bigr).
\]

Phủ định:

\[
\exists r\in R,\ \bigl(V(r)\land\neg C(r)\bigr).
\]

Ta phải tìm **một yêu cầu hợp lệ** nhưng hệ thống **không xử lý đúng**. Tìm một yêu cầu không hợp lệ chưa đủ bác bỏ cam kết, vì tiền đề “hợp lệ” vốn không thỏa ở trường hợp đó.

Đây là điểm mấu chốt khi viết bộ kiểm thử tính đúng đắn: **phản ví dụ phải nằm trong miền mà đặc tả cam kết kết quả**.

### 6.3. Phủ định điều kiện so sánh

Với các giá trị trong miền có thứ tự toàn phần thông thường, chẳng hạn số nguyên hoặc số thực toán học, ta có:

| Điều kiện | Phủ định |
|---|---|
| \(x<y\) | \(x\ge y\) |
| \(x\le y\) | \(x>y\) |
| \(x=y\) | \(x\ne y\) |
| \(x\ne y\) | \(x=y\) |
| \(a\le x\le b\) | \(x<a\lor x>b\) |
| \(x<a\lor x>b\) | \(a\le x\le b\) |

**Điều kiện cần nhớ:** Với số dấu phẩy động có `NaN`, phép so sánh số học không tạo thành thứ tự toàn phần như số thực toán học. Ví dụ, `not (nan < 2)` là `True` trong Python nhưng `nan >= 2` là `False`. Vì vậy chỉ thay `not(x<y)` bằng `x>=y` khi đã bảo đảm miền không chứa giá trị đặc biệt phá tính chất so sánh. Trong SQL, `NULL` tạo ra logic ba giá trị, nên các phép phủ định theo logic hai giá trị cần xét riêng.

### 6.4. Giới hạn miền bằng điều kiện: \(\forall\) đi với kéo theo, \(\exists\) đi với hội

Nếu lượng từ chạy trên miền tổng quát \(U\), nhưng ta chỉ muốn nói tới các phần tử thỏa điều kiện \(D(x)\), ta thường viết:

\[
\forall x\in U,\quad D(x)\Rightarrow P(x).
\]

Nghĩa là: “Tất cả **những \(x\) thỏa \(D\)** đều có \(P\).”

Phủ định:

\[
\exists x\in U,\quad D(x)\land\neg P(x).
\]

Tương đương:

\[
\neg(\forall x\in D,\ P(x))
\equiv \exists x\in D,\ \neg P(x).
\]

Tương tự:

\[
\exists x\in U,\quad D(x)\land P(x)
\]

nghĩa là tồn tại một phần tử **vừa thuộc nhóm \(D\), vừa có \(P\)**. Phủ định:

\[
\forall x\in U,\quad D(x)\Rightarrow\neg P(x).
\]

**Sai lầm rất phổ biến:** Diễn đạt “Mọi sinh viên đều có email” bằng \(\forall x,\ Student(x)\land Email(x)\). Công thức này đòi **mọi đối tượng trong vũ trụ** vừa là sinh viên vừa có email. Công thức đúng thường là:

\[
\forall x,\ Student(x)\Rightarrow Email(x).
\]

Phủ định phải là:

\[
\exists x,\ Student(x)\land\neg Email(x).
\]

## 7. Câu tiếng Việt nào dễ đọc nhầm?

Ngôn ngữ tự nhiên đôi khi mơ hồ về người chọn trước, miền xét và ý nghĩa của chữ “một”. Hãy diễn dịch các câu thành lượng từ **trước khi phủ định**.

| Câu ban đầu | Công thức | Phủ định bằng lời |
|---|---|---|
| Ai cũng có ít nhất một người bạn. | \(\forall x\exists y\,Friend(x,y)\) | Có người không có bất kỳ người bạn nào. |
| Có một người là bạn của tất cả mọi người. | \(\exists y\forall x\,Friend(x,y)\) | Với mỗi người \(y\), có ít nhất một người \(x\) không là bạn của \(y\). |
| Mọi máy đều chạy ít nhất một dịch vụ. | \(\forall m\exists d\,Run(m,d)\) | Có một máy không chạy dịch vụ nào. |
| Có dịch vụ chạy trên mọi máy. | \(\exists d\forall m\,Run(m,d)\) | Mỗi dịch vụ đều có một máy không chạy dịch vụ ấy. |
| Không ai truy cập được mọi tài liệu. | \(\neg\exists u\forall d\,Access(u,d)\) | Có người truy cập được tất cả tài liệu. |
| Mọi yêu cầu hợp lệ đều được chấp nhận. | \(\forall r(V(r)\Rightarrow A(r))\) | Có yêu cầu hợp lệ bị từ chối. |

Khi viết câu “Mọi người có một mã xác thực”, có ít nhất hai ý có thể xảy ra:

- \(\forall u\exists k\,Code(u,k)\): mỗi người có **một mã nào đó**; mã có thể khác nhau.
- \(\exists k\forall u\,Code(u,k)\): tồn tại **một mã chung** cho tất cả.

Trong đặc tả hệ thống, cần hỏi rõ “mã riêng của từng người” hay “mã dùng chung” thay vì suy đoán từ câu không đủ chặt chẽ.

### 7.1. “Không phải tất cả” khác “tất cả đều không”

Nếu lớp có 10 sinh viên, 9 người đã nộp bài và 1 người chưa nộp:

- “**Không phải mọi sinh viên đều đã nộp**” là đúng: \(\neg\forall s\,Submitted(s)\).
- “**Mọi sinh viên đều chưa nộp**” là sai: \(\forall s\,\neg Submitted(s)\).

Hai câu này thường bị đánh đồng khi dùng “không” đặt sai vị trí trong tiếng Việt. Có thể diễn đạt phủ định một cách an toàn bằng **“Có ít nhất một…”**.

### 7.2. “Không tồn tại người giỏi mọi môn” khác “tồn tại người kém mọi môn”

Đặt \(Good(s,c)\) là “sinh viên \(s\) giỏi môn \(c\)”:

\[
\neg\exists s\ \forall c,\ Good(s,c)
\equiv \forall s\ \exists c,\ \neg Good(s,c).
\]

Nghĩa là: “**Mỗi sinh viên đều có ít nhất một môn không giỏi**.” Không thể kết luận \(\exists s\forall c\,\neg Good(s,c)\), tức “có một sinh viên không giỏi môn nào”.

Bài toán chỉ cần mỗi người có **một điểm yếu riêng**, không cần một người yếu ở mọi môn.

## 8. Tập rỗng và ý nghĩa “đúng một cách hiển nhiên”

Trên miền rỗng \(D=\varnothing\):

\[
\forall x\in\varnothing,\ P(x)\quad\text{là đúng},
\]

\[
\exists x\in\varnothing,\ P(x)\quad\text{là sai}.
\]

Phát biểu phổ quát đúng vì **không có phản ví dụ**. Điều này gọi là *vacuous truth* (đúng theo nghĩa không có trường hợp vi phạm). Phát biểu tồn tại sai vì không thể chọn một nhân chứng từ miền rỗng.

**Ví dụ:** Hệ thống chưa có người dùng nào. Câu “Mọi người dùng đều đã xác thực hai bước” có thể đúng theo cách diễn giải logic mặc dù chưa có ai đăng nhập. Câu “Có ít nhất một người dùng đã xác thực hai bước” là sai.

### 8.1. Trường hợp nhiều lượng từ với miền rỗng

Gọi \(X=\varnothing\), \(Y=\varnothing\) hoặc \(Y\) không rỗng:

| Công thức | Khi \(X=\varnothing\) | Khi \(X\ne\varnothing,\ Y=\varnothing\) |
|---|---|---|
| \(\forall x\in X\exists y\in Y\,P(x,y)\) | Đúng | Sai |
| \(\exists x\in X\forall y\in Y\,P(x,y)\) | Sai | Đúng |
| \(\exists y\in Y\forall x\in X\,P(x,y)\) | Đúng **nếu \(Y\) không rỗng** | Sai |
| \(\forall y\in Y\exists x\in X\,P(x,y)\) | Đúng **nếu \(Y\) rỗng**, ngược lại sai | Đúng |

Bảng cho thấy việc thay đổi thứ tự \(\forall\) và \(\exists\) có thể ảnh hưởng cả những trường hợp không có phần tử. Những yêu cầu như “mọi học viên có một bài kiểm tra” cần nêu rõ: nếu không có học viên thì điều kiện được chấp nhận là đúng hay cần thêm yêu cầu **ít nhất một học viên tồn tại**?

Nếu muốn ràng buộc cả hai, hãy viết thêm điều kiện tồn tại rõ ràng, ví dụ:

\[
(\exists s\in S,\ \top)\ \land\
\bigl(\forall s\in S\ \exists c\in C,\ H(s,c)\bigr).
\]

Ở đây \(\top\) là mệnh đề luôn đúng; thành phần thứ nhất nói \(S\) **không rỗng**. Cách viết này không để một yêu cầu nghiệp vụ về số lượng bị che khuất bởi chân lý trên tập rỗng.

## 9. Quy trình phủ định chính xác từng bước

Khi gặp một phát biểu nhiều lớp, làm theo quy trình sau:

1. **Xác định miền** của mọi biến, bao gồm cả các điều kiện giới hạn trong câu.
2. **Đánh dấu phạm vi** của từng \(\forall\) và \(\exists\) bằng dấu ngoặc.
3. **Viết công thức gốc trước**: có ngoặc, không đoán ý nghĩa phủ định bằng trực giác.
4. **Đặt \(\neg\)** bên ngoài toàn bộ công thức cần phủ định.
5. **Đưa \(\neg\) vào trong**, mỗi khi vượt qua một lượng từ thì đổi \(\forall\leftrightarrow\exists\), giữ nguyên vị trí của biến.
6. **Phủ định vị từ/điều kiện cuối cùng** bằng De Morgan và \(\neg(P\Rightarrow Q)\equiv P\land\neg Q\).
7. **Đọc lại thành tiếng Việt**, đặt cụm “mỗi”, “ít nhất một” và “không” đúng chỗ.
8. **Tìm tình huống cụ thể** khiến công thức gốc sai và công thức phủ định đúng; dùng các miền nhỏ để tự kiểm tra.

Ví dụ:

\[
A=\forall u\in U\,\exists r\in R\,\bigl(Authorized(u,r)\land Active(r)\bigr).
\]

Thực hiện:

\[
\begin{aligned}
\neg A
&=\neg\forall u\ \exists r\,\bigl(Authorized(u,r)\land Active(r)\bigr)\\
&\equiv\exists u\ \neg\exists r\,\bigl(Authorized(u,r)\land Active(r)\bigr)\\
&\equiv\exists u\ \forall r\,\neg\bigl(Authorized(u,r)\land Active(r)\bigr)\\
&\equiv\exists u\ \forall r\,\bigl(\neg Authorized(u,r)\lor\neg Active(r)\bigr).
\end{aligned}
\]

Đọc: “Có **một người dùng** mà **với mọi vai trò**, vai trò đó **không được cấp cho người dùng ấy hoặc không còn hoạt động**”. Điều này mô tả đúng một người dùng không có vai trò nào **vừa được cấp vừa còn hoạt động**.

Không thể thay `hoặc` bằng `và` ở dòng cuối: một vai trò không hợp lệ vì **một trong hai** điều kiện bị thiếu là đủ.

## 10. Ánh xạ lượng từ vào chương trình: `all` và `any` trong Python

Khi các miền đều **hữu hạn** và có thể duyệt, ta có thể kiểm tra lượng từ bằng các hàm:

- `all(P(x) for x in X)` tương ứng \(\forall x\in X,\ P(x)\).
- `any(P(x) for x in X)` tương ứng \(\exists x\in X,\ P(x)\).

Hàm `all` trả `True` nếu không có phần tử nào làm điều kiện sai; hàm `any` trả `True` nếu tìm được một phần tử làm điều kiện đúng.

### 10.1. Giữ nguyên thứ tự vòng lặp lồng nhau

~~~python
students = ["An", "Binh"]
courses = ["CS", "Math"]
enrolled = {
    ("An", "CS"),
    ("Binh", "Math"),
}

def learns(student: str, course: str) -> bool:
    return (student, course) in enrolled

# A: Mỗi sinh viên có ít nhất một môn học.
A = all(
    any(learns(s, c) for c in courses)
    for s in students
)

# ¬A: Có sinh viên không học bất cứ môn nào.
not_A = any(
    all(not learns(s, c) for c in courses)
    for s in students
)

# B: Có một môn mà tất cả sinh viên đều học.
B = any(
    all(learns(s, c) for s in students)
    for c in courses
)

# ¬B: Với mỗi môn đều có sinh viên không học môn đó.
not_B = all(
    any(not learns(s, c) for s in students)
    for c in courses
)

print(A, not_A)  # True False
print(B, not_B)  # False True

assert (not A) == not_A
assert (not B) == not_B
~~~

Để dịch biểu thức \(\forall s\exists c\), ta đặt vòng duyệt **sinh viên** ở ngoài (`all`) và vòng duyệt **môn học** ở trong (`any`). Muốn phủ định, ta đổi `all` ↔ `any` ở **cùng vị trí**, đồng thời phủ định điều kiện bên trong.

Đừng đặt `courses` ở vòng ngoài vì như vậy sẽ đổi ý nghĩa của “mỗi sinh viên có một môn” sang “mỗi môn có một sinh viên”, vốn là yêu cầu khác.

### 10.2. Phủ định dạng tổng quát

~~~python
from collections.abc import Callable, Iterable
from typing import TypeVar

X = TypeVar("X")
Y = TypeVar("Y")


def every_x_has_y(xs: Iterable[X], ys: list[Y],
                  predicate: Callable[[X, Y], bool]) -> bool:
    return all(any(predicate(x, y) for y in ys) for x in xs)


def exists_x_without_any_y(xs: Iterable[X], ys: list[Y],
                           predicate: Callable[[X, Y], bool]) -> bool:
    return any(all(not predicate(x, y) for y in ys) for x in xs)


xs = [0, 1, 2]
ys = [0, 1, 2]
relation = lambda x, y: x == y

a = every_x_has_y(xs, ys, relation)
not_a = exists_x_without_any_y(xs, ys, relation)
print(a, not_a)     # True False
assert a == (not not_a)
~~~

Đoạn mã chỉ chứng minh sự tương ứng khi ta dùng những miền đã được duyệt chính xác; không thể dùng danh sách hữu hạn mẫu để kết luận một phát biểu trên **toàn bộ tập số nguyên** hay **toàn bộ số thực**. Ngoài ra, mọi lần đánh giá vị từ cần xác định, không gây ngoại lệ ngoài hợp đồng hoặc làm thay đổi trạng thái theo cách khiến các lần kiểm tra không còn tương đương.

### 10.3. Vì sao `all([])` là True còn `any([])` là False?

~~~python
print(all([]))   # True
print(any([]))   # False
~~~

Đúng như trường hợp miền rỗng trong logic: phát biểu phổ quát không có phản ví dụ; phát biểu tồn tại không có nhân chứng. Đây là lý do một bộ kiểm thử có thể vượt qua điều kiện “mọi kết quả đều đúng” khi **không hề chạy ca kiểm thử nào**. Muốn bảo đảm có kiểm thử thật, cần thêm điều kiện “số ca kiểm thử > 0” vào đặc tả.

## 11. Liên hệ với kiểm thử và chứng minh chương trình

### 11.1. Tính đúng đắn dưới dạng lượng từ

Một đặc tả cơ bản cho hàm `solve` có thể viết:

\[
\forall x\in I,\quad Valid(x)\Rightarrow Correct(x,solve(x)).
\]

Nếu miền \(I\) đã được định nghĩa chỉ chứa đầu vào hợp lệ, có thể viết ngắn:

\[
\forall x\in I,\quad Correct(x,solve(x)).
\]

Phủ định là:

\[
\exists x\in I,\quad \neg Correct(x,solve(x)).
\]

Nghĩa là có **một đầu vào hợp lệ** làm chương trình sai. Nếu tính đúng đắn còn yêu cầu chương trình phải **kết thúc**, vị từ `Correct` cần bao gồm cả điều kiện kết thúc; không thể tự động giả định `solve(x)` trả được kết quả với mọi \(x\).

**Kết nối quan trọng:** một ca kiểm thử thất bại có thể cung cấp **phản ví dụ** đủ để bác bỏ phát biểu “đúng với mọi đầu vào hợp lệ”. Nhưng một triệu ca kiểm thử thành công vẫn chưa chứng minh phát biểu phổ quát trên miền vô hạn, trừ khi có thêm lập luận bao phủ toàn bộ miền hoặc chứng minh hình thức.

### 11.2. Phân biệt tồn tại lời giải với một lời giải dùng chung

Bài toán phân công có thể cam kết:

\[
\forall t\in Tasks\ \exists w\in Workers,\ CanDo(w,t).
\]

Nghĩa là **mỗi tác vụ có ít nhất một người làm được**. Điều đó **không** khẳng định có một người làm được mọi tác vụ:

\[
\exists w\in Workers\ \forall t\in Tasks,\ CanDo(w,t).
\]

Nếu viết thuật toán phân công với giả định thứ hai trong khi đặc tả chỉ bảo đảm điều thứ nhất, thuật toán có thể thất bại dù tất cả tác vụ đều có người phù hợp.

### 11.3. Chiến lược chứng minh theo loại lượng từ

| Mục tiêu cần chứng minh | Cách tiếp cận |
|---|---|
| \(\forall x\,P(x)\) | Chọn \(x\) tùy ý rồi chứng minh \(P(x)\) |
| \(\exists x\,P(x)\) | Đưa ra một \(x\) cụ thể và kiểm tra \(P(x)\) |
| \(\forall x\exists y\,P(x,y)\) | Với \(x\) tùy ý, xây dựng \(y\) có thể phụ thuộc vào \(x\) |
| \(\exists y\forall x\,P(x,y)\) | Đưa ra **một \(y\) cố định**, rồi chứng minh với mọi \(x\) |
| \(\neg\forall x\,P(x)\) | Tìm một phản ví dụ \(x\) làm \(P(x)\) sai |
| \(\neg\exists x\,P(x)\) | Chứng minh mọi \(x\) đều không thỏa \(P(x)\) |

Ví dụ:

\[
\forall n\in\mathbb{Z}\ \exists m\in\mathbb{Z},\quad m>n.
\]

Chứng minh: lấy \(n\) tùy ý, chọn \(m=n+1\). Phủ định là:

\[
\exists n\in\mathbb{Z}\ \forall m\in\mathbb{Z},\quad m\le n,
\]

nghĩa là “tồn tại một số nguyên lớn nhất”. Nó sai; với bất kỳ \(n\), có số nguyên \(n+1\) lớn hơn.

**Cẩn thận:** Chọn một vài giá trị \(n=1,2,3\) rồi tìm \(m\) không phải chứng minh cho **mọi** số nguyên. Phải nêu một quy tắc chung như \(m=n+1\).

## 12. Lượng từ trong SQL và truy vấn cơ sở dữ liệu

SQL thường diễn đạt điều kiện tồn tại bằng `EXISTS` và không tồn tại bằng `NOT EXISTS`.

Giả sử có hai bảng:

- `students(student_id, name)`: tập sinh viên \(S\).
- `enrollments(student_id, course_id)`: các lượt đăng ký môn học.

Phát biểu cần kiểm tra:

\[
\forall s\in S\ \exists c,\ Enrolled(s,c).
\]

Nghĩa là “mọi sinh viên đều có ít nhất một bản ghi đăng ký môn”.

### 12.1. Tìm phản ví dụ thay vì cố kiểm tra trực tiếp “mọi”

Phủ định là:

\[
\exists s\in S\ \forall c,\ \neg Enrolled(s,c),
\]

nghĩa là “có một sinh viên không đăng ký môn nào”. SQL tìm **tất cả** sinh viên vi phạm:

~~~sql
SELECT s.student_id, s.name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
);
~~~

Nếu truy vấn không trả dòng nào, phát biểu “mọi sinh viên có ít nhất một đăng ký” **đúng trong dữ liệu được xét**, với điều kiện khóa/quan hệ được thiết kế hợp lệ. Nếu trả dòng, mỗi dòng là một **phản ví dụ**.

Đây chính là biến đổi:

\[
\neg\forall s\exists c\,Enrolled(s,c)
\equiv \exists s\forall c\,\neg Enrolled(s,c).
\]

Khi bảng `students` rỗng, truy vấn trả rỗng; mệnh đề phổ quát là đúng theo nghĩa trên tập rỗng. Nếu nghiệp vụ bắt buộc có ít nhất một sinh viên, cần kiểm tra riêng.

### 12.2. Một người học tất cả các môn

Giả sử thêm bảng `courses(course_id)`. Để tìm sinh viên học **mọi môn** trong bảng `courses`, có thể dùng hai lớp `NOT EXISTS`:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM courses AS c
    WHERE NOT EXISTS (
        SELECT 1
        FROM enrollments AS e
        WHERE e.student_id = s.student_id
          AND e.course_id = c.course_id
    )
);
~~~

Cách đọc: “Chọn sinh viên \(s\) sao cho **không tồn tại** môn \(c\) mà **không tồn tại** bản ghi \(e\) chứng tỏ \(s\) học \(c\).” Đây là cách biểu diễn \(\exists s\forall c\,Enrolled(s,c)\) theo từng sinh viên được chọn.

Nếu bảng `courses` rỗng, **mọi sinh viên** đều thỏa “đã học tất cả môn trong bảng” theo logic trên tập rỗng. Cần cân nhắc liệu điều đó có phù hợp yêu cầu nghiệp vụ.

### 12.3. Khác biệt với logic hai giá trị

SQL có ngữ nghĩa `NULL` và ba giá trị logic: `TRUE`, `FALSE`, `UNKNOWN`. Vì vậy, phép đổi:

~~~sql
NOT (x < 5)
~~~

không tương đương với “`x >= 5` hoặc `x IS NULL`” ở tất cả các ngữ cảnh biểu thức; khi `x` là `NULL`, cả `NOT (x < 5)` và `x >= 5` đều cho `UNKNOWN` chứ không phải `TRUE`.

Ngoài ra, `NOT IN (subquery)` có thể có hành vi bất ngờ nếu tập con chứa `NULL`. Khi muốn mô tả “không tồn tại bản ghi thỏa điều kiện”, `NOT EXISTS` thường thể hiện ý định rõ hơn; các khóa liên kết nên có ràng buộc `NOT NULL`/khóa chính/khóa ngoại đúng thiết kế.

Tương tự, với các hệ quản trị khác nhau, cần phân biệt **truy vấn trên dữ liệu hiện có** với cam kết đúng trong mọi trạng thái cơ sở dữ liệu hoặc trong khi dữ liệu thay đổi đồng thời. Hợp đồng giao dịch và mức cô lập quyết định ảnh chụp dữ liệu được dùng để đánh giá phát biểu.

## 13. Mở rộng: lượng từ trong định nghĩa giới hạn

Một ví dụ nổi tiếng về thứ tự lượng từ trong toán học là định nghĩa giới hạn của hàm tại \(a\):

\[
\forall\varepsilon>0\ \exists\delta>0\
\forall x\in D:\quad
\bigl(0<|x-a|<\delta\bigr)
\Rightarrow
\bigl(|f(x)-L|<\varepsilon\bigr).
\]

Đọc: “Với **mọi** mức sai số đầu ra \(\varepsilon>0\), ta chọn được **một** độ gần đầu vào \(\delta>0\), sao cho **mọi** \(x\) đủ gần \(a\) (và khác \(a\)) đều cho \(f(x)\) cách \(L\) ít hơn \(\varepsilon\).”

Ở đây \(\delta\) có thể phụ thuộc \(\varepsilon\), và lựa chọn đó phải hoạt động cho **mọi \(x\)** phù hợp.

Phủ định đúng là:

\[
\boxed{
\exists\varepsilon>0\ \forall\delta>0\
\exists x\in D:\quad
\bigl(0<|x-a|<\delta\bigr)
\land
\bigl(|f(x)-L|\ge\varepsilon\bigr).
}
\]

Diễn đạt: “Có một mức sai số đầu ra cố định \(\varepsilon\) mà với **mọi** khoảng gần đầu vào \(\delta\), ta vẫn tìm được **một** điểm \(x\) đủ gần \(a\) nhưng kết quả còn cách \(L\) ít nhất \(\varepsilon\).”

Lập luận cần dùng cả ba thao tác: đổi \(\forall\varepsilon\) thành \(\exists\varepsilon\); đổi \(\exists\delta\) thành \(\forall\delta\); đổi \(\forall x\) thành \(\exists x\); rồi đổi \(\neg(A\Rightarrow B)\) thành \(A\land\neg B\).

Nếu nhầm \(\forall\delta\exists x\) thành \(\exists x\forall\delta\), ta sẽ đòi **một điểm \(x\) cố định** nằm trong mọi khoảng \(0<|x-a|<\delta\), điều không thể xảy ra với một \(x\ne a\). Đây là ví dụ cho thấy **thứ tự lượng từ quyết định điều có thể phụ thuộc vào điều gì**.

## 14. Những lỗi hay gặp và cách sửa

| Lỗi | Minh họa sai | Cách sửa |
|---|---|---|
| Phủ định “mọi” thành “mọi đều không” | \(\neg\forall xP(x)\) viết thành \(\forall x\neg P(x)\) | Dùng \(\exists x\neg P(x)\) |
| Phủ định “tồn tại” thành “tồn tại không” | \(\neg\exists xP(x)\) viết thành \(\exists x\neg P(x)\) | Dùng \(\forall x\neg P(x)\) |
| Đảo thứ tự khi đổi lượng từ | \(\neg\forall x\exists yP\) viết thành \(\forall y\exists x\neg P\) | Giữ thứ tự \(x,y\): \(\exists x\forall y\neg P\) |
| Bỏ qua liên từ trong phạm vi | \(\neg(P\land Q)\) viết \(\neg P\land\neg Q\) | Dùng \(\neg P\lor\neg Q\) |
| Phủ định kéo theo sai | \(\neg(P\Rightarrow Q)\) viết \(P\Rightarrow\neg Q\) | Dùng \(P\land\neg Q\) |
| Diễn đạt miền con sai | “Mọi sinh viên…” viết \(\forall x(S(x)\land P(x))\) | Viết \(\forall x(S(x)\Rightarrow P(x))\) |
| Bỏ qua tập rỗng | “Mọi ca kiểm thử đều đạt” bị coi là chứng minh đã chạy kiểm thử | Xác nhận tập kiểm thử không rỗng nếu cần |
| Đồng nhất kiểm thử với chứng minh | Chạy nhiều ca đúng rồi kết luận \(\forall x\) | Dùng chứng minh hoặc kiểm tra hết miền hữu hạn |
| Tin phép so sánh là logic hai giá trị trong mọi hệ thống | Phủ định bất đẳng thức với `NaN`/`NULL` như số thực chuẩn | Định nghĩa miền hữu hạn, null và kiểu dữ liệu rõ ràng |

## 15. Bài luyện tập tự kiểm tra

Hãy **tự viết công thức phủ định trước khi đọc lời giải**, đồng thời chỉ rõ miền xét và cách diễn đạt bằng tiếng Việt.

### Bài 1 — Phủ định cơ bản

Với \(n,m\in\mathbb{Z}\), cho:

\[
A:\quad \forall n\in\mathbb{Z}\ \exists m\in\mathbb{Z},\ m>n.
\]

**Yêu cầu:** Viết \(\neg A\), cho biết \(A\) đúng hay sai và nêu lý do.

**Lời giải định hướng:**

\[
\neg A:\quad \exists n\in\mathbb{Z}\ \forall m\in\mathbb{Z},\ m\le n.
\]

Phủ định nói rằng “tồn tại **một số nguyên lớn nhất**”. Điều này sai. Phát biểu gốc \(A\) đúng vì với \(n\) tùy ý luôn có thể chọn \(m=n+1\). Chứng minh cần quy tắc \(m=n+1\), không chỉ thử vài số.

### Bài 2 — Phân biệt hai thứ tự

Xét hai công thức trên tập số nguyên:

\[
A:\quad \forall x\exists y,\ x+y=0;
\qquad
B:\quad \exists y\forall x,\ x+y=0.
\]

**Yêu cầu:** Đánh giá \(A,B\) và viết phủ định của \(B\).

**Lời giải định hướng:** \(A\) đúng vì với mỗi \(x\), chọn \(y=-x\). \(B\) sai vì cùng một \(y\) không thỏa cho cả \(x=0\) và \(x=1\).

\[
\neg B:\quad \forall y\in\mathbb{Z}\ \exists x\in\mathbb{Z},\ x+y\ne0.
\]

Với một \(y\) bất kỳ, chọn \(x=1-y\); khi đó \(x+y=1\ne0\). Chú ý phủ định này **giữ \(y\) trước \(x\)**, như thứ tự trong \(B\).

### Bài 3 — Phủ định hội trong nhiều lượng từ

Đặt \(E(s,c)\) là “sinh viên \(s\) đăng ký môn \(c\)” và \(P(s,c)\) là “sinh viên \(s\) đạt môn \(c\)”. Xét:

\[
A:\quad \forall s\in S\ \exists c\in C,\
\bigl(E(s,c)\land P(s,c)\bigr).
\]

**Yêu cầu:** Viết phủ định bằng ký hiệu và tiếng Việt.

**Lời giải định hướng:**

\[
\neg A:\quad \exists s\in S\ \forall c\in C,\
\bigl(\neg E(s,c)\lor\neg P(s,c)\bigr).
\]

Nghĩa là “có một sinh viên mà **không có môn nào vừa đăng ký vừa đạt**”. Với mỗi môn, sinh viên đó có thể không đăng ký, hoặc đăng ký nhưng không đạt. Không được viết \(\neg E\land\neg P\).

### Bài 4 — Một cam kết về API

Phát biểu:

> Với mọi yêu cầu \(r\), nếu \(r\) hợp lệ thì tồn tại một phản hồi \(o\) thỏa đặc tả.

Ký hiệu \(V(r)\) là hợp lệ, \(C(r,o)\) là phản hồi \(o\) thỏa yêu cầu \(r\). Miền yêu cầu và phản hồi lần lượt là \(R,O\).

**Yêu cầu:** Viết công thức gốc và phủ định, tránh nhầm vị trí lượng từ tồn tại.

**Lời giải định hướng:**

\[
A:\quad
\forall r\in R,\
\bigl(V(r)\Rightarrow\exists o\in O,\ C(r,o)\bigr).
\]

\[
\neg A:\quad
\exists r\in R,\
\bigl(V(r)\land\forall o\in O,\neg C(r,o)\bigr).
\]

Ta cần tìm **một yêu cầu hợp lệ** mà **không phản hồi nào** có thể đáp ứng đặc tả. Nếu chỉ tìm một yêu cầu không hợp lệ thì chưa bác bỏ được cam kết.

### Bài 5 — Mỗi máy có bộ giám sát

Có hai máy chủ \(s_1,s_2\) và hai bộ giám sát \(m_1,m_2\). \(m_1\) chỉ giám sát \(s_1\); \(m_2\) chỉ giám sát \(s_2\).

**Yêu cầu:** Cho biết câu nào đúng:

1. Với mỗi máy chủ, tồn tại một bộ giám sát theo dõi nó.
2. Có một bộ giám sát theo dõi mọi máy chủ.

Sau đó phủ định câu thứ hai.

**Lời giải định hướng:** Câu 1 là \(\forall s\exists m\,G(m,s)\), đúng: máy nào cũng có ít nhất một bộ giám sát. Câu 2 là \(\exists m\forall s\,G(m,s)\), sai: không bộ giám sát nào theo dõi cả hai máy. Phủ định câu 2:

\[
\forall m\in M\ \exists s\in S,\ \neg G(m,s).
\]

Mỗi bộ giám sát bỏ sót một máy, nhưng **không cần cùng một máy bị bỏ sót**.

### Bài 6 — Tập rỗng và kiểm thử

Cho `tests=[]` và đoạn mã:

~~~python
tests = []
all_passed = all(test.passed for test in tests)
some_passed = any(test.passed for test in tests)

print(all_passed, some_passed)  # True False
~~~

**Yêu cầu:** Giải thích tại sao không thể suy ra “bộ kiểm thử đã được thực hiện thành công”.

**Lời giải định hướng:** `all_passed=True` chỉ nói không có phần tử nào trong `tests` vi phạm điều kiện, nhưng `tests` rỗng. Nếu yêu cầu nghiệp vụ là “đã chạy ít nhất một ca và tất cả đều đạt”, cần ghi rõ:

~~~python
has_tests_and_all_pass = bool(tests) and all(
    test.passed for test in tests
)
~~~

Lượng từ phổ quát tự nó không bao gồm cam kết miền xét có phần tử.

### Bài 7 — Thử ba lượng từ

Phủ định:

\[
\forall x\in X\ \exists y\in Y\ \forall z\in Z,\
\bigl(P(x,y,z)\Rightarrow Q(x,y,z)\bigr).
\]

**Lời giải định hướng:**

\[
\exists x\in X\ \forall y\in Y\ \exists z\in Z,\
\bigl(P(x,y,z)\land\neg Q(x,y,z)\bigr).
\]

Phải giữ nguyên **thứ tự \(x,y,z\)**, đổi các lượng từ theo thứ tự tương ứng, rồi phủ định kéo theo. Phát biểu mới nói có một \(x\) mà mọi lựa chọn \(y\) đều bị một trường hợp \(z\) phản bác.

### Bài 8 — Định nghĩa giới hạn

Giả sử:

\[
A:\quad
\forall\varepsilon>0\ \exists\delta>0\
\forall x\in D,\ 
(0<|x-a|<\delta)\Rightarrow(|f(x)-L|<\varepsilon).
\]

**Yêu cầu:** Phủ định \(A\) và chỉ ra vì sao không được đổi \(\forall\delta\,\exists x\) thành \(\exists x\,\forall\delta\).

**Lời giải định hướng:**

\[
\neg A:\quad
\exists\varepsilon>0\ \forall\delta>0\ \exists x\in D,\
(0<|x-a|<\delta)\land(|f(x)-L|\ge\varepsilon).
\]

Điểm \(x\) được phép thay đổi theo \(\delta\). Đòi một điểm \(x\ne a\) cố định nằm trong mọi khoảng quanh \(a\) là yêu cầu khác và không phản ánh phủ định chính xác.

### Bài 9 — “Duy nhất một” có nghĩa gì?

“**Tồn tại duy nhất một** phần tử \(x\) thỏa \(P\)” thường ký hiệu \(\exists!x\,P(x)\). Có thể khai triển:

\[
\exists x\,\Bigl(P(x)\land
\forall y\,\bigl(P(y)\Rightarrow y=x\bigr)\Bigr).
\]

**Yêu cầu:** Diễn đạt phủ định bằng lời, không nhất thiết khai triển mọi lượng từ.

**Lời giải định hướng:** Phủ định của “có đúng một” là “**không có phần tử nào**, hoặc **có ít nhất hai phần tử phân biệt** thỏa \(P\)”. Một cách viết:

\[
\neg\exists x\,P(x)\
\lor\
\exists x\exists y\,
\bigl(x\ne y\land P(x)\land P(y)\bigr).
\]

Đừng nhầm “không đúng một” với “không có”. Phủ định phải bao gồm cả trường hợp **có từ hai nghiệm trở lên**.

## 16. Tóm tắt và checklist

Ba nguyên tắc quan trọng nhất:

1. **Phủ định \(\forall\) thành \(\exists\), phủ định \(\exists\) thành \(\forall\)**; tiếp tục đưa dấu phủ định tới tận vị từ.
2. **Không đảo thứ tự lượng từ khác loại.** Việc chọn một nhân chứng trước hay sau khi biết biến khác làm thay đổi điều kiện cần chứng minh.
3. **Diễn đạt phản ví dụ chính xác:** để bác bỏ \(\forall x\), hãy tìm một \(x\) sai; để bác bỏ \(\exists x\), hãy chứng minh không có \(x\) nào đúng.

Khi gặp công thức phức tạp, hãy dùng checklist:

- [ ] Đã xác định miền của tất cả biến, bao gồm trường hợp miền rỗng?
- [ ] Đã đánh dấu phạm vi và thứ tự lượng từ trong phát biểu gốc?
- [ ] Đã đổi đúng \(\forall\leftrightarrow\exists\) khi đẩy phủ định vào?
- [ ] Đã giữ nguyên thứ tự và phụ thuộc của các biến?
- [ ] Đã xử lý đúng De Morgan, kéo theo và các bất đẳng thức?
- [ ] Đã dịch lại câu phủ định sang tiếng Việt để tránh nhầm “không phải tất cả” với “tất cả đều không”?
- [ ] Đã kiểm tra bằng một ví dụ hữu hạn nhỏ hoặc một nhân chứng/phản ví dụ?
- [ ] Nếu dùng trong Python, SQL hay dữ liệu thực tế, đã xét `NULL`, `NaN` và điều kiện thực thi thích hợp?

Thành thạo phủ định lượng từ giúp ta viết yêu cầu chương trình chặt chẽ, suy luận đúng về tính tổng quát, thiết kế bộ kiểm thử biết tìm phản ví dụ và dịch các cam kết nghiệp vụ thành thuật toán hay truy vấn có thể kiểm chứng. Khi mô hình hóa hệ thống thực tế, việc hiểu **ai được lựa chọn trước** thường quan trọng ngang với việc hiểu **được chọn giá trị gì**.
