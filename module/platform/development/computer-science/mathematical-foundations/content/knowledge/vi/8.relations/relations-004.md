# Quan hệ ngược và phép hợp thành quan hệ

Từ danh sách “người học đăng ký khóa học”, ta có thể đọc ngược để hỏi một khóa có những người học nào. Nếu biết thêm “khóa học đề cập chủ đề”, ta có thể nối hai quan hệ để tìm người học đã đăng ký ít nhất một khóa đề cập một chủ đề. Hai thao tác này tương ứng với quan hệ ngược và hợp thành quan hệ.

Bài học thuộc chương **Quan hệ**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là thao tác chính xác trên các tập cặp, giữ đúng miền của mỗi bước và hiểu vai trò của phần tử trung gian. Ta cũng sẽ chứng minh các tính chất đại số cơ bản và phân biệt quan hệ ngược với hàm ngược.

## 1. Nhắc lại quan hệ và các miền liên quan

Một quan hệ từ \(A\) đến \(B\) là tập:

\[
R\subseteq A\times B.
\]

Cặp \((a,b)\in R\) có thể viết \(aRb\).

Trong bài này:

\[
dom(R)=\{a\in A\mid\exists b\in B,\ aRb\},
\]

\[
ran(R)=\{b\in B\mid\exists a\in A,\ aRb\}.
\]

Hai tập này chứa những phần tử thực sự xuất hiện ở vị trí đầu và vị trí sau của các cặp. Chúng có thể nhỏ hơn các miền đã khai báo \(A,B\).

Vì cặp có thứ tự, đổi chiều hoặc nối quan hệ đều phải giữ đúng vai trò của từng vị trí.

## 2. Quan hệ ngược: đảo hai tọa độ

Cho \(R\subseteq A\times B\). **Quan hệ ngược** của \(R\), ký hiệu \(R^{-1}\), được định nghĩa:

\[
\boxed{R^{-1}=\{(b,a)\in B\times A\mid(a,b)\in R\}.}
\]

Do đó:

\[
bR^{-1}a\iff aRb.
\]

Miền xuất phát và tập đích đổi vai trò:

\[
R^{-1}\subseteq B\times A.
\]

### Ví dụ

Cho:

\[
R=\{(\text{An},c_1),(\text{An},c_2),(\text{Bình},c_2)\}.
\]

Khi ấy:

\[
R^{-1}
=\{(c_1,\text{An}),(c_2,\text{An}),(c_2,\text{Bình})\}.
\]

Quan hệ ban đầu trả lời “người học này đăng ký những khóa nào?”. Quan hệ ngược trả lời “khóa học này có những người học nào?”.

Đảo quan hệ không chỉ đổi thứ tự liệt kê các cặp; phải đổi vị trí hai thành phần trong từng cặp.

## 3. Các tính chất trực tiếp của quan hệ ngược

### 3.1. Đảo hai lần trở về ban đầu

\[
\boxed{(R^{-1})^{-1}=R.}
\]

Thật vậy, cặp \((a,b)\) qua hai lần đổi vị trí lại thành \((a,b)\).

### 3.2. Miền thực sự có liên hệ đổi vai trò

\[
dom(R^{-1})=ran(R),
\]

\[
ran(R^{-1})=dom(R).
\]

Những đối tượng xuất hiện ở vị trí sau của \(R\) chính là những đối tượng xuất hiện ở vị trí đầu của \(R^{-1}\).

### 3.3. Đảo quan hệ rỗng và quan hệ đầy đủ

\[
\varnothing^{-1}=\varnothing,
\]

\[
(A\times B)^{-1}=B\times A.
\]

Với \(R_1,R_2\subseteq A\times B\), việc đảo cũng giữ phép hợp và giao:

\[
(R_1\cup R_2)^{-1}=R_1^{-1}\cup R_2^{-1},
\]

