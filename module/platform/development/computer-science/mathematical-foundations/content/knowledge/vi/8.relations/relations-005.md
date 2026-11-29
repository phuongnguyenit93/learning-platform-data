# Tính phản xạ, phi phản xạ, đối xứng và phản đối xứng

Một quan hệ không chỉ được mô tả bằng các cặp đang có. Ta còn có thể hỏi nó có những quy luật nào: mỗi đối tượng có liên hệ với chính nó không, liên hệ có đi ngược được không, và hai đối tượng khác nhau có thể liên hệ theo cả hai chiều không?

Bài học trình bày bốn tính chất của quan hệ hai ngôi trên cùng một tập:

- Phản xạ.
- Phi phản xạ.
- Đối xứng.
- Phản đối xứng.

Hai điểm cần phân biệt ngay từ đầu là: **không phản xạ chưa chắc phi phản xạ**, và **phản đối xứng không phải phủ định của đối xứng**.

## 1. Miền của quan hệ và ký hiệu

Cho tập $A$ và quan hệ:

$$
R\subseteq A\times A.
$$

Viết $aRb$ hoặc $R(a,b)$ để nói:

$$
(a,b)\in R.
$$

Các tính chất trong bài được xét với mọi phần tử thuộc cùng miền $A$. Với một quan hệ giữa hai loại đối tượng khác nhau, chẳng hạn $Users\times Groups$, việc đổi chỗ hai thành phần có thể không còn đúng kiểu. Vì vậy trước khi áp dụng các định nghĩa, cần xác định đây là quan hệ trên cùng một tập.

Các cặp dạng:

$$
(a,a)
$$

được gọi là cặp đường chéo. Chúng biểu diễn việc một đối tượng liên hệ với chính nó.

## 2. Tính phản xạ

Quan hệ $R$ phản xạ trên $A$ nếu:

$$
\forall a\in A:\quad aRa.
$$

Nghĩa là mọi cặp đường chéo đều thuộc $R$.

Với $A=\{1,2,3\}$, một quan hệ phản xạ bắt buộc chứa:

$$
(1,1),(2,2),(3,3).
$$

Ngoài các cặp đó, nó có thể chứa thêm những cặp khác. Phản xạ không có nghĩa là chỉ được liên hệ với chính mình.

### 2.1. Ví dụ

Trên số nguyên:

- Quan hệ bằng nhau phản xạ vì $a=a$.
- Quan hệ $\le$ phản xạ vì $a\le a$.

Trên một họ tập hợp, quan hệ $\subseteq$ phản xạ vì mọi tập là tập con của chính nó.

### 2.2. Cách bác bỏ phản xạ

Chỉ cần tìm một phần tử thiếu liên hệ với chính nó:

$$
\exists a\in A:\quad\neg aRa.
$$

Nếu $A=\{1,2,3\}$ mà $(3,3)\notin R$, quan hệ không phản xạ, dù hai cặp đường chéo còn lại đều có mặt.

### 2.3. Phải biết đầy đủ miền A

Quan hệ:

$$
R=\{(1,1),(2,2)\}
$$

phản xạ trên $\{1,2\}$, nhưng không phản xạ trên $\{1,2,3\}$.

Nếu chỉ suy miền từ những phần tử có xuất hiện trong các cặp, ta có thể bỏ quên một đối tượng không có liên kết nào. Kiểm tra phản xạ phải dùng miền được bài toán quy định.

## 3. Tính phi phản xạ

Quan hệ $R$ phi phản xạ trên $A$ nếu:

$$
\forall a\in A:\quad\neg aRa.
$$

Nghĩa là không có cặp đường chéo nào thuộc $R$.

### 3.1. Ví dụ

Trên số nguyên, quan hệ $<$ phi phản xạ vì không số nào nhỏ hơn chính nó.

Quan hệ $\ne$ cũng phi phản xạ vì $a\ne a$ luôn sai.

