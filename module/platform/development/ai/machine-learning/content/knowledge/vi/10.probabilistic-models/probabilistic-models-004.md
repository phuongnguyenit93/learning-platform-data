# Suy luận chính xác bằng liệt kê và variable elimination

## Mục tiêu học tập

Trong chương **Mô hình xác suất** của module **AI_MACHINE_LEARNING**, sau khi xây dựng một mô hình mô tả sự phụ thuộc giữa các biến ngẫu nhiên, chúng ta cần trả lời các câu hỏi như: «Khi quan sát được một sự kiện, xác suất của giả thuyết quan tâm thay đổi bao nhiêu?».

Bài học này tập trung vào hai cách **suy luận chính xác** (*exact inference*) trong mạng Bayes (*Bayesian network*) rời rạc: **liệt kê** (*enumeration*) và **khử biến** (*variable elimination*, viết tắt là VE). Đây là công cụ suy luận, bổ trợ cho việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; xây dựng đặc trưng, huấn luyện, so sánh mô hình và phân tích sai số. Đặc biệt, cần tách bạch **tính chính xác của phép tính trên mô hình** với **mức độ phản ánh đúng thực tế của mô hình đã học**.

Học xong bài này, bạn có thể:

1. Viết phân phối xác suất chung từ cấu trúc của mạng Bayes và các bảng xác suất có điều kiện (CPT).
2. Biểu diễn truy vấn $P(Q\mid E=e)$ dưới dạng tổng theo biến ẩn và chuẩn hóa.
3. Tính tay một ví dụ bằng **liệt kê các phép gán đầy đủ**, kiểm tra tổng xác suất và kết quả hậu nghiệm.
4. Thực hiện ba phép toán cơ bản với **factor**: hạn chế theo bằng chứng, nhân factor và cộng khử một biến.
5. Truy vết **variable elimination**, hiểu vì sao kết quả bằng liệt kê nhưng tránh tính lại nhiều tích trùng lặp.
6. Giải thích tác động của **thứ tự khử**, số chiều factor trung gian và *treewidth* đến chi phí thời gian/bộ nhớ.
7. Cài đặt ví dụ Python nhỏ, nhận diện bằng chứng xác suất bằng không, các lỗi chuẩn hóa và giới hạn khi áp dụng dữ liệu thật.

## 1. Câu hỏi suy luận khác câu hỏi học mô hình

Hãy phân biệt ba công việc:

| Công việc | Câu hỏi | Kết quả |
| --- | --- | --- |
| **Mô hình hóa** | Những biến nào phụ thuộc vào nhau và cần bảng xác suất nào? | Cấu trúc mạng Bayes và các phân phối điều kiện. |
| **Học tham số/cấu trúc** | Từ dữ liệu, ước lượng các xác suất hoặc quan hệ ấy ra sao? | CPT hoặc cấu trúc đã ước lượng, kèm giả định. |
| **Suy luận xác suất** | Với mô hình **đã xác định**, khi có bằng chứng $E=e$ thì $P(Q\mid E=e)$ là bao nhiêu? | Phân phối hậu nghiệm trên biến truy vấn. |

Ví dụ, mô hình có thể mô tả **mưa**, **hệ thống tưới** và **cỏ ướt**. Câu hỏi «nếu nhìn thấy cỏ ướt, xác suất có mưa là bao nhiêu?» là một truy vấn suy luận.

**Chính xác** ở đây nghĩa là thuật toán tính đúng phân phối hậu nghiệm **theo các factor/CPT được cung cấp**, ngoại trừ giới hạn số học máy tính. Nó **không** bảo đảm CPT đã được ước lượng đúng, các biến quan trọng không bị bỏ sót hoặc quan hệ giả định phản ánh cơ chế thực tế.

## 2. Nền tảng: mạng Bayes và phép phân tích xác suất chung

### 2.1. Mạng Bayes là gì?

Một mạng Bayes là **đồ thị có hướng không chu trình** (*directed acyclic graph*, DAG) cùng với một phân phối xác suất có điều kiện cho mỗi biến, với điều kiện trên các biến cha của nó.

Ký hiệu:

- $X_1,\ldots,X_n$: các biến ngẫu nhiên.
- $\operatorname{Pa}(X_i)$: tập biến cha của $X_i$ trong DAG.
- $P(X_i\mid\operatorname{Pa}(X_i))$: bảng xác suất điều kiện của $X_i$.

Khi mô hình tuân theo phân tích của mạng Bayes, phân phối chung là:

\[
P(X_1,\ldots,X_n)
=\prod_{i=1}^{n}P(X_i\mid\operatorname{Pa}(X_i)).
\]

Công thức này thay thế việc phải lưu một bảng xác suất chung đầy đủ bằng **tích các phân phối cục bộ**. Hiệu quả tiết kiệm phụ thuộc cấu trúc: nếu mỗi biến có rất nhiều cha, CPT vẫn có thể lớn.

### 2.2. Ví dụ chạy xuyên suốt: mưa, tưới và cỏ ướt

Định nghĩa ba biến nhị phân:

- $R=1$: có mưa; $R=0$: không mưa (*Rain*).
- $S=1$: hệ thống tưới bật; $S=0$: không bật (*Sprinkler*).
- $W=1$: cỏ ướt; $W=0$: cỏ khô (*Wet grass*).

Giả sử mô hình có cấu trúc:

```mermaid
flowchart TB
    R["R: Có mưa"] --> S["S: Bật tưới"]
    R --> W["W: Cỏ ướt"]
    S --> W
```

Các mũi tên thể hiện **cấu trúc phụ thuộc có điều kiện của mô hình**. Không tự suy ra rằng mũi tên đã được chứng minh là quan hệ nhân quả chỉ từ dữ liệu quan sát.

Phân phối chung phân tích thành:

\[
P(R,S,W)=P(R)\,P(S\mid R)\,P(W\mid R,S).
\]

Ta **giả định** các tham số sau để học cách suy luận; đây không phải số liệu thời tiết thu thập thực tế.

**CPT của $R$:**

| $R$ | $P(R)$ |
| --- | ---: |
| 0 (không mưa) | 0,80 |
| 1 (có mưa) | 0,20 |

**CPT của $S$ phụ thuộc $R$:**

| $R$ | $P(S=0\mid R)$ | $P(S=1\mid R)$ |
| --- | ---: | ---: |
| 0 | 0,50 | 0,50 |
| 1 | 0,90 | 0,10 |

**CPT của $W$ phụ thuộc $R,S$:**

| $R$ | $S$ | $P(W=0\mid R,S)$ | $P(W=1\mid R,S)$ |
| --- | --- | ---: | ---: |
| 0 | 0 | 0,99 | 0,01 |
| 0 | 1 | 0,10 | 0,90 |
| 1 | 0 | 0,20 | 0,80 |
| 1 | 1 | 0,01 | 0,99 |

