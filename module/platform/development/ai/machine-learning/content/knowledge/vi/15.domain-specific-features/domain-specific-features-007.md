# Đặc trưng đồ thị bằng degree, centrality và thống kê láng giềng

Trong nhiều bài toán thực tế, một đối tượng không tồn tại độc lập mà có quan hệ với các đối tượng khác. Khách hàng giao dịch với cửa hàng, tài khoản chuyển tiền cho tài khoản khác, người dùng tương tác với người dùng, thiết bị kết nối trong mạng, bài báo trích dẫn bài báo. Nếu chỉ nhìn từng dòng dữ liệu riêng lẻ, ta có thể bỏ lỡ cấu trúc quan hệ này.

**Đồ thị** (*graph*) biểu diễn các đối tượng bằng nút và quan hệ bằng cạnh. Từ cấu trúc đó, ta có thể tạo đặc trưng theo miền như **degree** (số kết nối), **centrality** (mức độ/vai trò của nút trong mạng) và **thống kê láng giềng** (tổng hợp thuộc tính của các nút kề). Những đặc trưng này bổ sung ngữ cảnh quan hệ cho mô hình học máy cổ điển như logistic regression, decision tree, random forest hoặc gradient boosting.

Trong học phần **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào cách chuyển dữ liệu quan hệ thành đặc trưng đồ thị có ý nghĩa, đúng thời điểm và có thể tái tạo.

Sau bài học, bạn có thể:

1. Xác định nút, cạnh, hướng, trọng số và đơn vị quan sát của một bài toán quan hệ.
2. Tạo đặc trưng degree cho đồ thị vô hướng, có hướng và có trọng số.
3. Giải thích và tính các centrality thường gặp như degree, closeness, betweenness, eigenvector và PageRank.
4. Tổng hợp thuộc tính của láng giềng bằng count, mean, sum, min/max và độ biến động.
5. Phân biệt đặc trưng theo nút, cạnh và toàn đồ thị.
6. Phòng tránh rò rỉ dữ liệu theo thời gian, rò rỉ cạnh mục tiêu và rò rỉ nhãn láng giềng.
7. Dùng Python/NetworkX tạo đặc trưng và ghép vào bảng huấn luyện.
8. Đánh giá xem đặc trưng đồ thị có cải thiện dự đoán trên dữ liệu chưa thấy hay không.

## 1. Đồ thị mô tả quan hệ như thế nào?

Một đồ thị được biểu diễn:

$$
G=(V,E),
$$

trong đó:

- $V$ là tập **nút** (*vertices/nodes*), đại diện cho thực thể.
- $E$ là tập **cạnh** (*edges*), đại diện cho quan hệ giữa hai nút.

Ví dụ, trong mạng giao dịch:

- Mỗi tài khoản ngân hàng là một nút.
- Một giao dịch chuyển tiền từ tài khoản A sang B là một cạnh có hướng A → B.
- Số tiền chuyển có thể là trọng số của cạnh.
- Thời điểm giao dịch là thuộc tính thời gian của cạnh.

Trong mạng xã hội:

- Người dùng là nút.
- Quan hệ theo dõi, kết bạn hoặc tương tác là cạnh.
- Quan hệ theo dõi thường có hướng; quan hệ bạn bè có thể được mô hình hóa vô hướng.

Trong mạng trích dẫn:

- Bài báo là nút.
- Cạnh A → B biểu thị bài A trích dẫn bài B.
- Năm xuất bản, lĩnh vực và số trích dẫn là các thuộc tính có thể dùng để xây dựng đặc trưng.

### 1.1. Chọn đúng loại đồ thị

| Loại đồ thị | Đặc điểm | Ví dụ |
| --- | --- | --- |
| **Vô hướng** (*undirected*) | Quan hệ hai chiều, A nối B thì B nối A. | Tình bạn, kết nối vật lý hai chiều. |
| **Có hướng** (*directed*) | Cạnh có nguồn và đích. | Chuyển tiền, theo dõi, trích dẫn. |
| **Có trọng số** (*weighted*) | Cạnh mang cường độ, số lần hoặc giá trị. | Số giao dịch, tổng tiền, số lượt tương tác. |
| **Đa đồ thị** (*multigraph*) | Có thể có nhiều cạnh giữa cùng một cặp nút. | Nhiều giao dịch giữa hai tài khoản. |
| **Hai phía** (*bipartite*) | Nút thuộc hai nhóm khác nhau, cạnh nối giữa hai nhóm. | Người dùng – sản phẩm, bác sĩ – bệnh nhân. |

Một cặp người dùng có thể tương tác nhiều lần. Nếu gộp thành một cạnh có trọng số, cần định nghĩa trọng số là **số lần tương tác**, tổng giá trị hay thời gian gần nhất. Nếu giữ từng cạnh riêng, các phép degree có thể đếm số sự kiện thay vì số đối tác duy nhất. Hai cách biểu diễn trả lời hai câu hỏi khác nhau.

### 1.2. Định nghĩa nút và cạnh trước khi tạo graph

Trước khi dùng thư viện, cần xác định:

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Node key | Trường nào định danh duy nhất một thực thể? |
| Edge key | Một cạnh là một quan hệ duy nhất hay một sự kiện riêng? |
| Direction | Quan hệ có hướng không? Hướng đi từ ai đến ai? |
| Weight | Trọng số đo số lần, cường độ, giá trị hay chi phí? |
| Time | Quan hệ xảy ra khi nào và có sẵn trong hệ thống khi nào? |
| Self-loop | Một nút có thể nối với chính nó không? Có ý nghĩa gì? |
| Duplicate | Hai dòng cùng cặp nút là trùng lặp hay hai sự kiện hợp lệ? |

Nếu mô hình dự đoán gian lận chuyển tiền, một giao dịch A → B là **đơn vị quan sát**. Đồ thị có thể tổng hợp lịch sử giao dịch giữa tài khoản trước thời điểm giao dịch hiện tại. Nếu mô hình dự đoán tài khoản có rủi ro, đơn vị quan sát là tài khoản tại một mốc chốt. Không nên nhầm hàng dự đoán với nút hay cạnh của graph.

### 1.3. Đồ thị tĩnh và đồ thị theo thời gian

Đồ thị tĩnh gộp các quan hệ trong một phạm vi dữ liệu. Đồ thị động (*temporal/dynamic graph*) lưu thời điểm các nút/cạnh xuất hiện hoặc thay đổi.

Nếu dự đoán tại thời điểm $T_0$, đồ thị dùng để tính feature phải phản ánh đúng những quan hệ đã biết tại thời điểm đó:

$$
E(T_0)=\{e:\ t_{\mathrm{event}}(e)<T_0
\ \land\ t_{\mathrm{available}}(e)\le T_0\}.
$$

Điều kiện này dùng event time và availability time. Một giao dịch xảy ra lúc 09:00 nhưng chỉ được hệ thống ghi nhận lúc 09:20 không thể tham gia đặc trưng của dự đoán được tạo lúc 09:10.

## 2. Degree — số kết nối của một nút

Degree là một trong những đặc trưng đồ thị cơ bản nhất. Nó cho biết một nút có bao nhiêu kết nối, nhưng ý nghĩa phụ thuộc đồ thị có hướng hay vô hướng và cách xử lý cạnh lặp.

### 2.1. Degree trong đồ thị vô hướng

Với nút $v$, degree là số cạnh nối với nút đó:

$$
d(v)=|\{u:(u,v)\in E\}|.
$$

Ví dụ:

~~~text
        B
        |
    C -- A -- D
         \
          E
~~~

Nút A có bốn láng giềng B, C, D, E nên $d(A)=4$. Các nút B, C, D, E mỗi nút có degree bằng 1 trong hình.

Degree lớn có thể biểu thị một tài khoản giao dịch với nhiều đối tác, một người dùng có nhiều kết nối hoặc một sản phẩm được nhiều người dùng tương tác. Tuy nhiên, **degree cao không tự động đồng nghĩa quan trọng, đáng tin hay rủi ro**. Cần xem loại quan hệ và mục tiêu bài toán.

### 2.2. Degree trong đồ thị có hướng

Với cạnh có hướng, phân biệt:

- **In-degree**: số cạnh đi vào nút.
- **Out-degree**: số cạnh đi ra khỏi nút.

