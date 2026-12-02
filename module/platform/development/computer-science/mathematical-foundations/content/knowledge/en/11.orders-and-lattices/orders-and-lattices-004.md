# Chuỗi, phản chuỗi và các phần tử không so sánh được

Trong một thứ tự bộ phận, có những nhóm phần tử có thể xếp hoàn toàn theo thứ tự, và cũng có những nhóm mà không phần tử nào đứng trước phần tử nào. Hai kiểu cấu trúc đó được gọi là **chuỗi** và **phản chuỗi**.

Chúng giúp mô tả độ sâu của một hệ phụ thuộc, mức độ tồn tại các lựa chọn không bị thứ tự ràng buộc và cấu trúc của các tập quyền hay cấu hình nhiều tiêu chí.

Điểm cần giữ rõ là: không có cạnh trực tiếp trên một hình vẽ chưa có nghĩa không so sánh được, và một phản chuỗi về mặt phụ thuộc chưa chắc gồm những tác vụ đã sẵn sàng thực hiện ngay.

## 1. Bắt đầu từ một tập có thứ tự bộ phận

Cho poset:

$$
(P,\preceq).
$$

Quan hệ $\preceq$ phản xạ, phản đối xứng và bắc cầu.

Hai phần tử $x,y\in P$ so sánh được nếu:

$$
x\preceq y\lor y\preceq x.
$$

Chúng không so sánh được nếu:

$$
\neg(x\preceq y)\land\neg(y\preceq x).
$$

Dùng ký hiệu:

$$
x\prec y
\quad\leftrightarrow\quad
x\preceq y\land x\ne y
$$

cho quan hệ nghiêm ngặt tương ứng.

Ví dụ, với thứ tự bao hàm tập hợp:

$$
\{a\}\subseteq\{a,b\},
$$

nên hai tập so sánh được. Nhưng $\{a\}$ và $\{b\}$ không so sánh được nếu $a\ne b$.

Khác nhau không đồng nghĩa với không so sánh được: 1 và 2 khác nhau nhưng vẫn so sánh được theo $\le$.

## 2. Chuỗi là một tập con có mọi cặp so sánh được

Một tập con $C\subseteq P$ là chuỗi nếu:

$$
\forall x,y\in C:\quad
x\preceq y\lor y\preceq x.
$$

Quan hệ $\preceq$ khi hạn chế lên $C$ là một thứ tự toàn phần.

### 2.1. Ví dụ trên tập lũy thừa

Trong $\mathcal P(\{a,b,c\})$ với quan hệ $\subseteq$, tập:

$$
C=\{\varnothing,\{a\},\{a,b\},\{a,b,c\}\}
$$

là một chuỗi, vì:

$$
\varnothing\subsetneq\{a\}
\subsetneq\{a,b\}
\subsetneq\{a,b,c\}.
$$

### 2.2. Chuỗi không bắt buộc chứa các bước liền kề

Tập:

$$
\{\varnothing,\{a,b,c\}\}
$$

cũng là chuỗi. Nó bỏ qua nhiều tập ở giữa nhưng hai phần tử vẫn so sánh được.

Vì vậy chuỗi không được định nghĩa bằng việc phải đi qua mọi bậc hoặc mọi cạnh trực tiếp trên sơ đồ.

### 2.3. Chuỗi là tập, không chỉ là danh sách

Ta có thể trình bày một chuỗi hữu hạn bằng cách liệt kê tăng dần, nhưng định nghĩa của nó là một tập con cùng quan hệ được kế thừa.

Với poset vô hạn, một chuỗi có thể có cấu trúc thứ tự phức tạp hơn dãy $x_0\prec x_1\prec\cdots$. Không cần giả sử mọi chuỗi đều có một cách liệt kê như vậy.

## 3. Phản chuỗi là tập con có các phần tử phân biệt đôi một không so sánh được

Một tập con $D\subseteq P$ là phản chuỗi nếu:

$$
\forall x,y\in D,\ x\ne y:\quad
\neg(x\preceq y)\land\neg(y\preceq x).
$$

Dạng tương đương:

$$
\forall x,y\in D:\quad
x\preceq y\rightarrow x=y.
$$

Điều kiện chỉ cấm so sánh giữa các phần tử **phân biệt**. Không thể cấm $x\preceq x$ vì poset có tính phản xạ.

