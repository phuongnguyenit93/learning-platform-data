# Hợp, giao, hiệu và phần bù

Trong một hệ thống, ta có thể cần lấy người dùng thuộc ít nhất một nhóm, người dùng đồng thời đáp ứng hai điều kiện, hoặc những người nằm trong danh sách ban đầu nhưng không bị chặn. Các yêu cầu đó tương ứng với những phép toán cơ bản trên tập hợp.

Bốn phép toán được trình bày trong bài là:

- **Hợp:** thuộc ít nhất một trong hai tập.
- **Giao:** thuộc đồng thời cả hai tập.
- **Hiệu:** thuộc tập thứ nhất nhưng không thuộc tập thứ hai.
- **Phần bù:** thuộc tập vũ trụ nhưng không thuộc tập đang xét.

Các định nghĩa theo phần tử giúp tính toán chính xác, chứng minh đẳng thức và chuyển yêu cầu lọc dữ liệu thành điều kiện logic.

## 1. Miền chung và ví dụ xuyên suốt

Giả sử các tập đang xét đều là tập con của một tập vũ trụ $U$. Trong ví dụ chính, đặt:

$$
U=\{1,2,3,4,5,6,7,8\},
$$

$$
A=\{1,2,3,4\},
\qquad
B=\{3,4,5\}.
$$

Nhắc lại:

- $x\in A$: $x$ là một phần tử của $A$.
- $x\notin A$: $x$ không là phần tử của $A$.
- $A\subseteq U$: mọi phần tử của $A$ đều thuộc $U$.
- $\varnothing$: tập rỗng, không có phần tử.

Tập hợp không ghi nhận thứ tự và không đếm lặp. Chẳng hạn, $\{1,2,2,3\}$ và $\{3,2,1\}$ là cùng một tập.

Tập vũ trụ đặc biệt quan trọng với phép phần bù. Khi nói “những đối tượng không thuộc $A$”, cần xác định đang xét những đối tượng nào.

## 2. Hợp của hai tập

Hợp của $A$ và $B$, ký hiệu $A\cup B$, được định nghĩa:

$$
A\cup B=\{x\in U\mid x\in A\lor x\in B\}.
$$

Tương đương:

$$
x\in A\cup B
\quad\leftrightarrow\quad
x\in A\lor x\in B.
$$

Phép “hoặc” ở đây là hoặc bao hàm: phần tử thuộc cả hai tập vẫn được lấy.

Với ví dụ chính:

$$
A\cup B=\{1,2,3,4,5\}.
$$

Các phần tử 3 và 4 xuất hiện trong cả hai tập, nhưng chỉ được ghi một lần trong kết quả.

### Ý nghĩa trong dữ liệu

Nếu $A$ là tập người đăng ký học logic và $B$ là tập người đăng ký học tập hợp, thì $A\cup B$ là tập người đăng ký ít nhất một trong hai môn. Người đăng ký cả hai vẫn thuộc kết quả.

Nếu yêu cầu là “đúng một trong hai môn”, phép hợp đơn thuần chưa đủ. Khi đó phải loại những người thuộc cả hai tập.

## 3. Giao của hai tập

Giao của $A$ và $B$, ký hiệu $A\cap B$, được định nghĩa:

$$
A\cap B=\{x\in U\mid x\in A\land x\in B\}.
$$

Tương đương:

$$
x\in A\cap B
\quad\leftrightarrow\quad
x\in A\land x\in B.
$$

Với ví dụ chính:

$$
A\cap B=\{3,4\}.
$$

Phần tử phải thỏa đồng thời hai điều kiện thuộc tập. Chỉ thuộc một tập là chưa đủ.

Hai tập được gọi là rời nhau nếu:

$$
A\cap B=\varnothing.
$$

Điều này nghĩa là không có phần tử chung, không có nghĩa là cả hai tập đều rỗng.

### Ý nghĩa trong dữ liệu

Nếu $A$ là tập tài khoản đang hoạt động và $B$ là tập tài khoản đã xác minh email, thì $A\cap B$ gồm những tài khoản vừa hoạt động vừa đã xác minh email.

Phép giao tương ứng với việc kết hợp các điều kiện bằng “và”.

