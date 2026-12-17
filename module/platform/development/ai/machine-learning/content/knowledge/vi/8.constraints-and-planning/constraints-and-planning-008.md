# Tìm kiếm tiến, tìm kiếm lùi và heuristic cho lập kế hoạch

Một hệ thống AI được giao nhiệm vụ “đưa kiện hàng từ kho A tới kho C” phải làm nhiều hơn việc chọn một điểm đến. Hệ thống cần biết robot đang ở đâu, kiện hàng nằm ở đâu, những thao tác nào được phép thực hiện và thao tác trước đó làm thay đổi điều gì. **Lập kế hoạch tự động (*automated planning*)** tìm một chuỗi hành động có thể thực hiện từ trạng thái ban đầu để đạt mục tiêu, đồng thời tôn trọng các ràng buộc và, khi cần, tối ưu chi phí.

Ba cách tiếp cận quan trọng là **tìm kiếm tiến (*forward search*, progression)** bắt đầu từ trạng thái hiện tại; **tìm kiếm lùi (*backward search*, regression)** bắt đầu từ những điều phải đúng tại đích; và **heuristic** ước lượng chi phí còn lại để ưu tiên những lựa chọn có triển vọng. Đây là những công cụ của chương **Ràng buộc và kế hoạch**, thuộc mô-đun **AI_MACHINE_LEARNING**. Chúng minh họa cách chuyển yêu cầu thực tế thành bài toán tìm kiếm, bên cạnh các hướng suy luận và học từ dữ liệu. Khi cần xây dựng heuristic hoặc ước lượng chi phí từ dữ liệu, kiến thức chuẩn bị dữ liệu, đặc trưng, huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa trong mô-đun cũng có thể hỗ trợ.

Bài học dùng một miền hành động giả định, nhỏ và xác định để làm rõ nguyên lý. Các chi phí và quy tắc chỉ dành cho thực hành, không phải mô tả hệ thống kho bãi thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Biểu diễn một bài toán lập kế hoạch bằng **trạng thái ban đầu, tập mục tiêu, hành động, điều kiện tiên quyết, hiệu ứng thêm/xóa và chi phí**.
2. Tạo và kiểm tra kế hoạch bằng tìm kiếm tiến, tránh lặp trạng thái khi có chu trình.
3. Thực hiện **hồi quy tập mục tiêu** qua hành động để lập kế hoạch từ đích về đầu.
4. Thiết kế, tính và đánh giá heuristic; phân biệt heuristic **không đánh giá quá cao** với heuristic chỉ giúp tìm nhanh.
5. Lựa chọn BFS, tìm kiếm chi phí đồng nhất hoặc A* theo hàm chi phí thực tế.
6. Nhận biết ràng buộc, quan hệ thứ tự hành động và những trường hợp mô hình đơn giản cần mở rộng.

## 1. Bài toán minh họa: robot chuyển kiện hàng từ A đến C

Giả sử một robot có thể đi giữa ba khu vực theo các tuyến **hai chiều**:

~~~text
   A  <---->  B  <---->  C
~~~

Robot bắt đầu ở **A**, kiện hàng duy nhất cũng nằm ở **A**; nhiệm vụ là làm cho kiện hàng **nằm tại C**. Robot chỉ chở một kiện, không có tác nhân khác, không có đường A–C trực tiếp và không có vật cản mới xuất hiện khi đang thực hiện. Mỗi thao tác **đi một cạnh, bốc kiện hoặc dỡ kiện** có chi phí 1 đơn vị. Bài này tối ưu **tổng số thao tác**.

| Thành phần | Giá trị trong ví dụ |
| --- | --- |
| Vị trí | `A`, `B`, `C` |
| Đường đi | `A ↔ B` và `B ↔ C` |
| Trạng thái đầu | Robot tại A; kiện hàng tại A |
| Mục tiêu | Kiện hàng tại C |
| Thao tác | `Move(x,y)`, `Load(x)`, `Unload(x)` |
| Chi phí | Mỗi thao tác có chi phí 1 |
| Giả định | Môi trường xác định, quan sát đầy đủ, thao tác tức thời và thực hiện tuần tự |

Đường tới đích không tự động là kế hoạch giao hàng. Robot có thể đến C mà **chưa mang kiện**; vì vậy mục tiêu phải nói về **kiện hàng**, không chỉ vị trí của robot.

### 1.1. Biểu diễn sự kiện trạng thái

Ta dùng các mệnh đề (*fluents*) có giá trị đúng/sai:

- `Robot@A`, `Robot@B`, `Robot@C`: robot ở một khu vực.
- `Package@A`, `Package@B`, `Package@C`: kiện hàng đang ở khu vực tương ứng.
- `Carrying`: kiện đang được robot mang theo.

Một trạng thái `s` là **tập những mệnh đề đang đúng**, ví dụ:

\[
s_0=\{\operatorname{Robot@A},\operatorname{Package@A}\}.
\]

Các sự kiện không có trong tập được xem là **sai trong mô hình trạng thái STRIPS hữu hạn và đầy đủ** của bài tập. Quy ước này không có nghĩa mọi dữ liệu nghiệp vụ ngoài thực tế đều đầy đủ.

Tập mục tiêu:

\[
G=\{\operatorname{Package@C}\}.
\]

Trạng thái `s` đạt mục tiêu khi:

\[
G\subseteq s.
\]

Không đòi robot phải dừng ở C sau khi dỡ kiện nếu mục tiêu chỉ yêu cầu kiện ở C. Đừng tự thêm điều kiện vào mục tiêu khi nghiệp vụ chưa yêu cầu.

### 1.2. Các bất biến trạng thái

Một trạng thái hợp lệ phải giữ những quy tắc:

1. Robot ở **đúng một** trong ba khu vực.
2. Kiện hàng hoặc nằm ở **đúng một khu vực**, hoặc đang được mang (`Carrying`), không đồng thời ở nhiều nơi.
3. Robot chỉ bốc kiện nếu **cả robot lẫn kiện** đều ở cùng khu vực.
4. Robot chỉ dỡ khi đang mang kiện.
5. Di chuyển chỉ được thực hiện trên **cạnh tồn tại trong đồ thị đường đi**.