### 3.1. Ví dụ

Trong $\mathcal P(\{a,b,c\})$, tập:

$$
D=\{\{a\},\{b\},\{c\}\}
$$

là phản chuỗi. Không tập một phần tử nào chứa một tập một phần tử khác.

Tập:

$$
D'=\{\{a,b\},\{a,c\},\{b,c\}\}
$$

cũng là phản chuỗi.

Nói chung, các tập con hữu hạn có cùng số phần tử tạo một phản chuỗi dưới quan hệ bao hàm: nếu một tập hữu hạn nằm trong tập khác có cùng số phần tử, chúng phải bằng nhau.

Giả thiết hữu hạn trong lập luận số lượng này quan trọng. Hai tập vô hạn có cùng lực lượng vẫn có thể bao hàm thực sự nhau.

### 3.2. Không chỉ cần có một cặp không so sánh được

Phản chuỗi yêu cầu **mọi cặp phân biệt** đều không so sánh được. Một tập con có một cặp không so sánh được chưa đủ trở thành phản chuỗi.

Tương tự, có một vài cặp so sánh được chưa đủ để tập con trở thành chuỗi.

## 4. Một tập con có thể không là chuỗi cũng không là phản chuỗi

Xét các số nguyên dương với thứ tự chia hết. Trong tập:

$$
S=\{2,4,6\},
$$

ta có:

$$
2\mid4,\qquad2\mid6,
$$

nhưng 4 và 6 không chia hết nhau.

Do đó:

- $S$ không là chuỗi vì cặp 4, 6 không so sánh được.
- $S$ không là phản chuỗi vì cặp 2, 4 so sánh được.

Không phải mọi tập con đều phải thuộc một trong hai loại.

### Các trường hợp rất nhỏ

- Tập rỗng vừa là chuỗi vừa là phản chuỗi.
- Mọi tập một phần tử vừa là chuỗi vừa là phản chuỗi.
- Một tập có ít nhất hai phần tử không thể đồng thời là cả hai.

Với tập rỗng hoặc một phần tử, không có cặp phân biệt nào để tạo xung đột giữa hai điều kiện.

## 5. Ví dụ xuyên suốt: các ước dương của 12

Cho:

$$
P=\{1,2,3,4,6,12\},
$$

và:

$$
x\preceq y\quad\leftrightarrow\quad x\mid y.
$$

Đây là thứ tự bộ phận. Sơ đồ dưới đây vẽ các bước bao phủ theo hướng từ ước lên bội; các cặp tự liên hệ và cạnh bắc cầu được lược bỏ:

```mermaid
graph BT
    N1["1"] --> N2["2"]
    N1 --> N3["3"]
    N2 --> N4["4"]
    N2 --> N6["6"]
    N3 --> N6
    N4 --> N12["12"]
    N6 --> N12
```

Một số chuỗi:

$$
\{1,2,4,12\},
\qquad
\{1,3,6,12\},
\qquad
\{2,12\}.
$$

Một số phản chuỗi:

$$
\{2,3\},
\qquad
\{4,6\},
\qquad
\{3,4\}.
$$

### Không có cạnh trực tiếp chưa phải không so sánh được

Giữa 2 và 12 không có cạnh trực tiếp trong sơ đồ, nhưng có đường:

$$
2\to4\to12
$$

hoặc $2\to6\to12$. Theo tính bắc cầu, $2\mid12$.

Muốn kiểm tra không so sánh được trên sơ đồ loại này, phải xét đường đi theo cả hai hướng, không chỉ nhìn có mũi tên trực tiếp hay không.

## 6. Chuỗi cực đại khác chuỗi dài nhất

Các từ “cực đại” và “lớn nhất về số phần tử” diễn đạt hai yêu cầu khác nhau.

### 6.1. Cực đại theo bao hàm

Một chuỗi $C$ cực đại nếu không thể thêm bất kỳ phần tử nào ngoài $C$ mà vẫn giữ tính chuỗi.

Một phản chuỗi $D$ cực đại nếu không thể thêm bất kỳ phần tử nào ngoài $D$ mà vẫn giữ tính phản chuỗi.

Đây là điều kiện không mở rộng được, không phải phép so sánh số lượng với mọi lựa chọn khác.