Trong mô hình tác vụ, nếu một tác vụ không được phép phụ thuộc trực tiếp vào chính nó, quan hệ phụ thuộc trực tiếp phải thỏa điều kiện phi phản xạ.

### 3.2. Phi phản xạ khác với không phản xạ

So sánh:

$$
\neg(\text{phản xạ})
\quad\leftrightarrow\quad
\exists a\in A:\neg aRa,
$$

và:

$$
\text{phi phản xạ}
\quad\leftrightarrow\quad
\forall a\in A:\neg aRa.
$$

Không phản xạ chỉ cần thiếu ít nhất một cặp đường chéo. Phi phản xạ yêu cầu thiếu tất cả các cặp đường chéo.

Ví dụ, với:

$$
A=\{1,2,3\},\qquad R=\{(1,1)\},
$$

quan hệ:

- Không phản xạ vì thiếu $(2,2)$ và $(3,3)$.
- Không phi phản xạ vì vẫn có $(1,1)$.

Vì vậy một quan hệ có thể không thuộc cả hai loại.

### 3.3. Cách bác bỏ phi phản xạ

Chỉ cần tìm một cặp đường chéo có mặt:

$$
\exists a\in A:\quad aRa.
$$

Với miền không rỗng, một quan hệ không thể vừa phản xạ vừa phi phản xạ. Trường hợp miền rỗng sẽ được xét riêng ở cuối bài.

## 4. Tính đối xứng

Quan hệ $R$ đối xứng trên $A$ nếu:

$$
\forall a,b\in A:\quad
(aRb\rightarrow bRa).
$$

Mỗi cặp có mặt phải có cặp đảo chiều tương ứng.

Nếu $(1,2)\in R$, phải có $(2,1)\in R$. Nếu cả hai đều không thuộc $R$, điều đó không vi phạm đối xứng.

Cũng có thể viết:

$$
\forall a,b\in A:\quad
(aRb\leftrightarrow bRa).
$$

Dạng kéo theo đã đủ vì các biến $a,b$ được lượng từ hóa tùy ý, nên nó cũng áp dụng khi đổi vai trò hai biến.

### 4.1. Ví dụ

- Quan hệ bằng nhau đối xứng: $a=b$ thì $b=a$.
- Quan hệ “có chung ít nhất một nhóm” đối xứng: nếu $u$ và $v$ có chung nhóm thì $v$ và $u$ có chung nhóm.
- Quan hệ $\ne$ đối xứng: $a\ne b$ thì $b\ne a$.

Đối xứng không yêu cầu phản xạ. Ví dụ, $\ne$ không liên hệ một đối tượng với chính nó.

### 4.2. Cách bác bỏ đối xứng

Cần một liên hệ chỉ có một chiều:

$$
\exists a,b\in A:\quad
 aRb\land\neg bRa.
$$

Ví dụ, $R=\{(1,2)\}$ trên $\{1,2,3\}$ không đối xứng vì $(2,1)$ không có mặt.

Chỉ tìm một cặp không thuộc quan hệ chưa đủ để bác bỏ đối xứng. Phải có cặp chiều thuận nhưng thiếu cặp chiều ngược.

## 5. Tính phản đối xứng

Quan hệ $R$ phản đối xứng trên $A$ nếu:

$$
\forall a,b\in A:\quad
((aRb\land bRa)\rightarrow a=b).
$$

Cách đọc:

> Nếu hai đối tượng liên hệ theo cả hai chiều thì chúng phải là cùng một đối tượng.

Tương đương: không có hai phần tử **phân biệt** liên hệ theo cả hai chiều.

### 5.1. Cặp đường chéo được phép có mặt

Với $a=b$, kết luận $a=b$ đã đúng. Vì vậy cặp $(a,a)$ không vi phạm phản đối xứng.

Một quan hệ có thể chứa mọi cặp đường chéo mà vẫn phản đối xứng. Quan hệ bằng nhau là ví dụ đơn giản.

### 5.2. Ví dụ quan hệ nhỏ hơn hoặc bằng

Trên số thực, nếu:

$$
a\le b\land b\le a,
$$

thì $a=b$. Vì vậy $\le$ phản đối xứng.

Nó không đối xứng: $1\le2$ đúng nhưng $2\le1$ sai.

Quan hệ bao hàm tập hợp cũng phản đối xứng:

$$
X\subseteq Y\land Y\subseteq X
\rightarrow X=Y.
$$

### 5.3. Cách bác bỏ phản đối xứng

Phải có hai đối tượng khác nhau cùng liên hệ theo cả hai chiều:

$$
\exists a,b\in A:\quad
 a\ne b\land aRb\land bRa.
$$

Ví dụ, $(1,2)$ và $(2,1)$ cùng thuộc $R$ sẽ bác bỏ phản đối xứng vì $1\ne2$.

Cặp $(1,1)$ một mình không phải phản ví dụ.

## 6. Phản đối xứng không phải không đối xứng

Hai tính chất hỏi hai điều khác nhau:

- Đối xứng: đã có một chiều thì phải có chiều ngược.
- Phản đối xứng: nếu có cả hai chiều thì hai đầu phải trùng nhau.

Một quan hệ có thể thỏa cả hai, chỉ thỏa một hoặc không thỏa tính chất nào.

Với $A=\{1,2,3\}$:

| Đối xứng? | Phản đối xứng? | Ví dụ |
|:---:|:---:|---|
| Có | Có | Chỉ các cặp $(1,1),(2,2),(3,3)$ |
| Có | Không | Quan hệ $\ne$ |
| Không | Có | Quan hệ $<$ |
| Không | Không | $\{(1,2),(2,1),(2,3)\}$ |

Ở hàng cuối:

- $(2,3)$ không có cặp ngược $(3,2)$, nên không đối xứng.
- $(1,2)$ và $(2,1)$ có mặt với hai đầu khác nhau, nên không phản đối xứng.

### 6.1. Nếu vừa đối xứng vừa phản đối xứng thì sao?

Nếu $aRb$, đối xứng cho $bRa$. Phản đối xứng sau đó cho $a=b$.

Vì vậy một quan hệ vừa đối xứng vừa phản đối xứng chỉ có thể chứa các cặp đường chéo. Nó có thể chứa tất cả, một số hoặc không có cặp đường chéo nào.

Chỉ khi bổ sung phản xạ, nó mới phải là toàn bộ quan hệ bằng nhau trên $A$.

### 6.2. Phân biệt thêm với bất đối xứng

Một thuật ngữ khác là **bất đối xứng**, được định nghĩa:

$$
\forall a,b\in A:\quad
(aRb\rightarrow\neg bRa).
$$

Điều kiện này cấm cả liên hệ hai chiều giữa hai phần tử khác nhau lẫn cặp đường chéo. Nó tương đương với việc quan hệ vừa phi phản xạ vừa phản đối xứng.

Quan hệ $<$ bất đối xứng. Quan hệ $\le$ phản đối xứng nhưng không bất đối xứng vì có $a\le a$.

Bất đối xứng cũng không có nghĩa đơn giản là “không đối xứng”. Tên gọi gần nhau cần được đối chiếu bằng công thức.

## 7. Đọc các tính chất trên đồ thị có hướng

Biểu diễn mỗi phần tử của $A$ bằng một đỉnh. Với $(a,b)\in R$, vẽ cạnh có hướng từ $a$ đến $b$.

Khi đó:

| Tính chất | Dấu hiệu trên đồ thị |
|---|---|
| Phản xạ | Mọi đỉnh đều có cạnh tự nối |
| Phi phản xạ | Không đỉnh nào có cạnh tự nối |
| Đối xứng | Mỗi cạnh giữa hai đỉnh có cạnh ngược tương ứng |
| Phản đối xứng | Không có cặp cạnh ngược giữa hai đỉnh phân biệt |

Cạnh tự nối không gây vấn đề cho đối xứng: cặp đảo của $(a,a)$ chính là nó. Nó cũng không gây vấn đề cho phản đối xứng.

