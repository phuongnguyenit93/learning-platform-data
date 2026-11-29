# Tập lũy thừa và quan hệ với tập các tập con

Nếu một hệ thống có ba quyền `read`, `write`, `delete`, mỗi cấu hình quyền là một tập con của ba quyền đó. Tập chứa **mọi cấu hình có thể chọn** chính là tập lũy thừa của tập quyền ban đầu.

Điểm cần chú ý là phần tử của tập lũy thừa không phải từng quyền riêng lẻ, mà là **các tập con**. Vì vậy, việc phân biệt “thuộc tập” với “là tập con” và theo dõi đúng các dấu ngoặc nhọn là nền tảng của chủ đề này.

Bài học trình bày định nghĩa, cách liệt kê, số lượng phần tử và ứng dụng vào không gian cấu hình, sinh tập con và mô hình hóa trạng thái thuật toán.

## 1. Định nghĩa tập lũy thừa

Với một tập $A$, tập lũy thừa của $A$ được ký hiệu:

$$
\mathcal P(A)
$$

và định nghĩa bởi:

$$
\mathcal P(A)=\{B\mid B\subseteq A\}.
$$

Nói cách khác, $\mathcal P(A)$ là tập chứa chính xác tất cả các tập con của $A$.

Đẳng thức quan trọng nhất là:

$$
B\in\mathcal P(A)
\quad\leftrightarrow\quad
B\subseteq A.
$$

Vế trái dùng quan hệ thuộc vì $B$ là **một phần tử** của tập lũy thừa. Vế phải dùng quan hệ bao hàm vì mọi phần tử của $B$ đều phải nằm trong $A$.

Một ký hiệu khác thường gặp là $2^A$. Trong ngữ cảnh tập hợp, ký hiệu đó biểu diễn tập lũy thừa; nó không phải việc nâng số 2 lên một tập theo phép tính số học thông thường.

## 2. Ví dụ liệt kê đầy đủ

Cho:

$$
A=\{a,b,c\},
$$

trong đó $a,b,c$ là ba nhãn phân biệt.

Các tập con được chia theo số phần tử:

| Số phần tử | Các tập con |
|---:|---|
| 0 | $\varnothing$ |
| 1 | $\{a\}$, $\{b\}$, $\{c\}$ |
| 2 | $\{a,b\}$, $\{a,c\}$, $\{b,c\}$ |
| 3 | $\{a,b,c\}$ |

Vậy:

$$
\mathcal P(A)=
\{\varnothing,
\{a\},\{b\},\{c\},
\{a,b\},\{a,c\},\{b,c\},
\{a,b,c\}\}.
$$

Có 8 phần tử trong $\mathcal P(A)$. Mỗi phần tử trong số đó là một tập.

Các tập $\{a,b\}$ và $\{b,a\}$ là cùng một tập, nên không được tính thành hai phần tử khác nhau. Tập lũy thừa không liệt kê các thứ tự sắp xếp của phần tử.

## 3. Hai phần tử luôn có mặt

Với mọi tập $A$:

$$
\varnothing\subseteq A
\qquad\text{và}\qquad
A\subseteq A.
$$

Do đó:

$$
\varnothing\in\mathcal P(A),
\qquad
A\in\mathcal P(A).
$$

### 3.1. Tập rỗng luôn là một tập con

Điều kiện $\varnothing\subseteq A$ nói rằng mọi phần tử của tập rỗng đều thuộc $A$. Không có phần tử nào để vi phạm điều kiện, nên bao hàm này đúng.

Điều đó không có nghĩa tập rỗng phải là phần tử của $A$. Chẳng hạn:

$$
\varnothing\subseteq\{a,b\},
$$

nhưng $\varnothing$ không nằm trong danh sách phần tử $a,b$ của tập này.

### 3.2. Khi A rỗng, hai phần tử vừa nêu trùng nhau

Nếu $A\ne\varnothing$, hai tập $\varnothing$ và $A$ khác nhau, nên $\mathcal P(A)$ có ít nhất hai phần tử.

Nếu $A=\varnothing$, chúng là cùng một tập. Không được tính hai lần chỉ vì xuất hiện dưới hai cách gọi.

## 4. Tập lũy thừa của tập rỗng