Mỗi hàng của mỗi CPT phải **không âm và cộng lại thành 1**. Với bảng $W$, ví dụ $P(W=0\mid R=1,S=1)+P(W=1\mid R=1,S=1)=0{,}01+0{,}99=1$.

### 2.3. Xác suất chung của một phép gán đầy đủ

Ví dụ, với $R=1$, $S=0$, $W=1$:

\[
\begin{aligned}
P(R=1,S=0,W=1)
&=P(R=1)P(S=0\mid R=1)P(W=1\mid R=1,S=0)\\
&=0{,}20\times0{,}90\times0{,}80\\
&=\boxed{0{,}144}.
\end{aligned}
\]

Không thể nhân tùy tiện các xác suất biên $P(R)P(S)P(W)$, vì mô hình **không giả định ba biến độc lập**. Phải nhân đúng các phân phối theo cấu trúc đã xác định.

## 3. Truy vấn xác suất có điều kiện

### 3.1. Query, evidence và hidden variables

Một truy vấn điển hình:

\[
P(Q\mid E=e),
\]

trong đó:

- **Query $Q$:** biến hoặc tập biến cần tìm phân phối, ví dụ $R$.
- **Evidence $E=e$:** các biến đã được quan sát cùng giá trị, ví dụ $W=1$.
- **Hidden variables $H$:** những biến còn lại, không thuộc query và không có trong evidence; ví dụ $S$.

Đối với biến rời rạc, hậu nghiệm được viết:

\[
P(Q=q\mid E=e)
=\frac{P(Q=q,E=e)}{P(E=e)}
=\alpha\sum_{\mathbf h}
P(Q=q,E=e,H=\mathbf h),
\]

với:

\[
\alpha=
\frac{1}{\sum_{q'}\sum_{\mathbf h}P(Q=q',E=e,H=\mathbf h)}
=\frac{1}{P(E=e)}.
\]

Ký hiệu $\sum_{\mathbf h}$ là tổng trên **mọi tổ hợp giá trị hợp lệ** của các biến ẩn. Khi query có nhiều biến, phải giữ tất cả tổ hợp của các biến query đến bước cuối rồi chuẩn hóa.

Để xác suất điều kiện được định nghĩa theo cách thông thường, cần:

\[
P(E=e)>0.
\]

Nếu bằng chứng có xác suất bằng **0** trong mô hình, không được chia cho 0 và báo một posterior như thể đã xác định. Hệ thống phải báo «bằng chứng không khả thi theo mô hình» hoặc xử lý riêng theo yêu cầu nghiệp vụ.

### 3.2. Vì sao phải chuẩn hóa?

Giả sử ta tính được hai trọng số chưa chuẩn hóa:

\[
\widetilde p(Q=0)=0{,}36,\qquad
\widetilde p(Q=1)=0{,}14.
\]

Chúng chưa là một phân phối vì tổng bằng $0{,}50$. Phải chia cả hai cho tổng:

\[
P(Q=0\mid e)=0{,}36/0{,}50=0{,}72,
\qquad
P(Q=1\mid e)=0{,}14/0{,}50=0{,}28.
\]

Ở ví dụ mưa bên dưới, các trọng số sẽ có giá trị cụ thể khác. **Chuẩn hóa là một bước của suy luận**, không phải phép «làm tròn cho đẹp» hay tùy chọn có thể bỏ qua.

## 4. Suy luận chính xác bằng liệt kê (enumeration)

### 4.1. Ý tưởng

Liệt kê tính tổng xác suất của mọi cách gán cho các biến chưa quan sát. Với truy vấn:

\[
P(R\mid W=1),
\]

biến ẩn duy nhất là $S$. Vì $S$ là nhị phân:

\[
P(R=r,W=1)
=\sum_{s\in\{0,1\}}P(R=r,S=s,W=1).
\]

Nhờ phân tích mạng Bayes:

\[
P(R=r,W=1)
=P(R=r)\sum_{s\in\{0,1\}}
P(S=s\mid R=r)P(W=1\mid R=r,S=s).
\]

Khi tính cho $r=0$ và $r=1$, ta sẽ chuẩn hóa để thu được hậu nghiệm.

### 4.2. Tính tay toàn bộ các trường hợp

Để dễ kiểm tra, liệt kê **bốn tổ hợp $(R,S)$** với điều kiện $W=1$:

| $R$ | $S$ | $P(R)$ | $P(S\mid R)$ | $P(W=1\mid R,S)$ | Tích $P(R,S,W=1)$ |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | 0 | 0,80 | 0,50 | 0,01 | **0,0040** |
| 0 | 1 | 0,80 | 0,50 | 0,90 | **0,3600** |
| 1 | 0 | 0,20 | 0,90 | 0,80 | **0,1440** |
| 1 | 1 | 0,20 | 0,10 | 0,99 | **0,0198** |

Cộng hai hàng ứng với $R=0$:

\[
\widetilde p(R=0)=0{,}0040+0{,}3600=\boxed{0{,}3640}.
\]

Cộng hai hàng ứng với $R=1$:

\[
\widetilde p(R=1)=0{,}1440+0{,}0198=\boxed{0{,}1638}.
\]

Xác suất quan sát được cỏ ướt là:

\[
P(W=1)=0{,}3640+0{,}1638=\boxed{0{,}5278}.
\]

Hậu nghiệm:

\[
\begin{aligned}
P(R=1\mid W=1)
&=\frac{0{,}1638}{0{,}5278}
\approx\boxed{0{,}3103},\\
P(R=0\mid W=1)
&=\frac{0{,}3640}{0{,}5278}
\approx\boxed{0{,}6897}.
\end{aligned}
\]

**Diễn giải:** Trước khi nhìn cỏ, xác suất có mưa theo mô hình là $20\%$. Khi đã thấy cỏ ướt, xác suất có mưa tăng lên khoảng **31,03%**, nhưng vẫn không cao vì hệ thống tưới cũng có thể làm cỏ ướt.

Giá trị $31{,}03\%$ không phải dự báo «xác suất thời tiết thật»; nó chỉ đúng **đối với cấu trúc và các CPT giả định ở phần 2**.

### 4.3. Một truy vấn có thêm bằng chứng

Nếu còn quan sát $S=1$ (hệ thống tưới đang bật), ta muốn tính:

\[
P(R=1\mid W=1,S=1).
\]

Không còn biến ẩn phải cộng. Trọng số cho hai trường hợp:

\[
P(R=1,S=1,W=1)=0{,}0198,
\]

\[
P(R=0,S=1,W=1)=0{,}3600.
\]

Do đó:

\[
P(R=1\mid S=1,W=1)
=\frac{0{,}0198}{0{,}0198+0{,}3600}
\approx\boxed{0{,}0521}.
\]