## 4. Hiệu của hai tập

Hiệu của $A$ và $B$, ký hiệu $A\setminus B$, được định nghĩa:

$$
A\setminus B
=\{x\in U\mid x\in A\land x\notin B\}.
$$

Tương đương:

$$
x\in A\setminus B
\quad\leftrightarrow\quad
x\in A\land\neg(x\in B).
$$

Cách đọc: lấy các phần tử của $A$, rồi loại những phần tử cũng thuộc $B$.

Với ví dụ chính:

$$
A\setminus B=\{1,2\},
$$

trong khi:

$$
B\setminus A=\{5\}.
$$

### 4.1. Hiệu có hướng

Nói chung:

$$
A\setminus B\ne B\setminus A.
$$

Tập bên trái dấu hiệu là tập xuất phát. Tập bên phải chỉ cung cấp điều kiện loại bỏ.

Nếu $A$ là danh sách khách hàng đủ điều kiện ban đầu và $B$ là danh sách bị chặn, kết quả mong muốn là $A\setminus B$. Đổi thứ tự sẽ chọn những người bị chặn nhưng không thuộc tập ban đầu, một yêu cầu khác hoàn toàn.

### 4.2. Hiệu không phải phép trừ số lượng

$A\setminus B$ là một tập đối tượng, không phải con số $|A|-|B|$.

Trong ví dụ, $|A|=4$, $|B|=3$, nhưng:

$$
|A\setminus B|=2,
$$

không phải $4-3=1$. Chỉ các phần tử chung thực sự bị loại khỏi $A$; phần tử 5 của $B$ vốn không nằm trong $A$ nên không làm giảm kết quả.

### 4.3. Hiệu hai chiều và đúng một trong hai tập

Tập các phần tử thuộc đúng một trong hai tập là:

$$
(A\setminus B)\cup(B\setminus A).
$$

Nó được gọi là hiệu đối xứng. Trong ví dụ, kết quả là $\{1,2,5\}$. Khái niệm này giúp phân biệt “ít nhất một” của phép hợp với “đúng một”.

## 5. Phần bù của một tập

Với $A\subseteq U$, phần bù của $A$ trong $U$ được ký hiệu $A^c$ khi tập vũ trụ đã rõ:

$$
A^c=U\setminus A.
$$

Định nghĩa theo phần tử:

$$
A^c=\{x\in U\mid x\notin A\}.
$$

Với ví dụ chính:

$$
A^c=\{5,6,7,8\},
$$

$$
B^c=\{1,2,6,7,8\}.
$$

### 5.1. Phần bù phụ thuộc tập vũ trụ

Giữ $A=\{1,2\}$ nhưng xét hai tập vũ trụ:

$$
U_1=\{1,2,3\},
\qquad
U_2=\{1,2,3,4\}.
$$

Khi đó:

$$
U_1\setminus A=\{3\},
$$

$$
U_2\setminus A=\{3,4\}.
$$

Cùng một $A$ nhưng phần bù khác nhau. Vì vậy khi phạm vi chưa rõ, nên viết trực tiếp $U\setminus A$ hoặc nói rõ phần bù trong tập nào.

Trong dữ liệu, “người chưa đăng ký” có thể là những người chưa đăng ký trong cả công ty hoặc chỉ trong một chi nhánh. Hai lựa chọn tập vũ trụ cho hai kết quả khác nhau.

### 5.2. Phủ định cần đi cùng phạm vi

Với $x\in U$:

$$
x\in A^c\leftrightarrow\neg(x\in A).
$$

Nếu chưa biết $x\in U$, phủ định $x\notin A$ chưa tự bảo đảm $x\in U\setminus A$. Một đối tượng nằm ngoài cả tập vũ trụ cũng không thuộc $A$, nhưng không được lấy vào phần bù đang xét.

## 6. Đối chiếu bốn phép toán bằng bảng thuộc tập

Giả sử $x\in U$. Dùng 1 cho đúng và 0 cho sai:

| $x\in A$ | $x\in B$ | $x\in A\cup B$ | $x\in A\cap B$ | $x\in A\setminus B$ | $x\in A^c$ |
|:---:|:---:|:---:|:---:|:---:|:---:|
| 0 | 0 | 0 | 0 | 0 | 1 |
| 0 | 1 | 1 | 0 | 0 | 1 |
| 1 | 0 | 1 | 0 | 1 | 0 |
| 1 | 1 | 1 | 1 | 0 | 0 |

Bảng cho thấy liên hệ trực tiếp với logic:

| Phép toán tập hợp | Điều kiện logic |
|---|---|
| Hợp | Hoặc |
| Giao | Và |
| Hiệu $A\setminus B$ | Thuộc $A$ và không thuộc $B$ |
| Phần bù trong $U$ | Không thuộc tập đang xét, với phạm vi $U$ |

Để đọc một biểu thức tập hợp phức tạp, có thể hỏi một phần tử tùy ý phải thỏa điều kiện nào, rồi chuyển từng phép toán thành phép nối logic.

## 7. Hiệu là giao với phần bù

Với $A,B\subseteq U$:

$$
A\setminus B=A\cap B^c.
$$

Chứng minh bằng điều kiện thuộc tập, với $x\in U$ tùy ý:

$$
\begin{aligned}
x\in A\setminus B
&\leftrightarrow x\in A\land x\notin B\\
&\leftrightarrow x\in A\land x\in B^c\\
&\leftrightarrow x\in A\cap B^c.
\end{aligned}
$$

Hai vế chứa chính xác cùng các phần tử, nên chúng bằng nhau.

Đẳng thức này giải thích vì sao phần bù thường được gọi là một dạng hiệu tương đối với tập vũ trụ. Bản thân $A\setminus B$ được xác định bởi $A,B$; ký hiệu $B^c$ trong cách viết thay thế còn cần biết $U$.

## 8. Những quy luật cơ bản

Trong phần này, mọi tập đều là tập con của cùng $U$.

### 8.1. Giao hoán, kết hợp và lũy đẳng

$$
A\cup B=B\cup A,
\qquad
A\cap B=B\cap A.
$$

$$
(A\cup B)\cup C=A\cup(B\cup C),
$$

$$
(A\cap B)\cap C=A\cap(B\cap C).
$$

$$
A\cup A=A,
\qquad
A\cap A=A.
$$

Hợp và giao không phụ thuộc thứ tự hai tập. Kết hợp cùng một phép toán nhiều lần cũng không phụ thuộc cách đặt ngoặc.

Phép hiệu không có các tính chất đó nói chung. Chẳng hạn, với $X=Y=Z=\{1\}$:

$$
(X\setminus Y)\setminus Z=\varnothing,
$$

nhưng:

$$
X\setminus(Y\setminus Z)=\{1\}.
$$

Vì vậy cần giữ ngoặc khi có nhiều phép hiệu.

### 8.2. Tập rỗng, tập vũ trụ và phần bù

| Đẳng thức | Ý nghĩa |
|---|---|
| $A\cup\varnothing=A$ | Hợp với tập rỗng không thêm phần tử |
| $A\cap\varnothing=\varnothing$ | Không có phần tử chung với tập rỗng |
| $A\cup U=U$ | Mọi phần tử đều đã nằm trong vũ trụ |
| $A\cap U=A$ | Mọi phần tử của $A$ đều thuộc $U$ |
| $A\setminus\varnothing=A$ | Không loại phần tử nào |
| $\varnothing\setminus A=\varnothing$ | Không có phần tử xuất phát |
| $A\setminus A=\varnothing$ | Loại mọi phần tử của chính tập đó |
| $A\cup A^c=U$ | Mỗi phần tử của $U$ thuộc $A$ hoặc không thuộc $A$ |
| $A\cap A^c=\varnothing$ | Không phần tử nào vừa thuộc vừa không thuộc $A$ |
| $(A^c)^c=A$ | Lấy phần bù hai lần trong cùng $U$ trả lại tập ban đầu |

Ngoài ra:

$$
\varnothing^c=U,
\qquad U^c=\varnothing.
$$

### 8.3. Phân phối

$$
A\cap(B\cup C)
=(A\cap B)\cup(A\cap C),
$$

$$
A\cup(B\cap C)
=(A\cup B)\cap(A\cup C).
$$

Các đẳng thức này tương ứng với luật phân phối của “và” và “hoặc” trong logic.