Tập rỗng chỉ có một tập con là chính nó. Vì vậy:

$$
\mathcal P(\varnothing)=\{\varnothing\}.
$$

Cần phân biệt:

$$
\varnothing\ne\{\varnothing\}.
$$

| Tập | Số phần tử | Phần tử của nó |
|---|---:|---|
| $\varnothing$ | 0 | Không có |
| $\{\varnothing\}$ | 1 | Tập rỗng |

Lấy tập lũy thừa thêm một lần:

$$
\mathcal P(\{\varnothing\})
=\{\varnothing,\{\varnothing\}\}.
$$

Một tập có thể chứa một tập khác, kể cả tập rỗng. Dấu ngoặc nhọn tạo một tập mới; nó không phải dấu trang trí có thể bỏ đi.

Trong bài toán cấu hình, tập quyền rỗng vẫn có đúng một lựa chọn tập con: không chọn quyền nào. Đây là ý nghĩa tự nhiên của $\mathcal P(\varnothing)$ có một phần tử.

## 5. Phân biệt phần tử, tập con và tập chứa một tập con

Cho $A=\{a,b,c\}$ như ở trên.

Ta có:

$$
\{a\}\subseteq A,
$$

nên:

$$
\{a\}\in\mathcal P(A).
$$

Tập $\{a\}$ là một tập con của $A$, đồng thời là một phần tử của $\mathcal P(A)$.

Khi $a,b,c$ đang được xem là các nhãn đối tượng riêng lẻ, ta không coi riêng nhãn $a$ là tập con $\{a\}$. Việc thêm ngoặc nhọn làm thay đổi đối tượng đang nói tới.

### 5.1. Thêm một tầng tập hợp

Vì $\{a\}\in\mathcal P(A)$, nên tập chỉ chứa tập con đó thỏa:

$$
\{\{a\}\}\subseteq\mathcal P(A).
$$

Ở đây:

- $\{a\}$ chứa nhãn $a$.
- $\{\{a\}\}$ chứa một phần tử là tập $\{a\}$.

Hai tập này ở hai tầng khác nhau.

### 5.2. Khi tập ban đầu đã có phần tử là tập

Cho một nhãn $x$ và:

$$
B=\{\varnothing,\{x\}\}.
$$

Hai phần tử của $B$ là $\varnothing$ và $\{x\}$. Các tập con của $B$ là:

$$
\varnothing,
\qquad
\{\varnothing\},
\qquad
\{\{x\}\},
\qquad
\{\varnothing,\{x\}\}.
$$

Vậy:

$$
\mathcal P(B)
=\{\varnothing,\{\varnothing\},\{\{x\}\},
\{\varnothing,\{x\}\}\}.
$$

Có thể tránh nhầm bằng cách tạm đặt tên cho các phần tử: gọi $e_1=\varnothing$, $e_2=\{x\}$. Khi đó ta chỉ đang liệt kê bốn tập con của $\{e_1,e_2\}$.

## 6. Vì sao một tập n phần tử có 2 mũ n tập con?

Giả sử:

$$
A=\{a_1,a_2,\ldots,a_n\}
$$

có $n$ phần tử phân biệt.

Để tạo một tập con $B\subseteq A$, với mỗi $a_i$ có hai lựa chọn:

1. Đưa $a_i$ vào $B$.
2. Không đưa $a_i$ vào $B$.

Mỗi dãy lựa chọn tạo đúng một tập con, và mỗi tập con xác định đúng một dãy lựa chọn. Vì có $n$ lựa chọn nhị phân độc lập:

$$
|\mathcal P(A)|=2^n.
$$

### 6.1. Biểu diễn bằng vectơ chỉ thị

Với $A=\{a,b,c\}$ và thứ tự liệt kê cố định $a,b,c$, dùng bộ ba bit để biểu diễn có chọn từng phần tử hay không:

| Vectơ chỉ thị theo thứ tự $a,b,c$ | Tập con |
|---|---|
| $(0,0,0)$ | $\varnothing$ |
| $(1,0,0)$ | $\{a\}$ |
| $(0,1,0)$ | $\{b\}$ |
| $(0,0,1)$ | $\{c\}$ |
| $(1,1,0)$ | $\{a,b\}$ |
| $(1,0,1)$ | $\{a,c\}$ |
| $(0,1,1)$ | $\{b,c\}$ |
| $(1,1,1)$ | $A$ |

