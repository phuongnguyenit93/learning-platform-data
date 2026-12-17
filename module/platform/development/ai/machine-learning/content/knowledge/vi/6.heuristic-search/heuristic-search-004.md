# Admissibility, consistency và điều kiện bảo đảm nghiệm tối ưu

## Mục tiêu học tập

Bài học thuộc chương **Tìm kiếm heuristic** của module **AI_MACHINE_LEARNING**. Trong module này, người học chuyển bài toán thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**, sau đó lựa chọn cách biểu diễn, đánh giá và so sánh giải pháp. Với các bài toán như tìm đường, lập kế hoạch hành động hoặc giải câu đố trạng thái, thuật toán tìm kiếm có thể dùng heuristic để ưu tiên phương án hứa hẹn thay vì huấn luyện mô hình dự báo.

Sau bài học, bạn có thể:

1. Mô tả được chi phí đường đi $g(n)$, ước lượng heuristic $h(n)$, giá trị ưu tiên $f(n)=g(n)+h(n)$ và chi phí tối ưu còn lại $h^*(n)$.
2. Phân biệt **admissibility** (heuristic không ước lượng quá chi phí tối ưu còn lại) và **consistency/monotonicity** (heuristic tuân thủ bất đẳng thức tam giác theo từng cạnh).
3. Giải thích vì sao consistency kéo theo admissibility trong những giả định chuẩn, nhưng chiều ngược lại **không đúng**.
4. Nêu chính xác điều kiện để A* dạng **tree search** hoặc **graph search** bảo đảm trả về nghiệm tối ưu.
5. Phân tích tình huống một heuristic admissible nhưng inconsistent khiến A* dùng CLOSED mà **không mở lại trạng thái** trả nghiệm kém tối ưu.
6. Áp dụng quy trình kiểm tra heuristic và triển khai tìm kiếm có cập nhật chi phí, xử lý bản ghi cũ và tái mở trạng thái khi cần.

**Thông điệp cốt lõi:** Heuristic tốt có thể giảm số trạng thái phải duyệt. Tuy nhiên, **chất lượng heuristic** và **cách quản lý trạng thái đã thăm** cùng quyết định liệu lời hứa «nghiệm tối ưu» có thực sự đúng hay không.

## 1. Mô hình hóa bài toán tìm kiếm

Giả sử một robot di chuyển qua các điểm nối có chi phí (thời gian, năng lượng hoặc độ dài đường đi). Ta biểu diễn bài toán bằng đồ thị có trọng số:

- $V$: tập **trạng thái**; một đỉnh có thể mô tả vị trí robot, cấu hình thiết bị hoặc tiến độ một kế hoạch.
- $E$: tập **hành động/chuyển trạng thái**; cạnh có hướng $(u,v)$ cho phép đi từ $u$ đến $v$.
- $c(u,v)$: **chi phí bước chuyển** từ $u$ sang $v$.
- $s$: **trạng thái ban đầu**.
- $G\subseteq V$: tập **trạng thái đích**; bài toán có thể có một hoặc nhiều đích.

Một đường đi $P=(s,v_1,\ldots,g)$, với $g\in G$, có tổng chi phí:

\[
C(P)=\sum_{(u,v)\in P}c(u,v).
\]

Mục tiêu là tìm $P^*$ có tổng chi phí nhỏ nhất trong các đường đi hợp lệ từ $s$ đến một đích:

\[
C^*=\min_{P:\,s\leadsto G}C(P).
\]

Trong bài này, khi bàn về bảo đảm của A* chuẩn, ta giả định **chi phí cạnh không âm**. Các điều kiện cần thêm về tính hữu hạn và sự kết thúc được nêu ở phần 5. Tìm kiếm đường đi tối ưu khác với tối ưu hóa tham số mô hình học máy: A* chứng minh tính chất của **đường đi trong một không gian trạng thái đã xác định**, không tự chứng minh mô hình thế giới hay chi phí nghiệp vụ là chính xác.

### Bốn đại lượng phải phân biệt

| Ký hiệu | Ý nghĩa | Biết bằng cách nào? |
| --- | --- | --- |
| $g(n)$ | Chi phí đường đi **đang được ghi nhận** từ $s$ tới $n$ | Cộng chi phí cạnh trên đường đã phát hiện; có thể được cải thiện sau. |
| $g^*(n)$ | Chi phí **nhỏ nhất thật sự** từ $s$ đến $n$ | Chưa chắc biết trước; bằng $g(n)$ khi đã chứng minh tìm được đường tối ưu tới $n$. |
| $h(n)$ | Ước lượng chi phí còn lại từ $n$ đến một đích | Được thiết kế từ kiến thức bài toán hoặc suy ra bằng phương pháp phù hợp. |
| $h^*(n)$ | Chi phí **nhỏ nhất thật sự còn lại** từ $n$ đến một đích | Đại lượng chuẩn dùng để đánh giá heuristic; có thể khó tính. |

Thuật toán A* dùng:

\[
f(n)=g(n)+h(n).
\]

Ở đây, $f(n)$ là **ước lượng tổng chi phí đi qua trạng thái $n$**, không phải chi phí thực của một đường đi đã hoàn chỉnh. A* ưu tiên lấy phần tử có $f$ nhỏ nhất từ **OPEN** (hàng đợi ưu tiên), sau đó mở rộng các trạng thái kế tiếp.

- **OPEN:** các trạng thái/đường đi đã được phát hiện nhưng còn chờ xét.
- **CLOSED:** những trạng thái đã được mở rộng, nếu cách triển khai có dùng tập CLOSED.
- **Expand/mở rộng:** lấy một trạng thái ra xử lý và sinh các trạng thái kế tiếp.
- **Reopen/mở lại:** cho phép mở rộng lại một trạng thái đã xử lý khi tìm được đường đến đó rẻ hơn.

Một trạng thái có thể đến được từ nhiều đường đi. Khi đó, việc gắn **một** $g(n)$ cho trạng thái phải đi kèm quy tắc cập nhật nếu tìm được chi phí tốt hơn.

## 2. Admissibility: heuristic không ước lượng quá chi phí tối ưu

### 2.1. Định nghĩa