Ví dụ, “đang hoạt động và thuộc nhóm B hoặc nhóm C” nếu được viết rõ thành $A\cap(B\cup C)$ tương đương với “đang hoạt động thuộc B, hoặc đang hoạt động thuộc C”.

### 8.4. Hấp thụ

$$
A\cup(A\cap B)=A,
$$

$$
A\cap(A\cup B)=A.
$$

Phần $A\cap B$ vốn đã nằm trong $A$, nên hợp nó vào không thêm phần tử. Tương tự, mọi phần tử của $A$ vốn đã thuộc $A\cup B$.

## 9. Luật De Morgan cho phần bù

Hai đẳng thức quan trọng là:

$$
(A\cup B)^c=A^c\cap B^c,
$$

$$
(A\cap B)^c=A^c\cup B^c.
$$

### 9.1. Phần bù của hợp

Một phần tử không thuộc $A\cup B$ khi nó không thuộc cả $A$ lẫn $B$.

Với $x\in U$:

$$
\begin{aligned}
x\in(A\cup B)^c
&\leftrightarrow\neg(x\in A\lor x\in B)\\
&\leftrightarrow(x\notin A\land x\notin B)\\
&\leftrightarrow x\in A^c\cap B^c.
\end{aligned}
$$

Trong ví dụ chính:

$$
(A\cup B)^c=\{6,7,8\},
$$

và giao của hai phần bù cũng là $\{6,7,8\}$.

### 9.2. Phần bù của giao

Một phần tử không thuộc đồng thời cả hai tập khi nó thiếu ít nhất một trong hai điều kiện. Vì vậy dùng hợp của các phần bù:

$$
\neg(x\in A\land x\in B)
\leftrightarrow
(x\notin A\lor x\notin B).
$$

Trong ví dụ:

$$
(A\cap B)^c=\{1,2,5,6,7,8\}
=A^c\cup B^c.
$$

Khi phủ định một phép hợp hoặc giao, phải đổi cả phép nối: hợp đổi thành giao, giao đổi thành hợp.

### 9.3. Hệ quả cho phép hiệu

Từ hiệu là giao với phần bù, suy ra:

$$
A\setminus(B\cup C)
=(A\setminus B)\cap(A\setminus C),
$$

$$
A\setminus(B\cap C)
=(A\setminus B)\cup(A\setminus C).
$$

Câu “thuộc $A$ nhưng không thuộc nhóm B hay C nào” phải loại cả B lẫn C, nên kết quả là giao của hai điều kiện loại bỏ.

## 10. Đếm phần tử của các kết quả hữu hạn

Giả sử $A,B,U$ hữu hạn và $A,B\subseteq U$. Ký hiệu $|A|$ là số phần tử của $A$.

### 10.1. Hợp cần trừ phần đếm trùng

$$
|A\cup B|=|A|+|B|-|A\cap B|.
$$

Khi cộng $|A|+|B|$, mỗi phần tử chung bị đếm hai lần. Trừ một lần $|A\cap B|$ đưa nó về đúng một lần.

Với ví dụ chính:

$$
|A\cup B|=4+3-2=5.
$$

Nếu $A\cap B=\varnothing$, công thức rút gọn thành $|A\cup B|=|A|+|B|$.

### 10.2. Hiệu chỉ loại phần giao

$$
|A\setminus B|=|A|-|A\cap B|.
$$

Trong ví dụ:

$$
|A\setminus B|=4-2=2.
$$

### 10.3. Phần bù trong vũ trụ hữu hạn

$$
|A^c|=|U|-|A|.
$$

Trong ví dụ:

$$
|A^c|=8-4=4.
$$

Những công thức có phép trừ số lượng ở đây được phát biểu cho tập hữu hạn. Không nên áp dụng phép trừ số hữu hạn như một quy tắc tự động cho các tập vô hạn.

## 11. Ví dụ lọc tài khoản theo nhiều điều kiện

Giả sử tập vũ trụ là các tài khoản đang được hệ thống quản lý:

$$
U=\{u_1,u_2,u_3,u_4,u_5,u_6\}.
$$

Đặt:

$$
Active=\{u_1,u_2,u_3,u_5\},
$$