Trong mô hình này, quan sát thêm hệ thống tưới đang bật làm xác suất có mưa thấp hơn so với chỉ quan sát cỏ ướt. Khi giải thích cần xét **toàn bộ mô hình**, bao gồm cả $P(S\mid R)$; không mặc định mọi mạng có dạng đồ thị tương tự đều cho mức thay đổi y hệt.

### 4.4. Thuật toán enumeration tổng quát

Nếu các biến của mạng Bayes được sắp theo **thứ tự tô-pô** (cha xuất hiện trước con), có thể dùng thủ tục đệ quy:

```text
ENUMERATE_ALL(variables, assignment):
    if variables is empty:
        return 1

    Y = first(variables)
    rest = remaining(variables)

    if Y already has a value y in assignment:
        return P(Y=y | Parents(Y) in assignment)
               * ENUMERATE_ALL(rest, assignment)

    total = 0
    for each y in Domain(Y):
        extended = assignment plus {Y=y}
        total += P(Y=y | Parents(Y) in extended)
                 * ENUMERATE_ALL(rest, extended)
    return total


QUERY_ENUMERATION(Q, evidence):
    for each q in Domain(Q):
        weights[q] = ENUMERATE_ALL(
            topological_variables,
            evidence plus {Q=q}
        )
    return NORMALIZE(weights)
```

**Điểm mấu chốt:**

- Evidence được **giữ cố định**, không cộng trên những giá trị trái với quan sát.
- Query được gán thử từng giá trị $q$, không cộng bỏ query.
- Các biến chưa biết được cộng qua **toàn bộ miền**.
- Thứ tự tô-pô bảo đảm khi cần CPT $P(Y\mid\operatorname{Pa}(Y))$, giá trị các biến cha đã có trong lời gán.

### 4.5. Giới hạn của liệt kê

Nếu có $h$ biến ẩn nhị phân, riêng số tổ hợp gán cho chúng đã là $2^h$. Với $d_i$ giá trị cho biến ẩn $H_i$, số tổ hợp là:

\[
\prod_{H_i\in H}|D_i|.
\]

Liệt kê cơ bản còn lặp lại các phép nhân **giống hệt nhau** cho nhiều phép gán. Số phép tính tăng nhanh khi có nhiều biến, ngay cả khi mô hình chứa nhiều cấu trúc độc lập có điều kiện có thể được khai thác. Vì vậy, enumeration thường dùng làm cách **giải thích, kiểm chứng và baseline trên mạng nhỏ**, thay vì phương án duy nhất cho mọi mạng lớn.

## 5. Factor: đơn vị tính toán của variable elimination

### 5.1. Factor khác bảng xác suất điều kiện ở điểm nào?

Một **factor** $\phi(X_1,\ldots,X_k)$ là một hàm từ các phép gán trên tập biến của nó đến **giá trị số không âm**:

\[
\phi:\operatorname{Dom}(X_1)\times\cdots
\times\operatorname{Dom}(X_k)\longrightarrow\mathbb{R}_{\ge0}.
\]

Tập biến xuất hiện trong factor được gọi là **scope** hoặc phạm vi biến.

CPT là một loại factor đặc biệt có cấu trúc chuẩn hóa theo biến con. **Factor trung gian sau phép nhân hoặc phép cộng khử không nhất thiết là một CPT**, và không nhất thiết tự cộng thành 1.

Với mạng mưa:

\[
\phi_R(R)=P(R),\quad
\phi_S(R,S)=P(S\mid R),\quad
\phi_W(R,S,W)=P(W\mid R,S).
\]

Ta có:

\[
P(R,S,W)=\phi_R(R)\phi_S(R,S)\phi_W(R,S,W).
\]

### 5.2. Phép toán 1: cố định bằng chứng (restriction)

Quan sát $W=1$ nghĩa là chỉ giữ các hàng phù hợp với bằng chứng trong factor chứa $W$:

\[
\phi'_W(R,S)=\phi_W(R,S,W=1).
\]

Bảng $\phi'_W$:

| $R$ | $S$ | $\phi'_W(R,S)$ |
| --- | --- | ---: |
| 0 | 0 | 0,01 |
| 0 | 1 | 0,90 |
| 1 | 0 | 0,80 |
| 1 | 1 | 0,99 |

Không cần tạo các tổ hợp có $W=0$ vì chúng **không phù hợp với evidence**. Với evidence trên nhiều biến, áp dụng restriction cho tất cả factor chứa những biến đó. Sau restriction, factor có thể có scope rỗng (một hằng số); phải **giữ hằng số này khi tính tổng và chuẩn hóa**, không tự vứt bỏ nếu nó ảnh hưởng đến xác suất bằng chứng.

### 5.3. Phép toán 2: nhân factor (pointwise product)

Hai factor có thể có các scope khác nhau. Phép nhân lấy **hợp các biến** rồi nhân giá trị tương ứng của các hàng có cùng phần biến chung.

Với:

\[
\phi_A(X,Y),\quad \phi_B(Y,Z),
\]

tích là factor:

\[
\psi(X,Y,Z)=\phi_A(X,Y)\phi_B(Y,Z).
\]

Trong ví dụ, nhân $\phi_S(R,S)$ với $\phi'_W(R,S)$ được:

\[
\psi(R,S)=\phi_S(R,S)\phi'_W(R,S).
\]

| $R$ | $S$ | $\phi_S(R,S)$ | $\phi'_W(R,S)$ | $\psi(R,S)$ |
| --- | --- | ---: | ---: | ---: |
| 0 | 0 | 0,50 | 0,01 | 0,005 |
| 0 | 1 | 0,50 | 0,90 | 0,450 |
| 1 | 0 | 0,90 | 0,80 | 0,720 |
| 1 | 1 | 0,10 | 0,99 | 0,099 |

Hai factor ban đầu đều có scope $(R,S)$ trong ví dụ cụ thể, nên tích cũng chỉ chứa $(R,S)$; với scope khác nhau, số biến trong tích có thể tăng.

### 5.4. Phép toán 3: cộng khử một biến (sum-out)

Nếu muốn loại bỏ $S$, cộng giá trị factor trên mọi $s\in D_S$:

\[
\tau(R)=\sum_{s\in\{0,1\}}\psi(R,s).
\]

Kết quả:

| $R$ | $\tau(R)$ |
| --- | ---: |
| 0 | $0{,}005+0{,}450=\boxed{0{,}455}$ |
| 1 | $0{,}720+0{,}099=\boxed{0{,}819}$ |

Sau sum-out, scope của factor giảm từ $(R,S)$ còn $(R)$.

**Quan trọng:** Khi khử biến $S$, phải nhân **mọi factor hiện còn chứa $S$** trước khi cộng $S$. Nếu chỉ lấy một factor rồi cộng bỏ $S$, ta có thể bỏ sót sự phụ thuộc của nó ở những factor khác và tính sai phân phối.