### Phản đối xứng không có nghĩa không có chu trình

Xét:

$$
R=\{(1,2),(2,3),(3,1)\}.
$$

Không có cặp ngược nào giữa hai đỉnh khác nhau, nên quan hệ phản đối xứng. Nhưng đồ thị có chu trình:

$$
1\to2\to3\to1.
$$

Vì vậy nếu bài toán yêu cầu đồ thị phụ thuộc không có chu trình, phản đối xứng một mình chưa đủ. Nó chỉ loại liên hệ hai chiều trực tiếp giữa hai đối tượng khác nhau.

## 8. Đọc các tính chất trên ma trận

Cho tập hữu hạn được liệt kê:

$$
A=\{a_1,\ldots,a_n\}.
$$

Ma trận quan hệ $M$ được định nghĩa:

$$
M_{ij}=
\begin{cases}
1,&(a_i,a_j)\in R,\\
0,&(a_i,a_j)\notin R.
\end{cases}
$$

Các điều kiện tương ứng:

- Phản xạ: mọi phần tử trên đường chéo chính bằng 1.
- Phi phản xạ: mọi phần tử trên đường chéo chính bằng 0.
- Đối xứng: $M_{ij}=M_{ji}$ với mọi $i,j$.
- Phản đối xứng: với $i\ne j$, không được có đồng thời $M_{ij}=1$ và $M_{ji}=1$.

### Ví dụ một quan hệ không thỏa cả bốn tính chất

Cho:

$$
A=\{1,2,3\},
$$

$$
R=\{(1,1),(2,2),(1,2),(2,1),(2,3)\}.
$$

Ma trận theo thứ tự 1, 2, 3:

$$
M=
\begin{pmatrix}
1&1&0\\
1&1&1\\
0&0&0
\end{pmatrix}.
$$

Kiểm tra:

| Tính chất | Kết quả | Nhân chứng hoặc lý do |
|---|:---:|---|
| Phản xạ | Không | $M_{33}=0$ |
| Phi phản xạ | Không | $M_{11}=1$ |
| Đối xứng | Không | $M_{23}=1$ nhưng $M_{32}=0$ |
| Phản đối xứng | Không | $M_{12}=M_{21}=1$ và $1\ne2$ |

Không có yêu cầu rằng một quan hệ bất kỳ phải thuộc ít nhất một trong bốn loại này.

## 9. Bảng các quan hệ điển hình

Xét trên cùng tập $A=\{1,2,3\}$:

| Quan hệ | Phản xạ | Phi phản xạ | Đối xứng | Phản đối xứng |
|---|:---:|:---:|:---:|:---:|
| $=$ | Có | Không | Có | Có |
| $\le$ | Có | Không | Không | Có |
| $<$ | Không | Có | Không | Có |
| $\ne$ | Không | Có | Có | Không |
| $\varnothing$ | Không | Có | Có | Có |
| $A\times A$ | Có | Không | Có | Không |
| $\{(1,1)\}$ | Không | Không | Có | Có |

### Vì sao quan hệ rỗng đối xứng và phản đối xứng?

Không có cặp $(a,b)$ nào thuộc quan hệ. Vì vậy không có cạnh chiều thuận để vi phạm yêu cầu đối xứng, cũng không có hai chiều giữa hai phần tử phân biệt để vi phạm phản đối xứng.

Các phát biểu kéo theo có tiền đề không bao giờ đúng vẫn đúng. Điều này không làm quan hệ rỗng phản xạ trên miền không rỗng, vì phản xạ trực tiếp yêu cầu các cặp đường chéo phải có mặt.

## 10. Kiểm tra một quan hệ hữu hạn bằng thuật toán

Giả sử đã biết đầy đủ tập hữu hạn $A$, và $R$ thật sự là tập con của $A\times A$.

