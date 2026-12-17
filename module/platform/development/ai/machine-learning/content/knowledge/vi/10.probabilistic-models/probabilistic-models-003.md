# Markov random field và biểu diễn phụ thuộc vô hướng

## Vì sao cần biểu diễn phụ thuộc bằng đồ thị vô hướng?

Trong **AI_MACHINE_LEARNING**, một bài toán thực tế có thể được chuyển thành bài toán tìm kiếm, suy luận hoặc học máy. Khi chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, ta thường gặp nhiều biến **có liên hệ với nhau**: nhãn của hai pixel kề nhau, tình trạng của các thiết bị trong cùng mạng, trạng thái của nhiều khu vực trên bản đồ hoặc sở thích của những người có kết nối xã hội.

Nếu giả sử tất cả biến độc lập, ta bỏ mất cấu trúc hữu ích. Nếu xây một bảng xác suất chung cho mọi tổ hợp, số lượng giá trị lại có thể tăng theo cấp số nhân. **Markov random field (MRF)**, còn gọi là **mạng Markov** (*Markov network*), dùng **đồ thị vô hướng** để mô tả cấu trúc phụ thuộc có điều kiện và dùng các **hàm thế** (*potential functions*) để gán trọng số cho những cấu hình của các nhóm biến liên quan.

Ví dụ, trong nhận dạng nhãn vùng ảnh, hai ô kề nhau thường có nhãn giống nhau hơn hai ô ở xa. MRF cho phép mô tả **mức ưa thích nhãn giống nhau** giữa các cặp ô lân cận mà không phải khẳng định ô nào “gây ra” nhãn của ô kia.

**Sau bài học, bạn có thể:**

1. Xác định biến ngẫu nhiên, cạnh vô hướng, láng giềng và *Markov blanket* trong một MRF.
2. Diễn giải độc lập có điều kiện bằng **tính tách biệt trên đồ thị**.
3. Phân biệt **hàm thế**, **clique**, **hệ số chuẩn hóa** \(Z\), **xác suất biên**, **xác suất có điều kiện** và **cấu hình MAP**.
4. Tính tay và kiểm tra bằng Python một MRF nhị phân ba biến.
5. Giải thích suy luận chính xác bằng loại biến/truyền thông điệp và các phương pháp gần đúng khi đồ thị lớn.
6. Nhận diện giới hạn của giả định Markov, vấn đề tính toán \(Z\), chọn mô hình và đánh giá khả năng khái quát hóa.

## 1. MRF gồm những thành phần nào?

### 1.1. Đồ thị vô hướng và biến ngẫu nhiên

Một MRF được mô tả bằng đồ thị vô hướng \(G=(V,E)\). Mỗi đỉnh \(i\in V\) tương ứng một **biến ngẫu nhiên** \(X_i\); cạnh không có mũi tên \(\{i,j\}\in E\) chỉ rằng mô hình **cho phép tương tác trực tiếp** giữa \(X_i\) và \(X_j\).

Ví dụ, xét ba cảm biến A, B, C đặt dọc hành lang:

```mermaid
graph LR
    A["X_A<br/>Cảm biến A"] --- B["X_B<br/>Cảm biến B"]
    B --- C["X_C<br/>Cảm biến C"]
```

Đường nối A–B–C nói rằng A và C liên hệ **gián tiếp** thông qua B. Không có cạnh A–C không có nghĩa A và C độc lập vô điều kiện; nó gợi ý rằng **sau khi biết B**, hai biến có thể độc lập có điều kiện theo mô hình.

| Thành phần | Ý nghĩa | Trong ví dụ |
|---|---|---|
| Đỉnh \(i\) | Một biến ngẫu nhiên | \(X_A\in\{0,1\}\): cảm biến A bình thường/bất thường |
| Cạnh \(\{i,j\}\) | Tương tác cục bộ được mô hình cho phép | A–B, B–C |
| \(N(i)\) | Tập biến láng giềng của \(i\) | \(N(B)=\{A,C\}\) |
| Clique | Nhóm đỉnh mà mỗi cặp đều có cạnh nối | \(\{A,B\}\), \(\{B,C\}\) |
| Hàm thế \(\psi_C(x_C)\) | Trọng số không âm của cấu hình trên clique C | Ưu tiên hai cảm biến kề nhau cùng trạng thái |
| \(Z\) | Hệ số chuẩn hóa biến trọng số thành xác suất | Tổng trọng số của mọi cấu hình |

**Cạnh không phải quan hệ nhân quả.** Từ A–B, ta không thể suy ra “A gây ra B” hay “B gây ra A”. Đồ thị nói về quan hệ **phụ thuộc có điều kiện** và cách phân tích phân phối xác suất; muốn kết luận nhân quả cần thiết kế mô hình và giả định riêng.

### 1.2. Markov blanket

Trong một MRF có cấu trúc hợp lệ, **Markov blanket** của \(X_i\) chính là tập các **láng giềng** \(X_{N(i)}\). Khi đã biết các láng giềng, phần còn lại của mạng không cung cấp thông tin bổ sung cho phân phối có điều kiện của \(X_i\):

\[
X_i\ \perp\!\!\!\perp\
X_{V\setminus(\{i\}\cup N(i))}
\ \middle|\ X_{N(i)}.
\]

Ví dụ A–B–C: láng giềng của A chỉ có B. Khi biết \(X_B\), dữ liệu \(X_C\) không còn làm thay đổi phân phối có điều kiện của \(X_A\) **trong mô hình này**, miễn sự kiện điều kiện có xác suất dương.

**Điều kiện phụ thuộc vào mô hình đã chọn.** Nếu thế giới thực có một tác nhân chung chưa quan sát ảnh hưởng trực tiếp tới A và C, việc chỉ dùng đồ thị A–B–C có thể là giả định quá đơn giản. Không nên suy luận rằng dữ liệu thực chắc chắn tuân theo mọi độc lập có điều kiện mà ta vẽ.

## 2. Ba cách phát biểu tính chất Markov

### 2.1. Pairwise Markov: không có cạnh thì độc lập khi biết các biến còn lại

Với \(i,j\) **không kề nhau** trong đồ thị:

\[
X_i\ \perp\!\!\!\perp\ X_j
\ \middle|\ X_{V\setminus\{i,j\}}.
\]

Trong chuỗi A–B–C, vì không có cạnh A–C nên \(X_A\perp\!\!\!\perp X_C\mid X_B\).