## 6. Variable elimination: tính tổng một cách có cấu trúc

### 6.1. Ý tưởng tổng quát

Trong biểu thức cần tính:

\[
\widetilde p(Q,e)
=\sum_{\mathbf h}
\prod_i\phi_i(\text{scope}_i),
\]

phép nhân và tổng với những biến khác nhau cho phép **đổi thứ tự tính toán** một cách hợp lệ đối với tổng hữu hạn. Thay vì tính lại tích đầy đủ cho mọi phép gán của biến ẩn, ta **khử dần từng biến**, giữ lại một factor trung gian đại diện cho tổng những phần đã tính.

Quy tắc khử một biến $Z$:

1. Lấy **tất cả** factor hiện còn chứa $Z$, ký hiệu tập này là $\mathcal{F}_Z$.
2. Nhân chúng thành một factor $\psi$.
3. Tạo factor mới $\tau=\sum_Z\psi$.
4. Xóa các factor trong $\mathcal{F}_Z$, thay bằng $\tau$.
5. Tiếp tục với biến ẩn kế tiếp.

Sau khi khử hết biến ẩn, nhân các factor còn lại và **chuẩn hóa trên các giá trị query**.

### 6.2. Truy vết trọn vẹn ví dụ $P(R\mid W=1)$

Từ mạng Bayes có ba factor:

\[
\phi_R(R),\quad
\phi_S(R,S),\quad
\phi_W(R,S,W).
\]

**Bước 1 — Restriction theo evidence.** Vì $W=1$:

\[
\phi'_W(R,S)=\phi_W(R,S,1).
\]

**Bước 2 — Xác định biến ẩn.** Query là $R$, evidence là $W=1$, nên biến ẩn cần khử chỉ có $S$.

**Bước 3 — Nhân factor chứa $S$.**

\[
\psi(R,S)=\phi_S(R,S)\phi'_W(R,S).
\]

Các giá trị $\psi$ đã được tính ở phần 5.3.

**Bước 4 — Khử $S$.**

\[
\tau(R)=\sum_S\psi(R,S),
\qquad
\tau(0)=0{,}455,\quad\tau(1)=0{,}819.
\]

**Bước 5 — Nhân với factor còn lại.**

\[
u(R)=\phi_R(R)\tau(R).
\]

Ta được:

\[
u(0)=0{,}80\times0{,}455=0{,}3640,
\]

\[
u(1)=0{,}20\times0{,}819=0{,}1638.
\]

**Bước 6 — Chuẩn hóa.**

\[
Z=\sum_R u(R)=0{,}5278,
\]

\[
P(R=1\mid W=1)
=\frac{u(1)}{Z}
=\frac{0{,}1638}{0{,}5278}
\approx\boxed{0{,}3103}.
\]

Kết quả **trùng với enumeration** ở phần 4. Đây là điều bắt buộc về mặt toán học nếu cả hai thực hiện đúng trên cùng mô hình và bằng chứng.

### 6.3. Sơ đồ suy luận

```mermaid
flowchart TD
    A["CPT: phi_R(R), phi_S(R,S), phi_W(R,S,W)"] --> B["Quan sát W = 1: restrict phi_W"]
    B --> C["Query R, hidden S"]
    C --> D["Nhân các factor có S thành psi(R,S)"]
    D --> E["Sum-out S: tau(R) = tổng_S psi(R,S)"]
    E --> F["Nhân với phi_R(R): u(R)"]
    F --> G["Chuẩn hóa u(R) trên R"]
    G --> H["P(R=1 | W=1) xấp xỉ 0,3103"]
```

### 6.4. Giả mã VE tổng quát

```text
VARIABLE_ELIMINATION(factors, query, evidence, elimination_order):
    F <- restrict all factors to the observed evidence

    H <- all variables - query variables - evidence variables
    require elimination_order contains exactly the hidden variables H

    for Z in elimination_order:
        involved <- all factors in F containing Z
        remaining <- all factors in F not containing Z

        if involved is not empty:
            merged <- multiply all involved factors
            remaining.add(sum_out(merged, Z))

        F <- remaining

    u <- multiply all factors still in F

    if sum of u over all query assignments is 0:
        report "evidence has zero probability under the model"

    return normalize u over the query variables
```

Nếu query có **nhiều biến**, phải giữ tất cả biến ấy đến cuối. Nếu query là một biến đã được quan sát, cần xác định chính sách xử lý (thường là phân phối suy biến tại giá trị evidence) thay vì vô tình khử biến query. Với biến liên tục, các phép tổng rời rạc được thay bằng tích phân; trường hợp đó đòi các lớp factor và phép tính khác, không áp dụng trực tiếp bảng rời rạc bên dưới.

## 7. Vì sao thứ tự khử biến quyết định hiệu năng?

### 7.1. Kết quả không đổi, kích thước factor có thể thay đổi

Trong tính toán lý tưởng chính xác, đổi thứ tự khử các biến **ẩn** không thay đổi xác suất cuối cùng. Nhưng kích thước các factor trung gian **có thể khác rất nhiều**.

Xét mạng Bayes dạng chuỗi:

\[
A\longrightarrow B\longrightarrow C\longrightarrow D\longrightarrow E,
\]

có các factor:

\[
\phi_A(A),\ \phi_B(A,B),\ \phi_C(B,C),\
\phi_D(C,D),\ \phi_E(D,E).
\]

Ta muốn tính $P(E)$ và không có evidence. Vì thế các biến cần khử là $A,B,C,D$.

**Thứ tự tự nhiên $(A,B,C,D)$:**

- Khử $A$ bằng $\phi_A(A)\phi_B(A,B)$ tạo factor một biến $B$.
- Khử $B$ bằng factor mới trên $B$ và $\phi_C(B,C)$ tạo factor một biến $C$.
- Tương tự cho $C$ và $D$, cuối cùng còn factor trên $E$.

Các tích trung gian chỉ cần scope tối đa **hai biến** trong ví dụ này.

**Thứ tự $(C,B,A,D)$:**

- Khử $C$ cần nhân $\phi_C(B,C)$ và $\phi_D(C,D)$, tạo factor trên **$(B,C,D)$** rồi cộng $C$ ra factor $(B,D)$.
- Khử $B$ cần nhân $\phi_B(A,B)$ và factor $(B,D)$, tạo factor trên **$(A,B,D)$**.
- Số biến phải đồng thời xuất hiện trong các phép nhân lớn hơn so với thứ tự tự nhiên.

Với biến nhị phân, factor có scope 2 biến cần tối đa $2^2=4$ ô, còn scope 3 biến cần $2^3=8$ ô. Khoảng cách này tăng nhanh khi số biến hoặc kích thước miền tăng.

**Không được khử $E$**, vì $E$ là biến query. Nếu có evidence, các biến evidence nên được thay giá trị trước khi xác định thứ tự khử.

