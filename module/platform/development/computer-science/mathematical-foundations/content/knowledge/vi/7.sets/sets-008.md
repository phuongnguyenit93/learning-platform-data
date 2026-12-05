# Tập lũy thừa và quan hệ với tập các tập con

Tập lũy thừa của một tập hợp là tập hợp chứa **tất cả các tập con** của tập ban đầu. Nếu `A` là một tập, tập lũy thừa thường được ký hiệu là `P(A)` hoặc `2^A`. Vì mỗi phần tử của `P(A)` lại là một tập hợp, tập lũy thừa là một ví dụ quan trọng về cấu trúc “tập hợp của các tập hợp”.

Khái niệm này giúp mô tả mọi lựa chọn có thể tạo từ một nhóm đối tượng: mọi nhóm quyền của người dùng, mọi tập tính năng được bật, mọi tập đỉnh được chọn trong đồ thị hoặc mọi tập con của dữ liệu. Trong khoa học máy tính, số lượng phần tử của tập lũy thừa còn giải thích vì sao nhiều bài toán tìm kiếm vét cạn có không gian trạng thái tăng theo hàm mũ.

## 1. Định nghĩa tập lũy thừa

Với một tập hợp `A`, tập lũy thừa của `A` là:

\[
\mathcal{P}(A)=\{X\mid X\subseteq A\}.
\]

Nghĩa là `X` thuộc `P(A)` khi và chỉ khi `X` là tập con của `A`. Mỗi phần tử của tập lũy thừa là một tập con, kể cả tập rỗng và chính tập ban đầu.

Ví dụ, cho:

\[
A=\{a,b\}.
\]

Các tập con của `A` là:

- `∅`: không chọn phần tử nào.
- `{a}`: chỉ chọn `a`.
- `{b}`: chỉ chọn `b`.
- `{a,b}`: chọn cả hai phần tử.

Do đó:

\[
\mathcal{P}(A)=\{\emptyset,\{a\},\{b\},\{a,b\}\}.
\]

Lưu ý sự khác nhau giữa phần tử và tập con:

- `a ∈ A`: `a` là một phần tử của `A`.
- `{a} ⊆ A`: tập chỉ chứa `a` là tập con của `A`.
- `{a} ∈ P(A)`: tập `{a}` là một phần tử của tập lũy thừa.

Hai phát biểu sau tương đương theo định nghĩa tập lũy thừa:

\[
X\in\mathcal{P}(A)\quad\Longleftrightarrow\quad X\subseteq A.
\]

Không nên viết `a ∈ P(A)` chỉ vì `a ∈ A`; phần tử của `P(A)` phải là một tập con của `A`. Nếu muốn nói tập một phần tử `{a}` thuộc `P(A)`, phải viết `{a} ∈ P(A)`.

## 2. Tập rỗng và chính tập ban đầu luôn thuộc tập lũy thừa

Với mọi tập hợp `A`, ta có:

\[
\emptyset\subseteq A\qquad\text{và}\qquad A\subseteq A.
\]

Vì vậy:

\[
\emptyset\in\mathcal{P}(A),\qquad A\in\mathcal{P}(A).
\]

Hai trường hợp này vẫn đúng khi `A` rỗng. Nếu `A = ∅`, tập con duy nhất của `A` là chính `∅`, nên:

\[
\mathcal{P}(\emptyset)=\{\emptyset\}.
\]

Do đó `P(∅)` có một phần tử. Cần phân biệt `∅` và `{∅}`:

- `∅` là tập không có phần tử.
- `{∅}` là tập có đúng một phần tử, và phần tử đó là tập rỗng.

Ví dụ này thường giúp tránh nhầm lẫn giữa một tập và tập chứa tập đó.

## 3. Số lượng tập con của một tập hữu hạn

Nếu `A` có `n` phần tử phân biệt, mỗi phần tử có đúng hai lựa chọn độc lập:

1. Có mặt trong tập con.
2. Không có mặt trong tập con.

Vì có `n` lựa chọn nhị phân độc lập, số tập con là:

\[
|\mathcal{P}(A)|=2^n.
\]

Ví dụ:

| Số phần tử của `A` | Số tập con `2^n` |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 10 | 1.024 |
| 20 | 1.048.576 |
| 30 | 1.073.741.824 |

Với `A = {a,b,c}`, ta có tám tập con:

\[
\begin{aligned}
\mathcal{P}(A)=\{&\emptyset,\{a\},\{b\},\{c\},\\
&\{a,b\},\{a,c\},\{b,c\},\{a,b,c\}\}.
\end{aligned}
\]

### Vì sao công thức là `2^n`?

Có thể chứng minh bằng quy nạp theo `n`.

- **Cơ sở:** nếu `n = 0`, tập rỗng chỉ có một tập con là `∅`. Ta có `1 = 2^0`.
- **Bước quy nạp:** giả sử một tập có `n` phần tử có `2^n` tập con. Thêm một phần tử mới `x`. Mỗi tập con cũ tạo ra đúng hai tập con mới: một tập không chứa `x`, một tập có thêm `x`. Vì vậy số tập con mới là `2 × 2^n = 2^(n+1)`.

Theo quy nạp, mọi tập hữu hạn có `n` phần tử đều có `2^n` tập con.

## 4. Tập lũy thừa và quan hệ bao hàm

Tập lũy thừa phản ánh trực tiếp quan hệ tập con. Nếu `A ⊆ B`, mọi tập con của `A` cũng là tập con của `B`. Do đó:

\[
A\subseteq B\quad\Rightarrow\quad\mathcal{P}(A)\subseteq\mathcal{P}(B).
\]

Chiều ngược lại cũng đúng:

\[
\mathcal{P}(A)\subseteq\mathcal{P}(B)\quad\Rightarrow\quad A\subseteq B.
\]

Để thấy điều này, lấy một phần tử bất kỳ `a ∈ A`. Khi đó tập một phần tử `{a}` là tập con của `A`, nên `{a} ∈ P(A)`. Vì `P(A) ⊆ P(B)`, ta có `{a} ∈ P(B)`, tức `{a} ⊆ B`. Suy ra `a ∈ B`. Vì `a` được chọn tùy ý, `A ⊆ B`.

Vậy:

\[
\boxed{A\subseteq B\quad\Longleftrightarrow\quad\mathcal{P}(A)\subseteq\mathcal{P}(B)}.
\]

Một hệ quả là:

\[
\mathcal{P}(A)=\mathcal{P}(B)\quad\Longleftrightarrow\quad A=B.
\]

Nếu `A` là tập con thực sự của `B`, tức `A ⊂ B`, thì `P(A)` cũng là tập con thực sự của `P(B)`. Phần tử `x ∈ B \ A` tạo ra tập `{x}` thuộc `P(B)` nhưng không thuộc `P(A)`.

## 5. Các phép toán tập hợp trên tập lũy thừa

Với hai tập `A` và `B`, một số quan hệ hữu ích là:

### Giao

\[
\mathcal{P}(A\cap B)=\mathcal{P}(A)\cap\mathcal{P}(B).
\]

Một tập `X` thuộc vế trái khi và chỉ khi `X ⊆ A ∩ B`, tức là `X ⊆ A` và `X ⊆ B`. Điều đó tương đương `X` thuộc cả `P(A)` lẫn `P(B)`.

### Hợp

Ta luôn có:

\[
\mathcal{P}(A)\cup\mathcal{P}(B)
\subseteq\mathcal{P}(A\cup B).
\]

Nếu `X ⊆ A` hoặc `X ⊆ B`, hiển nhiên `X ⊆ A ∪ B`. Nhưng chiều ngược lại không đúng nói chung: một tập con của `A ∪ B` có thể chứa đồng thời phần tử từ `A` và `B`, nên không là tập con của riêng `A` hoặc riêng `B`.

Ví dụ, `A = {1}` và `B = {2}`. Khi đó `{1,2} ∈ P(A ∪ B)`, nhưng `{1,2}` không thuộc `P(A) ∪ P(B)`.

Đẳng thức xảy ra khi một trong hai tập là tập con của tập kia:

\[
\mathcal{P}(A)\cup\mathcal{P}(B)=\mathcal{P}(A\cup B)
\]