### 2.2. Local Markov: láng giềng che chắn phần còn lại

Mỗi \(X_i\) độc lập có điều kiện với mọi biến **không phải láng giềng**, khi đã biết **toàn bộ láng giềng**:

\[
X_i\perp\!\!\!\perp X_{V\setminus(\{i\}\cup N(i))}
\mid X_{N(i)}.
\]

Từ chuỗi A–B–C, \(P(X_A\mid X_B,X_C)=P(X_A\mid X_B)\) tại những cấu hình điều kiện có xác suất dương.

### 2.3. Global Markov: tách biệt trên đồ thị

Cho ba tập đỉnh rời nhau \(U,W,S\). Nếu **mọi đường đi** từ một đỉnh trong U đến một đỉnh trong W đều đi qua S, ta nói **S tách U và W**. Khi đó mô hình có tính chất:

\[
X_U\perp\!\!\!\perp X_W\mid X_S.
\]

Trong đồ thị A–B–C, B tách A và C. Trong mạng có nhiều đường đi, muốn tách hai nhóm phải **chặn tất cả các đường**, không phải chỉ chặn một đường ngắn nhất.

| Phát biểu | Được điều kiện hóa trên | Ví dụ |
|---|---|---|
| Pairwise | Tất cả biến còn lại trừ hai đỉnh không kề | \(A\perp C\mid B\) |
| Local | Toàn bộ láng giềng của đỉnh | \(A\perp C\mid B\) |
| Global | Một tập đỉnh ngăn mọi đường nối hai nhóm | Trong A–B–C, B tách A và C |

Với phân phối **dương nghiêm ngặt** trên mọi cấu hình hữu hạn, các cách phát biểu pairwise, local và global phù hợp với nhau theo các điều kiện của định lý **Hammersley–Clifford**. Trong thực hành, ta thường **định nghĩa MRF bằng cách phân tích phân phối thành các hàm thế trên clique**; kiểu phân tích này bảo đảm những độc lập do cấu trúc đồ thị biểu diễn, kể cả khi một số hàm thế bằng 0, ở những điều kiện có xác suất dương. Tuy nhiên, chiều ngược lại của định lý từ tính chất Markov sang phép phân tích theo clique cần chú ý giả định **phân phối dương nghiêm ngặt**.

### 2.4. Điều kiện hóa khác với lấy biên

Tính độc lập có điều kiện không có nghĩa độc lập vô điều kiện:

\[
X_A\perp\!\!\!\perp X_C\mid X_B
\quad\not\Rightarrow\quad
X_A\perp\!\!\!\perp X_C.
\]

Khi **lấy biên** bỏ biến B, sự phụ thuộc giữa A và C có thể xuất hiện trong phân phối \(P(A,C)\). Trong một biểu diễn MRF mới chỉ còn A,C, có thể cần cạnh trực tiếp A–C để biểu diễn phụ thuộc ấy. Phải phân biệt việc **quan sát/điều kiện hóa B** với việc **không quan sát rồi cộng tổng qua B**.

## 3. Biểu diễn phân phối bằng clique và hàm thế

### 3.1. Từ trọng số chưa chuẩn hóa tới xác suất

Với MRF rời rạc gồm các biến \(X=(X_1,\ldots,X_n)\), ta có thể biểu diễn:

\[
\boxed{P(X=x)=\frac{1}{Z}\prod_{C\in\mathcal C}\psi_C(x_C)},
\qquad
Z=\sum_{x\in\mathcal X}\prod_{C\in\mathcal C}\psi_C(x_C).
\]

Trong đó \(\mathcal C\) là tập các clique được chọn làm **phạm vi của những hàm thế**; thường chọn các clique cực đại hoặc các clique con phù hợp. Hàm thế \(\psi_C(x_C)\) cho **trọng số không âm** của cấu hình các biến trong C.

Điều kiện để công thức xác định một phân phối xác suất là \(0<Z<\infty\). Với miền hữu hạn và các hàm thế hữu hạn, chỉ cần có ít nhất một cấu hình có trọng số dương. Nếu mọi hàm thế đều **dương nghiêm ngặt**, phân phối cũng dương trên mọi cấu hình.

**Hàm thế không phải xác suất riêng lẻ.** Giá trị \(\psi_C=3\) hoàn toàn hợp lệ, dù xác suất không thể lớn hơn 1. Ta nhân các hàm thế để có **trọng số toàn cục**, rồi chia cho tổng trọng số \(Z\).

Một cấu hình có trọng số gấp đôi cấu hình khác sẽ có xác suất gấp đôi **trong cùng một MRF và cùng hệ số Z**. Nếu nhân tất cả giá trị của **một** hàm thế với hằng số dương không phụ thuộc cấu hình, cả tử số và \(Z\) đều nhân cùng hằng số, nên phân phối không đổi.

### 3.2. Pairwise MRF

Nhiều MRF thực tế dùng **hàm thế một biến** và **hàm thế hai biến trên cạnh**:

\[
P(x)=\frac{1}{Z}
\left[\prod_{i\in V}\phi_i(x_i)\right]
\left[\prod_{\{i,j\}\in E}\psi_{ij}(x_i,x_j)\right].
\]

Trong mô hình này:

- \(\phi_i(x_i)\) thể hiện **xu hướng cục bộ** của biến \(i\), ví dụ một pixel có xác suất nhãn “nền” cao theo chứng cứ tại pixel.
- \(\psi_{ij}(x_i,x_j)\) thể hiện **mức độ tương thích** của hai biến kề nhau, ví dụ hai pixel gần nhau được ưu tiên cùng nhãn.
- \(Z\) bảo đảm tổng xác suất của **toàn bộ cấu hình** bằng 1.

**Không phải MRF nào cũng chỉ có tương tác hai biến.** Nếu một ràng buộc phải xét đồng thời ba hoặc nhiều biến (ví dụ quy tắc về nhãn của cả một vùng), có thể cần **hàm thế trên clique lớn hơn**. Việc cưỡng ép mọi tương tác nhiều biến thành các hàm thế cặp mà không thêm biến phụ thích hợp có thể làm sai phân phối cần mô hình hóa.

### 3.3. Dạng năng lượng và log-linear

Thường đặt mỗi hàm thế dương dưới dạng mũ:

\[
\psi_C(x_C)=\exp\{-E_C(x_C)\}.
\]

Khi đó:

\[
P(x)=\frac{\exp\{-E(x)\}}{Z},
\quad E(x)=\sum_{C\in\mathcal C}E_C(x_C),
\quad Z=\sum_x\exp\{-E(x)\}.
\]

**Năng lượng thấp hơn** tương ứng **xác suất lớn hơn**. Trong dạng log-linear, thay \(E_C\) bằng tổng các đặc trưng có trọng số: \(P_\theta(x)\propto\exp\big(\sum_k\theta_k f_k(x)\big)\). Những công thức này giúp liên hệ MRF với bài toán tối ưu tham số khi học từ dữ liệu.

Nếu một cấu hình **bị cấm tuyệt đối**, có thể đặt hàm thế bằng 0, tương đương năng lượng \(+\infty\) theo quy ước giới hạn. Khi đó phân phối không dương nghiêm ngặt; cần cẩn trọng nếu sử dụng các định lý yêu cầu xác suất dương.

## 4. Ví dụ tính tay: chuỗi ba biến nhị phân

Cho ba biến \(A,B,C\in\{0,1\}\), đồ thị vô hướng A–B–C. Ta thiết kế hàm thế:

\[
\psi_{AB}(a,b)=
\begin{cases}2,&a=b,\\1,&a\ne b,\end{cases}
\qquad
\psi_{BC}(b,c)=
\begin{cases}3,&b=c,\\1,&b\ne c.\end{cases}
\]

Không thêm hàm thế một biến (coi chúng bằng 1). Hai biến kề nhau được ưu tiên cùng giá trị; mức ưu tiên ở cạnh B–C mạnh hơn A–B trong ví dụ này.

Phân phối chung:

\[
P(a,b,c)=\frac{\psi_{AB}(a,b)\psi_{BC}(b,c)}{Z}.
\]

### 4.1. Tính \(Z\) bằng cách liệt kê

| A | B | C | \(\psi_{AB}\) | \(\psi_{BC}\) | Trọng số \(w(a,b,c)\) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 2 | 3 | 6 |
| 0 | 0 | 1 | 2 | 1 | 2 |
| 0 | 1 | 0 | 1 | 1 | 1 |
| 0 | 1 | 1 | 1 | 3 | 3 |
| 1 | 0 | 0 | 1 | 3 | 3 |
| 1 | 0 | 1 | 1 | 1 | 1 |
| 1 | 1 | 0 | 2 | 1 | 2 |
| 1 | 1 | 1 | 2 | 3 | 6 |

Tổng:

\[
Z=6+2+1+3+3+1+2+6=\boxed{24}.
\]

Do đó \(P(A=1,B=1,C=1)=6/24=1/4\). Hai cấu hình \((0,0,0)\) và \((1,1,1)\) có cùng xác suất cao nhất bằng \(1/4\).

### 4.2. Xác suất biên, có điều kiện và MAP

**Xác suất biên:** để tìm \(P(A=1,C=1)\), cộng theo tất cả giá trị có thể của B:

\[
P(A=1,C=1)=
P(1,0,1)+P(1,1,1)
=\frac{1+6}{24}=\boxed{\frac{7}{24}}.
\]

Ở đây \(P(A=1)=P(C=1)=1/2\), nhưng \(P(A=1,C=1)=7/24\ne1/4\). Vậy A và C **không độc lập vô điều kiện**.

**Độc lập có điều kiện:** vì B tách A và C,

\[
\begin{aligned}
P(A=1\mid B=1)&=\frac{2+6}{12}=\frac23,\\
P(C=1\mid B=1)&=\frac{3+6}{12}=\frac34,\\
P(A=1,C=1\mid B=1)&=\frac{6}{12}=\frac12
=\frac23\cdot\frac34.
\end{aligned}
\]

Khi biết B=1, việc biết thêm C không thay đổi xác suất của A:

\[
P(A=1\mid B=1,C=1)=\frac23.
\]

Nhưng khi B **chưa được quan sát**, biết C=1 làm thay đổi dự đoán về A:

\[
P(A=1\mid C=1)=\frac{7/24}{1/2}=\boxed{\frac7{12}}.
\]

**Cấu hình khả dĩ nhất (MAP):**

\[
x_{\mathrm{MAP}}\in\arg\max_{a,b,c}P(a,b,c)
=\arg\max_{a,b,c}\psi_{AB}(a,b)\psi_{BC}(b,c).
\]

Vì \(Z\) là hằng số đối với các cấu hình, tìm MAP không cần tính \(Z\) nếu chỉ so sánh **trọng số**. Kết quả MAP là **hai cấu hình đồng hạng** \((0,0,0)\) và \((1,1,1)\). Điều này **khác** với việc tối ưu từng xác suất biên riêng lẻ; chọn riêng giá trị có biên cao nhất cho từng biến không phải lúc nào cũng tạo ra một cấu hình MAP hợp lệ, nhất là với các hàm thế ràng buộc.

### 4.3. Mã Python tính chính xác bằng liệt kê

Đoạn mã sau sử dụng **thư viện chuẩn**, mô phỏng tất cả \(2^3=8\) trạng thái, chia cho \(Z\) và đối chiếu xác suất vừa tính:

```python
from itertools import product
from math import isclose


def psi_ab(a, b):
    return 2.0 if a == b else 1.0


def psi_bc(b, c):
    return 3.0 if b == c else 1.0


states = list(product((0, 1), repeat=3))
weights = {
    state: psi_ab(state[0], state[1]) * psi_bc(state[1], state[2])
    for state in states
}
z = sum(weights.values())
probs = {state: weight / z for state, weight in weights.items()}


def probability(predicate):
    return sum(p for state, p in probs.items() if predicate(state))


assert isclose(z, 24.0)
assert isclose(sum(probs.values()), 1.0)
assert isclose(probs[(1, 1, 1)], 1 / 4)

p_a1 = probability(lambda s: s[0] == 1)
p_c1 = probability(lambda s: s[2] == 1)
p_a1_c1 = probability(lambda s: s[0] == 1 and s[2] == 1)
p_b1 = probability(lambda s: s[1] == 1)
p_a1_b1 = probability(lambda s: s[0] == 1 and s[1] == 1)
p_c1_b1 = probability(lambda s: s[1] == 1 and s[2] == 1)
p_a1_b1_c1 = probs[(1, 1, 1)]

assert isclose(p_a1, 0.5)
assert isclose(p_c1, 0.5)
assert isclose(p_a1_c1, 7 / 24)
assert isclose(p_a1_b1 / p_b1, 2 / 3)
assert isclose(p_c1_b1 / p_b1, 3 / 4)
assert isclose(p_a1_b1_c1 / p_b1, 1 / 2)

map_weight = max(weights.values())
map_states = [s for s in states if weights[s] == map_weight]
assert set(map_states) == {(0, 0, 0), (1, 1, 1)}

print("Z =", z)
print("P(A=1, C=1) =", p_a1_c1)
print("P(A=1 | C=1) =", p_a1_c1 / p_c1)
print("MAP =", map_states)
```

