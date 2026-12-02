# Phần tử tối tiểu, tối đại, nhỏ nhất và lớn nhất

Trong một tập có thứ tự, câu hỏi “phần tử nào nhỏ nhất?” chỉ có nghĩa khi ta nói rõ quan hệ so sánh. Với số thực và thứ tự thông thường, hai phần tử bất kỳ luôn so sánh được. Với quan hệ chia hết, bao hàm tập hợp hoặc phụ thuộc giữa công việc, điều này không còn đúng: hai phần tử có thể không so sánh được.

Vì thế, toán học phân biệt **tối tiểu** với **nhỏ nhất**, đồng thời phân biệt **tối đại** với **lớn nhất**. Sự phân biệt này giúp mô tả chính xác các trạng thái không thể cải thiện, các công việc có thể thực hiện trước, và những phương án tốt nhưng không có một phương án đứng đầu mọi phương án khác.

## 1. Bối cảnh: luôn xác định tập và quan hệ

Cho tập có thứ tự bộ phận $(P,\preceq)$ và tập con $A\subseteq P$. Quan hệ $\preceq$ có ba tính chất:

- Phản xạ: $x\preceq x$.
- Phản đối xứng: nếu $x\preceq y$ và $y\preceq x$ thì $x=y$.
- Bắc cầu: nếu $x\preceq y$ và $y\preceq z$ thì $x\preceq z$.

Ta dùng ký hiệu thứ tự nghiêm ngặt

$$
x\prec y\quad\Longleftrightarrow\quad x\preceq y\text{ và }x\ne y.
$$

Các khái niệm trong bài đều được xét **trong tập $A$**, bằng quan hệ thừa hưởng từ $P$. Một phần tử thuộc $P$ nhưng nằm ngoài $A$ không thể là phần tử nhỏ nhất, lớn nhất, tối tiểu hay tối đại **của $A$**.

Hai phần tử $x,y$ không so sánh được nếu cả $x\preceq y$ lẫn $y\preceq x$ đều sai. Đây là lý do một tập có thể có nhiều phần tử tối tiểu, hoặc nhiều phần tử tối đại.

Trong các ví dụ, ta sẽ sử dụng ba quan hệ quen thuộc:

| Tập đang xét | Quan hệ | Cách đọc $x\preceq y$ |
|---|---|---|
| Các số nguyên | $\le$ | $x$ không lớn hơn $y$ theo thứ tự số học |
| Các số nguyên dương | $\mid$ | $x$ chia hết $y$, nghĩa là tồn tại số nguyên dương $k$ sao cho $y=kx$ |
| Các tập con của $U$ | $\subseteq$ | Mọi phần tử của $x$ đều thuộc $y$ |

Không được dùng thứ tự số học để trả lời một câu hỏi đang dùng quan hệ chia hết.

## 2. Bốn định nghĩa chính xác

### 2.1. Phần tử tối tiểu

Một phần tử $m\in A$ là **tối tiểu** của $A$ nếu không có phần tử nào trong $A$ đứng thấp hơn nó theo nghĩa nghiêm ngặt:

$$
\nexists a\in A:\ a\prec m.
$$

Dạng tương đương là

$$
\forall a\in A,\quad a\preceq m\Rightarrow a=m.
$$

Định nghĩa này chỉ loại bỏ những phần tử đứng dưới $m$. Nó vẫn cho phép tồn tại phần tử không so sánh được với $m$.

### 2.2. Phần tử nhỏ nhất

Một phần tử $\ell\in A$ là **nhỏ nhất** của $A$ nếu nó đứng dưới hoặc bằng mọi phần tử trong $A$:

$$
\forall a\in A,\quad \ell\preceq a.
$$

Khác với tối tiểu, nhỏ nhất đòi hỏi một quan hệ cụ thể giữa $\ell$ và **từng** phần tử khác. Phần tử nhỏ nhất phải so sánh được với tất cả phần tử của $A$.

### 2.3. Phần tử tối đại

Một phần tử $M\in A$ là **tối đại** của $A$ nếu không có phần tử nào trong $A$ đứng cao hơn nó theo nghĩa nghiêm ngặt:

$$
\nexists a\in A:\ M\prec a.
$$

Tương đương:

$$
\forall a\in A,\quad M\preceq a\Rightarrow a=M.
$$