nếu `A ⊆ B` hoặc `B ⊆ A`.

### Hiệu

\[
\mathcal{P}(A)\cap\mathcal{P}(B)
=\mathcal{P}(A\cap B).
\]

Vì thế, một tập thuộc `P(A)` nhưng không thuộc `P(B)` là một tập con của `A` không phải tập con của `B`. Ta có thể viết:

\[
\mathcal{P}(A)\setminus\mathcal{P}(B)
=\{X\subseteq A\mid X\nsubseteq B\}.
\]

## 6. Tập lũy thừa lặp và tập hợp của các tập hợp

Vì các phần tử của `P(A)` là tập hợp, ta có thể tiếp tục lấy tập lũy thừa của chính tập lũy thừa:

\[
\mathcal{P}(\mathcal{P}(A)).
\]

Đây là tập hợp chứa tất cả các tập con của `P(A)`, tức các họ tập con của `A`.

Ví dụ, nếu `A = {a}`, thì:

\[
\mathcal{P}(A)=\{\emptyset,\{a\}\}.
\]

Tập lũy thừa của tập này là:

\[
\mathcal{P}(\mathcal{P}(A))=
\{\emptyset,\{\emptyset\},\{\{a\}\},\{\emptyset,\{a\}\}\}.
\]

Ở đây có nhiều lớp ngoặc nhọn vì mỗi lớp biểu thị một tập hợp khác nhau. Chẳng hạn `{a}` là một phần tử của `P(A)`, còn `{{a}}` là tập có một phần tử là `{a}` và là phần tử của `P(P(A))`.

Nếu `|A| = n` hữu hạn, thì:

\[
|\mathcal{P}(\mathcal{P}(A))|=2^{2^n}.
\]

Số lượng tăng rất nhanh ngay cả khi `n` còn nhỏ. Với `n = 3`, `P(A)` có 8 phần tử và `P(P(A))` có `2^8 = 256` phần tử.

## 7. Tập lũy thừa và tích Descartes

Hai cấu trúc `P(A × B)` và `P(A) × P(B)` không giống nhau.

- `P(A × B)` là tập tất cả các tập con của tập các cặp có thứ tự `(a,b)`.
- `P(A) × P(B)` là tập các cặp `(X,Y)`, trong đó `X ⊆ A` và `Y ⊆ B`.

Một phần tử của cấu trúc thứ nhất là một quan hệ bất kỳ giữa `A` và `B`. Một phần tử của cấu trúc thứ hai là một cặp gồm hai tập con, một từ mỗi miền.

Ví dụ, cho `A = {a}` và `B = {1}`. Khi đó `A × B = {(a,1)}` và:

\[
\mathcal{P}(A\times B)=\{\emptyset,\{(a,1)\}\}.
\]

Trong khi đó:

\[
\mathcal{P}(A)\times\mathcal{P}(B)
=\{(\emptyset,\emptyset),\;(\emptyset,\{1\}),\;(\{a\},\emptyset),\;(\{a\},\{1\})\}.
\]

Hai tập này khác nhau về loại phần tử và số lượng phần tử. Với `|A|=m`, `|B|=n` hữu hạn:

\[
|\mathcal{P}(A\times B)|=2^{mn},
\qquad
|\mathcal{P}(A)\times\mathcal{P}(B)|=2^m\cdot2^n=2^{m+n}.
\]

Không nên phân phối tập lũy thừa qua tích Descartes như thể hai biểu thức này đồng nhất.

## 8. Tập lũy thừa và hàm đặc trưng

Mỗi tập con `X ⊆ A` có thể được biểu diễn bằng một hàm đặc trưng:

\[
\chi_X:A\rightarrow\{0,1\},
\]

trong đó:

\[
\chi_X(a)=
\begin{cases}
1,&a\in X,\\
0,&a\notin X.
\end{cases}
\]

Mỗi tập con xác định duy nhất một hàm đặc trưng và ngược lại, mỗi hàm từ `A` đến `{0,1}` xác định một tập con gồm những phần tử được gán giá trị 1. Vì vậy, có một tương ứng một-một giữa `P(A)` và tập các hàm `A → {0,1}`:

\[
\mathcal{P}(A)\cong\{f\mid f:A\rightarrow\{0,1\}\}.
\]

Nếu `A` có `n` phần tử, mỗi hàm có `n` vị trí đầu vào và mỗi vị trí có hai giá trị lựa chọn, nên số hàm là `2^n`. Đây là một cách nhìn khác để hiểu công thức số tập con.

Trong chương trình, hàm đặc trưng có thể được lưu bằng mảng Boolean hoặc bitmask. Bit `1` biểu thị phần tử được chọn; bit `0` biểu thị phần tử không được chọn.

## 9. Biểu diễn tập lũy thừa bằng bitmask

Với tập hữu hạn có `n` phần tử được đánh chỉ số từ `0` đến `n-1`, mỗi tập con tương ứng với một mặt nạ nhị phân có `n` bit. Bit thứ `i` bằng 1 khi phần tử ở vị trí `i` thuộc tập con.

Ví dụ, cho `A = {a,b,c}` và quy ước bit thấp nhất tương ứng với `a`:

| Bitmask | Tập con |
|---|---|
| `000` | `∅` |
| `001` | `{a}` |
| `010` | `{b}` |
| `011` | `{a,b}` |
| `100` | `{c}` |
| `101` | `{a,c}` |
| `110` | `{b,c}` |
| `111` | `{a,b,c}` |

Có thể liệt kê tất cả tập con bằng cách duyệt các số nguyên từ `0` đến `2^n - 1` và kiểm tra từng bit.

```java
import java.util.ArrayList;
import java.util.List;

public class PowerSetExample {
    // values must contain distinct elements; n is limited to 20 here.
    static <T> List<List<T>> powerSet(List<T> values) {
        int n = values.size();
        if (n > 20) {
            throw new IllegalArgumentException("Too many elements to enumerate");
        }

        int subsetCount = 1 << n;
        List<List<T>> result = new ArrayList<>(subsetCount);

        for (int mask = 0; mask < subsetCount; mask++) {
            List<T> subset = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    subset.add(values.get(i));
                }
            }
            result.add(subset);
        }

        return result;
    }
}
```

Hàm giả định danh sách đầu vào không chứa phần tử trùng lặp, vì một tập hợp toán học không có phần tử trùng. Giới hạn `n ≤ 20` trong ví dụ nhằm tránh tạo một danh sách kết quả quá lớn và bảo đảm phép dịch bit `1 << n` nằm trong phạm vi sử dụng an toàn ở đây.

Nếu mỗi tập con được xây dựng bằng cách kiểm tra tối đa `n` bit, thời gian liệt kê là `O(n·2^n)`. Bản thân số lượng tập con là `2^n`, nên chỉ riêng việc xuất tất cả tập con đã cần thời gian ít nhất tỷ lệ với kích thước đầu ra. Bộ nhớ lưu toàn bộ các tập con cũng có thể tăng theo cấp số mũ; nếu chỉ cần duyệt, có thể sinh từng tập con thay vì lưu tất cả cùng lúc.

## 10. Ứng dụng của tập lũy thừa trong khoa học máy tính

### Không gian cấu hình

Giả sử một ứng dụng có `n` tính năng bật/tắt độc lập. Mỗi cấu hình là một tập con của tập các tính năng. Vì vậy số cấu hình có thể có là `2^n`. Khi `n` tăng, việc thử toàn bộ cấu hình trở nên nhanh chóng không khả thi.

### Tập quyền và vai trò

Nếu hệ thống có tập quyền `Permissions`, một vai trò có thể được mô hình hóa bằng một tập con của `Permissions`. Tập tất cả vai trò có thể biểu diễn bằng `P(Permissions)`. Với `n` quyền, có `2^n` nhóm quyền có thể có, kể cả nhóm không có quyền nào.

### Tìm kiếm vét cạn và bài toán tối ưu

Trong một bài toán chọn phần tử, mỗi phương án chọn là một tập con của tập đầu vào. Nếu có `n` phần tử, thuật toán thử mọi tập con có thể cần xét `2^n` phương án. Đây là nguồn gốc thường gặp của độ phức tạp thời gian mũ trong các thuật toán vét cạn.