Đây là một song ánh giữa các tập con của $A$ và các vectơ nhị phân độ dài $n$.

Thứ tự liệt kê chỉ phục vụ cách mã hóa. Tập con vẫn không có thứ tự nội tại.

### 6.2. Trường hợp n bằng 0

Công thức vẫn đúng:

$$
|\mathcal P(\varnothing)|=2^0=1.
$$

Không có phần tử nào cần quyết định, nhưng có một dãy quyết định rỗng, tương ứng với tập con rỗng.

### 6.3. Tốc độ tăng

| $|A|$ | $|\mathcal P(A)|$ |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 3 | 8 |
| 5 | 32 |
| 10 | 1.024 |
| 20 | 1.048.576 |

Mỗi lần thêm một phần tử mới, số tập con tăng gấp đôi. Đây là lý do việc duyệt toàn bộ cấu hình nhị phân có thể nhanh chóng trở nên tốn kém.

Định nghĩa tập lũy thừa vẫn áp dụng cho tập vô hạn. Công thức đếm theo số nguyên $2^n$ trong phần này được dùng cho trường hợp $n$ hữu hạn.

## 7. Tập lũy thừa và một họ tập con

Một **họ tập con** của $A$ là một tập $\mathcal F$ mà mọi phần tử của nó đều là tập con của $A$:

$$
\forall B\in\mathcal F:\quad B\subseteq A.
$$

Tương đương:

$$
\mathcal F\subseteq\mathcal P(A).
$$

Tập lũy thừa chứa **mọi** tập con. Một họ tập con có thể chỉ chứa một số tập con đáp ứng thêm điều kiện.

Ví dụ, với $A=\{a,b,c\}$:

$$
\mathcal F=\{\{a,b\},\{a,c\},\{b,c\}\}
$$

là họ các tập con có đúng hai phần tử. Ta có:

$$
\mathcal F\subseteq\mathcal P(A),
$$

nhưng:

$$
\mathcal F\ne\mathcal P(A)
$$

vì chẳng hạn tập rỗng không thuộc $\mathcal F$.

Một họ tập con có thể rỗng. Tập lũy thừa thì không bao giờ rỗng vì luôn chứa $\varnothing$.

### Phân biệt hai cách dùng quan hệ thuộc và bao hàm

Với một tập con $B\subseteq A$:

$$
B\in\mathcal P(A).
$$

Với một họ tập con $\mathcal F$ của $A$:

$$
\mathcal F\subseteq\mathcal P(A).
$$

Cùng một đối tượng cũng có thể được đặt trong một tầng tập hợp cao hơn, nhưng phải kiểm tra đúng định nghĩa thay vì tự thay $\in$ bằng $\subseteq$.

## 8. Quan hệ giữa bao hàm và tập lũy thừa

### 8.1. Bao hàm được bảo toàn

Với hai tập $A,B$:

$$
A\subseteq B
\quad\leftrightarrow\quad
\mathcal P(A)\subseteq\mathcal P(B).
$$

**Chiều thuận:** giả sử $A\subseteq B$. Nếu $X\in\mathcal P(A)$ thì $X\subseteq A$. Theo tính bắc cầu, $X\subseteq B$, nên $X\in\mathcal P(B)$.

Vậy $\mathcal P(A)\subseteq\mathcal P(B)$.

**Chiều đảo:** giả sử $\mathcal P(A)\subseteq\mathcal P(B)$. Vì $A\subseteq A$, ta có $A\in\mathcal P(A)$. Suy ra $A\in\mathcal P(B)$, tức $A\subseteq B$.

Lập luận này cũng đúng khi một trong các tập rỗng.

### 8.2. Tập lũy thừa xác định tập ban đầu

Từ kết quả trên:

$$
\mathcal P(A)=\mathcal P(B)
\quad\leftrightarrow\quad
A=B.
$$

Nếu hai tập lũy thừa bằng nhau, chúng bao hàm nhau. Suy ra $A\subseteq B$ và $B\subseteq A$, nên $A=B$.

