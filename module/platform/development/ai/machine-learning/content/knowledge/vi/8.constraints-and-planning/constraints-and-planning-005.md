# Tìm nghiệm bằng local search và min-conflicts

## Mục tiêu học tập

Trong chương **Ràng buộc và kế hoạch**, nhiều bài toán thực tế không yêu cầu dự báo một nhãn từ dữ liệu mà yêu cầu **tìm cách gán quyết định sao cho các điều kiện được đáp ứng**: phân ca trực, xếp lịch thi, phân công phòng, cấu hình tài nguyên hoặc đặt các quân hậu không tấn công nhau. Đó là các bài toán ràng buộc (*Constraint Satisfaction Problem*, CSP).

Bài học thuộc module **AI_MACHINE_LEARNING**: chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị và đánh giá các giải pháp theo tính đúng đắn, chi phí tính toán và khả năng áp dụng. Ở đây, trọng tâm là **tìm kiếm cục bộ** (*local search*) và thuật toán **min-conflicts**, một phương pháp sửa dần lời gán để giảm vi phạm ràng buộc.

Sau bài học, bạn có thể:

1. Biểu diễn CSP bằng **biến, miền giá trị và ràng buộc**; phân biệt *gán đầy đủ*, *gán hợp lệ* và *nghiệm*.
2. Định nghĩa **hàm số vi phạm** và **lân cận** để biến CSP thành bài toán tối ưu trên các phép gán.
3. Trình bày từng bước **min-conflicts**, giải thích cách chọn biến đang xung đột, chọn giá trị ít xung đột nhất và xử lý trường hợp đồng hạng.
4. Tính xung đột bằng tay trên bài toán **xếp lịch** và **N-Queens**; đọc đúng một bước di chuyển cục bộ.
5. Cài đặt min-conflicts cơ bản bằng Python với **seed**, **giới hạn số bước** và **random restarts**, sau đó xác minh nghiệm độc lập.
6. Đánh giá tỷ lệ tìm được nghiệm, thời gian và độ ổn định qua nhiều lần chạy; nêu rõ giới hạn về **tính đầy đủ** và **khả năng chứng minh vô nghiệm**.

**Ý quan trọng:** Min-conflicts thường tìm nghiệm nhanh cho một số CSP lớn bằng cách sửa một phép gán đầy đủ. Tuy nhiên, chạy hết ngân sách mà chưa tìm thấy nghiệm **không chứng minh bài toán vô nghiệm**.

## 1. Mô hình CSP: quyết định nào cần được gán?

Một CSP được mô tả bằng bộ ba:

\[
\mathcal{P}=(X,D,C),
\]

trong đó:

- $X=\{X_1,\ldots,X_n\}$ là các **biến quyết định**.
- $D=\{D_1,\ldots,D_n\}$ là các **miền giá trị**; mỗi $X_i$ phải nhận một giá trị thuộc $D_i$.
- $C=\{C_1,\ldots,C_m\}$ là các **ràng buộc** xác định tổ hợp giá trị được chấp nhận.

Một **phép gán đầy đủ** $a$ gán đúng một giá trị cho mỗi biến:

\[
a=(a_1,a_2,\ldots,a_n),\qquad a_i\in D_i.
\]

Một **nghiệm CSP** là phép gán đầy đủ thỏa **tất cả** ràng buộc bắt buộc (*hard constraints*). Định nghĩa này khác với «điểm số khá tốt»: nếu vẫn còn một hard constraint bị vi phạm thì chưa phải nghiệm hợp lệ.

### Ví dụ xếp ba buổi học

Có ba buổi học $A,B,C$, mỗi buổi phải chọn đúng một trong ba khung thời gian $T_1,T_2,T_3$.

| Biến | Miền giá trị | Ý nghĩa |
| --- | --- | --- |
| $A$ | $\{T_1,T_2,T_3\}$ | Khung giờ của buổi học A |
| $B$ | $\{T_1,T_2,T_3\}$ | Khung giờ của buổi học B |
| $C$ | $\{T_1,T_2,T_3\}$ | Khung giờ của buổi học C |

Giả sử:

- $A$ và $B$ sử dụng cùng một giảng viên: $A\ne B$.
- $B$ và $C$ cần cùng một phòng: $B\ne C$.
- $A$ và $C$ có học viên trùng lịch: $A\ne C$.

Một nghiệm là $(A,B,C)=(T_2,T_3,T_1)$. Tất cả cặp buổi học có yêu cầu không trùng thời gian đều được gán khác nhau.

Nếu chỉ cho phép **hai** khung giờ nhưng vẫn giữ cả ba ràng buộc khác nhau từng cặp, bài toán **vô nghiệm**: ba biến phải mang ba giá trị khác nhau nhưng chỉ có hai giá trị. Điều này có thể chứng minh bằng lý luận tổ hợp, còn local search chỉ cho biết đã thử những phép gán nào.

### Những khái niệm thường bị nhầm

| Khái niệm | Ví dụ | Chú ý |
| --- | --- | --- |
| **Partial assignment** (gán một phần) | $A=T_1$, còn $B,C$ chưa gán | Phù hợp với backtracking xây dựng dần nghiệm. |
| **Complete assignment** (gán đầy đủ) | $A=B=C=T_1$ | Đầy đủ **nhưng vi phạm** ba ràng buộc. |
| **Consistent assignment** (gán không vi phạm ràng buộc đã kiểm tra) | $A=T_1,B=T_2$ | Có thể chưa gán mọi biến; cần nói rõ mức kiểm tra. |
| **Solution** (nghiệm hợp lệ) | $A=T_2,B=T_3,C=T_1$ | Mọi biến được gán và mọi hard constraint đều thỏa. |
| **Optimal solution** (nghiệm tối ưu) | Nghiệm thỏa ràng buộc và có chi phí nhỏ nhất | Chỉ có nghĩa khi bài toán còn **hàm mục tiêu** để tối ưu. |

## 2. Tìm kiếm cục bộ khác gì với backtracking?

**Backtracking** xây dựng lời gán từng bước, kiểm tra ràng buộc và quay lui khi bế tắc. Nếu duyệt đầy đủ không gian hữu hạn với cách cắt tỉa đúng, nó có thể tìm nghiệm hoặc chứng minh không có nghiệm.

**Local search** thường bắt đầu từ **một gán đầy đủ**, kể cả gán đang sai. Tại mỗi bước, thuật toán đổi một phần nhỏ của gán để làm điểm đánh giá tốt hơn hoặc để thoát vùng mắc kẹt.

Ví dụ trạng thái ban đầu của bài xếp lịch:

\[
a_0=(T_1,T_1,T_1).
\]

Cả ba ràng buộc $A\ne B$, $B\ne C$, $A\ne C$ đều bị vi phạm. Ta có thể sửa **một biến** mỗi lần:

\[
(T_1,T_1,T_1)
\longrightarrow (T_2,T_1,T_1)
\longrightarrow (T_2,T_3,T_1).
\]

Số ràng buộc vi phạm giảm lần lượt từ $3\to1\to0$.

### So sánh định hướng

| Tiêu chí | Backtracking / constraint propagation | Local search / min-conflicts |
| --- | --- | --- |
| Trạng thái tìm kiếm | Thường là gán một phần | Thường là gán đầy đủ, có thể đang vi phạm |
| Thao tác | Gán biến rồi quay lui | Đổi giá trị một biến hoặc thực hiện chuyển động cục bộ |
| Mục tiêu trung gian | Không tạo vi phạm trên phần đã xét | Giảm số/mức độ vi phạm |
| Dấu hiệu thành công | Gán đầy đủ, mọi ràng buộc thỏa | Hàm vi phạm hard constraints bằng 0 |
| Nếu hết ngân sách | Chưa chắc có kết luận nếu dừng sớm | Trả về chưa tìm thấy, **không khẳng định vô nghiệm** |
| Có thể chứng minh vô nghiệm? | Có, nếu tìm kiếm đầy đủ trên miền hữu hạn | Min-conflicts thông thường **không** |
| Điểm mạnh | Chứng minh được tồn tại/vô nghiệm, kết hợp propagation | Có thể sửa nhanh lời gán lớn có nhiều lựa chọn thay thế |
| Khó khăn | Không gian tổ hợp lớn | Cực tiểu cục bộ, plateau, phụ thuộc khởi tạo và seed |

Không có phương pháp nào luôn tốt hơn. Nếu bắt buộc phải **chứng minh không có lịch hợp lệ**, nên dùng bộ giải ràng buộc có khả năng chứng minh, hoặc thuật toán đầy đủ. Nếu cần một lịch hợp lệ nhanh trong một hệ lớn có nhiều nghiệm, min-conflicts là lựa chọn đáng thử.

## 3. Biến CSP thành hàm số xung đột

Giả sử mỗi ràng buộc $C_j$ có hàm chỉ báo:

\[
I_j(a)=
\begin{cases}
0 & \text{khi }C_j\text{ được thỏa trong }a,\\
1 & \text{khi }C_j\text{ bị vi phạm trong }a.
\end{cases}
\]

Với những hard constraint có cùng tầm quan trọng, định nghĩa **tổng số ràng buộc vi phạm**:

\[
F(a)=\sum_{j=1}^{m}I_j(a).
\]

Ta cần tìm $a$ sao cho:

\[
F(a)=0.
\]

Không nhầm $F(a)$ với số **biến** đang xung đột. Một ràng buộc giữa hai biến có thể khiến cả hai biến được đánh dấu «đang xung đột», nhưng chỉ đóng góp **1** đơn vị vào $F$.

### Đếm xung đột trong ví dụ xếp lịch

| Phép gán $(A,B,C)$ | Vi phạm $A\ne B$? | Vi phạm $B\ne C$? | Vi phạm $A\ne C$? | $F(a)$ |
| --- | ---: | ---: | ---: | ---: |
| $(T_1,T_1,T_1)$ | 1 | 1 | 1 | **3** |
| $(T_2,T_1,T_1)$ | 0 | 1 | 0 | **1** |
| $(T_2,T_3,T_1)$ | 0 | 0 | 0 | **0** |

Hàm $F$ nêu rõ thế nào là «tốt hơn» đối với nhiệm vụ **tìm một nghiệm hợp lệ**. Nếu còn yêu cầu mềm như «ưu tiên lịch buổi sáng», hãy tách mục tiêu mềm khỏi điều kiện bắt buộc; không được đánh đổi một vi phạm an toàn bắt buộc lấy nhiều ưu tiên nhỏ chỉ vì gán trọng số tùy tiện.

### Ràng buộc có trọng số

Với bài toán **weighted CSP** hoặc **Max-CSP**, có thể định nghĩa:

\[
F_w(a)=\sum_{j=1}^{m}w_j I_j(a),\qquad w_j>0.
\]

Trọng số làm xung đột thuộc một ràng buộc được coi là nghiêm trọng hơn xung đột khác. Tuy nhiên, nếu mọi $C_j$ vẫn là hard constraints thì mục tiêu hợp lệ vẫn là **mọi ràng buộc đều thỏa**; $F_w=0$ chỉ khi toàn bộ thỏa do $w_j>0$.

Khi có cả ràng buộc cứng và mềm, một cách an toàn hơn là đánh giá theo cặp có thứ tự ưu tiên:

\[
Q(a)=(H(a),P(a)),
\]

trong đó $H(a)$ đếm hard constraint bị vi phạm, $P(a)$ đo mức không đáp ứng ưu tiên mềm. Ta ưu tiên **giảm $H$ về 0 trước**, sau đó mới tối ưu $P$ trong vùng các nghiệm hợp lệ. Việc tìm $H=0$ chưa đồng nghĩa đã tối ưu toàn cục $P$.

## 4. Local search: trạng thái, láng giềng và chiến lược di chuyển

Để dùng local search cần chỉ rõ bốn thành phần:

1. **Biểu diễn trạng thái:** một phép gán đầy đủ $a$.
2. **Tập láng giềng $N(a)$:** các phép gán có thể đạt được bằng một thao tác cục bộ.
3. **Hàm đánh giá $F(a)$:** số hoặc mức độ vi phạm.
4. **Quy tắc chọn bước và dừng:** chọn láng giềng nào, bao lâu thử lại, khi nào xác nhận nghiệm.

Với CSP thông thường, một láng giềng có thể được tạo bằng cách **đổi giá trị của đúng một biến**:

\[
a'=(a_1,\ldots,a_{i-1},v,a_{i+1},\ldots,a_n),
\quad v\in D_i.
\]

Ký hiệu ngắn gọn là $a'=a[X_i\leftarrow v]$.

Không phải lúc nào một biến cũng được phép đổi tùy ý. Nếu mô hình đã mã hóa «mỗi phòng chỉ có một sự kiện» bằng một **hoán vị**, thao tác hợp lệ tự nhiên có thể là **hoán đổi hai vị trí**, để không phá vỡ ràng buộc mà biểu diễn đang bảo toàn.

### Vì sao local search có thể bị mắc kẹt?