Có thể tồn tại phần tử không so sánh được với $M$. Điều đó không làm mất tính tối đại của $M$.

### 2.4. Phần tử lớn nhất

Một phần tử $g\in A$ là **lớn nhất** của $A$ nếu nó đứng trên hoặc bằng mọi phần tử trong $A$:

$$
\forall a\in A,\quad a\preceq g.
$$

Bảng dưới đây đặt bốn điều kiện cạnh nhau:

| Khái niệm | Điều kiện với ứng viên $x\in A$ | Có cho phép phần tử không so sánh được với $x$ không? |
|---|---|---|
| Tối tiểu | Không có $a\in A$ sao cho $a\prec x$ | Có |
| Nhỏ nhất | $x\preceq a$ với mọi $a\in A$ | Không |
| Tối đại | Không có $a\in A$ sao cho $x\prec a$ | Có |
| Lớn nhất | $a\preceq x$ với mọi $a\in A$ | Không |

Để tránh nhập nhằng, ta viết $\operatorname{Min}(A)$ cho **tập các phần tử tối tiểu**, $\operatorname{Max}(A)$ cho **tập các phần tử tối đại**. Ký hiệu $\min A$ và $\max A$ trong bài chỉ dùng cho phần tử nhỏ nhất và lớn nhất khi chúng tồn tại.

## 3. Ví dụ trung tâm: quan hệ chia hết

Xét

$$
A=\{2,3,6,10,15\},\qquad x\preceq y\Longleftrightarrow x\mid y.
$$

Trong tập này, các quan hệ nghiêm ngặt là $2\mid6$, $2\mid10$, $3\mid6$ và $3\mid15$. Không có quan hệ nghiêm ngặt nào khác.

Sơ đồ Hasse của $A$ có thể được biểu diễn như sau. Hướng đi từ dưới lên thể hiện quan hệ từ phần tử nhỏ hơn tới phần tử lớn hơn; các vòng phản xạ được bỏ đi.

```mermaid
graph BT
    n2["2"] --- n6["6"]
    n2 --- n10["10"]
    n3["3"] --- n6
    n3 --- n15["15"]
```

### Tìm phần tử tối tiểu

- $2$ tối tiểu vì không có phần tử khác trong $A$ chia hết $2$.
- $3$ tối tiểu vì không có phần tử khác trong $A$ chia hết $3$.
- $6$ không tối tiểu vì $2\prec6$ và $3\prec6$.
- $10$ không tối tiểu vì $2\prec10$.
- $15$ không tối tiểu vì $3\prec15$.

Do đó

$$
\operatorname{Min}(A)=\{2,3\}.
$$

### Tìm phần tử nhỏ nhất

Nếu có phần tử nhỏ nhất, nó phải chia hết cả $2$ lẫn $3$. Không phần tử nào trong $A$ làm được điều đó. Cụ thể, $2\nmid3$ và $3\nmid2$.

Vì thế, $A$ **không có phần tử nhỏ nhất**, dù $2$ là số có giá trị số học nhỏ nhất trong danh sách.

### Tìm phần tử tối đại

Không phần tử nào khác trong $A$ là bội của $6$, $10$ hoặc $15$. Vì vậy

$$
\operatorname{Max}(A)=\{6,10,15\}.
$$

Các phần tử $2$ và $3$ không tối đại vì chúng đều có phần tử đứng trên.

### Tìm phần tử lớn nhất

Phần tử lớn nhất phải là bội của tất cả phần tử trong $A$. Không có ứng viên nào như vậy trong $A$: chẳng hạn $15$ không chia hết cho $6$ hoặc $10$.

Vì vậy, $A$ **không có phần tử lớn nhất**. Số $30$ là một bội chung nhưng không thuộc $A$, nên không thể là phần tử lớn nhất của $A$.

## 4. Những quan hệ luôn đúng

### 4.1. Nhỏ nhất kéo theo tối tiểu

Giả sử $\ell$ nhỏ nhất. Nếu $a\in A$ và $a\preceq\ell$, ta đồng thời có $\ell\preceq a$ do tính nhỏ nhất. Tính phản đối xứng cho $a=\ell$.

Do đó $\ell$ tối tiểu.