### 7.2. Độ phức tạp và induced width

Giả sử các biến có nhiều nhất $d$ giá trị và trong một thứ tự khử, factor lớn nhất cần xử lý chứa $w+1$ biến. Chi phí thời gian và bộ nhớ của VE dạng bảng dày đặc có thành phần tăng theo:

\[
O(d^{w+1})
\]

cho các factor lớn nhất, nhân thêm lượng công việc/phép khử phù hợp với số biến và số factor. Đại lượng $w$ liên quan tới **induced width** của thứ tự khử. Giá trị nhỏ nhất có thể đạt được khi chọn thứ tự tốt liên quan tới **treewidth** của đồ thị factor/moralized graph.

Điều quan trọng:

- VE không còn phải liệt kê mọi tổ hợp của **toàn bộ** biến ẩn nếu cấu trúc phân rã tốt.
- VE vẫn có thể tốn thời gian và bộ nhớ theo hàm mũ khi treewidth lớn hoặc CPT có scope rộng.
- Chọn thứ tự khử tối ưu cho mạng tổng quát là bài toán khó; thường dùng heuristic.

### 7.3. Những quy tắc chọn thứ tự khử

| Cách chọn | Ý tưởng | Giới hạn |
| --- | --- | --- |
| **Theo thứ tự có sẵn** | Dễ cài đặt, phù hợp minh họa | Có thể tạo factor trung gian lớn. |
| **Min-degree** | Chọn biến có số hàng xóm hiện tại ít nhất trên đồ thị tương tác | Không trực tiếp tính kích thước miền của các biến. |
| **Min-fill** | Chọn biến mà việc loại bỏ cần thêm ít cạnh liên kết nhất giữa các hàng xóm | Thường hữu ích, nhưng không bảo đảm tối ưu. |
| **Weighted min-fill** | Ước lượng thêm chi phí theo kích thước miền | Phức tạp hơn, phù hợp khi miền không đều. |
| **Dựa trên cấu trúc bài toán** | Khử từ những nhánh lá hoặc phần tách biệt trước | Cần hiểu graph và các query thường gặp. |

Với evidence thay đổi, phạm vi factor có thể nhỏ đi sau restriction, nên thứ tự tốt cũng có thể thay đổi. Không nên công bố «VE luôn nhanh hơn mọi cách enumeration» trong mọi mạng và mọi truy vấn: lợi ích thực tế tùy cấu trúc, thứ tự khử, số lần truy vấn và cài đặt.

## 8. Minh họa Python: factor và variable elimination

Đoạn chương trình sau chỉ dùng **thư viện chuẩn Python**, triển khai factor cho các biến **nhị phân**. Mục đích là để nhìn rõ ba phép toán và so với kết quả tính tay, không phải bộ suy luận tối ưu cho mạng lớn.

### 8.1. Cài đặt factor rời rạc

```python
from dataclasses import dataclass
from functools import reduce
from itertools import product


VALUES = (0, 1)


@dataclass
class Factor:
    # scope: thu tu cac bien trong khoa cua bang values
    scope: tuple
    values: dict


def assignments(scope):
    return product(VALUES, repeat=len(scope))


def restrict_factor(factor, evidence):
    """Giu cac hang phu hop evidence; bo bien da quan sat."""
    scope = factor.scope
    indices = {name: i for i, name in enumerate(scope)}
    remaining = tuple(v for v in scope if v not in evidence)

    result = {}
    for row, weight in factor.values.items():
        if all(
            row[indices[name]] == value
            for name, value in evidence.items()
            if name in indices
        ):
            new_row = tuple(row[indices[v]] for v in remaining)
            result[new_row] = weight

    return Factor(remaining, result)


def multiply_factors(left, right):
    """Nhan hai factor tren hop cac bien trong scope."""
    scope = left.scope + tuple(
        var for var in right.scope if var not in left.scope
    )
    left_idx = tuple(scope.index(v) for v in left.scope)
    right_idx = tuple(scope.index(v) for v in right.scope)

    result = {}
    for row in assignments(scope):
        left_key = tuple(row[i] for i in left_idx)
        right_key = tuple(row[i] for i in right_idx)
        result[row] = (
            left.values[left_key] * right.values[right_key]
        )

    return Factor(scope, result)


def sum_out(factor, variable):
    """Cong tren hai gia tri 0/1 cua bien can loai."""
    if variable not in factor.scope:
        return factor

    index = factor.scope.index(variable)
    scope = tuple(v for v in factor.scope if v != variable)
    result = {}

    for row in assignments(scope):
        row0 = row[:index] + (0,) + row[index:]
        row1 = row[:index] + (1,) + row[index:]
        result[row] = (
            factor.values[row0] + factor.values[row1]
        )

    return Factor(scope, result)


def variable_elimination(factors, query, evidence, order):
    if query in evidence:
        raise ValueError("This example expects an unobserved query")

    variables = {
        name for factor in factors for name in factor.scope
    }
    hidden = variables - {query} - set(evidence)

    if len(order) != len(hidden) or set(order) != hidden:
        raise ValueError("Elimination order must cover hidden vars")

    working = [restrict_factor(f, evidence) for f in factors]

    for variable in order:
        involved = [f for f in working if variable in f.scope]
        remaining = [f for f in working if variable not in f.scope]

        if involved:
            merged = reduce(multiply_factors, involved)
            remaining.append(sum_out(merged, variable))

        working = remaining

    joint = reduce(multiply_factors, working)
    if set(joint.scope) != {query}:
        raise ValueError("Expected one remaining query variable")

    # Tim vi tri query: ban than factor khong bat buoc
    # giu cung thu tu bien voi input ban dau.
    index = joint.scope.index(query)
    weights = {}
    for value in VALUES:
        weights[value] = sum(
            weight for row, weight in joint.values.items()
            if row[index] == value
        )

    z = sum(weights.values())
    if z <= 0:
        raise ValueError("Zero-probability evidence")

    return {k: v / z for k, v in weights.items()}, z


# P(R=1) = 0.2
f_r = Factor(("R",), {
    (0,): 0.8,
    (1,): 0.2,
})

# P(S=1 | R=0) = 0.5; P(S=1 | R=1) = 0.1
p_s1 = {0: 0.5, 1: 0.1}
f_s = Factor(("R", "S"), {
    (r, s): p_s1[r] if s == 1 else 1 - p_s1[r]
    for r in VALUES
    for s in VALUES
})

# P(W=1 | R,S)
p_w1 = {
    (0, 0): 0.01,
    (0, 1): 0.90,
    (1, 0): 0.80,
    (1, 1): 0.99,
}
f_w = Factor(("R", "S", "W"), {
    (r, s, w): p_w1[(r, s)] if w == 1 else 1 - p_w1[(r, s)]
    for r in VALUES
    for s in VALUES
    for w in VALUES
})

factors = [f_r, f_s, f_w]

# Query R, evidence W=1, bien an S.
posterior, probability_evidence = variable_elimination(
    factors, query="R", evidence={"W": 1}, order=["S"]
)
print("P(W=1):", round(probability_evidence, 4))
print("P(R=1 | W=1):", round(posterior[1], 4))

# Them evidence S=1; khong con bien an.
posterior2, probability_evidence2 = variable_elimination(
    factors,
    query="R",
    evidence={"W": 1, "S": 1},
    order=[],
)
print("P(S=1,W=1):", round(probability_evidence2, 4))
print("P(R=1 | W=1,S=1):", round(posterior2[1], 4))
```

