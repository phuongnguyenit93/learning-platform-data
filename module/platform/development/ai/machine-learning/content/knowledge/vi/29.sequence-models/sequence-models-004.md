# Forward algorithm để tính xác suất chuỗi

Trong chương **Mô hình chuỗi** của học phần **AI_MACHINE_LEARNING**, nhiều bài toán cần mô tả dữ liệu được tạo ra theo thứ tự thời gian hoặc thứ tự sự kiện. Một mô hình Markov ẩn (*Hidden Markov Model — HMM*) giả định rằng mỗi thời điểm có một trạng thái ẩn, trạng thái này tiến triển theo xác suất chuyển trạng thái và tạo ra quan sát theo một phân phối phát xạ. Ta quan sát được chuỗi dữ liệu nhưng không quan sát trực tiếp chuỗi trạng thái ẩn.

Với một chuỗi quan sát, câu hỏi cơ bản là: **mô hình HMM gán xác suất bao nhiêu cho chuỗi này?** Nếu liệt kê mọi chuỗi trạng thái ẩn có thể, số trường hợp tăng theo hàm mũ theo độ dài chuỗi. Forward algorithm giải quyết bài toán bằng quy hoạch động: lưu xác suất của mọi tiền tố quan sát kết thúc ở từng trạng thái, rồi tái sử dụng kết quả đó ở bước tiếp theo.

Bài học trình bày cách xác định tham số HMM, xây dựng biến forward $\alpha_t(j)$, khởi tạo, đệ quy và kết thúc để tính xác suất chuỗi. Ta sẽ tính tay một ví dụ nhỏ, cài đặt thuật toán bằng Python, xử lý số rất nhỏ bằng scaling hoặc log-sum-exp, phân tích độ phức tạp và phân biệt forward algorithm với Viterbi algorithm.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Forward algorithm là nền tảng để đánh giá likelihood của chuỗi trong HMM, phục vụ suy luận trạng thái, so sánh mô hình và các thuật toán học tham số.

Sau bài học, bạn có thể:

1. Mô tả HMM bằng phân phối trạng thái ban đầu, ma trận chuyển và mô hình phát xạ.
2. Viết xác suất chuỗi quan sát bằng cách cộng trên mọi chuỗi trạng thái ẩn.
3. Định nghĩa và diễn giải forward variable $\alpha_t(j)$.
4. Thực hiện bước khởi tạo, đệ quy và kết thúc của forward algorithm.
5. Tính xác suất chuỗi bằng tay với một HMM rời rạc nhỏ.
6. Cài đặt forward algorithm bằng Python và kiểm tra các điều kiện xác suất.
7. Giải thích nguy cơ underflow và dùng scaling hoặc log-sum-exp.
8. Phân biệt xác suất chuỗi, xác suất trạng thái và đường đi trạng thái có xác suất cao nhất.

## 1. Mô hình Markov ẩn (HMM)

HMM là mô hình xác suất sinh chuỗi, gồm một chuỗi trạng thái ẩn và một chuỗi quan sát. Trạng thái ẩn mô tả chế độ hoặc tình trạng không quan sát trực tiếp; quan sát là dữ liệu được tạo ra từ trạng thái đó.

Ví dụ:

- Trạng thái ẩn: thời tiết mưa hoặc nắng.
- Quan sát: một người có mang ô hay không.
- Trạng thái ẩn: tình trạng bình thường hoặc lỗi của máy.
- Quan sát: nhiệt độ, rung động hoặc tín hiệu cảm biến đã được rời rạc hóa.
- Trạng thái ẩn: các giai đoạn trong một chuỗi sinh học.
- Quan sát: ký hiệu nucleotide hoặc amino acid.

### 1.1. Chuỗi trạng thái và chuỗi quan sát

Ký hiệu:

- $Q_t$: trạng thái ẩn tại thời điểm $t$.
- $O_t$: quan sát tại thời điểm $t$.
- $Q_{1:T}=(Q_1,\ldots,Q_T)$: chuỗi trạng thái ẩn.
- $O_{1:T}=(O_1,\ldots,O_T)$: chuỗi quan sát.

Giả sử có $N$ trạng thái ẩn:

$$
Q_t\in\{s_1,s_2,\ldots,s_N\}.
$$

Với HMM rời rạc, mỗi quan sát thuộc một tập ký hiệu hữu hạn:

$$
O_t\in\{v_1,v_2,\ldots,v_M\}.
$$

### 1.2. Ba thành phần tham số

Một HMM thường được ký hiệu:

$$
\lambda=(\boldsymbol{\pi},A,B).
$$

**Phân phối trạng thái ban đầu**:

$$
\pi_i=P(Q_1=s_i),\qquad
\sum_{i=1}^{N}\pi_i=1.
$$

**Ma trận chuyển trạng thái**:

$$
a_{ij}=P(Q_t=s_j\mid Q_{t-1}=s_i).
$$

Mỗi hàng của $A$ là phân phối xác suất chuyển đi từ một trạng thái:

$$
\sum_{j=1}^{N}a_{ij}=1.
$$

**Mô hình phát xạ**:

$$
b_j(o)=P(O_t=o\mid Q_t=s_j).
$$

Với quan sát rời rạc, mỗi hàng phát xạ là một phân phối trên các ký hiệu:

$$
\sum_{m=1}^{M}b_j(v_m)=1.
$$

Quy ước trong bài này: $a_{ij}$ là xác suất đi từ trạng thái $i$ sang trạng thái $j$; hàng là trạng thái trước và cột là trạng thái sau. Việc giữ nhất quán quy ước này rất quan trọng khi viết phép nhân ma trận hoặc code.

### 1.3. Hai giả định Markov và phát xạ

HMM cơ bản thường sử dụng hai giả định:

**Giả định Markov bậc một**:

$$
P(Q_t\mid Q_{1:t-1})=
P(Q_t\mid Q_{t-1}).
$$

Trạng thái kế tiếp chỉ phụ thuộc trạng thái ngay trước đó.

**Giả định quan sát có điều kiện độc lập**:

$$
P(O_t\mid Q_{1:T},O_{1:t-1})=
P(O_t\mid Q_t).
$$

Khi đã biết trạng thái hiện tại, quan sát ở thời điểm đó độc lập với các trạng thái và quan sát khác theo cấu trúc HMM cơ bản.

Đây là các giả định mô hình hóa, không phải quy luật luôn đúng của dữ liệu. Nếu chuỗi có phụ thuộc dài hạn hoặc quan sát phụ thuộc trực tiếp vào nhiều trạng thái trước, HMM bậc một có thể chưa đủ phù hợp.

### 1.4. Mục tiêu của forward algorithm

Cho:

- Một HMM với tham số $\lambda=(\boldsymbol{\pi},A,B)$.
- Một chuỗi quan sát $O_{1:T}$.

Ta cần tính:

$$
P(O_{1:T}\mid\lambda).
$$

Đây là likelihood của chuỗi quan sát theo mô hình. Bài toán không yêu cầu tìm một chuỗi trạng thái ẩn cụ thể; nó cộng xác suất của tất cả chuỗi trạng thái ẩn có thể sinh ra quan sát đó.

## 2. Từ xác suất toàn chuỗi đến quy hoạch động

### 2.1. Xác suất khi biết một chuỗi trạng thái

Với một chuỗi trạng thái cụ thể $Q_{1:T}$, xác suất đồng thời của trạng thái và quan sát theo HMM là:

$$
P(O_{1:T},Q_{1:T}\mid\lambda)
=
\pi_{q_1}b_{q_1}(o_1)
\prod_{t=2}^{T}
a_{q_{t-1},q_t}b_{q_t}(o_t).
$$

Trong biểu thức trên, $q_t$ là chỉ số trạng thái tại thời điểm $t$. Xác suất của đường đi gồm xác suất bắt đầu ở trạng thái đầu tiên, xác suất phát ra quan sát đầu tiên, rồi lần lượt nhân xác suất chuyển và xác suất phát xạ ở mỗi thời điểm sau.

### 2.2. Cộng trên mọi chuỗi trạng thái ẩn

Vì không quan sát được trạng thái, xác suất chuỗi quan sát là tổng trên mọi đường đi trạng thái:

$$
P(O_{1:T}\mid\lambda)=
\sum_{Q_{1:T}}
P(O_{1:T},Q_{1:T}\mid\lambda).
$$

Nếu có $N$ trạng thái và chuỗi dài $T$, có $N^T$ chuỗi trạng thái có thể. Tính trực tiếp bằng cách liệt kê tất cả đường đi trở nên rất tốn kém khi $T$ tăng.

Ví dụ với 5 trạng thái và chuỗi dài 30, số đường đi là $5^{30}$ — quá lớn để liệt kê trực tiếp.

### 2.3. Ý tưởng quy hoạch động

Nhiều đường đi khác nhau có thể kết thúc tại cùng một trạng thái ở cùng thời điểm. Khi tính các bước tiếp theo, ta không cần nhớ toàn bộ lịch sử của từng đường đi; theo giả định Markov, chỉ cần biết trạng thái hiện tại.

Forward algorithm gộp xác suất của tất cả đường đi cùng kết thúc ở trạng thái $s_j$ tại thời điểm $t$ thành một đại lượng duy nhất:

$$
\alpha_t(j)=
P(O_{1:t},Q_t=s_j\mid\lambda).
$$

Đây là xác suất đồng thời của:

- Đã quan sát tiền tố $O_1,\ldots,O_t$.
- Trạng thái tại thời điểm $t$ là $s_j$.

Nó chưa phải xác suất có điều kiện $P(Q_t=s_j\mid O_{1:t})$. Muốn có xác suất trạng thái đã chuẩn hóa theo các quan sát, cần chia cho likelihood của tiền tố:

$$
P(Q_t=s_j\mid O_{1:t},\lambda)
=
\frac{\alpha_t(j)}
{\sum_{k=1}^{N}\alpha_t(k)}.
$$

### 2.4. Tại sao chỉ cần lưu N giá trị ở mỗi thời điểm?

Tại thời điểm $t$, mọi đường đi kết thúc ở trạng thái $s_j$ đã được cộng vào $\alpha_t(j)$. Để tính thời điểm tiếp theo, ta chỉ cần:

- Tổng xác suất đi từ mọi trạng thái trước sang $s_j$.
- Nhân xác suất phát ra quan sát mới tại $s_j$.

Do đó, thay vì lưu $N^T$ đường đi, ta chỉ lưu $N$ giá trị forward cho mỗi thời điểm. Đây là bước chuyển từ phép cộng tổ hợp khổng lồ sang đệ quy có thể tính được.

## 3. Forward algorithm: khởi tạo, đệ quy và kết thúc

Cho chuỗi quan sát $O_{1:T}$ và HMM $\lambda=(\boldsymbol{\pi},A,B)$.

### 3.1. Bước 1 — Khởi tạo

Tại thời điểm đầu tiên, để vừa bắt đầu ở trạng thái $s_j$ vừa phát ra quan sát $o_1$, ta nhân xác suất ban đầu với xác suất phát xạ:

$$
\boxed{
\alpha_1(j)=\pi_j b_j(o_1)
}
\qquad j=1,\ldots,N.
$$

Mỗi trạng thái nhận một xác suất ban đầu riêng. Nếu $\pi_j=0$ hoặc $b_j(o_1)=0$, giá trị forward tương ứng bằng 0.

### 3.2. Bước 2 — Đệ quy

Với thời điểm $t=2,\ldots,T$, xác suất kết thúc ở trạng thái $s_j$ gồm các khả năng:

1. Ở thời điểm trước, chuỗi đã kết thúc ở trạng thái $s_i$.
2. Chuyển từ $s_i$ sang $s_j$ với xác suất $a_{ij}$.
3. Phát ra quan sát hiện tại $o_t$ tại $s_j$ với xác suất $b_j(o_t)$.

Cộng tất cả trạng thái trước:

$$
\boxed{
\alpha_t(j)=
b_j(o_t)
\sum_{i=1}^{N}
\alpha_{t-1}(i)a_{ij}
}
$$

với $j=1,\ldots,N$.

Điểm cần chú ý là chỉ số của ma trận chuyển: ta lấy hàng $i$ (trạng thái trước), cột $j$ (trạng thái hiện tại). Tổng được thực hiện theo mọi trạng thái trước $i$, sau đó nhân emission likelihood của trạng thái đích $j$.

### 3.3. Bước 3 — Kết thúc

Ở thời điểm cuối $T$, trạng thái ẩn có thể là bất kỳ trạng thái nào. Ta cộng tất cả xác suất forward:

$$
\boxed{
P(O_{1:T}\mid\lambda)=
\sum_{j=1}^{N}\alpha_T(j)
}
$$

Đây là likelihood của toàn bộ chuỗi quan sát.

Không nhân thêm một xác suất chuyển trạng thái sau thời điểm $T$, trừ khi mô hình có quy định rõ trạng thái kết thúc hoặc một ký hiệu end-of-sequence riêng.

### 3.4. Pseudocode

~~~text
INPUT:
    pi       phân phối trạng thái ban đầu
    A        ma trận chuyển trạng thái
    B        xác suất phát xạ
    O[1:T]   chuỗi quan sát

INITIALIZE:
    for j = 1..N:
        alpha[1, j] = pi[j] * B[j, O[1]]

RECURSION:
    for t = 2..T:
        for j = 1..N:
            total = 0
            for i = 1..N:
                total += alpha[t-1, i] * A[i, j]
            alpha[t, j] = total * B[j, O[t]]

TERMINATION:
    likelihood = sum(alpha[T, j] for j = 1..N)

RETURN likelihood
~~~

### 3.5. Diễn giải bằng sơ đồ

~~~mermaid
flowchart TD
    A["Khởi tạo: alpha_1(j) = pi_j * b_j(o_1)"] --> B["Đọc quan sát o_t"]
    B --> C["Với mỗi trạng thái đích j"]
    C --> D["Cộng alpha_(t-1)(i) * a_ij trên mọi i"]
    D --> E["Nhân b_j(o_t) để có alpha_t(j)"]
    E --> F{"Đã xử lý hết T quan sát?"}
    F -- "Chưa" --> B
    F -- "Rồi" --> G["Cộng alpha_T(j) trên mọi j"]
    G --> H["P(O_1:T | lambda)"]
~~~

## 4. Ví dụ tính tay với HMM hai trạng thái

Xét ví dụ minh họa thời tiết với hai trạng thái ẩn:

- $R$: Rainy (mưa).
- $S$: Sunny (nắng).

Quan sát:

- $U$: người quan sát mang ô.
- $N$: người quan sát không mang ô.

### 4.1. Tham số mô hình

Phân phối trạng thái ban đầu:

$$
\boldsymbol{\pi}=
\begin{bmatrix}
0.6 & 0.4
\end{bmatrix}.
$$

Ma trận chuyển trạng thái, hàng là trạng thái trước và cột là trạng thái sau:

$$
A=
\begin{bmatrix}
0.7 & 0.3\\
0.4 & 0.6
\end{bmatrix}.
$$

Ma trận phát xạ, hàng là trạng thái ẩn và cột là quan sát:

$$
B=
\begin{array}{c|cc}
 & U & N\\\hline
R & 0.9 & 0.1\\
S & 0.2 & 0.8
\end{array}.
$$

Các hàng của $A$ và $B$ đều có tổng bằng 1; tổng phân phối ban đầu cũng bằng 1.

Ta cần tính xác suất của chuỗi quan sát:

$$
O_{1:3}=(U,U,N).
$$

### 4.2. Khởi tạo tại thời điểm 1

Với quan sát đầu tiên $U$:

$$
\alpha_1(R)=P(R_1)P(U_1\mid R_1)
=0.6\times0.9=0.54.
$$

$$
\alpha_1(S)=P(S_1)P(U_1\mid S_1)
=0.4\times0.2=0.08.
$$

Vector forward đầu tiên:

$$
\boldsymbol{\alpha}_1=
\begin{bmatrix}
0.54 & 0.08
\end{bmatrix}.
$$

### 4.3. Đệ quy tại thời điểm 2

Quan sát thứ hai cũng là $U$.

Để kết thúc ở $R$, có thể đi từ $R$ hoặc $S$:

$$
\begin{aligned}
\alpha_2(R)
&=[\alpha_1(R)a_{RR}+\alpha_1(S)a_{SR}]b_R(U)\\
&=[0.54(0.7)+0.08(0.4)](0.9)\\
&=(0.378+0.032)(0.9)\\
&=0.369.
\end{aligned}
$$

Để kết thúc ở $S$:

$$
\begin{aligned}
\alpha_2(S)
&=[\alpha_1(R)a_{RS}+\alpha_1(S)a_{SS}]b_S(U)\\
&=[0.54(0.3)+0.08(0.6)](0.2)\\
&=(0.162+0.048)(0.2)\\
&=0.042.
\end{aligned}
$$

Vậy:

$$
\boldsymbol{\alpha}_2=
\begin{bmatrix}
0.369 & 0.042
\end{bmatrix}.
$$

### 4.4. Đệ quy tại thời điểm 3

Quan sát thứ ba là $N$.

Trạng thái cuối là $R$:

$$
\begin{aligned}
\alpha_3(R)
&=[0.369(0.7)+0.042(0.4)](0.1)\\
&=(0.2583+0.0168)(0.1)\\
&=0.02751.
\end{aligned}
$$

Trạng thái cuối là $S$:

$$
\begin{aligned}
\alpha_3(S)
&=[0.369(0.3)+0.042(0.6)](0.8)\\
&=(0.1107+0.0252)(0.8)\\
&=0.10872.
\end{aligned}
$$

Do đó:

$$
\boldsymbol{\alpha}_3=
\begin{bmatrix}
0.02751 & 0.10872
\end{bmatrix}.
$$

### 4.5. Kết thúc

Cộng hai trạng thái cuối:

$$
\begin{aligned}
P(U,U,N\mid\lambda)
&=\alpha_3(R)+\alpha_3(S)\\
&=0.02751+0.10872\\
&=\boxed{0.13623}.
\end{aligned}
$$

Vậy xác suất mô hình gán cho chuỗi quan sát U, U, N là 0,13623. Kết quả này đã cộng xác suất của tất cả chuỗi trạng thái ẩn tương thích với các quan sát, không phải xác suất của một đường đi duy nhất.

### 4.6. Bảng tổng hợp

| Thời điểm | Quan sát | $\alpha_t(R)$ | $\alpha_t(S)$ | Tổng tiền tố |
| ---: | --- | ---: | ---: | ---: |
| 1 | U | 0,54000 | 0,08000 | 0,62000 |
| 2 | U | 0,36900 | 0,04200 | 0,41100 |
| 3 | N | 0,02751 | 0,10872 | 0,13623 |

Tổng tiền tố tại mỗi thời điểm là $P(O_{1:t}\mid\lambda)$. Giá trị này giảm khi chuỗi dài thêm vì đó là xác suất đồng thời thỏa thêm một quan sát, nên không được kỳ vọng luôn tăng.

## 5. Cách hiểu các giá trị forward

### 5.1. Forward variable là xác suất đồng thời

Định nghĩa:

$$
\alpha_t(j)=P(O_{1:t},Q_t=s_j\mid\lambda).
$$

Do đó:

$$
\sum_j\alpha_t(j)=P(O_{1:t}\mid\lambda).
$$

Đây là một đẳng thức quan trọng để kiểm tra cài đặt. Tổng các forward value tại thời điểm $t$ phải bằng likelihood của tiền tố quan sát đến thời điểm đó.

### 5.2. Xác suất trạng thái có điều kiện

Nếu cần biết xác suất trạng thái hiện tại sau khi đã quan sát tiền tố, ta chuẩn hóa:

$$
\hat\alpha_t(j)=
\frac{\alpha_t(j)}
{\sum_k\alpha_t(k)}
=P(Q_t=s_j\mid O_{1:t},\lambda).
$$

Các giá trị $\hat\alpha_t(j)$ có tổng bằng 1. Chúng là phân phối trạng thái lọc (*filtered state distribution*) tại thời điểm $t$, chỉ dùng quan sát đến thời điểm hiện tại.

Ví dụ trong bảng trên, sau quan sát thứ ba:

$$
P(Q_3=R\mid U,U,N,\lambda)
=\frac{0.02751}{0.13623}\approx0.2019,
$$

$$
P(Q_3=S\mid U,U,N,\lambda)
=\frac{0.10872}{0.13623}\approx0.7981.
$$

Hai xác suất này trả lời câu hỏi về trạng thái cuối sau khi đã thấy chuỗi, trong khi 0,13623 trả lời câu hỏi về xác suất của toàn bộ chuỗi quan sát theo mô hình.

### 5.3. Likelihood không phải posterior của mô hình

Nếu so sánh hai HMM $\lambda_1$ và $\lambda_2$ trên cùng dữ liệu, có thể so sánh:

$$
P(O_{1:T}\mid\lambda_1)
\quad\text{và}\quad
P(O_{1:T}\mid\lambda_2).
$$

Likelihood lớn hơn cho biết mô hình gán xác suất cao hơn cho chuỗi quan sát đang xét. Nó chưa tự là xác suất mô hình đúng:

$$
P(\lambda\mid O)\ne P(O\mid\lambda).
$$

Muốn suy ra posterior của mô hình cần thêm prior và chuẩn hóa trên không gian các mô hình theo định lý Bayes.

### 5.4. Nhiều chuỗi độc lập

Nếu có các chuỗi độc lập $O^{(1)},\ldots,O^{(K)}$ được sinh từ cùng một HMM, likelihood tổng hợp là:

$$
P(O^{(1)},\ldots,O^{(K)}\mid\lambda)
=\prod_{k=1}^{K}P(O^{(k)}\mid\lambda).
$$

Trong thực hành, thường cộng log-likelihood để tránh tích nhiều số nhỏ:

$$
\log P(O^{(1:K)}\mid\lambda)
=\sum_{k=1}^{K}\log P(O^{(k)}\mid\lambda).
$$