Hơn nữa, nếu $m$ là một phần tử tối tiểu bất kỳ, thì $\ell\preceq m$. Tính tối tiểu của $m$ buộc $\ell=m$. Vì vậy:

$$
\ell=\min A\quad\Longrightarrow\quad\operatorname{Min}(A)=\{\ell\}.
$$

Tương tự,

$$
g=\max A\quad\Longrightarrow\quad\operatorname{Max}(A)=\{g\}.
$$

### 4.2. Phần tử nhỏ nhất và lớn nhất là duy nhất nếu tồn tại

Nếu $\ell_1$ và $\ell_2$ cùng nhỏ nhất thì

$$
\ell_1\preceq\ell_2\quad\text{và}\quad\ell_2\preceq\ell_1.
$$

Phản đối xứng suy ra $\ell_1=\ell_2$. Chứng minh cho phần tử lớn nhất hoàn toàn tương tự.

Một tập vì thế có thể có nhiều phần tử tối tiểu, nhưng không thể có hai phần tử nhỏ nhất khác nhau.

### 4.3. Các phần tử tối tiểu khác nhau không so sánh được

Giả sử $m_1,m_2$ cùng tối tiểu và $m_1\ne m_2$. Nếu $m_1\preceq m_2$ thì $m_1\prec m_2$, trái với tính tối tiểu của $m_2$. Chiều ngược lại cũng không thể xảy ra.

Vì vậy $\operatorname{Min}(A)$ là một **phản xích**: các phần tử khác nhau trong đó đôi một không so sánh được. Điều tương tự đúng với $\operatorname{Max}(A)$.

### 4.4. Chiều ngược lại cần thận trọng

Một phần tử tối tiểu không nhất thiết nhỏ nhất. Ví dụ trung tâm có $2$ tối tiểu nhưng $2\npreceq3$.

Một phần tử tối đại không nhất thiết lớn nhất. Trong cùng ví dụ, $6$ tối đại nhưng $10\npreceq6$.

Thậm chí câu “có đúng một phần tử tối tiểu thì có phần tử nhỏ nhất” cũng cần giả thiết bổ sung. Nó đúng với tập hữu hạn không rỗng, nhưng có thể sai với tập vô hạn.

## 5. Sự khác nhau giữa hữu hạn và vô hạn

### 5.1. Tập hữu hạn không rỗng luôn có phần tử tối tiểu và tối đại

Cho $A$ hữu hạn và $A\ne\varnothing$. Bắt đầu từ một phần tử $x\in A$:

1. Nếu $x$ tối tiểu, dừng lại.
2. Nếu chưa, chọn một phần tử $x_1\prec x$.
3. Nếu $x_1$ chưa tối tiểu, tiếp tục chọn $x_2\prec x_1$.

Chuỗi đi xuống không thể quay lại phần tử cũ vì thứ tự nghiêm ngặt không có chu trình. Nó cũng không thể đi qua vô hạn phần tử khác nhau trong một tập hữu hạn. Do đó quá trình phải dừng tại một phần tử tối tiểu $m$ với $m\preceq x$.

Lập luận đi lên cho ta một phần tử tối đại $M$ với $x\preceq M$.

Kết luận mạnh hơn sự tồn tại là:

> Trong một tập có thứ tự bộ phận hữu hạn không rỗng, mỗi phần tử đều nằm trên một phần tử tối tiểu và nằm dưới một phần tử tối đại.

Điều này không bảo đảm có phần tử nhỏ nhất hay lớn nhất: tập $\{2,3,6,10,15\}$ là phản ví dụ hữu hạn.

### 5.2. Hệ quả về tính duy nhất trong trường hợp hữu hạn

Nếu $A$ hữu hạn không rỗng và chỉ có một phần tử tối tiểu $m$, thì với mỗi $x\in A$, lập luận trên tìm được một phần tử tối tiểu nằm dưới $x$. Phần tử đó buộc phải là $m$.

Vậy $m\preceq x$ với mọi $x\in A$, nên $m$ nhỏ nhất.

Tương tự, trong trường hợp hữu hạn không rỗng:

$$
\begin{aligned}
|\operatorname{Min}(A)|=1 &\Longleftrightarrow A\text{ có phần tử nhỏ nhất},\\
|\operatorname{Max}(A)|=1 &\Longleftrightarrow A\text{ có phần tử lớn nhất}.
\end{aligned}
$$