Kết quả kỳ vọng từ số liệu đã tính tay:

```text
P(W=1): 0.5278
P(R=1 | W=1): 0.3103
P(S=1,W=1): 0.3798
P(R=1 | W=1,S=1): 0.0521
```

### 8.2. Cách kiểm tra chương trình

1. **Tính đúng mỗi CPT:** Với mỗi tổ hợp giá trị của các biến cha, tổng trên giá trị biến con bằng 1.
2. **Kiểm tra bảng factor:** Mỗi khóa của `values` có số phần tử bằng độ dài `scope`, và thứ tự của khóa khớp thứ tự biến trong scope.
3. **Kiểm tra bằng chứng:** Restriction không giữ hàng nào trái với evidence, kể cả khi evidence xuất hiện trong nhiều factor.
4. **Kiểm tra nhân:** Khi các factor dùng chung một biến, nhân chỉ giữa các hàng **cùng giá trị** của biến ấy.
5. **Kiểm tra sum-out:** Tổng ở mọi giá trị của biến bị loại phải giữ nguyên các biến còn lại.
6. **Kiểm tra posterior:** Tổng trên query bằng 1 trong sai số làm tròn, với mọi xác suất không âm.
7. **So với enumeration:** Trên mạng nhỏ, tính tay hoặc liệt kê độc lập để có kết quả tham chiếu.

**Giới hạn của mã:** Đây là chương trình minh họa cho miền nhị phân có CPT hợp lệ và đầy đủ. Nó không tự kiểm tra cấu trúc DAG, không tối ưu thứ tự khử, không hỗ trợ biến liên tục hoặc nhiều biến query, không có bộ xử lý CPT thiếu hàng và không giải quyết vấn đề số học khi tích nhiều xác suất rất nhỏ. Không dùng nó như một thư viện suy luận sản xuất mà chưa bổ sung kiểm thử và kiểm soát đầu vào.

## 9. So sánh enumeration và variable elimination

| Tiêu chí | Enumeration | Variable elimination |
| --- | --- | --- |
| **Nguyên lý** | Cộng trực tiếp xác suất của các phép gán biến ẩn. | Nhóm các phép nhân và phép cộng theo biến, tái sử dụng factor trung gian. |
| **Kết quả lý tưởng** | Chính xác theo mô hình. | Chính xác theo cùng mô hình. |
| **Điểm mạnh** | Rõ ràng, dễ dùng làm baseline kiểm tra. | Khai thác cấu trúc factor và độc lập có điều kiện. |
| **Chi phí cơ bản** | Thường tăng theo tích kích thước miền của biến ẩn. | Phụ thuộc mạnh vào scope factor trung gian và thứ tự khử. |
| **Bộ nhớ** | Có thể duyệt từng phép gán mà không lưu factor lớn. | Có thể phải lưu factor trung gian rất lớn. |
| **Thứ tự khử** | Không có vai trò tương tự VE trong phiên bản liệt kê đơn giản. | Là quyết định quan trọng về hiệu năng. |
| **Khi hữu ích** | Mạng nhỏ, dạy học, kiểm chứng kết quả. | Mạng rời rạc có cấu trúc thuận lợi, nhiều phép tính dùng chung. |
| **Giới hạn chung** | Mô hình phải hợp lệ; bài toán có thể quá lớn. | Mô hình phải hợp lệ; treewidth cao có thể gây bùng nổ tính toán. |

Một nhận định cần nhớ: **VE không phải phương pháp gần đúng**. Nếu thực hiện đầy đủ các phép sum-product và không cắt bớt trạng thái, VE cho kết quả đúng theo phân phối được định nghĩa. Sự khác nhau so với enumeration là **cách tổ chức tính toán**, không phải thay đổi mục tiêu truy vấn.

### Khi nào cần cân nhắc suy luận gần đúng?

Nếu các factor trung gian không thể lưu đủ bộ nhớ, có thể phải chuyển sang cách khác, chẳng hạn lấy mẫu Monte Carlo, importance sampling, Gibbs sampling hoặc các phương pháp truyền thông điệp gần đúng trên đồ thị có chu trình theo cấu trúc tương ứng. Các cách đó có thể đổi **chi phí tính toán lấy sai số xấp xỉ**, cần kiểm tra hội tụ và độ ổn định.

Đừng đánh đồng việc mạng Bayes là DAG với việc đồ thị factor sau ghép hoặc *moralization* không có vòng: DAG vẫn có thể dẫn đến các factor rộng khi suy luận.

## 10. Những khác biệt dễ gây nhầm lẫn

### 10.1. Posterior marginal, MAP và MPE không giống nhau

Bài này chủ yếu tính **marginal posterior**:

\[
P(Q\mid e)=\sum_H P(Q,H\mid e).
\]

Nếu cần chọn **giá trị có xác suất hậu nghiệm lớn nhất**:

\[
q_{\mathrm{MAP}}
=\arg\max_q P(Q=q\mid e),
\]

ta vẫn phải cộng các biến ẩn $H$ trước khi lấy $\arg\max$ trên $Q$ (hoặc dùng thuật toán chuyên biệt đảm bảo cùng kết quả).

Trong khi đó, **most probable explanation (MPE)** tìm một **phép gán chung** có xác suất lớn nhất cho toàn bộ biến chưa quan sát:

\[
h^*_{\mathrm{MPE}}
=\arg\max_h P(H=h,e).
\]

**Cộng** và **lấy cực đại** là hai phép khác nhau. Thay mọi bước sum-out bằng max-out sẽ thay bài toán, không còn là phép tính marginal posterior. Với các truy vấn MAP tổng quát, thứ tự xen kẽ tổng và max cũng phải được xử lý đúng vì hai phép không thể tùy ý hoán đổi.

### 10.2. Quan sát và can thiệp không đồng nhất

Truy vấn:

\[
P(R=1\mid S=1)
\]

là xác suất có mưa **khi quan sát hệ thống tưới bật** trong mô hình. Nó không giống việc hỏi điều gì xảy ra **nếu ta chủ động bật hệ thống tưới** trong một mô hình nhân quả.