Một heuristic $h$ được gọi là **admissible** nếu, với mọi trạng thái liên quan có đường đến đích:

\[
0\le h(n)\le h^*(n),
\qquad h(g)=0\ \text{với mọi }g\in G.
\]

Đây là quy ước thường dùng với chi phí cạnh không âm. Nội dung quyết định là **không vượt quá chi phí còn lại tối ưu**. Trong các phát biểu tổng quát hơn, heuristic có thể nhận giá trị âm; bài này sử dụng $h\ge0$ để giữ điều kiện và lập luận rõ ràng.

Ví dụ, nếu chi phí tối ưu còn lại là $10$:

| $h(n)$ | Admissible tại $n$? | Diễn giải |
| ---: | --- | --- |
| $0$ | Có | Không cung cấp thông tin, nhưng là cận dưới hợp lệ. |
| $6$ | Có | Ước lượng thấp hơn chi phí thật. |
| $10$ | Có | Ước lượng chính xác tại trạng thái đó. |
| $12$ | Không | Ước lượng quá mức; không còn là cận dưới. |

Một heuristic admissible chỉ đưa ra **cận dưới**: nếu $g(n)=7$, $h(n)=6$ thì mọi đường hoàn chỉnh đi qua đường đã chọn đến $n$ phải tốn ít nhất $13$ theo những giả định nói trên. Điều đó không khẳng định chắc chắn tồn tại một đường hoàn chỉnh có chi phí đúng $13$.

### 2.2. Vì sao cần cận dưới?

Giả sử OPEN vẫn còn một trạng thái $n$ thuộc đường đi tối ưu. Khi A* chưa đi đến đích, cận dưới cho đường qua $n$ giúp ta biết **chưa thể bỏ qua** ứng viên này chỉ vì đã tìm ra một đường đích khác.

Nếu $n$ nằm trên một đường tối ưu $P^*$ và $g(n)$ đúng bằng chi phí đoạn đầu của $P^*$, thì:

\[
f(n)=g(n)+h(n)
\le g(n)+h^*(n)=C^*.
\]

Trong khi đó, với một trạng thái đích $g$, vì $h(g)=0$:

\[
f(g)=g(g)=C(P_g).
\]

Đây là trực giác cốt lõi của chứng minh tối ưu cho A*: nếu đường đích vừa được lấy ra đắt hơn $C^*$, phải còn một ứng viên trên đường tối ưu có độ ưu tiên tốt hơn. Chứng minh đầy đủ còn phụ thuộc vào việc thuật toán **giữ được ứng viên đó trong OPEN hoặc xử lý đúng trạng thái tương đương**.

### 2.3. Một số cách tạo heuristic admissible

**Heuristic bằng 0.** Nếu chi phí không âm, $h(n)=0$ ở mọi trạng thái luôn admissible. Khi đó A* ưu tiên theo $g(n)$, tương ứng tìm kiếm chi phí đồng nhất (*uniform-cost search*), gần với Dijkstra khi xét đồ thị có trọng số không âm. Bảo đảm có thể còn, nhưng không nhận được lợi ích định hướng từ heuristic.

**Bài toán nới lỏng (relaxed problem).** Bỏ bớt một số ràng buộc để việc đi đến đích **không thể khó/đắt hơn** bài toán gốc. Chi phí tối ưu của bài toán nới lỏng sẽ là cận dưới cho chi phí thực.

**Khoảng cách hình học.** Nếu robot trên lưới chỉ đi ngang/dọc, mỗi bước có chi phí ít nhất $1$, không có dịch chuyển đặc biệt, khoảng cách Manhattan:

\[
h(x,y)=|x-x_g|+|y-y_g|
\]

không lớn hơn số bước cần đi thật sự, ngay cả khi có chướng ngại vật. Nếu được phép đi chéo với chi phí thấp, kết luận phải xét lại.

**Kết hợp nhiều cận dưới.** Nếu $h_1$ và $h_2$ đều admissible, thì:

\[
h(n)=\max(h_1(n),h_2(n))
\]

vẫn admissible, vì cả hai đều không vượt $h^*(n)$. Ngược lại, **cộng trực tiếp** hai cận dưới có thể đếm trùng chi phí và không còn admissible. Chỉ cộng khi có chứng minh phân chia chi phí phù hợp, chẳng hạn trong một số heuristic cộng gộp trên các tập đặc trưng tách biệt.

Admissibility là thuộc tính của **heuristic đối với đúng đồ thị, tập đích và chi phí đang sử dụng**. Đổi mô hình chuyển trạng thái hoặc đơn vị chi phí có thể làm heuristic từng hợp lệ trở nên không hợp lệ.

## 3. Consistency: điều kiện nhất quán dọc theo từng cạnh

### 3.1. Định nghĩa

Một heuristic được gọi là **consistent** (còn gọi là **monotone**) nếu:

\[
h(u)\le c(u,v)+h(v)
\]

với **mọi cạnh hợp lệ có hướng $(u,v)$**, và $h(g)=0$ với mọi trạng thái đích $g$.

Ý nghĩa trực quan: ước lượng chi phí còn lại tại $u$ không được lớn hơn **chi phí đi ngay sang $v$ cộng ước lượng còn lại tại $v$**.

Đây chính là dạng **bất đẳng thức tam giác**, trong đó chi phí thật của một bước chuyển đóng vai trò «độ dài cạnh». Việc phải kiểm tra theo **chiều của cạnh** rất quan trọng: nếu đồ thị có hướng, điều kiện cho $u\to v$ không thay thế điều kiện cho $v\to u$ khi cạnh ngược tồn tại.

### 3.2. Consistency kéo theo admissibility

Lấy một đường từ $n=n_0$ đến đích $n_k=g$:

\[
n_0\rightarrow n_1\rightarrow\cdots\rightarrow n_k.
\]

Từ consistency:

\[
h(n_0)\le c(n_0,n_1)+h(n_1),
\]

\[
h(n_1)\le c(n_1,n_2)+h(n_2),
\]

và tương tự cho các bước tiếp. Cộng các bất đẳng thức, các hạng $h(n_i)$ ở giữa triệt tiêu:

\[
h(n_0)\le
\sum_{i=0}^{k-1}c(n_i,n_{i+1})+h(g)
=\sum_{i=0}^{k-1}c(n_i,n_{i+1}).
\]

Vì đúng với **mọi đường** từ $n$ đến đích, nó cũng đúng với đường rẻ nhất:

\[
\boxed{h(n)\le h^*(n)}.
\]

Do đó, dưới giả định $h(g)=0$ và đồ thị/chi phí như đã xác định, **consistent $\Rightarrow$ admissible**. Nếu dùng quy ước heuristic không âm, cả hai điều kiện trên cùng được kiểm tra. Chiều ngược lại **không đúng**: một heuristic có thể là cận dưới ở từng trạng thái nhưng thay đổi quá mạnh giữa hai trạng thái kề nhau.

### 3.3. Consistency làm $f$ không giảm dọc một đường đi

Giả sử $v$ được sinh từ $u$ trên cùng đường đang xét, nên:

\[
g(v)=g(u)+c(u,v).
\]

Khi $h$ consistent:

\[
\begin{aligned}
f(v)
&=g(u)+c(u,v)+h(v)\\
&\ge g(u)+h(u)=f(u).
\end{aligned}
\]

Vì vậy, **$f$ không giảm dọc theo từng đường sinh trạng thái**. Điều này giúp A* dạng graph search: khi trạng thái có $f$ nhỏ nhất được lấy ra, dưới các điều kiện chuẩn, đường dẫn đến nó đã có chi phí tối ưu và không cần mở lại về sau.

**Không hiểu sai:** «$f$ không giảm dọc một đường» không có nghĩa là mọi trạng thái trong đồ thị có thể sắp theo cùng một quan hệ $f$ toàn cục, hay hai trạng thái từ hai nhánh khác nhau phải có $f$ tăng theo một thứ tự cụ thể.

### 3.4. Ví dụ heuristic consistent

Đồ thị sau có chi phí theo cạnh:

```mermaid
flowchart LR
    S((S)) -- "1" --> B((B))
    S -- "3" --> A((A))
    B -- "1" --> A
    A -- "3" --> G((G))
    B -- "9" --> G
```

Chi phí tối ưu còn lại:

| Trạng thái | Đường tối ưu đến G | $h^*(n)$ |
| --- | --- | ---: |
| $G$ | Đã ở đích | $0$ |
| $A$ | $A\to G$ | $3$ |
| $B$ | $B\to A\to G$ | $1+3=4$ |
| $S$ | $S\to B\to A\to G$ | $1+1+3=5$ |

Lấy $h=h^*$:

\[
h(S)=5,\quad h(B)=4,\quad h(A)=3,\quad h(G)=0.
\]

Kiểm tra từng cạnh, chẳng hạn:

- $S\to A$: $5\le3+3=6$.
- $S\to B$: $5\le1+4=5$.
- $B\to A$: $4\le1+3=4$.
- $A\to G$: $3\le3+0=3$.
- $B\to G$: $4\le9+0=9$.

Tất cả đều đúng, nên $h$ consistent và admissible. Đây là ví dụ dùng khoảng cách thật để kiểm chứng định nghĩa; trong bài toán lớn, việc tính trước chính xác $h^*$ có thể tốn công gần bằng giải bài toán ban đầu.

## 4. Admissible nhưng inconsistent: vì sao phải quan tâm?

Giữ **nguyên đồ thị** trong phần 3.4 nhưng chọn heuristic khác:

\[
h(S)=4,\quad h(B)=4,\quad h(A)=0,\quad h(G)=0.
\]

So với $h^*$:

| Trạng thái | $h(n)$ | $h^*(n)$ | $h(n)\le h^*(n)$? |
| --- | ---: | ---: | --- |
| $S$ | $4$ | $5$ | Có |
| $A$ | $0$ | $3$ | Có |
| $B$ | $4$ | $4$ | Có |
| $G$ | $0$ | $0$ | Có |

Heuristic **admissible** vì ở đâu cũng không vượt chi phí tối ưu còn lại. Nhưng nó **inconsistent** trên ít nhất hai cạnh:

\[
S\to A:\quad h(S)=4>3+0,
\]

\[
B\to A:\quad h(B)=4>1+0.
\]

Sự giảm đột ngột từ $h(B)=4$ xuống $h(A)=0$ khiến $f$ có thể giảm khi đi qua cạnh $B\to A$.

### 4.1. Dùng CLOSED và không mở lại: có thể trả đường đắt hơn

Xét A* graph search lấy đỉnh có $f$ nhỏ nhất; khi đã đưa đỉnh vào CLOSED, phiên bản **không reopen** sẽ không cho một đường tốt hơn đi vào đỉnh đó nữa.

| Lượt | Đỉnh được lấy ra | $g$ | $h$ | $f=g+h$ | Hành động |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | $S$ | $0$ | $4$ | $4$ | Sinh $A$ có $g=3,f=3$ và $B$ có $g=1,f=5$. |
| 2 | $A$ | $3$ | $0$ | $3$ | Đưa $A$ vào CLOSED; sinh $G$ có $g=6,f=6$. |
| 3 | $B$ | $1$ | $4$ | $5$ | Tìm thấy đường **tốt hơn** đến $A$: $g=2$, nhưng bỏ qua vì $A$ đã CLOSED. |
| 4 | $G$ | $6$ | $0$ | $6$ | Trả đường $S\to A\to G$, chi phí **6**. |

Nhưng đường tối ưu là:

\[
S\to B\to A\to G,
\qquad C^*=1+1+3=\boxed{5}.
\]

Dù heuristic admissible, **cách cấm mở lại trạng thái đã làm mất bảo đảm tối ưu**.

### 4.2. Cho phép reopen khi tìm được $g$ tốt hơn

Nếu ở lượt 3, khi xét cạnh $B\to A$, thuật toán cập nhật $g(A)$ từ $3$ xuống $2$ và **đưa $A$ trở lại OPEN**, ta có:

| Lượt tiếp | Trạng thái | $g$ | $f$ | Kết quả |
| ---: | --- | ---: | ---: | --- |
| 4 | $A$ (reopen) | $2$ | $2+0=2$ | Cập nhật $G$ từ $g=6$ xuống $g=5$. |
| 5 | $G$ | $5$ | $5$ | Lấy đích ra và trả chi phí **5**. |

Bản ghi cũ của $G$ với $g=6$ phải được loại bỏ hoặc bỏ qua khi được lấy ra từ hàng đợi ưu tiên.

**Kết luận từ ví dụ:** Trong A* graph search, admissibility **chưa đủ** để an toàn với cơ chế CLOSED không mở lại. Nếu heuristic inconsistent, cần cơ chế **cập nhật chi phí và reopen** để giữ bảo đảm tối ưu trong điều kiện của thuật toán.

## 5. Điều kiện bảo đảm A* tìm nghiệm tối ưu

Câu «A* luôn tìm nghiệm tối ưu nếu heuristic admissible» chỉ đúng khi đã chỉ rõ **biến thể A*** và các giả định về không gian tìm kiếm. Cần phân biệt:

### 5.1. A* dạng tree search

**Tree search** xem mỗi đường đi từ $s$ như một nút tìm kiếm riêng, dù hai đường khác nhau dẫn tới cùng trạng thái đồ thị. Khi một đường mới được sinh, nó không bị loại chỉ vì có đường khác từng dẫn tới cùng trạng thái.

Trong trường hợp chuẩn:

- Mọi chi phí cạnh đều **không âm**; để bảo đảm kết thúc trên cây tìm kiếm vô hạn thường giả định tồn tại $\varepsilon>0$ sao cho mỗi bước có chi phí **ít nhất** $\varepsilon$.
- Số nhánh tại mỗi nút là **hữu hạn** (hoặc có điều kiện phù hợp bảo đảm chỉ hữu hạn đường với chi phí bị chặn).
- Có lời giải với chi phí hữu hạn.
- $h$ **admissible**, $h(g)=0$ và theo quy ước ở đây $h\ge0$.
- OPEN luôn chọn nút có **$f=g+h$ nhỏ nhất**; thuật toán công nhận kết quả khi **lấy một đích ra khỏi OPEN**, không phải khi vừa sinh ra đích.

Dưới các điều kiện này, A* tree search **hoàn chỉnh** theo nghĩa sẽ tìm được nghiệm nếu tồn tại và **tối ưu** theo tổng chi phí.

**Vì sao?** Giả sử A* chuẩn bị lấy ra một đích có chi phí $C>C^*$. Vì tree search không loại một đường tối ưu chỉ do trùng trạng thái, vẫn có ít nhất một nút $n$ trên đường tối ưu trong OPEN. Với admissibility:

\[
f(n)=g(n)+h(n)\le C^*<C=f(\text{đích}).
\]

Như vậy A* không thể chọn đích có $f$ lớn hơn khi vẫn còn $n$ có $f$ nhỏ hơn. Mâu thuẫn; đích đầu tiên **được lấy ra** phải tối ưu.

**Ngoại lệ quan trọng:** Nếu cây có vô số bước chi phí $0$, A* có thể liên tục mở rộng vô số đường với cùng $f$ trước khi lấy đích ra; tính kết thúc không còn theo suy luận tiêu chuẩn dùng $\varepsilon>0$. Tree search cũng có thể tốn rất nhiều bộ nhớ vì một trạng thái có thể được sinh qua nhiều đường.

### 5.2. A* dạng graph search với CLOSED không reopen

Graph search ghi nhận các trạng thái đã mở rộng để tránh lặp. Nếu áp dụng chính sách **«đóng vĩnh viễn khi đã expand»**, ta thường yêu cầu:

1. Chi phí cạnh không âm.
2. $h$ **consistent** và $h(g)=0$.
3. OPEN được quản lý đúng theo $f$, có cập nhật đường đi tốt hơn **trước khi trạng thái bị đóng**.
4. Thuật toán dừng khi **lấy đích ra khỏi OPEN**; bài toán có điều kiện hữu hạn/kết thúc phù hợp.

Consistency bảo đảm khi một trạng thái được lấy ra để expand, $g$ của nó đã là chi phí tối ưu đến trạng thái ấy. Vì vậy, **đóng vĩnh viễn không mất đường tốt hơn**. Với đồ thị hữu hạn, mô hình chi phí không âm và xử lý duplicate đúng, A* graph search theo điều kiện này trả nghiệm tối ưu nếu đích tới được.

### 5.3. A* dạng graph search có cải thiện chi phí và reopen

Với heuristic **admissible nhưng có thể inconsistent**, graph search vẫn có thể tìm nghiệm tối ưu nếu:

- Với mỗi trạng thái, lưu chi phí tốt nhất đã thấy $best\_g(n)$.
- Khi phát hiện đường mới có $g_{\text{new}}(n)<best\_g(n)$, cập nhật chi phí và liên kết cha.
- Nếu trạng thái đã được mở rộng trước đó, **cho phép nó được mở rộng lại** theo chi phí mới (reopen).
- Bỏ qua các bản ghi hàng đợi đã lỗi thời.
- Kiểm tra đích **khi lấy ra hợp lệ từ OPEN**.

Trong điều kiện có kết thúc, chẳng hạn **đồ thị hữu hạn, cạnh không âm** và chỉ cập nhật khi $g$ giảm nghiêm ngặt, cơ chế này giữ tính tối ưu với heuristic admissible. Số lần mở rộng có thể tăng so với heuristic consistent.

Một cách triển khai không duy trì CLOSED cố định nhưng lưu $best\_g$ và cho phép đưa lại trạng thái vào heap khi có $g$ tốt hơn cũng thực hiện được ý tưởng reopen.

### 5.4. Vì sao phải đợi **pop đích**, không dừng lúc **generate đích**?

Ngay cả khi $h=0$ là admissible và consistent, dừng lúc sinh đích có thể sai.

Ví dụ:

- $S\to G$ có chi phí $10$.
- $S\to A$ có chi phí $1$.
- $A\to G$ có chi phí $1$.