### 5.3. Một phản ví dụ vô hạn

Lấy $A=\mathbb Z\cup\{a\}$, trong đó $a$ là một phần tử mới, không phải số nguyên. Định nghĩa quan hệ như sau:

- Giữa các số nguyên, dùng thứ tự thông thường.
- $a\preceq a$.
- $a$ không so sánh được với bất kỳ số nguyên nào.

Đây là một thứ tự bộ phận. Mỗi số nguyên $n$ có phần tử nhỏ hơn $n-1$ và lớn hơn $n+1$, nên không số nguyên nào tối tiểu hoặc tối đại. Ngược lại, $a$ vừa tối tiểu vừa tối đại vì không có phần tử nào nằm dưới hoặc trên nó theo nghĩa nghiêm ngặt.

Do đó

$$
\operatorname{Min}(A)=\operatorname{Max}(A)=\{a\}.
$$

Nhưng $a$ không nhỏ nhất và không lớn nhất vì nó không so sánh được với $0$. Tập này cho thấy tính duy nhất của phần tử tối tiểu hoặc tối đại chưa đủ trong bối cảnh vô hạn.

### 5.4. Một số tập vô hạn quen thuộc

| Tập với thứ tự thông thường | Tối tiểu / nhỏ nhất | Tối đại / lớn nhất |
|---|---|---|
| $\mathbb Z$ | Không có | Không có |
| $\mathbb N_0=\{0,1,2,\ldots\}$ | $0$ | Không có |
| $[0,1]$ | $0$ | $1$ |
| $(0,1)$ | Không có | Không có |

Chẳng hạn, trong $(0,1)$, với mọi $x$ ta có $0<x/2<x$ và $x<(x+1)/2<1$. Vì vậy không phần tử nào có thể tối tiểu hoặc tối đại.

## 6. Trường hợp thứ tự toàn phần và các trường hợp biên

### 6.1. Trong thứ tự toàn phần, hai cặp khái niệm trùng nhau

Giả sử mọi cặp phần tử của $A$ đều so sánh được và $m$ tối tiểu. Với một $a\in A$, hoặc $m\preceq a$, hoặc $a\preceq m$. Ở trường hợp thứ hai, tính tối tiểu cho $a=m$, nên vẫn có $m\preceq a$.

Như vậy $m$ nhỏ nhất. Kết hợp với chiều đã chứng minh:

- Trong một tập có thứ tự toàn phần, tối tiểu tương đương với nhỏ nhất.
- Tối đại tương đương với lớn nhất.

Tuy nhiên, thứ tự toàn phần **không tự bảo đảm tồn tại** các phần tử ấy. Tập $\mathbb Z$ với $\le$ là một ví dụ.

### 6.2. Tập rỗng

Tập rỗng không có phần tử nào, nên không có cả bốn loại phần tử. Điều kiện ứng viên phải thuộc $A$ ngăn ta kết luận nhầm từ các mệnh đề lượng từ trên tập rỗng.

### 6.3. Tập một phần tử

Với $A=\{x\}$, phần tử $x$ vừa tối tiểu, vừa tối đại, vừa nhỏ nhất, vừa lớn nhất.

### 6.4. Phản xích có nhiều phần tử

Nếu $A$ là một phản xích có ít nhất hai phần tử thì mọi phần tử của $A$ đều tối tiểu và tối đại. Không phần tử nào nhỏ nhất hoặc lớn nhất.

Ví dụ, dưới quan hệ bao hàm, ba tập $\{1\}$, $\{2\}$, $\{3\}$ tạo thành một phản xích.

## 7. Tính chất phụ thuộc vào tập đang xét

Cùng một phần tử, cùng một quan hệ, nhưng khi thay tập con thì tính tối tiểu hoặc tối đại có thể thay đổi.

Xét tập các ước dương của $12$:

$$
D=\{1,2,3,4,6,12\}
$$

với quan hệ chia hết. Vì $1$ chia hết mọi phần tử, $1$ nhỏ nhất. Vì mọi phần tử chia hết $12$, $12$ lớn nhất. Do đó

$$
\operatorname{Min}(D)=\{1\},\qquad \operatorname{Max}(D)=\{12\}.
$$

Giữ nguyên quan hệ và chỉ xét các tập con khác:

| Tập đang xét | Phần tử tối tiểu | Phần tử tối đại | Nhỏ nhất | Lớn nhất |
|---|---|---|---|---|
| $\{1,2,3,4,6,12\}$ | $1$ | $12$ | $1$ | $12$ |
| $\{2,3,6\}$ | $2,3$ | $6$ | Không có | $6$ |
| $\{2,6,10\}$ | $2$ | $6,10$ | $2$ | Không có |
| $\{2,3\}$ | $2,3$ | $2,3$ | Không có | Không có |

Phần tử $6$ không tối đại trong $D$ vì còn $12$ ở trên, nhưng lại lớn nhất trong $\{2,3,6\}$.

Điều này cũng ảnh hưởng việc đọc sơ đồ: nếu đổi tập đang xét, phải xét lại thứ tự thừa hưởng và các cạnh phủ tương ứng. Không nên chỉ xóa vài nút khỏi sơ đồ Hasse rồi mặc nhiên xem các cạnh còn lại là toàn bộ sơ đồ mới. Ví dụ, khi bỏ $2$ khỏi chuỗi $1\prec2\prec4$, quan hệ $1\prec4$ vẫn còn và trở thành một cạnh phủ trong tập $\{1,4\}$.

## 8. Phân biệt với cận và với dàn

Cho $A\subseteq P$. **Cận dưới** của $A$ là phần tử $b\in P$ sao cho $b\preceq a$ với mọi $a\in A$. Cận dưới không bắt buộc thuộc $A$.

Phần tử nhỏ nhất của $A$ chính là một cận dưới **thuộc $A$**. Tương tự, phần tử lớn nhất là một cận trên thuộc $A$.

Ví dụ, với $P=\mathcal P(\{1,2\})$, quan hệ bao hàm và

$$
A=\big\{\{1\},\{2\}\big\},
$$

ta có:

- $\varnothing$ là cận dưới của $A$ nhưng không là phần tử nhỏ nhất của $A$, vì $\varnothing\notin A$.
- $\{1,2\}$ là cận trên của $A$ nhưng không là phần tử lớn nhất của $A$, vì $\{1,2\}\notin A$.
- Hai phần tử của $A$ đều tối tiểu và tối đại.

Trong dàn các tập con, giao và hợp cho cận dưới lớn nhất và cận trên nhỏ nhất của một cặp. Điều đó không có nghĩa giao hoặc hợp phải nằm trong tập gồm hai đối tượng ban đầu. Vì vậy, “tồn tại cận trên nhỏ nhất” và “tồn tại phần tử lớn nhất” là hai phát biểu khác nhau.

## 9. Cách xác định bằng thuật toán

Với một tập hữu hạn và một phép kiểm tra $\operatorname{leq}(x,y)$ trả về đúng khi $x\preceq y$, có thể kiểm tra trực tiếp từ định nghĩa.

```text
minimalElements(A, leq):
    result = []
    for x in A:
        hasStrictPredecessor = false
        for y in A:
            if y != x and leq(y, x):
                hasStrictPredecessor = true
                break
        if not hasStrictPredecessor:
            result.append(x)
    return result

maximalElements(A, leq):
    result = []
    for x in A:
        hasStrictSuccessor = false
        for y in A:
            if y != x and leq(x, y):
                hasStrictSuccessor = true
                break
        if not hasStrictSuccessor:
            result.append(x)
    return result
```

Với $n=|A|$, mỗi hàm dùng nhiều nhất $O(n^2)$ lần kiểm tra quan hệ. Nếu mỗi lần kiểm tra tốn $C$ thời gian thì thời gian tổng quát là $O(n^2C)$. Dung lượng phụ là $O(n)$ để chứa kết quả.

Trên một tập hữu hạn không rỗng đã được xác nhận là thứ tự bộ phận:

- Nếu danh sách tối tiểu có đúng một phần tử, đó là phần tử nhỏ nhất.
- Nếu danh sách tối đại có đúng một phần tử, đó là phần tử lớn nhất.
- Nếu có nhiều ứng viên tối tiểu hoặc tối đại, phía tương ứng không có phần tử nhỏ nhất hoặc lớn nhất.