\[
(R_1\cap R_2)^{-1}=R_1^{-1}\cap R_2^{-1}.
\]

Một cặp thuộc hợp hoặc giao ban đầu khi và chỉ khi cặp đảo đáp ứng đúng điều kiện tương ứng trong các quan hệ ngược.

## 4. Quan hệ ngược chưa chắc là hàm ngược

Đồ thị của một hàm \(f:A\to B\) là quan hệ:

\[
G_f=\{(a,f(a))\mid a\in A\}.
\]

Luôn có thể đảo các cặp để tạo \(G_f^{-1}\). Nhưng muốn \(G_f^{-1}\) biểu diễn một hàm từ **toàn bộ \(B\)** đến \(A\), cần mỗi \(b\in B\) có đúng một tiền ảnh.

### 4.1. Nhiều tiền ảnh làm đầu ra không duy nhất

Nếu:

\[
f(1)=a,
\qquad f(2)=a,
\]

thì quan hệ ngược chứa \((a,1)\) và \((a,2)\). Đầu vào \(a\) có hai đầu ra, nên không là hàm ngược.

### 4.2. Không có tiền ảnh làm hàm chưa xác định trên toàn tập đích

Nếu \(B=\{a,b,c\}\), nhưng hàm chỉ nhận các giá trị \(a,b\), thì quan hệ ngược không có cặp bắt đầu bằng \(c\). Nó không xác định một hàm trên toàn \(B\).

Đồ thị quan hệ ngược là đồ thị của một hàm \(B\to A\) khi hàm ban đầu vừa đơn ánh vừa toàn ánh, tức song ánh.

Ký hiệu \(R^{-1}\) của quan hệ vì vậy không tự khẳng định khả năng “hoàn tác” như hàm ngược.

## 5. Hợp thành quan hệ: nối qua một đối tượng trung gian

Cho:

\[
R\subseteq A\times B,
\qquad
S\subseteq B\times C.
\]

**Hợp thành** của \(R\) rồi \(S\) là quan hệ từ \(A\) đến \(C\):

\[
\boxed{
S\circ R
=\{(a,c)\in A\times C\mid
\exists b\in B,\ (a,b)\in R\land(b,c)\in S\}.
}
\]

Quy ước của bài:

\[
\boxed{S\circ R\text{ nghĩa là đi theo }R\text{ trước, rồi theo }S.}
\]

Có thể đọc theo đường đi:

```text
A --R--> B --S--> C

Hợp thành từ A đến C: S ∘ R
```

Một số tài liệu chọn ký hiệu hoặc quy ước khác. Khi đọc, phải kiểm tra định nghĩa; không suy thứ tự chỉ từ vị trí viết trên giấy.

### 5.1. Vai trò của lượng từ tồn tại

Cặp \((a,c)\) thuộc hợp thành nếu có **ít nhất một** \(b\) nối được hai bước. Không cần mọi \(b\) đều nối được, cũng không cần \(b\) duy nhất.

Hai cặp dùng để nối phải có cùng phần tử trung gian:

\[
(a,b)\in R,
\qquad
(b,c)\in S.
\]

Nếu có \((a,b_1)\in R\) và \((b_2,c)\in S\) với \(b_1\ne b_2\), hai cặp ấy chưa tạo thành một đường nối.

## 6. Ví dụ đầy đủ: người học, khóa học và chủ đề

Cho các miền:

- \(A\): người học An, Bình, Chi.
- \(B\): các khóa \(c_1,c_2,c_3\).
- \(C\): các chủ đề Logic, Tập hợp, Đồ thị.

Quan hệ đăng ký:

\[
R=\{
(\text{An},c_1),(\text{An},c_2),
(\text{Bình},c_2),(\text{Chi},c_3)
\}.
\]

Quan hệ khóa học đề cập chủ đề:

\[
S=\{
(c_1,\text{Logic}),
(c_2,\text{Logic}),(c_2,\text{Tập hợp}),
(c_3,\text{Đồ thị})
\}.
\]

