# Tìm kiếm hai chiều và điều kiện xây dựng trạng thái ngược

## 1. Đặt vấn đề và mục tiêu học tập

Giả sử một robot phải tìm đường từ khu nhận hàng đến khu đóng gói trong kho. Nếu chỉ tìm từ vị trí xuất phát, thuật toán có thể phải khám phá rất nhiều lối rẽ trước khi gặp đích. Khi **đã biết rõ đích** và **có thể xác định những trạng thái dẫn đến đích**, ta có thể tìm đồng thời từ hai phía rồi ghép hai nửa đường đi. Đó là ý tưởng của **tìm kiếm hai chiều (bidirectional search)**.

Trong học phần **AI_MACHINE_LEARNING**, kỹ thuật này thuộc nhánh chuyển bài toán thực tế thành **bài toán tìm kiếm và suy luận**. Nó cũng cho thấy một bước quan trọng khi mô hình hóa vấn đề: lựa chọn trạng thái và hành động đúng quyết định thuật toán nào có thể áp dụng. Phân biệt đúng các giả định của thuật toán tìm kiếm giúp ta tránh một lời giải có vẻ hợp lệ về mặt đồ thị nhưng không thực hiện được trong thế giới thật. Khi hệ thống kết hợp dự đoán học máy với lập kế hoạch, bước xác minh tính hợp lệ của các chuyển trạng thái vẫn cần thiết.

Sau bài học, người học có thể:

- Giải thích tìm kiếm hai chiều khác tìm kiếm một chiều ra sao, và khi nào nó có thể giảm số trạng thái phải khảo sát.
- Phân biệt **trạng thái đích**, **trạng thái tiền nhiệm (predecessor)** và **hành động đảo ngược**.
- Xác định điều kiện để sinh trạng thái ngược đúng, đặc biệt trong đồ thị **có hướng**, có giới hạn tài nguyên hoặc có nhiều trạng thái đích.
- Mô phỏng và cài đặt **bidirectional BFS** cho đồ thị hữu hạn, cạnh có chi phí đồng nhất.
- Phát hiện các lỗi thường gặp khi gặp hai phía tìm kiếm, ghép đường đi, tối ưu chi phí và dùng phép đảo trạng thái không hợp lệ.

## 2. Ôn lại biểu diễn bài toán tìm kiếm

Một bài toán tìm kiếm trạng thái xác định có thể được mô tả bằng:

**P = (S, s₀, A, T, G, c)**

| Ký hiệu | Vai trò |
| --- | --- |
| **S** | Không gian trạng thái được phép biểu diễn |
| **s₀ ∈ S** | Trạng thái ban đầu |
| **A(s)** | Tập hành động được phép thực hiện tại s |
| **T(s, a)** | Trạng thái thu được khi thực hiện hành động hợp lệ a ở s |
| **G ⊆ S** | Tập trạng thái thỏa điều kiện mục tiêu |
| **c(s, a, s′)** | Chi phí thực hiện một bước chuyển hợp lệ từ s sang s′ |

Nếu coi mỗi trạng thái là một đỉnh và mỗi chuyển tiếp hợp lệ là một cạnh có hướng, ta thu được **đồ thị trạng thái**. Định nghĩa:

**Succ(u) = {v ∈ S | tồn tại a ∈ A(u): T(u, a) = v}**.

Đây là tập **trạng thái kế tiếp** từ u, thường được dùng trong BFS/DFS tìm từ đầu đến đích.

Tương tự:

**Pred(v) = {u ∈ S | tồn tại a ∈ A(u): T(u, a) = v}**.

Đây là tập **trạng thái tiền nhiệm** của v: những trạng thái **có một hành động tiến hợp lệ để tới v**. Tập này là cơ sở cho tìm kiếm từ đích về đầu.

> Đặc biệt quan trọng: **Pred(v) không nhất thiết bằng Succ(v)**. Trong đồ thị có hướng, đường đi **u → v** không có nghĩa là có thể thực hiện hành động **v → u** trong bài toán gốc.

Bài toán thường chỉ hỏi có một chuỗi hành động hợp lệ từ **s₀** đến **một trạng thái thuộc G** hay không. Khi mọi cạnh có chi phí bằng nhau, BFS giải được bài toán tối thiểu **số bước**; nếu chi phí khác nhau, số bước ít nhất chưa chắc là tổng chi phí thấp nhất.

## 3. Ý tưởng tìm kiếm từ hai phía

### 3.1. Hai quá trình khám phá

Thay vì chỉ mở rộng đồ thị từ s₀, ta duy trì hai lần tìm kiếm:

- **Phía tiến (forward):** xuất phát tại s₀, dùng **Succ** để khám phá những trạng thái có thể đi tới từ đầu.
- **Phía ngược (backward):** xuất phát từ đích g, dùng **Pred** để khám phá những trạng thái từ đó có thể đi tới đích theo hành động tiến hợp lệ.

Khi một trạng thái **m** được cả hai phía khám phá, ta có thể ghép:

**s₀ → … → m → … → g**.

Ở nửa sau, các cạnh được lưu theo **chiều gốc hướng tới g**, dù chúng được khám phá theo thứ tự từ g về m. Bởi vậy không được sử dụng trực tiếp thứ tự duyệt ngược làm nửa sau của đường đi.

~~~text
Tìm kiếm một chiều:
s0 ---> lớp 1 ---> lớp 2 ---> lớp 3 ---> ... ---> g

Tìm kiếm hai chiều:
s0 ---> lớp F1 ---> [m] <--- lớp B1 <--- g
                    |
              Ghép đường đi:
              s0 --> ... --> m --> ... --> g
~~~

