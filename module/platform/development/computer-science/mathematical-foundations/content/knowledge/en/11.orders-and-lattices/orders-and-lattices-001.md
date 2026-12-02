# Quan hệ thứ tự bộ phận và thứ tự toàn phần

Thứ tự quen thuộc trên số nguyên cho phép so sánh mọi cặp: với hai số $a,b$, luôn có $a\le b$ hoặc $b\le a$.

Nhưng nhiều hệ thống không có một cách xếp tất cả đối tượng trên cùng một hàng. Hai tập quyền có thể mỗi tập chứa một quyền mà tập kia không có. Hai tác vụ có thể không phụ thuộc vào nhau. Hai cấu hình tài nguyên có thể hơn kém nhau ở các thành phần khác nhau.

**Thứ tự bộ phận** mô tả những tình huống có quy luật thứ tự nhưng không bắt buộc so sánh được mọi cặp. **Thứ tự toàn phần** là trường hợp đặc biệt trong đó mọi cặp đều so sánh được.

## 1. Định nghĩa thứ tự bộ phận

Cho tập $A$ và quan hệ:

$$
\preceq\;\subseteq A\times A.
$$

Quan hệ $\preceq$ là một thứ tự bộ phận nếu thỏa ba tính chất:

### 1.1. Phản xạ

$$
\forall x\in A:\quad x\preceq x.
$$

Mỗi phần tử đứng trong quan hệ với chính nó.

### 1.2. Phản đối xứng

$$
\forall x,y\in A:\quad
(x\preceq y\land y\preceq x)\rightarrow x=y.
$$

Hai phần tử khác nhau không thể đồng thời đứng trước hoặc bằng nhau theo cả hai chiều.

### 1.3. Bắc cầu

$$
\forall x,y,z\in A:\quad
(x\preceq y\land y\preceq z)\rightarrow x\preceq z.
$$

Những so sánh nối tiếp phải tương thích với nhau.

Cặp $(A,\preceq)$ được gọi là một tập có thứ tự bộ phận, thường viết tắt là **poset**.

Ký hiệu $\preceq$ là ký hiệu trừu tượng. Nó có thể biểu diễn nhỏ hơn hoặc bằng, bao hàm tập, chia hết hoặc một quy tắc khác đã được định nghĩa.

## 2. So sánh được và không so sánh được

Hai phần tử $x,y\in A$ so sánh được nếu:

$$
x\preceq y\lor y\preceq x.
$$

Chúng không so sánh được nếu cả hai chiều đều sai:

$$
\neg(x\preceq y)\land\neg(y\preceq x).
$$

Không so sánh được không đồng nghĩa với khác nhau. Hai số nguyên 1 và 2 khác nhau nhưng vẫn so sánh được theo $\le$.

Ngược lại, trong một thứ tự bộ phận, hai phần tử không so sánh được phải khác nhau vì phản xạ bảo đảm mỗi phần tử so sánh được với chính nó.

Tên “bộ phận” không bắt buộc phải có cặp không so sánh được. Một quan hệ có thể vừa là thứ tự bộ phận vừa là thứ tự toàn phần.

## 3. Định nghĩa thứ tự toàn phần

Thứ tự bộ phận $\preceq$ trên $A$ là thứ tự toàn phần nếu thêm điều kiện:

$$
\forall x,y\in A:\quad
x\preceq y\lor y\preceq x.
$$

Mọi cặp đều so sánh được.

Vì đã có phản đối xứng, nếu $x\ne y$ thì không thể đồng thời có cả hai chiều. Nếu $x=y$, cả hai biểu thức đều đúng do phản xạ.

| Yêu cầu | Thứ tự bộ phận | Thứ tự toàn phần |
|---|:---:|:---:|
| Phản xạ | Có | Có |
| Phản đối xứng | Có | Có |
| Bắc cầu | Có | Có |
| Mọi cặp so sánh được | Không bắt buộc | Có |

Thứ tự toàn phần còn thường được gọi là thứ tự tuyến tính.

