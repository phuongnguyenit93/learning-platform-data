# Chứng minh hai tập bằng nhau bằng hai quan hệ bao hàm

Hai tập bằng nhau khi chúng có đúng cùng các phần tử. Một cách chứng minh trực tiếp là tách yêu cầu đó thành hai phần: mọi phần tử của tập thứ nhất thuộc tập thứ hai, và mọi phần tử của tập thứ hai thuộc tập thứ nhất.

Ví dụ, để khẳng định hai cách lọc dữ liệu tạo cùng tập kết quả, phải kiểm tra cả việc bộ lọc thứ nhất không đưa ra phần tử ngoài kết quả của bộ lọc thứ hai và việc nó không bỏ sót phần tử mà bộ lọc thứ hai chấp nhận.

Trong chương **Tập hợp**, phương pháp hai quan hệ bao hàm là công cụ nền tảng để chứng minh đẳng thức, kiểm tra các mô tả tập bằng điều kiện và lập luận về tính tương đương của những mô hình dữ liệu.

## 1. Cơ sở logic của phương pháp

Cho \(A,B\subseteq U\). Theo định nghĩa:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
\forall x\in U,\bigl(x\in A\rightarrow x\in B\bigr).
\]

Quan hệ bao hàm \(A\subseteq B\) cho biết không phần tử nào của \(A\) nằm ngoài \(B\). Nó vẫn cho phép \(B\) có thêm phần tử.

Hai tập bằng nhau khi:

\[
\forall x\in U,\bigl(x\in A\leftrightarrow x\in B\bigr).
\]

Một tương đương gồm hai chiều kéo theo, nên:

\[
\boxed{A=B\quad\Longleftrightarrow\quad
A\subseteq B\ \land\ B\subseteq A.}
\]

Đây là tính phản đối xứng của quan hệ bao hàm, đồng thời là khuôn chứng minh mà bài học sử dụng.

### Bao hàm không bắt buộc nghiêm ngặt

Ký hiệu \(\subseteq\) cho phép hai tập bằng nhau. Bao hàm nghiêm ngặt có thể viết \(A\subsetneq B\), nghĩa là \(A\subseteq B\) và \(A\ne B\).

Muốn chứng minh bằng nhau, cần hai bao hàm không nghiêm ngặt. Không thể có đồng thời \(A\subsetneq B\) và \(B\subsetneq A\).

## 2. Khuôn viết một chứng minh

Một bản chứng minh có thể có cấu trúc:

```text
Cần chứng minh A = B.

Chiều A ⊆ B:
    Lấy x tùy ý và giả sử x thuộc A.
    Dùng định nghĩa của A cùng các dữ kiện đã biết.
    Suy ra x thuộc B.
    Vậy A ⊆ B.

Chiều B ⊆ A:
    Lấy x tùy ý và giả sử x thuộc B.
    Dùng định nghĩa của B cùng các dữ kiện đã biết.
    Suy ra x thuộc A.
    Vậy B ⊆ A.

Do hai quan hệ bao hàm, A = B.
```

Trong mỗi chiều, có thể dùng một tên biến khác. Điều quan trọng là đối tượng phải tùy ý trong tập xuất phát, thay vì chỉ là một phần tử thuận tiện.

### 2.1. “Lấy phần tử tùy ý” là một giả thiết điều kiện

Câu “lấy \(x\in A\) tùy ý” được hiểu là xét một đối tượng bất kỳ dưới giả thiết nó thuộc \(A\). Ta đang chứng minh:

\[
x\in A\rightarrow x\in B.
\]

Cách viết đó không cần giả sử \(A\) thực sự có phần tử. Nếu \(A=\varnothing\), quan hệ \(A\subseteq B\) vẫn đúng vì không có phần tử nào của \(A\) vi phạm.

Nếu muốn tránh hiểu nhầm, có thể viết đầy đủ “Lấy \(x\in U\) tùy ý và giả sử \(x\in A\)”.

### 2.2. Điểm xuất phát và điểm đến khác nhau ở mỗi chiều