Ở sơ đồ, mũi tên sang trái mô tả **hướng khám phá** của phía ngược. Đường lời giải cuối cùng vẫn gồm các bước tiến **hợp lệ từ s₀ tới g**.

### 3.2. Vì sao có thể nhanh hơn?

Giả sử một cây tìm kiếm tương đối đều có hệ số phân nhánh trung bình **b > 1** và một lời giải sâu **d** cạnh. Tìm một chiều có thể xét theo bậc:

**1 + b + b² + … + bᵈ = O(bᵈ)**.

Nếu hai phía phát triển được khoảng **d/2** bước, khối lượng duyệt lý tưởng có bậc:

**2 × (1 + b + … + b^(d/2)) = O(b^(d/2))**,

bỏ qua hằng số và làm tròn độ sâu. Với **b = 4, d = 8**, số nút ở riêng mức sâu nhất của tìm một chiều là **4⁸ = 65.536**, còn mỗi phía sâu 4 chỉ có **4⁴ = 256** nút ở mức sâu nhất. Đây là minh họa về tăng trưởng, **không phải cam kết số nút thực tế**.

Lợi thế phụ thuộc cấu trúc đồ thị, số cạnh đi vào và đi ra, cách mở rộng hai phía, số đích và chi phí xây dựng **Pred**. Nếu phải duyệt toàn bộ đồ thị chỉ để tạo danh sách tiền nhiệm, chi phí khởi tạo có thể làm mất lợi ích trong bài toán nhỏ hoặc chỉ cần trả lời một lần.

## 4. Khi nào xây dựng được trạng thái ngược?

Câu hỏi khó nhất của bidirectional search thường không phải “viết hai hàng đợi thế nào?” mà là **“từ đích, làm sao sinh đúng mọi tiền nhiệm có thể dẫn đến nó?”**.

### 4.1. Điều kiện 1 — Đích phải có biểu diễn đủ cụ thể

Tìm kiếm ngược cần một **điểm xuất phát phía đích** hoặc một biểu diễn hiệu quả của **tập đích G**.

- Nếu **G = {g}**, khởi tạo tìm kiếm ngược ở đúng trạng thái g.
- Nếu G có **nhiều trạng thái đích hữu hạn và liệt kê được**, có thể khởi tạo tìm kiếm ngược đồng thời từ tất cả trạng thái ấy (multi-source backward search).
- Nếu mục tiêu chỉ là điều kiện một phần, ví dụ **“đã giao hàng”** nhưng vị trí, pin và thời gian chưa được xác định, không nên tự chọn đại một cấu hình làm “đích”. Cần **biểu diễn tập đích**, sinh các trạng thái đích phù hợp hoặc dùng **suy luận ngược trên điều kiện mục tiêu (regression)**.

Nếu không thể xác định hoặc biểu diễn tập G một cách hữu hiệu, một BFS ngược trên từng trạng thái có thể không khả thi, dù BFS tiến vẫn chạy được.

### 4.2. Điều kiện 2 — Sinh được tiền nhiệm theo chuyển tiếp *thật*

Một phương pháp sinh tiền nhiệm đúng phải trả về:

**Pred(v) = {u | tồn tại hành động tiến hợp lệ đưa u đến v}**.

Quy trình kiểm tra một ứng viên u:

1. u là trạng thái hợp lệ trong S.
2. Có ít nhất một hành động **a hợp lệ tại u**.
3. T(u, a) **thực sự bằng** v.
4. Các bất biến của hệ thống, điều kiện tài nguyên và điều kiện thời gian vẫn được tôn trọng.

Chỉ đổi dấu tọa độ hay đảo tên hành động là chưa đủ. Ví dụ, nếu có **cửa một chiều A → B**, từ B nhìn ngược có thể liệt kê A là tiền nhiệm; nhưng không được kết luận robot có hành động thật **B → A**. Tìm kiếm ngược duyệt một **đồ thị đảo cạnh để suy luận**, không tạo ra quyền đi ngược các cửa một chiều.

Nếu đồ thị gốc được cho bằng danh sách cạnh, cách đơn giản nhất là **xây dựng danh sách kề đảo (reverse adjacency / transpose graph)**: mỗi cạnh gốc **u → v** tạo một mục tiền nhiệm **u** trong danh sách của **v**.

### 4.3. Điều kiện 3 — Phép chuyển có thể đảo được hoặc liệt kê được tiền ảnh

Không bắt buộc mọi hành động phải có **nghịch đảo một-một**.

Ví dụ, có hai cạnh **A → G** và **B → G**. Từ G, ta có **Pred(G) = {A, B}**. Phép chuyển gộp nhiều trạng thái vào G nên **không có nghịch đảo duy nhất**, nhưng tìm kiếm ngược vẫn hoạt động nếu liệt kê được cả A và B.

Ngược lại, nếu hành động **xóa toàn bộ nội dung bộ nhớ**, rất nhiều trạng thái ban đầu khác nhau dẫn tới cùng một trạng thái rỗng. Nếu miền trạng thái quá lớn hoặc vô hạn và không có cách biểu diễn tập tiền ảnh, việc dựng tất cả tiền nhiệm để chạy BFS ngược có thể quá tốn kém.

Vì vậy, cần phân biệt:

- **Hành động thuận nghịch trong thế giới thật:** từ v có một thao tác thực thi để quay lại u.
- **Có thể tìm tiền nhiệm về mặt mô hình:** từ v có thể tính hoặc liệt kê mọi u mà **u → v** là bước tiến hợp lệ.

Bidirectional search cần tính chất thứ hai; tính chất thứ nhất chỉ là một trường hợp đặc biệt thuận tiện.

### 4.4. Điều kiện 4 — Trạng thái mang đủ ngữ cảnh để kiểm tra hợp lệ