### 6.2. Lớn nhất về số phần tử trong poset hữu hạn

Một chuỗi dài nhất có số phần tử lớn nhất trong mọi chuỗi. Một phản chuỗi lớn nhất có số phần tử lớn nhất trong mọi phản chuỗi.

Chúng đều cực đại theo bao hàm. Chiều ngược lại có thể sai.

### 6.3. Ví dụ chuỗi cực đại chưa dài nhất

Xét poset gồm hai nhánh không có so sánh chéo:

$$
a\prec b\prec c,
\qquad d\prec e.
$$

Chuỗi $\{d,e\}$ không thể thêm phần tử nào từ nhánh kia, nên cực đại. Nhưng nó chỉ có 2 phần tử, ít hơn chuỗi $\{a,b,c\}$ có 3 phần tử.

### 6.4. Ví dụ phản chuỗi cực đại chưa lớn nhất

Xét poset:

$$
a\prec b,\qquad a\prec c,
$$

với $b,c$ không so sánh được.

Phản chuỗi $\{a\}$ cực đại vì thêm $b$ hoặc $c$ đều tạo cặp so sánh được. Nhưng $\{b,c\}$ là phản chuỗi có 2 phần tử.

Một thuật toán chỉ mở rộng đến khi không thêm được phần tử có thể trả đối tượng cực đại mà chưa tối ưu về kích thước.

## 7. Chiều cao và chiều rộng của poset hữu hạn

Với poset hữu hạn $P$, định nghĩa:

- **Chiều cao** $h(P)$: số phần tử lớn nhất của một chuỗi.
- **Chiều rộng** $w(P)$: số phần tử lớn nhất của một phản chuỗi.

Trong bài, chiều cao đếm **phần tử**, không đếm cạnh. Một chuỗi 4 phần tử có chiều dài dùng trong định nghĩa này là 4, dù có thể được vẽ bằng 3 bước nối liên tiếp.

Theo quy ước:

$$
h(\varnothing)=w(\varnothing)=0.
$$

Với poset không rỗng, cả hai số ít nhất bằng 1.

### Hai cực đơn giản

- Nếu $P$ có $n\ge1$ phần tử và thứ tự toàn phần, $h(P)=n$, $w(P)=1$.
- Nếu chỉ có các cặp tự liên hệ, mọi hai phần tử phân biệt đều không so sánh được, nên $h(P)=1$, $w(P)=n$.

Các định nghĩa bằng số nguyên lớn nhất ở phần này dành cho poset hữu hạn. Với poset vô hạn, cần nêu cách dùng thuật ngữ chiều cao và chiều rộng phù hợp với ngữ cảnh.

## 8. Dùng phân hoạch để chứng minh các cận

### 8.1. Phản chuỗi gặp một chuỗi ở nhiều nhất một phần tử

Nếu hai phần tử phân biệt cùng thuộc một chuỗi, chúng so sánh được. Vì vậy chúng không thể đồng thời nằm trong một phản chuỗi.

Suy ra: nếu phân hoạch $P$ thành $k$ chuỗi, thì mọi phản chuỗi có nhiều nhất $k$ phần tử.

Do đó:

$$
w(P)\le k.
$$

### 8.2. Chuỗi gặp một phản chuỗi ở nhiều nhất một phần tử

Theo cùng lý do, nếu phân hoạch $P$ thành $r$ phản chuỗi, mọi chuỗi có nhiều nhất $r$ phần tử. Vì vậy:

$$
h(P)\le r.
$$

### 8.3. Cách xác nhận giá trị chính xác

Muốn chứng minh chiều rộng bằng $k$, có thể:

1. Chỉ ra một phản chuỗi có $k$ phần tử, cho cận dưới.
2. Phân hoạch toàn poset thành $k$ chuỗi, cho cận trên.

Hai cận trùng nhau thì kết luận chính xác.

Tương tự, một chuỗi dài $r$ cùng một phân hoạch thành $r$ phản chuỗi xác nhận chiều cao bằng $r$.

## 9. Tính chiều cao và chiều rộng trong ví dụ ước của 12

### 9.1. Chiều rộng bằng 2

Có phản chuỗi:

$$
D=\{4,6\},
$$

nên $w(P)\ge2$.

Mặt khác, phân hoạch:

$$
C_1=\{1,2,4,12\},
\qquad
C_2=\{3,6\}
$$