Ở chiều \(A\subseteq B\), dữ kiện xuất phát là \(x\in A\), mục tiêu là \(x\in B\). Không được dùng \(x\in B\) như một điều đã biết.

Ở chiều ngược, vai trò đổi lại. Có thể suy luận bằng một ý tưởng khác; hai chiều không nhất thiết có cùng độ dài.

## 3. Khai triển định nghĩa thành điều kiện phần tử

Những quy tắc thường dùng là:

| Thông tin về phần tử | Điều kiện tương đương |
|---|---|
| \(x\in A\cup B\) | \(x\in A\lor x\in B\) |
| \(x\in A\cap B\) | \(x\in A\land x\in B\) |
| \(x\in A\setminus B\) | \(x\in A\land x\notin B\) |
| \(x\in A^c\) | \(x\in U\land x\notin A\) |
| \(x\in\{y\in D:P(y)\}\) | \(x\in D\land P(x)\) |

Nếu tập được mô tả bằng một công thức tạo phần tử:

\[
S=\{f(t):t\in D\},
\]

thì:

\[
x\in S
\quad\Longleftrightarrow\quad
\exists t\in D,\ x=f(t).
\]

Để đi từ một mô tả tham số sang mô tả khác, thường phải tạo một nhân chứng mới. Nhân chứng đó cần thuộc đúng miền và cho đúng giá trị \(x\).

Không nhất thiết phải liệt kê phần tử. Các điều kiện logic và các nhân chứng cho phép chứng minh cả những đẳng thức giữa tập vô hạn.

## 4. Ví dụ 1: Miền số nguyên tạo ra một đẳng thức

Cho:

\[
A=\{n\in\mathbb Z:n>3\},
\qquad
B=\{n\in\mathbb Z:n\ge4\}.
\]

Chứng minh \(A=B\).

**Chiều \(A\subseteq B\).** Lấy \(n\in A\). Khi đó \(n\) là số nguyên và \(n>3\). Do không có số nguyên nào nằm nghiêm ngặt giữa 3 và 4, ta có \(n\ge4\). Vậy \(n\in B\).

**Chiều \(B\subseteq A\).** Lấy \(n\in B\). Khi đó \(n\in\mathbb Z\) và \(n\ge4>3\), nên \(n\in A\).

Hai chiều cho \(A=B\). \(\square\)

Nếu thay miền \(\mathbb Z\) bằng \(\mathbb R\), đẳng thức không còn đúng: \(3.5\) thuộc tập thứ nhất nhưng không thuộc tập thứ hai. Chiều đầu đã dùng tính rời rạc của số nguyên, nên miền là một phần thiết yếu của lập luận.

## 5. Ví dụ 2: Luật phân phối của giao qua hợp

**Mệnh đề.** Với mọi tập \(A,B,C\):

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C).
\]

### Chiều từ trái sang phải

Lấy:

\[
x\in A\cap(B\cup C).
\]

Khi đó \(x\in A\) và \(x\in B\cup C\). Từ điều thứ hai, \(x\in B\) hoặc \(x\in C\).

- Nếu \(x\in B\), kết hợp \(x\in A\), ta có \(x\in A\cap B\).
- Nếu \(x\in C\), kết hợp \(x\in A\), ta có \(x\in A\cap C\).

Trong cả hai trường hợp:

\[
x\in(A\cap B)\cup(A\cap C).
\]

Vậy:

\[
A\cap(B\cup C)\subseteq(A\cap B)\cup(A\cap C).
\]

### Chiều từ phải sang trái

Lấy:

\[
x\in(A\cap B)\cup(A\cap C).
\]

Xét hai khả năng theo định nghĩa hợp:

- Nếu \(x\in A\cap B\), thì \(x\in A\) và \(x\in B\). Suy ra \(x\in A\) và \(x\in B\cup C\).
- Nếu \(x\in A\cap C\), thì \(x\in A\) và \(x\in C\). Ta cũng có \(x\in A\) và \(x\in B\cup C\).

Trong cả hai khả năng, \(x\in A\cap(B\cup C)\). Vì thế có bao hàm ngược, và hai tập bằng nhau. \(\square\)