Nếu một hành động phụ thuộc vào **pin, chìa khóa, hàng đang mang, thời gian** hoặc một tài nguyên khác, các biến đó phải được thể hiện đầy đủ trong trạng thái và trong bộ sinh tiền nhiệm.

Ví dụ, robot có trạng thái **(vị trí, pin)**; mỗi bước di chuyển tốn 1 pin, không sạc và pin không âm. Với trạng thái đích trung gian **(B, 2)**, tiền nhiệm qua một bước di chuyển đến B phải có pin **3**, tức dạng **(A, 3)** nếu có cạnh vị trí A → B. Chọn **(A, 1)** làm tiền nhiệm là sai vì đi từ A với pin 1 sẽ tới **(B, 0)**, không phải **(B, 2)**.

Nếu nhiệm vụ yêu cầu đi từ A đến B **trước một hạn chót**, thời gian cũng có thể phải nằm trong trạng thái. Khi tìm ngược, quan hệ tiền nhiệm phải phản ánh đúng bước tiến của thời gian (ví dụ t trước đó là t − 1), không thể tùy ý “quay đồng hồ”.

### 4.5. Điều kiện 5 — Kiểm tra được điểm giao và ghép lại hành động tiến

Hai phía phải dùng **cùng định nghĩa trạng thái** hoặc có quy tắc rõ ràng để xác định hai biểu diễn tương thích. Không được ghép chỉ vì chúng trùng tọa độ nhưng khác **lượng pin, tình trạng hàng hóa hoặc thời điểm**.

Khi phía ngược sinh một cạnh tiền nhiệm **u → v**, cần lưu **v là bước tiếp theo từ u trên đường đến đích**. Khi hai phía gặp nhau tại m, ta đi theo cha của phía tiến để về đầu rồi đi theo “bước tiếp theo” của phía ngược để tới đích.

### 4.6. Điều kiện 6 — Chọn thuật toán phù hợp chi phí và bất định

- **BFS hai chiều** tối ưu **số cạnh** trên đồ thị hữu hạn, không trọng số (hoặc các cạnh có cùng chi phí dương).
- Nếu cạnh có **trọng số không âm khác nhau**, cần thuật toán phù hợp như **Dijkstra hai chiều**, với quy tắc dừng và kiểm soát chi phí riêng.
- Nếu chuyển trạng thái **ngẫu nhiên** hoặc không quan sát đầy đủ, tìm đường trên một đồ thị xác định đơn thuần không bảo đảm kế hoạch thành công. Cần mô hình các kết quả có thể xảy ra, xác suất, trạng thái niềm tin hoặc chính sách phản ứng theo quan sát.

Dù thuật toán nào, bước lùi phải sử dụng **chi phí của cạnh tiến u → v**, không tự lấy chi phí của cạnh giả định v → u.

## 5. Ví dụ có hướng: tìm từ A đến G

Xét các cạnh một chiều:

~~~text
A ---> B ---> D ---> G
|                    ^
+---> C ---> E ------+
~~~

Danh sách cạnh đầy đủ:

| Cạnh tiến | Chi phí |
| --- | ---: |
| A → B | 1 |
| A → C | 1 |
| B → D | 1 |
| C → E | 1 |
| D → G | 1 |
| E → G | 1 |

**Trạng thái ban đầu:** A. **Đích:** G. **Tất cả cạnh có chi phí 1**.

Quan hệ tiến và quan hệ tiền nhiệm:

| Đỉnh | Succ(đỉnh) | Pred(đỉnh) |
| --- | --- | --- |
| A | {B, C} | ∅ |
| B | {D} | {A} |
| C | {E} | {A} |
| D | {G} | {B} |
| E | {G} | {C} |
| G | ∅ | {D, E} |

Lưu ý **G không có cạnh đi ra**. Nếu chạy BFS từ G bằng **Succ** thay cho **Pred**, hàng đợi phía ngược cạn ngay lập tức và thuật toán sẽ báo không tìm thấy đường, dù thực tế có hai đường từ A tới G.

### 5.1. Mô phỏng theo lớp

Ta mở rộng theo **lớp BFS**, luôn chọn phía có **độ sâu biên nhỏ hơn**; nếu ngang nhau có thể chọn phía có **ít nút ở biên hơn**.

| Lượt | Phía mở rộng | Biên trước mở rộng | Trạng thái mới | Đã gặp phía kia? |
| --- | --- | --- | --- | --- |
| Khởi tạo | — | F = {A}, B = {G} | — | Chưa |
| 1 | Tiến | {A}, độ sâu 0 | {B, C} ở độ sâu 1 | Chưa |
| 2 | Ngược | {G}, độ sâu 0 | {D, E} ở độ sâu 1 | Chưa |
| 3 | Tiến | {B, C}, độ sâu 1 | {D, E} ở độ sâu 2 | Có: D hoặc E |

Nếu chọn trạng thái gặp nhau là **D**, đường đi được ghép:

**A → B → D → G**.

Nếu gặp **E** trước, đường đi cũng hợp lệ:

**A → C → E → G**.

Cả hai dài **3 cạnh**. Vì các cạnh đều có chi phí 1, đó là hai lời giải ngắn nhất theo số bước.

### 5.2. Cần lưu gì để khôi phục đúng đường đi?

- **parent_f[v] = u** khi phía tiến lần đầu tìm thấy v từ u. Ví dụ **parent_f[D] = B**, **parent_f[B] = A**.
- **next_b[u] = v** khi phía ngược lần đầu tìm thấy u là tiền nhiệm của v. Ví dụ **next_b[D] = G**.
- Khi gặp D, đi ngược qua **parent_f**: D, B, A; đảo thành A, B, D. Sau đó đi xuôi qua **next_b**: G. Kết quả **A, B, D, G**.