- **Local minimum (cực tiểu cục bộ):** không có láng giềng tốt hơn theo cách di chuyển hiện tại, dù $F(a)>0$.
- **Plateau (vùng bằng điểm):** nhiều láng giềng có cùng $F$; việc chọn liên tiếp có thể tạo vòng lặp.
- **Ridge (vùng khó đi xuống bằng một bước):** cần tạm thời đi ngang hoặc đi lên mới tiến đến vùng có điểm tốt hơn.
- **Chu trình:** đổi qua lại giữa những trạng thái cũ mà không tiến triển.

Một local minimum không chứng minh không có nghiệm ở nơi khác. Những cách xử lý phổ biến là **random tie-breaking**, thỉnh thoảng chọn bước ngẫu nhiên, **random restart**, hoặc cơ chế nhớ ngắn hạn (tabu). Tất cả đều thay đổi hành vi tìm kiếm; chúng không tạo bảo đảm đầy đủ cho min-conflicts thông thường.

## 5. Min-conflicts: sửa biến đang gây vi phạm

**Min-conflicts** là một chiến lược local search hướng trực tiếp vào ràng buộc bị vi phạm.

Ở mỗi vòng lặp:

1. Nếu $F(a)=0$, trả về $a$ là **nghiệm**.
2. Chọn **một biến hiện đang tham gia ít nhất một ràng buộc bị vi phạm**; phiên bản phổ biến chọn ngẫu nhiên đều giữa các biến xung đột.
3. Thử các giá trị trong miền của biến đó; tính số ràng buộc sẽ bị vi phạm sau mỗi phép đổi.
4. Chọn giá trị làm số vi phạm **nhỏ nhất**, phá hòa ngẫu nhiên khi có nhiều giá trị ngang nhau.
5. Cập nhật phép gán và lặp lại đến khi tìm nghiệm hoặc hết ngân sách.

### 5.1. Điểm của một giá trị ứng viên

Gọi $\mathcal{C}_i$ là tập ràng buộc **có liên quan đến biến $X_i$**. Khi chỉ đổi $X_i$, những ràng buộc không liên quan đến $X_i$ không thay đổi. Ta có thể đánh giá:

\[
\operatorname{conflicts}(i,v\mid a)
=\sum_{C_j\in\mathcal{C}_i}
I_j(a[X_i\leftarrow v]).
\]

Sau đó chọn:

\[
v^*\in\underset{v\in D_i}{\operatorname{argmin}}\;
\operatorname{conflicts}(i,v\mid a).
\]

Nếu $v^*$ có nhiều lựa chọn đồng hạng, chọn ngẫu nhiên giúp tránh việc luôn lặp cùng một quy tắc cố định.

**Lưu ý về cách tính:** Tối thiểu hóa tổng vi phạm của **toàn phép gán mới** và tối thiểu hóa phần vi phạm **liên quan đến $X_i$** cho cùng lựa chọn $v$ cho kết quả tương đương, vì những ràng buộc không chứa $X_i$ giữ nguyên. Với ràng buộc nhiều biến (*global constraints*), phải đánh giá đúng tất cả những ràng buộc có phạm vi chứa $X_i$.

Min-conflicts **không nhất thiết giảm $F$ ở mọi bước**. Nếu mọi giá trị khả dĩ đều xấu tương đương, thuật toán có thể đi ngang. Nếu giá trị tốt nhất vẫn gây nhiều vi phạm, thuật toán có thể chọn một bước không cải thiện. Điều này giúp tìm kiếm không bị bó chặt vào một kiểu đi xuống, nhưng cũng có thể dẫn đến vòng lặp.

### 5.2. Giả mã

```text
MIN-CONFLICTS(csp, max_steps, max_restarts, seed):
    rng <- generator duoc khoi tao tu seed

    lap max_restarts lan:
        a <- mot phep gan day du ngau nhien, moi gia tri nam trong mien

        lap max_steps lan:
            neu moi hard constraint deu thoa:
                tra ve FOUND(a)

            conflicted <- cac bien tham gia it nhat mot rang buoc vi pham
            i <- chon ngau nhien mot bien trong conflicted

            best_score <- min conflicts(i, v | a) voi v thuoc D_i
            best_values <- cac v co conflicts(i, v | a) = best_score
            a[X_i] <- chon ngau nhien mot v trong best_values

        neu moi hard constraint deu thoa:
            tra ve FOUND(a)

    tra ve UNKNOWN   # Het ngan sach, KHONG phai chung minh UNSAT
```

**Hai tham số ngân sách phải nói rõ:**

- $max\_steps$: số **lần thay đổi biến tối đa trong mỗi lần khởi tạo**.
- $max\_restarts$: số **phép gán ban đầu độc lập được thử**, tính cả lượt đầu tiên.

Theo quy ước này, tổng số bước đổi biến tối đa là $max\_steps\times max\_restarts$. Mã ở phần 8 triển khai đúng quy ước đó.

### 5.3. Sơ đồ giải thuật

```mermaid
flowchart TD
    A["Khởi tạo gán đầy đủ và seed"] --> B{"Mọi ràng buộc cứng đã thỏa?"}
    B -- "Có" --> C["FOUND: trả nghiệm và xác minh"]
    B -- "Không" --> D{"Còn bước trong lượt hiện tại?"}
    D -- "Có" --> E["Chọn biến đang xung đột"]
    E --> F["Đánh giá các giá trị của biến"]
    F --> G["Chọn giá trị ít xung đột nhất, phá hòa"]
    G --> B
    D -- "Không" --> H{"Còn lượt khởi tạo lại?"}
    H -- "Có" --> I["Tạo gán đầy đủ khác"]
    I --> B
    H -- "Không" --> J["UNKNOWN: hết ngân sách"]
```

Sơ đồ thể hiện logic của bản cơ bản. Một hệ thực tế có thể thêm dừng sớm khi lâu không cải thiện, bước đi ngẫu nhiên, cơ chế tabu hoặc giữ lại lời gán tốt nhất để phân tích.

## 6. Truy vết min-conflicts bằng bài toán xếp lịch

Xét lại ba buổi học $A,B,C$ và ba khung $T_1,T_2,T_3$, với các ràng buộc đôi một khác khung. Bắt đầu từ:

\[
a_0=(T_1,T_1,T_1),\qquad F(a_0)=3.
\]

Cả ba biến đều xung đột. Giả sử bộ sinh ngẫu nhiên chọn $A$.