Các kết luận này sử dụng tính hữu hạn đã chứng minh ở trên. Khi muốn kiểm tra một ứng viên theo định nghĩa, hãy kiểm tra riêng $\operatorname{leq}(x,y)$ với mọi $y$ cho tính nhỏ nhất, hoặc $\operatorname{leq}(y,x)$ với mọi $y$ cho tính lớn nhất.

Phép so sánh đầu vào phải thật sự là một thứ tự bộ phận. Nếu mô hình chỉ là tiền thứ tự, hai đối tượng khác nhau có thể tương đương theo cả hai chiều; điều kiện `y != x` khi ấy không còn mô tả đúng thứ tự nghiêm ngặt như trong bài.

## 10. Liên hệ khoa học máy tính

### 10.1. Lập lịch theo quan hệ tiên quyết

Cho một tập công việc hữu hạn không có chu trình phụ thuộc. Định nghĩa $x\preceq y$ nếu $x=y$ hoặc $x$ là điều kiện tiên quyết trực tiếp hay gián tiếp của $y$.

Các công việc tối tiểu là những công việc không có công việc tiên quyết nào khác trong tập đang xét. Khi tập đang xét chứa **tất cả công việc chưa hoàn thành**, các phần tử tối tiểu là những công việc không còn điều kiện tiên quyết chưa hoàn thành; chúng có thể được xét để chạy tiếp theo nếu đáp ứng các điều kiện vận hành khác.

Có thể có nhiều công việc như vậy và không có công việc nhỏ nhất. Chẳng hạn, hai tác vụ độc lập “đọc cấu hình” và “tải danh mục” cùng phải hoàn tất trước “tổng hợp kết quả”: hai tác vụ đầu cùng tối tiểu và không so sánh được.

Một thứ tự topo chọn một phần tử tối tiểu, loại nó khỏi tập, rồi lặp lại. Tính tồn tại phần tử tối tiểu trong mọi tập con hữu hạn không rỗng của poset giải thích vì sao luôn có bước tiếp theo trong mô hình không chu trình này.

### 10.2. Các phương án tối ưu theo nhiều tiêu chí

Giả sử mỗi cấu hình được mô tả bằng một cặp chi phí $(c,t)$, trong đó cả chi phí tiền và thời gian đều muốn giảm. Trên các cặp số, định nghĩa

$$
(c_1,t_1)\preceq(c_2,t_2)
\quad\Longleftrightarrow\quad
c_1\le c_2\text{ và }t_1\le t_2.
$$

Xét ba phương án

$$
p=(1,7),\qquad q=(2,5),\qquad r=(3,6).
$$

Ta có $q\prec r$, vì $q$ có cả hai chi phí nhỏ hơn $r$. Trong khi đó, $p$ không so sánh được với $q$ và $r$: nó rẻ tiền hơn nhưng mất nhiều thời gian hơn.

Vì vậy $p,q$ là các phần tử tối tiểu. Chúng là các phương án không bị phương án khác trong tập trội hơn theo quan hệ đã định nghĩa, thường được gọi là các phương án tối ưu Pareto cho bài toán giảm chi phí. Không có phần tử nhỏ nhất vì không có một phương án đồng thời không tốn hơn mọi phương án khác trên cả hai tiêu chí.

Muốn chọn một phương án cuối cùng, cần thêm sở thích hoặc quy tắc đánh đổi. Riêng quan hệ thứ tự bộ phận chỉ giúp loại các phương án bị trội và giữ lại các phương án tối tiểu.

## 11. Các lỗi lập luận thường gặp

| Lập luận sai | Cách sửa |
|---|---|
| “Không có gì nhỏ hơn $x$, nên $x$ nhỏ hơn mọi phần tử.” | Điều đầu chỉ chứng minh tối tiểu; phải loại khả năng có phần tử không so sánh được. |
| “$15$ là số lớn nhất trong danh sách, nên lớn nhất theo chia hết.” | Kiểm tra mọi phần tử có chia hết $15$ hay không. |
| “Không có phần tử nhỏ nhất, nên không có phần tử tối tiểu.” | Tập $\{2,3\}$ dưới chia hết có hai phần tử tối tiểu và không có phần tử nhỏ nhất. |
| “Có đúng một phần tử tối tiểu thì luôn có phần tử nhỏ nhất.” | Kết luận đúng trong tập hữu hạn không rỗng; với vô hạn cần điều kiện bổ sung. |
| “Một cận trên ở ngoài $A$ là phần tử lớn nhất của $A$.” | Phần tử lớn nhất phải thuộc $A$. |
| “Mọi tập hữu hạn đều có phần tử tối tiểu.” | Cần giả thiết tập không rỗng và quan hệ là thứ tự bộ phận. |
| “Một nút nằm cao trên hình thì lớn hơn mọi nút thấp.” | Quan hệ phải được thể hiện bằng đường đi lên trong sơ đồ Hasse; vị trí hình học riêng lẻ chưa đủ. |