$$
d_{\mathrm{in}}(v)=|\{u:(u,v)\in E\}|,
\qquad
d_{\mathrm{out}}(v)=|\{u:(v,u)\in E\}|.
$$

Trong mạng chuyển tiền:

- In-degree cao: nhiều tài khoản khác chuyển tiền đến.
- Out-degree cao: tài khoản chuyển tiền đến nhiều đối tác.

Trong mạng trích dẫn:

- In-degree cao: bài báo được nhiều bài khác trích dẫn.
- Out-degree cao: bài báo trích dẫn nhiều tài liệu.

Hai hướng thường biểu thị vai trò khác nhau. Không nên cộng in-degree và out-degree thành một feature duy nhất nếu sự khác biệt hướng có ý nghĩa nghiệp vụ.

### 2.3. Degree có trọng số (weighted degree / strength)

Nếu mỗi cạnh có trọng số $w_{uv}$, tổng trọng số kết nối của nút có thể được gọi là **strength**:

$$
s(v)=\sum_{u:(u,v)\in E}w_{uv}
$$

cho đồ thị vô hướng; với đồ thị có hướng, có thể tách:

$$
s_{\mathrm{in}}(v)=\sum_{u:(u,v)\in E}w_{uv},
\qquad
s_{\mathrm{out}}(v)=\sum_{u:(v,u)\in E}w_{vu}.
$$

Ví dụ, hai tài khoản đều chuyển tiền đến 20 tài khoản khác nhau, nhưng tổng tiền chuyển của tài khoản A là 50 triệu còn B là 5 tỷ. Out-degree giống nhau, out-strength khác nhau. Cả hai có thể là feature hữu ích.

Không được mặc định mọi trọng số đều có ý nghĩa là “mạnh hơn”. Nếu trọng số biểu thị **chi phí hoặc khoảng cách**, tổng trọng số lớn có thể biểu thị mạng tốn kém hơn chứ không phải kết nối mạnh hơn. Cần đặt tên feature theo ngữ nghĩa như transfer_amount_sum, interaction_count hoặc travel_cost_sum.

### 2.4. Degree centrality chuẩn hóa

Trong đồ thị vô hướng đơn không có self-loop, degree centrality thường được chuẩn hóa:

$$
C_D(v)=\frac{d(v)}{|V|-1}.
$$

Giá trị nằm trong khoảng 0 đến 1. Nó biểu diễn tỷ lệ nút khác mà $v$ kết nối trực tiếp. Với đồ thị có hướng, có thể chuẩn hóa in-degree và out-degree riêng bằng $|V|-1$.

Chuẩn hóa giúp so sánh giữa các graph có kích thước khác nhau trong một số trường hợp, nhưng không giải quyết mọi khác biệt về mật độ, quy tắc tạo cạnh hoặc thời gian quan sát. Nếu graph có nhiều thành phần rời rạc, cần diễn giải trong bối cảnh thành phần và phạm vi nút.

### 2.5. Cạnh lặp và self-loop ảnh hưởng degree

Với graph đơn, một cặp nút chỉ có tối đa một cạnh theo mỗi hướng. Với multigraph, nhiều cạnh giữa cùng cặp nút có thể được đếm riêng. Self-loop có quy ước đếm riêng; trong đồ thị vô hướng, một self-loop thường đóng góp hai vào degree theo quy ước phổ biến của NetworkX.

Vì vậy, hãy phân biệt:

- **Unique-neighbor degree**: số đối tác khác nhau.
- **Event degree**: số sự kiện/cạnh.
- **Weighted degree/strength**: tổng trọng số.

Đối với mạng giao dịch, cả ba đều có thể hữu ích nhưng không thể thay thế nhau.

## 3. Centrality — đo vai trò của nút trong mạng

Degree chỉ đếm kết nối trực tiếp. Centrality mở rộng góc nhìn để xem một nút có vị trí như thế nào trong toàn mạng. Một nút có ít kết nối vẫn có thể quan trọng nếu nó nằm trên nhiều đường đi; một nút có nhiều kết nối chưa chắc có khả năng kết nối các nhóm khác nhau.

Không có một centrality duy nhất đại diện cho mọi khái niệm “quan trọng”. Hãy chọn thước đo theo cơ chế quan hệ cần mô tả.

### 3.1. Degree centrality

Degree centrality chuẩn hóa degree theo số nút khác có thể kết nối:

$$
C_D(v)=\frac{d(v)}{|V|-1}.
$$

Đặc trưng này đo mức độ kết nối trực tiếp. Nó phù hợp khi số lượng đối tác trực tiếp là tín hiệu quan trọng, chẳng hạn số tài khoản nhận tiền hoặc số người dùng tương tác với một sản phẩm.

### 3.2. Closeness centrality

**Closeness** đo mức độ gần một nút với các nút khác theo khoảng cách đường đi ngắn nhất. Với graph liên thông có $n$ nút:

$$
C_C(v)=\frac{n-1}{\sum_{u\ne v}d(v,u)},
$$

trong đó $d(v,u)$ là độ dài đường đi ngắn nhất từ $v$ tới $u$.

Giá trị lớn biểu thị nút có thể tiếp cận các nút khác qua ít bước. Trong graph rời rạc, không phải mọi nút đều có đường đi tới nhau; cần dùng quy ước cho tập nút có thể tiếp cận hoặc phiên bản chuẩn hóa có điều chỉnh theo số nút tiếp cận. Vì vậy, closeness giữa các graph rời rạc không phải lúc nào cũng so sánh trực tiếp được.

Với graph có hướng, phải xác định đang đo khoảng cách **đi ra** hay **đi vào**. Trong mạng trích dẫn, khoảng cách đi theo chiều bài báo trích dẫn có thể khác khoảng cách đi ngược từ bài được trích dẫn tới bài trích dẫn. Với một số thư viện, closeness trên directed graph mặc định đo khoảng cách đi vào; hãy kiểm tra quy ước triển khai.

### 3.3. Betweenness centrality

**Betweenness** đo tần suất một nút nằm trên các đường đi ngắn nhất giữa những cặp nút khác:

$$
C_B(v)=
\sum_{\substack{s\ne v\ne t\\s\ne t}}
\frac{\sigma_{st}(v)}{\sigma_{st}},
$$

trong đó:

- $\sigma_{st}$ là số đường đi ngắn nhất từ $s$ tới $t$.
- $\sigma_{st}(v)$ là số đường đi ngắn nhất đó đi qua $v$.

Nút có betweenness cao có thể đóng vai trò cầu nối giữa các nhóm, ví dụ tài khoản trung gian, người kết nối hai cộng đồng hoặc nút trung chuyển trong mạng giao thông.

Betweenness có thể tốn chi phí tính toán trên graph lớn vì cần xét nhiều cặp nguồn–đích. Có thể dùng thuật toán phù hợp hoặc ước lượng trên một mẫu nguồn, nhưng cần ghi rõ cách xấp xỉ và seed để kết quả tái tạo được. Các hệ số chuẩn hóa cũng phụ thuộc graph có hướng/vô hướng và quy ước thư viện.

### 3.4. Eigenvector centrality

**Eigenvector centrality** xem một nút quan trọng nếu nó được kết nối với những nút cũng quan trọng. Trong graph vô hướng với ma trận kề $A$, vector centrality $x$ thỏa:

$$
Ax=\lambda x,
$$

trong đó thường chọn vector riêng ứng với trị riêng lớn nhất theo quy ước thích hợp.

Khác degree, eigenvector centrality không coi mọi láng giềng có giá trị ngang nhau. Một liên kết đến nút có centrality cao có thể đóng góp nhiều hơn liên kết đến nút ít quan trọng.

Trong graph có hướng, định nghĩa dựa vào vector riêng trái/phải và hướng cạnh cần được làm rõ. Một số graph có cấu trúc hoặc thành phần rời rạc có thể khiến việc hội tụ/diễn giải eigenvector centrality khó hơn. Không nên diễn giải điểm này như xác suất hay tỷ lệ nếu chưa có chuẩn hóa tương ứng.

### 3.5. PageRank

**PageRank** là một centrality dựa trên ý tưởng truyền ảnh hưởng qua các liên kết. Một nút nhận điểm cao nếu được nhiều nút có điểm cao trỏ tới, có xét xác suất chuyển tiếp và hệ số damping.

Một dạng công thức:

$$
PR(v)=\frac{1-\alpha}{|V|}
+\alpha\sum_{u\to v}
\frac{PR(u)}{\operatorname{outdeg}(u)},
$$

với $\alpha$ thường là hệ số damping trong khoảng $(0,1)$; nút không có cạnh đi ra (*dangling node*) cần được xử lý theo quy ước của thuật toán.

PageRank hữu ích trong mạng trích dẫn, liên kết web hoặc mạng có hướng khi muốn đo mức độ được các nút khác giới thiệu/đề cập. Với graph có trọng số, trọng số cạnh có thể điều chỉnh xác suất truyền điểm nếu mang ngữ nghĩa phù hợp.

Công thức trên mô tả trường hợp không trọng số. Nếu dùng trọng số, mẫu số của đóng góp từ nút $u$ là tổng trọng số các cạnh đi ra từ $u$, và phần đóng góp của cạnh $u\\to v$ tỷ lệ theo trọng số cạnh đó. Thuật toán cũng cần phân phối lại điểm từ nút không có cạnh đi ra.

### 3.6. So sánh các centrality

| Thước đo | Câu hỏi nó trả lời | Tình huống phù hợp |
| --- | --- | --- |
| Degree | Nút kết nối trực tiếp với bao nhiêu nút? | Số đối tác, số tương tác trực tiếp. |
| Closeness | Nút có thể tiếp cận phần còn lại nhanh đến đâu? | Lan truyền, tiếp cận trong mạng liên thông/có thể đi tới. |
| Betweenness | Nút có thường nằm trên đường đi ngắn nhất giữa các nút khác không? | Vai trò trung gian/cầu nối. |
| Eigenvector | Nút được kết nối với những nút có vị thế cao đến mức nào? | Mạng ảnh hưởng hoặc trích dẫn. |
| PageRank | Nút nhận được bao nhiêu ảnh hưởng có trọng số từ các nút trỏ tới nó? | Mạng liên kết có hướng, trích dẫn, web. |

Các centrality có thể tương quan nhưng không thay thế nhau. Một nút có degree cao chưa chắc betweenness cao; một nút có ít kết nối có thể là cầu nối duy nhất giữa hai cụm.

### 3.7. Trọng số cạnh trong centrality

Với degree/strength, trọng số thường được cộng như cường độ. Nhưng với closeness hoặc betweenness, thuật toán đường đi ngắn nhất thường hiểu trọng số là **độ dài, chi phí hoặc khoảng cách**. Nếu cùng một cột trọng số biểu thị số tiền hoặc số lần tương tác, dùng trực tiếp làm khoảng cách có thể đảo ngược ý nghĩa.

Ví dụ, nhiều tương tác có thể được xem là liên kết mạnh. Nếu muốn chuyển thành khoảng cách, có thể dùng một biến đổi như:

$$
\operatorname{distance}_{uv}=\frac{1}{w_{uv}+\epsilon},
$$

với $\epsilon>0$ được chọn phù hợp để tránh chia cho 0. Đây chỉ là một quy ước cần được biện minh; không phải cách chuyển đổi đúng cho mọi bài toán. Cần lưu riêng strength và distance nếu chúng có ý nghĩa khác nhau.

### 3.8. Chuẩn hóa và khả năng so sánh

Centrality phụ thuộc vào:

- Kích thước và mật độ graph.
- Phạm vi thời gian tạo graph.
- Thành phần liên thông.
- Hướng cạnh và quy tắc trọng số.
- Cách chuẩn hóa của thuật toán.

Một điểm betweenness hoặc PageRank cao trong graph nhỏ không nhất thiết có cùng ý nghĩa với điểm tương tự trong graph lớn. Khi tạo feature theo từng snapshot, nên lưu thêm số nút, số cạnh, mật độ và ID snapshot; nếu cần so sánh qua thời gian, hãy xem xét chuẩn hóa hoặc thứ hạng trong snapshot, đồng thời ghi rõ cách tính.

## 4. Thống kê láng giềng (neighbor aggregation)

Degree và centrality mô tả cấu trúc mạng. Một hướng khác là tổng hợp **thuộc tính của các nút kề** để đưa thông tin từ môi trường xung quanh vào feature của nút đang xét.

Gọi $N(v)$ là tập láng giềng của nút $v$ và $x_u$ là một thuộc tính của nút láng giềng $u$. Ta có thể tạo:

### 4.1. Count láng giềng

$$
\operatorname{neighbor\_count}(v)=|N(v)|.
$$

Trong graph đơn, đại lượng này tương đương degree theo định nghĩa tập láng giềng duy nhất. Nhưng trong multigraph hoặc dữ liệu sự kiện, count số cạnh có thể khác count số láng giềng duy nhất. Cần ghi rõ đang đếm **đối tác** hay **sự kiện**.

### 4.2. Mean, sum và độ biến động thuộc tính láng giềng

Với thuộc tính số $x_u$:

$$
\operatorname{neighbor\_sum}(v)=\sum_{u\in N(v)}x_u,
$$

$$
\operatorname{neighbor\_mean}(v)=
\frac{1}{|N(v)|}\sum_{u\in N(v)}x_u,
$$

$$
\operatorname{neighbor\_std}(v)=
\sqrt{\frac{1}{m-1}\sum_{u\in N_x(v)}
(x_u-\bar x_v)^2},
$$

trong đó $N_x(v)$ là tập láng giềng có giá trị $x$ hợp lệ và $m=|N_x(v)|$. Sample standard deviation chỉ xác định khi $m\ge2$.

Ví dụ, trong mạng giao dịch, có thể tổng hợp:

- Số dư trung bình của các tài khoản mà tài khoản hiện tại chuyển tiền tới.
- Tuổi tài khoản nhỏ nhất/lớn nhất trong nhóm đối tác.
- Tổng số lần cảnh báo lịch sử của các đối tác.
- Độ lệch chuẩn số dư của các đối tác.

Trong mạng người dùng – sản phẩm, có thể lấy trung bình giá sản phẩm hoặc số lượt tương tác lịch sử của các sản phẩm người dùng đã xem. Những feature này mô tả ngữ cảnh lân cận, nhưng phải bảo đảm thuộc tính của láng giềng đã có sẵn tại thời điểm dự đoán.

### 4.3. In-neighbor và out-neighbor

Với graph có hướng, có thể tổng hợp riêng:

- **In-neighbor features**: thuộc tính của các nút có cạnh đi vào $v$.
- **Out-neighbor features**: thuộc tính của các nút mà $v$ có cạnh đi tới.

Ví dụ mạng chuyển tiền:

- Mean số dư của các tài khoản gửi tiền đến tài khoản $v$.
- Mean số dư của các tài khoản nhận tiền từ tài khoản $v$.

Hai nhóm có ý nghĩa khác nhau. Nếu gộp chúng thành một mean chung, mô hình mất thông tin về chiều của quan hệ.

### 4.4. Thống kê láng giềng có trọng số

Nếu cạnh $(v,u)$ có trọng số dương $w_{vu}$ biểu thị cường độ tương tác, có thể dùng trung bình có trọng số:

$$
\operatorname{weighted\_mean}(v)=
\frac{\sum_{u\in N(v)}w_{vu}x_u}
{\sum_{u\in N(v)}w_{vu}},
$$

nếu tổng trọng số lớn hơn 0.

Ví dụ, số dư của các đối tác nhận tiền có thể được lấy trung bình theo số tiền chuyển tới từng đối tác. Khi đó đối tác có giao dịch lớn đóng góp nhiều hơn. Nhưng đây là lựa chọn nghiệp vụ, không phải mặc định tốt hơn mean thường. Nếu trọng số biểu thị khoảng cách hoặc chi phí, phép trung bình này có thể không có ý nghĩa.

### 4.5. Missing và nút cô lập

Nếu nút không có láng giềng, mean và std của láng giềng không xác định. Nếu có láng giềng nhưng thuộc tính của họ thiếu, kết quả cũng có thể thiếu.

Nên giữ thêm các biến:

- neighbor_count: số láng giềng theo đúng hướng/quy tắc.
- neighbor_valid_count: số láng giềng có giá trị thuộc tính hợp lệ.
- neighbor_missing_count: số láng giềng có thuộc tính thiếu.
- neighbor_mean, neighbor_std: thống kê trên giá trị hợp lệ.

Không tự động gán mean = 0 khi không có láng giềng; 0 có thể là một giá trị thực có ý nghĩa. Việc impute nên được fit trên train, đồng thời có thể thêm cờ không có lịch sử.