Không nối các chuỗi độc lập thành một chuỗi duy nhất nếu giữa chúng không có chuyển trạng thái; mỗi chuỗi cần được khởi tạo theo phân phối ban đầu của mô hình.

## 6. Scaling và log-sum-exp để tránh underflow

### 6.1. Vì sao xác suất có thể trở nên rất nhỏ?

Forward algorithm liên tục nhân các xác suất chuyển và phát xạ. Mỗi xác suất thường nhỏ hơn hoặc bằng 1, nên likelihood có thể giảm rất nhanh khi chuỗi dài.

Máy tính dùng số thực có độ chính xác hữu hạn. Khi một số dương quá nhỏ, nó có thể bị làm tròn thành 0 (*underflow*). Nếu điều này xảy ra, các bước tiếp theo có thể trả về 0 dù likelihood thật vẫn dương.

Ví dụ, tích của nhiều số khoảng 0,01 có thể nhanh chóng vượt giới hạn biểu diễn số thực thông thường. Vì vậy, các HMM xử lý chuỗi dài thường dùng scaling hoặc tính toán trong miền log.

### 6.2. Scaling theo tổng forward

Ở mỗi thời điểm, ta có thể chuẩn hóa vector forward chưa chuẩn hóa để tổng bằng 1.

Định nghĩa:

$$
\tilde\alpha_1(j)=\pi_jb_j(o_1),
$$

$$
c_1=\sum_j\tilde\alpha_1(j),
\qquad
\hat\alpha_1(j)=\frac{\tilde\alpha_1(j)}{c_1}.
$$

Ở bước sau, từ vector đã chuẩn hóa:

$$
\tilde\alpha_t(j)=
b_j(o_t)\sum_i\hat\alpha_{t-1}(i)a_{ij},
$$

$$
c_t=\sum_j\tilde\alpha_t(j),
\qquad
\hat\alpha_t(j)=\frac{\tilde\alpha_t(j)}{c_t}.
$$

Với quy ước $c_t$ là tổng của vector chưa chuẩn hóa, likelihood của chuỗi là tích các hệ số:

$$
P(O_{1:T}\mid\lambda)=\prod_{t=1}^{T}c_t.
$$

Do đó:

$$
\boxed{
\log P(O_{1:T}\mid\lambda)=
\sum_{t=1}^{T}\log c_t
}
$$

Vector $\hat\alpha_t$ là phân phối trạng thái lọc tại thời điểm $t$. Ta giữ nó ở thang số dễ biểu diễn, còn log-likelihood được tích lũy bằng tổng log của các hệ số scaling.

### 6.3. Kiểm tra scaling trên ví dụ

Với ví dụ hai trạng thái, hệ số scaling được tính lần lượt từ vector chưa chuẩn hóa ở mỗi bước:

$$
c_1=0.54+0.08=0.62.
$$

Sau khi chuẩn hóa bước 1, ta có:

$$
\hat{\boldsymbol\alpha}_1
=\left[\frac{0.54}{0.62},\frac{0.08}{0.62}\right]
\approx[0.87097,0.12903].
$$

Vector chưa chuẩn hóa ở bước 2:

$$
\tilde{\boldsymbol\alpha}_2
=\left[\frac{0.369}{0.62},\frac{0.042}{0.62}\right]
\approx[0.59516,0.06774].
$$

Do đó:

$$
c_2\approx0.59516+0.06774=0.66290,
$$

$$
\hat{\boldsymbol\alpha}_2
=\left[\frac{0.369}{0.411},\frac{0.042}{0.411}\right]
\approx[0.89781,0.10219].
$$

Ở bước 3, tổng vector chưa chuẩn hóa là:

$$
c_3=\frac{0.13623}{0.411}\approx0.33146.
$$

Vì vậy:

$$
c_1c_2c_3
=0.62\times0.66290\times0.33146
=0.13623.
$$

Kết quả khớp với likelihood tính bằng forward trực tiếp. Điểm quan trọng là $c_2$ và $c_3$ được tính từ vector đã chuẩn hóa ở bước trước; không thể lấy ba tổng forward thô $0.62$, $0.411$ và $0.13623$ nhân với nhau.

### 6.4. Log-sum-exp

Đặt:

$$
\ell_t(j)=\log\alpha_t(j).
$$

Khởi tạo:

$$
\ell_1(j)=\log\pi_j+\log b_j(o_1).
$$

Đệ quy:

$$
\ell_t(j)=
\log b_j(o_t)
+\log\left(
\sum_i
\exp(\ell_{t-1}(i)+\log a_{ij})
\right).
$$

Để tính tổng log ổn định, dùng phép biến đổi log-sum-exp:

$$
\operatorname{LSE}(z_1,\ldots,z_N)
=m+\log\sum_i\exp(z_i-m),
$$

trong đó $m=\max_i z_i$.

Việc trừ giá trị lớn nhất trước khi lấy exponential giúp tránh overflow và giảm underflow. Kết thúc:

$$
\log P(O_{1:T}\mid\lambda)
=\operatorname{LSE}(\ell_T(1),\ldots,\ell_T(N)).
$$

Nếu một xác suất bằng 0, log của nó được xem là $-\infty$. Cách này giữ đúng quy tắc: một đường đi có xác suất bằng 0 không đóng góp vào tổng.

### 6.5. Scaling và log-domain nên chọn cách nào?

| Cách tính | Ưu điểm | Lưu ý |
| --- | --- | --- |
| Forward trực tiếp | Dễ hiểu và dễ tính tay với chuỗi ngắn. | Có thể underflow khi chuỗi dài. |
| Scaling | Vector forward được chuẩn hóa, thuận tiện lấy phân phối trạng thái lọc. | Phải định nghĩa rõ hệ số scale và dấu khi cộng log. |
| Log-sum-exp | Ổn định số học, phù hợp likelihood rất nhỏ. | Cần thao tác trong miền log và dùng hàm LSE ổn định. |

Với bài toán học máy thực tế, không nên chỉ dựa vào forward trực tiếp nếu chuỗi có thể dài. Chọn một cách ổn định và kiểm thử nó với ví dụ ngắn có thể tính tay.

## 7. HMM với quan sát liên tục và dữ liệu thiếu

### 7.1. Emission probability và emission density

Với HMM rời rạc, $b_j(o_t)$ là xác suất một ký hiệu cụ thể được phát ra.

Với quan sát liên tục, ta thường có mật độ xác suất:

$$
b_j(o_t)=p(o_t\mid Q_t=s_j).
$$

Ví dụ, mỗi trạng thái có thể phát xạ phân phối Gaussian:

$$
p(o_t\mid Q_t=s_j)=
\mathcal N(o_t\mid\mu_j,\sigma_j^2).
$$

Trong trường hợp liên tục, giá trị mật độ tại một điểm không nhất thiết nằm trong [0,1]; mật độ có thể lớn hơn 1 nếu phân phối tập trung trên khoảng rất hẹp. Công thức forward vẫn giữ nguyên, nhưng emission term là density chứ không phải xác suất khối tại một ký hiệu.

Với Gaussian đa biến, emission likelihood phụ thuộc vector quan sát, trung bình và covariance của trạng thái. Cần xử lý covariance suy biến và tính log-density ổn định trong triển khai.

### 7.2. Quan sát thiếu

Nếu tại thời điểm $t$ ta thật sự không quan sát được tín hiệu, không nên tự động thay missing bằng một ký hiệu có xác suất phát xạ cụ thể như số 0.