Những bất biến này là một phần của cách mô hình hóa. Một thuật toán tìm kiếm không tự sửa lỗi nếu hành động cho phép tạo ra trạng thái trái quy tắc.

## 2. Biểu diễn hành động bằng kiểu STRIPS

Trong lập kế hoạch cổ điển, một hành động có thể mô tả bằng:

\[
a=(\operatorname{Pre}(a),\operatorname{Add}(a),
\operatorname{Del}(a),c(a)).
\]

- **Pre:** những điều phải đúng trước khi hành động được thực hiện.
- **Add:** những sự kiện được làm cho đúng sau hành động.
- **Del:** những sự kiện không còn đúng sau hành động.
- **c:** chi phí của hành động (trong ví dụ đều bằng 1).

Hành động `a` áp dụng được tại `s` nếu \(\operatorname{Pre}(a)\subseteq s\). Kết quả là:

\[
\operatorname{Result}(s,a)=
(s\setminus\operatorname{Del}(a))\cup\operatorname{Add}(a).
\]

Ta chỉ xét **tiền điều kiện dương** và hiệu ứng xác định. Với một hệ thống thực tế có điều kiện phủ định, thời lượng, tài nguyên liên tục hoặc tác động ngẫu nhiên, biểu diễn và thuật toán cần được mở rộng.

### 2.1. Bộ toán tử cho robot và kiện hàng

Đường được phép đi được lưu **tĩnh** dưới dạng quan hệ `Road(x,y)`. Thay vì đưa `Road` vào trạng thái động, ta chỉ sinh các hành động `Move(x,y)` cho các cạnh hợp lệ.

| Hành động | Pre | Add | Del |
| --- | --- | --- | --- |
| `Move(A,B)` | `Robot@A` | `Robot@B` | `Robot@A` |
| `Move(B,C)` | `Robot@B` | `Robot@C` | `Robot@B` |
| `Load(A)` | `Robot@A`, `Package@A` | `Carrying` | `Package@A` |
| `Unload(C)` | `Robot@C`, `Carrying` | `Package@C` | `Carrying` |

Các hành động `Move` ngược chiều, `Load` và `Unload` tại B/C hoặc A/B được sinh theo cùng mẫu khi điều kiện tương ứng đúng. Bảng chỉ liệt kê những hành động xuất hiện trong kế hoạch tối ưu ở ví dụ.

Quan sát điểm quan trọng: khi `Load(A)` xảy ra, kiện **không còn** ở A nhưng robot vẫn ở A; khi robot di chuyển với `Carrying`, kiện tiếp tục được mang theo vì hành động `Move` **không xóa `Carrying`**.

### 2.2. Diễn tiến của một kế hoạch hợp lệ

| Bước | Hành động | Trạng thái sau hành động | Chi phí tích lũy |
| ---: | --- | --- | ---: |
| 0 | Bắt đầu | {`Robot@A`, `Package@A`} | 0 |
| 1 | `Load(A)` | {`Robot@A`, `Carrying`} | 1 |
| 2 | `Move(A,B)` | {`Robot@B`, `Carrying`} | 2 |
| 3 | `Move(B,C)` | {`Robot@C`, `Carrying`} | 3 |
| 4 | `Unload(C)` | {`Robot@C`, `Package@C`} | 4 |

Kế hoạch:

~~~text
Load(A) → Move(A,B) → Move(B,C) → Unload(C)
~~~

Mọi hành động đều đủ tiền điều kiện, trạng thái cuối đạt `Package@C`, tổng chi phí bằng **4**. Vì phải bốc kiện, đi qua hai cạnh A–B và B–C rồi dỡ kiện, không thể thực hiện ít hơn bốn thao tác dưới các giả định hiện tại.

## 3. Tìm kiếm tiến: từ trạng thái đầu tới mục tiêu

**Tìm kiếm tiến** (*progression planning*) bắt đầu từ `s₀` và liên tục thực hiện các hành động đang áp dụng được. Mỗi nút trong đồ thị tìm kiếm biểu diễn **một trạng thái đầy đủ**; mỗi cạnh biểu diễn **một hành động hợp lệ**.

~~~mermaid
flowchart TD
    S["s0: Robot@A, Package@A"] -->|"Load(A)"| S1["Robot@A, Carrying"]
    S1 -->|"Move(A,B)"| S2["Robot@B, Carrying"]
    S2 -->|"Move(B,C)"| S3["Robot@C, Carrying"]
    S3 -->|"Unload(C)"| G["Robot@C, Package@C"]
    S -->|"Move(A,B)"| X["Robot@B, Package@A"]
    X -->|"Move(B,A)"| S
~~~

Nhánh `Move(A,B)` trước khi bốc kiện là hành động **hợp lệ** nhưng chưa giúp đạt mục tiêu. Nhánh đi rồi quay về còn tạo chu trình; thuật toán cần quản lý trạng thái đã xét để tránh lặp vô ích.

### 3.1. Thuật toán tìm kiếm tiến với BFS

Vì mỗi hành động đều có chi phí 1, **BFS** tìm được kế hoạch ít thao tác nhất trong **không gian trạng thái hữu hạn**.

~~~text
frontier ← hàng đợi chứa (s0, kế hoạch rỗng)
visited ← {s0}

while frontier không rỗng:
    (s, plan) ← lấy phần tử đầu hàng đợi
    if G ⊆ s:
        return plan
    for mỗi hành động a với Pre(a) ⊆ s:
        next ← Result(s, a)
        if next chưa được thăm:
            đánh dấu next là đã thăm
            đưa (next, plan nối thêm a) vào cuối hàng đợi

return "không có kế hoạch" nếu đã duyệt hết trạng thái có thể đạt
~~~

BFS **không biết trước** hành động nào dẫn tới mục tiêu; nó mở rộng theo số bước từ đầu. Với chi phí khác nhau, kế hoạch ít bước có thể tốn nhiều thời gian hơn kế hoạch nhiều bước. Khi đó, dùng **Uniform-Cost Search/Dijkstra** hoặc **A\*** với hàm chi phí phù hợp.