Ví dụ, bài toán subset sum hỏi có tồn tại tập con nào có tổng bằng một giá trị mục tiêu hay không. Cách vét cạn đơn giản duyệt mọi phần tử của `P(A)` và tính tổng của tập con đó. Nếu mỗi lần tính tổng duyệt tối đa `n` phần tử, thời gian có thể là `O(n·2^n)`.

### Quan hệ và đồ thị

Một quan hệ từ `A` đến `B` là một tập con của tích Descartes `A × B`. Vì vậy, tập tất cả quan hệ từ `A` đến `B` chính là `P(A × B)`. Với đồ thị có tập đỉnh `V`, tập cạnh của đồ thị vô hướng đơn có thể được chọn từ các cặp đỉnh phù hợp; tập tất cả lựa chọn cạnh là một cấu trúc tập con của các cạnh ứng viên.

Như vậy, tập lũy thừa không chỉ là một định nghĩa trừu tượng. Nó mô tả không gian các lựa chọn, cấu hình, quan hệ và trạng thái có thể có.

## 11. Tập lũy thừa của tập vô hạn và định lý Cantor

Với tập hữu hạn, số phần tử của tập lũy thừa là `2^n`. Với tập vô hạn, ta dùng khái niệm lực lượng để so sánh kích thước các tập.

Định lý Cantor khẳng định rằng với mọi tập `A`, tập lũy thừa của nó có lực lượng lớn hơn tập ban đầu:

\[
|A|<|\mathcal{P}(A)|.
\]

Ý tưởng chứng minh gồm hai phần:

1. Có thể ánh xạ mỗi phần tử `a ∈ A` tới tập một phần tử `{a} ∈ P(A)`, nên có một ánh xạ đơn ánh từ `A` vào `P(A)`.
2. Không tồn tại ánh xạ toàn ánh từ `A` lên `P(A)`.

Để thấy phần thứ hai, giả sử có một hàm toàn ánh `f:A → P(A)`. Xét tập:

\[
D=\{a\in A\mid a\notin f(a)\}.
\]

Vì `D ⊆ A`, nên `D ∈ P(A)`. Do `f` toàn ánh, phải tồn tại `d ∈ A` sao cho `f(d)=D`. Hỏi `d` có thuộc `D` không?

- Nếu `d ∈ D`, theo định nghĩa `D`, ta có `d ∉ f(d) = D`, mâu thuẫn.
- Nếu `d ∉ D`, theo định nghĩa `D`, ta có `d ∈ f(d) = D`, cũng mâu thuẫn.

Không thể có hàm toàn ánh như vậy. Kết hợp với ánh xạ đơn ánh ở trên, ta kết luận `P(A)` có lực lượng lớn hơn `A`.

Hệ quả là không có tập nào có lực lượng lớn nhất: với bất kỳ tập nào, tập lũy thừa của nó luôn có lực lượng lớn hơn. Đây là một kết quả nền tảng của lý thuyết tập hợp.

## 12. Những nhầm lẫn thường gặp

**Nhầm phần tử của tập với phần tử của tập lũy thừa.** Nếu `a ∈ A`, thì `{a} ∈ P(A)`. Không thể tự động kết luận `a ∈ P(A)` vì phần tử của tập lũy thừa là các tập con.

**Quên tập rỗng và chính tập ban đầu.** Cả `∅` và `A` luôn là phần tử của `P(A)`. Với `A = ∅`, `P(A) = {∅}`, không phải `∅`.

**Đếm số tập con bằng `n` thay vì `2^n`.** Mỗi phần tử có hai lựa chọn độc lập là được chọn hoặc không được chọn. Vì vậy số tập con tăng theo cấp số nhân.

**Cho rằng tập lũy thừa của hợp bằng hợp các tập lũy thừa.** Nói chung chỉ có `P(A) ∪ P(B) ⊆ P(A ∪ B)`. Một tập con của hợp có thể chứa phần tử từ cả hai tập.

**Nhầm `P(A × B)` với `P(A) × P(B)`.** Một bên chứa các tập con của các cặp; bên kia chứa các cặp gồm hai tập con. Loại phần tử và lực lượng của chúng khác nhau.