| Giá trị thử cho $A$ | Gán sau thử | Vi phạm liên quan đến $A$ | Tổng $F$ |
| --- | --- | ---: | ---: |
| Giữ $T_1$ | $(T_1,T_1,T_1)$ | $2$ | $3$ |
| Đổi sang $T_2$ | $(T_2,T_1,T_1)$ | $0$ | $1$ |
| Đổi sang $T_3$ | $(T_3,T_1,T_1)$ | $0$ | $1$ |

$T_2$ và $T_3$ **hòa điểm tốt nhất** cho $A$. Giả sử thuật toán chọn $T_2$:

\[
a_1=(T_2,T_1,T_1),\qquad F(a_1)=1.
\]

Giờ chỉ còn $B\ne C$ bị vi phạm. Nếu chọn biến $B$, ta so:

| Giá trị thử cho $B$ | $A\ne B$ | $B\ne C$ | Tổng $F$ |
| --- | --- | --- | ---: |
| $T_1$ | Thỏa | Vi phạm | $1$ |
| $T_2$ | Vi phạm | Thỏa | $1$ |
| $T_3$ | Thỏa | Thỏa | **0** |

Thuật toán chọn $B=T_3$, tạo:

\[
a_2=(T_2,T_3,T_1),\qquad F(a_2)=0.
\]

Ta tìm được nghiệm sau **hai lần đổi giá trị**.

Điểm cần phân biệt: ở bước chọn $A$, «vi phạm liên quan đến $A$» có thể bằng 0 nhưng **toàn phép gán** vẫn còn vi phạm giữa $B$ và $C$. Vì thế chỉ kiểm tra $F(a)=0$ trên **tất cả các ràng buộc**, không chỉ cục bộ tại biến vừa sửa.

Nếu miền chỉ có $T_1,T_2$, không thể tạo ba giá trị khác nhau. Thuật toán có thể đi qua nhiều phép gán có $F\ge1$ và dừng khi hết ngân sách. Lúc đó trạng thái đúng để báo là **UNKNOWN/không tìm thấy trong ngân sách**, trừ khi có một thuật toán hoặc lập luận **khác** đã chứng minh không tồn tại nghiệm.

## 7. N-Queens: bài toán minh họa điển hình

### 7.1. Biểu diễn bằng một vectơ hàng

Trong bài toán $N$ quân hậu trên bàn cờ $N\times N$, cần đặt đúng một hậu ở mỗi **cột** sao cho không có hai hậu nào tấn công nhau theo hàng, cột hoặc đường chéo.

Ta dùng:

\[
a=[r_0,r_1,\ldots,r_{N-1}],
\]

với $r_c\in\{0,1,\ldots,N-1\}$ là **hàng của hậu ở cột $c$**.

Biểu diễn này đã bảo đảm **mỗi cột đúng một hậu**, nên min-conflicts chỉ cần sửa hàng $r_c$ của một cột. Hai hậu ở cột $i$ và $j$ ($i\ne j$) xung đột nếu:

\[
r_i=r_j
\quad\text{hoặc}\quad
|r_i-r_j|=|i-j|.
\]

Điều kiện thứ nhất là cùng hàng; điều kiện thứ hai là cùng đường chéo.

**Tổng số cặp hậu xung đột**:

\[
F(a)=\sum_{0\le i<j<N}
\mathbf{1}\left[
(r_i=r_j)\;\lor\;
(|r_i-r_j|=|i-j|)
\right].
\]

Ta đếm **mỗi cặp hậu một lần** nhờ $i<j$. Tránh cộng số xung đột của mọi quân rồi tưởng đó là số cặp, vì phép cộng ấy đếm mỗi cặp hai lần.

### 7.2. Một bước min-conflicts trên bốn hậu

Lấy $N=4$, trạng thái:

\[
a=[1,3,0,0].
\]

Các cặp hậu ở cột 2 và 3 cùng nằm ở hàng 0 nên xung đột; những cặp khác không xung đột. Do đó $F(a)=1$. Chọn biến **hàng của hậu ở cột 3** (đang xung đột) để sửa:

| Giá trị thử $r_3$ | Các cặp xung đột chứa hậu cột 3 | Điểm cục bộ |
| ---: | --- | ---: |
| $0$ | Cùng hàng với hậu cột 2 | $1$ |
| $1$ | Cùng hàng với cột 0; chéo với cột 1 và cột 2 | $3$ |
| $2$ | Không xung đột | **0** |
| $3$ | Cùng hàng với hậu cột 1 | $1$ |

Vì $r_3=2$ có ít xung đột nhất, ta chọn:

\[
a'=[1,3,0,2],\qquad F(a')=0.
\]

Đây là nghiệm của bài toán 4-Queens. Ví dụ được chọn để dễ kiểm tra một bước; nó **không** chứng minh thuật toán luôn chỉ cần một bước hay luôn tìm được nghiệm.

### 7.3. Vì sao biểu diễn quan trọng?

Nếu biểu diễn mỗi quân hậu bằng cả cặp $(c,r)$, thao tác đổi tùy ý có thể khiến hai hậu cùng cột và làm số loại xung đột cần xử lý nhiều hơn. Biểu diễn «mỗi cột đúng một hậu» tự loại bỏ một nhóm ràng buộc.

Đó là nguyên tắc thiết kế local search: **dùng biểu diễn và phép di chuyển để tự bảo toàn những ràng buộc có thể bảo toàn rẻ**, rồi tập trung hàm vi phạm vào các ràng buộc còn lại. Tuy nhiên nếu một bài toán có nhiều hard constraints phức tạp, không phải lúc nào cũng tìm được biểu diễn đơn giản như N-Queens.

## 8. Cài đặt min-conflicts bằng Python chuẩn

Đoạn mã sau chỉ dùng thư viện chuẩn của Python, nhận $N$, $seed$, số bước tối đa và số lần khởi tạo lại. Nó tìm một nghiệm N-Queens, nếu tìm được, và **kiểm tra lại** bằng hàm đếm cặp xung đột độc lập.