Nếu việc thiếu quan sát không cung cấp thêm thông tin về trạng thái, có thể bỏ emission term tại thời điểm đó, tương đương đặt:

$$
b_j(o_t^{missing})=1
\qquad\text{cho mọi }j.
$$

Khi đó:

$$
\alpha_t(j)=\sum_i\alpha_{t-1}(i)a_{ij}.
$$

Đây là phép lan truyền trạng thái qua một bước không có quan sát. Tuy nhiên, nếu cơ chế missing phụ thuộc vào trạng thái (ví dụ sensor thường mất tín hiệu khi thiết bị lỗi), bản thân việc thiếu dữ liệu có thể là tín hiệu; khi đó cần mô hình hóa xác suất missing thay vì bỏ qua.

### 7.3. Quan sát chưa từng xuất hiện

Với HMM rời rạc, một ký hiệu ngoài vocabulary có thể khiến tất cả emission probability bằng 0, làm likelihood bằng 0. Cần xử lý vocabulary nhất quán:

- Chuẩn hóa mapping item/symbol giữa train và inference.
- Có chiến lược unknown symbol.
- Dùng smoothing khi ước lượng emission probabilities nếu phù hợp.
- Không âm thầm ánh xạ ký hiệu mới thành một ký hiệu phổ biến.

Nếu mô hình thực sự gán xác suất 0 cho quan sát mới, likelihood 0 là kết quả đúng theo mô hình đã định nghĩa; cần cập nhật hoặc xây dựng mô hình có hỗ trợ ký hiệu chưa thấy.

## 8. Cài đặt forward algorithm bằng Python

Ví dụ dưới đây cài đặt forward algorithm trong miền log cho HMM rời rạc. Ta dùng:

- pi: vector kích thước $(N,)$.
- A: ma trận chuyển $(N,N)$, $A[i,j]$ là xác suất từ trạng thái $i$ sang $j$.
- B: ma trận phát xạ $(N,M)$, $B[j,k]$ là xác suất trạng thái $j$ phát ra ký hiệu $k$.
- observations: dãy chỉ số ký hiệu, mỗi giá trị thuộc $0,\ldots,M-1$.

### 8.1. Cài đặt log-domain

~~~python
import numpy as np
from scipy.special import logsumexp


def forward_log(observations, pi, transition, emission):
    """Return log P(observations | HMM) for a discrete-emission HMM."""
    observations = np.asarray(observations, dtype=int)
    pi = np.asarray(pi, dtype=float)
    transition = np.asarray(transition, dtype=float)
    emission = np.asarray(emission, dtype=float)

    if observations.ndim != 1 or observations.size == 0:
        raise ValueError("observations must be a non-empty 1D sequence")

    if pi.ndim != 1 or pi.size == 0:
        raise ValueError("pi must be a non-empty 1D vector")

    n_states = pi.size
    if transition.shape != (n_states, n_states):
        raise ValueError("transition must have shape (N, N)")
    if (
        emission.ndim != 2
        or emission.shape[0] != n_states
        or emission.shape[1] == 0
    ):
        raise ValueError("emission must have shape (N, M)")

    if (
        np.any(pi < 0)
        or np.any(transition < 0)
        or np.any(emission < 0)
    ):
        raise ValueError("probabilities cannot be negative")
    if (
        not np.all(np.isfinite(pi))
        or not np.all(np.isfinite(transition))
        or not np.all(np.isfinite(emission))
    ):
        raise ValueError("probabilities must be finite")

    if not np.isclose(pi.sum(), 1.0):
        raise ValueError("initial probabilities must sum to 1")
    if not np.allclose(transition.sum(axis=1), 1.0):
        raise ValueError("each transition row must sum to 1")
    if not np.allclose(emission.sum(axis=1), 1.0):
        raise ValueError("each discrete emission row must sum to 1")

    n_symbols = emission.shape[1]
    if np.any(observations < 0) or np.any(observations >= n_symbols):
        raise ValueError("observation symbol index is out of range")

    # log(0) = -inf, representing an impossible event.
    with np.errstate(divide="ignore"):
        log_pi = np.log(pi)
        log_transition = np.log(transition)
        log_emission = np.log(emission)

    # Initialization: log alpha_1(j).
    log_alpha = log_pi + log_emission[:, observations[0]]

    # Recursion: sum over previous states using log-sum-exp.
    for symbol in observations[1:]:
        log_alpha = (
            log_emission[:, symbol]
            + logsumexp(
                log_alpha[:, np.newaxis] + log_transition,
                axis=0,
            )
        )

    # Termination: sum over all possible final states.
    return float(logsumexp(log_alpha))


pi = np.array([0.6, 0.4])
transition = np.array([
    [0.7, 0.3],
    [0.4, 0.6],
])

# State order: Rainy, Sunny. Symbol order: Umbrella, NoUmbrella.
emission = np.array([
    [0.9, 0.1],
    [0.2, 0.8],
])

# U, U, N -> 0, 0, 1
observations = np.array([0, 0, 1])

log_likelihood = forward_log(
    observations,
    pi,
    transition,
    emission,
)

print("Log likelihood:", log_likelihood)
print("Likelihood:", np.exp(log_likelihood))
~~~

Với bộ tham số ví dụ, likelihood trong miền xác suất phải xấp xỉ 0,13623. Khi chuỗi dài, log_likelihood vẫn có thể biểu diễn một giá trị rất âm mà không phải tạo ra tích xác suất cực nhỏ trong miền thông thường.

### 8.2. Vì sao phép cộng có trục axis=0?

Trong biểu thức:

~~~python
log_alpha[:, np.newaxis] + log_transition
~~~

ma trận kết quả có hàng $i$ là trạng thái trước và cột $j$ là trạng thái đích. Khi gọi:

~~~python
logsumexp(..., axis=0)
~~~

ta cộng theo mọi trạng thái trước $i$ cho từng trạng thái đích $j$. Sau đó cộng log emission của ký hiệu quan sát tại trạng thái đích.

Đây là cách viết vector hóa của:

$$
\ell_t(j)=\log b_j(o_t)
+\operatorname{LSE}_i
\left(\ell_{t-1}(i)+\log a_{ij}\right).
$$

### 8.3. Kiểm tra điều kiện xác suất

Trước khi chạy forward, cần kiểm tra:

- $\pi_i\ge0$ và $\sum_i\pi_i=1$.
- $a_{ij}\ge0$ và mỗi hàng của $A$ có tổng bằng 1.
- Với HMM rời rạc, $b_j(v_m)\ge0$ và mỗi hàng của $B$ có tổng bằng 1.
- Chỉ số quan sát thuộc vocabulary đã định nghĩa.
- Thứ tự trạng thái và thứ tự ký hiệu nhất quán giữa dữ liệu và ma trận.

Nếu mô hình có xác suất chuyển bằng 0, log-transition tương ứng là $-\infty$; đây là điều hợp lệ và biểu thị chuyển trạng thái không thể xảy ra. Nếu log-likelihood cuối cùng là $-\infty$, mọi đường đi tương thích với chuỗi quan sát đều có xác suất bằng 0 theo mô hình.

### 8.4. Cài đặt trực tiếp cho chuỗi ngắn

Để học và đối chiếu với phép tính tay, có thể dùng miền xác suất:

Đoạn code dưới đây dùng lại các biến pi, transition, emission và observations đã khai báo trong ví dụ ở mục 8.1.