Các đường nối là:

| Người học | Khóa trung gian | Chủ đề |
|---|---|---|
| An | \(c_1\) | Logic |
| An | \(c_2\) | Logic |
| An | \(c_2\) | Tập hợp |
| Bình | \(c_2\) | Logic |
| Bình | \(c_2\) | Tập hợp |
| Chi | \(c_3\) | Đồ thị |

Vậy:

\[
S\circ R=\{
(\text{An},\text{Logic}),
(\text{An},\text{Tập hợp}),
(\text{Bình},\text{Logic}),
(\text{Bình},\text{Tập hợp}),
(\text{Chi},\text{Đồ thị})
\}.
\]

Có sáu đường qua khóa học nhưng chỉ năm cặp kết quả. Cặp An–Logic có hai nhân chứng trung gian, nhưng tập hợp chỉ giữ một bản của cặp ấy.

Ý nghĩa chính xác của hợp thành là “người học đăng ký ít nhất một khóa đề cập chủ đề”. Nó chưa khẳng định người học đã hoàn thành khóa hoặc đã thành thạo chủ đề, vì hai quan hệ ban đầu không chứa những thông tin đó.

## 7. Hợp thành không giao hoán

Nói chung:

\[
S\circ R\ne R\circ S.
\]

Khi các miền khác nhau, phép hợp thành đảo thứ tự có thể không phù hợp với các miền đã khai báo. Ngay trên cùng một tập, hai kết quả vẫn có thể khác nhau.

Lấy quan hệ trên \(A=\{1,2,3\}\):

\[
R=\{(1,2)\},
\qquad
S=\{(2,3)\}.
\]

Đi theo \(R\) rồi \(S\) có đường \(1\to2\to3\), nên:

\[
S\circ R=\{(1,3)\}.
\]

Đi theo \(S\) rồi \(R\) không có phần tử trung gian phù hợp, nên:

\[
R\circ S=\varnothing.
\]

Đây là một phản ví dụ đủ để bác bỏ luật giao hoán nói chung.

## 8. Hợp thành có tính kết hợp

Cho:

\[
R\subseteq A\times B,
\quad S\subseteq B\times C,
\quad T\subseteq C\times D.
\]

Ta có:

\[
\boxed{T\circ(S\circ R)=(T\circ S)\circ R.}
\]

Hai cách đặt ngoặc đều chọn cặp \((a,d)\) có các phần tử trung gian \(b\in B,c\in C\) sao cho:

\[
aRb,
\qquad bSc,
\qquad cTd.
\]

Cụ thể:

\[
\begin{aligned}
(a,d)\in T\circ(S\circ R)
&\iff\exists c\in C\;\exists b\in B,
\quad aRb\land bSc\land cTd,\\
(a,d)\in(T\circ S)\circ R
&\iff\exists b\in B\;\exists c\in C,
\quad aRb\land bSc\land cTd.
\end{aligned}
\]

Hai lượng từ tồn tại có thể đổi chỗ, nên hai điều kiện tương đương.

Tính kết hợp cho phép viết \(T\circ S\circ R\) khi các miền nối đúng. Nó không cho phép đổi thứ tự \(R,S,T\).

## 9. Quan hệ đồng nhất và quan hệ rỗng

### 9.1. Quan hệ đồng nhất

Trên tập \(A\), đặt:

\[
\Delta_A=\{(a,a)\mid a\in A\}.
\]

Với \(R\subseteq A\times B\):

\[
\boxed{R\circ\Delta_A=R,}
\]

\[
\boxed{\Delta_B\circ R=R.}
\]

Đi theo quan hệ đồng nhất không thay đối tượng, nên không thay kết quả của bước \(R\).

### 9.2. Hợp thành với quan hệ rỗng

Nếu một trong hai quan hệ không có cặp nào, không thể tạo đường nối:

\[
S\circ\varnothing=\varnothing,
\qquad
\varnothing\circ R=\varnothing,
\]

với các miền tương ứng đã được xác định.

Chiều ngược lại không đúng: hợp thành rỗng chưa buộc một quan hệ ban đầu rỗng.

Ví dụ:

\[
R=\{(a,b_1)\},
\qquad
S=\{(b_2,c)\},
\qquad b_1\ne b_2.
\]

Cả hai đều không rỗng nhưng không có phần tử trung gian chung, nên \(S\circ R=\varnothing\).

## 10. Quan hệ ngược của một hợp thành

Với các miền phù hợp:

\[
\boxed{(S\circ R)^{-1}=R^{-1}\circ S^{-1}.}
\]

Đảo một đường đi hai bước phải đảo cả chiều từng bước lẫn thứ tự các bước:

```text
Đi xuôi:   A --R--> B --S--> C
Đi ngược:  C --S⁻¹--> B --R⁻¹--> A
```

Chứng minh bằng cặp:

\[
\begin{aligned}
(c,a)\in(S\circ R)^{-1}
&\iff(a,c)\in S\circ R\\
&\iff\exists b\in B,\ aRb\land bSc\\
&\iff\exists b\in B,\ cS^{-1}b\land bR^{-1}a\\
&\iff(c,a)\in R^{-1}\circ S^{-1}.
\end{aligned}
\]

Không được viết thứ tự giữ nguyên \(S^{-1}\circ R^{-1}\) theo quán tính; biểu thức đó còn có thể sai miền.

### 10.1. Hợp thành với quan hệ ngược không luôn là đồng nhất

Chọn:

\[
A=\{1,2\},\quad B=\{x\},
\]

\[
R=\{(1,x),(2,x)\}.
\]

Khi đó:

\[
R^{-1}\circ R
=\{(1,1),(1,2),(2,1),(2,2)\},
\]

vì mọi cặp đầu vào đều nối qua cùng \(x\). Kết quả lớn hơn \(\Delta_A\).

Quan hệ ngược chỉ đảo liên hệ. Nó không có luật triệt tiêu như nghịch đảo của một phép biến đổi song ánh. Với đồ thị của một hàm song ánh, hai phép hợp thành với hàm ngược mới cho các quan hệ đồng nhất trên hai miền.

## 11. Phân phối qua hợp, nhưng không tùy ý qua giao

Với các miền chung thích hợp:

\[
S\circ(R_1\cup R_2)
=(S\circ R_1)\cup(S\circ R_2),
\]

\[
(S_1\cup S_2)\circ R
=(S_1\circ R)\cup(S_2\circ R).
\]

Một đường dùng cạnh thuộc hợp khi nó dùng cạnh từ ít nhất một quan hệ thành phần.

Với giao, vấn đề là hai kết quả có thể dùng **hai nhân chứng trung gian khác nhau**.

Ví dụ:

\[
R=\{(a,b_1),(a,b_2)\},
\]

\[
S_1=\{(b_1,c)\},
\qquad
S_2=\{(b_2,c)\},
\qquad b_1\ne b_2.
\]

Ta có:

\[
S_1\circ R=S_2\circ R=\{(a,c)\},
\]

nên giao hai kết quả là \(\{(a,c)\}\). Nhưng \(S_1\cap S_2=\varnothing\), nên:

\[
(S_1\cap S_2)\circ R=\varnothing.
\]

Do đó, không có luật phân phối bằng nhau qua giao trong trường hợp tổng quát. Khi biến đổi hợp thành, phải theo dõi cùng một hay khác nhau ở các phần tử trung gian.

## 12. Cách tính trên quan hệ hữu hạn

### 12.1. Đảo quan hệ

```text
function inverse(R):
    result = empty set
    for each (a, b) in R:
        add (b, a) to result
    return result
```

### 12.2. Hợp thành theo quy ước đi R trước