$$
Verified=\{u_2,u_3,u_4,u_5\},
$$

$$
Blocked=\{u_3,u_6\}.
$$

Yêu cầu:

> Lấy những tài khoản đang hoạt động, đã xác minh và không bị chặn.

Biểu thức tập hợp:

$$
Eligible=(Active\cap Verified)\setminus Blocked.
$$

Tính lần lượt:

$$
Active\cap Verified=\{u_2,u_3,u_5\},
$$

$$
Eligible=\{u_2,u_5\}.
$$

Cũng có thể viết:

$$
Eligible=Active\cap Verified\cap Blocked^c,
$$

với phần bù được lấy trong $U$ đã nêu.

Điều kiện theo từng tài khoản $u\in U$ là:

$$
u\in Eligible
\leftrightarrow
\bigl(u\in Active\land u\in Verified\land u\notin Blocked\bigr).
$$

Cách viết này có thể chuyển trực tiếp thành điều kiện lọc trong chương trình.

### Giữ ngoặc đúng theo yêu cầu

Hai biểu thức:

$$
(A\cup B)\setminus C
$$

và:

$$
A\cup(B\setminus C)
$$

khác nhau. Biểu thức đầu loại các phần tử của $C$ khỏi cả kết quả hợp; biểu thức sau vẫn lấy toàn bộ $A$, kể cả phần của $A$ nằm trong $C$.

Khi kết hợp nhiều phép toán, nên dùng ngoặc để ghi rõ phạm vi áp dụng, đặc biệt với phép hiệu và phần bù.

## 12. Biểu diễn các phép toán bằng Set trong Java

Giả sử `a`, `b`, `universe` là các `Set<Integer>`, trong đó hai tập đầu là tập con của `universe`.

Có thể tạo từng kết quả bằng bản sao rồi thực hiện phép toán tương ứng:

```java
import java.util.HashSet;
import java.util.Set;

// A union B
Set<Integer> union = new HashSet<>(a);
union.addAll(b);

// A intersection B
Set<Integer> intersection = new HashSet<>(a);
intersection.retainAll(b);

// A minus B
Set<Integer> difference = new HashSet<>(a);
difference.removeAll(b);

// Complement of A within the given universe
Set<Integer> complement = new HashSet<>(universe);
complement.removeAll(a);
```

`addAll`, `retainAll` và `removeAll` thay đổi tập nhận lời gọi. Việc tạo bản sao trước giúp mỗi biến kết quả chứa đúng phép toán cần tính mà không làm đổi dữ liệu đầu vào trong ví dụ.

Mô hình tập hợp không yêu cầu thứ tự duyệt. Khi hiển thị một `HashSet`, không nên dùng vị trí in ra để suy ra thứ tự toán học của phần tử.

Với đối tượng như tài khoản, cần chọn tiêu chuẩn bằng nhau phù hợp, chẳng hạn cùng mã định danh. Hai tài khoản có cùng tên hiển thị chưa chắc là cùng một phần tử theo mô hình nghiệp vụ.

Danh sách có thể chứa phần tử lặp; chuyển danh sách sang tập sẽ bỏ sự lặp theo tiêu chuẩn bằng nhau đã dùng. Nếu cần giữ số lần xuất hiện, phải dùng mô hình dữ liệu phù hợp với đa tập thay vì tự coi danh sách là tập.

## 13. Những lỗi thường gặp

| Lỗi | Vì sao sai? | Cách sửa |
|---|---|---|
| Hiểu hợp là chỉ thuộc đúng một tập | Phần tử thuộc cả hai vẫn thuộc hợp | Đọc “ít nhất một”; nếu cần đúng một, loại phần giao |
| Đổi thứ tự hai tập trong phép hiệu | Hiệu có hướng | Xác định tập xuất phát và tập bị loại |
| Lấy phần bù mà không nêu vũ trụ | Kết quả phụ thuộc phạm vi | Viết $U\setminus A$ khi cần rõ ràng |
| Dùng $|A|-|B|$ cho số phần tử của hiệu | Chỉ phần giao mới bị loại | Dùng $|A|-|A\cap B|$ với tập hữu hạn |
| Đếm phần tử chung hai lần trong hợp | Vi phạm cách đếm tập hợp | Trừ một lần phần giao |
| Phủ định hợp mà vẫn giữ hợp | Sai luật De Morgan | Đổi hợp thành giao của các phần bù |
| Bỏ ngoặc trong biểu thức có hiệu | Có thể thay đổi phạm vi loại bỏ | Giữ ngoặc theo đúng yêu cầu |
| Đồng nhất tập với danh sách có thứ tự và lặp | Hai mô hình có ý nghĩa khác nhau | Xác định có cần giữ thứ tự hoặc số lần lặp không |