```text
reflexive = true
irreflexive = true
symmetric = true
antisymmetric = true

for a in A:
    if (a, a) is not in R:
        reflexive = false
    if (a, a) is in R:
        irreflexive = false

for each (a, b) in R:
    if (b, a) is not in R:
        symmetric = false
    if a != b and (b, a) is in R:
        antisymmetric = false
```

Các điều kiện trong mã phản ánh trực tiếp định nghĩa:

- Muốn phản xạ phải kiểm tra cả các phần tử có thể chưa xuất hiện trong cặp nào.
- Muốn phi phản xạ phải loại mọi cặp đường chéo.
- Muốn đối xứng chỉ cần kiểm tra cặp đảo của mỗi cặp có mặt.
- Muốn phản đối xứng phải chú ý điều kiện hai đầu khác nhau.

Nếu phép kiểm tra một cặp thuộc $R$ có chi phí trung bình hằng số, chẳng hạn với một tập băm phù hợp, số thao tác kiểm tra có bậc $O(|A|+|R|)$. Nếu đã dùng ma trận, kiểm tra toàn bộ tính đối xứng và phản đối xứng theo các vị trí có thể dùng $O(|A|^2)$ thời gian.

Chi phí thực tế phụ thuộc cách lưu quan hệ; định nghĩa toán học không quy định sẵn một cấu trúc dữ liệu duy nhất.

## 11. Tính chất của dữ liệu hiện tại và quy tắc của mô hình

Một quan hệ trong dữ liệu hiện tại có thể tình cờ đối xứng. Điều đó không tự chứng minh mọi trạng thái mà hệ thống cho phép đều đối xứng.

Ví dụ, quan hệ theo dõi giữa người dùng có thể có các cặp theo dõi nhau ở dữ liệu hiện tại, nhưng thao tác theo dõi một chiều có thể tạo trạng thái không đối xứng nếu nghiệp vụ cho phép.

Ngược lại, nếu mô hình quy định liên kết là hai chiều, mọi thao tác thêm hoặc xóa phải duy trì điều kiện đó.

### Ví dụ cần kiểm tra giả thiết tồn tại

Định nghĩa:

$$
SameGroup(u,v)
\leftrightarrow
\exists g\;(Member(u,g)\land Member(v,g)).
$$

Quan hệ này luôn đối xứng vì đổi $u,v$ không thay điều kiện có chung nhóm.

Nhưng nó chỉ phản xạ trên toàn tập người dùng nếu mỗi người đều thuộc ít nhất một nhóm. Một người chưa có nhóm sẽ không có $SameGroup(u,u)$.

Cùng một tên gọi dễ gợi cảm giác “chắc là phản xạ”, nhưng kết luận phải đi từ định nghĩa và các giả thiết thật sự được nêu.

## 12. Trường hợp miền rỗng

Nếu:

$$
A=\varnothing,
$$

thì chỉ có quan hệ $R=\varnothing$ trên $A$.

Mọi phát biểu phổ quát trong bốn định nghĩa đều đúng vì không có phần tử nào để làm phản ví dụ. Do đó quan hệ này vừa phản xạ, vừa phi phản xạ, vừa đối xứng, vừa phản đối xứng.

Điều đó không mâu thuẫn với nhận xét phản xạ và phi phản xạ loại trừ nhau trên miền không rỗng. Chính giả thiết miền không rỗng đã cho phép chọn một phần tử để thấy hai yêu cầu đường chéo xung đột.

Khi dùng các mệnh đề tổng quát về tính chất quan hệ, cần giữ rõ giả thiết về miền rỗng hay không rỗng.

