# A-star và vai trò của chi phí đã đi cùng chi phí ước lượng

Trong nhiều bài toán AI, hệ thống phải **tìm một chuỗi hành động** để đi từ trạng thái ban đầu đến đích: chọn tuyến đường, lập kế hoạch công việc, giải mê cung hoặc xác định thứ tự học các chủ đề có điều kiện tiên quyết. Nếu có thể mô hình hóa trạng thái, hành động, chi phí và mục tiêu, ta có thể sử dụng **tìm kiếm heuristic** thay vì huấn luyện một mô hình học máy để dự đoán trực tiếp lời giải.

**A-star (A\*)**, thường viết là **A\***, là thuật toán tìm kiếm ưu tiên kết hợp hai nguồn thông tin: **chi phí thực tế đã đi** và **chi phí ước lượng còn lại**. Sự kết hợp đó là trọng tâm của bài học trong chương *Tìm kiếm heuristic*.

Sau bài học, người học có thể giải thích \(g\), \(h\), \(f\); truy vết thứ tự mở rộng nút của A\*; phân biệt heuristic *admissible* và *consistent*; cài đặt A\* trên đồ thị có trọng số; và phân tích khi nào thuật toán có thể bảo đảm đường đi tối ưu.

## 1. Từ bài toán thực tế đến bài toán tìm kiếm

Một bài toán tìm kiếm trạng thái có thể mô tả bằng:

| Thành phần | Ý nghĩa | Ví dụ tuyến đường |
| --- | --- | --- |
| **Trạng thái** \(s\) | Thông tin đủ xác định các bước tiếp theo | Giao lộ hiện tại, và nhiên liệu còn lại nếu có ràng buộc nhiên liệu |
| **Trạng thái xuất phát** \(s_0\) | Điểm bắt đầu | Nút `S` |
| **Hành động** \(a\) | Bước chuyển hợp lệ | Đi qua một đoạn đường |
| **Hàm chuyển trạng thái** \(T(s,a)\) | Trạng thái nhận được sau hành động | Từ `S` tới `A` |
| **Phép kiểm tra đích** | Điều kiện kết thúc thành công | Đến nút `G` |
| **Chi phí cạnh** \(c(s,a,s')\) | Chi phí của một hành động | Độ dài, thời gian hoặc năng lượng di chuyển |

Nếu đường đi có các bước \(s_0\to s_1\to\cdots\to s_k\), tổng chi phí là:

\[
C(s_0\leadsto s_k)=\sum_{i=0}^{k-1}c(s_i,a_i,s_{i+1}).
\]

Ví dụ, hai đường đi đến cùng đích có thể lần lượt dài **2 cạnh với chi phí 10** và **4 cạnh với chi phí 6**. Nếu mục tiêu là tổng chi phí thấp nhất, số bước ít hơn không đồng nghĩa tốt hơn. A\* được thiết kế để giải bài toán **tối thiểu tổng chi phí đường đi** theo một hàm chi phí được xác định trước.

Thuật toán tìm kiếm không mặc nhiên biết đường tốt nhất. Nó phải lựa chọn **nút nào sẽ mở rộng tiếp theo** trong tập các nút đã phát hiện nhưng chưa xử lý xong, gọi là *frontier* hoặc *open list*.

## 2. Ba đại lượng cốt lõi: \(g(n)\), \(h(n)\) và \(f(n)\)

Tại một nút tìm kiếm \(n\), A\* tính:

\[
\boxed{f(n)=g(n)+h(n)}.
\]

| Ký hiệu | Diễn giải | Thuộc loại thông tin nào? |
| --- | --- | --- |
| \(g(n)\) | **Chi phí đã đi** từ nút xuất phát đến nút \(n\) theo đường đang ghi nhận | Giá trị tính được từ những cạnh đã đi qua |
| \(h(n)\) | **Chi phí ước lượng còn lại** từ trạng thái tại \(n\) tới một đích | Heuristic, chưa phải chi phí tương lai đã biết |
| \(f(n)\) | Ước lượng tổng chi phí của một đường đi tới đích **đi qua** \(n\) | Mức ưu tiên để chọn nút mở rộng |

Trong cách triển khai phổ biến, **A\* chọn nút có \(f\) nhỏ nhất** trong frontier. Nếu nhiều nút cùng \(f\), thuật toán cần một quy tắc phá hòa (*tie-breaking*) xác định hoặc chấp nhận rằng thứ tự mở rộng có thể khác nhau.

### 2.1. Vai trò của \(g(n)\): những gì thực sự đã tốn

\(g(n)\) được cập nhật khi đi từ nút \(n\) sang nút kế tiếp \(n'\):

\[
g(n')=g(n)+c(n,a,n').
\]

Với nút xuất phát, \(g(s_0)=0\). Nếu đến cùng một trạng thái qua hai đường, ta có thể nhận hai giá trị \(g\) khác nhau. Khi cần tối ưu tổng chi phí, đường có \(g\) nhỏ hơn thường là ứng viên tốt hơn để tiếp tục, nếu **trạng thái đầy đủ** và chi phí tương lai chỉ phụ thuộc trạng thái đó.

\(g\) giúp tránh một sai lầm của tìm kiếm chỉ dựa trên “còn gần đích bao nhiêu”: thuật toán có thể thấy một nút rất gần đích nhưng đã chi quá nhiều để đến đó.

### 2.2. Vai trò của \(h(n)\): định hướng tới đích

\(h(n)\) ước lượng lượng chi phí phải trả **từ nút hiện tại trở đi**. Có thể lấy từ hình học (khoảng cách đường chim bay), một bài toán nới lỏng ràng buộc (*relaxed problem*), hoặc một ước lượng được học từ dữ liệu. Heuristic phải được định nghĩa trên cùng **đơn vị chi phí** với \(g\) mới có thể cộng có ý nghĩa.

Ví dụ, nếu \(g\) tính bằng **phút**, còn \(h\) tính bằng **kilômét**, biểu thức \(g+h\) không đại diện cho tổng thời gian. Cần chuyển ước lượng khoảng cách thành cận dưới của thời gian bằng một giả định có cơ sở, chẳng hạn chia cho tốc độ tối đa khả thi đã được xác nhận.

### 2.3. Vai trò của \(f(n)\): cân bằng quá khứ và tương lai

Giả sử đang so sánh hai nút:

| Nút | \(g\) đã đi | \(h\) còn lại | \(f=g+h\) |
| --- | ---: | ---: | ---: |
| `X` | 8 | 1 | 9 |
| `Y` | 3 | 4 | 7 |

Chỉ dựa vào \(h\) thì `X` hấp dẫn hơn; A\* lại ưu tiên `Y` vì tổng chi phí ước lượng **7 nhỏ hơn 9**. Mục tiêu của A\* không phải luôn đến nút *trông gần đích nhất*, mà là ưu tiên các **đường hoàn chỉnh có triển vọng tổng chi phí thấp**.

> Khi \(h(n)=0\) ở mọi trạng thái, A\* ưu tiên chỉ theo \(g(n)\) và trở thành **uniform-cost search (UCS)** về nguyên lý chọn nút. Khi chỉ dùng \(h(n)\) để chọn nút, ta có **greedy best-first search**, một chiến lược khác và nhìn chung không bảo đảm đường đi có chi phí thấp nhất.

## 3. Ví dụ xuyên suốt: tính \(f\) trên đồ thị có trọng số

Xét đồ thị có hướng sau. Mỗi cạnh ghi chi phí, đơn vị quy ước là **điểm chi phí**; các số trong bảng heuristic là ước lượng tới đích `G`:

```mermaid
flowchart LR
    S((S)) -->|2| A((A))
    S -->|1| B((B))
    A -->|2| C((C))
    A -->|6| D((D))
    B -->|1| E((E))
    B -->|20| G((G))
    C -->|2| D
    C -->|8| G
    D -->|2| G
    E -->|1| F((F))
    F -->|20| G
```

| Trạng thái | `S` | `A` | `B` | `C` | `D` | `E` | `F` | `G` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| \(h\) ước lượng còn lại | 6 | 5 | 10 | 3 | 2 | 10 | 9 | 0 |

Các số \(h\) được cung cấp **để học cách chạy thuật toán**; trong ứng dụng thật, cần nêu rõ cơ sở tạo ra chúng và kiểm tra điều kiện để kết luận tối ưu. Đồ thị có một lộ trình tối ưu:

\[
S\rightarrow A\rightarrow C\rightarrow D\rightarrow G,
\qquad C^*=2+2+2+2=8.
\]

Ở đây \(C^*\) là chi phí tối ưu thực sự từ `S` tới `G`. Trước khi chạy tìm kiếm, thuật toán **không được giả định đã biết** đường này; nó chỉ biết các cạnh được sinh trong quá trình mở rộng và bảng \(h\).

### 3.1. Truy vết theo từng bước

Ta kiểm tra đích **khi lấy nút hợp lệ khỏi frontier**. Nếu tìm được một đường rẻ hơn tới trạng thái đã phát hiện, cập nhật \(g\) và ưu tiên của trạng thái đó.

| Lần lấy ra | Nút được xử lý | \(g\) | \(h\) | \(f\) | Kết quả sau khi mở rộng |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | `S` | 0 | 6 | 6 | Sinh `A`: \(g=2,f=7\); `B`: \(g=1,f=11\). |
| 2 | `A` | 2 | 5 | 7 | Sinh `C`: \(g=4,f=7\); `D`: \(g=8,f=10\). |
| 3 | `C` | 4 | 3 | 7 | **Cải thiện `D`** thành \(g=6,f=8\); sinh `G`: \(g=12,f=12\). |
| 4 | `D` | 6 | 2 | 8 | **Cải thiện `G`** thành \(g=8,f=8\). |
| 5 | `G` | 8 | 0 | 8 | Đã tới đích; truy ngược nút cha và trả đường chi phí 8. |

Sau bước 3, frontier có bản ghi tốt nhất `D` với \(f=8\), trong khi `B` có \(f=11\). Do đó A\* **không phải mở rộng `B`** trước khi lấy được lời giải. Bản ghi cũ của `D` với \(g=8\) có thể còn trong hàng đợi ưu tiên; thuật toán cần bỏ qua khi lấy ra vì đã có bản ghi `D` tốt hơn với \(g=6\).

**Vì sao cập nhật `D`?** `S → A → D` tốn \(2+6=8\), nhưng `S → A → C → D` chỉ tốn \(2+2+2=6\). Nếu dùng tập `visited` và vĩnh viễn bỏ qua mọi lần đến lại `D` ngay khi nó được sinh ra, lời giải có thể kém tối ưu.

### 3.2. So với UCS và greedy best-first

- **UCS** dùng \(h=0\), ưu tiên chi phí đã đi. Trên chính đồ thị và thứ tự kề đã nêu, UCS còn mở rộng các nhánh `B`, `E`, `F` trước khi tới `G` với chi phí 8.
- **A\*** dùng thêm \(h\), ưu tiên `A`, `C`, `D` và dừng ở `G` với chi phí 8; ví dụ này giảm số nút được lấy ra hợp lệ từ **8 (UCS)** xuống **5 (A\*)**.
- **Greedy best-first** chỉ nhìn \(h\); có thể đi theo nhánh gần đích theo ước lượng nhưng tổng chi phí quá đắt. Nó không nhận được bảo đảm tối ưu chỉ vì \(h\) được gọi là “heuristic”.

Con số mở rộng trên phụ thuộc vào **đồ thị, thứ tự cạnh, cách phá hòa và thời điểm kiểm tra đích**. Một ví dụ thuận lợi không chứng minh rằng A\* luôn nhanh hơn UCS trong mọi bài toán.

## 4. Heuristic tốt cần thỏa những điều kiện nào?

Gọi \(h^*(s)\) là **chi phí tối ưu thật sự từ trạng thái \(s\) tới một đích**. Đây là giá trị lý tưởng nhưng thường khó tính trực tiếp; nếu đã biết chính xác cho mọi trạng thái thì phần lớn công việc tìm kiếm đã được giải quyết.

### 4.1. Admissible: không ước lượng vượt chi phí thật

Heuristic **admissible** (*chấp nhận được*) khi:

\[
0\leq h(s)\leq h^*(s)\quad\text{với mọi trạng thái có thể đi tới đích},
\qquad h(G)=0.
\]

Đối với những trạng thái không tới được đích, chi phí tối ưu có thể coi là vô hạn. Điều kiện không âm ở trên là quy ước hữu ích cho các heuristic chi phí phổ biến; bản chất yêu cầu để không đánh giá quá cao là \(h(s)\leq h^*(s)\).

Trong đồ thị ví dụ, chi phí tối ưu thật sự từ từng nút lần lượt là:

| Trạng thái | `S` | `A` | `B` | `C` | `D` | `E` | `F` | `G` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| \(h^*\) thực sự | 8 | 6 | 20 | 4 | 2 | 21 | 20 | 0 |
| \(h\) sử dụng | 6 | 5 | 10 | 3 | 2 | 10 | 9 | 0 |

Mọi \(h\) đều không lớn hơn \(h^*\), vì vậy heuristic trong ví dụ là admissible. Khi \(h\) không đánh giá quá cao, \(f(n)=g(n)+h(n)\) đóng vai trò **cận dưới** cho chi phí của mọi lời giải đi tiếp từ đường hiện tại tới \(n\). Đó là cơ sở của bảo đảm tối ưu trong những điều kiện tìm kiếm thích hợp.

Nếu \(h\) **đánh giá quá cao**, A\* có thể bỏ qua đường tối ưu. Ví dụ độc lập: `S → A` tốn 1, `A → G` tốn 1; `S → B` tốn 2, `B → G` tốn 2. Nếu đặt \(h(A)=100\), \(h(B)=0\), \(h(G)=0\), A\* có thể lấy `B` rồi `G` và trả chi phí 4, dù đường `S → A → G` chỉ tốn 2. Đó là ví dụ về **heuristic không admissible**.

### 4.2. Consistent: ước lượng thay đổi hợp lý qua từng cạnh

Heuristic **consistent** (*nhất quán*, còn gọi là *monotone*) khi với mọi cạnh từ \(s\) tới \(s'\):

\[
h(s)\leq c(s,a,s')+h(s'),\qquad h(G)=0.
\]

Điều kiện này tương tự **bất đẳng thức tam giác**: ước lượng từ \(s\) không được lớn hơn chi phí đi một bước tới \(s'\) cộng với ước lượng từ \(s'\). Với cạnh có chi phí không âm:

\[
f(s')=g(s)+c(s,a,s')+h(s')\geq g(s)+h(s)=f(s).
\]

Vì vậy \(f\) **không giảm dọc theo một đường đi** khi heuristic consistent. Với đích có \(h(G)=0\), consistency dẫn đến admissibility trên các đường đi đến đích (giả sử các điều kiện chi phí thông thường).

Kiểm tra vài cạnh của ví dụ:

- `S → A` (chi phí 2): \(h(S)=6\leq 2+h(A)=7\).
- `A → C` (chi phí 2): \(h(A)=5\leq 2+h(C)=5\).
- `C → D` (chi phí 2): \(h(C)=3\leq 2+h(D)=4\).
- `D → G` (chi phí 2): \(h(D)=2\leq 2+h(G)=2\).

Các cạnh còn lại cũng thỏa điều kiện, nên heuristic này **consistent**. Đây là giả định thuận lợi để A\* trên đồ thị xử lý tập trạng thái đã đóng (*closed set*) mà không phải mở lại trạng thái đã được lấy ra với đường tốt nhất.

### 4.3. Admissible chưa chắc consistent

Xét đồ thị nhỏ độc lập:

```text
S → A (3)     A → G (2)
S → B (1)     B → A (1)
               B → G (100)
```

Giả sử \(h(S)=4\), \(h(A)=0\), \(h(B)=3\), \(h(G)=0\). Chi phí tối ưu thật từ `S`, `A`, `B`, `G` lần lượt là **4, 2, 3, 0**, nên mọi giá trị \(h\) đều **admissible**. Tuy nhiên, cạnh `B → A` vi phạm consistency vì \(h(B)=3>1+h(A)=1\).

A\* có thể lấy `A` đầu tiên với \(g(A)=3,f(A)=3\), sau đó mới lấy `B` với \(g(B)=1,f(B)=4\). Từ `B` phát hiện đường tới `A` tốt hơn: \(g(A)=2\). Nếu đánh dấu `A` là “đã đóng” và **cấm mở lại**, thuật toán có thể trả đường `S → A → G` tốn **5**, thay vì `S → B → A → G` tốn **4**. Cách triển khai cho phép **reopen** `A` khi \(g\) được cải thiện sẽ tìm được đường đúng.

**Kết luận học thuật:** admissibility là điều kiện cận dưới của ước lượng; consistency là điều kiện mạnh hơn, hỗ trợ quản lý trạng thái đã mở rộng. Không được đồng nhất hai tính chất hoặc tuyên bố rằng mọi A\* graph search đều tối ưu dù bỏ qua đường đến trạng thái đã đóng.

## 5. Cấu trúc dữ liệu và quy trình A\* trên đồ thị

Một cách triển khai A\* thường dùng:

| Cấu trúc | Dữ liệu lưu | Mục đích |
| --- | --- | --- |
| `frontier` / `open` | Các bản ghi ứng viên được ưu tiên bằng \(f\) | Chọn nút hứa hẹn nhất để mở rộng |
| `best_g[state]` | Chi phí nhỏ nhất **đã tìm thấy** tới trạng thái | Quyết định có cập nhật đường đi tới trạng thái cũ không |
| `parent[state]` | Trạng thái đứng ngay trước trên đường tốt nhất hiện biết | Truy dựng chuỗi trạng thái khi gặp đích |
| `closed` *(tùy triển khai)* | Trạng thái đã mở rộng theo một quy tắc cụ thể | Tránh mở rộng lại nếu điều kiện thuật toán cho phép |

Với đồ thị có thể có nhiều đường tới cùng trạng thái, **khóa trạng thái** phải chứa đủ những thuộc tính ảnh hưởng tới tương lai. Trong bài toán robot có pin, `(vị_trí, pin_còn)` có thể là trạng thái; chỉ dùng `vị_trí` sẽ gộp nhầm hai tình huống có các hành động hợp lệ khác nhau.

### Khung giả mã

```text
A-STAR(start, goal, successors, h):
    frontier ← priority queue chứa (f=h(start), g=0, start)
    best_g[start] ← 0
    parent[start] ← null

    while frontier không rỗng:
        (f, g, state) ← lấy bản ghi có f nhỏ nhất
        if g > best_g[state]:
            continue                     // Bỏ bản ghi cũ, kém hơn
        if goal(state):
            return đường đi qua parent, g

        for mỗi (next_state, step_cost) từ state:
            new_g ← g + step_cost
            if new_g < best_g.get(next_state, vô_cùng):
                best_g[next_state] ← new_g
                parent[next_state] ← state
                đưa (new_g + h(next_state), new_g, next_state) vào frontier

    return không có đường tới đích
```

Giả mã này dùng **lazy duplicate handling**: nếu có đường tốt hơn, đưa thêm bản ghi mới vào hàng đợi ưu tiên; bản ghi cũ được bỏ khi lấy ra. Nó cho phép một trạng thái từng mở rộng được xử lý lại nếu \(g\) giảm, nên phù hợp cả khi cần *reopen* với heuristic admissible nhưng không consistent. Không cần xóa phần tử giữa heap, thao tác thường khó hoặc tốn kém.

**Thời điểm kiểm tra đích rất quan trọng:** với A\* tối ưu, không dừng chỉ vì vừa **sinh** ra `G`; nên kiểm tra khi lấy một bản ghi đích **hợp lệ** có ưu tiên nhỏ nhất khỏi frontier, dưới các giả định tối ưu của thuật toán. Trên ví dụ lớn, `G` được sinh đầu tiên với \(g=12\), nhưng sau đó cải thiện thành \(g=8\).

## 6. Cài đặt Python thuần có thể chạy trực tiếp

Đoạn mã dưới đây chỉ dùng thư viện chuẩn Python `heapq` và `itertools`. Nó sử dụng **cùng dữ liệu với mục 3**; có thể lưu vào một tệp `astar_demo.py` rồi chạy bằng Python 3. Với cạnh không âm và heuristic admissible, chiến lược cập nhật `best_g` phù hợp để tìm đường tối ưu trong đồ thị hữu hạn; heuristic consistent giúp tránh cần mở lại trạng thái đã mở rộng.

```python
import heapq
from itertools import count

# Mỗi cạnh là (trạng thái tiếp theo, chi phí bước), đều không âm.
graph = {
    "S": [("A", 2), ("B", 1)],
    "A": [("C", 2), ("D", 6)],
    "B": [("E", 1), ("G", 20)],
    "C": [("D", 2), ("G", 8)],
    "D": [("G", 2)],
    "E": [("F", 1)],
    "F": [("G", 20)],
    "G": [],
}

heuristic = {"S": 6, "A": 5, "B": 10, "C": 3,
             "D": 2, "E": 10, "F": 9, "G": 0}


def restore_path(parent, goal):
    path = []
    state = goal
    while state is not None:
        path.append(state)
        state = parent[state]
    return list(reversed(path))


def astar(graph, start, goal, h):
    if h[goal] != 0:
        raise ValueError("h(goal) must be zero")

    tie_breaker = count()
    frontier = [(h[start], next(tie_breaker), 0, start)]
    best_g = {start: 0}
    parent = {start: None}
    expanded = []

    while frontier:
        f, _, g, state = heapq.heappop(frontier)

        # Có đường khác rẻ hơn được phát hiện sau khi bản ghi này vào heap.
        if g > best_g[state]:
            continue

        expanded.append((state, g, h[state], f))
        if state == goal:
            return restore_path(parent, state), g, expanded

        for next_state, step_cost in graph.get(state, []):
            if step_cost < 0:
                raise ValueError("This A* example requires nonnegative costs")

            new_g = g + step_cost
            if new_g < best_g.get(next_state, float("inf")):
                best_g[next_state] = new_g
                parent[next_state] = state
                new_f = new_g + h[next_state]
                heapq.heappush(
                    frontier,
                    (new_f, next(tie_breaker), new_g, next_state),
                )

    return None, float("inf"), expanded


path, cost, expanded = astar(graph, "S", "G", heuristic)
print("Path:", " -> ".join(path) if path else None)
print("Cost:", cost)
print("Expanded:", expanded)
```

Kết quả kỳ vọng:

```text
Path: S -> A -> C -> D -> G
Cost: 8
Expanded: [('S', 0, 6, 6), ('A', 2, 5, 7), ('C', 4, 3, 7), ('D', 6, 2, 8), ('G', 8, 0, 8)]
```

Từng bộ bốn trong `Expanded` có dạng `(state, g, h, f)`. `tie_breaker` giúp heap chọn ổn định các phần tử bằng \(f\) mà không phải so sánh trực tiếp các đối tượng trạng thái. Trong ví dụ, mọi trạng thái là chuỗi nên việc so sánh vẫn có thể thực hiện, nhưng cấu trúc trên an toàn hơn nếu trạng thái là các đối tượng phức tạp.

Đoạn mã không tạo tập `closed` cố định; một trạng thái có thể được mở rộng lại khi có đường tới nó rẻ hơn. Đây là **chủ ý** để cách xử lý không làm mất đường tốt hơn với heuristic không consistent. Trong ứng dụng thật, cần làm rõ điều kiện về tập trạng thái, chi phí cạnh, giá trị heuristic và trường hợp không tìm thấy lời giải; với đồ thị rất lớn, bộ nhớ frontier và `best_g` cũng là giới hạn đáng kể.

### Thử so sánh với UCS

Thay bảng heuristic bằng:

```python
zero_heuristic = {state: 0 for state in graph}
ucs_path, ucs_cost, ucs_expanded = astar(
    graph, "S", "G", zero_heuristic
)
print(ucs_path, ucs_cost, [s for s, *_ in ucs_expanded])
```

Kết quả chi phí vẫn bằng **8**, nhưng với thứ tự kề và quy tắc phá hòa của mã này, UCS mở rộng theo thứ tự `S, B, A, E, F, C, D, G`. Điều này cho thấy **heuristic có thể giúp giảm việc mở rộng nhánh ít triển vọng**. Nó không thay đổi mục tiêu tối ưu tổng chi phí.

## 7. Vì sao A\* có thể tìm đường tối ưu?

Giả sử tất cả các chi phí cạnh **không âm**, bài toán có điều kiện hữu hạn hoặc điều kiện dừng cần thiết, heuristic là **admissible** và \(h(G)=0\). Tại một thời điểm trước khi đã chứng minh được lời giải tối ưu, luôn tồn tại một nút biên trên ít nhất một đường tối ưu chưa được hoàn tất. Với nút biên \(n\) trên đường đó (và đã ghi nhận chi phí đường đi tương ứng), ta có:

\[
f(n)=g(n)+h(n)\leq g(n)+h^*(n)=C^*.
\]

Nếu A\* lấy một đích \(G'\) khỏi frontier với \(g(G')>C^*\), thì vì \(h(G')=0\), \(f(G')=g(G')>C^*\). Nhưng một nút biên trên đường tối ưu còn có \(f\leq C^*\), mâu thuẫn với việc A\* lấy nút có \(f\) nhỏ nhất. Đây là trực giác cho bảo đảm tối ưu của A\* khi quản lý đường đi lặp đúng và các giả định nêu trên được thỏa mãn.

Lập luận trên **không nói** A\* luôn nhanh, luôn dùng ít bộ nhớ, hoặc luôn tối ưu nếu heuristic được học từ dữ liệu mà chưa kiểm chứng. A\* có thể phải lưu rất nhiều nút; nếu \(h\) kém thông tin, hành vi gần giống UCS. Nếu dùng đồ thị có chu trình và heuristic không consistent mà không cho phép cập nhật/mở lại đường tốt hơn, lập luận tối ưu cũng bị phá vỡ.

### Điều kiện áp dụng và những ngoại lệ cần nhớ

- **Chi phí cạnh:** ví dụ và cài đặt sử dụng chi phí không âm. Với không gian vô hạn, chỉ giả định “không âm” không tự bảo đảm dừng; một tập vô hạn cạnh chi phí 0 hoặc rất nhỏ có thể gây mở rộng vô hạn trước khi tới đích. Bảo đảm đầy đủ thường cần thêm điều kiện hữu hạn, giới hạn số nhánh hoặc cận dưới dương thích hợp cho chi phí bước.
- **Định nghĩa heuristic:** phải là cận dưới phù hợp với **mục tiêu đang tối ưu**. Heuristic đúng cho quãng đường chưa chắc đúng cho chi phí tài chính hoặc thời gian.
- **Graph search:** với heuristic consistent, có thể chốt chi phí của trạng thái khi lấy ra lần đầu theo nguyên tắc chuẩn. Với heuristic chỉ admissible, cần triển khai cho phép sửa đường đi và *reopen* khi cần.
- **Thời điểm dừng:** dừng ở đích lấy khỏi frontier hợp lệ theo \(f\) nhỏ nhất, không dừng vì vừa thấy đích khi sinh con.
- **Tính đúng của trạng thái:** hai nút có cùng tên hiển thị nhưng khác tài nguyên hoặc điều kiện hành động không nên bị gộp làm một trạng thái nếu điều đó ảnh hưởng tới chi phí tương lai.

## 8. Cách xây dựng heuristic có cơ sở

Một heuristic nên **rẻ để tính**, đủ nhiều thông tin để định hướng tìm kiếm và, nếu cần bảo đảm tối ưu, phải có cơ sở chứng minh không đánh giá quá cao.

### 8.1. Khoảng cách hình học

Nếu bài toán tìm đường ngắn nhất trên lưới chỉ cho phép đi bốn hướng với mỗi bước tốn một đơn vị, khoảng cách Manhattan từ ô \((x,y)\) đến đích \((x_G,y_G)\) là:

\[
h(x,y)=|x-x_G|+|y-y_G|.
\]

Trong lưới này, mỗi hành động làm thay đổi tối đa một đơn vị khoảng cách Manhattan. Vật cản có thể buộc đi vòng, nên khoảng cách Manhattan là **cận dưới** của số bước thật, và là heuristic admissible/consistent với chi phí bước 1.

Nếu cho phép đi **chéo**, dùng **dịch chuyển tức thời** hoặc có cạnh rẻ hơn quy tắc mỗi bước 1, khoảng cách Manhattan có thể **đánh giá quá cao**, không còn tự động admissible. Cần thiết kế lại cận dưới theo tập hành động và chi phí thực tế.

Với bản đồ có đoạn đường biểu diễn độ dài vật lý, khoảng cách đường thẳng Euclid thường là cận dưới của quãng đường di chuyển nếu các cạnh tuân theo khoảng cách hình học tương ứng. Nếu mục tiêu tối ưu **thời gian**, một cận dưới thời gian có thể là khoảng cách đường thẳng chia cho **tốc độ tối đa khả thi**; dùng tốc độ trung bình có thể tạo ước lượng vượt thời gian tốt nhất thật.

### 8.2. Nới lỏng ràng buộc

Một cách khác là giải bài toán **dễ hơn bài gốc** bằng cách bỏ bớt một số ràng buộc. Lời giải tối ưu của bài toán đã nới lỏng không thể đắt hơn lời giải tối ưu của bài toán gốc nếu mỗi lời giải hợp lệ của bài gốc cũng hợp lệ trong bài nới lỏng với cùng chi phí. Vì vậy, giá trị đó là ứng viên heuristic admissible.

Ví dụ, khi lập kế hoạch học có các môn tiên quyết, ta có thể tạm bỏ một số điều kiện tiên quyết để ước lượng **chi phí tối thiểu còn lại**. Tuy nhiên, cần chứng minh bài toán nới lỏng vẫn đo cùng đơn vị chi phí và thật sự chứa mọi lộ trình hợp lệ của bài toán gốc.

### 8.3. Heuristic từ dữ liệu hoặc học máy

Có thể huấn luyện mô hình ML ước lượng chi phí còn lại từ trạng thái và lịch sử đường đi. Cách này giúp khai thác dữ liệu nhưng **sai số dự đoán** có thể làm \(h\) đánh giá quá cao, khiến A\* mất bảo đảm tối ưu. Đánh giá trên tập test tốt không tự tương đương với chứng minh một cận dưới cho mọi trạng thái vận hành.

Nếu yêu cầu tối ưu tuyệt đối, có thể dùng một heuristic được chứng minh là cận dưới hoặc thiết kế cơ chế bảo vệ cận dưới. Nếu chấp nhận lời giải gần tối ưu để giảm thời gian, cần ghi rõ **chính sách đánh đổi** và đo độ lệch chi phí so với lời giải tốt nhất đã biết hoặc cận dưới có thể kiểm chứng.

## 9. So sánh A\* với các chiến lược liên quan

| Thuật toán | Ưu tiên mở rộng | Khi nào phù hợp | Lưu ý quan trọng |
| --- | --- | --- | --- |
| **Breadth-first search (BFS)** | Độ sâu nhỏ nhất | Mọi bước cùng chi phí, muốn ít bước nhất | Nếu chi phí cạnh khác nhau, ít bước không đồng nghĩa chi phí thấp nhất. |
| **Uniform-cost search (UCS)** | \(g(n)\) nhỏ nhất | Cạnh có chi phí không âm, chưa có heuristic hữu ích | Là trường hợp A\* với \(h=0\); có thể mở rộng nhiều nhánh xa đích. |
| **Greedy best-first** | \(h(n)\) nhỏ nhất | Muốn tìm nhanh lời giải có vẻ triển vọng, không yêu cầu tối ưu | Bỏ qua chi phí đã đi, có thể chọn đường rất đắt. |
| **A\*** | \(g(n)+h(n)\) nhỏ nhất | Có chi phí và heuristic hữu ích, cần kiểm soát tính tối ưu | Bảo đảm phụ thuộc admissibility/consistency và cách xử lý lặp. |
| **Weighted A\*** | \(g(n)+w h(n)\), thường \(w>1\) | Chấp nhận đánh đổi bảo đảm tối ưu để định hướng mạnh hơn | Heuristic nhân trọng số có thể vượt cận dưới; cần nêu rõ bảo đảm/giới hạn áp dụng. |

Ví dụ nhỏ cho điểm yếu của greedy: `S → X` tốn 9, `X → G` tốn 1, trong khi `S → Y` tốn 1, `Y → G` tốn 1. Nếu \(h(X)=0\), \(h(Y)=1\), greedy có thể đi qua `X` vì \(h(X)\) nhỏ hơn, rồi trả lời giải chi phí **10**. A\* xét \(f(X)=9\) và \(f(Y)=2\), ưu tiên đường qua `Y` và tìm chi phí **2**. Heuristic trong ví dụ này vẫn không đánh giá quá cao; yếu tố phân biệt là greedy **bỏ qua \(g\)**.

## 10. Hiệu năng, đánh giá và lỗi triển khai thường gặp

### 10.1. Đo hiệu năng đúng cách

Để so sánh heuristic, nên giữ nguyên **đồ thị, chi phí, trạng thái bắt đầu/đích, quy tắc xử lý lặp và điều kiện dừng**. Theo dõi:

- **Chi phí lời giải** và mức chênh so với chi phí tối ưu có thể kiểm chứng.
- **Số nút được mở rộng thực tế** và số bản ghi được lấy khỏi heap nhưng bỏ qua vì cũ.
- **Kích thước frontier lớn nhất**, bộ nhớ lưu `best_g` và `parent`.
- **Thời gian thực thi**, gồm thời gian tính heuristic: một \(h\) tốt nhưng quá đắt có thể không mang lại lợi ích thực tế.
- **Tính ổn định trên nhiều trường hợp**: không kết luận từ một đồ thị nhỏ và một lần chạy.

Trong không gian có hệ số phân nhánh \(b\) và lời giải ở độ sâu \(d\), số nút tiềm năng có thể tăng theo cấp số nhân với độ sâu. A\* không xóa bỏ giới hạn bùng nổ trạng thái, đặc biệt vì frontier và bảng các đường đã gặp có thể chiếm nhiều bộ nhớ. Heuristic giàu thông tin thường giảm số nút phải xem nhưng không bảo đảm thời gian nhỏ cho mọi trường hợp.

### 10.2. Các lỗi cần tránh

| Lỗi | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Dùng \(f=h\) và gọi là A\* | Bỏ qua chi phí đã đi; hành vi thành greedy | Luôn cộng \(g+h\). |
| Đặt \(h\) khác đơn vị với \(g\) | Ưu tiên không đại diện cho chi phí tổng hợp | Đồng nhất đơn vị và ý nghĩa tối ưu. |
| Dừng ngay khi **sinh** ra đích | Có thể trả đường chi phí cao hơn | Kiểm tra đích khi lấy bản ghi hợp lệ khỏi frontier. |
| Đánh dấu `visited` lúc sinh và không cho cập nhật | Loại mất đường tốt hơn tới trạng thái cũ | Lưu `best_g`, cập nhật khi \(g\) giảm. |
| Không bỏ qua bản ghi cũ trong heap | Mở rộng đường kém hơn hoặc báo sai đường đi | So sánh \(g\) của bản ghi với `best_g`. |
| Cấm reopen với heuristic không consistent | Có thể mất tối ưu dù heuristic admissible | Cho phép mở lại khi có \(g\) tốt hơn, hoặc chứng minh consistency. |
| Cho rằng heuristic “khá chính xác” là admissible | Một số trạng thái bị ước lượng quá cao | Chứng minh cận dưới hoặc không tuyên bố tối ưu. |
| Gộp các trạng thái có tài nguyên khác nhau | Loại mất hành động hoặc lời giải khả thi | Thiết kế khóa trạng thái chứa đủ thông tin ảnh hưởng tới tương lai. |
| Tối ưu theo đường ngắn nhất nhưng dùng chi phí khác | Đúng thuật toán nhưng sai bài toán nghiệp vụ | Định nghĩa rõ chi phí và tiêu chí quyết định ngay từ đầu. |

## 11. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Truy vết \(g\), \(h\), \(f\)

Dùng đồ thị và bảng \(h\) ở mục 3. Không xem lại bảng truy vết, hãy:

1. Tính \(f\) của `A`, `B` ngay sau khi mở rộng `S` và chỉ ra nút được ưu tiên.
2. Tính \(g\) của `D` khi sinh từ `A`, rồi tính lại khi sinh từ `C`. Giải thích vì sao phải cập nhật `D`.
3. Cho biết thứ tự lấy các nút hợp lệ khỏi frontier tới khi gặp `G` và đường đi cuối.
4. Chạy đoạn mã Python với heuristic bằng 0; so sánh số lần mở rộng và giải thích sự khác biệt.

### Bài tập 2 — Kiểm tra tính chất heuristic

Vẫn dùng đồ thị mục 3:

1. Kiểm tra bất đẳng thức consistency tại các cạnh `S → B`, `A → D`, `B → E`, `E → F`.
2. Đổi riêng \(h(C)\) từ 3 thành **5**. Hãy xác định bảng \(h\) mới còn admissible và consistent hay không.
3. Với bài toán đường đi bốn hướng trên lưới đơn vị có vật cản, giải thích vì sao khoảng cách Manhattan là cận dưới. Nêu một thay đổi quy tắc di chuyển làm lập luận này không còn đúng.

### Bài tập 3 — Tình huống thiết kế

Một nền tảng đào tạo có đồ thị các chủ đề, mỗi cạnh là bước học một chủ đề và chi phí là **thời gian ước lượng tính bằng giờ**. Người học muốn đạt tập kỹ năng đích với thời lượng ít nhất. Hãy trình bày:

1. Một cách mô tả trạng thái đủ chứa thông tin về **những kỹ năng đã đạt**, thay vì chỉ chủ đề vừa học.
2. Ý tưởng xây dựng một heuristic là **cận dưới số giờ còn lại**, tránh cộng trùng những chủ đề có thể cùng đáp ứng nhiều mục tiêu.
3. Rủi ro nếu dùng một mô hình ML dự đoán thời gian học còn lại rồi mặc nhiên coi giá trị dự đoán là admissible.

### Gợi ý tự đối chiếu

**Bài 1:** Sau `S`, `A` có \(g=2,h=5,f=7\); `B` có \(g=1,h=10,f=11\) nên chọn `A`. Đường qua `A` tới `D` có \(g=8\); qua `A → C → D` có \(g=6\), phải thay đường cũ. Thứ tự hợp lệ là `S, A, C, D, G`; đường cuối `S → A → C → D → G`, tổng chi phí **8**. Với \(h=0\), cách phá hòa đã cho làm UCS lấy **8** trạng thái thay vì **5**.

**Bài 2:** `S → B`: \(6\leq1+10\); `A → D`: \(5\leq6+2\); `B → E`: \(10\leq1+10\); `E → F`: \(10\leq1+9\), đều đúng. Nếu đổi \(h(C)=5\), trong khi \(h^*(C)=4\), heuristic **không admissible**. Cạnh `A → C` vẫn thỏa \(5\leq2+5\), nhưng cạnh `C → D` vi phạm \(5\leq2+2\), nên **không consistent**. Manhattan là cận dưới vì mỗi bước bốn hướng giảm tối đa một đơn vị; nếu thêm bước chéo chi phí 1, có thể đi từ `(0,0)` đến `(1,1)` trong một bước dù Manhattan bằng 2.

**Bài 3:** Một trạng thái có thể chứa `frozenset` các kỹ năng đã đạt và các tài nguyên/ràng buộc ảnh hưởng bước tiếp theo. Heuristic cần dựa trên bài toán được nới lỏng **có chứng minh cận dưới**; cộng chi phí riêng cho từng kỹ năng có thể đếm một môn học nhiều lần nếu môn đó cung cấp nhiều kỹ năng. Một ước lượng ML trung bình tốt vẫn có thể **đánh giá quá cao** ở vài trạng thái, làm mất bảo đảm tối ưu của A\*.

## 12. Ghi nhớ khi áp dụng A\*

Trước khi chọn A\*, cần trả lời những câu hỏi sau:

1. **Đang tối ưu chi phí gì?** Quãng đường, thời gian, năng lượng hay tổ hợp tiêu chí? Những đại lượng này có đơn vị nhất quán không?
2. **Trạng thái đã đủ thông tin chưa?** Hai đường tới cùng trạng thái có thật sự chia sẻ cùng khả năng hành động và chi phí tương lai không?
3. **\(g\) đã được cập nhật đúng chưa?** Thuật toán có chấp nhận đường rẻ hơn đến trạng thái đã phát hiện không?
4. **\(h\) lấy từ đâu?** Có cơ sở admissible/consistent nếu cần bảo đảm tối ưu không? Nếu chỉ là ước lượng từ dữ liệu, đã phân tích sai số và giới hạn chưa?
5. **Dừng ở thời điểm nào?** Có lấy đích khỏi hàng đợi ưu tiên theo đúng quy tắc trước khi kết luận tối ưu không?
6. **Đã đo thực nghiệm chưa?** So sánh với UCS, kiểm tra chi phí lời giải, số nút mở rộng, thời gian và bộ nhớ trên nhiều trường hợp đại diện.

**Công thức \(f(n)=g(n)+h(n)\) là trung tâm của A\*.** \(g\) giữ thuật toán gắn với chi phí đã thực sự phát sinh; \(h\) đưa tri thức ước lượng về đích vào quá trình lựa chọn; \(f\) phối hợp hai nguồn để ưu tiên đường đi triển vọng. Tính đúng đắn còn phụ thuộc định nghĩa trạng thái, điều kiện heuristic và cách quản lý trạng thái lặp. Hiểu các yếu tố đó giúp chọn giữa tìm kiếm, suy luận hoặc kết hợp học máy với tìm kiếm trong một hệ thống AI thực tế.