Các khả năng không cần rời nhau. Nếu \(x\) thuộc cả \(B\) lẫn \(C\), một trong hai nhánh đã đủ suy ra mục tiêu.

## 6. Ví dụ 3: Một đẳng thức với phép hiệu lồng nhau

**Mệnh đề.** Với mọi tập \(A,B,C\):

\[
A\setminus(B\setminus C)
=(A\setminus B)\cup(A\cap C).
\]

### Chiều từ trái sang phải

Lấy \(x\in A\setminus(B\setminus C)\). Ta có:

\[
x\in A,
\qquad x\notin B\setminus C.
\]

Xét việc \(x\) có thuộc \(B\) không.

- Nếu \(x\notin B\), thì \(x\in A\setminus B\), nên thuộc vế phải.
- Nếu \(x\in B\), từ \(x\notin B\setminus C\) suy ra \(x\in C\). Thật vậy, nếu \(x\notin C\), kết hợp \(x\in B\) sẽ cho \(x\in B\setminus C\), mâu thuẫn. Do đó \(x\in A\cap C\), cũng thuộc vế phải.

Vậy vế trái là tập con của vế phải.

### Chiều từ phải sang trái

Lấy \(x\in(A\setminus B)\cup(A\cap C)\).

- Nếu \(x\in A\setminus B\), thì \(x\in A\) và \(x\notin B\). Vì thế \(x\notin B\setminus C\), nên \(x\in A\setminus(B\setminus C)\).
- Nếu \(x\in A\cap C\), thì \(x\in A\) và \(x\in C\). Một phần tử thuộc \(C\) không thể đồng thời thuộc \(B\setminus C\), nên kết luận tương tự.

Vậy vế phải là tập con của vế trái. Hai tập bằng nhau. \(\square\)

Điểm cần chú ý là:

\[
x\notin B\setminus C
\quad\Longleftrightarrow\quad
\neg(x\in B\land x\notin C).
\]

Theo De Morgan, điều này cho \(x\notin B\) **hoặc** \(x\in C\), chứ không bắt buộc cả hai. Việc chia trường hợp trong chiều đầu thể hiện chính phép hoặc đó.

## 7. Ví dụ 4: Hai tập mô tả bằng tham số

Cho:

\[
S=\{2k+1:k\in\mathbb Z\},
\qquad
T=\{2t-1:t\in\mathbb Z\}.
\]

Chứng minh \(S=T\).

**Chiều \(S\subseteq T\).** Lấy \(x\in S\). Có \(k\in\mathbb Z\) sao cho \(x=2k+1\). Đặt \(t=k+1\), khi đó \(t\in\mathbb Z\) và:

\[
2t-1=2(k+1)-1=2k+1=x.
\]

Vậy \(x\in T\).

**Chiều \(T\subseteq S\).** Lấy \(x\in T\). Có \(t\in\mathbb Z\) sao cho \(x=2t-1\). Đặt \(k=t-1\), khi đó \(k\in\mathbb Z\) và:

\[
2k+1=2(t-1)+1=2t-1=x.
\]

Vậy \(x\in S\).

Do đó \(S=T\). \(\square\)

Hai tham số ở hai cách mô tả không cần nhận cùng giá trị. Chỉ cần mỗi giá trị phần tử được sinh ở một phía cũng có một cách sinh hợp lệ ở phía còn lại.

### Vì sao không được đổi miền tham số tùy tiện?

Nếu thay \(\mathbb Z\) bằng \(\mathbb N=\{0,1,2,\ldots\}\) ở cả hai tập, ta có:

\[
S_0=\{1,3,5,\ldots\},
\qquad
T_0=\{-1,1,3,5,\ldots\}.
\]

Khi đó \(-1\in T_0\) nhưng \(-1\notin S_0\), nên hai tập không bằng nhau.

Chỗ chứng minh hỏng là phép chọn \(k=t-1\): với \(t=0\), ta được \(k=-1\notin\mathbb N\). Mỗi nhân chứng cần được kiểm tra miền, không chỉ kiểm tra đẳng thức đại số.

## 8. Có thể viết gọn bằng chuỗi tương đương