Chiều ngược lại trực tiếp từ định nghĩa: cùng một tập thì có cùng các tập con.

## 9. Tập lũy thừa kết hợp với giao và hợp

### 9.1. Tập lũy thừa của giao

Ta có:

$$
\mathcal P(A\cap B)
=\mathcal P(A)\cap\mathcal P(B).
$$

Với một tập $X$ tùy ý:

$$
\begin{aligned}
X\in\mathcal P(A\cap B)
&\leftrightarrow X\subseteq A\cap B\\
&\leftrightarrow(X\subseteq A\land X\subseteq B)\\
&\leftrightarrow
X\in\mathcal P(A)\cap\mathcal P(B).
\end{aligned}
$$

Ý nghĩa: một tập nằm trọn trong phần giao khi và chỉ khi nó đồng thời nằm trọn trong cả hai tập.

### 9.2. Với hợp, chỉ có bao hàm tự động

Luôn có:

$$
\mathcal P(A)\cup\mathcal P(B)
\subseteq\mathcal P(A\cup B).
$$

Một tập con của riêng $A$ hoặc riêng $B$ chắc chắn là tập con của $A\cup B$.

Nhưng đẳng thức không đúng nói chung. Lấy:

$$
A=\{a\},\qquad B=\{b\},\qquad a\ne b.
$$

Khi đó:

$$
\mathcal P(A)\cup\mathcal P(B)
=\{\varnothing,\{a\},\{b\}\},
$$

còn:

$$
\mathcal P(A\cup B)
=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
$$

Tập $\{a,b\}$ lấy phần tử từ cả hai phía, nên thuộc tập lũy thừa của hợp nhưng không là tập con của riêng phía nào.

Không nên suy đoán phép toán tập lũy thừa phân phối qua mọi phép toán chỉ vì nó làm việc được với phép giao.

## 10. Ứng dụng: cấu hình quyền và cấu hình hợp lệ

Cho tập quyền:

$$
R=\{read,write,delete\}.
$$

Mỗi cấu hình chọn một số quyền là một phần tử của $\mathcal P(R)$. Nếu không có ràng buộc phụ, có:

$$
2^3=8
$$

cấu hình.

Giả sử quy tắc nghiệp vụ yêu cầu:

- Có `write` thì phải có `read`.
- Có `delete` thì phải có `write`.

Họ các cấu hình hợp lệ là:

$$
\mathcal F=\left\{
S\subseteq R\ \middle|\
(write\in S\rightarrow read\in S)
\land
(delete\in S\rightarrow write\in S)
\right\}.
$$

Liệt kê được:

$$
\mathcal F=
\{\varnothing,
\{read\},
\{read,write\},
\{read,write,delete\}\}.
$$

Ta có $\mathcal F\subseteq\mathcal P(R)$ nhưng chỉ có 4 cấu hình hợp lệ.

Điều này phân biệt:

- **Không gian mọi lựa chọn:** $\mathcal P(R)$.
- **Không gian lựa chọn được phép:** một họ con $\mathcal F$.
- **Cấu hình của một tài khoản cụ thể:** một tập $S\in\mathcal F$.

Công thức $2^n$ đếm mọi lựa chọn có hoặc không của $n$ phần tử phân biệt. Khi có điều kiện phụ, số lựa chọn hợp lệ có thể nhỏ hơn.

## 11. Sinh mọi tập con bằng chọn hoặc không chọn

Giả sử tập hữu hạn $A$ được liệt kê thành mảng các phần tử phân biệt:

```text
items[0], items[1], ..., items[n - 1]
```

Có thể sinh các tập con bằng hai nhánh tại mỗi vị trí:

```text
generate(i, current):
    if i == n:
        emit a copy of current
        return

    generate(i + 1, current)

    add items[i] to current
    generate(i + 1, current)
    remove items[i] from current

start with generate(0, empty set)
```

Nhánh đầu không chọn `items[i]`. Nhánh sau chọn nó. Lệnh xóa cuối khôi phục trạng thái để các lời gọi khác tiếp tục đúng.

### 11.1. Vì sao mọi kết quả đều là tập con?

Chỉ các phần tử thuộc `items`, tức thuộc $A$, được thêm vào `current`. Vì vậy mọi tập được phát ra đều nằm trong $\mathcal P(A)$.