Trạng thái gặp nhau chỉ được xuất hiện **một lần** trong danh sách kết quả.

## 6. Cài đặt bidirectional BFS bằng Python

Đoạn mã dưới đây dùng **thư viện chuẩn Python**, nhận danh sách **cạnh có hướng**, tự tạo danh sách tiền nhiệm và trả về một đường đi ít cạnh nhất hoặc **None** nếu không tồn tại đường đi.

Chiến lược cân bằng là **mở rộng toàn bộ lớp có độ sâu nhỏ hơn**; khi hai lớp cùng độ sâu thì chọn biên nhỏ hơn. Việc chỉ mở rộng từng nút tùy ý rồi trả về ngay ở cuộc gặp đầu tiên có thể bỏ sót một đường ngắn hơn.

~~~python
from collections import defaultdict


def bidirectional_bfs(edges, start, goal):
    """Đường đi ít cạnh nhất từ start đến goal trên đồ thị có hướng."""
    if start == goal:
        return [start]

    forward = defaultdict(list)
    backward = defaultdict(list)

    for u, v in edges:
        forward[u].append(v)  # Các cạnh u -> v.
        backward[v].append(u)  # Tiền nhiệm của v: các u -> v.

    # Khoảng cách theo số cạnh tính từ hai đầu.
    dist_f = {start: 0}
    dist_b = {goal: 0}

    # Phía tiến: parent_f[v] là đỉnh trước v trên đường từ start.
    parent_f = {start: None}

    # Phía ngược: next_b[u] là đỉnh sau u trên đường đến goal.
    next_b = {goal: None}

    frontier_f = [start]
    frontier_b = [goal]
    depth_f = 0
    depth_b = 0

    while frontier_f and frontier_b:
        # Ưu tiên độ sâu nhỏ hơn để hai hướng tiến theo lớp cân bằng.
        # Khi độ sâu bằng nhau, ưu tiên phía có ít đỉnh biên hơn.
        expand_forward = (
            depth_f < depth_b
            or (
                depth_f == depth_b
                and len(frontier_f) <= len(frontier_b)
            )
        )

        next_frontier = []
        best_meeting = None
        best_length = float("inf")

        if expand_forward:
            for u in frontier_f:
                for v in forward[u]:
                    if v not in dist_f:
                        dist_f[v] = dist_f[u] + 1
                        parent_f[v] = u
                        next_frontier.append(v)

                    # Kiểm tra tất cả ứng viên trong toàn bộ lớp.
                    if v in dist_b:
                        candidate = dist_f[v] + dist_b[v]
                        if candidate < best_length:
                            best_length = candidate
                            best_meeting = v

            frontier_f = next_frontier
            depth_f += 1
        else:
            for v in frontier_b:
                for u in backward[v]:
                    if u not in dist_b:
                        dist_b[u] = dist_b[v] + 1
                        next_b[u] = v
                        next_frontier.append(u)

                    if u in dist_f:
                        candidate = dist_f[u] + dist_b[u]
                        if candidate < best_length:
                            best_length = candidate
                            best_meeting = u

            frontier_b = next_frontier
            depth_b += 1

        if best_meeting is not None:
            # Nửa đầu: đi qua parent_f về start rồi đảo chiều.
            path = []
            current = best_meeting
            while current is not None:
                path.append(current)
                current = parent_f[current]
            path.reverse()

            # Nửa sau: đi xuôi theo next_b về goal.
            current = next_b[best_meeting]
            while current is not None:
                path.append(current)
                current = next_b[current]
            return path

    return None  # Không có đường đi từ start tới goal.


edges = [
    ("A", "B"), ("A", "C"),
    ("B", "D"), ("C", "E"),
    ("D", "G"), ("E", "G"),
]

print(bidirectional_bfs(edges, "A", "G"))
print(bidirectional_bfs(edges, "G", "A"))
print(bidirectional_bfs(edges, "A", "A"))
~~~

Với thứ tự cạnh trong ví dụ, kết quả dự kiến:

~~~text
['A', 'B', 'D', 'G']
None
['A']
~~~

Giải thích:

1. **A → B → D → G** là một đường đi hợp lệ có 3 cạnh. Đường đi qua C và E cũng tối ưu, nên trong đồ thị khác hoặc cách duyệt khác có thể thu được một trong các lời giải cùng độ dài.
2. Tìm **G → A** trả về **None** vì các cạnh có hướng đều đi về G; đồ thị không có đường đi tiến từ G sang A. Việc tìm ngược để giải **A → G** không biến đồ thị thành đồ thị vô hướng.
3. Nếu **start == goal**, lời giải gồm đúng một trạng thái và **0 bước**.

### 6.1. Vì sao tránh lặp vô hạn?

Hai từ điển **dist_f** và **dist_b** vừa lưu khoảng cách BFS vừa đóng vai trò **visited**. Một đỉnh chỉ được thêm vào biên của mỗi phía **khi lần đầu phát hiện**. Do đó ngay cả khi đồ thị có chu trình (ví dụ A → B → C → A), không có chuyện cứ quay vòng mãi trên các cạnh đó.

### 6.2. Vì sao cần mở rộng hết một lớp?

Giả sử ở cùng một lớp tìm kiếm có hai điểm giao khả dĩ. Chúng có thể mang khoảng cách từ phía còn lại khác nhau. Nếu trả về ngay khi gặp điểm đầu tiên trong một thứ tự duyệt tùy ý, ta chưa chắc chọn được tổng khoảng cách nhỏ nhất.

Trong mã:

- Mỗi lượt mở rộng **trọn một lớp** theo số cạnh.
- Hai phía có độ sâu biên chênh nhau nhiều nhất một lớp.
- Trong lớp đó, xét các điểm giao để lấy **dist_f[m] + dist_b[m]** nhỏ nhất.
- Chỉ kết thúc sau khi đã xử lý hết lớp có thể làm xuất hiện giao điểm đầu tiên.

Với **đồ thị không trọng số, tập đỉnh hữu hạn** và các giả định vừa nêu, một điểm giao xuất hiện ở lớp đầu tiên của chiến lược cân bằng độ sâu sẽ cho một đường đi ngắn nhất. Nếu đổi cách chọn lượt mở rộng, đặc biệt mở rộng một nút bất kỳ thay vì một lớp, **không được tự sử dụng cùng điều kiện dừng** mà chưa chứng minh tính tối ưu.

### 6.3. Vì sao không cần một hành động đảo thực thi được?

Ở nhánh tìm ngược, lệnh **backward[v]** liệt kê các u có cạnh **u → v** trong đồ thị gốc. Đó chỉ là thao tác **truy vấn quan hệ tiền nhiệm**. Khi trả lời, thuật toán ghép các cạnh **u → v** theo chiều xuôi; robot không thực thi thao tác đi ngược chiều một cửa một chiều.

Đây cũng là lý do **next_b** lưu đỉnh tiếp theo **trên đường từ u đến goal**, thay vì lưu cha theo đúng chiều duyệt ngược rồi đảo toàn bộ thứ tự một cách thiếu kiểm tra.

## 7. Tính đúng và độ phức tạp

### 7.1. Điều kiện để bảo đảm đường ngắn nhất

Bidirectional BFS trong mục 6 có tính chất mong muốn khi:

- Đồ thị **hữu hạn** (hoặc ít nhất phần tìm kiếm cần thiết hữu hạn) và có thể sinh **Succ** cùng **Pred** đúng.
- Mọi bước chuyển được xét có cùng chi phí hoặc ta chỉ quan tâm **số bước**.
- Tập đích là một đỉnh **goal** rõ ràng; với nhiều đích, thuật toán cần điều chỉnh khởi tạo ngược.
- Hai phía kiểm tra trùng **cùng trạng thái đầy đủ**.
- Mở rộng theo **toàn lớp BFS**, giữ đúng độ sâu và chỉ dừng khi có giao điểm thích hợp.
- Đường kết quả được kiểm tra theo **cạnh tiến gốc**.

Về trực giác, một đường từ start tới goal dài d có thể chia ở gần giữa đường thành hai đoạn. Khi hai phía đã khám phá lần lượt các đoạn dài gần **d/2**, đường ngắn nhất không thể “lẩn tránh” cả hai vùng đã khám phá. Quá trình ghép tìm được ứng viên có độ dài **dist_f[m] + dist_b[m]**; so sánh ứng viên cùng lớp tránh phụ thuộc vào thứ tự gặp nút.

### 7.2. Thời gian và bộ nhớ

Nếu cả hai phía có bậc phân nhánh xấp xỉ **b**, độ dài lời giải **d**, và có thể sinh tiền nhiệm hiệu quả, thời gian và số trạng thái lưu trữ trong trường hợp lý tưởng thường được mô tả ở mức **O(b^(d/2))**, so với mức **O(bᵈ)** cho tìm một chiều trong cây tìm kiếm đều.

Trong đồ thị thực tế:

- Hệ số phân nhánh phía tiến **b_f** và phía ngược **b_b** có thể khác nhau.
- Số trạng thái thực sự phải xét có dạng gần **O(b_f^(d_f) + b_b^(d_b))**, với **d_f + d_b** khoảng d; điều này chỉ là mô hình hóa theo phân nhánh đều.
- Hai bên cần bộ nhớ cho **frontier, visited/distance và thông tin khôi phục đường đi**.
- Nếu đầu vào là danh sách cạnh rõ ràng, việc xây **đồ thị đảo cạnh** dùng **O(|V| + |E|)** thời gian và bộ nhớ cho cấu trúc kề. Chi phí này là một phần của tổng chi phí thực thi, có thể áp đảo lợi ích khi bài toán nhỏ.
- Nếu muốn tìm trên không gian trạng thái sinh động (implicit state space) rất lớn, việc liệt kê toàn bộ đồ thị để xây quan hệ đảo có thể không thực tế. Cần một bộ **Pred** có thể tính trực tiếp từ mô hình bài toán.

**Không phải cứ dùng hai hàng đợi là nhanh hơn.** Nếu số trạng thái tiền nhiệm mỗi bước rất lớn, đích mơ hồ hoặc việc dựng reverse graph đắt đỏ, tìm kiếm một chiều với heuristic tốt có thể phù hợp hơn.

## 8. Khi trạng thái ngược không đơn giản: ví dụ và phản ví dụ

### 8.1. Bản đồ có cửa một chiều

Robot có thể đi từ ô **P** đến ô **Q** qua cửa một chiều, nhưng không thể đi ngược lại:

**Succ(P) chứa Q**, còn **Succ(Q) không chứa P**.

Khi tìm từ đích Q trở về đầu P, **Pred(Q) chứa P** dù **Succ(Q) không chứa P**. Dùng Succ(Q) để giả làm Pred(Q) sẽ bỏ qua đường đi hợp lệ từ P tới Q.

### 8.2. Trạng thái gồm cả pin

Xét robot có trạng thái **(ô, pin)**, đi một bước tốn đúng một pin, giới hạn **0 ≤ pin ≤ 4**, không có trạm sạc.

Chuyển tiến hợp lệ:

**(P, e) → (Q, e − 1)**, nếu có lối P → Q và **e ≥ 1**.