### 3.2. Python: miền hành động và tìm kiếm tiến

Ví dụ Python 3.9+ sau **tự chứa**, chỉ dùng thư viện chuẩn. Chạy các khối mã tiếp theo trong cùng một phiên Python để dùng lại dữ liệu và hàm đã định nghĩa.

~~~python
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    name: str
    pre: frozenset[str]
    add: frozenset[str]
    delete: frozenset[str]
    cost: int = 1


LOCATIONS = ("A", "B", "C")
ROADS = {
    ("A", "B"), ("B", "A"),
    ("B", "C"), ("C", "B"),
}
INITIAL = frozenset({"Robot@A", "Package@A"})
GOAL = frozenset({"Package@C"})


def create_actions():
    actions = []
    for src, dst in sorted(ROADS):
        actions.append(Action(
            f"Move({src},{dst})",
            frozenset({f"Robot@{src}"}),
            frozenset({f"Robot@{dst}"}),
            frozenset({f"Robot@{src}"}),
        ))

    for location in LOCATIONS:
        actions.append(Action(
            f"Load({location})",
            frozenset({f"Robot@{location}", f"Package@{location}"}),
            frozenset({"Carrying"}),
            frozenset({f"Package@{location}"}),
        ))
        actions.append(Action(
            f"Unload({location})",
            frozenset({f"Robot@{location}", "Carrying"}),
            frozenset({f"Package@{location}"}),
            frozenset({"Carrying"}),
        ))
    return tuple(actions)


ACTIONS = create_actions()


def applicable(state, action):
    return action.pre <= state


def apply_action(state, action):
    if not applicable(state, action):
        raise ValueError(f"Không đủ tiền điều kiện: {action.name}")
    return (state - action.delete) | action.add


def forward_bfs():
    frontier = deque([(INITIAL, ())])
    visited = {INITIAL}

    while frontier:
        state, plan = frontier.popleft()
        if GOAL <= state:
            return list(plan), state, len(visited)

        for action in ACTIONS:
            if not applicable(state, action):
                continue
            nxt = apply_action(state, action)
            if nxt not in visited:
                visited.add(nxt)
                frontier.append((nxt, plan + (action,)))

    return None, None, len(visited)


forward_plan, final_state, discovered = forward_bfs()
if forward_plan is None:
    print("Không tìm thấy kế hoạch")
else:
    print("Kế hoạch tiến:", [a.name for a in forward_plan])
    print("Số bước:", len(forward_plan))
    print("Đạt mục tiêu:", GOAL <= final_state)
    print("Số trạng thái phát hiện:", discovered)

# Kế hoạch tiến: ['Load(A)', 'Move(A,B)', 'Move(B,C)', 'Unload(C)']
# Số bước: 4
# Đạt mục tiêu: True
~~~

Ở đây:

- `frozenset` biểu diễn trạng thái bất biến và dùng được làm khóa trong tập `visited`.
- `applicable` kiểm tra toàn bộ `Pre` trước khi sinh trạng thái mới.
- `apply_action` áp dụng đúng hiệu ứng xóa rồi thêm; không thay đổi trạng thái cũ.
- `visited` được cập nhật **khi đưa trạng thái vào hàng đợi**, tránh thêm cùng trạng thái nhiều lần.
- Mỗi nút đang lưu cả `plan` để dễ học; với bài toán lớn, có thể lưu **trạng thái trước và hành động trước** để tiết kiệm bộ nhớ.

### 3.3. Điểm mạnh và giới hạn

Tìm kiếm tiến hữu ích khi **trạng thái thực tế hiện tại đã biết**, hành động áp dụng được không quá nhiều hoặc cần liên tục kiểm tra ràng buộc của trạng thái. Tuy nhiên, có thể sinh nhiều hành động **không liên quan đến mục tiêu**: robot di chuyển qua lại, dỡ rồi bốc ở vị trí khác, hoặc thực hiện công việc phụ không cần thiết.

Nếu có quá nhiều vị trí, tài nguyên và đối tượng, số trạng thái có thể tăng theo cấp số nhân. Khi đó, thuật toán cần thứ tự ưu tiên tốt hơn, phát hiện trạng thái lặp và heuristic hữu ích.

## 4. Tìm kiếm lùi: hồi quy từ điều kiện đích

**Tìm kiếm lùi** (*regression planning*) bắt đầu từ một **tập điều kiện cần đạt**, sau đó hỏi:

> “Hành động nào có thể làm điều kiện này đúng ngay cuối kế hoạch, và phải đúng những gì *trước* khi thực hiện hành động ấy?”

Nó không đi lùi thời gian theo nghĩa thực hiện ngược thao tác. Thay vào đó, nó **suy ngược những điều kiện cần** để một chuỗi hành động tiến có thể thành công.

### 4.1. Hồi quy một tập mục tiêu qua một hành động