Ví dụ này có thể liệt kê vì chỉ có ba biến nhị phân. Với \(n\) biến nhị phân, số cấu hình là \(2^n\): \(n=30\) đã có hơn một tỷ tổ hợp. Việc chọn **thuật toán suy luận tận dụng cấu trúc đồ thị** vì thế rất quan trọng.

## 5. Điều kiện cục bộ và mô hình Ising

### 5.1. Phân phối của một biến chỉ cần các láng giềng

Với pairwise MRF và các giá trị của biến còn lại đã biết, mọi hàm thế **không liên quan tới \(X_i\)** sẽ triệt tiêu khi chuẩn hóa:

\[
P(X_i=x_i\mid X_{-i}=x_{-i})
=
\frac{
\phi_i(x_i)\prod_{j\in N(i)}\psi_{ij}(x_i,x_j)
}{
\displaystyle\sum_{v\in D_i}\phi_i(v)
\prod_{j\in N(i)}\psi_{ij}(v,x_j)
}.
\]

Vế phải chỉ dùng **láng giềng** của \(i\) (và hàm thế một biến), thể hiện rõ tính chất Markov cục bộ. Công thức cũng là cơ sở của **Gibbs sampling**: lấy mẫu lần lượt một biến từ phân phối có điều kiện của nó khi giữ các biến khác cố định.

Với ví dụ A–B–C và chứng cứ A=1, C=1:

\[
P(B=1\mid A=1,C=1)
=\frac{\psi_{AB}(1,1)\psi_{BC}(1,1)}
{\sum_{b\in\{0,1\}}\psi_{AB}(1,b)\psi_{BC}(b,1)}
=\frac{2\cdot3}{1\cdot1+2\cdot3}
=\boxed{\frac67}.
\]

Ta không cần tính lại \(Z=24\) để có **xác suất có điều kiện cục bộ** này.

### 5.2. Mô hình Ising: dạng năng lượng của biến nhị phân

Một MRF cặp phổ biến là **Ising model**, với \(X_i\in\{-1,+1\}\):

\[
P(x)=\frac{1}{Z}
\exp\left(
\sum_i h_i x_i+
\sum_{\{i,j\}\in E}J_{ij}x_ix_j
\right).
\]

Ở đây:

- \(h_i\) là **trường cục bộ**: giá trị dương ưu tiên \(X_i=+1\), giá trị âm ưu tiên \(-1\).
- \(J_{ij}>0\) ưu tiên hai biến kề nhau **cùng dấu**, còn \(J_{ij}<0\) ưu tiên **khác dấu**.
- \(Z\) vẫn là tổng hàm mũ trên **mọi cấu hình**, không phải tổng riêng của từng nút.

Đặt \(H_i=h_i+\sum_{j\in N(i)}J_{ij}x_j\). Khi giữ các láng giềng cố định:

\[
P(X_i=+1\mid x_{-i})
=\frac{e^{H_i}}{e^{H_i}+e^{-H_i}}
=\frac{1}{1+e^{-2H_i}}
=\sigma(2H_i).
\]

Vậy một bước cập nhật Gibbs cho Ising là lấy Bernoulli với xác suất trên, rồi đặt biến tương ứng \(+1\) hoặc \(-1\). Công thức cũng cho thấy cách **láng giềng** tác động lên xác suất cục bộ bằng tổng các tương tác.

**Giới hạn:** mô hình Ising ở dạng trên mô tả tương tác cặp và biến hai giá trị. Các biến nhiều nhãn thường dùng những mô hình khác như **Potts model**; dữ liệu liên tục hoặc tương tác nhiều chiều cần lựa chọn hàm thế phù hợp.

## 6. Suy luận: tính xác suất từ MRF

Sau khi biết cấu trúc đồ thị và hàm thế, bài toán suy luận thường có ba dạng:

| Mục tiêu | Đại lượng | Ví dụ |
|---|---|---|
| **Chuẩn hóa** | \(Z=\sum_x\prod_C\psi_C(x_C)\) | Tổng trọng số của mọi nhãn ảnh |
| **Marginal / posterior** | \(P(X_A=a\mid X_O=o)\) | Xác suất cảm biến A bất thường khi đã biết C |
| **MAP** | \(\arg\max_x P(x\mid o)\) | Cấu hình nhãn vùng ảnh có xác suất cao nhất |

Các bài toán này có thể dùng những phép tổng hợp khác nhau. **Sum-product** phục vụ cộng tổng để tính biên; **max-product** hoặc **min-sum** phục vụ tối đa hóa cấu hình (MAP). Giá trị MAP cao không có nghĩa mọi xác suất biên đều gần 0 hay 1.

### 6.1. Loại biến (*variable elimination*)

Từ:

\[
P(a,c)=\frac{1}{Z}\sum_b
\psi_{AB}(a,b)\psi_{BC}(b,c),
\]

ta có thể **cộng qua B trước**, tạo nhân tử mới trên A và C:

\[
\tau(a,c)=\sum_b\psi_{AB}(a,b)\psi_{BC}(b,c).
\]

Thay vì liệt kê mọi cấu hình của một mạng lớn, thuật toán loại biến gom các hàm thế liên quan tới biến cần loại, nhân chúng, **cộng qua biến** đó rồi giữ nhân tử mới. Đổi **thứ tự loại biến** có thể làm kích thước nhân tử trung gian rất khác nhau.

Độ khó của suy luận chính xác liên quan chặt chẽ tới **treewidth** của đồ thị và số trạng thái của biến. Với mạng có chu trình dày đặc, các nhân tử trung gian có thể rất lớn, khiến việc tính \(Z\) và xác suất biên trở nên khó dù đồ thị gốc có ít cạnh hơn bảng xác suất đầy đủ.