Khi đã quen với hai chiều, có thể dùng một phần tử tùy ý và viết:

\[
\begin{aligned}
x\in A\cap(B\cup C)
&\Longleftrightarrow x\in A\land(x\in B\lor x\in C)\\
&\Longleftrightarrow (x\in A\land x\in B)
\lor(x\in A\land x\in C)\\
&\Longleftrightarrow x\in(A\cap B)\cup(A\cap C).
\end{aligned}
\]

Mỗi dấu \(\Longleftrightarrow\) bảo đảm cả hai chiều. Do đó chuỗi này đồng thời hoàn thành hai quan hệ bao hàm.

Nếu một bước chỉ chứng minh được \(\Longrightarrow\), chuỗi mới chỉ cung cấp một chiều. Không được đổi ký hiệu sang tương đương để làm lời giải trông ngắn hơn.

Cách tách riêng hai chiều thường dễ kiểm tra khi phải dựng nhân chứng, chia nhiều trường hợp hoặc dùng các lập luận khác nhau ở hai phía. Chuỗi tương đương phù hợp khi các định nghĩa và quy tắc logic đều đảo chiều rõ ràng.

## 9. Khi một phía là tập rỗng

Muốn chứng minh \(A=\varnothing\), một trong hai bao hàm luôn đúng:

\[
\varnothing\subseteq A.
\]

Phần cần chứng minh là:

\[
A\subseteq\varnothing.
\]

Nghĩa là không có phần tử nào thuộc \(A\). Một cách viết là giả sử \(x\in A\) rồi suy ra mâu thuẫn.

Ví dụ, đặt:

\[
A=\{x\in\mathbb R:x^2<0\}.
\]

Nếu \(x\in A\), thì \(x\) thực và \(x^2<0\). Nhưng bình phương một số thực không âm, mâu thuẫn. Vậy \(A\) không có phần tử và \(A=\varnothing\).

Việc một chiều là hiển nhiên không làm mất yêu cầu logic hai chiều; nó chỉ cho phép trình bày phần đó ngắn hơn.

## 10. Các đường tắt cần điều kiện rõ ràng

### 10.1. Có thể dùng một tập trung gian

Nếu đã biết:

\[
A\subseteq C\subseteq B,
\]

thì có \(A\subseteq B\) theo tính bắc cầu. Nhưng muốn kết luận \(A=B\), vẫn cần \(B\subseteq A\) hoặc một lập luận khác đủ mạnh.

Một chuỗi bao hàm chỉ đi theo một hướng không tự trở thành chuỗi đẳng thức.

### 10.2. Cùng số phần tử chưa đủ

Hai tập hữu hạn:

\[
A=\{1,2\},\qquad B=\{3,4\}
\]

có cùng số phần tử nhưng không bằng nhau. Số lượng không xác định danh tính phần tử.

### 10.3. Hữu hạn, cùng số phần tử và một bao hàm

Nếu \(A,B\) hữu hạn, \(A\subseteq B\) và \(|A|=|B|\), thì có thể kết luận \(A=B\).

Thật vậy, nếu có một phần tử của \(B\) nằm ngoài \(A\), tập \(B\) phải chứa ít nhất \(|A|+1\) phần tử, trái với số lượng bằng nhau.

Đường tắt này đã dùng thông tin hữu hạn để bảo đảm chiều còn lại. Không được bỏ điều kiện hữu hạn khi dùng lập luận trừ hoặc đếm phần tử theo cách đó.

Phương pháp hai bao hàm không cần giả thiết hữu hạn, nên dùng được trực tiếp cho nhiều đẳng thức giữa các tập vô hạn.

## 11. Ứng dụng: Hai cách lọc tạo cùng tập kết quả

Cho \(U\) là tập người dùng ở một thời điểm cố định. Đặt:

\[
Active(u):\text{ “}u\text{ đang hoạt động”},
\]

\[
Paid(u):\text{ “}u\text{ có gói trả phí”},
\qquad
Trial(u):\text{ “}u\text{ đang dùng thử”}.
\]

Cách lọc thứ nhất trả về:

\[
R_1=\{u\in U:Active(u)\land(Paid(u)\lor Trial(u))\}.
\]