Từ $S$, thuật toán có thể **sinh** $G$ theo đường chi phí $10$ trước khi mở rộng $A$. Nếu dừng ngay, kết quả là $10$ trong khi tối ưu là $2$. A* đúng phải để các ứng viên vào OPEN, mở rộng $A$ với $f=1$, cập nhật đường tới $G$ chi phí $2$ và chỉ trả về khi **lấy $G$ ra hợp lệ**.

### 5.5. Bảng điều kiện theo biến thể

| Biến thể | Heuristic đủ cho bảo đảm tối ưu | Cần quản lý thêm | Ghi chú |
| --- | --- | --- | --- |
| **A* tree search** | Admissible | Giữ các đường khác nhau; đợi pop đích | Cần điều kiện hoàn chỉnh/kết thúc; có thể lặp trạng thái nhiều lần. |
| **A* graph search, CLOSED vĩnh viễn** | Consistent (điều kiện đủ thông dụng) | Xử lý đường tốt hơn trước khi close; đợi pop đích | Không cần reopen trạng thái đã đóng dưới giả định chuẩn. |
| **A* graph search, có reopen** | Admissible | Cập nhật $best\_g$, reopen, bỏ bản ghi cũ; đợi pop đích | Có thể expand một trạng thái nhiều lần. |
| **Uniform-cost search / Dijkstra** | $h\equiv0$ | Chi phí cạnh không âm, quản lý chi phí tốt nhất | Trường hợp đặc biệt của A*. |
| **Greedy best-first** | Chỉ ưu tiên $h$ | Không dựa trên $g$ để cân nhắc chi phí đã đi | Nói chung không bảo đảm tối ưu. |
| **Weighted A*** | $f=g+w h$ với $w>1$ | Có điều kiện riêng tùy biến thể | Không giữ bảo đảm nghiệm tối ưu của A* chuẩn; một số biến thể có giới hạn tỷ lệ chi phí. |

**Điều kiện chưa được phép bỏ qua:** Sự tồn tại của đường đi, tính hữu hạn/tính kết thúc, việc sinh đầy đủ các hành động hợp lệ, chi phí đúng và quản lý OPEN đúng. Một heuristic tốt không sửa được bộ sinh láng giềng bỏ sót cạnh hoặc hàm chi phí không phản ánh yêu cầu thực tế.

## 6. Tạo và kiểm chứng heuristic trong bài toán thật

### 6.1. Lưới bốn hướng: Manhattan

Trong lưới có bốn hành động **lên, xuống, trái, phải**, mỗi bước giá $1$, đích ở $(x_g,y_g)$:

\[
h_{\mathrm{Manhattan}}(x,y)
=|x-x_g|+|y-y_g|.
\]

Với một bước ngang hoặc dọc, khoảng cách Manhattan đến đích thay đổi nhiều nhất $1$. Do đó:

\[
h(u)\le1+h(v).
\]

Heuristic này **consistent**; vì thế admissible. Chướng ngại vật chỉ có thể khiến đường phải đi vòng, không làm giảm chi phí tối thiểu dưới số bước ngang/dọc cần thiết. Chú ý nếu có dịch chuyển tức thời, bước nhảy dài hoặc cạnh rẻ bất thường, phải kiểm tra lại.

### 6.2. Lưới tám hướng: tránh chọn nhầm khoảng cách

Nếu cho phép đi chéo, cần xem **giá cạnh**:

- Đi ngang/dọc giá $1$, đi chéo giá $\sqrt2$: **Euclid thẳng** là cận dưới hợp lệ; với không có chướng ngại, khoảng cách *octile* chính xác:
  
  \[
  h_{\mathrm{octile}}
  =\max(\Delta x,\Delta y)
  +(\sqrt2-1)\min(\Delta x,\Delta y).
  \]

- Nếu cả bước chéo và bước ngang/dọc đều giá $1$, từ $(0,0)$ đến $(1,1)$ chỉ tốn $1$. Manhattan báo $2$ và Euclid báo $\sqrt2>1$: **cả hai đều overestimate**, không admissible cho mô hình này. Một cận dưới phù hợp cho lưới tám hướng đơn vị là:
  
  \[
  h_{\mathrm{Chebyshev}}=\max(\Delta x,\Delta y).
  \]

- Nếu chi phí phụ thuộc địa hình, trọng số, vận tốc hay rủi ro, phải bảo đảm heuristic dùng **cận dưới thực sự** của các chi phí chuyển. Không tự nhân khoảng cách với một «hệ số trung bình» rồi mặc định admissible.

### 6.3. Kỹ thuật kiểm chứng

Khi thiết kế heuristic mới, thực hiện các bước:

1. **Định nghĩa đồ thị và chi phí chính xác.** Bảo đảm trạng thái, hành động, tập đích và hướng cạnh phản ánh bài toán.
2. **Chứng minh cận dưới.** Dùng bài toán nới lỏng, bất đẳng thức hình học phù hợp hoặc phân chia chi phí được chứng minh.
3. **Chứng minh consistency theo từng cạnh** nếu muốn CLOSED vĩnh viễn. Phải xét tất cả loại cạnh, kể cả cạnh đặc biệt.
4. **Kiểm tra trên đồ thị nhỏ.** Tính $h^*(n)$ bằng thuật toán đường đi ngắn nhất thích hợp, chẳng hạn chạy Dijkstra trên đồ thị đảo chiều khi chi phí không âm, rồi so $h(n)\le h^*(n)$.
5. **Kiểm tra bất đẳng thức cục bộ.** Với mọi cạnh $u\to v$ trong tập thử, xác minh $h(u)\le c(u,v)+h(v)$ và $h(g)=0$.
6. **Đối chiếu bằng chứng và kiểm thử.** Một vài đồ thị thử giúp phát hiện sai sót nhưng **không chứng minh** điều kiện trên toàn bộ không gian trạng thái lớn. Dùng lập luận toán học khi cần bảo đảm.
7. **Đo hiệu quả.** So số trạng thái expand, kích thước OPEN lớn nhất, thời gian chạy, bộ nhớ và chi phí lời giải với $h=0$ hoặc heuristic baseline.