Vì thế, với trạng thái **(Q, 2)**, một tiền nhiệm có thể là **(P, 3)**, nếu P → Q là cạnh hợp lệ. Không thể dùng **(P, 2)** làm tiền nhiệm vì sau chuyển tiến sẽ thành (Q, 1).

Nếu yêu cầu “đến G với pin còn lại bất kỳ”, **tập đích** là những trạng thái **(G, e)** với e ∈ {0,1,2,3,4}; chỉ khởi tạo phía ngược ở **(G, 0)** sẽ bỏ sót những đường đến G với pin dư. Đây là ví dụ điển hình cho việc **mục tiêu dạng điều kiện không luôn tương đương một trạng thái đích duy nhất**.

### 8.3. Hành động làm mất thông tin

Giả sử hành động **reset** đưa nhiều cấu hình máy khác nhau về cùng trạng thái **ready**. Từ ready, không có một thao tác “undo reset” duy nhất để biết máy từng ở đâu. Tuy vậy, nếu các cấu hình đầu vào hợp lệ có thể liệt kê, vẫn xây được **Pred(ready)** gồm nhiều tiền nhiệm.

Điều kiện cần là **khả năng sinh đúng các tiền nhiệm**, không phải tồn tại một phép nghịch đảo đơn trị.

### 8.4. Điều kiện đích một phần và suy luận ngược

Giả sử nhiệm vụ giao hàng chỉ yêu cầu:

**G: đã_giao = true**.

Trạng thái đầy đủ có thể là **(vị trí, đang_mang, đã_giao, pin)**. Có rất nhiều trạng thái cuối thỏa G. Thay vì chọn ngẫu nhiên một trạng thái cuối, một bộ lập kế hoạch ký hiệu có thể **lùi điều kiện mục tiêu qua hành động giao**:

- Để **giao hàng thành công**, hành động **giao** phải được phép.
- Tiền điều kiện của hành động **giao** có thể là **đang ở điểm giao** và **đang mang hàng**.
- Vì thế, điều kiện cần trước hành động giao là **(vị trí = điểm_giao) ∧ (đang_mang = true)**, cùng các bất biến liên quan.

Cách biến đổi mục tiêu hậu điều kiện thành điều kiện cần trước hành động gọi là **goal regression** trong lập kế hoạch. Nó có thể được dùng khi không thể hoặc không muốn liệt kê hàng loạt trạng thái đích.

Lưu ý: một **điều kiện lùi** không tự sinh được đường đi hợp lệ nếu không kiểm tra tính tương thích, tiền điều kiện khác, tác động phụ và những ràng buộc trên toàn chuỗi hành động.

### 8.5. Môi trường không chắc chắn

Nếu sau hành động a, từ u robot có thể đến **v₁** hoặc **v₂** do trượt bánh, quan hệ “có thể tới v₁” chỉ đảm bảo **tồn tại một kết quả thuận lợi**. Một đường dựng từ tiền nhiệm theo nghĩa tồn tại chưa chắc là kế hoạch **bảo đảm tới đích**.

Đối với bài toán cần bảo đảm thành công trước nhiều kết quả ngẫu nhiên, phải xác định rõ yêu cầu là **có khả năng thành công**, **thành công với xác suất đạt ngưỡng** hay **thành công trong mọi trường hợp**. Từ đó chọn cách suy luận ngược tương ứng; bidirectional BFS chuẩn cho môi trường xác định không tự giải được toàn bộ các yêu cầu ấy.

## 9. Các biến thể và khi nào nên sử dụng

| Tình huống | Cách tiếp cận đáng cân nhắc | Điều cần kiểm tra |
| --- | --- | --- |
| Một start, một goal; đồ thị hữu hạn, cạnh đồng chi phí | **Bidirectional BFS** | Sinh được Succ/Pred, ghép và dừng đúng |
| Nhiều goal xác định và liệt kê được | **BFS ngược đa nguồn** kết hợp tìm tiến | Khởi tạo đủ trạng thái đích, không bỏ sót |
| Cạnh có chi phí dương khác nhau | **Bidirectional Dijkstra** hoặc A* thích hợp | Chi phí cạnh tiến, điều kiện dừng tối ưu |
| Đồ thị cực lớn nhưng có heuristic tốt | **A*** hoặc tìm kiếm dẫn hướng | Heuristic có tính chất cần thiết, chi phí/bộ nhớ |
| Chỉ có bộ sinh Succ, không tính được Pred rẻ | Tìm một chiều; cân nhắc cách dựng Pred chuyên biệt | Không giả định cạnh hai chiều |
| Đích mô tả bằng điều kiện logic, không liệt kê tiện | **Regression/Backward planning** | Tiền điều kiện, hiệu ứng, tính nhất quán |
| Trạng thái liên tục hoặc bất định | Quy hoạch, tối ưu hoặc tìm kiếm trên biểu diễn phù hợp | Không áp dụng trực tiếp bảo đảm của BFS rời rạc |
| Hệ thống dùng ML dự đoán chi phí hoặc kết quả bước | Kết hợp mô hình dự đoán với bộ lập kế hoạch | Sai số dự đoán, dữ liệu chưa thấy và ràng buộc thực |

Một lựa chọn hợp lý còn phụ thuộc **mục tiêu tối ưu**. Ví dụ:

- **S → A** mất 1 đơn vị, **A → G** mất 100 đơn vị.
- **S → B** mất 2 đơn vị, **B → C** mất 2 đơn vị, **C → G** mất 2 đơn vị.

Đường ít cạnh nhất là **S → A → G** (2 cạnh, tổng chi phí **101**), còn đường chi phí thấp nhất là **S → B → C → G** (3 cạnh, tổng chi phí **6**). Bidirectional BFS chỉ bảo đảm điều thứ nhất; không thể thay nó cho thuật toán tối ưu trọng số.