## 14. Bài tập tự kiểm tra

### Bài 1: Tính các phép toán

Cho:

$$
U=\{0,1,2,3,4,5,6\},
\quad A=\{0,2,4,6\},
\quad B=\{1,2,3,6\}.
$$

Tính $A\cup B$, $A\cap B$, $A\setminus B$ và $A^c$.

**Gợi ý đáp án:**

$$
A\cup B=\{0,1,2,3,4,6\},
$$

$$
A\cap B=\{2,6\},
$$

$$
A\setminus B=\{0,4\},
\qquad A^c=\{1,3,5\}.
$$

### Bài 2: Hiệu rỗng và bao hàm

Chứng minh:

$$
A\setminus B=\varnothing
\quad\leftrightarrow\quad
A\subseteq B.
$$

**Gợi ý đáp án:** nếu hiệu rỗng, không có phần tử nào thuộc $A$ mà nằm ngoài $B$, nên mọi phần tử của $A$ thuộc $B$. Ngược lại, nếu $A\subseteq B$, mọi phần tử của $A$ đều bị loại khi lấy hiệu với $B$, nên hiệu rỗng.

### Bài 3: Đẳng thức theo phần tử

Chứng minh:

$$
A\cap(B\setminus C)=(A\cap B)\setminus C.
$$

**Gợi ý đáp án:** ở cả hai vế, một phần tử phải thuộc $A$, thuộc $B$ và không thuộc $C$. Viết điều kiện đó bằng phép hội cho một phần tử tùy ý.

### Bài 4: Phần bù thay đổi theo phạm vi

Cho $A=\{1,2\}$, $U_1=\{1,2,3\}$ và $U_2=\{1,2,3,4\}$. Có đúng rằng phần bù của $A$ luôn là $\{3\}$ không?

**Gợi ý đáp án:** không. Trong $U_1$ là $\{3\}$, còn trong $U_2$ là $\{3,4\}$.

### Bài 5: Lọc danh sách nhận thông báo

Gọi $Subscribed$ là tập người đăng ký nhận tin, $Staff$ là tập nhân viên cần nhận tin, và $Blocked$ là tập không được nhận. Viết tập người nhận nếu phải lấy người thuộc ít nhất một trong hai nhóm đầu rồi loại mọi người bị chặn.

**Gợi ý đáp án:**

$$
Recipients=(Subscribed\cup Staff)\setminus Blocked.
$$

Không nên viết $Subscribed\cup(Staff\setminus Blocked)$ vì cách đó vẫn giữ người bị chặn nếu họ thuộc $Subscribed$.

## 15. Cách đọc và kiểm tra một biểu thức tập hợp

Khi gặp một biểu thức mới, có thể thực hiện:

1. Xác định tập vũ trụ, nhất là khi có phần bù.
2. Ghi rõ từng tập chứa loại đối tượng nào và dùng tiêu chuẩn bằng nhau nào.
3. Chọn một phần tử tùy ý và dịch điều kiện thuộc kết quả sang “và”, “hoặc”, “không”.
4. Kiểm tra thứ tự hai vế của phép hiệu và phạm vi dấu ngoặc.
5. Nếu tính số lượng, kiểm tra phần giao và sự đếm lặp.
6. Đối chiếu các trường hợp rỗng, rời nhau, bằng nhau hoặc tập này nằm trong tập kia.

Hợp, giao, hiệu và phần bù cho phép xây dựng tập kết quả từ những điều kiện đơn giản. Định nghĩa theo phần tử giữ cho phép tính, chứng minh và điều kiện lọc trong chương trình cùng một ý nghĩa.