### 6.2. Sum-product trên đồ thị cây

Với **đồ thị cây** và hàm thế cặp, truyền thông điệp cho phép tính biên chính xác bằng các phép tổng cục bộ. Thông điệp từ đỉnh \(i\) tới đỉnh kề \(j\):

\[
m_{i\to j}(x_j)=
\sum_{x_i}
\phi_i(x_i)\psi_{ij}(x_i,x_j)
\prod_{k\in N(i)\setminus\{j\}}m_{k\to i}(x_i).
\]

Sau khi thu đủ thông điệp, niềm tin chưa chuẩn hóa tại nút \(i\) là:

\[
\widetilde P_i(x_i)=
\phi_i(x_i)\prod_{k\in N(i)}m_{k\to i}(x_i).
\]

Chuẩn hóa theo \(x_i\) để được \(P(X_i=x_i)\). Trên cây, các thông điệp có thể đi từ lá vào gốc rồi từ gốc ra lá, không cần lặp vô hạn. Với biến có tối đa \(q\) giá trị và các hàm thế cặp, một thông điệp thông thường cần \(O(q^2)\) phép xử lý cho cạnh; tổng chi phí trên cây tỷ lệ với số cạnh nhân \(q^2\) (bỏ qua những chi tiết triển khai).

**Ví dụ có chứng cứ C=1:** giữ \(\psi_{AB}\), \(\psi_{BC}\) như mục 4 và đặt hàm thế chứng cứ tại C chỉ giữ giá trị 1. Thông điệp từ C tới B:

\[
m_{C\to B}(b)=\psi_{BC}(b,1)
=\begin{cases}1,&b=0,\\3,&b=1.\end{cases}
\]

Thông điệp tiếp từ B tới A:

\[
\begin{aligned}
m_{B\to A}(0)&=2\cdot1+1\cdot3=5,\\
m_{B\to A}(1)&=1\cdot1+2\cdot3=7.
\end{aligned}
\]

Vì A không có hàm thế riêng, chuẩn hóa \((5,7)\) cho:

\[
\boxed{P(A=1\mid C=1)=\frac7{12}},
\]

**trùng với kết quả liệt kê**. Đây là cách khai thác cấu trúc chuỗi để tránh phải nhân toàn bộ các cấu hình.

### 6.3. Cách suy luận khi đồ thị có chu trình hoặc rất lớn

| Phương pháp | Cách làm | Mức bảo đảm / lưu ý |
|---|---|---|
| **Variable elimination / junction tree** | Biến đổi phân phối thành các nhân tử, gom clique | Có thể **chính xác**, nhưng thời gian/bộ nhớ thường tăng theo treewidth |
| **Loopy belief propagation** | Lặp thông điệp sum-product/max-product trên đồ thị có vòng | **Gần đúng** nói chung; có thể không hội tụ hoặc hội tụ tới nghiệm chưa chính xác |
| **Gibbs sampling** | Lấy mẫu từng biến theo phân phối có điều kiện từ láng giềng | Tiệm cận phân phối mục tiêu khi chuỗi Markov có các điều kiện thích hợp; có thể trộn chậm |
| **Metropolis–Hastings** | Đề xuất cấu hình, chấp nhận theo tỷ số trọng số/xác suất | Cần thiết kế proposal và đánh giá hội tụ; dùng tỷ số có thể triệt tiêu \(Z\) |
| **Mean-field variational inference** | Xấp xỉ bằng một họ phân phối đơn giản, thường giả sử các biến độc lập | Tối ưu mục tiêu xấp xỉ, có thể bỏ mất tương quan quan trọng |
| **Graph cuts / tối ưu năng lượng chuyên biệt** | Giải một số bài toán MAP có dạng hàm năng lượng thích hợp | Bảo đảm tối ưu phụ thuộc **cấu trúc hàm thế**; không áp dụng cho mọi MRF |

Với MRF lớn, lựa chọn phương pháp phụ thuộc vào bài toán cần trả lời: **biên xác suất**, **mẫu ngẫu nhiên** hay **MAP**. Một thuật toán tốt cho MAP không tự động tính đúng xác suất biên, và ngược lại.

## 7. Học tham số và học cấu trúc từ dữ liệu

### 7.1. Biết đồ thị nhưng chưa biết hàm thế

Trong học máy, đồ thị \(G\) có thể được chuyên gia xác định từ cấu trúc không gian hoặc quan hệ nghiệp vụ, còn tham số \(\theta\) của các hàm thế được **học từ dữ liệu**. Với dạng log-linear:

\[
P_\theta(x)=
\frac{\exp\big(\theta^\top f(x)\big)}{Z(\theta)},
\quad
\log P_\theta(x)=\theta^\top f(x)-\log Z(\theta).
\]

Với \(N\) quan sát đầy đủ, độc lập theo thiết kế lấy mẫu:

\[
\mathcal L(\theta)=
\sum_{r=1}^N\log P_\theta(x^{(r)})
=\sum_{r=1}^N\theta^\top f(x^{(r)})
-N\log Z(\theta).
\]

Nếu mô hình thuộc họ mũ với cấu trúc thích hợp, gradient có dạng:

\[
\nabla_\theta\mathcal L(\theta)=
\sum_{r=1}^N f(x^{(r)})
-N\,\mathbb E_{P_\theta}[f(X)].
\]

Phần đầu là **thống kê đặc trưng đo từ dữ liệu**; phần sau là **kỳ vọng đặc trưng dưới mô hình**. Việc tính kỳ vọng và \(Z(\theta)\) chính xác có thể rất khó trên đồ thị lớn. Đây là lý do nhiều phương pháp ước lượng gần đúng được sử dụng.

**Lưu ý:** công thức trên mô tả học từ quan sát đầy đủ; nếu có biến ẩn, dữ liệu thiếu, ràng buộc cấu trúc hoặc tham số dùng chung, mục tiêu và cách suy luận phải điều chỉnh tương ứng. Dữ liệu nhiều hàng nhưng cùng một khu vực/cá nhân có thể phụ thuộc; cần xem lại giả định về các mẫu độc lập.

### 7.2. Pseudo-likelihood: học bằng các điều kiện cục bộ

Với một cấu hình quan sát \(x\), **pseudo-likelihood** nhân những xác suất có điều kiện cục bộ:

\[
\operatorname{PL}_\theta(x)=
\prod_{i=1}^n P_\theta(x_i\mid x_{N(i)}).
\]

Tối ưu log pseudo-likelihood trên tập huấn luyện:

\[
\max_\theta
\sum_{r=1}^N\sum_{i=1}^n
\log P_\theta\big(x_i^{(r)}\mid x_{N(i)}^{(r)}\big).
\]

Nhờ chuẩn hóa **chỉ trên miền của từng biến**, ta thường không cần tính \(Z(\theta)\) toàn cục. Đổi lại, pseudo-likelihood không giống likelihood chung và có giới hạn: phụ thuộc vào tính đúng đắn của điều kiện cục bộ, dữ liệu, tính nhận dạng tham số và giả định mô hình. Không nên diễn giải tối ưu pseudo-likelihood là đã tính chính xác phân phối chung của mọi cấu hình.

### 7.3. Học cả cấu trúc đồ thị

Khi chưa biết cạnh nào nên tồn tại, có thể **học cấu trúc** từ dữ liệu bằng cách kiểm tra độc lập có điều kiện, regularization tạo ma trận tương tác thưa hoặc các phương pháp chọn cấu trúc chuyên biệt.

Cần tránh ba nhầm lẫn:

1. Một **tương quan** quan sát được không đủ chứng minh hai biến phải có cạnh trực tiếp; tương quan có thể đi qua biến thứ ba.
2. Một cạnh xuất hiện trong MRF học được không cho biết **chiều nhân quả**.
3. Một cạnh không xuất hiện có thể do dữ liệu ít, regularization mạnh, sai đặc tả hoặc giả định điều kiện; không nên khẳng định chắc chắn không có tác động thực tế.

Trong các MRF liên tục như **Gaussian MRF**, với phân phối Gaussian đa biến không suy biến, một phần tử ngoài đường chéo bằng 0 của **ma trận precision** \(\Sigma^{-1}\) tương ứng với độc lập có điều kiện giữa hai biến khi biết những biến còn lại. Đây là liên hệ hữu ích giữa cấu trúc MRF và ước lượng ma trận thưa.

## 8. MRF, Bayesian network và conditional random field

### 8.1. Khác nhau ở ý nghĩa cạnh và phân phối được mô hình hóa

| Tiêu chí | MRF / Markov network | Bayesian network | Conditional random field (CRF) |
|---|---|---|---|
| Đồ thị | **Vô hướng**, có thể có chu trình | **Có hướng, không chu trình** (DAG) | Thường biểu diễn bằng đồ thị vô hướng trên các biến nhãn |
| Phân phối | Chung \(P(X)\) | Chung \(P(X)=\prod_iP(X_i\mid Pa_i)\) | Có điều kiện \(P(Y\mid X)\) |
| Diễn giải cạnh | Tương tác, độc lập có điều kiện theo tách biệt | Phụ thuộc theo điều kiện của cha, d-separation; không tự chứng minh quan hệ nhân quả | Tương tác giữa các **nhãn** khi đã biết đầu vào |
| Tham số | Hàm thế và \(Z\) toàn cục | Các bảng/phân phối có điều kiện chuẩn hóa cục bộ | Hàm thế có thể phụ thuộc dữ liệu quan sát \(X\); \(Z(X)\) thay đổi theo đầu vào |
| Trường hợp dùng | Nhãn ảnh, mô hình không gian, mạng tương tác | Suy luận theo quá trình sinh dữ liệu, mô hình có hướng | Gán nhãn chuỗi, phân đoạn ảnh, dự đoán có cấu trúc |

**MRF** không bắt buộc giả định một thứ tự sinh biến. **Bayesian network** đưa ra một cách phân tích có hướng; **CRF** tập trung học **phân phối của nhãn khi đã biết đầu vào**, thay vì mô hình hóa cả đầu vào và nhãn như một phân phối chung.

### 8.2. Ví dụ nhãn ảnh: phân biệt MRF chung và CRF có điều kiện

Giả sử \(Y_i\in\{0,1\}\) là nhãn “nền/vật thể” tại pixel \(i\), còn \(I\) là ảnh đầu vào đã quan sát. Một mô hình dự đoán nhãn có cấu trúc có thể có dạng:

\[
P(Y=y\mid I)=\frac{1}{Z(I)}
\prod_i\phi_i(y_i,I)
\prod_{\{i,j\}\in E}\psi_{ij}(y_i,y_j,I).
\]

Trong đó:

- \(\phi_i(y_i,I)\) liên hệ nhãn tại pixel với thông tin ảnh cục bộ hoặc điểm dự đoán từ một bộ phân loại.
- \(\psi_{ij}\) ưu tiên nhãn tương thích giữa pixel kề nhau.
- \(Z(I)=\sum_y\prod_i\phi_i(y_i,I)\prod_{\{i,j\}\in E}\psi_{ij}(y_i,y_j,I)\) chuẩn hóa **theo mọi nhãn** khi giữ ảnh I cố định.

Đây là cách biểu diễn **CRF**, tức mô hình vô hướng **có điều kiện** trên các biến nhãn. Ta không mặc nhiên có mô hình của \(P(I)\). Nếu xây MRF **chung** trên cả ảnh và nhãn, cần định nghĩa phân phối chung \(P(I,Y)\) và các hàm thế tương ứng.

Một hàm thế cặp đơn giản khi hai pixel kề nhau nên cùng nhãn:

\[
\psi_{ij}(y_i,y_j)=
\exp\big(\lambda\,\mathbf 1[y_i=y_j]\big),
\quad \lambda\ge0.
\]

Với \(\lambda\) càng lớn, cấu hình nhãn bằng nhau được tăng trọng số tương đối; **nhưng ưu tiên quá mạnh có thể làm mất ranh giới thật** giữa các vật thể. Phải đánh giá kết quả trên ảnh và nhãn chưa dùng huấn luyện để quyết định mức hợp lý.

## 9. Từ mô hình xác suất đến bài toán thực tế

### 9.1. Quy trình thiết kế

Khi cân nhắc dùng MRF trong bài toán AI, có thể đi theo thứ tự:

1. **Xác định đơn vị dự đoán và biến:** mỗi \(X_i\) biểu diễn điều gì, kiểu dữ liệu và miền giá trị nào?
2. **Xác định lý do có cạnh:** láng giềng không gian, quan hệ vật lý, cấu trúc mạng hay liên kết nghiệp vụ? Có cạnh gián tiếp bị bỏ sót không?
3. **Chọn clique và hàm thế:** tương tác một biến/cặp biến/nhóm nhiều biến; chi phí của các cấu hình có cùng đơn vị và ý nghĩa không?
4. **Làm rõ bài toán suy luận:** cần biên xác suất, cấu hình MAP, lấy mẫu hay chỉ cần giá trị hàm mục tiêu?
5. **Chọn cách tính:** liệt kê/loại biến/truyền thông điệp nếu mạng nhỏ, phương pháp gần đúng khi cấu trúc lớn hoặc có vòng dày đặc.
6. **Học tham số và kiểm tra:** chia dữ liệu phù hợp với cấu trúc phụ thuộc, kiểm tra kết quả trên dữ liệu chưa dùng để chỉnh mô hình.
7. **Đánh giá sai số và khả năng khái quát hóa:** dữ liệu tương lai hay khu vực mới có cùng cấu trúc phụ thuộc, phân phối và mức nhiễu không?

### 9.2. Thế nào là mô hình “tốt”?

Không chỉ xem mô hình có tạo ra nhãn đúng trên bộ huấn luyện hay không. Tùy mục tiêu, có thể đánh giá:

- **Độ đúng của suy luận:** trên mạng rất nhỏ, so sánh kết quả phương pháp gần đúng với **liệt kê chính xác**.
- **Chỉ số dự đoán:** accuracy, F1, IoU hoặc tổn thất cấu trúc tùy bài toán nhãn.
- **Xác suất biên có được hiệu chuẩn không:** dự báo 80% có tương ứng khoảng 80% sự kiện xảy ra trên nhóm tương tự?
- **Độ nhạy với tương tác:** thay đổi \(\lambda\), bỏ cạnh hoặc bớt hàm thế có làm dự đoán thay đổi quá mạnh không?
- **Tài nguyên:** thời gian suy luận, bộ nhớ, mức hội tụ của thuật toán gần đúng.
- **Khả năng khái quát hóa:** kết quả còn giữ khi chuyển sang vùng khác, thiết bị khác hoặc giai đoạn thời gian khác không?

Trong dữ liệu **không gian hoặc mạng xã hội**, tách ngẫu nhiên các hàng rất gần nhau vào train và test có thể khiến kết quả test quá lạc quan do **phụ thuộc và rò rỉ ngữ cảnh**. Cần cân nhắc tách theo **khu vực, cụm đối tượng hoặc thời gian** phù hợp với mục tiêu triển khai. Các quan sát liên quan nhau có thể chia sẻ thông tin, nên không nên luôn coi số hàng bằng số mẫu độc lập.

### 9.3. Khi nào không nên chọn MRF?

MRF có lợi khi **phụ thuộc cục bộ là phần quan trọng của bài toán** và việc biểu diễn thành đồ thị giúp suy luận. Nhưng nó có thể không phải lựa chọn tốt nếu:

- Bài toán chỉ cần dự đoán **độc lập từng bản ghi**, ít có tương tác đáng kể giữa các bản ghi.
- Cấu trúc đồ thị hoặc hàm thế quá khó xác định và không có dữ liệu để kiểm tra.
- Mạng dày đặc khiến suy luận và học tham số vượt ngân sách tính toán.
- Mục tiêu là giải thích **quan hệ nhân quả có hướng**, trong khi dữ liệu và giả định chỉ hỗ trợ tương tác vô hướng.
- Sai số của phương pháp gần đúng không được chấp nhận trong ứng dụng đòi hỏi kết quả xác suất rất chính xác.

## 10. Những nhầm lẫn phổ biến

| Nhầm lẫn | Vì sao sai? | Cách hiểu đúng |
|---|---|---|
| “Không có cạnh A–C ⇒ A và C độc lập.” | Có thể phụ thuộc qua B | Độc lập **có điều kiện** khi tập ngăn cách được quan sát |
| “Cạnh A–B nghĩa là A gây ra B.” | Đồ thị vô hướng không mô tả chiều nhân quả | Cạnh nói về tương tác và cấu trúc xác suất |
| “\(\psi=3\) là xác suất 300%.” | Hàm thế là **trọng số chưa chuẩn hóa** | Dùng tích thế và chia cho \(Z\) |
| “MRF luôn chỉ có nhân tử cặp.” | Có thể có tương tác trên clique lớn | Chọn clique và bậc tương tác phù hợp |
| “Có thể bỏ \(Z\) ở mọi phép suy luận.” | Xác suất biên/chung cần chuẩn hóa | MAP chỉ so sánh trọng số có thể bỏ \(Z\) chung; các xác suất vẫn cần chuẩn hóa |
| “Đã biết láng giềng thì biến còn lại độc lập vô điều kiện.” | Đây là kết luận sau **điều kiện hóa**, không phải lấy biên | Phân biệt \(P(A,C)\) và \(P(A,C\mid B)\) |
| “MRF có vòng thì truyền thông điệp vẫn chính xác.” | Loopy BP không có bảo đảm chung như trên cây | Đánh giá hội tụ và kiểm tra xấp xỉ |
| “Lấy MAP cho từng biến sẽ tạo MAP toàn cục.” | Các lựa chọn riêng lẻ có thể xung đột | Tối ưu **cấu hình chung** nếu cần MAP |
| “Bất kỳ phân phối nào cũng factorize nếu cho phép thế bằng 0.” | Chiều đảo Hammersley–Clifford cần dương nghiêm ngặt | Phân biệt các giả định cho từng chiều của định lý |
| “Dự đoán từ MRF tốt trên train là đủ.” | Dễ quá khớp và phụ thuộc khu vực/thời gian | Đánh giá trên phân phối đích và dữ liệu ngoài mẫu |

## 11. Luyện tập và tự đối chiếu

**Bài 1 — Độc lập có điều kiện.** Cho đồ thị vô hướng A–B–C–D. Những biến nào có thể được kết luận độc lập có điều kiện khi đã biết B và C? Có thể kết luận A và D độc lập vô điều kiện không?

**Bài 2 — Tính \(Z\).** Với chuỗi nhị phân A–B–C có \(\psi_{AB}(a,b)=2\) nếu bằng nhau và 1 nếu khác nhau, \(\psi_{BC}(b,c)=3\) nếu bằng nhau và 1 nếu khác nhau, hãy tự liệt kê mọi cấu hình và tính \(Z\), \(P(0,0,0)\) và \(P(1,1,1)\).