Nếu heuristic được **học từ dữ liệu** hoặc suy ra bằng mô hình học máy, dự đoán của nó không tự động là cận dưới. Sai số có thể gây overestimate. Muốn khẳng định admissibility/consistency cần bảo đảm toán học hoặc cơ chế tạo cận dưới có chứng minh; đánh giá trên tập dữ liệu chỉ cung cấp **bằng chứng thực nghiệm**, không bảo đảm tuyệt đối cho mọi trạng thái.

### 6.4. Heuristic nào «tốt hơn»?

Nếu $h_1,h_2$ đều admissible và $h_2(n)\ge h_1(n)$ với mọi $n$, ta nói $h_2$ **dominate** $h_1$: nó cung cấp cận dưới chặt hơn hoặc bằng ở mọi trạng thái.

Trong bối cảnh và cách xử lý hòa điểm phù hợp, một cận dưới chặt hơn thường giảm tìm kiếm không cần thiết. Tuy nhiên:

- Tính $h_2$ có thể tốn nhiều thời gian hơn, nên **thời gian thực tế** chưa chắc giảm.
- Với graph search và heuristic inconsistent, **reopen** và cách xử lý trạng thái có thể ảnh hưởng lớn đến số lượt expand.
- Các trạng thái có $f=C^*$ và cách phá hòa có thể khiến số lần mở rộng khác nhau giữa các triển khai.
- Heuristic càng gần $h^*$ càng hữu ích về mặt thông tin, nhưng tính $h^*$ chính xác có thể đắt như giải chính bài toán.

Khi so sánh các thuật toán tìm kiếm hay các heuristic, phải xác định cùng **đồ thị, chi phí, tập đích, quy tắc OPEN/CLOSED và điều kiện dừng**. Đây cũng là nguyên tắc chung của module AI_MACHINE_LEARNING: so sánh giải pháp trên điều kiện và thước đo nhất quán, phân tích sai khác thay vì chỉ nhìn một con số.

## 7. Ví dụ triển khai A* hỗ trợ reopen

Đoạn Python sau chỉ dùng thư viện chuẩn, mô phỏng đúng ví dụ số nguyên ở phần 4. Hàm **không dùng CLOSED vĩnh viễn**: mỗi khi tìm được $g$ tốt hơn, trạng thái được đưa lại vào heap. Bản ghi heap cũ bị bỏ qua bằng kiểm tra $g_{\text{snapshot}}$.

```python
from heapq import heappop, heappush
from itertools import count
from math import inf

graph = {
    "S": [("A", 3), ("B", 1)],
    "A": [("G", 3)],
    "B": [("A", 1), ("G", 9)],
    "G": [],
}

# Admissible nhung inconsistent (xem phan 4).
heuristic = {"S": 4, "A": 0, "B": 4, "G": 0}


def astar_with_reopen(graph, start, goal, h):
    # Moi cung phai co chi phi khong am; h duoc gia dinh
    # admissible, h(goal) = 0. Khong chung minh bang code nay.
    sequence = count()
    best_g = {start: 0}
    parent = {}
    open_heap = []
    heappush(open_heap, (h[start], next(sequence), start, 0))

    while open_heap:
        _, _, current, g_snapshot = heappop(open_heap)

        # Ban ghi cu khong con phan anh duong tot nhat.
        if g_snapshot != best_g[current]:
            continue

        # Dung luc lay dich hop le ra khoi OPEN.
        if current == goal:
            path = [current]
            while current in parent:
                current = parent[current]
                path.append(current)
            path.reverse()
            return path, g_snapshot

        for neighbor, cost in graph[current]:
            if cost < 0:
                raise ValueError("A* example requires nonnegative edges")

            candidate_g = g_snapshot + cost
            if candidate_g < best_g.get(neighbor, inf):
                best_g[neighbor] = candidate_g
                parent[neighbor] = current
                heappush(
                    open_heap,
                    (
                        candidate_g + h[neighbor],
                        next(sequence),
                        neighbor,
                        candidate_g,
                    ),
                )

    return None  # Khong tim thay duong di den dich.


result = astar_with_reopen(graph, "S", "G", heuristic)
print(result)
# (['S', 'B', 'A', 'G'], 5)
```

**Điểm cần hiểu trong mã:**

- $best\_g$ lưu chi phí tốt nhất đến từng trạng thái đã phát hiện; điều kiện **$candidate\_g<best\_g$** tránh đưa lại đường đi bằng hoặc tệ hơn, và ngăn vòng lặp cập nhật vô ích trên chu trình có chi phí $0$.
- Không có lệnh «nếu đã CLOSED thì bỏ qua». Khi $A$ từng mở rộng ở $g=3$ và sau đó được tìm qua $B$ với $g=2$, heap sẽ nhận bản ghi mới cho $A$.
- Mỗi bản ghi heap chứa $g_{\text{snapshot}}$; khi popped, nếu khác $best\_g$ hiện hành thì đó là bản ghi lỗi thời. Ví dụ dùng **chi phí nguyên**, nên so sánh bằng trực tiếp là phù hợp; với số thực cần xem xét ổn định số và tiêu chuẩn so sánh hợp lý.
- Trường đếm `sequence` làm tiêu chí phá hòa, nên Python không phải so hai đối tượng trạng thái không có quan hệ thứ tự khi $f$ bằng nhau.
- Hàm giả định $h$ đã được chứng minh/kiểm tra theo bài toán và có đủ khóa cho các đỉnh. Nó không tự phát hiện heuristic inadmissible hoặc inconsistent.
- Ví dụ tìm một đích $G$ đã biết. Với **nhiều trạng thái đích**, cần sửa điều kiện dừng và bảo đảm heuristic bằng $0$ ở **mọi** đích.
- Với đồ thị lớn, có thể theo dõi số lượt expand, đỉnh được reopen và kích thước OPEN. Đó là những chỉ số hiệu năng; tính tối ưu vẫn phụ thuộc các giả định thuật toán.

**Lưu ý về đường đi cha:** Khi cập nhật $best\_g(n)$, phải cập nhật liên kết cha cùng lúc. Nếu chỉ sửa chi phí rồi quên sửa cha, giá trị tổng chi phí được trả về có thể không khớp với đường đi dựng lại. Mã ví dụ dùng chi phí không âm và chỉ cập nhật khi giảm nghiêm ngặt; dữ liệu động có thể thay đổi trong lúc tìm kiếm sẽ cần giao thức khác.