```python
from random import Random


def conflicts_for_queen(rows, column, proposed_row):
    """So hau khac tan cong hau tai (column, proposed_row)."""
    return sum(
        proposed_row == other_row
        or abs(proposed_row - other_row) == abs(column - other_col)
        for other_col, other_row in enumerate(rows)
        if other_col != column
    )


def total_conflicting_pairs(rows):
    """Dem moi cap hau xung dot dung mot lan."""
    n = len(rows)
    return sum(
        rows[i] == rows[j]
        or abs(rows[i] - rows[j]) == j - i
        for i in range(n)
        for j in range(i + 1, n)
    )


def min_conflicts_queens(
    n,
    *,
    seed=2026,
    max_steps=2000,
    max_restarts=30,
):
    if n < 1:
        raise ValueError("n must be a positive integer")
    if max_steps < 0 or max_restarts < 1:
        raise ValueError("Invalid search budget")

    rng = Random(seed)
    total_moves = 0

    for attempt in range(max_restarts):
        # Moi cot co dung mot hau, chon hang ban dau ngau nhien.
        rows = [rng.randrange(n) for _ in range(n)]

        for step in range(max_steps + 1):
            conflicted_columns = [
                col
                for col in range(n)
                if conflicts_for_queen(rows, col, rows[col]) > 0
            ]

            if not conflicted_columns:
                assert total_conflicting_pairs(rows) == 0
                return rows[:], {
                    "status": "FOUND",
                    "attempt_index": attempt,
                    "moves_this_attempt": step,
                    "total_moves": total_moves,
                }

            if step == max_steps:
                break

            # Chi chon mot cot co hau dang xung dot.
            col = rng.choice(conflicted_columns)

            # Thu moi hang trong mien cua cot da chon.
            scores = [
                conflicts_for_queen(rows, col, row)
                for row in range(n)
            ]
            best_score = min(scores)
            best_rows = [
                row for row, score in enumerate(scores)
                if score == best_score
            ]

            # Pha hoa ngau nhien; co the giu nguyen gia tri cu.
            rows[col] = rng.choice(best_rows)
            total_moves += 1

    return None, {
        "status": "UNKNOWN",
        "attempts_tried": max_restarts,
        "total_moves": total_moves,
    }


solution, report = min_conflicts_queens(
    8,
    seed=2026,
    max_steps=2000,
    max_restarts=30,
)
print(report)
if solution is not None:
    print("One queen row per column:", solution)
    print("Conflicting pairs:", total_conflicting_pairs(solution))
else:
    print("No solution found within the budget; UNSAT is not proven.")
```

### Đọc mã đúng theo nguyên lý

- **Một biến mỗi lần:** `rows[col]` là giá trị $X_{col}$, miền là những hàng từ $0$ đến $N-1$.
- **Chỉ chọn biến xung đột:** danh sách `conflicted_columns` chứa các cột mà hậu hiện tại còn tấn công ít nhất một hậu khác.
- **Chấm mọi giá trị:** `scores[row]` đếm xung đột của hậu tại hàng ứng viên với các hậu còn lại; các cặp không chứa hậu đang xét không thay đổi.
- **Phá hòa:** dùng generator `Random(seed)` để cùng mã và cùng chuỗi thao tác ngẫu nhiên có thể tái lập trong môi trường phù hợp. Đổi seed có thể tạo quỹ đạo tìm kiếm khác.
- **Random restart:** mỗi `attempt` khởi tạo lại một phép gán đầy đủ nếu lượt trước chưa tìm được nghiệm.
- **Giới hạn bước rõ ràng:** vòng lặp cho phép tối đa `max_steps` thay đổi giá trị trong mỗi lần khởi tạo, và vẫn kiểm tra trạng thái sau bước cuối.
- **Kiểm chứng nghiệm:** thành công chỉ được công nhận khi số cặp xung đột thực sự bằng 0. Đừng coi kết quả in ra một vectơ có $N$ phần tử là bằng chứng đủ rằng nó hợp lệ.
- **Thất bại là UNKNOWN:** trả `None` không chứng minh N-Queens vô nghiệm. Bài toán N-Queens có một số kích thước nhỏ đặc biệt vô nghiệm, nhưng đó là sự thật được chứng minh độc lập, không đến từ việc local search hết bước.

Mã không in sẵn một nghiệm cụ thể vì trình tự sinh ngẫu nhiên có thể phụ thuộc cách triển khai và phiên bản môi trường; người học nên chạy và xem kết quả thực tế.

### Chi phí tính toán

Với cách triển khai **ngây thơ** ở trên:

- Kiểm tra một cột ở một hàng tốn $O(N)$ do so với các hậu còn lại.
- Tạo danh sách các cột đang xung đột tốn $O(N^2)$.
- Đánh giá tất cả $N$ hàng cho một cột cũng tốn $O(N^2)$.
- Vì thế mỗi bước min-conflicts tốn $O(N^2)$ thời gian theo mã đơn giản; trạng thái và các mảng phụ tốn khoảng $O(N)$ bộ nhớ.

Có thể cải tiến bằng cách duy trì các bộ đếm quân hậu theo **hàng**, **đường chéo chính** ($r-c$) và **đường chéo phụ** ($r+c$). Khi di chuyển một hậu, cập nhật các bộ đếm liên quan; việc đánh giá xung đột từng hàng ứng viên có thể rẻ hơn nhiều. Tuy nhiên phải **tạm trừ hậu đang xét** khỏi bộ đếm để tránh tự tính xung đột với chính nó.

Tối ưu hóa bộ đếm không thay đổi bản chất thuật toán: vẫn chọn biến đang xung đột và giá trị ít xung đột nhất. Các cấu trúc dữ liệu chỉ thay đổi chi phí thực thi.

## 9. Điều chỉnh local search khi bị mắc kẹt

### 9.1. Random restart

Một lần chạy có thể mắc kẹt trong vùng có $F>0$. Khi đó, tạo một phép gán mới và thử lại làm tăng cơ hội khám phá vùng khác trong không gian trạng thái.

Giả sử mỗi lần thử độc lập có xác suất thành công $p$ theo cùng phân phối khởi tạo, thì xác suất có ít nhất một lần thành công sau $r$ lần thử là:

\[
P(\text{thành công trong }r\text{ lần})
=1-(1-p)^r.
\]

Đây là **mô hình xác suất có giả định**; không tự động đúng nếu các lần khởi tạo bị phụ thuộc hoặc $p$ không ổn định. Trong thực hành, nên ước lượng thành công qua nhiều run và ghi số lần thử thật.

Cần chọn ngân sách phù hợp: **nhiều restart với rất ít bước** có thể bỏ qua vùng gần nghiệm, trong khi **một lượt chạy rất dài** có thể mất thời gian trên plateau. Không có cặp tham số tốt nhất chung cho mọi CSP.

### 9.2. Bước đi ngẫu nhiên và plateau

Một biến thể có thể chọn:

- Với xác suất $1-p_{\text{noise}}$, giá trị ít xung đột nhất.
- Với xác suất $p_{\text{noise}}$, một giá trị ngẫu nhiên trong miền.

Bước ngẫu nhiên có thể giúp thoát plateau hoặc local minimum nhưng cũng có thể làm $F$ tăng. Tham số $p_{\text{noise}}$ cần được thử trên tập bài toán phù hợp; không mặc định tăng nhiễu luôn tốt.