Cách thứ hai hợp hai nhóm:

\[
R_2=
\{u\in U:Active(u)\land Paid(u)\}
\cup
\{u\in U:Active(u)\land Trial(u)\}.
\]

Để chứng minh cùng kết quả:

**\(R_1\subseteq R_2\).** Một người trong \(R_1\) đang hoạt động và thuộc ít nhất một trong hai loại trả phí hoặc dùng thử. Vì thế họ thuộc ít nhất một nhóm tạo \(R_2\).

**\(R_2\subseteq R_1\).** Một người thuộc \(R_2\) xuất hiện trong một trong hai nhóm. Nhóm nào cũng bảo đảm đang hoạt động, đồng thời bảo đảm trả phí hoặc dùng thử. Vậy họ thuộc \(R_1\).

Do đó \(R_1=R_2\).

Đây là mô hình kết quả theo tập hợp, không lưu số lần xuất hiện. Nếu một cơ chế truy vấn thực tế giữ bản ghi lặp hoặc thứ tự, việc chứng minh cùng tập phần tử chưa tự chứng minh hai kết quả có cùng số lần và cùng thứ tự. Phải khớp cấu trúc kết quả của chương trình với đối tượng toán học đang dùng.

## 12. Dùng một bao hàm thất bại để tìm phản ví dụ

Xét đẳng thức được đề xuất:

\[
A\setminus(B\cap C)
\stackrel{?}{=}
(A\setminus B)\cap(A\setminus C).
\]

Khi thử chiều từ trái sang phải, ta có:

\[
x\in A,
\qquad \neg(x\in B\land x\in C).
\]

Phủ định phép hội chỉ cho \(x\notin B\) hoặc \(x\notin C\). Trong khi đó, vế phải đòi cả \(x\notin B\) lẫn \(x\notin C\). Nghĩa vụ mạnh hơn này gợi một trường hợp phản ví dụ: \(x\in B\) nhưng \(x\notin C\).

Chọn:

\[
A=\{1\},\qquad B=\{1\},\qquad C=\varnothing.
\]

Khi đó vế trái bằng \(\{1\}\), còn vế phải bằng \(\varnothing\). Đẳng thức sai.

Công thức đúng là:

\[
A\setminus(B\cap C)
=(A\setminus B)\cup(A\setminus C).
\]

Một chiều chứng minh chưa hoàn thành có thể là dấu hiệu còn thiếu ý tưởng, nhưng cũng có thể chỉ ra phát biểu sai. Cần kiểm tra điều kiện phần tử trước khi cố ép kết luận.

## 13. Những lỗi thường gặp

### 13.1. Chỉ chứng minh một chiều

Từ \(A\subseteq B\) chưa suy ra \(A=B\). Ví dụ \(\{1\}\subseteq\{1,2\}\) nhưng hai tập khác nhau.

### 13.2. Kiểm tra một phần tử thay vì phần tử tùy ý

Thấy số 1 thuộc cả hai tập chưa chứng minh mọi phần tử đều giống nhau. Mỗi chiều phải xử lý một đối tượng tùy ý thuộc tập xuất phát.

### 13.3. Dùng kết luận ngay trong bước chứng minh

Ở chiều \(A\subseteq B\), câu “vì \(x\in B\) nên…” cần một căn cứ độc lập. Nếu \(x\in B\) chính là mục tiêu chưa thiết lập, lập luận sẽ vòng tròn.

### 13.4. Chọn nhân chứng ngoài miền

Một phép đổi tham số có thể cho cùng biểu thức nhưng tạo chỉ số âm khi miền chỉ cho số tự nhiên. Phải kiểm tra cả giá trị biểu thức lẫn tính hợp lệ của tham số mới.

### 13.5. Viết “chiều ngược tương tự” khi còn nghĩa vụ mới

Nếu chiều ngược cần một phép dựng khác, điều kiện dấu khác hoặc một trường hợp biên riêng, cần viết rõ. Chỉ rút gọn khi cấu trúc thực sự đối xứng và phép đổi vai trò hợp lệ.