```text
function compose(S, R):
    result = empty set

    for each (a, b) in R:
        for each (b2, c) in S:
            if b == b2:
                add (a, c) to result

    return result
```

Việc thêm vào tập kết quả tự loại các cặp trùng nhau do nhiều đường trung gian.

Có hai phía để kiểm tra tính đúng:

- Mọi cặp được thêm đều có nhân chứng \(b=b2\), nên thuộc hợp thành theo định nghĩa.
- Mọi cặp thuộc hợp thành đều có ít nhất một cặp cạnh làm nhân chứng; hai vòng lặp sẽ xét chúng, nên cặp kết quả không bị bỏ sót.

Cách duyệt trực tiếp so sánh \(|R||S|\) cặp cạnh. Số cặp kết quả vẫn không vượt \(|A||C|\) khi các miền hữu hạn, vì kết quả là tập con của \(A\times C\).

## 13. Cách nhìn bằng ma trận Boolean

Nếu \(A,B,C\) hữu hạn, đặt ma trận \(M_R\) có hàng theo \(A\), cột theo \(B\), và \(M_S\) có hàng theo \(B\), cột theo \(C\).

Giá trị một ô bằng \(1\) khi cặp tương ứng thuộc quan hệ. Khi đó:

\[
M_{S\circ R}[i,k]
=
\bigvee_j\bigl(M_R[i,j]\land M_S[j,k]\bigr).
\]

Để có liên hệ từ \(i\) đến \(k\), cần có ít nhất một vị trí trung gian \(j\) mà cả hai cạnh đều có mặt.

Đây là phép nhân Boolean: dùng “và” để nối hai bước, dùng “hoặc” để gom các lựa chọn trung gian. Nếu dùng cộng và nhân số nguyên thông thường trên các ma trận \(0,1\), kết quả đếm số phần tử trung gian nối được; muốn biết tư cách thành viên quan hệ, ta chỉ cần kết quả có lớn hơn \(0\) hay không.

Với quy ước hàng là điểm đầu và cột là điểm cuối, công thức xét \(M_R\) rồi \(M_S\), dù tên quan hệ hợp thành viết \(S\circ R\). Giữ định nghĩa tọa độ sẽ tránh nhầm thứ tự.

## 14. Những lỗi thường gặp

### 14.1. Đọc ký hiệu hợp thành trái sang phải mà không kiểm tra quy ước

Trong bài này, \(S\circ R\) đi \(R\) trước. Hãy viết đường miền \(A\to B\to C\) trước khi tính.

### 14.2. Nối hai cặp không có cùng phần tử trung gian

Cần \((a,b)\in R\) và \((b,c)\in S\). Chỉ việc hai quan hệ đều không rỗng chưa đủ.

### 14.3. Giữ nhiều bản của một cặp trong quan hệ kết quả

Nhiều đường có thể dẫn đến cùng cặp. Hợp thành quan hệ là tập các cặp, không phải danh sách đường đi có đếm lặp.

### 14.4. Tự áp dụng giao hoán hoặc triệt tiêu

Hợp thành có tính kết hợp, nhưng không giao hoán nói chung. Hợp thành với quan hệ ngược cũng không mặc nhiên cho đồng nhất.

### 14.5. Suy diễn ý nghĩa mạnh hơn dữ liệu ban đầu

Quan hệ người học–khóa và khóa–chủ đề cho một đường liên hệ qua khóa, chưa chứng minh kết quả học tập. Tên của hợp thành phải phản ánh đúng lượng từ “có ít nhất một phần tử trung gian”.

### 14.6. Nhầm hợp thành với hợp hai tập cặp

\(R\cup S\) gom các cặp ban đầu khi đặt chúng trong một miền tập hợp phù hợp. \(S\circ R\) tạo các cặp đầu–cuối mới qua bước trung gian. Hai thao tác có định nghĩa khác nhau.

## 15. Bài tập có lời giải