## 4. Ví dụ nền: thứ tự nhỏ hơn hoặc bằng

Trên $\mathbb Z$, quan hệ $\le$ có:

- $a\le a$ với mọi $a$.
- Nếu $a\le b$ và $b\le a$ thì $a=b$.
- Nếu $a\le b$ và $b\le c$ thì $a\le c$.
- Với mọi $a,b$, có $a\le b$ hoặc $b\le a$.

Vậy $(\mathbb Z,\le)$ là tập có thứ tự toàn phần, đồng thời là tập có thứ tự bộ phận.

Các tập con của $\mathbb Z$, khi dùng quan hệ $\le$ được hạn chế từ $\mathbb Z$, vẫn có thứ tự toàn phần. Một số phần tử bị bỏ đi không làm xuất hiện cặp số không so sánh được.

Định nghĩa thứ tự không yêu cầu tập phải hữu hạn, có phần tử nhỏ nhất hoặc có phần tử lớn nhất. Những tính chất đó là các câu hỏi bổ sung.

## 5. Bao hàm tập hợp là thứ tự bộ phận

Cho tập vũ trụ $U$. Trên tập lũy thừa $\mathcal P(U)$, xét quan hệ $\subseteq$.

### 5.1. Kiểm tra ba tính chất

**Phản xạ:** mọi tập $X$ đều thỏa $X\subseteq X$.

**Phản đối xứng:** nếu $X\subseteq Y$ và $Y\subseteq X$, hai tập có cùng mọi phần tử, nên $X=Y$.

**Bắc cầu:** nếu $X\subseteq Y$ và $Y\subseteq Z$, mọi phần tử của $X$ cũng thuộc $Z$, nên $X\subseteq Z$.

Vậy:

$$
(\mathcal P(U),\subseteq)
$$

là một poset.

### 5.2. Không phải lúc nào cũng toàn phần

Nếu $U$ có hai phần tử phân biệt $a,b$, thì:

$$
\{a\}\nsubseteq\{b\},
\qquad
\{b\}\nsubseteq\{a\}.
$$

Hai tập một phần tử không so sánh được theo bao hàm. Do đó thứ tự trên toàn bộ $\mathcal P(U)$ không toàn phần khi $U$ có ít nhất hai phần tử.

### 5.3. Ví dụ tập quyền

Với:

$$
U=\{read,write\},
$$

các tập quyền là:

$$
\varnothing,\quad\{read\},\quad\{write\},\quad\{read,write\}.
$$

Có thể minh họa những bao hàm trực tiếp như sau, với hướng từ tập nhỏ lên tập lớn:

```mermaid
graph BT
    E["∅"] --> R["{read}"]
    E --> W["{write}"]
    R --> RW["{read, write}"]
    W --> RW
```

Sơ đồ đã bỏ các cặp tự liên hệ và những cạnh có thể suy ra qua đường đi. Quan hệ đầy đủ vẫn có $\varnothing\subseteq\{read,write\}$ và mọi cặp $X\subseteq X$.

Hai tập $\{read\}$ và $\{write\}$ không nằm trên cùng một nhánh so sánh. Không tập nào chứa tập kia.

## 6. Chia hết trên số nguyên dương

Trên:

$$
\mathbb N_{>0}=\{1,2,3,\ldots\},
$$

định nghĩa:

$$
a\preceq b\quad\leftrightarrow\quad a\mid b.
$$

Tức $a$ đứng trước $b$ khi $a$ chia hết $b$.

### 6.1. Phản xạ

$a=a\cdot1$, nên $a\mid a$.

### 6.2. Phản đối xứng

Nếu $a\mid b$ và $b\mid a$, có các số nguyên dương $k,l$ sao cho:

$$
b=ak,\qquad a=bl.
$$

Suy ra $a=akl$. Vì $a>0$, ta được $kl=1$. Hai số nguyên dương có tích 1 phải cùng bằng 1, nên $a=b$.

### 6.3. Bắc cầu