### 11.2. Vì sao không bỏ sót tập con?

Với một tập con $B\subseteq A$ bất kỳ, tại vị trí $i$ chọn nhánh thêm vào đúng khi $items[i]\in B$.

Đường đi lựa chọn đó tồn tại trong cây đệ quy và tạo chính xác $B$. Vì vậy mọi tập con đều được sinh.

### 11.3. Vì sao không sinh trùng?

Hai đường đi khác nhau phải có một vị trí chọn khác nhau. Một đường có phần tử đó, đường kia không có. Do các phần tử đầu vào phân biệt, hai tập kết quả khác nhau.

Nếu đầu vào ban đầu là danh sách có phần tử trùng, lập luận này không còn tự bảo đảm không trùng kết quả. Cần xác định đúng tập phần tử trước khi dùng quy tắc đếm.

### 11.4. Vì sao kết thúc?

Mỗi lời gọi tăng $i$ đúng 1, và dừng khi $i=n$. Đại lượng $n-i$ giảm theo mỗi mức đệ quy, nên mọi nhánh có độ dài hữu hạn.

Với $n=0$, lời gọi ban đầu phát ra đúng một tập rỗng, khớp với $\mathcal P(\varnothing)$.

### 11.5. Sao chép và chi phí đầu ra

Cần phát ra một bản sao của `current` nếu kết quả được giữ lại. Nếu chỉ lưu tham chiếu tới cùng một tập đang bị sửa, các kết quả có thể cùng trỏ đến đối tượng thay đổi về sau.

Có $2^n$ tập kết quả. Nếu mỗi tập được xuất dưới dạng vectơ $n$ bit, kích thước đầu ra tường minh là $n2^n$ bit với $n\ge1$.

Nếu liệt kê các phần tử của từng tập, mỗi phần tử của $A$ xuất hiện trong đúng một nửa số tập con. Tổng số lần xuất hiện của phần tử trong toàn bộ đầu ra là:

$$
n2^{n-1},\qquad n\ge1.
$$

Vì vậy, việc tạo tường minh mọi tập con đã có chi phí tăng theo hàm mũ do chính số lượng đầu ra. Nếu xử lý từng kết quả rồi bỏ đi, có thể tránh lưu đồng thời toàn bộ tập lũy thừa; vùng làm việc cho đường đệ quy và tập hiện tại vẫn chỉ cần theo độ sâu $n$, ngoài phần dữ liệu kết quả được lưu riêng.

## 12. Trạng thái thuật toán có thể là một tập con

Giả sử thuật toán đang xử lý một tập công việc $V$. Trạng thái “những công việc đã hoàn thành” là một tập:

$$
Done\subseteq V.
$$

Vì vậy:

$$
Done\in\mathcal P(V).
$$

Nếu $|V|=n$, có tối đa $2^n$ tập `Done` khác nhau về mặt lựa chọn. Tuy nhiên, không phải tất cả đều nhất thiết đạt được trong thuật toán.

Ví dụ, nếu công việc B chỉ được làm sau A, trạng thái chứa B mà thiếu A có thể bị quy tắc chuyển trạng thái loại trừ.

Tập lũy thừa mô tả một không gian bao chứa các tập trạng thái có thể dùng. Những ràng buộc về thứ tự, khả năng đạt và tính hợp lệ xác định một họ nhỏ hơn bên trong không gian ấy.