~~~python
import numpy as np


def forward_probability(observations, pi, transition, emission):
    observations = np.asarray(observations, dtype=int)
    alpha = pi * emission[:, observations[0]]

    for symbol in observations[1:]:
        alpha = (alpha @ transition) * emission[:, symbol]

    return float(alpha.sum())


likelihood = forward_probability(
    observations,
    pi,
    transition,
    emission,
)
print(likelihood)  # approximately 0.13623
~~~

Đoạn code ngắn dễ đọc nhưng không có kiểm tra đầu vào và không xử lý underflow. Chỉ nên dùng để minh họa hoặc kiểm tra chuỗi ngắn; với dữ liệu thực tế nên dùng log-domain hoặc scaling.

## 9. Độ phức tạp và tối ưu tính toán

### 9.1. Độ phức tạp thời gian

Ở mỗi thời điểm $t$, với mỗi trạng thái đích $j$, thuật toán cộng qua $N$ trạng thái trước $i$. Có $N$ trạng thái đích và $T-1$ bước đệ quy:

$$
Time=O(TN^2).
$$

So với liệt kê $N^T$ chuỗi trạng thái, đây là cải thiện rất lớn. Forward algorithm tận dụng cấu trúc Markov để tái sử dụng kết quả của tiền tố.

### 9.2. Độ phức tạp bộ nhớ

Nếu chỉ cần likelihood cuối cùng, mỗi bước chỉ cần vector forward trước và vector mới:

$$
Memory=O(N).
$$

Nếu cần lưu toàn bộ $\alpha_t(j)$ cho mọi thời điểm để tính posterior hoặc phân tích sau đó, bộ nhớ là:

$$
Memory=O(TN).
$$

### 9.3. Ma trận chuyển thưa

Nếu một trạng thái chỉ có thể chuyển đến một số ít trạng thái, không cần tính các phần tử $a_{ij}=0$. Gọi $E$ là số cạnh chuyển hợp lệ trong đồ thị trạng thái, độ phức tạp có thể giảm còn:

$$
O(TE).
$$

Điều này hữu ích với HMM có cấu trúc chuyển trạng thái hạn chế, chẳng hạn một số mô hình chuỗi sinh học hoặc quy trình có thứ tự.

### 9.4. Dạng vector hóa

Nếu dùng vector hàng $\boldsymbol\alpha_{t-1}$ và quy ước $A[i,j]=P(Q_t=j\mid Q_{t-1}=i)$, phép đệ quy có thể viết:

$$
\boldsymbol\alpha_t=
(\boldsymbol\alpha_{t-1}A)
\odot\boldsymbol b(o_t),
$$

trong đó $\odot$ là phép nhân từng phần tử và $\boldsymbol b(o_t)$ là vector emission likelihood theo trạng thái ở thời điểm $t$.

Biểu thức này tương ứng với code:

~~~python
alpha = (alpha @ transition) * emission[:, symbol]
~~~

Lỗi thường gặp là dùng ma trận chuyển theo quy ước cột-trạng thái-trước nhưng lại nhân như quy ước hàng-trạng-thái-trước. Hãy xác định rõ chiều của ma trận trước khi vector hóa.

## 10. Phân biệt Forward, Viterbi và Backward

Ba thuật toán có liên quan nhưng trả lời các câu hỏi khác nhau.

### 10.1. Forward: tổng xác suất của mọi đường đi

Forward dùng phép cộng:

$$
\alpha_t(j)=
b_j(o_t)\sum_i\alpha_{t-1}(i)a_{ij}.
$$

Mục tiêu:

$$
P(O_{1:T}\mid\lambda).
$$

Nó trả lời mô hình gán likelihood bao nhiêu cho chuỗi quan sát.

### 10.2. Viterbi: đường đi trạng thái tốt nhất

Viterbi thay phép tổng bằng phép lấy cực đại:

$$
\delta_t(j)=
b_j(o_t)\max_i
\left[\delta_{t-1}(i)a_{ij}\right].
$$

Thuật toán lưu con trỏ trạng thái trước (*backpointer*) để truy vết đường đi có xác suất đồng thời lớn nhất:

$$
Q_{1:T}^{*}=
\arg\max_{Q_{1:T}}
P(O_{1:T},Q_{1:T}\mid\lambda).
$$

Viterbi không cộng tất cả đường đi. Xác suất của đường đi tốt nhất thường nhỏ hơn hoặc bằng likelihood tổng của chuỗi:

$$
\max_{Q_{1:T}}P(O_{1:T},Q_{1:T}\mid\lambda)
\le P(O_{1:T}\mid\lambda).
$$

### 10.3. Backward: xác suất của phần quan sát tương lai

Backward variable được định nghĩa:

$$
\beta_t(i)=P(O_{t+1:T}\mid Q_t=s_i,\lambda).
$$

Khởi tạo:

$$
\beta_T(i)=1.
$$

Đệ quy ngược:

$$
\beta_t(i)=
\sum_j a_{ij}b_j(o_{t+1})\beta_{t+1}(j).
$$

Backward kết hợp với forward để tính posterior trạng thái dựa trên toàn bộ chuỗi:

$$
\gamma_t(i)=
P(Q_t=s_i\mid O_{1:T},\lambda)
=\frac{\alpha_t(i)\beta_t(i)}
{P(O_{1:T}\mid\lambda)}.
$$

Đây là xác suất trạng thái đã được làm mượt (*smoothed state probability*), vì nó sử dụng cả quan sát trước và sau thời điểm $t$.

### 10.4. Bảng so sánh

| Thuật toán | Phép kết hợp | Câu hỏi |
| --- | --- | --- |
| Forward | Sum | Xác suất của toàn bộ chuỗi quan sát là bao nhiêu? |
| Viterbi | Max | Đường đi trạng thái ẩn nào có xác suất cao nhất? |
| Backward | Sum từ cuối về đầu | Xác suất của phần quan sát tương lai khi biết trạng thái hiện tại là bao nhiêu? |

Không thay forward bằng Viterbi khi mục tiêu là likelihood. Nếu chỉ lấy đường đi tốt nhất, ta bỏ qua xác suất của mọi đường đi còn lại.

### 10.5. Forward trong học tham số HMM

Forward algorithm tính likelihood cho một bộ tham số đã biết. Để ước lượng tham số HMM từ dữ liệu chưa có nhãn trạng thái, thuật toán Baum–Welch (một trường hợp của EM) thường kết hợp forward và backward để tính kỳ vọng số lần ở trạng thái hoặc chuyển giữa trạng thái, rồi cập nhật $\pi$, $A$ và tham số emission.

Forward một mình không cung cấp đầy đủ expected transition counts cần cho bước cập nhật EM. Nó là một phần của quy trình suy luận và học tham số.

## 11. Ứng dụng và cách dùng likelihood

### 11.1. Chấm điểm chuỗi

Với một HMM đã huấn luyện, log-likelihood có thể dùng để đánh giá mức độ phù hợp của một chuỗi mới với mô hình:

$$
score(O)=\log P(O\mid\lambda).
$$

Nếu chuỗi có log-likelihood rất thấp so với dữ liệu tham chiếu, nó có thể là ứng viên cần xem xét. Tuy nhiên, likelihood thấp có thể do chuỗi dài, dữ liệu ngoài phân phối, lỗi đo lường hoặc mô hình không phù hợp; không tự động đồng nghĩa với bất thường.

### 11.2. So sánh các HMM