gồm hai chuỗi và phủ đúng mọi phần tử, không trùng nhau.

Mỗi phản chuỗi lấy được nhiều nhất một phần tử từ mỗi $C_i$, nên $w(P)\le2$.

Vậy:

$$
w(P)=2.
$$

### 9.2. Chiều cao bằng 4

Chuỗi $\{1,2,4,12\}$ có 4 phần tử, nên $h(P)\ge4$.

Phân hoạch thành các phản chuỗi:

$$
D_1=\{1\},
\quad D_2=\{2,3\},
\quad D_3=\{4,6\},
\quad D_4=\{12\}
$$

cho $h(P)\le4$.

Do đó:

$$
h(P)=4.
$$

Việc chỉ nhìn một chuỗi hoặc một phản chuỗi cho cận dưới. Phân hoạch phù hợp cung cấp lý do không thể có lựa chọn lớn hơn.

## 10. Phân lớp theo độ dài chuỗi kết thúc tại một phần tử

Với poset hữu hạn không rỗng, đặt:

$$
r(x)=\text{số phần tử lớn nhất trong một chuỗi kết thúc tại }x.
$$

Cụ thể, chuỗi đó có dạng:

$$
x_1\prec x_2\prec\cdots\prec x_m=x,
$$

và $r(x)$ là giá trị lớn nhất của $m$.

Nếu $x\prec y$, một chuỗi kết thúc tại $x$ có thể thêm $y$, nên:

$$
r(y)\ge r(x)+1.
$$

Do đó hai phần tử phân biệt có cùng giá trị $r$ không thể so sánh được.

### 10.1. Mỗi lớp r là phản chuỗi

Các tập:

$$
L_i=\{x\in P\mid r(x)=i\},
\qquad1\le i\le h(P),
$$

tạo một phân hoạch theo các phản chuỗi.

Mặt khác, một chuỗi dài $h(P)$ buộc mọi phân hoạch thành phản chuỗi dùng ít nhất $h(P)$ lớp. Vì vậy số lớp phản chuỗi ít nhất trong một phân hoạch đúng bằng chiều cao.

### 10.2. Một hệ quả đếm đơn giản

Mỗi lớp có nhiều nhất $w(P)$ phần tử, và có không quá $h(P)$ lớp. Do đó:

$$
|P|\le h(P)\,w(P).
$$

Ví dụ, một poset có 10 phần tử không thể đồng thời có chiều cao không quá 3 và chiều rộng không quá 3, vì khi đó chỉ chứa được nhiều nhất 9 phần tử theo cận trên.

Nó phải có chuỗi ít nhất 4 phần tử hoặc phản chuỗi ít nhất 4 phần tử.

## 11. Chiều cao của tập lũy thừa hữu hạn

Cho tập $U$ có $n$ phần tử và xét thứ tự bao hàm trên $\mathcal P(U)$.

Trong một chuỗi tăng nghiêm ngặt:

$$
A_0\subsetneq A_1\subsetneq\cdots\subsetneq A_m,
$$

số phần tử của tập tăng ít nhất 1 sau mỗi bước. Các số lượng chỉ nằm trong:

$$
0,1,\ldots,n.
$$

Vì vậy chuỗi có nhiều nhất $n+1$ phần tử.

Liệt kê $U=\{u_1,\ldots,u_n\}$ và chọn:

$$
\varnothing
\subsetneq\{u_1\}
\subsetneq\{u_1,u_2\}
\subsetneq\cdots
\subsetneq U
$$

đạt đúng $n+1$ phần tử. Do đó:

$$
h(\mathcal P(U))=n+1.
$$

Với $n=0$, tập lũy thừa chỉ chứa $\varnothing$, nên chiều cao bằng 1, vẫn khớp công thức.

Các lớp tập con có cùng kích thước cho những phản chuỗi hữu ích. Chỉ ra một lớp như vậy cung cấp cận dưới cho chiều rộng; muốn kết luận đó là phản chuỗi lớn nhất còn cần thêm chứng minh cận trên.

## 12. Ứng dụng vào phụ thuộc tác vụ

Cho poset tác vụ, với:

$$
x\prec y
$$

nghĩa là $x$ phải hoàn thành trước $y$, trực tiếp hoặc qua chuỗi tiên quyết.