### 4.6. Thống kê thuộc tính phân loại

Với thuộc tính phân loại của láng giềng, có thể tạo:

- Tỷ lệ láng giềng thuộc từng nhóm.
- Số nhóm khác nhau (nunique).
- Nhóm xuất hiện nhiều nhất (mode) và tỷ lệ của nhóm đó.
- Số láng giềng có cờ đặc biệt đã biết tại T0.

Không nên biến ID láng giềng thành số rồi tính mean; trung bình của mã định danh thường không có ý nghĩa. Với danh mục có nhiều giá trị, cần cân nhắc nhóm hiếm, quyền riêng tư và khả năng tổng quát hóa.

### 4.7. Ví dụ diễn giải

Giả sử tài khoản A chuyển tiền tới ba tài khoản có số dư lần lượt 100, 200 và 900 triệu:

$$
\operatorname{neighbor\_count}=3,
\quad
\operatorname{neighbor\_mean}=400\text{ triệu},
$$

và median là 200 triệu. Mean cao hơn median do một đối tác có số dư lớn. Nếu dùng cả mean và độ biến động, mô hình có thêm thông tin về mức độ không đồng nhất của nhóm đối tác.

Đây là mô tả cấu trúc quan sát. Không thể kết luận tài khoản A gian lận chỉ vì số dư trung bình của đối tác cao hoặc biến động mạnh.

## 5. Chọn phạm vi láng giềng

Một nút có thể có láng giềng trực tiếp và láng giềng ở nhiều bước. Mỗi phạm vi cung cấp một loại thông tin khác nhau.

| Phạm vi | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **1-hop** | Nút nối trực tiếp với $v$. | Đối tác giao dịch trực tiếp. |
| **2-hop** | Nút có thể đến sau hai cạnh theo hướng quy định. | Đối tác của đối tác. |
| **k-hop** | Nút cách $v$ không quá $k$ bước. | Vùng quan hệ nhiều tầng. |
| **Community** | Nút trong cùng cộng đồng theo thuật toán phân cụm graph. | Thành viên cùng nhóm tương tác. |

Đặc trưng 2-hop hoặc k-hop mở rộng ngữ cảnh nhưng có thể tăng số lượng nút rất nhanh. Cần quy định:

- Có tính nút gốc $v$ vào tập láng giềng không?
- Nếu một nút được tiếp cận qua nhiều đường, chỉ đếm một lần hay đếm theo số đường?
- Với graph có hướng, đi theo cạnh ra, cạnh vào hay cả hai?
- Có giới hạn thời gian hoặc số bước không?
- Có giới hạn số láng giềng để kiểm soát chi phí không?

Nếu cùng một nút xuất hiện ở cả 1-hop và 2-hop, cần tránh đếm trùng ngoài ý muốn. Với bài toán dự đoán, k-hop cũng phải được xây dựng từ graph có sẵn tại T0.

## 6. Đặc trưng đồ thị theo đơn vị dự đoán

Một graph có thể tạo ra nhiều cấp feature. Trước khi ghép vào bảng học máy, hãy xác định feature thuộc về đối tượng nào.

| Cấp feature | Một hàng đại diện cho | Ví dụ |
| --- | --- | --- |
| **Node-level** | Một nút tại một snapshot/mốc thời gian. | In-degree, PageRank, mean thuộc tính láng giềng. |
| **Edge-level** | Một cạnh hoặc cặp nút tại thời điểm dự đoán. | Degree hai đầu mút, chênh lệch centrality, số common neighbors. |
| **Graph-level** | Toàn bộ một graph hoặc một snapshot. | Số nút, số cạnh, density, số thành phần liên thông. |

### 6.1. Node-level features

Nếu dự đoán tài khoản có rủi ro, mỗi hàng có thể là một tài khoản tại T0. Ta ghép các feature:

- In-degree, out-degree, in-strength, out-strength.
- Degree centrality, PageRank, betweenness.
- Mean và std thuộc tính của in-neighbor/out-neighbor.
- Số láng giềng có thuộc tính hợp lệ và số láng giềng thiếu.

Một nút có thể có nhiều hàng qua các snapshot khác nhau. Vì thế khóa quan sát nên gồm node ID và snapshot/prediction time, không chỉ node ID.

### 6.2. Edge-level features

Nếu dự đoán một giao dịch có đáng ngờ không, mỗi hàng là một giao dịch A → B. Có thể ghép:

- In/out-degree của A và B trước giao dịch.
- Strength của hai đầu mút trong cửa sổ lịch sử.
- Centrality của A và B.
- Số láng giềng chung (*common neighbors*).
- Tỷ lệ hoặc chênh lệch giữa một số thống kê của hai đầu mút.
- Số giao dịch lịch sử giữa A và B, tổng giá trị và thời gian từ lần giao dịch gần nhất.

Nếu đang dự đoán **có tồn tại cạnh A–B hay không**, không được để chính cạnh mục tiêu trong graph dùng để tính degree, common neighbors hoặc centrality. Cạnh mục tiêu phải được loại khỏi graph quan sát của bài toán link prediction; nếu không, feature đã tiết lộ câu trả lời.

Với graph vô hướng, số láng giềng chung của cặp nút $u,v$:

$$
CN(u,v)=|N(u)\\cap N(v)|.
$$

Với graph có hướng, cần nêu rõ đang so sánh in-neighbors, out-neighbors hay một quy tắc kết hợp. Common-neighbor count bằng 0 không nhất thiết có nghĩa hai nút không thể kết nối; nó chỉ nói chúng không có láng giềng chung theo định nghĩa đã chọn.

### 6.3. Graph-level features

Với mỗi snapshot, có thể tạo:

- Số nút, số cạnh và mật độ.
- Số thành phần liên thông.
- Degree trung bình, median hoặc phân vị.
- Tỷ lệ nút cô lập.
- Phân phối centrality.

Với graph vô hướng đơn không self-loop có $n$ nút và $m$ cạnh, mật độ:

$$
\\operatorname{density}(G)=\\frac{2m}{n(n-1)}.
$$

Với graph có hướng đơn không self-loop:

$$
\\operatorname{density}(G)=\\frac{m}{n(n-1)}.
$$

Nếu dùng multigraph hoặc self-loop, cần kiểm tra định nghĩa density của thư viện và quy ước nghiệp vụ trước khi so sánh.

Graph-level features hữu ích khi đơn vị dự đoán là mạng theo ngày, khu vực hoặc tổ chức. Nếu mọi hàng trong cùng snapshot nhận cùng giá trị graph-level, chúng không tạo thêm khác biệt giữa các nút trong snapshot đó, nhưng có thể mô tả bối cảnh chung.

## 7. Tránh rò rỉ dữ liệu khi tạo đặc trưng đồ thị

Đồ thị thường kết nối nhiều mẫu với nhau. Vì thế rò rỉ không chỉ xuất hiện trong cột nhãn mà còn có thể đi qua cạnh, nút láng giềng, thống kê toàn mạng và các bản ghi được cập nhật sau thời điểm dự đoán.

### 7.1. Temporal leakage — dùng quan hệ tương lai

Nếu dự đoán tại $T_0$, chỉ dùng cạnh có event time trước $T_0$ và availability time không muộn hơn $T_0$:

$$
E(T_0)=\{e:\ t_{\mathrm{event}}(e)<T_0,\
t_{\mathrm{available}}(e)\le T_0\}.
$$

Ví dụ, tài khoản A chuyển tiền cho B sau thời điểm T0. Nếu cạnh đó được đưa vào graph để tính out-degree của A tại T0, feature đã dùng thông tin tương lai. Tương tự, một cạnh xảy ra trước T0 nhưng chỉ được hệ thống ghi nhận sau T0 cũng không được dùng trong backtest tại T0.

### 7.2. Target-edge leakage — cạnh mục tiêu tự tiết lộ

Trong link prediction, ta muốn dự đoán cạnh giữa A và B có xuất hiện hay không. Nếu cạnh A–B đã có trong graph khi tính degree hoặc common neighbors, bài toán đã bị lộ đáp án.

Quy trình đúng cần:

1. Chia cạnh thành phần quan sát và phần cần dự đoán theo thiết kế đánh giá.
2. Xây graph chỉ từ các cạnh được phép quan sát.
3. Tính degree, centrality và neighbor features trên graph đó.
4. Tạo feature cho cặp nút ứng viên A, B.
5. Huấn luyện/đánh giá trên các cặp có nhãn mà không đưa cạnh mục tiêu trở lại graph.

Nếu là dự đoán cạnh mới trong tương lai, nên chia theo thời gian để mô phỏng đúng việc cạnh tương lai chưa xuất hiện.

### 7.3. Label leakage từ láng giềng

Trong node classification, giả sử cần dự đoán nhãn gian lận của tài khoản A. Nếu feature neighbor fraud rate được tính bằng nhãn gian lận đã biết của tất cả láng giềng, cần hỏi:

- Nhãn của láng giềng có thực sự đã được xác nhận và sẵn có tại T0 không?
- Nhãn đó có được tạo sau một quy trình điều tra diễn ra sau T0 không?
- Các nhãn validation/test có vô tình được đưa vào feature không?
- Việc biết nhãn của láng giềng có phù hợp với kịch bản triển khai không?

Chỉ sử dụng nhãn đã có sẵn tại thời điểm dự đoán và được phép sử dụng. Với nhãn của mẫu validation/test chưa biết, không đưa trực tiếp vào neighbor label rate. Nếu cần dùng dự đoán từ mô hình khác làm tín hiệu, phải tạo theo quy trình out-of-fold hoặc dự đoán trên dữ liệu chưa được dùng để fit mô hình nguồn.

### 7.4. Transductive và inductive learning

Hai thiết lập phổ biến:

| Thiết lập | Thông tin graph khi dự đoán | Điều cần kiểm soát |
| --- | --- | --- |
| **Transductive** | Có thể biết cấu trúc graph của cả nút train và test, nhưng không biết nhãn test. | Chỉ dùng topology/thuộc tính thực sự có sẵn; không dùng nhãn hoặc cạnh mục tiêu bị giữ lại. |
| **Inductive** | Phải dự đoán cho nút/cạnh mới chưa xuất hiện trong graph huấn luyện. | Quy tắc tạo feature phải áp dụng được cho nút mới; không dựa vào ID hay thống kê chỉ có trong graph train. |

Trong một số bài toán, biết nút test và các cạnh quan sát của nó là hợp lệ theo transductive setup. Trong bài toán triển khai cho nút mới, giả định đó không đúng. Cần nêu rõ thiết lập để người đọc hiểu kết quả đánh giá đại diện cho kịch bản nào.

### 7.5. Chia dữ liệu theo graph và theo thời gian

Không nên mặc định chia ngẫu nhiên từng hàng node/edge nếu các hàng chia sẻ cùng graph. Một số chiến lược:

- **Temporal split:** dùng graph trước mốc thời gian cho train, graph sau đó cho validation/test.
- **Node split:** giữ riêng các nút để đánh giá khả năng tổng quát hóa sang thực thể mới.
- **Edge split:** giữ riêng các cạnh cho link prediction; cạnh test không được dùng trong graph feature.
- **Group/graph split:** giữ riêng toàn bộ mạng, khu vực hoặc tổ chức nếu cần tổng quát hóa sang graph khác.

Chọn cách chia theo câu hỏi triển khai. Nếu cùng một người dùng xuất hiện trong train và test, kết quả đo khả năng dự đoán tương lai cho người dùng đã biết; nó không đo khả năng dự đoán người dùng hoàn toàn mới.

### 7.6. Centrality toàn graph có thể mang thông tin test không?

Điều này phụ thuộc thiết lập. Nếu deployment thật biết toàn bộ topology quan sát được của graph tại T0, tính centrality trên graph chứa cả nút sẽ dự đoán có thể hợp lệ theo transductive setup, miễn là không dùng cạnh tương lai, cạnh mục tiêu hoặc nhãn test. Nếu deployment chỉ biết graph train hoặc cần dự đoán nút mới, tính centrality trên graph có chứa test nodes có thể không phản ánh đúng điều kiện triển khai.

Không có quy tắc “luôn được” hoặc “luôn cấm” cho mọi graph feature. Quy tắc là **mô phỏng đúng thông tin hệ thống thực sự có tại thời điểm dự đoán**.

## 8. Thực hành Python với NetworkX

Ví dụ dưới đây tạo graph giao dịch có hướng tại một mốc T0. Ta tính:

- In-degree, out-degree và số sự kiện vào/ra.
- In-strength, out-strength theo tổng số tiền.
- Degree centrality theo từng hướng.
- Closeness theo hướng đi ra, betweenness và PageRank.
- Mean, std và weighted mean số dư của các tài khoản nhận tiền.

**Giả định của ví dụ:** bảng giao dịch có một dòng cho mỗi sự kiện; bảng thuộc tính nút là snapshot giá trị đã có tại T0; số tiền không âm; các giao dịch đã được xác thực theo quy tắc nguồn. Dữ liệu hoàn toàn giả định để minh họa.

~~~python
import numpy as np
import pandas as pd
import networkx as nx

T0 = pd.Timestamp("2026-10-10T10:00:00Z")

accounts = pd.DataFrame([
    {"account_id": "A", "balance": 1000.0},
    {"account_id": "B", "balance": 500.0},
    {"account_id": "C", "balance": 900.0},
    {"account_id": "D", "balance": 200.0},
    {"account_id": "E", "balance": 700.0},
    {"account_id": "F", "balance": 300.0},  # tai khoan co the co lap
])

transactions = pd.DataFrame([
    ("A", "B", 100.0, "2026-10-01T08:00:00Z", "2026-10-01T08:00:02Z"),
    ("A", "C",  50.0, "2026-10-02T09:00:00Z", "2026-10-02T09:00:03Z"),
    ("A", "C",  25.0, "2026-10-03T10:00:00Z", "2026-10-03T10:00:02Z"),
    ("B", "C",  70.0, "2026-10-04T11:00:00Z", "2026-10-04T11:00:04Z"),
    ("C", "A",  30.0, "2026-10-05T12:00:00Z", "2026-10-05T12:00:03Z"),
    ("D", "A", 300.0, "2026-10-06T13:00:00Z", "2026-10-06T13:00:02Z"),
    ("E", "C",  40.0, "2026-10-07T14:00:00Z", "2026-10-07T14:00:05Z"),
    # Su kien nay xay ra sau T0, phai bi loai.
    ("F", "A", 900.0, "2026-10-11T08:00:00Z", "2026-10-11T08:00:02Z"),
], columns=[
    "source", "target", "amount", "event_time", "available_at"
])

transactions["event_time"] = pd.to_datetime(
    transactions["event_time"], utc=True, errors="raise"
)
transactions["available_at"] = pd.to_datetime(
    transactions["available_at"], utc=True, errors="raise"
)

if (transactions["amount"] < 0).any():
    raise ValueError("Negative amount requires an explicit business rule")

# Chi su dung giao dich xay ra truoc T0 va da co san tai T0.
known_edges = transactions.loc[
    transactions["event_time"].lt(T0)
    & transactions["available_at"].le(T0)
].copy()

# Gop nhieu giao dich cung chieu thanh mot canh co trong so.
edge_table = (
    known_edges.groupby(["source", "target"], as_index=False)
    .agg(
        amount_sum=("amount", "sum"),
        event_count=("amount", "size"),
    )
)

G = nx.DiGraph()
for row in accounts.itertuples(index=False):
    G.add_node(row.account_id, balance=row.balance)

for row in edge_table.itertuples(index=False):
    G.add_edge(
        row.source,
        row.target,
        amount_sum=float(row.amount_sum),
        event_count=int(row.event_count),
    )

node_count = G.number_of_nodes()
denominator = max(node_count - 1, 1)

in_degree = dict(G.in_degree())
out_degree = dict(G.out_degree())
in_event_count = dict(G.in_degree(weight="event_count"))
out_event_count = dict(G.out_degree(weight="event_count"))
in_strength = dict(G.in_degree(weight="amount_sum"))
out_strength = dict(G.out_degree(weight="amount_sum"))

# Closeness cua graph co huong mac dinh theo chieu vao trong NetworkX.
# Dao graph de tinh closeness theo chieu di ra tu tung nut.
closeness_out = nx.closeness_centrality(G.reverse(copy=False))
betweenness = nx.betweenness_centrality(G, normalized=True, weight=None)
pagerank = nx.pagerank(G, weight="amount_sum")