Một số phương pháp khác:

| Cách xử lý | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **Random tie-breaking** | Chọn ngẫu nhiên giữa các giá trị cùng điểm tốt nhất | Dễ triển khai, vẫn có thể lặp vòng. |
| **Random restart** | Bắt đầu từ gán đầy đủ mới | Mất tiến bộ của lượt trước, có thể khám phá vùng khác. |
| **Random walk / noise** | Thỉnh thoảng thực hiện bước ngẫu nhiên | Thoát bẫy, nhưng có thể làm tăng xung đột. |
| **Tabu search** | Tạm cấm một số bước/trạng thái vừa thăm | Giảm chu trình, cần quản lý bộ nhớ và thời hạn cấm. |
| **Simulated annealing** | Có thể chấp nhận bước xấu với xác suất phụ thuộc nhiệt độ | Cần lịch nhiệt và hàm đánh giá phù hợp. |
| **Constraint weighting / breakout** | Tăng trọng số những vi phạm kéo dài | Thay đổi hướng tìm kiếm, cần kiểm soát cách tăng trọng số. |

Những kỹ thuật này đều thuộc họ local search; **min-conflicts cơ bản** là quy tắc sửa biến xung đột theo giá trị có điểm tốt nhất. Không nên gộp mọi biến thể dưới một tên rồi so sánh mà không ghi rõ cấu hình.

### 9.3. Khởi tạo thông minh

Ngoài khởi tạo ngẫu nhiên đồng đều, có thể khởi tạo bằng một phương pháp tham lam:

1. Xác định thứ tự biến.
2. Với mỗi biến, chọn giá trị làm số vi phạm với các biến đã gán nhỏ nhất.
3. Khi mọi biến có giá trị, tiếp tục min-conflicts để sửa những xung đột còn lại.

Cách này có thể giảm số xung đột ban đầu nhưng tốn thêm thời gian tạo trạng thái. Nó cũng có thể tạo một kiểu trạng thái ban đầu lặp lại, làm giảm tính đa dạng giữa các restart. Phải ghi rõ có dùng khởi tạo tham lam hay không khi benchmark.

## 10. Áp dụng vào bài toán phân ca và lập kế hoạch

### 10.1. Từ yêu cầu nghiệp vụ đến CSP

Giả sử cần xếp lịch cho nhân sự trong một ngày. Trước khi chọn thuật toán, định nghĩa:

- **Biến:** mỗi ca làm việc cần một người phụ trách, hoặc mỗi người cần chọn một ca.
- **Miền:** tập người/ca hợp lệ theo kỹ năng và thời gian rảnh.
- **Hard constraints:** một người không được làm hai ca trùng giờ; ca đặc biệt cần chứng chỉ; số nhân sự không vượt công suất.
- **Soft constraints:** ưu tiên giờ làm, phân phối công bằng, hạn chế chuyển ca liên tiếp.
- **Tiêu chí hoàn tất:** mọi ca bắt buộc được phân công và mọi hard constraint đều thỏa.
- **Tiêu chí chất lượng thêm:** số ca không đúng sở thích, chênh lệch tải giữa nhân viên, tổng chi phí.

Nếu có **giới hạn năng lực** của một nhân sự, chỉ kiểm tra từng cặp ca có thể không đủ khi giới hạn là «tối đa 3 ca/ngày». Đây là **ràng buộc toàn cục hoặc ràng buộc tổng**, phải đưa đúng vào hàm kiểm tra.

### 10.2. Phân biệt tìm nghiệm và tối ưu lịch

Bài toán «tìm một lịch không trùng giờ» là CSP thỏa mãn. Bài toán «trong tất cả các lịch hợp lệ, tìm lịch có chi phí nhân sự thấp nhất» là CSP **có mục tiêu tối ưu** hoặc một bài toán tối ưu ràng buộc.

Min-conflicts cơ bản giải quyết tốt phần **giảm vi phạm**. Khi đã có $H(a)=0$, có thể tiếp tục tìm kiếm cục bộ để cải thiện hàm mềm $P(a)$ **mà không làm phá hard constraints**, hoặc áp dụng phương pháp tối ưu có khả năng chứng minh cận trên/cận dưới nếu cần bảo đảm tối ưu toàn cục.

Không nên tuyên bố một lịch «tối ưu» chỉ vì $F(a)=0$: nhiều nghiệm khác nhau có thể cùng không vi phạm nhưng khác đáng kể về công bằng và chi phí.

### 10.3. Khi nào nên cân nhắc bộ giải khác?

- **Cần chứng minh vô nghiệm hoặc tối ưu toàn cục:** xem backtracking có propagation, Constraint Programming, SAT/SMT hoặc CP-SAT theo mô hình phù hợp.
- **Miền liên tục và ràng buộc đại số:** cân nhắc tối ưu liên tục hoặc hỗn hợp, không mặc định min-conflicts rời rạc là lựa chọn phù hợp.
- **Bài toán có chuỗi hành động, trạng thái thay đổi qua thời gian:** có thể cần mô hình **planning/search**, gồm điều kiện tiên quyết, hiệu ứng hành động, chi phí đường đi và mục tiêu cuối. Một bài toán planning đôi khi được mã hóa thành CSP, nhưng mỗi kỹ thuật yêu cầu biểu diễn khác nhau.
- **Cần dự báo nhu cầu trước khi xếp lịch:** có thể dùng **ML** để ước lượng nhu cầu, sau đó dùng **CSP/tối ưu** để quyết định lịch thỏa ràng buộc. Dự báo tốt không tự bảo đảm lịch hợp lệ.

Việc chuyển bài toán thực tế thành bài toán **tìm kiếm, suy luận hay học máy** phải dựa vào dạng đầu ra cần có: dự báo giá trị chưa biết, chứng minh mệnh đề, tìm chuỗi hành động hay tìm phép gán hợp lệ.

## 11. Đánh giá min-conflicts như một thuật toán thực nghiệm

Local search có yếu tố ngẫu nhiên nên **một seed chạy nhanh chưa chứng minh cấu hình vượt trội**. Hãy so trên cùng nhóm bài toán và ngân sách.

### 11.1. Các chỉ số nên ghi