Nếu $b=ak$ và $c=bl$, thì $c=a(kl)$, nên $a\mid c$.

Vậy chia hết là thứ tự bộ phận trên số nguyên dương.

Nhưng 2 không chia hết 3 và 3 không chia hết 2. Do đó đây không phải thứ tự toàn phần.

### 6.4. Miền có vai trò thật sự

Nếu chuyển sang toàn bộ $\mathbb Z$, ta có:

$$
2\mid-2,\qquad -2\mid2,
$$

nhưng $2\ne-2$. Quan hệ chia hết khi đó không phản đối xứng trên các số nguyên như những phần tử riêng biệt.

Một tính chất đúng trên miền số nguyên dương không tự đúng khi miền được mở rộng.

## 7. Thứ tự theo từng tọa độ và thứ tự ưu tiên

Cho các cặp số tự nhiên. Định nghĩa thứ tự theo từng tọa độ:

$$
(a_1,a_2)\preceq(b_1,b_2)
\quad\leftrightarrow\quad
a_1\le b_1\land a_2\le b_2.
$$

### 7.1. Đây là thứ tự bộ phận

- Phản xạ theo từng tọa độ.
- Nếu có cả hai chiều, mỗi cặp tọa độ bằng nhau, nên hai bộ bằng nhau.
- Bắc cầu theo từng tọa độ.

Nhưng:

$$
(1,3)\npreceq(2,2),
$$

vì $3\nleq2$, và:

$$
(2,2)\npreceq(1,3),
$$

vì $2\nleq1$.

Hai cấu hình tài nguyên có thể hơn kém nhau ở những thành phần khác nhau. Một quan hệ theo từng tiêu chí không tự cho một phương án đứng trước phương án kia.

### 7.2. Thứ tự từ điển là một lựa chọn khác

Có thể quy định ưu tiên tọa độ thứ nhất:

$$
(a_1,a_2)\preceq_{lex}(b_1,b_2)
$$

khi:

$$
a_1<b_1
\quad\text{hoặc}\quad
(a_1=b_1\land a_2\le b_2).
$$

Với các tọa độ có thứ tự toàn phần, quy tắc này tạo thứ tự toàn phần trên các cặp.

Theo thứ tự từ điển:

$$
(1,3)\prec_{lex}(2,2).
$$

Đó là kết quả của việc thêm ưu tiên cho tọa độ đầu. Nó không chứng minh hai cặp vốn so sánh được theo thứ tự từng tọa độ. Hai quan hệ trả lời hai yêu cầu khác nhau.

## 8. Một phép xếp hạng có hòa chưa chắc là thứ tự bộ phận

Trên tập chuỗi, định nghĩa:

$$
s\preceq t\quad\leftrightarrow\quad len(s)\le len(t).
$$

Quan hệ phản xạ, bắc cầu và mọi cặp đều so sánh được theo độ dài.

Nhưng hai chuỗi khác nhau như `"ab"` và `"cd"` có cùng độ dài, nên:

$$
\texttt{"ab"}\preceq\texttt{"cd"},
\qquad
\texttt{"cd"}\preceq\texttt{"ab"},
$$

trong khi chúng không bằng nhau.

Vì vậy quan hệ không phản đối xứng trên tập các chuỗi, nên không phải thứ tự bộ phận hay thứ tự toàn phần theo định nghĩa trong bài.

Một quan hệ phản xạ và bắc cầu được gọi là **tiền thứ tự**. Nếu thêm khả năng so sánh mọi cặp, nó là tiền thứ tự toàn phần.

### Hai cách mô hình hóa tùy yêu cầu

- Nếu chỉ quan tâm độ dài, có thể gom các chuỗi cùng độ dài thành các lớp rồi sắp thứ tự các lớp.
- Nếu cần một thứ tự xác định giữa các đối tượng riêng biệt, có thể thêm quy tắc phụ phù hợp, chẳng hạn so từ điển khi bằng độ dài.