rows = []
for node in G.nodes:
    neighbors = list(G.successors(node))
    neighbor_balances = [
        G.nodes[neighbor].get("balance")
        for neighbor in neighbors
        if pd.notna(G.nodes[neighbor].get("balance"))
    ]

    if neighbor_balances:
        neighbor_mean = float(np.mean(neighbor_balances))
        neighbor_min = float(np.min(neighbor_balances))
        neighbor_max = float(np.max(neighbor_balances))
    else:
        neighbor_mean = np.nan
        neighbor_min = np.nan
        neighbor_max = np.nan

    neighbor_std = (
        float(np.std(neighbor_balances, ddof=1))
        if len(neighbor_balances) >= 2 else np.nan
    )

    weighted_values = []
    for neighbor in neighbors:
        balance = G.nodes[neighbor].get("balance")
        weight = G[node][neighbor]["amount_sum"]
        if pd.notna(balance) and weight > 0:
            weighted_values.append((float(balance), float(weight)))

    weight_total = sum(weight for _, weight in weighted_values)
    weighted_mean = (
        sum(value * weight for value, weight in weighted_values) / weight_total
        if weight_total > 0 else np.nan
    )

    rows.append({
        "account_id": node,
        "in_degree": in_degree[node],
        "out_degree": out_degree[node],
        "in_event_count": in_event_count[node],
        "out_event_count": out_event_count[node],
        "in_strength": in_strength[node],
        "out_strength": out_strength[node],
        "in_degree_centrality": in_degree[node] / denominator,
        "out_degree_centrality": out_degree[node] / denominator,
        "closeness_out": closeness_out[node],
        "betweenness": betweenness[node],
        "pagerank": pagerank[node],
        "out_neighbor_count": len(neighbors),
        "out_neighbor_balance_valid_count": len(neighbor_balances),
        "out_neighbor_balance_missing_count": (
            len(neighbors) - len(neighbor_balances)
        ),
        "out_neighbor_balance_mean": neighbor_mean,
        "out_neighbor_balance_std": neighbor_std,
        "out_neighbor_balance_min": neighbor_min,
        "out_neighbor_balance_max": neighbor_max,
        "out_neighbor_balance_weighted_mean": weighted_mean,
    })

graph_features = pd.DataFrame(rows)
node_features = accounts.merge(
    graph_features, on="account_id", how="left", validate="one_to_one"
)

print(node_features.sort_values("account_id").to_string(index=False))
print("Nodes:", G.number_of_nodes(), "Edges:", G.number_of_edges())
print("Density:", nx.density(G))
~~~

### 8.1. Những chi tiết cần hiểu trong ví dụ

1. **Đồ thị có hướng:** cạnh A → C không đồng nghĩa C → A. In-degree và out-degree được tính riêng.
2. **Gộp cạnh:** hai giao dịch A → C được gộp thành một cạnh trong DiGraph; amount_sum là 75 và event_count là 2. Out-degree của A đếm một đối tác C, còn out_event_count đếm hai sự kiện.
3. **Thời gian:** giao dịch ngày 11/10 bị loại vì xảy ra sau T0. Bộ lọc cũng yêu cầu available_at không muộn hơn T0.
4. **Strength:** in/out-strength là tổng amount_sum trên các cạnh tương ứng, không phải số đối tác.
5. **Closeness:** ví dụ dùng graph đảo chiều để tính khoảng cách đi ra từ một nút theo quy ước closeness của NetworkX trên directed graph.
6. **Betweenness:** đang tính không trọng số. Không truyền amount_sum làm distance vì số tiền không phải chi phí đường đi.
7. **PageRank:** dùng amount_sum như trọng số truyền điểm; đây là giả định rằng giao dịch lớn đóng góp liên kết mạnh hơn.
8. **Láng giềng:** chỉ dùng out-neighbors và thuộc tính balance của họ. Nút không có láng giềng có mean/std là NaN; std cần ít nhất hai giá trị hợp lệ.

Ví dụ rút gọn giả định balance đã là snapshot sẵn có tại T0. Nếu balance thay đổi theo thời gian, phải lấy đúng giá trị as-of T0 cho từng nút thay vì dùng giá trị mới nhất hiện tại.

### 8.2. Mở rộng cho đặc trưng cạnh

Với một giao dịch mục tiêu từ A tới B, có thể ghép đặc trưng của hai đầu mút:

~~~python
def make_transaction_features(source, target, graph, node_feature_table):
    by_node = node_feature_table.set_index("account_id")
    common_out_neighbors = (
        set(graph.successors(source))
        & set(graph.successors(target))
    )

    source_features = by_node.loc[source]
    target_features = by_node.loc[target]

    return {
        "source_out_degree": source_features["out_degree"],
        "target_in_degree": target_features["in_degree"],
        "source_pagerank": source_features["pagerank"],
        "target_pagerank": target_features["pagerank"],
        "common_out_neighbor_count": len(common_out_neighbors),
        "out_degree_difference": (
            source_features["out_degree"] - target_features["out_degree"]
        ),
    }
~~~

Hàm trên chỉ minh họa cách ghép feature hai đầu mút và số láng giềng chung. Trước khi dùng trong link prediction hoặc dự đoán giao dịch, graph phải được dựng **sau khi loại cạnh mục tiêu** và chỉ từ lịch sử có sẵn tại T0. Nếu giao dịch hiện tại đã được thêm vào graph, số degree hoặc common neighbors có thể tiết lộ chính giao dịch đang cần đánh giá.

## 9. Chọn đặc trưng theo miền bài toán

Không nên đưa tất cả centrality và neighbor statistics vào mọi mô hình. Một feature tốt cần phản ánh một cơ chế có ý nghĩa, sẵn có trong hệ thống và được đánh giá trên dữ liệu phù hợp.

### 9.1. Phát hiện gian lận giao dịch

Đơn vị dự đoán có thể là giao dịch hoặc tài khoản tại T0.

| Đặc trưng | Câu hỏi nghiệp vụ |
| --- | --- |
| Source out-degree trong 1 giờ/24 giờ | Tài khoản gửi tới bao nhiêu đối tác gần đây? |
| Source out-strength | Tổng giá trị tiền gửi đi là bao nhiêu? |
| Target in-degree | Tài khoản nhận tiền từ bao nhiêu đối tác? |
| Neighbor account-age mean/min | Đối tác có lịch sử lâu năm hay nhiều tài khoản mới? |
| Neighbor risk-rate | Tỷ lệ đối tác đã có nhãn rủi ro được xác nhận trước T0 là bao nhiêu? |
| Common-neighbor count | Hai tài khoản có chia sẻ đối tác nào không? |

Neighbor risk-rate chỉ hợp lệ khi nhãn đối tác đã được xác nhận và sẵn có tại T0. Nếu nhãn được điều tra sau giao dịch, dùng nó cho backtest sẽ tạo rò rỉ.

### 9.2. Hệ thống gợi ý

Với graph người dùng – sản phẩm:

- Degree sản phẩm: có bao nhiêu người dùng từng tương tác.
- In/out-degree người dùng: số sản phẩm đã tương tác hoặc số lượt được tương tác, tùy hướng cạnh.
- Mean rating của sản phẩm mà người dùng từng đánh giá.
- Neighbor product category distribution: phân phối danh mục sản phẩm trong nhóm sản phẩm liên quan.
- Common neighbors của người dùng và sản phẩm có thể hỗ trợ bài toán liên kết.

Phải xác định sự kiện tương tác nào được dùng: xem, nhấp, thêm giỏ hay mua. Các loại cạnh không đồng nghĩa và có thể cần trọng số hoặc quan hệ riêng.

### 9.3. Mạng trích dẫn và nghiên cứu

Với graph bài báo – trích dẫn:

- In-degree: số bài báo trích dẫn một bài.
- Out-degree: số tài liệu bài đó trích dẫn.
- PageRank: ảnh hưởng truyền qua mạng trích dẫn.
- Neighbor publication-year mean: tuổi tương đối của các tài liệu được trích dẫn hoặc trích dẫn bài đó.
- Neighbor topic distribution: lĩnh vực của các bài liên quan.

Mạng trích dẫn có tính thời gian mạnh: bài báo không thể được trích dẫn trước ngày xuất bản. Khi dự đoán mức độ ảnh hưởng trong tương lai, không dùng các trích dẫn xuất hiện sau mốc dự đoán.