### Khi so sánh với phiên bản không reopen

Nếu sửa chương trình để dùng tập `closed` và bỏ qua mọi cải thiện tới đỉnh đã nằm trong tập đó, với heuristic inconsistent trong ví dụ, kết quả có thể là:

```text
Khong reopen: S -> A -> G, chi phi 6  (khong toi uu)
Co reopen:    S -> B -> A -> G, chi phi 5 (toi uu)
```

Mô tả này là kết quả có thể suy ra trực tiếp từ thứ tự OPEN ở phần 4, không phải kết quả đo trên máy của người học.

## 8. Phân biệt bảo đảm toán học với kết quả thực nghiệm

Một đồ thị lý thuyết có thể thỏa mọi điều kiện của A* nhưng hệ thống thực vẫn sai vì **mô hình bài toán**:

- Chi phí thời gian của một tuyến đường thay đổi theo giờ, trong khi thuật toán giả định chi phí cố định.
- Các hành động hợp lệ bị bỏ sót, khiến «tối ưu» chỉ đúng trong đồ thị không đầy đủ.
- Đích được nhận diện sai, hoặc $h(g)\ne0$.
- Chi phí âm hoặc phép chuyển đặc biệt không được tính trong heuristic.
- Dữ liệu giá cạnh, vị trí, ràng buộc bị sai hoặc cũ.
- Tài nguyên bị giới hạn: dừng sau 10.000 trạng thái, dừng theo thời gian hoặc trả ngay lời giải đầu tiên **không đồng nghĩa** thuật toán đã chứng minh nghiệm tối ưu.

Một quy trình so sánh nên ghi rõ:

| Nội dung | Bằng chứng có thể dùng |
| --- | --- |
| **Admissibility** | Chứng minh bằng cận dưới hoặc nới lỏng bài toán; kiểm tra minh họa trên đồ thị nhỏ. |
| **Consistency** | Chứng minh bất đẳng thức cho tất cả các loại cạnh và $h(g)=0$. |
| **Tính tối ưu của A*** | Phát biểu biến thể, xử lý CLOSED/reopen, giả định chi phí, điều kiện kết thúc và thời điểm kiểm tra đích. |
| **Tính đúng của mô hình nghiệp vụ** | Rà soát biểu diễn trạng thái, hành động, chi phí và ràng buộc với người có chuyên môn. |
| **Hiệu năng thực tế** | Benchmark cùng điều kiện về số trạng thái expand, thời gian, bộ nhớ và chi phí đường đi. |
| **Khả năng áp dụng** | Quan sát thay đổi dữ liệu, yêu cầu thời gian đáp ứng, khả năng tính heuristic và phương án khi vượt giới hạn. |

Ở những dự án có cả **học máy** và **tìm kiếm**, mô hình ML có thể học cách ước lượng chi phí còn lại. Nhưng một heuristic dự đoán tốt trên dữ liệu kiểm tra chưa được chứng minh admissible; muốn A* có bảo đảm tối ưu thì phải chứng minh được cận dưới hoặc thay đổi mục tiêu thành tìm kiếm gần tối ưu với giới hạn được định nghĩa phù hợp.

## 9. Bài tập tự luyện

Làm từng bài trước, sau đó xem phần **Tự đối chiếu**. Trong mọi bài, mặc định chi phí cạnh không âm, $h(g)=0$ và tìm đường từ trạng thái bắt đầu đến đích.

### Bài 1. Phân loại heuristic

Biết các chi phí còn lại tối ưu của bốn trạng thái lần lượt là:

\[
h^*(S)=8,\quad h^*(A)=5,\quad h^*(B)=3,\quad h^*(G)=0.
\]

Xét hai heuristic:

- $h_1(S)=7,\;h_1(A)=5,\;h_1(B)=2,\;h_1(G)=0$.
- $h_2(S)=8,\;h_2(A)=6,\;h_2(B)=1,\;h_2(G)=0$.

**Hỏi:** Heuristic nào admissible? Có thể kết luận heuristic admissible đó consistent chỉ từ bảng $h^*$ không?

**Tự đối chiếu:** $h_1$ admissible vì không vượt $h^*$ ở trạng thái nào; $h_2$ không admissible vì $h_2(A)=6>5$. Chưa thể kết luận $h_1$ consistent nếu chưa biết **các cạnh và chi phí cạnh** để kiểm tra $h(u)\le c(u,v)+h(v)$.

### Bài 2. Kiểm tra bất đẳng thức trên cạnh

Có cạnh $X\to Y$ chi phí $2$, với $h(X)=6$ và $h(Y)=3$.

**Hỏi:** Consistency có được thỏa trên cạnh này không? Có suy ra heuristic không admissible được không?

**Tự đối chiếu:** Không consistent trên cạnh vì $6>2+3=5$. Nhưng **không suy ra được** heuristic không admissible: $h(X)$ và $h(Y)$ vẫn có thể thấp hơn chi phí tối ưu còn lại của từng trạng thái. Admissibility là điều kiện toàn cục theo $h^*$; consistency kiểm tra cục bộ theo cạnh.

### Bài 3. Tự mô phỏng A*

Cho đồ thị:

- $S\to A$ chi phí $3$; $S\to B$ chi phí $1$.
- $B\to A$ chi phí $1$; $B\to G$ chi phí $9$.
- $A\to G$ chi phí $3$.

Heuristic $h(S)=4,h(A)=0,h(B)=4,h(G)=0$.

**Hỏi:** Hãy ghi $g,h,f$ của các trạng thái được pop; đường trả về khi không reopen và khi có reopen là gì?

**Tự đối chiếu:** Từ $S$ sinh $A$ với $(3,0,3)$, $B$ với $(1,4,5)$. Pop $A$ trước, sinh $G$ với $(6,0,6)$. Pop $B$, nhận ra đường $S\to B\to A$ có $g(A)=2$. Bỏ qua nếu $A$ đã CLOSED thì trả $S\to A\to G$ giá $6$; reopen $A$ sẽ cập nhật $G$ về giá $5$, trả $S\to B\to A\to G$.