Khi so sánh các mô hình trên cùng chuỗi quan sát, likelihood hoặc log-likelihood là một tiêu chí phù hợp. Nếu các chuỗi có độ dài khác nhau, log-likelihood tổng thường giảm theo số quan sát; có thể báo thêm log-likelihood trung bình trên mỗi thời điểm:

$$
AverageLogLikelihood=
\frac{1}{T}\log P(O_{1:T}\mid\lambda).
$$

Đây là chỉ số mô tả theo độ dài, không thay thế việc xem độ phức tạp mô hình, dữ liệu kiểm tra độc lập và mục tiêu ứng dụng. Với các mô hình có số tham số khác nhau, có thể cân nhắc tiêu chí thông tin như AIC/BIC khi các giả định áp dụng phù hợp.

### 11.3. Chấm điểm nhiều chuỗi

Nếu có nhiều chuỗi độc lập, tính log-likelihood riêng cho từng chuỗi rồi cộng hoặc lấy trung bình theo đơn vị phân tích. Điều này giúp nhận ra một vài chuỗi có điểm rất thấp bị che khuất bởi trung bình tổng.

Nếu mục tiêu là cảnh báo theo từng chuỗi, giữ log-likelihood từng chuỗi cùng độ dài, nguồn và bối cảnh. Có thể cần chuẩn hóa hoặc xây baseline theo độ dài nếu các chuỗi có kích thước rất khác nhau.

### 11.4. Forward không tự phát hiện nguyên nhân

Một chuỗi có likelihood thấp chỉ là chuỗi ít phù hợp với mô hình hiện tại. Để xác định nguyên nhân, cần kiểm tra:

- Trạng thái ẩn nào có posterior cao hoặc thấp.
- Thời điểm nào đóng góp bất thường vào likelihood.
- Emission probability của quan sát nào rất nhỏ.
- Có thay đổi sensor, schema hoặc chế độ vận hành không.
- Mô hình có được huấn luyện trên đúng nhóm và giai đoạn không.

Likelihood là tín hiệu định lượng, không phải giải thích nhân quả.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| Dùng max thay cho sum trong forward | Chỉ giữ một đường đi, biến bài toán thành Viterbi. | Forward phải cộng đóng góp của mọi trạng thái trước. |
| Quên nhân emission ở thời điểm hiện tại | Bỏ qua xác suất phát ra quan sát đang xét. | Sau khi cộng transition, nhân $b_j(o_t)$. |
| Đảo chỉ số ma trận chuyển | Tính xác suất từ trạng thái đích về trạng thái trước. | Ghi rõ $a_{ij}$ là từ $i$ sang $j$ và kiểm tra hàng/cột. |
| Dùng $\alpha_t(j)$ như posterior trạng thái | Forward variable là xác suất đồng thời, chưa chuẩn hóa. | Chia cho $\sum_j\alpha_t(j)$ để có filtered probability. |
| Kết thúc bằng một trạng thái duy nhất | Bỏ các đường đi kết thúc ở trạng thái khác. | Cộng forward values trên mọi trạng thái cuối. |
| Nhân thêm transition sau thời điểm cuối | Thay đổi định nghĩa chuỗi và likelihood. | Chỉ thêm end-state transition nếu mô hình quy định rõ. |
| Nhân xác suất trực tiếp trên chuỗi rất dài | Có thể gây underflow và trả về 0 giả. | Dùng scaling hoặc log-sum-exp. |
| Dùng tổng forward thô làm hệ số scaling ở mọi bước | Các bước sau cần vector đã chuẩn hóa từ bước trước. | Tính $c_t$ từ vector chưa chuẩn hóa được tạo bởi $\hat\alpha_{t-1}$. |
| Lấy log của xác suất 0 mà không xử lý | Có thể tạo cảnh báo số học hoặc giá trị không hợp lệ. | Biểu diễn $\log 0=-\infty$ và dùng log-sum-exp. |
| Coi emission density phải nhỏ hơn 1 | Mật độ liên tục có thể lớn hơn 1. | Phân biệt probability mass và probability density. |
| Thay missing bằng ký hiệu 0 | Có thể tạo emission evidence giả. | Mô hình hóa missing hoặc bỏ emission nếu missing không mang thông tin. |
| Chuẩn hóa sai hàng của ma trận | Tham số không còn là phân phối xác suất hợp lệ. | Kiểm tra pi, từng hàng A và emission rời rạc. |
| Dùng forward để tìm đường đi tốt nhất | Likelihood tổng không phải đường đi có xác suất lớn nhất. | Dùng Viterbi nếu mục tiêu là giải mã chuỗi trạng thái. |
| Dùng forward một mình để tính posterior dùng cả tương lai | Forward chỉ dùng tiền tố quan sát. | Kết hợp backward để tính smoothed posterior. |
| So sánh log-likelihood tổng của chuỗi khác độ dài | Chuỗi dài thường có tổng log-likelihood âm hơn. | Báo độ dài và cân nhắc log-likelihood trung bình mỗi bước. |
| Nối các chuỗi độc lập thành một chuỗi liên tục | Tạo chuyển trạng thái giả giữa cuối chuỗi này và đầu chuỗi khác. | Khởi tạo lại mỗi chuỗi theo phân phối ban đầu. |

## 13. Bài tập tự luyện

### Bài 1 — Thành phần HMM

Một HMM có ba trạng thái ẩn: Idle, Busy và Failure; hai loại quan sát: LowLoad và HighLoad.

a. Cho biết kích thước của vector $\pi$, ma trận $A$ và ma trận emission $B$.

b. Nêu ý nghĩa của $a_{23}$ nếu thứ tự trạng thái là Idle, Busy, Failure.

c. Những tổng nào phải bằng 1 để các tham số là phân phối hợp lệ?

### Bài 2 — Khởi tạo

Một HMM có:

$$
\pi=[0.7,0.3].
$$

Với quan sát đầu tiên $A$:

$$
b_1(A)=0.8,\qquad b_2(A)=0.2.
$$

a. Tính $\alpha_1(1)$ và $\alpha_1(2)$.

b. Tính likelihood của tiền tố chỉ gồm một quan sát.

c. Tính phân phối trạng thái lọc sau quan sát đầu tiên.

### Bài 3 — Một bước đệ quy

Cho:

$$
\boldsymbol\alpha_{t-1}=[0.6,0.4],
\quad
A=
\begin{bmatrix}
0.7&0.3\\
0.2&0.8
\end{bmatrix}.
$$

Quan sát hiện tại có emission:

$$
\boldsymbol b(o_t)=[0.5,0.1].
$$

a. Tính tổng xác suất chuyển vào trạng thái 1 và trạng thái 2 trước emission.

b. Tính $\alpha_t(1)$ và $\alpha_t(2)$.

c. Tính tổng forward tại thời điểm $t$.

### Bài 4 — Tính likelihood chuỗi

Sử dụng HMM Rainy/Sunny trong bài:

$$
\pi=[0.6,0.4],\quad
A=
\begin{bmatrix}
0.7&0.3\\
0.4&0.6
\end{bmatrix},
$$

$$
B=
\begin{bmatrix}
0.9&0.1\\
0.2&0.8
\end{bmatrix}.
$$

Với chuỗi quan sát U, U, N:

a. Tính vector forward ở thời điểm 1.

b. Tính vector forward ở thời điểm 2.

c. Tính vector forward ở thời điểm 3.

d. Tính likelihood của chuỗi.

### Bài 5 — Scaling