### 12.1. Chuỗi biểu diễn một dãy bắt buộc có thứ tự

Nếu:

$$
x_1\prec x_2\prec\cdots\prec x_h,
$$

không thể hoàn thành các tác vụ đó theo thứ tự tùy ý. Chúng tạo một giới hạn về độ sâu phụ thuộc.

Nếu mỗi tác vụ mất đúng một đơn vị thời gian, chuỗi $h$ tác vụ cần ít nhất $h$ đơn vị thời gian, dù có bao nhiêu bộ xử lý.

### 12.2. Phản chuỗi không tự là tập đang sẵn sàng

Giả sử A phải trước cả B và C, còn B,C không có quan hệ trước sau. Tập $\{B,C\}$ là phản chuỗi.

Nhưng nếu A chưa hoàn thành, cả B lẫn C có thể chưa được chạy. Không có ràng buộc giữa chúng khác với việc mọi tiên quyết của chúng đã được đáp ứng.

Nếu định nghĩa tác vụ sẵn sàng là chưa hoàn thành và mọi tác vụ đứng trước nó đều đã hoàn thành, thì tập các tác vụ sẵn sàng là một phản chuỗi. Nếu hai tác vụ sẵn sàng có quan hệ $x\prec y$, tác vụ y lại đòi x đã hoàn thành, trái với x còn sẵn sàng mà chưa hoàn thành.

### 12.3. Phân lớp tạo một lịch theo mức trong mô hình đơn giản

Dùng các lớp $L_i$ theo độ dài chuỗi kết thúc tại tác vụ. Mọi tiên quyết nghiêm ngặt có mức thấp hơn.

Nếu tác vụ có thời lượng đơn vị và tài nguyên xử lý không giới hạn, có thể chạy toàn bộ lớp 1, rồi lớp 2, và tiếp tục. Lịch cần $h(P)$ lượt, đồng thời đạt cận dưới từ chuỗi dài nhất.

Với thời lượng khác nhau hoặc giới hạn bộ xử lý, cần mô hình chi phí và tài nguyên bổ sung. Chiều rộng chỉ mô tả số lượng phần tử đôi một không bị quan hệ thứ tự bắt phải trước sau nhau.

## 13. Ứng dụng vào các phương án nhiều tiêu chí

Giả sử mỗi phương án được biểu diễn bằng một vectơ chi phí, và so sánh theo từng tọa độ: nhỏ hơn hoặc bằng ở mọi tiêu chí là không tốn hơn.

Các vectơ không bị một vectơ khác nhỏ hơn nghiêm ngặt theo thứ tự này tạo một phản chuỗi. Nếu hai vectơ phân biệt trong nhóm so sánh được, vectơ lớn hơn sẽ bị vectơ nhỏ hơn lấn át và không còn đáp ứng điều kiện đã chọn.

Phản chuỗi biểu diễn những phương án cần đánh đổi: có thể tốt hơn ở tiêu chí này nhưng kém hơn ở tiêu chí khác.

Nếu sau đó dùng một tổng có trọng số hoặc thứ tự ưu tiên để chọn một phương án, ta đã bổ sung tiêu chí quyết định. Điều đó không làm các vectơ ban đầu tự trở nên so sánh được theo thứ tự từng tọa độ.

## 14. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Có một cặp không so sánh được rồi gọi cả tập là phản chuỗi | Chưa kiểm tra mọi cặp phân biệt | Dùng điều kiện đôi một |
| Thấy vài phần tử theo thứ tự rồi gọi cả tập là chuỗi | Có thể còn cặp không so sánh được | Kiểm tra mọi cặp trong tập con |
| Không có cạnh trực tiếp thì coi là không so sánh được | Sơ đồ có thể lược cạnh bắc cầu | Kiểm tra đường đi theo cả hai hướng |
| Chuỗi phải đi qua mọi phần tử ở giữa | Không nằm trong định nghĩa | Chỉ cần mọi cặp trong chuỗi so sánh được |
| Cực đại thì lớn nhất về kích thước | Không mở rộng được chưa chắc tối ưu | Tách bao hàm và số phần tử |
| Chỉ chỉ ra một chuỗi rồi khẳng định chiều cao | Mới có cận dưới | Bổ sung cận trên hoặc phân hoạch phù hợp |
| Phản chuỗi thì chạy được ngay | Có thể còn tiên quyết ngoài phản chuỗi | Kiểm tra trạng thái hoàn thành của các tiên quyết |
| Đếm cạnh thay phần tử mà không nêu quy ước | Lệch một đơn vị ở chiều cao | Ghi rõ thước đo đang dùng |
| Dùng cùng lực lượng để loại bao hàm với tập vô hạn | Tập vô hạn có thể cùng lực lượng với tập con thực sự | Giữ giả thiết hữu hạn khi so kích thước tập con |