## 13. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Viết $\mathcal P(A)=A$ trong ví dụ thông thường | Phần tử của hai tập ở các tầng khác nhau | Liệt kê các tập con, không chỉ liệt kê phần tử ban đầu |
| Bỏ tập rỗng khi liệt kê | Tập rỗng luôn là tập con | Kiểm tra nhóm tập con 0 phần tử |
| Bỏ chính $A$ | $A\subseteq A$ | Kiểm tra nhóm có đầy đủ $|A|$ phần tử |
| Kết luận $\mathcal P(\varnothing)=\varnothing$ | Tập rỗng có một tập con | Viết $\{\varnothing\}$ |
| Đổi $\in$ và $\subseteq$ tùy ý | Quan hệ phần tử khác quan hệ bao hàm | Dùng $B\in\mathcal P(A)\leftrightarrow B\subseteq A$ |
| Đếm các thứ tự khác nhau thành các tập con khác nhau | Tập hợp không có thứ tự | Đồng nhất $\{a,b\}$ và $\{b,a\}$ |
| Dùng $2^n$ cho số cấu hình hợp lệ khi có điều kiện phụ | Đang đếm cả cấu hình bị cấm | Mô tả họ hợp lệ $\mathcal F\subseteq\mathcal P(A)$ |
| Cho rằng tập lũy thừa phân phối qua phép hợp | Có các tập con lấy phần tử từ cả hai tập | Kiểm tra bằng phản ví dụ hai tập một phần tử |
| Lưu nhiều tham chiếu tới tập hiện tại khi sinh tập con | Kết quả có thể bị thay đổi đồng loạt | Sao chép tại thời điểm phát ra nếu cần lưu kết quả |

## 14. Bài tập tự kiểm tra

### Bài 1: Liệt kê tập lũy thừa

Cho $A=\{red,blue\}$. Hãy liệt kê $\mathcal P(A)$ và đếm số phần tử.

**Gợi ý đáp án:**

$$
\mathcal P(A)
=\{\varnothing,\{red\},\{blue\},\{red,blue\}\}.
$$

Có $2^2=4$ phần tử.

### Bài 2: Tập rỗng và tập chứa tập rỗng

Tính $\mathcal P(\varnothing)$ và $\mathcal P(\{\varnothing\})$.

**Gợi ý đáp án:**

$$
\mathcal P(\varnothing)=\{\varnothing\},
$$

$$
\mathcal P(\{\varnothing\})
=\{\varnothing,\{\varnothing\}\}.
$$

Hai kết quả lần lượt có 1 và 2 phần tử.

### Bài 3: Đếm tập con

Một tập có 5 phần tử phân biệt thì có bao nhiêu tập con? Nếu thêm một phần tử mới, số đó thay đổi thế nào?

**Gợi ý đáp án:** ban đầu có $2^5=32$ tập con. Khi thêm phần tử mới, mỗi tập con cũ sinh hai lựa chọn: không thêm hoặc thêm phần tử mới. Kết quả có $2^6=64$ tập con.

### Bài 4: Một họ tập con

Cho $A=\{1,2,3\}$ và $\mathcal F$ là họ các tập con có đúng hai phần tử. Liệt kê $\mathcal F$ và cho biết nó có bằng $\mathcal P(A)$ không.

**Gợi ý đáp án:**

$$
\mathcal F=\{\{1,2\},\{1,3\},\{2,3\}\}.
$$

Nó là tập con của $\mathcal P(A)$ nhưng không bằng, vì thiếu tập rỗng, các tập một phần tử và chính $A$.

### Bài 5: Kiểm tra phép hợp

Cho $A=\{1\}$, $B=\{2\}$. Tìm một phần tử của $\mathcal P(A\cup B)$ không thuộc $\mathcal P(A)\cup\mathcal P(B)$.

**Gợi ý đáp án:** tập $\{1,2\}$. Nó nằm trong $A\cup B$ nhưng không nằm trọn trong riêng $A$ hay riêng $B$.

## 15. Cách kiểm tra một biểu thức có tập lũy thừa

Có thể đọc theo các bước:

1. Xác định tập ban đầu và các phần tử phân biệt của nó.
2. Dịch $B\in\mathcal P(A)$ thành $B\subseteq A$.
3. Nếu đang xét một họ $\mathcal F$, kiểm tra từng phần tử của họ là tập con nào.
4. Theo dõi từng tầng ngoặc nhọn, nhất là khi tập ban đầu đã chứa các tập.
5. Khi đếm, phân biệt mọi tập con với các tập con thỏa điều kiện phụ.
6. Khi sinh kết quả bằng chương trình, kiểm tra tính đầy đủ, không trùng và chi phí đầu ra.

Tập lũy thừa gom mọi tập con của một tập thành một đối tượng toán học mới. Nó cho phép nói chính xác về toàn bộ không gian lựa chọn, còn các họ tập con mô tả những lựa chọn đáp ứng thêm điều kiện của bài toán.