### 9.4. Mạng thiết bị và hạ tầng

Trong mạng thiết bị:

- Degree có thể phản ánh số kết nối trực tiếp.
- Betweenness có thể chỉ ra thiết bị/nút trung gian.
- Closeness có thể phản ánh khả năng tiếp cận phần còn lại của mạng.
- Neighbor failure rate có thể mô tả tỷ lệ láng giềng từng lỗi trước T0.
- Neighbor load mean/std có thể mô tả tải của các thiết bị liên quan.

Các thống kê lỗi hoặc tải phải được tạo từ log đã sẵn có tại thời điểm dự đoán. Nếu một sự cố chưa được phát hiện tại T0 nhưng được gán nhãn sau đó, không được coi là thông tin lịch sử đã biết.

## 10. Quy trình xây dựng và đánh giá graph features

Một quy trình có thể tái tạo gồm:

1. **Xác định bài toán:** dự đoán node, edge hay graph; mốc T0 và đơn vị quan sát.
2. **Thiết kế schema graph:** node key, edge key, hướng, trọng số, self-loop và cách gộp cạnh.
3. **Tạo snapshot đúng thời điểm:** lọc event time và availability time.
4. **Tính feature:** degree, centrality, neighbor aggregation theo hướng và cửa sổ.
5. **Kiểm tra chất lượng:** node/edge trùng, nút cô lập, giá trị thiếu, miền số và quy tắc trọng số.
6. **Chia dữ liệu:** theo thời gian, node, edge hoặc graph phù hợp với triển khai.
7. **Huấn luyện baseline:** dùng feature phi đồ thị trước để có mốc so sánh.
8. **Thêm nhóm graph feature:** giữ nguyên split, nhãn, metric và quy trình tiền xử lý.
9. **Đánh giá:** so sánh hiệu năng ngoài mẫu và phân tích theo nhóm có/không có kết nối.
10. **Lưu lineage:** snapshot graph, quy tắc xây graph, phiên bản feature, code, thư viện và cấu hình.

### 10.1. Baseline và ablation

Để biết graph features có ích không, có thể thiết kế các cấu hình:

| Cấu hình | Feature |
| --- | --- |
| Baseline | Thuộc tính riêng của nút/cạnh, không dùng topology. |
| + Degree | Thêm in/out-degree, strength. |
| + Centrality | Thêm closeness, betweenness, PageRank hoặc thước đo phù hợp. |
| + Neighbor stats | Thêm mean/sum/std/count của thuộc tính láng giềng. |
| Full | Kết hợp nhóm feature đã được lựa chọn. |

Đây là phép **ablation**: thêm từng nhóm để xem nhóm nào tạo ra giá trị. Không thay đổi đồng thời thuật toán, split, nhãn và feature khác rồi quy toàn bộ chênh lệch cho graph features.

### 10.2. Chỉ số đánh giá

Chọn metric theo loại bài toán:

- **Phân loại:** ROC-AUC, Average Precision, precision/recall, F1, log loss hoặc calibration.
- **Hồi quy:** MAE, RMSE, $R^2$ và residual theo nhóm.
- **Link prediction:** ROC-AUC, Average Precision, precision@k/recall@k hoặc hit rate theo thiết kế lấy mẫu cặp âm.

Với bài toán mất cân bằng, accuracy có thể gây hiểu nhầm. Cần báo cáo metric chính, ngưỡng quyết định và chất lượng theo nhóm có degree thấp/cao, nút mới/nút cũ hoặc thành phần graph khác nhau.

### 10.3. Phân tích nhóm cold-start

Nút mới hoặc nút cô lập có ít hoặc không có láng giềng. Khi đó:

- Degree có thể bằng 0.
- Neighbor mean/std không xác định.
- Centrality có thể bằng 0 hoặc có giá trị theo quy ước thuật toán.
- Feature toàn graph có thể không giúp phân biệt nút mới.

Nên đánh giá riêng nhóm không có lịch sử, nhóm degree thấp và nhóm có kết nối dày. Nếu mô hình chỉ tốt với nút nhiều kết nối nhưng triển khai thường gặp nút mới, cần thêm feature phi đồ thị hoặc cơ chế fallback.

### 10.4. Chi phí tính toán và cập nhật

Degree và neighbor aggregation thường có thể tính khá hiệu quả bằng cách duyệt cạnh hoặc groupby. Betweenness, closeness hoặc eigenvector centrality có thể đắt hơn, đặc biệt trên graph lớn hoặc graph thay đổi liên tục.

Một số cách tổ chức:

- Tính theo snapshot định kỳ nếu độ trễ cập nhật cho phép.
- Dùng incremental update cho feature phù hợp khi cạnh mới xuất hiện.
- Ước lượng betweenness trên mẫu nguồn khi graph quá lớn.
- Cache feature theo node và snapshot ID.
- Chỉ tính những centrality thực sự giúp metric hoặc nghiệp vụ.

Nếu feature được tính hàng ngày, mô hình train và production cần cùng quy tắc snapshot, thời điểm cập nhật và phiên bản thuật toán. Một feature tính trên graph tháng trước không thể được coi như feature thời gian thực nếu triển khai cần phản ứng ngay.

### 10.5. Độ bao phủ graph và độ dài cửa sổ

Degree thấp có thể có hai nguyên nhân rất khác nhau: thực thể ít quan hệ thật, hoặc hệ thống chỉ thu thập được một phần quan hệ. Trước khi diễn giải, cần kiểm tra:

- Nguồn dữ liệu có bao phủ mọi khu vực, kênh và loại quan hệ không?
- Có thay đổi hệ thống ghi log trong giai đoạn quan sát không?
- Node ID có được hợp nhất nhất quán khi một thực thể có nhiều định danh không?
- Một nút không xuất hiện là nút cô lập thật hay chưa được thu thập?
- Graph được tạo trên toàn mạng hay chỉ một lát cắt của mạng?

Nếu chỉ quan sát một phần graph, degree, closeness và betweenness có thể bị đánh giá thấp hoặc thay đổi do cạnh bị thiếu. Đặc biệt, việc cắt graph theo khu vực có thể làm mất các đường đi đi qua vùng ngoài phạm vi.

Độ dài cửa sổ cũng ảnh hưởng count. Degree trong 7 ngày không so trực tiếp với degree trong 90 ngày. Khi thời gian quan sát giữa các thực thể khác nhau, có thể tạo thêm **tốc độ sự kiện**:

$$
\operatorname{event\_rate}(v)=
\frac{\operatorname{event\_count}(v)}
{\operatorname{exposure\_time}(v)},
$$

với exposure time là thời gian thực thể thực sự có thể được quan sát. Không dùng mẫu số 90 ngày nếu tài khoản chỉ hoạt động trong 10 ngày mà không có lý do nghiệp vụ; cần phân biệt chưa tồn tại, không hoạt động và không quan sát được.

Tốc độ chuẩn hóa không thay thế count. Một tài khoản có 2 giao dịch trong 1 ngày và tài khoản có 180 giao dịch trong 90 ngày có tốc độ trung bình giống nhau nhưng quy mô hoạt động và độ tin cậy thống kê khác nhau.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chọn hướng cạnh tùy tiện | In/out-degree và neighbor features bị đảo nghĩa. | Định nghĩa nguồn/đích theo nghiệp vụ trước. |
| Nhầm số cạnh với số đối tác | Degree bị phóng đại bởi nhiều sự kiện giữa cùng cặp nút. | Tách unique-neighbor degree và event count. |
| Coi trọng số giao dịch là khoảng cách đường đi | Closeness/betweenness có ý nghĩa sai. | Phân biệt strength và distance. |
| Chỉ dùng degree để đại diện mọi loại centrality | Bỏ lỡ vai trò cầu nối hoặc ảnh hưởng gián tiếp. | Chọn centrality theo câu hỏi và kiểm tra hiệu quả. |
| Tính centrality trên graph chứa cạnh tương lai | Feature tiết lộ thông tin chưa có tại T0. | Tạo snapshot point-in-time. |
| Giữ cạnh mục tiêu trong link prediction | Degree/common neighbors tiết lộ nhãn cạnh. | Loại cạnh holdout trước khi tính feature. |
| Dùng nhãn láng giềng chưa được xác nhận | Label leakage qua graph. | Chỉ dùng nhãn đã biết tại T0 hoặc dự đoán out-of-fold hợp lệ. |
| Gộp in-neighbor và out-neighbor | Mất ngữ nghĩa hướng. | Tính riêng từng hướng khi có ý nghĩa. |
| Gán neighbor mean bằng 0 cho nút cô lập | Nhầm không có thông tin với giá trị thực bằng 0. | Giữ NaN và cờ/count phù hợp. |
| Tính mean ID nút | Tạo feature không có ý nghĩa số học. | Tổng hợp thuộc tính có ý nghĩa của nút. |
| Đánh giá transductive nhưng tuyên bố inductive | Phóng đại khả năng dự đoán cho nút mới. | Ghi rõ graph và topology có sẵn trong từng split. |
| Không lưu snapshot/phiên bản graph | Không tái tạo được feature cũ. | Lưu snapshot ID, schema, code và tham số. |