Nếu dùng **Dijkstra hai chiều**, gặp một đỉnh chung đầu tiên chưa đủ để kết luận tối ưu. Một phiên bản đúng phải theo dõi ứng viên đường đi tốt nhất và áp dụng **điều kiện dừng dựa trên cận dưới của hai hàng đợi ưu tiên**, cùng các quy tắc bảo đảm đường ghép hợp lệ. Không dùng nguyên xi điều kiện dừng của BFS.

## 10. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng **Succ(g)** để giả làm **Pred(g)** | Mất đường đi trên đồ thị có hướng | Dựng đồ thị đảo cạnh hoặc bộ sinh tiền nhiệm đúng |
| Cho rằng hành động nào cũng có nghịch đảo duy nhất | Bỏ sót tiền nhiệm khi nhiều trạng thái cùng dẫn đến một trạng thái | Dùng **tập tiền ảnh**, không ép thành một hàm đảo |
| Ghép hai trạng thái chỉ vì trùng vị trí | Đường ghép sai pin, chìa khóa, thời gian hoặc trạng thái hàng | So sánh **trạng thái đầy đủ** |
| Dừng ngay khi một nút của hai bên “chạm” nhau bất kể lịch mở rộng | Có thể trả đường không ngắn nhất | Mở rộng theo lớp và dùng quy tắc dừng đã được chứng minh |
| Không lưu chiều cạnh từ điểm gặp đến goal | Đường lời giải bị đảo hướng hoặc lặp đỉnh giữa | Lưu **next_b** theo chiều cạnh tiến |
| Dùng BFS cho các cạnh có trọng số khác nhau | Tối ưu số bước nhưng không tối ưu chi phí | Dùng thuật toán đường ngắn nhất có trọng số |
| Chỉ chọn một trạng thái cuối cho mục tiêu dạng tập | Bỏ sót lời giải hợp lệ | Khởi tạo đủ goal hoặc dùng regression |
| Bỏ qua tiền điều kiện khi dựng Pred | Tạo “đường” vi phạm luật, pin hoặc thời gian | Kiểm tra chuyển tiến **T(u,a)=v** và bất biến |
| Xây toàn bộ đồ thị đảo rất tốn kém cho một truy vấn nhỏ | Chậm/bộ nhớ lớn dù dùng thuật toán hai chiều | Cân nhắc sinh Pred trực tiếp hoặc tìm một chiều |
| Cho rằng đường “có thể tới” là kế hoạch chắc chắn thành công | Kết luận sai khi hành động có nhiều kết quả | Phân biệt bài toán xác định, ngẫu nhiên và yêu cầu bảo đảm |

## 11. Quy trình thiết kế lời giải hai chiều

Khi gặp một yêu cầu tìm kiếm mới, có thể làm theo trình tự:

1. **Viết rõ trạng thái s** và các biến quyết định bước đi, chi phí, điều kiện đích.
2. **Phát biểu Succ(s)** từ hành động tiến, kèm tiền điều kiện và hiệu ứng.
3. **Suy ra Pred(s)**: tìm mọi tiền nhiệm u sao cho có hành động tiến hợp lệ từ u tới s; không dùng phép đảo ngây thơ.
4. **Xác định G**: một đích, tập đích hữu hạn, hay điều kiện logic cần regression.
5. **Chọn mục tiêu tối ưu**: số bước hay tổng chi phí; kiểm tra trọng số và bất định.
6. **Khởi tạo hai vùng thăm dò**: trạng thái đầu, trạng thái đích, visited/distance và thông tin khôi phục đường đi ở cả hai bên.
7. **Mở rộng theo chiến lược đã chứng minh** và xử lý giao điểm; không dừng tùy tiện ở nút gặp đầu tiên.
8. **Ghép đường đi theo cạnh tiến**; xác minh từng bước T(s,a)=s′, trạng thái kết thúc thỏa mục tiêu và mọi bất biến đúng.
9. **Đo thời gian/bộ nhớ** và so sánh với BFS một chiều hoặc thuật toán thích hợp khác khi áp dụng cho kích thước thực tế.

Một câu hỏi kiểm tra hữu ích khi đọc đề: **“Nếu tôi đứng ở đích, liệu tôi có biết những trạng thái nào có thể đi đến đây bằng một bước *hợp lệ theo chiều tiến* không?”** Nếu câu trả lời là không, hãy giải quyết mô hình hóa đó trước khi thiết kế hai hàng đợi.

## 12. Bài tập tự luyện

### Bài 1 — Tìm tiền nhiệm đúng chiều

Xét đồ thị có hướng:

**S → A, S → B, A → C, B → D, C → G, D → G, G → X**.

1. Hãy liệt kê **Pred(G)** và **Succ(G)**.
2. Từ S tới G, dùng BFS hai chiều có thể ghép một đường dài bao nhiêu cạnh?
3. Vì sao xuất phát từ G bằng các cạnh tiến có thể đưa phía “ngược” đến X nhưng không hỗ trợ tìm tiền nhiệm C hoặc D?

### Bài 2 — Khác biệt giữa nghịch đảo và tiền ảnh

Một trạng thái hệ thống là số nguyên trong **{0,1,2,3}**. Hành động **reset** hợp lệ ở mọi trạng thái và đưa hệ thống về 0.

1. Tập **Pred(0)** theo riêng hành động reset gồm những trạng thái nào?
2. Vì sao không có một nghịch đảo duy nhất của reset?
3. Điều gì thay đổi nếu không gian trạng thái là tất cả số nguyên và ta phải liệt kê từng tiền nhiệm?

### Bài 3 — Ràng buộc pin