### 13.6. Xem hình vẽ hoặc ví dụ là chứng minh tổng quát

Hình minh họa có thể gợi ý các vùng phần tử, nhưng một hình cụ thể chưa tự bao phủ mọi tập. Các định nghĩa phần tử và suy luận hai chiều cung cấp căn cứ tổng quát.

## 14. Bài tập có lời giải

### Bài 1: Một bao hàm đơn giản

Chứng minh \(A\cap B\subseteq A\).

**Lời giải:** Lấy \(x\in A\cap B\) tùy ý. Theo định nghĩa giao, \(x\in A\) và \(x\in B\). Suy ra \(x\in A\). Đây là một quan hệ bao hàm, chưa nói \(A\cap B=A\) nếu không có điều kiện bổ sung.

### Bài 2: Đẳng thức với hợp

Chứng minh \(A\cup\varnothing=A\) bằng hai bao hàm.

**Lời giải:** Nếu \(x\in A\cup\varnothing\), thì \(x\in A\) hoặc \(x\in\varnothing\). Khả năng thứ hai không xảy ra, nên \(x\in A\). Ngược lại, nếu \(x\in A\), thì theo định nghĩa hợp, \(x\in A\cup\varnothing\). Vậy hai tập bằng nhau.

### Bài 3: Đổi tham số

Cho \(S=\{k+1:k\in\mathbb Z\}\). Chứng minh \(S=\mathbb Z\).

**Lời giải:** Nếu \(x\in S\), có \(k\in\mathbb Z\) sao cho \(x=k+1\), nên \(x\in\mathbb Z\). Ngược lại, nếu \(x\in\mathbb Z\), chọn \(k=x-1\in\mathbb Z\), khi đó \(x=k+1\), nên \(x\in S\). Hai bao hàm cho đẳng thức.

### Bài 4: Nhận ra chiều bị thiếu

Một lời giải chứng minh mọi nghiệm của phương trình đều thuộc \(\{-1,1\}\), rồi kết luận tập nghiệm là \(\{-1,1\}\). Còn cần kiểm tra gì?

**Lời giải:** Cần kiểm tra cả \(-1\) và 1 thực sự là nghiệm. Phần đã chứng minh mới cho tập nghiệm là tập con của \(\{-1,1\}\); có thể một hoặc cả hai giá trị chỉ là ứng viên nếu các phép biến đổi trước đó không đảo chiều được.

### Bài 5: Hấp thụ

Chứng minh \(A\cap(A\cup B)=A\).

**Lời giải:** Nếu \(x\in A\cap(A\cup B)\), định nghĩa giao cho \(x\in A\). Ngược lại, nếu \(x\in A\), thì cũng có \(x\in A\cup B\), nên \(x\in A\cap(A\cup B)\). Do đó hai tập bằng nhau.

### Bài 6: Điều kiện miền

Cho \(S=\{2k+1:k\in\mathbb N\}\), \(T=\{2t-1:t\in\mathbb N\}\), với \(\mathbb N\) chứa 0. Chiều bao hàm nào đúng, chiều nào sai?

**Lời giải:** \(S\subseteq T\) đúng bằng cách chọn \(t=k+1\). Chiều ngược sai vì \(-1\in T\) khi \(t=0\), nhưng \(-1\notin S\). Phép đổi ngược \(k=t-1\) không luôn cho một số tự nhiên.

## 15. Kiểm tra một chứng minh trước khi kết thúc

Với mỗi chiều, hãy xác định rõ tập xuất phát, tập đích và điều kiện phần tử. Nếu có tham số, chỉ ra nhân chứng hợp lệ. Nếu có hợp, xem có cần chia trường hợp; nếu có phần bù hoặc hiệu, kiểm tra phạm vi phủ định. Cuối cùng, xác nhận cả hai quan hệ bao hàm thực sự đã được thiết lập.

Cách tổ chức này làm đẳng thức tập hợp trở thành hai nghĩa vụ cụ thể. Nó dùng được cho tập hữu hạn, tập vô hạn và các tập kết quả được mô tả bằng điều kiện trong chương trình, miễn là miền và ý nghĩa phần tử được giữ nhất quán.