### Bài 4. Chọn heuristic trên lưới

Từ $(0,0)$ đến $(1,1)$:

1. Robot chỉ đi ngang/dọc, mỗi bước giá $1$.
2. Robot đi ngang/dọc hoặc chéo, mọi bước giá $1$.
3. Robot đi ngang/dọc giá $1$, chéo giá $\sqrt2$.

**Hỏi:** Manhattan $h=2$ có admissible trong cả ba trường hợp không? Đề xuất cận dưới thích hợp.

**Tự đối chiếu:** Trường hợp 1: chi phí tối ưu là $2$, Manhattan admissible. Trường hợp 2: đường chéo giá $1$, Manhattan $2$ **overestimate**; Chebyshev $1$ là cận dưới phù hợp. Trường hợp 3: đường chéo giá $\sqrt2<2$, Manhattan lại overestimate; Euclid $\sqrt2$ hoặc octile là cận dưới phù hợp theo mô hình cho trước.

### Bài 5. Phát hiện dừng sớm sai

Cho $S\to G$ giá $10$, $S\to A$ giá $1$, $A\to G$ giá $1$, và $h(n)=0$.

**Hỏi:** Nếu A* dừng khi sinh ra $G$, nghiệm có thể sai như thế nào?

**Tự đối chiếu:** Vừa mở rộng $S$ đã sinh $G$ giá $10$, nhưng đường $S\to A\to G$ chỉ giá $2$. Phải chờ **pop đích hợp lệ từ OPEN**, khi ấy thuật toán với chi phí không âm sẽ tìm được đường giá $2$.

### Bài 6. Kiểm tra một phát biểu

Một lập trình viên nói: «Tôi dùng heuristic admissible nên A* graph search của tôi luôn tối ưu; tôi đánh dấu CLOSED khi expand và tuyệt đối không mở lại trạng thái».

**Hỏi:** Phát biểu thiếu điều kiện nào? Nếu không thể chứng minh consistency, cần thay đổi gì?

**Tự đối chiếu:** Thiếu giả định **consistency** để bảo đảm CLOSED vĩnh viễn an toàn. Nếu chỉ chứng minh admissibility, cần cập nhật $best\_g$ và **reopen** khi có đường tốt hơn, bỏ bản ghi heap cũ, bảo đảm chi phí cạnh/điều kiện kết thúc hợp lệ, và dừng khi pop đích.

### Bài 7. So sánh hiệu quả và tính tối ưu

Hai heuristic đều admissible; $h_2(n)\ge h_1(n)$ với mọi trạng thái. Chạy A* cho thấy $h_2$ ít mở rộng trạng thái hơn, nhưng tổng thời gian lại lớn hơn.

**Hỏi:** Điều này có mâu thuẫn với nhận định «heuristic chặt hơn giúp tìm kiếm hiệu quả» không?

**Tự đối chiếu:** Không nhất thiết. $h_2$ có thể tốn nhiều thời gian tính trên mỗi trạng thái; chi phí quản lý OPEN, trường hợp hòa và reopen cũng khác nhau. Phải đo **tổng chi phí tính toán và bộ nhớ**, không chỉ số lần expand. Tính admissible/consistent phục vụ kết luận tối ưu; tốc độ là câu hỏi thực nghiệm riêng.

## 10. Checklist trước khi tuyên bố A* «bảo đảm tối ưu»

- [ ] Đã định nghĩa đúng **trạng thái, hành động, cạnh, chi phí và đích**.
- [ ] Biết rõ chi phí cạnh có **không âm** không; đã xét các trường hợp đặc biệt như bước chéo hoặc chi phí bằng $0$.
- [ ] Có cơ sở giải thích $h(n)\le h^*(n)$ và $h(g)=0$; nếu dùng CLOSED không reopen, đã chứng minh thêm **consistency**.
- [ ] Đã xác định thuật toán là **tree search** hay **graph search**, có hay không cơ chế **reopen**.
- [ ] OPEN thực sự chọn bản ghi có $f$ nhỏ nhất; cập nhật $g$ và đường cha đúng khi phát hiện đường tốt hơn.
- [ ] Bỏ qua bản ghi heap lỗi thời; không cho CLOSED vĩnh viễn loại nhầm một đường cải thiện khi heuristic inconsistent.
- [ ] Chỉ công nhận nghiệm khi **pop đích hợp lệ**, không dừng lúc vừa sinh đích.
- [ ] Đã nêu điều kiện **kết thúc**: đồ thị hữu hạn hoặc các giả định phù hợp về số nhánh và chi phí bước.
- [ ] Có so sánh với baseline ($h=0$ hoặc một heuristic có chứng minh) trên đồ thị nhỏ để kiểm tra đường đi và chi phí.
- [ ] Kết luận tối ưu chỉ áp dụng trong **mô hình bài toán đã định nghĩa**; các giới hạn tài nguyên và dữ liệu thực tế được báo cáo rõ.

## Ghi nhớ

**Admissibility** bảo đảm heuristic không ước lượng quá chi phí tối ưu còn lại: $h(n)\le h^*(n)$. **Consistency** đòi hỏi $h(u)\le c(u,v)+h(v)$ trên mọi cạnh, nên làm $f$ không giảm dọc một đường và, với $h(g)=0$, kéo theo admissibility. Hai tính chất này không đồng nghĩa nhau.

A* **tree search** có thể dựa trên admissibility để tìm đường tối ưu, với các giả định cần thiết về tính hoàn chỉnh. A* **graph search** dùng CLOSED vĩnh viễn thường cần consistency; nếu chỉ có admissibility, phải xử lý các đường cải thiện bằng **reopen**. Trong mọi trường hợp, kiểm tra đích khi **lấy ra từ OPEN**, và chỉ khẳng định nghiệm tối ưu khi toàn bộ giả định về chi phí, trạng thái và điều kiện kết thúc đều được đáp ứng.

Phân biệt rõ bảo đảm toán học với hiệu năng thực tế giúp lựa chọn tìm kiếm heuristic có căn cứ, kiểm tra sai số của các phép ước lượng và so sánh các phương pháp giải bài toán một cách công bằng trong hệ thống AI.