## 13. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Đồng nhất không phản xạ với phi phản xạ | Thiếu một cặp khác với thiếu mọi cặp đường chéo | Phân biệt lượng từ tồn tại và phổ quát |
| Coi phản đối xứng là không đối xứng | Hai tính chất không phải phủ định của nhau | Kiểm tra bằng công thức và hai phần tử phân biệt |
| Cấm cặp $(a,a)$ khi kiểm tra phản đối xứng | Định nghĩa cho phép hai chiều khi hai đầu trùng nhau | Chỉ bác bỏ khi $a\ne b$ |
| Suy ra không có chu trình từ phản đối xứng | Chu trình dài hơn hai vẫn có thể tồn tại | Kiểm tra điều kiện không chu trình riêng |
| Suy miền từ các cặp xuất hiện | Bỏ sót phần tử không có liên kết | Dùng tập nền $A$ được khai báo |
| Bác bỏ đối xứng chỉ vì thiếu một cặp | Có thể chiều ngược cũng thiếu | Cần một cặp có mặt và cặp đảo không có mặt |
| Kiểm tra vài cặp rồi kết luận tính chất phổ quát | Có thể còn cặp vi phạm | Dùng định nghĩa tổng quát hoặc vét cạn miền hữu hạn đầy đủ |
| Áp dụng trực tiếp trên hai miền khác loại | Cặp đảo có thể sai kiểu | Xác định quan hệ trên cùng tập trước |

## 14. Bài tập tự kiểm tra

### Bài 1: Quan hệ có đủ đường chéo và một cạnh một chiều

Cho:

$$
A=\{a,b\},
\qquad
R=\{(a,a),(b,b),(a,b)\}.
$$

Phân loại theo bốn tính chất.

**Gợi ý đáp án:** phản xạ; không phi phản xạ; không đối xứng vì thiếu $(b,a)$; phản đối xứng vì không có hai chiều giữa $a,b$.

### Bài 2: Hai cạnh ngược nhau

Trên $A=\{a,b\}$ với $a\ne b$, cho:

$$
R=\{(a,b),(b,a)\}.
$$

**Gợi ý đáp án:** không phản xạ; phi phản xạ; đối xứng; không phản đối xứng.

### Bài 3: Không thuộc cả phản xạ lẫn phi phản xạ

Tạo một quan hệ trên $\{1,2\}$ không phản xạ và cũng không phi phản xạ.

**Gợi ý đáp án:** $R=\{(1,1)\}$. Thiếu $(2,2)$ nên không phản xạ, nhưng có $(1,1)$ nên không phi phản xạ.

### Bài 4: Phản ví dụ đúng cho phản đối xứng

Cặp $(2,2)$ có đủ để bác bỏ phản đối xứng không? Nếu không, cần kiểu cặp nào?

**Gợi ý đáp án:** không. Cần hai phần tử phân biệt $a,b$ với cả $(a,b)$ và $(b,a)$ cùng thuộc quan hệ.

### Bài 5: Hai tính chất đồng thời

Chứng minh nếu một quan hệ vừa đối xứng vừa phản đối xứng thì mọi cặp thuộc nó đều có dạng $(a,a)$.

**Gợi ý đáp án:** nếu $aRb$, đối xứng cho $bRa$. Phản đối xứng từ hai chiều cho $a=b$. Không suy ra mọi cặp đường chéo đều có mặt nếu chưa có giả thiết phản xạ.

## 15. Cách đọc một yêu cầu về tính chất quan hệ

Khi gặp một quan hệ mới, có thể kiểm tra theo thứ tự:

1. Xác định đúng tập nền $A$ và ý nghĩa $aRb$.
2. Xem các cặp đường chéo: tất cả có mặt, tất cả vắng mặt hay chỉ có một phần?
3. Với mỗi cặp có mặt, xem cặp đảo có mặt không.
4. Nếu có cả hai chiều, kiểm tra hai đầu có thật sự khác nhau không.
5. Khi bác bỏ một tính chất, nêu đúng nhân chứng theo phủ định của định nghĩa.
6. Phân biệt tính chất của quan hệ hiện tại với quy tắc phải giữ ở mọi trạng thái hệ thống.

Các công thức lượng từ cho biết chính xác điều phải kiểm tra. Đồ thị và ma trận giúp nhìn các điều kiện đó rõ hơn, còn ví dụ đối chiếu giúp tránh nhầm những tên gọi có vẻ đối lập nhưng thực chất biểu diễn các yêu cầu khác nhau.