| Chỉ số | Cách diễn giải |
| --- | --- |
| **Tỷ lệ tìm nghiệm** | Số run trả nghiệm hợp lệ chia tổng số run trên ngân sách đã chốt. |
| **Số bước đến nghiệm** | Số lần đổi biến của những run thành công; cần nêu đây là thống kê **có điều kiện thành công**. |
| **Tổng số bước/độ trễ** | Tính cả run thất bại để không che chi phí của những trường hợp khó. |
| **Số lần restart** | Phản ánh mức phụ thuộc vào khởi tạo và quỹ đạo tìm kiếm. |
| **Xung đột còn lại khi hết ngân sách** | Giúp hiểu gần nghiệm đến đâu, nhưng không phải chứng cứ vô nghiệm. |
| **Bộ nhớ và CPU** | Dùng để so phương pháp trên điều kiện triển khai thực. |
| **Chất lượng mục tiêu mềm** | Chỉ đánh giá trong các nghiệm đã đạt toàn bộ hard constraints. |
| **Tỷ lệ lỗi / nghiệm giả** | Nghiệm phải được kiểm chứng bằng hàm kiểm tra ràng buộc độc lập. |

### 11.2. Thiết kế so sánh công bằng

1. Chọn trước **tập CSP/instance** cần đánh giá: mức khó, số biến, mật độ ràng buộc, miền giá trị.
2. So baseline và biến thể **trên cùng instance**, cùng thời hạn hoặc cùng ngân sách được định nghĩa rõ.
3. Dùng **nhiều seed đã công bố**, ghi seed cho khởi tạo và mọi bước chọn ngẫu nhiên.
4. Đếm **số lần đánh giá ràng buộc** hoặc thời gian chạy bên cạnh số bước; hai thuật toán có cùng số bước nhưng khác chi phí mỗi bước.
5. Không chỉ báo cáo thời gian trên **những run thành công**. Khi có run thất bại, cần ghi số run bị dừng do ngân sách.
6. Phân tích theo loại bài toán, không chỉ điểm trung bình: CSP thưa, dày đặc, gần vô nghiệm hoặc có nhiều ràng buộc toàn cục có thể rất khác.
7. Nếu điều chỉnh $max\_steps$, số restart hay xác suất noise, dùng tập phát triển riêng; kết quả cuối cần đo trên **instance/seed được giữ riêng**.
8. Nếu cần đánh giá độ bất định, cân nhắc cấu trúc lặp theo **instance** và seed; nhiều seed của cùng một instance không tự động là nhiều bài toán độc lập.

### 11.3. Không nhầm seed và bảo đảm nghiệm

Seed giúp tái lập thứ tự thử trong môi trường và triển khai phù hợp. Hai seed khác nhau có thể cho nghiệm khác nhau hoặc số bước khác nhau. Nhưng:

- Nếu trạng thái đầu và quy tắc đều xác định, thay seed có thể không tạo khác biệt.
- Nếu tập instance chỉ có bài toán dễ, tỷ lệ thành công cao không bảo đảm kết quả tương tự với CSP mới.
- Không chọn một seed tốt nhất rồi dùng riêng kết quả đó để tuyên bố thuật toán «luôn nhanh».
- Một run thất bại vì hết $max\_steps$ hay $max\_restarts$ là **chưa tìm ra nghiệm trong ngân sách**, không phải chứng minh $F_{\min}>0$.

## 12. Những lỗi thường gặp khi triển khai

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Xem gán đầy đủ là nghiệm | Trả lịch có ràng buộc bị vi phạm | Kiểm tra **mọi** hard constraint trước khi trả FOUND. |
| Chọn biến bất kỳ dù không xung đột | Mất bước sửa lỗi đang tồn tại | Ưu tiên biến tham gia ràng buộc bị vi phạm. |
| Đếm mỗi cặp xung đột hai lần | Sai hàm mục tiêu, khó đối chiếu thống kê | Định nghĩa rõ đếm theo **ràng buộc** hay theo **biến**. |
| Tính score chỉ trên một ràng buộc | Bỏ qua xung đột khác do biến gây ra | Đánh giá **toàn bộ ràng buộc liên quan** đến biến. |
| Xử lý tie bằng giá trị đầu tiên mãi mãi | Có thể tạo quỹ đạo lặp, thiếu đa dạng | Random tie-breaking có seed và/hoặc cơ chế escape. |
| Không có giới hạn bước | Có thể chạy rất lâu trên plateau hoặc bài vô nghiệm | Đặt $max\_steps$, $max\_restarts$ và trạng thái UNKNOWN. |
| Trả UNSAT khi hết bước | Kết luận sai về tính khả thi | Chỉ trả UNKNOWN; dùng phương pháp chứng minh nếu cần. |
| Trộn hard và soft không có thứ tự ưu tiên | Có thể hy sinh an toàn để lấy điểm sở thích | Tách $H(a)$ và $P(a)$; chỉ tối ưu mềm khi bảo toàn hard. |
| Khởi tạo ngoài miền giá trị | Trạng thái không thuộc bài toán | Mỗi $a_i$ phải thuộc $D_i$ và thỏa ràng buộc bất biến của biểu diễn. |
| Cập nhật cache/bộ đếm sai sau một move | Score xung đột không đồng bộ với gán hiện tại | Kiểm tra lại bằng hàm đếm đầy đủ trên ví dụ nhỏ. |
| Chỉ xem thành công với một seed | Dễ đánh giá quá lạc quan | Thử nhiều seed, nhiều instance, báo cáo tỷ lệ thành công. |
| So hai cách cài đặt bằng số bước mà bỏ thời gian | Chi phí mỗi bước có thể khác nhiều | Ghi cả thời gian, số đánh giá và chi phí bộ nhớ. |

## 13. Bài tập tự kiểm tra

### Bài tập 1: Xác định CSP

Có ba nhân viên $P,Q,R$ và hai ca $S_1,S_2$. Mỗi nhân viên cần nhận đúng một ca. Yêu cầu **$P$ không cùng ca với $Q$**, **$Q$ không cùng ca với $R$**. Không có yêu cầu $P$ và $R$ phải khác ca.

**Câu hỏi:** Viết biến, miền và ràng buộc. Đề xuất một nghiệm.

**Tự đối chiếu:** Biến là $P,Q,R$, mỗi miền $\{S_1,S_2\}$; hai ràng buộc $P\ne Q$, $Q\ne R$. Một nghiệm là $(P,Q,R)=(S_1,S_2,S_1)$. Bài này có nghiệm dù chỉ có hai ca, vì **không tồn tại** ràng buộc $P\ne R$.

### Bài tập 2: Đếm đúng tổng vi phạm

Vẫn xét xếp ba buổi học $A,B,C$ với ba ràng buộc đôi một khác khung và gán $(T_1,T_1,T_1)$.

**Câu hỏi:** Có bao nhiêu ràng buộc vi phạm? Có bao nhiêu biến đang xung đột?