Robot có trạng thái **(vị trí, pin)**; pin là số nguyên từ 0 đến 3. Mỗi lần đi qua cạnh **A → B** mất 1 pin.

1. Với trạng thái **(B,1)**, tiền nhiệm qua cạnh A → B là gì?
2. Với trạng thái **(B,3)**, có tiền nhiệm hợp lệ qua cạnh A → B không?
3. Nếu mục tiêu chỉ là “đến B”, khởi tạo ngược bằng duy nhất **(B,0)** có đầy đủ không?

### Bài 4 — Chi phí và điều kiện dừng

Một đồ thị có các đường:

- **S → A → G**, chi phí từng cạnh lần lượt là **1** và **12**.
- **S → B → C → G**, chi phí từng cạnh lần lượt là **2**, **2**, **2**.

1. Đường nào có ít cạnh nhất? Tổng chi phí?
2. Đường nào có tổng chi phí nhỏ nhất? Tổng chi phí?
3. Có thể khẳng định bidirectional BFS sẽ trả về đường ít chi phí nhất không?

### Bài 5 — Đích dạng điều kiện

Một robot có trạng thái **(ô, có_hàng, đã_giao)**. Đích nghiệp vụ là **đã_giao = true** mà không yêu cầu ô cuối cố định. Hãy giải thích vì sao một BFS ngược khởi tạo ở duy nhất trạng thái **(G, false, true)** không mặc nhiên đầy đủ. Nêu một cách xử lý phù hợp.

---

## 13. Đáp án tự đối chiếu

**Bài 1.** **Pred(G) = {C,D}**; **Succ(G) = {X}**. Một đường từ S đến G là **S → A → C → G** hoặc **S → B → D → G**, mỗi đường **3 cạnh**. Bước **G → X** là một cạnh đi ra khỏi G, không phải truy vấn những đỉnh đi vào G. Khi giải từ S tới G, phía ngược phải khảo sát cạnh đảo để tìm C và D, không lấy X làm “tiền nhiệm”.

**Bài 2.** Do reset hợp lệ tại 0,1,2,3 và luôn tạo ra 0, **Pred(0) = {0,1,2,3}** theo hành động reset. Không thể chỉ từ kết quả 0 mà xác định duy nhất trạng thái trước reset. Nếu miền là tất cả số nguyên, tập tiền nhiệm trở thành **vô hạn**; muốn tìm ngược hiệu quả phải dùng biểu diễn ký hiệu, điều kiện ràng buộc hoặc phương pháp khác thay vì BFS liệt kê từng số.

**Bài 3.** Tiền nhiệm của **(B,1)** qua A → B là **(A,2)**. Với **(B,3)**, tiền nhiệm sẽ cần **(A,4)**, vượt giới hạn pin 3 nên **không hợp lệ**. Nếu đích chỉ yêu cầu tới ô B, tập đích gồm các trạng thái **(B,0), (B,1), (B,2), (B,3)**, với những trạng thái thực sự được phép theo các bất biến khác; chỉ bắt đầu từ (B,0) có thể bỏ sót lời giải tới B với pin còn dư.

**Bài 4.** Đường **S → A → G** có **2 cạnh**, chi phí **1+12=13**. Đường **S → B → C → G** có **3 cạnh**, chi phí **2+2+2=6**. Bidirectional BFS tối ưu số cạnh, **không bảo đảm** chọn đường có tổng chi phí thấp nhất khi trọng số khác nhau.

**Bài 5.** Điều kiện **đã_giao = true** tương ứng với **nhiều trạng thái đầy đủ**, có thể ở các ô và tình trạng mang hàng khác nhau tùy mô hình. Chọn duy nhất (G, false, true) là bổ sung ràng buộc vị trí G và tình trạng có_hàng = false mà đề bài chưa yêu cầu, nên có thể bỏ sót lời giải. Có thể khởi tạo tìm kiếm ngược trên **toàn bộ tập đích hợp lệ nếu liệt kê được**, hoặc dùng **goal regression** để lùi điều kiện “đã giao” qua hành động giao và suy ra các tiền điều kiện phù hợp.

## 14. Ghi nhớ

- **Tìm kiếm hai chiều** phối hợp tìm từ đầu theo **Succ** với tìm từ đích theo **Pred**, rồi ghép đường đi tại trạng thái chung.
- **Sinh tiền nhiệm** là truy vấn xem **ai có thể đi đến trạng thái hiện tại bằng một hành động tiến hợp lệ**; không cần tồn tại hành động đảo thực tế hay hàm nghịch đảo duy nhất.
- Muốn dựng đường ngược đúng phải biểu diễn được **tập đích**, **toàn bộ biến trạng thái liên quan**, **tiền điều kiện** và **quan hệ chuyển tiếp**.
- **Bidirectional BFS** có thể giảm mạnh không gian tìm kiếm trong trường hợp thuận lợi và tối ưu số bước trên đồ thị đồng chi phí khi tuân thủ chiến lược mở rộng/dừng thích hợp.
- **Cạnh có hướng, chi phí khác nhau, nhiều đích, tài nguyên giới hạn và chuyển tiếp bất định** đòi hỏi mô hình hoặc thuật toán được điều chỉnh tương ứng.

Trước khi dùng tìm kiếm hai chiều cho một bài toán thực tế, hãy thử dựng **Pred** của vài trạng thái bằng tay, kiểm tra từng bước theo **chiều tiến**, rồi so sánh đường tìm được với yêu cầu nghiệp vụ. Đó là cách nhanh để phát hiện phần khó nhất: **một trạng thái “đi lùi được” trong mã chưa chắc tương ứng với một đường đi tiến hợp lệ ngoài đời thực**.