Một thuật toán scaling dùng $c_t$ là tổng của vector forward chưa chuẩn hóa ở bước $t$, với vector trước đó đã được chuẩn hóa.

a. Vì sao phải chuẩn hóa vector trước khi chuyển sang bước tiếp theo?

b. Viết công thức likelihood theo các hệ số $c_t$.

c. Vì sao không thể nhân các tổng forward thô ở mọi thời điểm?

### Bài 6 — Forward hay Viterbi?

Một bài toán cần:

- (i) Tính xác suất một chuỗi quan sát.
- (ii) Tìm chuỗi trạng thái ẩn có xác suất đồng thời lớn nhất.
- (iii) Tính xác suất trạng thái tại thời điểm $t$ khi đã biết toàn bộ chuỗi quan sát.

Hãy chọn Forward, Viterbi hoặc kết hợp Forward–Backward cho từng mục tiêu và giải thích.

### Bài 7 — Underflow

Một chuỗi có 2.000 quan sát; mỗi bước có emission likelihood nhỏ hơn 0,05.

a. Vì sao phép nhân trực tiếp có thể trả về 0?

b. Viết công thức log-sum-exp.

c. Nếu dùng scaling, log-likelihood được tích lũy như thế nào theo quy ước $c_t$ trong bài?

### Bài 8 — Quan sát thiếu

Một cảm biến mất dữ liệu ở thời điểm $t$.

a. Nếu missing không phụ thuộc trạng thái ẩn, có thể xử lý emission ở thời điểm đó thế nào?

b. Nếu sensor thường mất tín hiệu khi thiết bị ở trạng thái Failure, tại sao bỏ qua missing có thể làm mất thông tin?

c. Nêu một cách mở rộng mô hình.

### Gợi ý tự đối chiếu

1. (a) $\pi$ có kích thước 3; $A$ là 3×3; $B$ là 3×2. (b) $a_{23}$ là xác suất chuyển từ Busy sang Failure. (c) Tổng pi bằng 1, từng hàng A bằng 1, từng hàng B bằng 1.
2. (a) $\alpha_1(1)=0.7(0.8)=0.56$; $\alpha_1(2)=0.3(0.2)=0.06$. (b) Likelihood = 0.62. (c) $[0.56/0.62,0.06/0.62]\approx[0.9032,0.0968]$.
3. (a) Vào trạng thái 1: $0.6(0.7)+0.4(0.2)=0.50$; vào trạng thái 2: $0.6(0.3)+0.4(0.8)=0.50$. (b) $\alpha_t(1)=0.50(0.5)=0.25$; $\alpha_t(2)=0.50(0.1)=0.05$. (c) Tổng = 0.30.
4. (a) $[0.54,0.08]$. (b) $[0.369,0.042]$. (c) $[0.02751,0.10872]$. (d) Likelihood = 0.13623.
5. (a) Để giữ giá trị số ổn định và tránh underflow. (b) $P(O_{1:T}\mid\lambda)=\prod_t c_t$, nên log-likelihood là $\sum_t\log c_t$. (c) Tổng thô ở bước sau đã chứa likelihood tiền tố trước đó; các hệ số scaling phải được tính từ vector chuẩn hóa.
6. (i) Forward. (ii) Viterbi. (iii) Forward–Backward để tính smoothed posterior; nếu chỉ dùng dữ liệu đến $t$, dùng filtered probability từ forward.
7. (a) Tích nhiều số nhỏ có thể vượt phạm vi biểu diễn số thực. (b) $\operatorname{LSE}(z)=m+\log\sum_i\exp(z_i-m)$ với $m=\max_i z_i$. (c) $\log P(O\mid\lambda)=\sum_t\log c_t$.
8. (a) Đặt emission likelihood bằng 1 cho mọi trạng thái tại thời điểm thiếu và chỉ thực hiện chuyển trạng thái. (b) Missing khi đó phụ thuộc trạng thái và là một tín hiệu về Failure. (c) Mô hình hóa thêm biến chỉ báo missing hoặc xác suất quan sát/mất tín hiệu theo trạng thái.

## 14. Checklist kiểm tra forward algorithm

- [ ] Đã xác định rõ thứ tự trạng thái và ký hiệu quan sát?
- [ ] Phân phối ban đầu có tổng bằng 1 và không âm?
- [ ] Mỗi hàng ma trận chuyển có tổng bằng 1?
- [ ] Với HMM rời rạc, mỗi hàng emission có tổng bằng 1?
- [ ] Đã thống nhất quy ước $a_{ij}$ là chuyển từ $i$ sang $j$?
- [ ] Khởi tạo bằng $\pi_jb_j(o_1)$?
- [ ] Mỗi bước đệ quy cộng qua mọi trạng thái trước rồi nhân emission hiện tại?
- [ ] Kết thúc bằng tổng trên mọi trạng thái cuối?
- [ ] Đã phân biệt $\alpha_t(j)$ với posterior trạng thái đã chuẩn hóa?
- [ ] Đã kiểm tra bằng ví dụ tính tay hoặc trường hợp chuỗi ngắn?
- [ ] Đã dùng scaling hoặc log-sum-exp cho chuỗi dài?
- [ ] Nếu có xác suất 0, đã xử lý $-\infty$ trong miền log?
- [ ] Đã phân biệt emission probability và emission density?
- [ ] Missing và unknown symbols có chính sách rõ ràng?
- [ ] Đã chọn Forward, Viterbi hay Forward–Backward đúng với câu hỏi?
- [ ] Các chuỗi độc lập được khởi tạo riêng?
- [ ] Khi so sánh chuỗi, đã xét độ dài và log-likelihood trung bình?

## 15. Tổng kết

Forward algorithm tính likelihood của một chuỗi quan sát trong HMM bằng cách cộng xác suất của mọi chuỗi trạng thái ẩn. Thay vì liệt kê $N^T$ đường đi, thuật toán lưu $\alpha_t(j)$ — xác suất đồng thời của tiền tố quan sát và trạng thái hiện tại — rồi tính tiếp bằng ba bước: khởi tạo, đệ quy và kết thúc.

Với quy ước $a_{ij}$ là xác suất chuyển từ trạng thái $i$ sang $j$, công thức cốt lõi là:

$$
\alpha_1(j)=\pi_jb_j(o_1),
\qquad
\alpha_t(j)=b_j(o_t)\sum_i\alpha_{t-1}(i)a_{ij},
$$

$$
P(O_{1:T}\mid\lambda)=\sum_j\alpha_T(j).
$$

Thuật toán có độ phức tạp $O(TN^2)$ với ma trận chuyển dày. Với chuỗi dài, scaling hoặc log-sum-exp giúp tránh underflow. Forward variable là xác suất đồng thời; muốn có filtered state probability cần chuẩn hóa, còn posterior trạng thái dựa trên toàn chuỗi cần kết hợp backward.

Forward cộng xác suất của mọi đường đi để tính likelihood; Viterbi lấy đường đi có xác suất lớn nhất. Hai thuật toán phục vụ hai mục tiêu khác nhau. Trong thực hành, cần kiểm tra quy ước ma trận, phân phối tham số, cách xử lý missing/unknown và đối chiếu code với một ví dụ có thể tính tay.

**Forward algorithm biến phép cộng trên vô số đường đi trạng thái thành một phép đệ quy hiệu quả, giúp đánh giá mức độ phù hợp của chuỗi quan sát với mô hình Markov ẩn.**