Với tập điều kiện đích \(G'\), ta có thể xét hành động \(a\) khi:

1. Hành động **hữu quan**: nó thêm ít nhất một mục tiêu chưa đạt vào trạng thái sau, tức \(\operatorname{Add}(a)\cap G'\ne\varnothing\).
2. Hành động không phá một điều kiện cần giữ đúng sau khi thực hiện: \(\operatorname{Del}(a)\cap G'=\varnothing\).

Với tiền điều kiện dương và hiệu ứng STRIPS như trong bài, tập điều kiện trước hành động là:

\[
\operatorname{Regress}(G',a)=
\bigl(G'\setminus\operatorname{Add}(a)\bigr)
\cup\operatorname{Pre}(a).
\]

**Cẩn thận:** điều kiện hữu quan ở trên là một cách lọc hữu ích để giảm nhánh trong tìm kiếm lùi; công thức hồi quy về mặt logic còn có thể áp dụng cho hành động không thêm mục tiêu nào, nhưng việc xét những hành động ấy thường chỉ tạo bước thừa trong mô hình này.

### 4.2. Tính bằng tay từ đích về đầu

Bắt đầu từ:

\[
G_0=\{\operatorname{Package@C}\}.
\]

Hành động cuối phải là `Unload(C)`. Để dỡ kiện tại C, robot phải **ở C và đang mang kiện**:

\[
G_1=\{\operatorname{Robot@C},\operatorname{Carrying}\}.
\]

Để robot tới C khi đang mang kiện, một phương án là `Move(B,C)`:

\[
G_2=\{\operatorname{Robot@B},\operatorname{Carrying}\}.
\]

Tiếp tục với `Move(A,B)`:

\[
G_3=\{\operatorname{Robot@A},\operatorname{Carrying}\}.
\]

Cuối cùng, `Load(A)` yêu cầu robot và kiện đều ở A:

\[
G_4=\{\operatorname{Robot@A},\operatorname{Package@A}\}.
\]

Ta thấy:

\[
G_4\subseteq s_0.
\]

Vì vậy có thể **đảo thứ tự các hành động đã chọn khi hồi quy** để được kế hoạch tiến hợp lệ:

~~~text
Load(A) → Move(A,B) → Move(B,C) → Unload(C)
~~~

| Bước hồi quy | Tập điều kiện đang cần | Hành động được đặt trước kế hoạch đã biết |
| --- | --- | --- |
| 0 | {`Package@C`} | `Unload(C)` |
| 1 | {`Robot@C`, `Carrying`} | `Move(B,C)` |
| 2 | {`Robot@B`, `Carrying`} | `Move(A,B)` |
| 3 | {`Robot@A`, `Carrying`} | `Load(A)` |
| 4 | {`Robot@A`, `Package@A`} | Thỏa tại trạng thái đầu |

Đây là một **chuỗi hồi quy cụ thể**. Thuật toán tổng quát có thể phát sinh nhiều tập điều kiện và cần tìm kiếm giữa chúng trước khi phát hiện được chuỗi phù hợp.

### 4.3. Python: BFS trên các tập điều kiện còn cần

Ta dùng lại `Action`, `ACTIONS`, `INITIAL` và `GOAL` ở mục 3. Mỗi nút của tìm kiếm lùi là một **tập mục tiêu còn cần**, không phải trạng thái thế giới đã xảy ra.

~~~python
def regress(required, action):
    # Chỉ chọn hành động tạo ra ít nhất một điều kiện đang cần.
    if not (action.add & required):
        return None
    # Không được xóa điều kiện đích cần giữ.
    if action.delete & required:
        return None
    return (required - action.add) | action.pre


def backward_bfs():
    frontier = deque([(GOAL, ())])
    visited = {GOAL}

    while frontier:
        required, suffix = frontier.popleft()
        if required <= INITIAL:
            return list(suffix), len(visited)

        for action in ACTIONS:
            prior = regress(required, action)
            if prior is None or prior in visited:
                continue
            visited.add(prior)
            # action phải xảy ra TRƯỚC phần kế hoạch suffix.
            frontier.append((prior, (action,) + suffix))

    return None, len(visited)


backward_plan, regressed_count = backward_bfs()
print("Kế hoạch lùi:", [a.name for a in backward_plan or []])
print("Số tập mục tiêu đã phát hiện:", regressed_count)

# Kế hoạch lùi: ['Load(A)', 'Move(A,B)', 'Move(B,C)', 'Unload(C)']
~~~

**Đặc điểm đáng chú ý:** kế hoạch được xây dựng theo **thứ tự thực hiện từ đầu đến cuối** ngay trong `suffix`. Khi hồi quy qua hành động `a`, đoạn mã ghép `(a,) + suffix`; không cần đảo lần nữa khi trả kết quả.

### 4.4. Vì sao phải kiểm tra kế hoạch tìm lùi bằng tiến?

Một tập điều kiện hồi quy có thể **không nhất quán**, chẳng hạn đòi robot đồng thời ở A và B. Phép hồi quy đơn giản không tự xác minh tất cả bất biến thế giới. Ngoài ra, mô hình bài toán thực tế có thể có tiền điều kiện phủ định, hành động điều kiện, tài nguyên hoặc tác động không được biểu diễn bởi mẫu này.

Vì vậy, sau khi tìm được kế hoạch bằng hồi quy, hãy **mô phỏng từng hành động từ trạng thái thực tế** và kiểm tra lại mục tiêu:

~~~python
def simulate(plan, initial=INITIAL):
    current = initial
    trace = [current]
    for action in plan:
        current = apply_action(current, action)
        trace.append(current)
    if not GOAL <= current:
        raise AssertionError("Kế hoạch không đạt mục tiêu")
    return trace


assert backward_plan is not None
assert len(backward_plan) == 4
assert sum(a.cost for a in backward_plan) == 4
assert GOAL <= simulate(backward_plan)[-1]
~~~

Lập kế hoạch lùi đặc biệt hữu ích khi mục tiêu **hẹp và có ít hành động trực tiếp tạo ra mục tiêu**. Ngược lại, khi mục tiêu phức tạp và các điều kiện hỗ trợ có thể xung đột nhiều, việc quản lý các tập mục tiêu hồi quy có thể tốn kém.

## 5. Tìm kiếm tiến và tìm kiếm lùi khác nhau thế nào?

| Tiêu chí | Tìm kiếm tiến | Tìm kiếm lùi |
| --- | --- | --- |
| Điểm khởi đầu | Trạng thái ban đầu đầy đủ `s₀` | Tập mục tiêu `G` |
| Nút tìm kiếm | Trạng thái có thể đạt | Tập điều kiện cần thỏa |
| Sinh nhánh | Hành động có `Pre(a) ⊆ s` | Hành động có thể giúp đạt mục tiêu hiện tại |
| Phép chuyển | Áp dụng `Del` rồi `Add` | Hồi quy: thay điều kiện được tạo ra bằng `Pre` |
| Điều kiện dừng | `G ⊆ s` | `G' ⊆ s₀` |
| Ưu điểm thường gặp | Dễ kiểm tra tính áp dụng; hợp với trạng thái thực tế | Tập trung vào hành động liên quan đích |
| Khó khăn thường gặp | Nhiều bước hợp lệ nhưng vô ích | Mục tiêu phụ có thể xung đột, cần kiểm tra tính nhất quán |

Hai cách **không phải hai thuật toán bảo đảm luôn tìm cùng một kế hoạch duy nhất**. Một bài toán có thể có nhiều kế hoạch đạt mục tiêu; thứ tự sinh hành động, chi phí và cách phá hòa ảnh hưởng đến kết quả. Với tiền điều kiện dương, mô hình hữu hạn như ở đây và BFS theo bước, cả hai có thể tìm kế hoạch ít thao tác nhất nếu duyệt đầy đủ các nút cần thiết và không cắt mất nhánh hợp lệ.

## 6. Heuristic: ước lượng công việc còn lại

Nếu không gian trạng thái lớn, ta muốn biết nên mở rộng trạng thái nào trước. **Heuristic** là hàm:

\[
h(s)\approx h^*(s),
\]

trong đó \(h^*(s)\) là **chi phí kế hoạch tối ưu còn lại** từ `s` đến mục tiêu, còn \(h(s)\) là một ước lượng rẻ hơn để tính.

Heuristic **không thay thế điều kiện đích**. Một trạng thái có `h=0` theo một heuristic yếu chưa chắc đã đạt mục tiêu; luôn phải kiểm tra `G ⊆ s` bằng quy tắc thực tế.

### 6.1. Heuristic đếm mục tiêu chưa đạt

Một lựa chọn đơn giản:

\[
h_{\text{goal-count}}(s)=|G\setminus s|.
\]

Vì ví dụ chỉ có một mục tiêu `Package@C`, hầu hết trạng thái chưa kết thúc đều có giá trị **1**, dù robot ở A hay đã đến C và đang mang kiện. Heuristic này tính nhanh nhưng **ít phân biệt độ gần đích**.

Khi nhiều mục tiêu có thể được hoàn thành bằng cùng một hành động, đếm mục tiêu chưa đạt **không nhất thiết** là chặn dưới của số hành động cần thiết: một hành động có thể đáp ứng nhiều mục tiêu cùng lúc. Không mặc định mọi heuristic đơn giản đều *admissible*.

### 6.2. Heuristic dựa trên khoảng cách và các thao tác bắt buộc

Trong miền robot–kiện hàng, đặt `d(x,y)` là số cạnh **ít nhất** từ khu vực `x` đến `y` trên đồ thị đường, bỏ qua các ràng buộc phát sinh ngoài ví dụ.

Nếu kiện đang ở khu vực `p` và robot ở `r`, robot ít nhất phải:

1. Đi từ `r` đến `p` để gặp kiện: `d(r,p)` lần di chuyển.
2. Bốc kiện: **1** thao tác.
3. Chở kiện tới C: `d(p,C)` lần di chuyển.
4. Dỡ kiện: **1** thao tác.

Vì vậy:

\[
h(s)=
\begin{cases}
0, & \text{nếu Package@C đã đúng},\\
d(r,C)+1, & \text{nếu đang Carrying},\\
d(r,p)+1+d(p,C)+1, & \text{nếu kiện đang tại }p.
\end{cases}
\]

Với trạng thái đầu:

\[
h(s_0)=d(A,A)+1+d(A,C)+1=0+1+2+1=\boxed{4}.
\]

Sau `Load(A)`, ta có `Robot@A` và `Carrying`:

\[
h(s_1)=d(A,C)+1=2+1=3.
\]

Sau `Move(A,B)`: `h=2`; sau `Move(B,C)`: `h=1`; sau `Unload(C)`: `h=0`. Với miền rất nhỏ này, hàm h **bằng chi phí tối ưu thật** tại các trạng thái hợp lệ có thể đạt, vì đã đếm đủ mọi công việc bắt buộc và đường ngắn nhất.

**Phạm vi của kết luận:** heuristic trên chỉ là chặn dưới đáng tin với đúng luật hiện tại: một robot, một kiện, chi phí đơn vị, không có phương tiện vận chuyển khác và không có thao tác bốc/dỡ miễn phí. Nếu thêm vận chuyển tức thời, chi phí thay đổi, nhiều robot hỗ trợ hoặc giao đồng thời, phải **xem lại công thức**. Không dùng lại một heuristic khi đơn vị của nó không khớp với chi phí hành động.

### 6.3. A* kết hợp chi phí đã đi và ước lượng còn lại

**A\*** ưu tiên:

\[
f(s)=g(s)+h(s),
\]

trong đó `g(s)` là chi phí nhỏ nhất **đã biết** từ trạng thái đầu đến `s`. Nếu các chi phí hành động không âm và heuristic **không đánh giá quá cao** chi phí thực còn lại (*admissible*), với cách quản lý đường đi phù hợp, A* có thể trả kế hoạch tối ưu.

Một heuristic **nhất quán (consistent)** thỏa, với mọi chuyển `s→s'` qua `a`:

\[
h(s)\le c(a)+h(s'),\qquad h(\text{đích})=0.
\]

Tính nhất quán giúp quản lý các trạng thái đã duyệt đơn giản hơn. Heuristic bằng 0 cho mọi trạng thái làm A* trở thành **tìm kiếm chi phí đồng nhất** (*Uniform-Cost Search*); nó vẫn đúng nhưng không tận dụng thông tin đích.

### 6.4. Python: tính heuristic và chạy A*

Khối sau dùng lại `ACTIONS`, `LOCATIONS`, `ROADS`, `INITIAL`, `GOAL`, `applicable` và `apply_action` ở mục 3:

~~~python
from heapq import heappop, heappush
from itertools import count


def road_distance(source, target):
    if source == target:
        return 0
    queue = deque([(source, 0)])
    visited = {source}
    while queue:
        location, depth = queue.popleft()
        for start, end in ROADS:
            if start != location or end in visited:
                continue
            if end == target:
                return depth + 1
            visited.add(end)
            queue.append((end, depth + 1))
    return float("inf")


def heuristic(state):
    if GOAL <= state:
        return 0

    robot = next(
        location for location in LOCATIONS
        if f"Robot@{location}" in state
    )
    if "Carrying" in state:
        return road_distance(robot, "C") + 1

    package = next(
        location for location in LOCATIONS
        if f"Package@{location}" in state
    )
    return (
        road_distance(robot, package)
        + 1
        + road_distance(package, "C")
        + 1
    )


def astar_planning():
    serial = count()  # Tránh so sánh trực tiếp các frozenset khi đồng điểm.
    best_g = {INITIAL: 0}
    queue = [(heuristic(INITIAL), next(serial), 0, INITIAL, ())]

    while queue:
        _, _, cost, state, plan = heappop(queue)
        if cost != best_g[state]:
            continue  # Bỏ mục đã lỗi thời trong hàng đợi ưu tiên.

        if GOAL <= state:
            return list(plan), cost

        for action in ACTIONS:
            if not applicable(state, action):
                continue
            nxt = apply_action(state, action)
            nxt_cost = cost + action.cost
            if nxt_cost < best_g.get(nxt, float("inf")):
                best_g[nxt] = nxt_cost
                priority = nxt_cost + heuristic(nxt)
                heappush(
                    queue,
                    (priority, next(serial), nxt_cost,
                     nxt, plan + (action,)),
                )

    return None, float("inf")


astar_plan, astar_cost = astar_planning()
print("Kế hoạch A*:", [a.name for a in astar_plan or []])
print("Tổng chi phí:", astar_cost)
print("Heuristic trạng thái đầu:", heuristic(INITIAL))

# Kế hoạch A*: ['Load(A)', 'Move(A,B)', 'Move(B,C)', 'Unload(C)']
# Tổng chi phí: 4
# Heuristic trạng thái đầu: 4
~~~

Chú ý `serial` là bộ đếm tách các phần tử đồng ưu tiên; nhờ đó hàng đợi không cố so sánh trực tiếp các trạng thái `frozenset`. Bảng `best_g` giữ chi phí tốt nhất đã biết và cho phép cải thiện đường tới một trạng thái nếu tìm được lựa chọn rẻ hơn.

Trong miền ví dụ, h được tính từ số **bước di chuyển** và số thao tác bốc/dỡ, đồng nhất với đơn vị của `g`. Nếu sau này chi phí `Move` tính bằng **phút** và `Load` tính bằng **phút**, heuristic cũng phải chuyển sang **phút** trước khi cộng vào `g`.

## 7. Heuristic cho bài toán lập kế hoạch lớn

Không phải bài toán nào cũng có công thức khoảng cách rõ ràng. Một hướng phổ biến là xây dựng **bài toán nới lỏng** (*relaxed planning problem*): bỏ một số ràng buộc để ước lượng chi phí dễ hơn.

### 7.1. Nới lỏng hiệu ứng xóa (*delete relaxation*)

Trong mô hình STRIPS, một hành động thông thường có `Add` và `Del`. Nếu **bỏ qua hiệu ứng xóa**, các sự kiện đã đạt được sẽ không mất đi. Ví dụ, trong miền robot, `Move(A,B)` có thể làm cả `Robot@A` và `Robot@B` cùng đúng trong mô hình nới lỏng — điều này **không hợp lệ ngoài thực tế** nhưng cho phép tìm kiếm ước lượng ít ràng buộc hơn.

**Vì sao nới lỏng hữu ích?** Một vấn đề có ít ràng buộc hơn thường không cần nhiều chi phí hơn để đạt mục tiêu; nếu giải **tối ưu** bài toán nới lỏng với cùng chi phí hành động không âm, kết quả là một **chặn dưới** của chi phí tối ưu thực. Tuy nhiên, khi ta chỉ **ước lượng gần đúng** trên bài toán nới lỏng, chặn dưới không tự được bảo đảm.

Ba kiểu heuristic thường gặp:

| Heuristic | Ý tưởng | Điểm cần nhớ |
| --- | --- | --- |
| `h_max` | Với nhiều tiền điều kiện, lấy mức khó nhất trong các điều kiện | Thường là chặn dưới dưới các giả định chuẩn; có thể đánh giá thấp nhiều công việc cần làm cùng lúc |
| `h_add` | Cộng ước lượng chi phí của các tiền điều kiện | Có thể **đếm trùng** công việc dùng chung; không bảo đảm admissible |
| `h_FF` | Trích một kế hoạch xấp xỉ từ đồ thị lập kế hoạch nới lỏng và đếm hành động | Hữu ích để dẫn hướng; không tự bảo đảm tìm kế hoạch tối ưu |

Những heuristic này ước lượng dựa trên mô hình toán tử, không đòi dữ liệu huấn luyện. Ngoài ra, heuristic cũng có thể được học từ dữ liệu những bài toán đã giải trước, nhưng khi đó cần kiểm tra đặc trưng, dữ liệu huấn luyện, sai số và khả năng khái quát hóa khi trạng thái hoặc bài toán mới khác dữ liệu học.

### 7.2. Heuristic tốt cần những thuộc tính gì?

- **Đúng đơn vị:** nếu tối ưu thời gian, heuristic phải ước lượng thời gian; nếu tối ưu số bước, phải ước lượng số bước.
- **Có cơ sở mô hình:** mọi thành phần phải tương ứng với công việc còn lại hoặc một phép nới lỏng có giải thích.
- **Tính toán đủ rẻ:** nếu mỗi lần tính heuristic lại phải giải gần như toàn bộ bài toán gốc, chi phí tìm kiếm có thể không giảm.
- **Ưu tiên hữu ích:** những trạng thái tốt phải có điểm thấp hơn một cách hợp lý, giúp giảm số trạng thái được mở rộng.
- **Bảo đảm thích hợp:** nếu bài toán yêu cầu tối ưu chắc chắn, phải dùng heuristic đáp ứng điều kiện của thuật toán; nếu chỉ cần kế hoạch nhanh, có thể chấp nhận heuristic mạnh nhưng thiếu bảo đảm tối ưu, với đánh giá rõ ràng.

Heuristic là cách **đổi thời gian suy nghĩ lấy khả năng giảm tìm kiếm**. Một heuristic có vẻ “thông minh” chưa chắc giúp nhanh hơn nếu tính toán quá đắt.

## 8. Khi ràng buộc và chi phí thay đổi

### 8.1. Đếm hành động khác với tối ưu thời gian

Thử mở thêm đường **A → C trực tiếp** và đặt chi phí:

- `Move(A,B)`: 1 phút.
- `Move(B,C)`: 3 phút.
- `Move(A,C)`: 10 phút.
- `Load`, `Unload`: mỗi thao tác 1 phút.

Nếu tối ưu **số hành động**, kế hoạch `Load(A) → Move(A,C) → Unload(C)` chỉ có **3 thao tác**. Nhưng tổng thời gian là:

\[
1+10+1=\boxed{12\ \text{phút}}.
\]

Kế hoạch qua B có **4 thao tác**:

\[
1+1+3+1=\boxed{6\ \text{phút}}.
\]

Vì vậy, nếu tiêu chí thành công là **ít phút**, BFS theo số hành động không đủ. Dùng tìm kiếm chi phí đồng nhất, Dijkstra trên đồ thị trạng thái hoặc A* với heuristic **tính bằng phút**, đồng thời xây dựng lại các hành động/chi phí theo tình huống mới.

Đây là **biến thể giả định độc lập**, không thay đổi bảng số liệu hoặc mã ví dụ chi phí đơn vị ở các mục trước.

### 8.2. Ràng buộc cứng và mục tiêu tối ưu

| Phát biểu nghiệp vụ | Vai trò trong mô hình |
| --- | --- |
| Robot chỉ đi trên tuyến đường cho phép | **Ràng buộc cứng** của hành động `Move` |
| Không bốc kiện khi robot chưa ở nơi đặt kiện | **Tiền điều kiện** của `Load` |
| Sau khi dỡ kiện, kiện phải ở C | **Điều kiện mục tiêu** |
| Chọn kế hoạch ít thao tác nhất | **Hàm chi phí tối ưu** khi mỗi thao tác bằng 1 |
| Bốc kiện phải tốn ít nhất 2 phút | **Thời lượng/chi phí hành động** cần mô hình lại |
| Không được vượt pin hoặc tải trọng | **Ràng buộc tài nguyên**; trạng thái có thể cần thêm pin/tải |

Khi có pin, một trạng thái chỉ lưu `Robot@A` và `Carrying` có thể **không đủ**: hai trạng thái cùng vị trí nhưng khác mức pin có thể có những hành động tiếp theo khác nhau. Ta phải thêm đại lượng pin hoặc ràng buộc thích hợp vào trạng thái.

### 8.3. Lập kế hoạch khác gì bài toán thỏa mãn ràng buộc?

**CSP (Constraint Satisfaction Problem)** chủ yếu tìm một phép gán cho các biến sao cho tất cả ràng buộc đồng thời thỏa, ví dụ phân công ba robot cho ba ca trực mà không trùng lịch. **Lập kế hoạch** chú trọng **chuỗi hành động biến đổi trạng thái theo thời gian** từ đầu tới đích. Hai cách có liên hệ: bài toán lập kế hoạch có thể được mã hóa thành SAT/CSP tại một độ dài kế hoạch nhất định, còn các ràng buộc về tài nguyên/thời gian có thể dùng bộ giải chuyên biệt.

Đừng gán mọi yêu cầu “có nhiều điều kiện” thành CSP hoặc mọi bài toán có trạng thái thành lập kế hoạch. Câu hỏi chính là **phải tìm một cấu hình thỏa mãn** hay **một chuỗi thao tác có tiền điều kiện và hậu quả**.

## 9. Kiểm tra kế hoạch và thiết kế thí nghiệm

### 9.1. Đừng chỉ kiểm tra trạng thái cuối

Một kế hoạch cần qua các bước:

1. **Kiểm tra tiền điều kiện:** trước mỗi thao tác, mọi `Pre` đều đúng.
2. **Áp dụng hiệu ứng:** trạng thái sau đúng `Del` và `Add`; không phát sinh vị trí trùng hay kiện hàng “tự dịch chuyển”.
3. **Kiểm tra bất biến:** robot và kiện luôn thỏa các quy tắc của miền.
4. **Kiểm tra mục tiêu:** `G ⊆ trạng thái cuối`.
5. **Tính lại tổng chi phí:** cộng chi phí các hành động thật, không dùng riêng giá trị heuristic làm kết quả.
6. **Xử lý không có kế hoạch:** chỉ kết luận “không tìm thấy” khi quy trình tìm kiếm đã có điều kiện dừng phù hợp; hết thời gian tính toán không tương đương chứng minh vô nghiệm.

Ví dụ kiểm tra bất biến trên các trạng thái tạo bởi kế hoạch:

~~~python
def valid_state(state):
    robot_places = [
        place for place in LOCATIONS
        if f"Robot@{place}" in state
    ]
    package_places = [
        place for place in LOCATIONS
        if f"Package@{place}" in state
    ]
    package_count = len(package_places) + int("Carrying" in state)
    return len(robot_places) == 1 and package_count == 1


assert forward_plan is not None
assert backward_plan is not None
assert astar_plan is not None

for plan in (forward_plan, backward_plan, astar_plan):
    trace = simulate(plan)
    assert all(valid_state(state) for state in trace)
    assert GOAL <= trace[-1]
    assert sum(action.cost for action in plan) == 4
~~~

Đây là các kiểm tra **minh họa trên miền đồ chơi**; trong triển khai thực tế, còn phải xác nhận dữ liệu hành động, thời điểm, chi phí và khả năng thực thi ngoài hệ thống.

### 9.2. Chỉ số cần quan sát khi so sánh phương pháp

| Chỉ số | Cách hiểu |
| --- | --- |
| **Tính hợp lệ** | Mọi hành động khả thi khi thực hiện và không phá ràng buộc |
| **Tỷ lệ giải được** | Số bài toán tìm được kế hoạch trong giới hạn tài nguyên |
| **Chi phí kế hoạch** | Tổng chi phí thật; so với tối ưu hoặc baseline nếu biết |
| **Số nút mở rộng** | Số trạng thái/tập mục tiêu được lấy ra để tạo nhánh mới |
| **Số nút phát hiện** | Số trạng thái/tập mục tiêu đã đưa vào cấu trúc tìm kiếm |
| **Thời gian và bộ nhớ** | Tài nguyên dùng để tạo kế hoạch, tính cả heuristic |

Khi so sánh BFS, backward search và A*, hãy giữ **cùng miền, mục tiêu, dữ liệu và cách tính chi phí**; các chỉ số “số nút phát hiện” có thể không so trực tiếp về ý nghĩa khi một bên lưu trạng thái thế giới còn bên kia lưu tập mục tiêu.

## 10. Bài tập tự luyện

Giữ nguyên các giả định ở mục 1, trừ khi đề nói rõ đang xét biến thể khác. Hãy tự giải trước khi xem gợi ý.

### Bài 1 — Xác định trạng thái và hành động

Tại trạng thái `s={Robot@B, Carrying}`:

a. `Load(B)` có áp dụng được không? Vì sao?

b. `Move(B,C)` có áp dụng được không? Trạng thái sau hành động là gì?

c. `Unload(B)` có áp dụng được không? Nếu làm vậy, đã đạt mục tiêu chưa?

### Bài 2 — Hồi quy tập mục tiêu

Cho `G={Package@C}` và hành động `Unload(C)` có:

- `Pre={Robot@C,Carrying}`;
- `Add={Package@C}`;
- `Del={Carrying}`.

Hãy tính `Regress(G,Unload(C))`. Sau đó hồi quy kết quả qua `Move(B,C)` và giải thích vì sao `Load(A)` chưa thể được đặt ngay trước `Unload(C)`.

### Bài 3 — Heuristic có ý nghĩa gì?

Trong miền chi phí đơn vị:

a. Tính heuristic khoảng cách ở mục 6 cho các trạng thái: `{Robot@A,Package@A}`, `{Robot@B,Carrying}`, `{Robot@C,Carrying}` và `{Robot@C,Package@C}`.

b. Vì sao heuristic đếm mục tiêu chưa đạt không phân biệt được ba trạng thái chưa kết thúc trên?

c. Nếu thêm thao tác chuyển kiện trực tiếp từ A đến C chỉ tốn 1 đơn vị, công thức heuristic cũ có còn bảo đảm không đánh giá quá cao không?

### Bài 4 — Đường ít bước hay ít phút?

Dùng biến thể ở mục 8 có `Move(A,C)=10` phút, `Move(A,B)=1` phút, `Move(B,C)=3` phút, `Load=Unload=1` phút.

a. So sánh số thao tác và tổng phút của tuyến trực tiếp với tuyến qua B.

b. Nếu yêu cầu là “giao càng nhanh càng tốt”, nên ưu tiên BFS hay Uniform-Cost Search/A*? Vì sao?

### Bài 5 — Phân biệt tiến và lùi

Một robot đang ở A, kiện ở A, mục tiêu là kiện ở C:

a. Trong tìm kiếm tiến, nút bắt đầu và điều kiện dừng là gì?

b. Trong tìm kiếm lùi, nút bắt đầu và điều kiện dừng là gì?

c. Vì sao thuật toán hồi quy có thể bỏ qua nhiều hành động không liên quan, nhưng vẫn cần kiểm tra lại kế hoạch bằng mô phỏng tiến?

### Gợi ý tự đối chiếu

**Bài 1.** a. **Không**, vì `Load(B)` yêu cầu `Package@B`, nhưng trạng thái hiện tại đang mang kiện. b. **Có**, kết quả `{Robot@C,Carrying}`. c. **Có**, kết quả `{Robot@B,Package@B}`, chưa đạt `Package@C`.

**Bài 2.** Hồi quy qua `Unload(C)` cho `{Robot@C,Carrying}`; qua `Move(B,C)` cho `{Robot@B,Carrying}`. Không đặt `Load(A)` ngay trước `Unload(C)` vì hành động `Load(A)` cần robot ở A và **không tạo `Robot@C`** cho việc dỡ ở C; phải có bước di chuyển phù hợp.

**Bài 3.** a. Lần lượt **4, 2, 1, 0**. b. Cả ba trạng thái chưa đạt `Package@C` đều chỉ thiếu cùng một mục tiêu, nên `h_goal-count=1`. c. **Không**: hành động mới có thể đưa kiện đến đích rẻ hơn chặn dưới cũ; phải xây dựng lại heuristic theo tập hành động/chi phí mới.

**Bài 4.** a. Trực tiếp **3 thao tác, 12 phút**; qua B **4 thao tác, 6 phút**. b. Dùng **Uniform-Cost Search** hoặc **A\*** với heuristic tính theo phút vì chi phí các hành động khác nhau; BFS chỉ bảo đảm số thao tác ít nhất.

**Bài 5.** a. Bắt đầu từ `{Robot@A,Package@A}`, dừng khi trạng thái chứa `Package@C`. b. Bắt đầu từ tập cần `{Package@C}`, dừng khi tập điều kiện hồi quy là tập con của trạng thái đầu. c. Hồi quy ưu tiên hành động thêm mục tiêu hiện tại nên ít phân nhánh vô ích; nhưng có thể sinh tập điều kiện mâu thuẫn hoặc thiếu ràng buộc miền, nên phải mô phỏng từ `s₀` và kiểm tra tiền điều kiện, bất biến, kết quả.

## Tổng kết

**Tìm kiếm tiến** mô phỏng các hành động khả thi từ trạng thái đầu để đạt đích; **tìm kiếm lùi** thay mục tiêu bằng những điều kiện cần trước các hành động có thể tạo ra nó. Hai hướng dựa trên cùng một mô hình trạng thái và toán tử, nhưng mở rộng các loại nút khác nhau. **Heuristic** ước lượng công việc còn lại để dẫn hướng tìm kiếm, còn A* kết hợp chi phí đã đi với ước lượng đó. Một kế hoạch chỉ đáng tin khi **mọi tiền điều kiện được đáp ứng, hiệu ứng và ràng buộc nhất quán, mục tiêu đạt được và tổng chi phí được tính theo đơn vị đúng**. Đây là nền tảng để mở rộng sang lập kế hoạch có tài nguyên, thời gian, nhiều đối tượng hoặc tích hợp với suy luận và học máy trong hệ thống AI.