### Bài 1: Tính quan hệ ngược

Cho \(R=\{(1,a),(2,a),(2,b)\}\). Tính \(R^{-1}\).

**Lời giải:**

\[
R^{-1}=\{(a,1),(a,2),(b,2)\}.
\]

### Bài 2: Nối qua trung gian

Cho:

\[
R=\{(1,a),(2,b),(3,a)\},
\qquad
S=\{(a,x),(a,y),(b,y)\}.
\]

Tính \(S\circ R\).

**Lời giải:**

\[
S\circ R=\{(1,x),(1,y),(2,y),(3,x),(3,y)\}.
\]

Mỗi cặp được tạo bằng cách nối đúng ký hiệu trung gian \(a\) hoặc \(b\).

### Bài 3: Nhiều nhân chứng, một cặp

Cho \(R=\{(1,a),(1,b)\}\), \(S=\{(a,x),(b,x)\}\). Hợp thành có bao nhiêu cặp?

**Lời giải:** chỉ một cặp \((1,x)\), dù có hai đường qua \(a\) và \(b\). Tập hợp không đếm cặp lặp.

### Bài 4: Hai quan hệ không rỗng

Từ \(R\ne\varnothing\), \(S\ne\varnothing\), có suy ra \(S\circ R\ne\varnothing\) không?

**Lời giải:** không. Lấy \(R=\{(1,a)\}\), \(S=\{(b,x)\}\) với \(a\ne b\). Không có trung gian chung nên hợp thành rỗng.

### Bài 5: Đúng thứ tự quan hệ ngược

Điền công thức:

\[
(S\circ R)^{-1}=?
\]

**Lời giải:** \(R^{-1}\circ S^{-1}\). Đi ngược phải đi theo \(S^{-1}\) trước, rồi theo \(R^{-1}\), phù hợp quy ước hợp thành đã chọn.

### Bài 6: Hợp thành với đồng nhất

Với \(R\subseteq A\times B\), điền miền cho các quan hệ đồng nhất:

\[
R\circ\Delta_{?}=R,
\qquad
\Delta_{?}\circ R=R.
\]

**Lời giải:** lần lượt là \(A\) và \(B\). Đồng nhất ở phía đi trước giữ nguyên đầu vào thuộc \(A\); đồng nhất ở phía đi sau giữ nguyên đầu ra thuộc \(B\).

### Bài 7: Có phải hàm ngược không?

Một hàm từ \(\{1,2\}\) đến \(\{a\}\) gửi cả hai đầu vào đến \(a\). Quan hệ ngược có là hàm không?

**Lời giải:** không. Nó chứa \((a,1)\) và \((a,2)\), nên đầu vào \(a\) có hai đầu ra khác nhau.

### Bài 8: Kiểm tra phép phân phối qua giao

Vì sao hai điều kiện “có đường qua \(S_1\)” và “có đường qua \(S_2\)” chưa bảo đảm có đường qua \(S_1\cap S_2\)?

**Lời giải:** hai đường có thể dùng hai phần tử trung gian khác nhau. Muốn đi qua giao, cần cùng một cạnh của cả \(S_1\) và \(S_2\) ở bước tương ứng. Hai chứng cứ tồn tại độc lập chưa bảo đảm điều đó.

## 16. Điều cần giữ khi thao tác quan hệ

Quan hệ ngược đổi chiều từng cặp. Hợp thành tạo liên hệ đầu–cuối bằng sự tồn tại của một phần tử trung gian chung. Với quy ước \(S\circ R\), luôn đi \(R\) trước rồi \(S\).

Hãy kiểm tra miền, thứ tự bước và danh tính phần tử trung gian trước khi biến đổi. Tính kết hợp, quan hệ đồng nhất và luật đảo hợp thành giúp tổ chức lập luận; các phép giao hoán hoặc triệt tiêu chỉ được dùng khi có điều kiện riêng bảo đảm.