**Tự đối chiếu:** Có **3 ràng buộc** vi phạm. Cả **3 biến** đều tham gia ít nhất một ràng buộc vi phạm. Ở trường hợp này hai con số tình cờ bằng nhau; điều đó không đúng trong mọi phép gán.

### Bài tập 3: Chọn bước min-conflicts

Từ gán $(A,B,C)=(T_2,T_1,T_1)$ với ràng buộc $A\ne B$, $B\ne C$, $A\ne C$, thuật toán chọn biến $B$.

**Câu hỏi:** Chọn giá trị nào của $B$ để giảm $F$ về 0?

**Tự đối chiếu:** Chọn $B=T_3$. Khi đó cả ba biến nhận ba khung khác nhau, nên $F=0$.

### Bài tập 4: Truy vết N-Queens

Cho bốn quân hậu với biểu diễn theo cột $a=[1,3,0,0]$.

**Câu hỏi:** Có bao nhiêu cặp hậu xung đột? Nếu chọn biến ở cột 3, hàng nào có ít xung đột nhất?

**Tự đối chiếu:** Có **một cặp** xung đột: cột 2 và 3 cùng hàng 0. Thử các hàng cho cột 3 có điểm lần lượt $1,3,0,1$. Chọn hàng **2**, được $[1,3,0,2]$ là nghiệm hợp lệ.

### Bài tập 5: Local minimum có phải là vô nghiệm?

Thuật toán tìm kiếm cục bộ chạy hết 1.000 bước với lời gán tốt nhất còn **2 ràng buộc vi phạm**.

**Câu hỏi:** Có thể kết luận CSP vô nghiệm không?

**Tự đối chiếu:** Không. Kết quả đúng là **chưa tìm thấy nghiệm trong ngân sách đã cấp**. Cần thử chiến lược thoát bẫy/restart hoặc dùng một bộ giải đầy đủ nếu cần chứng minh vô nghiệm.

### Bài tập 6: Tính ngân sách

Min-conflicts chạy $max\_steps=500$ bước mỗi lần khởi tạo và $max\_restarts=20$ lần, tính cả lần đầu.

**Câu hỏi:** Số bước đổi biến tối đa là bao nhiêu?

**Tự đối chiếu:** $500\times20=\boxed{10\,000}$ lần đổi. Thuật toán có thể dừng sớm hơn khi có nghiệm; các lần kiểm tra trạng thái và đánh giá xung đột không được tính vào số **bước đổi biến** này.

### Bài tập 7: Hard và soft constraints

Một lịch phân công không trùng giờ nhưng có một nhân viên bị xếp ca ngoài sở thích. Một lịch khác đúng tất cả sở thích nhưng có hai ca trùng giờ cùng một nhân viên.

**Câu hỏi:** Lịch nào hợp lệ nếu «không trùng giờ» là hard constraint?

**Tự đối chiếu:** Lịch **không trùng giờ** là hợp lệ về hard constraints dù chưa tối ưu sở thích. Lịch còn lại **không hợp lệ**. Chỉ so điểm sở thích sau khi đã bảo đảm hard constraints.

### Bài tập 8: So sánh hai biến thể

Biến thể A chạy 100 bước với thời gian 5 ms, biến thể B chạy 60 bước với thời gian 15 ms trên cùng instance. Cả hai tìm được nghiệm.

**Câu hỏi:** Có đủ cơ sở kết luận B hiệu quả hơn vì dùng ít bước hơn không?

**Tự đối chiếu:** Chưa. B có ít bước đổi biến hơn nhưng mỗi bước có thể tốn nhiều phép đánh giá, nên **thời gian tổng lớn hơn** trong ví dụ. Muốn kết luận phù hợp, cần xét tiêu chí ứng dụng, chi phí CPU, nhiều instance, nhiều seed, tỷ lệ thành công và giới hạn tài nguyên.

## 14. Checklist trước khi dùng min-conflicts cho một bài toán

- [ ] Đã xác định rõ biến $X_i$, miền $D_i$ và mọi hard constraint.
- [ ] Mỗi trạng thái trong tìm kiếm là một phép gán đầy đủ, các giá trị luôn thuộc miền.
- [ ] Hàm $F(a)$ đếm vi phạm đúng **một lần mỗi ràng buộc**, theo định nghĩa nhất quán.
- [ ] Phép di chuyển cục bộ không phá những bất biến quan trọng của biểu diễn.
- [ ] Mỗi bước chọn **biến đang xung đột** và thử đủ các giá trị hợp lệ của biến đó.
- [ ] Có quy tắc phá hòa, seed, số bước tối đa và số lần restart rõ ràng.
- [ ] Nếu hết ngân sách, hệ thống báo **UNKNOWN/không tìm thấy**, không báo vô nghiệm.
- [ ] Nghiệm được **kiểm tra lại toàn bộ hard constraints** trước khi sử dụng.
- [ ] Nếu có ưu tiên mềm, đã phân tách mục tiêu mềm và các điều kiện bắt buộc.
- [ ] Đánh giá trên nhiều seed và nhiều instance, ghi tỷ lệ thành công cùng chi phí.
- [ ] Nếu cần chứng minh vô nghiệm hoặc nghiệm tối ưu, đã chọn phương pháp bổ sung phù hợp.

## Ghi nhớ

**Local search** tìm kiếm trong không gian các phép gán đầy đủ, dùng những thay đổi nhỏ để giảm một hàm đánh giá. **Min-conflicts** chọn biến đang tham gia ràng buộc vi phạm rồi gán lại giá trị khiến **ít ràng buộc liên quan bị vi phạm nhất**. Thao tác này có thể đưa thuật toán đến nghiệm nhanh mà không cần xây dựng cây tìm kiếm đầy đủ.

Min-conflicts là phương pháp tìm nghiệm **không đầy đủ** trong ngân sách hữu hạn: nó có thể mắc kẹt ở cực tiểu cục bộ hoặc vùng bằng điểm, nên thường kết hợp phá hòa ngẫu nhiên và khởi tạo lại. Mọi kết quả thành công phải được kiểm tra bằng tất cả hard constraints; mọi kết quả hết ngân sách phải được báo là **chưa tìm thấy nghiệm**, không phải chứng minh **vô nghiệm**.

Tư duy này có thể áp dụng cho xếp lịch, phân ca, bố trí tài nguyên và nhiều CSP khác. Khi đánh giá để đưa vào thực tế, hãy so sánh các phương pháp trên cùng dữ liệu bài toán, nhiều seed và ngân sách công bằng, đồng thời phân biệt rõ **tìm một nghiệm hợp lệ** với **tìm nghiệm tối ưu theo một mục tiêu bổ sung**.