## 12. Bài tập tự luyện

### Bài 1 — Degree và strength

Một tài khoản A có các giao dịch đi:

| Đối tác nhận | Số giao dịch | Tổng tiền |
| --- | ---: | ---: |
| B | 3 | 90 triệu |
| C | 1 | 20 triệu |
| D | 2 | 40 triệu |

a. Out-degree theo số đối tác duy nhất của A là bao nhiêu?

b. Out-event-count là bao nhiêu?

c. Out-strength theo tổng tiền là bao nhiêu?

d. Nếu chuẩn hóa out-degree trong graph có 11 nút, degree centrality là bao nhiêu?

### Bài 2 — Chọn centrality

Trong mạng giao thông, nút A có nhiều kết nối trực tiếp; nút B chỉ có hai kết nối nhưng là cầu duy nhất giữa hai khu vực.

Thước đo nào có thể làm nổi bật vai trò cầu nối của B? Vì sao degree chưa đủ?

### Bài 3 — Thống kê láng giềng

Tài khoản A chuyển tiền tới ba tài khoản có số dư [100, 200, 900] triệu.

a. Tính neighbor count và mean.

b. Tính median.

c. Vì sao mean và median khác nhau? Nếu một tài khoản không có láng giềng, mean nên được xử lý thế nào?

### Bài 4 — Rò rỉ theo thời gian

Một giao dịch xảy ra lúc 09:00, được hệ thống ghi nhận lúc 09:20. Mô hình cần dự đoán lúc 09:10.

Giao dịch này có được dùng để tính degree/strength tại T0 không? Giải thích bằng event time và availability time.

### Bài 5 — Link prediction

Bạn muốn dự đoán cạnh A–B có xuất hiện trong tháng tới không. Nếu tính common neighbors trên graph có chứa cạnh A–B thì có vấn đề gì? Hãy mô tả quy trình chia cạnh và dựng graph để tránh leakage.

### Bài 6 — Hướng cạnh

Trong mạng trích dẫn, cạnh A → B nghĩa là A trích dẫn B. In-degree và out-degree của B có ý nghĩa gì? Vì sao không nên gộp hai giá trị?

### Bài 7 — Transductive và inductive

Một mô hình được đánh giá trên graph có sẵn topology của cả train và test nodes, nhưng chỉ dùng nhãn train. Kết quả đó phản ánh thiết lập nào? Nếu triển khai cho nút hoàn toàn mới, cần thay đổi đánh giá ra sao?

### Bài 8 — Thiết kế ablation

Bạn có baseline với thuộc tính tài khoản. Hãy đề xuất ba cấu hình thêm graph features để biết degree, centrality và neighbor stats đóng góp như thế nào. Nêu những yếu tố cần giữ cố định khi so sánh.

### Gợi ý tự đối chiếu

1. (a) Out-degree = 3 đối tác. (b) Out-event-count = 3 + 1 + 2 = 6 sự kiện. (c) Out-strength = 90 + 20 + 40 = 150 triệu. (d) Degree centrality = 3/(11-1) = 0,3.
2. Betweenness centrality có thể làm nổi bật B vì B nằm trên nhiều đường đi ngắn nhất giữa hai vùng. Degree chỉ đếm kết nối trực tiếp và có thể thấp dù nút là cầu nối quan trọng.
3. (a) Count = 3; mean = (100+200+900)/3 = 400 triệu. (b) Median = 200 triệu. (c) Giá trị 900 làm mean tăng; median ít nhạy với ngoại lệ. Không có láng giềng thì mean không xác định, nên giữ NaN và cờ/count thay vì mặc định 0.
4. **Không.** Event time trước T0 nhưng availability time sau T0. Hệ thống chưa biết giao dịch khi dự đoán, nên đưa vào graph là temporal leakage.
5. Loại cạnh A–B khỏi graph quan sát trước khi tính degree/common neighbors; chia cạnh mục tiêu thành train/validation/test theo thiết kế (ưu tiên theo thời gian nếu dự đoán tương lai); chỉ tính feature trên graph được phép quan sát và đánh giá trên các cặp giữ lại.
6. In-degree của B là số bài báo trích dẫn B; out-degree của B là số tài liệu B trích dẫn. Một giá trị đo mức độ được trích dẫn, giá trị kia đo số tài liệu B tham chiếu.
7. Đây là transductive setup nếu topology test nodes thực sự có sẵn nhưng nhãn test không được dùng. Muốn đánh giá inductive, cần giữ riêng các nút test khỏi graph huấn luyện và kiểm tra quy tắc tạo feature cho nút mới.
8. Ví dụ: baseline; baseline + degree/strength; baseline + degree + centrality; baseline + degree + centrality + neighbor stats. Giữ cùng snapshot, nhãn, split, thuật toán, tham số, metric và preprocessing; chỉ thêm từng nhóm feature theo ablation.

## 13. Checklist trước khi đưa graph features vào mô hình

- [ ] Đã định nghĩa rõ node, edge, hướng, trọng số, self-loop và quy tắc cạnh lặp?
- [ ] Đã xác định đơn vị dự đoán là node, edge hay graph?
- [ ] Đã lọc cạnh theo event time và availability time tại T0?
- [ ] Nếu dự đoán cạnh, đã loại cạnh mục tiêu khỏi graph dùng để tính feature?
- [ ] Đã tách in-neighbor và out-neighbor khi hướng có ý nghĩa?
- [ ] Đã phân biệt số đối tác, số sự kiện và weighted strength?
- [ ] Đã chọn centrality theo câu hỏi, hiểu cách chuẩn hóa và chi phí tính toán?
- [ ] Đã phân biệt trọng số strength với khoảng cách dùng cho shortest path?
- [ ] Đã xử lý nút cô lập, thuộc tính láng giềng thiếu và nhóm ít kết nối?
- [ ] Neighbor labels chỉ dùng khi đã được xác nhận và sẵn có tại thời điểm dự đoán?
- [ ] Đã nêu rõ thiết lập transductive hay inductive?
- [ ] Đã so sánh baseline và graph features trên cùng split, nhãn và metric?
- [ ] Đã đánh giá riêng nhóm cold-start và các nhóm degree thấp/cao?
- [ ] Đã lưu graph snapshot ID, feature definition, code và tham số?

## 14. Tổng kết

Đồ thị bổ sung cấu trúc quan hệ mà bảng dữ liệu phẳng có thể không thể hiện. **Degree** đo số kết nối trực tiếp; **centrality** mô tả vị trí và vai trò của nút trong mạng; **neighbor aggregation** tổng hợp thuộc tính của các nút kề để tạo ngữ cảnh cho đối tượng đang dự đoán.

Các đặc trưng này chỉ đáng tin khi graph được xây dựng đúng ngữ nghĩa: xác định rõ nút, cạnh, hướng, trọng số, thời điểm và đơn vị quan sát. Trong bài toán dự đoán, phải mô phỏng đúng thông tin có sẵn tại T0, loại cạnh mục tiêu khi cần, không dùng nhãn láng giềng chưa biết và chọn đúng thiết lập transductive/inductive.

Cuối cùng, graph features không tự động làm mô hình tốt hơn. Hãy so sánh baseline với từng nhóm đặc trưng trên cùng dữ liệu và quy trình đánh giá, phân tích cả nhóm cold-start và lưu đầy đủ phiên bản graph. Khi được xây dựng và kiểm chứng đúng cách, degree, centrality và thống kê láng giềng giúp mô hình học máy cổ điển khai thác thêm thông tin quan hệ có ý nghĩa.