Để suy luận về can thiệp, cần các giả định nhân quả và phép tính như $P(R\mid do(S=1))$ trong một mô hình nhân quả phù hợp. Các CPT của mạng Bayes thông thường đủ để tính điều kiện xác suất, nhưng **không mặc nhiên chứng minh được hiệu ứng can thiệp**.

### 10.3. Bằng chứng bất khả thi hoặc hiếm

Nếu $P(E=e)=0$, posterior theo công thức điều kiện là **không xác định**. Nếu $P(E=e)$ cực nhỏ nhưng dương, máy tính có thể **underflow** khi nhân nhiều xác suất.

Những biện pháp kỹ thuật có thể gồm:

- Làm việc với **log-probability** và **log-sum-exp** để giảm underflow.
- Chuẩn hóa lại các thông điệp/factor có lưu hệ số tỉ lệ nếu thuật toán hỗ trợ.
- Sử dụng thư viện xác suất đã được kiểm thử khi số biến và loại dữ liệu phức tạp.
- Kiểm tra bằng chứng có hợp lệ, CPT có giá trị 0 chính xác hay chỉ do làm tròn.

Không thể đơn giản thay một xác suất bằng 0 bằng số rất nhỏ mà không thừa nhận đã **thay đổi mô hình**.

### 10.4. Trùng tên biến và lỗi scope

Trong code factor, phép nhân không phải chỉ là nhân theo **cùng số thứ tự hàng**. Nếu factor thứ nhất có scope $(R,S)$ và factor thứ hai có scope $(S,W)$, phải khớp **giá trị $S$** trước khi nhân. Hoán đổi thứ tự biến trong scope mà không đổi khóa dữ liệu tương ứng sẽ tạo kết quả sai, đôi khi vẫn tổng thành 1 sau chuẩn hóa nên khó phát hiện.

### 10.5. Không khử mất biến query

Nếu đang hỏi $P(R,S\mid W=1)$, cả $R$ lẫn $S$ phải còn trong factor cuối. Nếu cộng khử $S$ trước, ta chỉ còn phân phối của $R$ và **không thể khôi phục trực tiếp** bảng chung $P(R,S\mid W=1)$ từ factor đã mất chiều.

Trong một bài toán có nhiều query giống nhau nhưng evidence khác nhau, có thể chọn thiết kế tính lại, lưu factor trung gian hợp lệ hoặc dùng cấu trúc suy luận được biên dịch trước. Khả năng tái sử dụng phụ thuộc biến query và evidence cụ thể.

## 11. Đưa suy luận chính xác vào quy trình AI thực tế

Trong một dự án dự báo hoặc hỗ trợ quyết định, mạng Bayes có thể dùng để kết hợp bằng chứng từ nhiều nguồn: tín hiệu cảm biến, trạng thái thiết bị, hành vi khách hàng hoặc trạng thái quy trình. Cần phân biệt các giai đoạn:

1. **Định nghĩa bài toán:** xác định biến mục tiêu và bằng chứng sẵn có **tại thời điểm cần quyết định**. Đừng đưa thông tin chỉ biết sau sự kiện vào evidence khi dự báo.
2. **Thiết kế mô hình:** chọn biến, kiểu dữ liệu và cấu trúc phụ thuộc có căn cứ; kiểm tra những giả định độc lập có điều kiện.
3. **Ước lượng CPT:** dùng dữ liệu huấn luyện, kiến thức chuyên gia hoặc phương pháp hợp lý; tránh ô xác suất bằng 0 chỉ do thiếu mẫu nếu điều đó không có ý nghĩa nghiệp vụ.
4. **Chọn thuật toán suy luận:** enumeration để kiểm tra mạng nhỏ; VE khi cấu trúc và số chiều factor cho phép; gần đúng khi bài toán quá lớn.
5. **Kiểm thử xác suất:** tính tổng CPT, kiểm tra truy vấn trên ví dụ có thể giải tay, xử lý bằng chứng hiếm và bằng 0.
6. **Đánh giá dữ liệu độc lập:** nếu mô hình dùng để dự báo, đánh giá chất lượng xác suất bằng log loss, Brier score hoặc calibration phù hợp, bên cạnh các chỉ số quyết định nếu có.
7. **Theo dõi khi sử dụng:** quan sát thay đổi phân phối, thiếu evidence, thay đổi cấu trúc quy trình và kết quả không chắc chắn; cập nhật mô hình khi có bằng chứng thực tế.

### Một ví dụ sai lầm nghiệp vụ

Giả sử hệ thống dự báo nguy cơ một phiếu hỗ trợ bị trễ hạn tại **thời điểm mở phiếu**. Một biến «số lần đã nhắc xử lý sau 24 giờ» có thể tương quan mạnh với trễ hạn, nhưng **chưa tồn tại tại thời điểm dự báo**. Đưa biến đó vào evidence khi đánh giá offline là rò rỉ thông tin, dù phép VE tính ra posterior **hoàn toàn chính xác theo mô hình**.

Do đó, chất lượng giải pháp phải được đánh giá ở hai tầng:

- **Tầng tính toán:** thuật toán có tính đúng $P(Q\mid e)$ trên các factor đã cho không?
- **Tầng mô hình/ứng dụng:** các factor, evidence, dữ liệu và giả định có phù hợp với vấn đề thực tế và thời điểm ra quyết định không?

Suy luận chính xác không tự khắc phục CPT sai, mẫu không đại diện, dữ liệu bị rò rỉ hoặc giả định phụ thuộc không đúng.

## 12. Bài tập tự kiểm tra

### Bài 1. Phân tích xác suất chung

Cho mạng $R\to S$, $R\to W$, $S\to W$ như trong bài.

**Hỏi:** Viết công thức $P(R,S,W)$ và tính $P(R=0,S=1,W=1)$.

**Tự đối chiếu:**

\[
P(R,S,W)=P(R)P(S\mid R)P(W\mid R,S),
\]

\[
P(R=0,S=1,W=1)=0{,}80\times0{,}50\times0{,}90
=\boxed{0{,}36}.
\]

### Bài 2. Tính hậu nghiệm bằng liệt kê

Dùng bảng CPT của phần 2, khi $W=1$ hãy tính $P(R=1\mid W=1)$.

**Tự đối chiếu:** Tổng trọng số $R=1$ là $0{,}1440+0{,}0198=0{,}1638$. Tổng của mọi trường hợp có $W=1$ là $0{,}5278$, nên:

\[
P(R=1\mid W=1)=0{,}1638/0{,}5278\approx\boxed{0{,}3103}.
\]

### Bài 3. Tính posterior của hệ thống tưới

Với bằng chứng $W=1$, hãy tính $P(S=1\mid W=1)$.

**Tự đối chiếu:** Các trường hợp có $S=1,W=1$ là $R=0$ trọng số $0{,}3600$ và $R=1$ trọng số $0{,}0198$. Do đó:

\[
P(S=1\mid W=1)
=\frac{0{,}3798}{0{,}5278}
\approx\boxed{0{,}7196}.
\]

### Bài 4. Truy vết một bước khử biến

Sau khi hạn chế $W=1$, cho:

\[
\phi_S(R,S)=P(S\mid R),\qquad
\phi'_W(R,S)=P(W=1\mid R,S).
\]

**Hỏi:** Factor $\tau(R)=\sum_S\phi_S(R,S)\phi'_W(R,S)$ có hai giá trị nào?

**Tự đối chiếu:**

\[
\tau(0)=0{,}5\times0{,}01+0{,}5\times0{,}9
=\boxed{0{,}455},
\]

\[
\tau(1)=0{,}9\times0{,}8+0{,}1\times0{,}99
=\boxed{0{,}819}.
\]

Đây là factor trên $R$, **chưa** phải phân phối chuẩn hóa của $R$.

### Bài 5. Chọn biến ẩn

Có năm biến $A,B,C,D,E$, muốn tính $P(A,C\mid D=1)$. Giả sử mô hình không chứa biến nào khác.

**Hỏi:** Những biến nào được phép khử bằng sum-out trong phép tính posterior này?

**Tự đối chiếu:** Biến query là $A,C$, evidence là $D=1$, nên hidden variables là **$B,E$**. Không được khử $A$ hoặc $C$. $D$ phải được cố định theo evidence, không cộng trên cả hai giá trị.

### Bài 6. Hiểu thứ tự khử

Mạng chuỗi $A\to B\to C\to D\to E$ có query $E$. So thứ tự khử $(A,B,C,D)$ với việc khử $C$ trước.

**Hỏi:** Vì sao hai thứ tự có thể có chi phí khác nhau nhưng cùng xác suất cuối?

**Tự đối chiếu:** Khử $C$ trước có thể phải nhân các factor chứa $(B,C)$ và $(C,D)$, tạo factor ba biến $(B,C,D)$. Khử từ đầu chuỗi có thể chỉ cần factor hai biến tại mỗi bước. Phép cộng và nhân trên những biến ẩn được đổi thứ tự một cách hợp lệ, nên kết quả chính xác không đổi; kích thước factor trung gian và lượng phép toán có thể khác.

### Bài 7. Bằng chứng có xác suất bằng 0

Mô hình gán $P(E=e)=0$, nhưng người dùng yêu cầu $P(Q\mid E=e)$.

**Hỏi:** Có thể chuẩn hóa các trọng số bằng cách chia cho 0 không? Nếu không, báo thế nào?

**Tự đối chiếu:** Không. Phân phối điều kiện theo công thức thông thường **không xác định** với sự kiện bằng chứng có xác suất bằng 0. Phải báo không thể suy luận điều kiện theo mô hình hiện tại, sau đó kiểm tra evidence và giả định mô hình; không tự bịa posterior.

### Bài 8. So sánh hai dạng truy vấn

Một bạn dùng VE để **cộng bỏ mọi biến ẩn** trước khi chọn $q$ có posterior lớn nhất. Bạn khác thay tất cả phép cộng bằng phép lấy **max** rồi báo cùng kết quả.

**Hỏi:** Hai cách có phải luôn trả cùng mục tiêu không?

**Tự đối chiếu:** Không. Cách thứ nhất tính marginal posterior rồi chọn **MAP của $Q$**. Cách thứ hai nghiêng về bài toán chọn một **phép gán chung có xác suất lớn nhất** (MPE) hoặc một bài toán max-product khác, tùy những biến đang được max. Tổng và max không hoán đổi tùy ý.

### Bài 9. Đánh giá một tuyên bố

Một nhóm nói: «Chúng tôi dùng variable elimination nên xác suất dự báo chắc chắn chính xác trên dữ liệu khách hàng tương lai».

**Hỏi:** Phát biểu này có đúng không?

**Tự đối chiếu:** Không. VE chỉ bảo đảm tính đúng đắn **phép suy luận trên mô hình đã cho**. Cần kiểm chứng cấu trúc, CPT, dữ liệu, thời điểm có evidence, mức độ đại diện, sự dịch chuyển phân phối và calibration trên dữ liệu độc lập để đánh giá độ tin cậy khi dùng thật.

## 13. Checklist khi triển khai suy luận xác suất rời rạc

- [ ] Xác định rõ **query**, **evidence** và **hidden variables**.
- [ ] Mô hình là DAG hợp lệ; mỗi CPT đúng scope biến con và các biến cha.
- [ ] Các hàng CPT không âm, nằm trong miền cho phép và tổng theo biến con bằng **1**.
- [ ] Evidence được cố định đúng trong mọi factor có chứa biến được quan sát.
- [ ] Với enumeration, cộng **đủ** các phép gán của biến ẩn và không cộng bỏ query.
- [ ] Với VE, trước khi sum-out một biến phải nhân **toàn bộ factor còn chứa biến đó**.
- [ ] Thứ tự khử chỉ bao gồm các biến ẩn; đã cân nhắc kích thước factor trung gian.
- [ ] Nhân các factor còn lại rồi chuẩn hóa trên **mọi tổ hợp giá trị query**.
- [ ] Nếu $P(E=e)=0$, báo bằng chứng không khả thi theo mô hình, không chia cho 0.
- [ ] Kiểm tra bằng ví dụ nhỏ có thể giải tay hoặc enumeration độc lập.
- [ ] Phân biệt posterior marginal, MAP, MPE và can thiệp nhân quả.
- [ ] Đánh giá mô hình trên dữ liệu phù hợp thực tế; không coi «exact inference» là bằng chứng CPT hoặc dự báo đã đúng.

## Ghi nhớ

**Liệt kê** tính $P(Q\mid e)$ bằng cách cộng xác suất của toàn bộ phép gán biến ẩn rồi chuẩn hóa. **Variable elimination** thực hiện **cùng phép tính sum-product**, nhưng gom các factor theo từng biến ẩn để tránh tính lặp; sau khi khử xong, nhân factor còn lại và chuẩn hóa. Cả hai đều là **suy luận chính xác theo mô hình**.

Khả năng xử lý của VE phụ thuộc mạnh vào **thứ tự khử** và độ lớn của các factor trung gian, không đơn giản chỉ vào số biến trong mạng. Khi mạng quá phức tạp, các phương pháp xấp xỉ có thể cần thiết và phải được đánh giá sai số riêng.

Trong dự án AI thực tế, hãy kiểm tra cả hai tầng: **công thức suy luận có được thực hiện đúng hay không**, và **mô hình xác suất cùng bằng chứng đầu vào có phù hợp với nhiệm vụ, dữ liệu và thời điểm ra quyết định hay không**. Đó là nền tảng để phân tích kết quả có trách nhiệm và so sánh các phương pháp suy luận một cách công bằng.