Trong dữ liệu có điểm số, hai bản ghi bằng điểm chưa nhất thiết là cùng bản ghi. Phải giữ rõ tiêu chuẩn bằng nhau của đối tượng thay vì đồng nhất nó với kết quả “hòa” của một tiêu chí.

## 9. Thứ tự nghiêm ngặt và không nghiêm ngặt

Định nghĩa thứ tự bộ phận trong bài dùng dạng không nghiêm ngặt, giống $\le$.

Từ $\preceq$, định nghĩa:

$$
x\prec y
\quad\leftrightarrow\quad
x\preceq y\land x\ne y.
$$

Quan hệ $\prec$ là thứ tự bộ phận nghiêm ngặt:

- Không có $x\prec x$.
- Nếu $x\prec y$ và $y\prec z$ thì $x\prec z$.

Để thấy bắc cầu, từ hai giả thiết có $x\preceq z$. Nếu $x=z$, ta có cả $x\preceq y$ và $y\preceq x$, nên phản đối xứng buộc $x=y$, trái với $x\prec y$. Vậy $x\ne z$.

Ngược lại, từ một quan hệ phi phản xạ và bắc cầu $\prec$, có thể tạo dạng không nghiêm ngặt bằng:

$$
x\preceq y
\quad\leftrightarrow\quad
x=y\lor x\prec y.
$$

Với thứ tự toàn phần, mọi cặp thỏa đúng một trong ba khả năng:

$$
x\prec y,\qquad x=y,\qquad y\prec x.
$$

Khi đọc tài liệu hoặc mã mô hình, cần xác định ký hiệu đang dùng theo nghĩa nghiêm ngặt hay không nghiêm ngặt. Việc bỏ các cặp đường chéo không chỉ là đổi cách vẽ; nó làm thay đổi dạng quan hệ.

## 10. Phụ thuộc tác vụ và thứ tự trước sau

Cho một đồ thị tác vụ hữu hạn không có chu trình. Trong phần này, cạnh trực tiếp đi theo hướng trước sau:

$$
D(x,y):\quad x\text{ là tiên quyết trực tiếp của }y.
$$

Định nghĩa:

$$
x\preceq_D y
\quad\leftrightarrow\quad
x=y\text{ hoặc có đường có hướng từ }x\text{ đến }y.
$$

Tức:

$$
\preceq_D=D^*.
$$

Quan hệ này:

- Phản xạ nhờ đường đi 0 bước.
- Bắc cầu nhờ ghép các đường đi.
- Phản đối xứng vì hai đường ngược chiều giữa hai đỉnh khác nhau sẽ tạo chu trình.

Vậy khả năng đi trước qua phụ thuộc tạo một thứ tự bộ phận.

### Cạnh trực tiếp chưa phải toàn bộ quan hệ thứ tự

Quan hệ cạnh trực tiếp thường thiếu phản xạ và thiếu các cặp suy ra qua nhiều bước. Để có thứ tự không nghiêm ngặt như trên, phải lấy đúng bao đóng.

Hai tác vụ không có đường đi theo cả hai hướng là không so sánh được bởi quan hệ phụ thuộc. Điều đó chỉ nói phụ thuộc không buộc thứ tự giữa chúng; các điều kiện tài nguyên hay thực thi khác cần được mô hình hóa riêng.

## 11. Xếp thành một hàng mà vẫn tôn trọng thứ tự bộ phận

Một thứ tự toàn phần $\le_L$ trên cùng tập $A$ mở rộng $\preceq$ nếu:

$$
x\preceq y\rightarrow x\le_L y.
$$

Nó giữ mọi so sánh đã có và chọn thêm cách đặt các cặp trước đó không so sánh được.

Mọi poset hữu hạn đều có một mở rộng toàn phần. Có thể xây dựng bằng cách liên tục chọn một phần tử không có phần tử nhỏ hơn nghiêm ngặt nào còn lại, đặt nó tiếp theo rồi xóa khỏi tập chưa xử lý.