**Cho rằng có thể liệt kê hết tập con của một tập vô hạn bằng vòng lặp hữu hạn.** Công thức `2^n` áp dụng trực tiếp cho tập hữu hạn. Với tập vô hạn, cần dùng lập luận về lực lượng và các định lý của lý thuyết tập hợp.

## 13. Quy trình giải bài toán về tập lũy thừa

Khi gặp bài toán liên quan đến `P(A)`, hãy thực hiện:

1. **Xác định tập gốc:** ghi rõ các phần tử và miền của `A`.
2. **Xác định phần tử của tập lũy thừa:** mỗi phần tử cần xét là một tập `X`, không phải một phần tử đơn lẻ của `A`.
3. **Chuyển về quan hệ tập con:** dùng `X ∈ P(A) ⇔ X ⊆ A`.
4. **Nếu tập hữu hạn, đếm lựa chọn:** mỗi phần tử được chọn hoặc không chọn, dẫn đến `2^n` tập con.
5. **Nếu so sánh hai tập lũy thừa:** dùng quan hệ `A ⊆ B ⇔ P(A) ⊆ P(B)`.
6. **Nếu có phép toán tập hợp:** kiểm tra từng đẳng thức bằng cách lấy một tập `X` tùy ý và chuyển điều kiện thành quan hệ bao hàm.
7. **Nếu cài đặt:** chọn bitmask hoặc cấu trúc phù hợp, đồng thời tính đến kích thước đầu ra theo hàm mũ.

## 14. Tự kiểm tra

1. Nếu `A = {1,2}`, hãy liệt kê `P(A)` và cho biết số phần tử của nó.
2. `P(∅)` bằng gì? Vì sao `P(∅)` không bằng `∅`?
3. Nếu `A ⊆ B`, quan hệ nào luôn đúng giữa `P(A)` và `P(B)`?
4. Có phải `P(A ∪ B) = P(A) ∪ P(B)` trong mọi trường hợp không? Hãy đưa ra phản ví dụ.
5. Một tập có 8 phần tử phân biệt có bao nhiêu tập con?
6. Vì sao tập tất cả các quan hệ từ `A` đến `B` là `P(A × B)`?
7. Với tập có 20 phần tử, vì sao việc lưu tất cả tập con có thể tốn nhiều bộ nhớ?
8. Phát biểu cốt lõi của định lý Cantor về `P(A)` là gì?

**Gợi ý trả lời:**

1. `P(A) = {∅, {1}, {2}, {1,2}}`; có 4 phần tử.
2. `P(∅) = {∅}` vì tập rỗng có đúng một tập con là chính nó. `P(∅)` chứa một phần tử, còn `∅` không chứa phần tử nào.
3. `P(A) ⊆ P(B)` vì mọi tập con của `A` cũng là tập con của `B`.
4. Không. Với `A={1}`, `B={2}`, tập `{1,2}` thuộc `P(A∪B)` nhưng không thuộc `P(A)∪P(B)`.
5. `2^8 = 256` tập con.
6. Một quan hệ từ `A` đến `B` là một tập con bất kỳ của `A × B`.
7. Có `2^20 = 1.048.576` tập con; mỗi tập con còn cần lưu nội dung hoặc cách biểu diễn của nó.
8. Với mọi tập `A`, tập lũy thừa `P(A)` có lực lượng lớn hơn `A`.

## Kết luận

Tập lũy thừa `P(A)` là tập gồm tất cả tập con của `A`, bao gồm tập rỗng và chính `A`. Với tập hữu hạn có `n` phần tử, nó có `2^n` phần tử; quan hệ bao hàm được bảo toàn qua phép lấy tập lũy thừa: `A ⊆ B` khi và chỉ khi `P(A) ⊆ P(B)`. Tập lũy thừa còn liên hệ với hàm đặc trưng, bitmask, quan hệ và không gian cấu hình. Trong khoa học máy tính, cấu trúc này vừa là công cụ mô hình hóa các lựa chọn vừa giải thích sự tăng trưởng hàm mũ của nhiều thuật toán vét cạn; với tập vô hạn, định lý Cantor cho biết tập lũy thừa luôn có lực lượng lớn hơn tập ban đầu.