## 12. Bài tập tự kiểm tra

### Bài 1: Chia hết trên một tập hữu hạn

Cho $A=\{4,6,12,18\}$ với quan hệ chia hết. Tìm tất cả phần tử tối tiểu, tối đại, nhỏ nhất và lớn nhất.

**Lời giải:** $4$ và $6$ tối tiểu; $12$ và $18$ tối đại. Không có phần tử nhỏ nhất vì $4$ và $6$ không so sánh được. Không có phần tử lớn nhất vì $12$ và $18$ không so sánh được.

### Bài 2: Bao hàm tập hợp

Cho

$$
B=\big\{\{a\},\{b\},\{a,b\},\{a,b,c\}\big\}
$$

với quan hệ bao hàm. Xác định bốn loại phần tử.

**Lời giải:** $\{a\}$ và $\{b\}$ là hai phần tử tối tiểu. Không có phần tử nhỏ nhất. Tập $\{a,b,c\}$ là phần tử lớn nhất và cũng là phần tử tối đại duy nhất.

### Bài 3: Thêm một phần tử

Với tập $A=\{2,3,6,10,15\}$ dưới chia hết, thêm $30$. Tính chất nào thay đổi?

**Lời giải:** $30$ trở thành phần tử lớn nhất vì mọi phần tử còn lại chia hết $30$. Nó là phần tử tối đại duy nhất. Tập các phần tử tối tiểu vẫn là $\{2,3\}$, nên chưa có phần tử nhỏ nhất.

Nếu thêm tiếp $1$, thì $1$ trở thành phần tử nhỏ nhất và là phần tử tối tiểu duy nhất.

### Bài 4: Chứng minh về một phần tử đứng giữa

Chứng minh rằng nếu $A$ có phần tử nhỏ nhất $\ell$ và phần tử lớn nhất $g$ thì

$$
\forall x\in A,\quad \ell\preceq x\preceq g.
$$

Nếu thêm $\ell=g$, điều gì xảy ra?

**Lời giải:** Hai bất đẳng thức chính là các định nghĩa của nhỏ nhất và lớn nhất. Nếu $\ell=g$, ta có $\ell\preceq x\preceq\ell$, nên phản đối xứng cho $x=\ell$. Do đó $A=\{\ell\}$.

### Bài 5: Một phần tử vừa tối tiểu vừa tối đại

Một phần tử $x\in A$ vừa tối tiểu vừa tối đại có bắt buộc $A=\{x\}$ không?

**Lời giải:** Không. Trong phản xích $A=\{u,v\}$ với $u\ne v$, mỗi phần tử đều vừa tối tiểu vừa tối đại. Chỉ khi một phần tử vừa **nhỏ nhất vừa lớn nhất** mới suy ra cả tập chỉ có phần tử đó.

## 13. Những điểm cần ghi nhớ khi áp dụng

Khi gặp một bài toán, trước hết hãy ghi rõ tập đang xét và ý nghĩa của $\preceq$. Sau đó dùng đúng câu hỏi tương ứng:

- Tối tiểu: có phần tử nào khác nằm dưới ứng viên không?
- Nhỏ nhất: ứng viên có nằm dưới mọi phần tử không?
- Tối đại: có phần tử nào khác nằm trên ứng viên không?
- Lớn nhất: ứng viên có nằm trên mọi phần tử không?

Trong thứ tự toàn phần, hai câu hỏi phía dưới cho cùng loại phần tử và hai câu hỏi phía trên cũng vậy. Trong thứ tự bộ phận, khả năng không so sánh được làm chúng khác nhau. Đây là điểm then chốt để đọc sơ đồ Hasse, xây dựng chứng minh về thứ tự và mô hình hóa các phương án không thể xếp hạng bằng một con số duy nhất.