Tại sao luôn chọn được? Nếu một tập con hữu hạn không rỗng không có phần tử như vậy, bắt đầu ở một phần tử rồi liên tục đi xuống sẽ phải gặp lại một phần tử. Điều này tạo chuỗi nghiêm ngặt quay về chính nó, trái với tính phi phản xạ và bắc cầu của thứ tự nghiêm ngặt.

Với ví dụ tập quyền, hai thứ tự toàn phần hợp lệ là:

```text
∅, {read}, {write}, {read, write}
```

và:

```text
∅, {write}, {read}, {read, write}
```

Cả hai tôn trọng bao hàm. Việc một cách liệt kê đặt `read` trước `write` không làm xuất hiện quan hệ bao hàm giữa hai tập một phần tử.

Trong đồ thị phụ thuộc hữu hạn, đây là ý tưởng của việc tạo một lịch tuyến tính tôn trọng các yêu cầu trước sau.

## 12. Cách chứng minh hoặc bác bỏ các loại thứ tự

Muốn chứng minh một quan hệ là thứ tự bộ phận, phải kiểm tra đủ ba tính chất. Muốn chứng minh toàn phần, kiểm tra thêm mọi cặp so sánh được.

| Muốn bác bỏ | Nhân chứng cần tìm |
|---|---|
| Phản xạ | Một $x$ với $x\not\preceq x$ |
| Phản đối xứng | Hai $x\ne y$ có cả $x\preceq y$ và $y\preceq x$ |
| Bắc cầu | $x\preceq y$, $y\preceq z$ nhưng $x\not\preceq z$ |
| Toàn phần của một poset | Hai phần tử không so sánh được |

### Ví dụ thiếu bắc cầu

Trên $A=\{1,2,3\}$, lấy mọi cặp đường chéo cùng hai cặp $(1,2),(2,3)$, nhưng không lấy $(1,3)$.

Quan hệ phản xạ và phản đối xứng, nhưng không bắc cầu. Vì vậy chưa phải thứ tự bộ phận.

### Miền hữu hạn và chi phí kiểm tra

Với ma trận quan hệ trên $n$ phần tử:

- Kiểm tra đường chéo cho phản xạ dùng $O(n)$ vị trí.
- Kiểm tra phản đối xứng và khả năng so sánh dùng $O(n^2)$ cặp vị trí.
- Kiểm tra trực tiếp bắc cầu theo mọi bộ ba dùng $O(n^3)$ lượt.

Một vài cặp đúng không thay thế được các điều kiện phổ quát. Khi bác bỏ, chỉ một nhân chứng đúng kiểu đã đủ.

## 13. Các trường hợp nhỏ

Trên tập một phần tử, quan hệ đồng nhất là thứ tự toàn phần. Không có hai phần tử khác nhau để tạo cặp không so sánh được.

Trên tập rỗng, quan hệ rỗng thỏa các định nghĩa phổ quát về phản xạ, phản đối xứng, bắc cầu và khả năng so sánh. Theo quy ước cho phép poset rỗng, nó cũng là một thứ tự toàn phần.

Điều này không suy ra quan hệ rỗng trên một tập không rỗng là thứ tự bộ phận: khi đó nó thiếu các cặp đường chéo nên không phản xạ.

Khi một tài liệu quy định tập nền phải không rỗng, cần giữ quy ước đó khi xét các trường hợp biên.