## 15. Bài tập tự kiểm tra

### Bài 1: Chuỗi hay phản chuỗi?

Trong các ước dương của 12 với thứ tự chia hết, phân loại $\{1,3,12\}$ và $\{3,4\}$.

**Gợi ý đáp án:** $\{1,3,12\}$ là chuỗi vì $1\mid3\mid12$. Tập $\{3,4\}$ là phản chuỗi vì 3 và 4 không chia hết nhau.

### Bài 2: Không thuộc cả hai loại

Vì sao $\{2,4,6\}$ không là chuỗi và cũng không là phản chuỗi dưới quan hệ chia hết?

**Gợi ý đáp án:** 4 và 6 không so sánh được nên không là chuỗi; 2 chia hết 4 nên không là phản chuỗi.

### Bài 3: Chuỗi dài nhất trong tập lũy thừa

Nếu $|U|=4$, chiều cao của $\mathcal P(U)$ dưới bao hàm bằng bao nhiêu theo quy ước đếm phần tử?

**Gợi ý đáp án:** 5. Có thể bắt đầu từ tập rỗng và thêm một phần tử mỗi lần cho đến đủ 4 phần tử; không thể có nhiều hơn 5 kích thước khác nhau trong một chuỗi tăng nghiêm ngặt.

### Bài 4: Xác nhận chiều rộng bằng cận hai phía

Bạn tìm được phản chuỗi có 3 phần tử và phân hoạch poset thành 3 chuỗi. Có thể kết luận gì?

**Gợi ý đáp án:** chiều rộng bằng 3. Phản chuỗi cho cận dưới 3, còn phân hoạch cho cận trên 3.

### Bài 5: Phản chuỗi và tác vụ sẵn sàng

Có các phụ thuộc $A\prec B$, $A\prec C$. Khi chưa tác vụ nào hoàn thành, $\{B,C\}$ có là phản chuỗi không? Có phải tập tác vụ sẵn sàng không?

**Gợi ý đáp án:** có là phản chuỗi nếu không có quan hệ khác giữa B,C. Nhưng cả hai còn cần A, nên chưa sẵn sàng theo quy tắc mọi tiên quyết phải hoàn thành.

### Bài 6: Một cận đếm

Một poset hữu hạn có 13 phần tử và chiều cao không quá 4. Có thể chiều rộng chỉ bằng 3 không?

**Gợi ý đáp án:** không. Khi đó $|P|\le h(P)w(P)\le4\cdot3=12$, mâu thuẫn. Chiều rộng phải ít nhất 4.

## 16. Quy trình phân tích chuỗi và phản chuỗi

Có thể thực hiện theo thứ tự:

1. Xác định quan hệ thứ tự đầy đủ, không chỉ các cạnh đang vẽ.
2. Với một tập con, kiểm tra mọi cặp phân biệt có so sánh được hay không.
3. Phân biệt chuỗi, phản chuỗi và trường hợp không thuộc cả hai.
4. Khi tối ưu kích thước, tách cực đại theo bao hàm với lớn nhất về số phần tử.
5. Dùng chuỗi hoặc phản chuỗi cụ thể để tạo cận dưới.
6. Dùng phân hoạch phù hợp để tạo cận trên.
7. Khi áp dụng vào tác vụ, bổ sung trạng thái sẵn sàng, thời lượng và tài nguyên theo đúng yêu cầu.

Chuỗi cho thấy phần quan hệ có thể sắp thành một trật tự tuyến tính bên trong poset. Phản chuỗi cho thấy các phần tử mà thứ tự chưa ràng buộc theo từng cặp. Hai cấu trúc kết hợp giúp mô tả độ sâu, độ rộng và những lựa chọn cần được quyết định thêm trong một mô hình thứ tự bộ phận.