**Bài 3 — Marginal và điều kiện.** Với cùng mô hình ở bài 2, hãy tính \(P(A=1,C=1)\), \(P(A=1\mid C=1)\) và \(P(A=1\mid B=1,C=1)\). Những số này cho thấy sự khác nhau giữa **lấy biên** và **điều kiện hóa** như thế nào?

**Bài 4 — MAP.** Trong ví dụ ba biến, vì sao có hai nghiệm MAP? Nếu thêm unary potential \(\phi_A(1)=2\), \(\phi_A(0)=1\) và giữ các thế khác như cũ, cấu hình MAP sẽ là gì? Có cần tính lại \(Z\) để so sánh cấu hình MAP không?

**Bài 5 — Thiết kế MRF không gian.** Mỗi ô trên bản đồ có nhãn \(Y_i\in\{0,1\}\), các ô kề cạnh thường giống nhau. Hãy đề xuất các biến, cạnh, hàm thế một biến và hàm thế cặp. Những dữ liệu nào có thể dùng để học tham số?

**Bài 6 — Nhận diện hạn chế.** Một lưới 2D lớn có nhiều chu trình. Một nhóm chỉ chạy belief propagation nhiều vòng rồi tuyên bố kết quả là xác suất **chính xác**. Hãy nêu các điều kiện hoặc kiểm tra cần bổ sung trước khi chấp nhận kết luận đó.

**Bài 7 — Học mô hình.** Giải thích vì sao tối ưu log-likelihood của MRF dạng log-linear cần \(\log Z(\theta)\), còn pseudo-likelihood dùng các phân phối có điều kiện của từng biến có thể tránh tính \(Z\) chung. Khi nào kết quả pseudo-likelihood cần được thận trọng?

**Bài 8 — MRF hay CRF?** Bạn có ảnh đầu vào I đã quan sát và muốn dự đoán nhãn vùng Y. Bạn định nghĩa \(P(Y\mid I)\) bằng unary potentials phụ thuộc ảnh và pairwise potentials giữa các nhãn. Đây là phân phối **chung** hay **có điều kiện**? Bạn có đang định nghĩa một mô hình cho \(P(I)\) không?

<details>
<summary>Đáp án gợi ý — chỉ mở sau khi tự giải</summary>

1. Trong chuỗi A–B–C–D, B hoặc C nằm trên mọi đường từ A tới D, nên \(A\perp D\mid B,C\) (thậm chí điều kiện hóa chỉ trên B hoặc chỉ trên C cũng tách A và D). Không suy ra \(A\perp D\) vô điều kiện.
2. Tám trọng số là \(6,2,1,3,3,1,2,6\), tổng \(Z=24\). Hai xác suất \(P(0,0,0)\) và \(P(1,1,1)\) đều bằng \(6/24=1/4\).
3. \(P(A=1,C=1)=7/24\); \(P(A=1\mid C=1)=7/12\); \(P(A=1\mid B=1,C=1)=2/3\). Biết B làm A độc lập với C, còn khi bỏ qua B, A và C có thể phụ thuộc.
4. Hai cấu hình đồng nhất 000 và 111 cùng trọng số 6. Thêm \(\phi_A(1)=2\) nhân đôi trọng số mọi cấu hình có A=1; 111 có trọng số 12, lớn hơn tất cả cấu hình khác, nên MAP duy nhất là 111. Không cần \(Z\) nếu chỉ tìm \(\arg\max\) vì nó giống nhau cho mọi cấu hình.
5. Mỗi ô một biến nhị phân; cạnh nối các ô kề nhau. Unary potential dùng chứng cứ đo tại ô, pairwise potential ưu tiên nhãn giống nhau (chẳng hạn \(\exp\{\lambda\mathbf 1[Y_i=Y_j]\}\)). Có thể học từ các bản đồ có nhãn, dữ liệu ảnh hoặc cảm biến tương ứng, với chia tập theo vùng/thời gian phù hợp.
6. Loopy BP nói chung là gần đúng và có thể không hội tụ; cần kiểm tra hội tụ, độ nhạy khởi tạo, đối chiếu với suy luận chính xác trên đồ thị con nhỏ hoặc phương pháp khác, và đánh giá sai số theo mục tiêu.
7. Likelihood chung chứa \(-N\log Z(\theta)\), cần chuẩn hóa qua mọi cấu hình. Pseudo-likelihood chỉ cần chuẩn hóa cục bộ \(P(X_i\mid X_{N(i)})\), nên tránh phép tính \(Z\) chung; nhưng có thể gặp giới hạn về sai lệch mô hình, số mẫu, khả năng ước lượng và cấu trúc phụ thuộc.
8. Đó là **CRF**, mô hình \(P(Y\mid I)\) có điều kiện trên ảnh I. Nó không tự định nghĩa phân phối \(P(I)\) và không đồng nghĩa với MRF chung trên cả ảnh và nhãn.

</details>

## 12. Tổng kết

**Markov random field** biểu diễn phân phối xác suất bằng **đồ thị vô hướng** và các hàm thế cục bộ. Cạnh mô tả **tương tác có thể có**, tính tách biệt trên đồ thị cho những giả định **độc lập có điều kiện**, còn tích hàm thế kết hợp với **hệ số chuẩn hóa \(Z\)** xác định xác suất của cấu hình toàn mạng.

Khi chuyển bài toán thực tế thành mô hình, cần xác định đúng **biến và miền**, lý do hình thành **cạnh**, cấu trúc **clique**, ý nghĩa **hàm thế** và loại suy luận phải thực hiện. Các ví dụ như Ising, chuỗi cảm biến, nhãn ảnh hoặc mô hình không gian cho thấy MRF kết nối suy luận xác suất với tối ưu và học máy.

Quan trọng nhất, **mô hình cục bộ không tự động cho suy luận toàn cục dễ dàng**. Việc tính \(Z\), biên xác suất, MAP hoặc học tham số có thể tốn kém trên đồ thị lớn. Bởi vậy, cần chọn phương pháp suy luận tương ứng với cấu trúc mạng, kiểm tra giả định thống kê và đánh giá trên dữ liệu thực sự đại diện cho tình huống triển khai.