## 14. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Nghĩ thứ tự bộ phận phải có cặp không so sánh được | Toàn phần là trường hợp đặc biệt của bộ phận | Kiểm tra định nghĩa thay vì suy từ tên gọi |
| Đồng nhất phản đối xứng với không đối xứng | Đây không phải hai khái niệm phủ định nhau | Dùng điều kiện hai chiều dẫn đến bằng nhau |
| Có phản xạ và phản đối xứng rồi bỏ bắc cầu | Chuỗi so sánh có thể không nhất quán | Kiểm tra đủ bộ ba liên quan |
| Coi mọi cách xếp hạng có hòa là thứ tự trên đối tượng | Hai đối tượng khác nhau có thể so được cả hai chiều | Xét tiền thứ tự, lớp tương đương hoặc quy tắc phụ |
| Dùng quan hệ chia hết trên sai miền | Số đối nhau vi phạm phản đối xứng trên $\mathbb Z$ | Giữ miền số nguyên dương hoặc nêu mô hình khác |
| Dùng cạnh trực tiếp như toàn bộ quan hệ trước sau | Thiếu các cặp phản xạ và bắc cầu | Định nghĩa bao đóng phù hợp |
| Thứ tự tuyến tính được chọn làm thay đổi quan hệ gốc | Cặp không so sánh được chỉ được quyết định trong mở rộng | Phân biệt thứ tự bộ phận và lịch cụ thể |
| Đổi thứ tự từng tọa độ thành từ điển mà không nêu ưu tiên | Đã đổi ý nghĩa so sánh | Ghi rõ tiêu chí và thứ tự ưu tiên |

## 15. Bài tập tự kiểm tra

### Bài 1: Bao hàm hai tập một phần tử

Trên $\mathcal P(\{a,b\})$, hai phần tử $\{a\}$ và $\{b\}$ có so sánh được theo $\subseteq$ không?

**Gợi ý đáp án:** không. Mỗi tập chứa một phần tử mà tập kia không chứa. Đây là nhân chứng thứ tự bao hàm không toàn phần.

### Bài 2: Chia hết

Trên số nguyên dương, 3 và 12 có so sánh được theo chia hết không? Còn 4 và 6?

**Gợi ý đáp án:** 3 đứng trước 12 vì $3\mid12$. Hai số 4 và 6 không so sánh được vì không số nào chia hết số kia.

### Bài 3: So sánh theo tọa độ

Với thứ tự từng tọa độ trên $\mathbb N^2$, so sánh $(2,4)$ và $(3,5)$; sau đó so sánh $(2,5)$ và $(3,4)$.

**Gợi ý đáp án:** $(2,4)\preceq(3,5)$. Hai cặp ở trường hợp sau không so sánh được vì mỗi cặp có một tọa độ lớn hơn cặp kia.

### Bài 4: Cùng điểm nhưng khác bản ghi

Quan hệ “điểm của bản ghi x không lớn hơn điểm của bản ghi y” có nhất thiết phản đối xứng trên tập các bản ghi không?

**Gợi ý đáp án:** không. Hai bản ghi khác nhau cùng điểm làm cả hai chiều đúng. Cần phân biệt bằng điểm với bằng nhau của đối tượng.

### Bài 5: Một lịch không tạo thêm phụ thuộc

Hai tác vụ không có đường phụ thuộc theo cả hai hướng. Một lịch hợp lệ đặt A trước B. Có thể suy ra A là tiên quyết của B không?

**Gợi ý đáp án:** không. Lịch đã chọn một thứ tự cho cặp chưa bị phụ thuộc ràng buộc. Nó không thêm sự thật phụ thuộc vào quan hệ ban đầu.

## 16. Quy trình xác định một quan hệ thứ tự

Có thể thực hiện theo thứ tự:

1. Xác định tập nền và ý nghĩa $x\preceq y$.
2. Kiểm tra phản xạ, phản đối xứng và bắc cầu.
3. Nếu thiếu một tính chất, chỉ ra đúng nhân chứng thay vì gọi chung là thứ tự.
4. Nếu đã là thứ tự bộ phận, kiểm tra mọi cặp có so sánh được không.
5. Ghi rõ dạng nghiêm ngặt hoặc không nghiêm ngặt.
6. Với mô hình thực tế, phân biệt quan hệ gốc với một cách liệt kê hoặc lịch được chọn thêm.

Thứ tự bộ phận giữ những so sánh có căn cứ mà không buộc mọi đối tượng phải xếp trên một hàng. Thứ tự toàn phần bổ sung khả năng so sánh mọi cặp. Việc chọn đúng loại thứ tự giúp mô tả chính xác bao hàm, phụ thuộc và những tiêu chí hơn kém trong hệ thống.