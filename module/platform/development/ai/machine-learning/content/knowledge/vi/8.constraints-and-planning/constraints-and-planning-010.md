# Thực hành xếp lịch, phân công và lập chuỗi hành động

Một nhóm triển khai dự án học máy cần bố trí nhân sự, phòng làm việc và thứ tự các bước để hoàn thành một đợt thử nghiệm. **Dữ liệu huấn luyện phải sẵn sàng trước khi huấn luyện**, bộ đánh giá độc lập phải được chuẩn bị trước khi báo cáo kết quả, và một người không thể tham gia hai hoạt động cùng thời điểm. Bài toán này có thể giải bằng **tìm kiếm có ràng buộc** và **lập kế hoạch hành động**, miễn là ta diễn đạt được các điều kiện một cách chính xác.

Trong module **AI_MACHINE_LEARNING**, việc chuyển yêu cầu thực tế thành bài toán tìm kiếm, suy luận hoặc học máy có vai trò quyết định. Bài thực hành này thuộc nhánh **ràng buộc và kế hoạch**: dữ liệu về công việc, nhân sự, tài nguyên và phụ thuộc được biến thành một mô hình có thể kiểm tra, tìm nghiệm và đánh giá. Kết quả sau đó có thể hỗ trợ xây dựng quy trình chuẩn bị dữ liệu, huấn luyện, so sánh mô hình và kiểm soát các bước đánh giá khả năng khái quát hóa.

Bài học sử dụng **một tình huống giả định, tự chứa**; mọi tên, điều kiện và con số đều phục vụ thực hành, không phải dữ liệu doanh nghiệp thật. Người học sẽ giải cùng tình huống theo ba góc nhìn:

1. **Xếp lịch (scheduling):** hoạt động nào diễn ra tại thời điểm nào?
2. **Phân công (assignment):** ai thực hiện, dùng phòng nào, có trùng tài nguyên không?
3. **Lập chuỗi hành động (planning):** điều kiện nào phải hoàn thành trước để được thực hiện bước tiếp theo?

Sau bài học, bạn có thể lập bảng dữ kiện, phát biểu CSP, kiểm tra lịch bằng tay, cài đặt bộ tìm kiếm nhỏ bằng Python, giải thích vì sao một lịch tối ưu, mô hình hóa hành động bằng điều kiện trước và hiệu ứng, cũng như điều chỉnh kế hoạch khi tình huống thay đổi.

## 1. Phát biểu tình huống và các giả định

Một nhóm phải hoàn thành **bốn hoạt động**, ký hiệu A, B, C, D:

| Mã | Hoạt động | Nhân sự có kỹ năng | Phòng được phép | Điều kiện trước |
| --- | --- | --- | --- | --- |
| A | Chuẩn bị và kiểm tra tập huấn luyện | Lan | R1 hoặc R2 | Không có |
| B | Chuẩn bị nhãn của tập đánh giá độc lập | Minh | R2 | Không có |
| C | Huấn luyện mô hình trên tập train | Lan | R2 | Hoàn thành A |
| D | Đánh giá trên tập giữ lại và trình bày | Lan hoặc Minh | R1 hoặc R2 | Hoàn thành B và C |

**Ranh giới dữ liệu:** A chuẩn bị tập huấn luyện (bao gồm nhãn train nếu là học có giám sát), còn B hoàn thiện tập đánh giá độc lập cùng nhãn tham chiếu. C chỉ huấn luyện bằng dữ liệu từ A; D mới dùng tập giữ lại của B để đánh giá mô hình đã hoàn thành ở C. Ví dụ giả định dữ liệu train và tập đánh giá đã được tách đúng cách, không trùng lặp hoặc rò rỉ; dự án thực tế cần kiểm tra quy tắc tách theo người học, thời gian và nguồn dữ liệu phù hợp.

**Nguồn lực:** có hai nhân sự Lan, Minh và hai phòng R1, R2. Trong một khung giờ, một người chỉ làm **tối đa một hoạt động**, và một phòng chỉ phục vụ **tối đa một hoạt động**. Nếu không được liệt kê trong bảng, một nhân sự/phòng **không đủ điều kiện** cho hoạt động đó.

**Thời gian:** có bốn slot số `1,2,3,4`, từ sớm đến muộn. Mỗi hoạt động kéo dài **đúng một slot**, không gián đoạn, và nếu hoạt động X là tiền nhiệm của Y thì X phải kết thúc trước khi Y bắt đầu. Vì mỗi hoạt động chiếm một slot, điều kiện này tương đương `s_X < s_Y`.

**Mục tiêu chính:** hoàn thành toàn bộ hoạt động trong **ít slot nhất** (tối thiểu hóa *makespan*). Khi có nhiều lịch cùng makespan, nhóm có **sở thích mềm**: để Minh phụ trách D, và dùng phòng R1 cho D. Mỗi sở thích không được đáp ứng tính một điểm phạt, chỉ dùng để phá hòa giữa các lịch có cùng makespan.

**Giả định thêm:** Lan, Minh và cả hai phòng đều sẵn sàng ở bốn slot, không có thời gian chuyển phòng hay chuẩn bị giữa hai slot; một hoạt động chiếm đúng một người và một phòng; không có giới hạn ngân sách khác. Đây là các giả định cần xác nhận lại nếu áp dụng vào một dự án thực tế.

### 1.1. Tách mục tiêu, quyết định và dữ liệu

| Nhóm thông tin | Ví dụ | Vai trò |
| --- | --- | --- |
| Mục tiêu thực tế | Hoàn thành dự án sớm, không trùng tài nguyên | Tiêu chuẩn đánh giá phương án |
| Quyết định | Slot, nhân sự và phòng của từng hoạt động | Giá trị cần giải |
| Dữ liệu đầu vào | Kỹ năng người, phòng phù hợp, số slot, danh sách phụ thuộc | Xác định miền và ràng buộc |
| Điều kiện cứng | Hoạt động đúng kỹ năng, đúng phòng, không trùng lịch, đúng thứ tự | Vi phạm thì lịch không hợp lệ |
| Sở thích mềm | D do Minh phụ trách, dùng R1 | Dùng để so sánh các lịch hợp lệ |
| Đầu ra | Lịch gồm A–D, kèm nhân sự/phòng, makespan, điểm phạt | Cơ sở để triển khai công việc |

Đừng nhầm **dữ liệu đã biết** như “B cần phòng R2” với **biến quyết định** như “B sẽ được xếp vào slot nào”. Khi quy tắc về phòng, nhân sự hoặc thứ tự bị bỏ sót, bộ giải có thể trả một lịch hợp lệ theo *mô hình* nhưng không thực hiện được ngoài đời.

## 2. Mô hình xếp lịch và phân công thành CSP

Một **Constraint Satisfaction Problem (CSP)** được mô tả bằng bộ ba `(X,D,C)`: tập biến `X`, miền giá trị `D` và tập ràng buộc `C`.

### 2.1. Chọn biến quyết định

Với mỗi hoạt động `i\in\{A,B,C,D\}`, khai báo ba biến:

- `s_i`: slot thực hiện.
- `p_i`: nhân sự thực hiện.
- `r_i`: phòng được dùng.

Mỗi hoạt động phải được gán **đúng một bộ ba** `(s_i,p_i,r_i)`. Toàn bộ lời giải là tập bốn bộ ba này.

Ví dụ, `(s_A,p_A,r_A)=(1,\text{Lan},\text{R1})` nghĩa là hoạt động A ở slot 1, do Lan thực hiện trong phòng R1. Không được gộp tất cả hoạt động vào một biến “ngày thực hiện” nếu điều đó làm mất thông tin về nhân sự và phòng cần kiểm tra.

### 2.2. Miền cho từng biến

\[
D(s_i)=\{1,2,3,4\}\quad\text{với mọi }i.
\]

Miền người và phòng phụ thuộc hoạt động:

| Hoạt động | Miền nhân sự `D(p_i)` | Miền phòng `D(r_i)` |
| --- | --- | --- |
| A | `\{\text{Lan}\}` | `\{\text{R1},\text{R2}\}` |
| B | `\{\text{Minh}\}` | `\{\text{R2}\}` |
| C | `\{\text{Lan}\}` | `\{\text{R2}\}` |
| D | `\{\text{Lan},\text{Minh}\}` | `\{\text{R1},\text{R2}\}` |

Có thể coi **một biến của mỗi hoạt động có miền là các bộ ba hợp lệ**. Chẳng hạn, miền A trước khi xét phụ thuộc và trùng tài nguyên chứa `4\times1\times2=8` bộ ba khả dĩ. Đây là cách **gộp biến** hữu ích để viết mã thực hành; về ngữ nghĩa vẫn cần kiểm tra riêng các ràng buộc giữa hoạt động.

### 2.3. Ràng buộc cứng về thứ tự

Từ dữ kiện “C sau A”, “D sau B và C”:

\[
s_A < s_C,\qquad s_B < s_D,\qquad s_C < s_D.
\]

Có thể biểu diễn thành đồ thị phụ thuộc có hướng:

```text
A ─────> C ─────> D
                    ^
B ──────────────────┘
```

Các cạnh thể hiện **điều kiện tiền nhiệm**; không nhất thiết thể hiện việc mọi hoạt động phải làm tuần tự. A và B **không phụ thuộc nhau**, nên có thể diễn ra đồng thời nếu không tranh chấp tài nguyên.

Với hoạt động kéo dài `d_i` slot, cần thay điều kiện `s_i<s_j` bằng điều kiện bắt đầu–kết thúc phù hợp, chẳng hạn `s_i+d_i\le s_j` nếu `s_i` biểu diễn thời điểm bắt đầu trên trục thời gian liên tục hoặc mốc đầu slot. Không được dùng điều kiện chỉ khác slot nếu công việc có thể kéo dài nhiều slot.

### 2.4. Ràng buộc cứng về tài nguyên

Hai hoạt động khác nhau `i\ne j` cùng diễn ra trong **một slot** thì phải có **nhân sự khác nhau** và **phòng khác nhau**:

\[
s_i=s_j \Longrightarrow
\bigl(p_i\ne p_j \;\land\; r_i\ne r_j\bigr).
\]

Tương đương:

\[
\forall i<j:\quad
(s_i\ne s_j)\;\lor\;
\bigl(p_i\ne p_j\land r_i\ne r_j\bigr).
\]

Đây là **ràng buộc có điều kiện**, không phải `\operatorname{AllDifferent}(s_A,s_B,s_C,s_D)`. Nếu dùng AllDifferent trên các slot, ta sẽ cấm cả A và B cùng diễn ra ở slot 1, dù hai hoạt động có thể dùng **người và phòng khác nhau**. Điều đó làm mất một phương án tốt.

Các điều kiện về kỹ năng và phòng tương thích đã được phản ánh vào miền `D(p_i)`, `D(r_i)`. Một bộ giải khác có thể giữ miền rộng rồi diễn đạt thành ràng buộc đơn ngôi; hai cách có thể tương đương về tập nghiệm nếu được mô hình hóa đúng.

### 2.5. Mục tiêu tối ưu và ưu tiên mềm

Chỉ cần **CSP thỏa mãn** nếu mục tiêu là “tìm một lịch hợp lệ”. Nhưng bài toán này còn muốn kết thúc sớm và lựa chọn người/phòng cho D theo sở thích.

Vì mỗi hoạt động chiếm đúng một slot, định nghĩa:

\[
M=\max(s_A,s_B,s_C,s_D).
\]

`M` là **số slot đến khi hoàn thành** tính từ slot 1, không phải tổng số *giờ công* (bốn hoạt động vẫn tiêu tốn bốn đơn vị hoạt động).

Điểm phạt mềm:

\[
P=\mathbf{1}[p_D\ne\text{Minh}]
+\mathbf{1}[r_D\ne\text{R1}],
\]

với `\mathbf{1}[\cdot]` bằng 1 nếu điều kiện trong ngoặc đúng, bằng 0 nếu sai.

Ta chọn phương án hợp lệ có cặp mục tiêu `(M,P)` **nhỏ nhất theo thứ tự từ điển**: trước hết tối thiểu `M`; chỉ khi `M` bằng nhau mới tối thiểu `P`. Cách này tránh tình trạng giảm một điểm phạt mềm lại được ưu tiên hơn việc hoàn thành sớm một slot, điều mà yêu cầu ban đầu không cho phép.

Đây là một **Constraint Optimization Problem (COP)** xây trên CSP. Không bao giờ cho phép vi phạm điều kiện cứng chỉ để giảm `P`.

## 3. Giải lịch bằng tay và chứng minh tối ưu

### 3.1. Một lịch hợp lệ

Đề xuất:

| Hoạt động | Slot `s_i` | Nhân sự `p_i` | Phòng `r_i` |
| --- | ---: | --- | --- |
| A | 1 | Lan | R1 |
| B | 1 | Minh | R2 |
| C | 2 | Lan | R2 |
| D | 3 | Minh | R1 |

Sơ đồ:

```text
           Slot 1             Slot 2             Slot 3          Slot 4
R1         A / Lan            (trống)             D / Minh        (trống)
R2         B / Minh           C / Lan             (trống)         (trống)
           |                  |                    |
           A và B song song   Đã hoàn thành A     Sau B và C xong
```

**Kiểm tra ràng buộc:**

1. **Đúng miền:** A có Lan/R1; B có Minh/R2; C có Lan/R2; D có Minh/R1. Mọi slot trong 1–4.
2. **Đúng thứ tự:** `s_A=1<s_C=2<s_D=3`; đồng thời `s_B=1<s_D=3`.
3. **Không trùng người:** ở slot 1 có Lan làm A và Minh làm B; các slot 2, 3 chỉ có một hoạt động.
4. **Không trùng phòng:** ở slot 1 dùng R1 cho A và R2 cho B.
5. **Mục tiêu:** `M=\max(1,1,2,3)=3`; D do Minh và dùng R1 nên `P=0`.

Lịch trên **hợp lệ** với mọi giả định đã nêu.

### 3.2. Vì sao không thể hoàn thành trong hai slot?

Vì ba hoạt động A, C, D có quan hệ trước–sau nghiêm ngặt:

\[
s_A<s_C<s_D.
\]

Mỗi hoạt động chiếm một slot, nên chuỗi `A\to C\to D` cần **ít nhất ba slot khác nhau**. Do đó:

\[
M\ge3.
\]

Ta đã tìm thấy lịch hợp lệ có `M=3`, nên **3 là makespan tối ưu toàn cục** trong mô hình này. Đây là chứng minh bằng **cận dưới và nghiệm đạt cận**, mạnh hơn việc chỉ nói “đã thử và thấy lịch 3 slot”.

Một lịch tuần tự A, B, C, D ở các slot 1, 2, 3, 4 cũng có thể hợp lệ, nhưng `M=4` và không tối ưu về thời gian. Tối ưu hóa đã tận dụng việc A và B độc lập và đủ tài nguyên để làm đồng thời.

### 3.3. Xác định lịch tối ưu chưa có nghĩa đã tối ưu mọi tiêu chí

Một lịch khác vẫn có thể đạt `M=3` nhưng phân công D cho Lan hoặc dùng phòng R2, khiến điểm phạt mềm `P>0`. Theo mục tiêu hai tầng của bài, chọn lịch có `(M,P)=(3,0)`.

Đừng tự thay mục tiêu thành “cân bằng số việc giữa Lan và Minh” hoặc “giảm số lần đổi phòng” nếu chưa có yêu cầu và cách tính cụ thể. Những tiêu chí bổ sung có thể làm thay đổi lời giải cuối.

## 4. Phát hiện lỗi mô hình hóa qua các lịch sai

| Lịch/đề xuất | Vấn đề | Vì sao cần sửa |
| --- | --- | --- |
| A và B đều ở slot 1, đều dùng R2 | Hai hoạt động tranh chấp cùng phòng | Tách phòng; ví dụ chuyển A sang R1 |
| A slot 2, C slot 1 | C bắt đầu trước A | Vi phạm `s_A<s_C` |
| B slot 3, D slot 2 | D xảy ra trước B | Vi phạm `s_B<s_D` |
| C và D cùng slot 2 | D cần hoàn thành C trước | Vi phạm `s_C<s_D` dù có thể khác người/phòng |
| C do Minh thực hiện | Minh không thuộc miền nhân sự C | Phân công ngoài năng lực đã xác nhận |
| D sử dụng phòng R3 | R3 không được cung cấp trong bài toán | Tạo tài nguyên không tồn tại |
| D không được ưu tiên Minh nhưng vẫn thỏa hard constraint | Không vi phạm tính hợp lệ | Chỉ tăng **điểm phạt mềm**, không tự loại lịch |
| Buộc cả A, B, C, D có slot khác nhau | Quá chặt | Cấm A/B đồng thời, làm mất lịch tối ưu 3 slot |

Một lỗi thường khó phát hiện là **thiếu thông tin về thời lượng**. Nếu C thực tế cần **hai slot**, lịch vừa nêu có thể sai dù phép so sánh các số slot vẫn “đúng” theo mô hình một-slot. Khi đổi giả định thời lượng, phải sửa cả mô hình lẫn cách kiểm chứng.

## 5. Cài đặt lịch và phân công bằng Python thuần

Chúng ta sẽ viết một **bộ tìm kiếm quay lui (backtracking)** nhỏ để liệt kê các bộ ba khả dĩ cho từng hoạt động, kiểm tra ràng buộc ngay khi gán, rồi chọn lịch tốt nhất theo `(M,P)`.

Mã dùng Python tiêu chuẩn, không cần cài thêm thư viện. Vì chỉ có bốn hoạt động và bốn slot, cài đặt đơn giản này đủ để hiểu và tự kiểm tra. Với dự án lớn, nên dùng bộ giải ràng buộc thích hợp hoặc thêm kỹ thuật MRV, forward checking, propagation và ràng buộc toàn cục.

```python
from itertools import product

TASKS = ("A", "B", "C", "D")
SLOTS = (1, 2, 3, 4)

PEOPLE = {
    "A": ("Lan",),
    "B": ("Minh",),
    "C": ("Lan",),
    "D": ("Minh", "Lan"),
}
ROOMS = {
    "A": ("R1", "R2"),
    "B": ("R2",),
    "C": ("R2",),
    "D": ("R1", "R2"),
}

# (việc phải xong trước, việc tiếp theo)
PRECEDENCE = (("A", "C"), ("B", "D"), ("C", "D"))


def valid_partial(assignments):
    """Kiểm tra những ràng buộc đã đủ dữ liệu để đánh giá."""
    for before, after in PRECEDENCE:
        if before in assignments and after in assignments:
            if assignments[before][0] >= assignments[after][0]:
                return False

    items = list(assignments.items())
    for index, (_, (slot_a, person_a, room_a)) in enumerate(items):
        for _, (slot_b, person_b, room_b) in items[index + 1:]:
            if slot_a == slot_b:
                if person_a == person_b or room_a == room_b:
                    return False
    return True


def objective(assignments):
    """Min (makespan, soft_penalty) theo thứ tự từ điển."""
    makespan = max(slot for slot, _, _ in assignments.values())
    slot_d, person_d, room_d = assignments["D"]
    soft_penalty = int(person_d != "Minh") + int(room_d != "R1")
    return (makespan, soft_penalty)


def solve(blocked_people=(), blocked_rooms=()):
    """
    blocked_people: các cặp (người, slot) không sẵn sàng.
    blocked_rooms: các cặp (phòng, slot) không sẵn sàng.
    Trả (lịch, (makespan, penalty)), hoặc (None, None).
    """
    domains = {}
    for task in TASKS:
        domains[task] = [
            (slot, person, room)
            for slot, person, room in product(
                SLOTS, PEOPLE[task], ROOMS[task]
            )
            if (person, slot) not in blocked_people
            and (room, slot) not in blocked_rooms
        ]

    best_schedule = None
    best_score = None

    def search(index, assignment):
        nonlocal best_schedule, best_score

        if index == len(TASKS):
            score = objective(assignment)
            if best_score is None or score < best_score:
                best_schedule = dict(assignment)
                best_score = score
            return

        task = TASKS[index]
        for candidate in domains[task]:
            assignment[task] = candidate
            if valid_partial(assignment):
                search(index + 1, assignment)
            del assignment[task]

    search(0, {})
    return best_schedule, best_score


def show(label, result):
    schedule, score = result
    print(label)
    if schedule is None:
        print("  Không có lịch hợp lệ.")
        return
    for task in TASKS:
        slot, person, room = schedule[task]
        print(f"  {task}: slot {slot}, {person}, {room}")
    print("  (makespan, penalty) =", score)


normal = solve()
show("Lịch bình thường:", normal)

assert normal[0] is not None
assert normal[1] == (3, 0)

# Thay đổi tình huống: Minh bận ở slot 1.
changed = solve(blocked_people={("Minh", 1)})
show("Khi Minh không có mặt ở slot 1:", changed)

assert changed[0] is not None
assert changed[1] == (4, 0)
```

### 5.1. Đọc luồng thực thi

- `product(SLOTS, PEOPLE[task], ROOMS[task])` tạo **miền bộ ba** của từng hoạt động.
- `valid_partial` kiểm tra các điều kiện **đã có đủ thông tin** trong phép gán hiện tại: quan hệ trước–sau và xung đột người/phòng.
- `search` thử gán lần lượt A, B, C, D. Nếu phát hiện xung đột, nó bỏ nhánh đó ngay; nếu chưa xung đột, tiếp tục tới hoạt động kế tiếp.
- Khi đã gán đủ bốn hoạt động, `objective` tính `(makespan, penalty)`. Bộ giải giữ lịch nhỏ nhất **theo thứ tự từ điển**.
- `dict(assignment)` giữ một bản sao nghiệm, để thao tác quay lui sau đó không thay đổi lịch tốt nhất đã lưu.
- Giá trị `(None,None)` nghĩa là không có nghiệm trong **miền và dữ kiện đang xét**; không có nghĩa bất kỳ biến thể nào của bài toán thực tế cũng vô nghiệm.

Với dữ kiện ban đầu, có thể nhận được lịch đã kiểm tra ở mục 3: A và B slot 1, C slot 2, D slot 3, điểm `(3,0)`. Thuật toán tìm kiếm lịch có điểm nhỏ nhất bằng cách thử các ứng viên; riêng lập luận `A\to C\to D` ở mục 3 còn **chứng minh** không thể có lịch ngắn hơn.

### 5.2. Vì sao đây là tìm kiếm đúng nhưng chưa phải bộ giải quy mô lớn?

Các miền trước khi xét ràng buộc có kích thước:

\[
|D_A|=4\cdot1\cdot2=8,\quad
|D_B|=4\cdot1\cdot1=4,\quad
|D_C|=4\cdot1\cdot1=4,\quad
|D_D|=4\cdot2\cdot2=16.
\]

Nếu duyệt thẳng tất cả các tổ hợp, ta có `8\times4\times4\times16=2048` cách gán bộ ba. Với bốn hoạt động đây là mức nhỏ. Nhưng khi tăng số công việc, thời điểm và tài nguyên, tích kích thước miền có thể rất lớn.

Bộ giải trên có **cắt tỉa bằng ràng buộc trên phép gán từng phần** nhưng chưa:

- Tự động chọn biến theo **MRV** (biến còn ít lựa chọn hợp lệ nhất).
- Loại giá trị tương lai bằng **forward checking** hoặc **arc consistency**.
- Dùng cận dưới của makespan để bỏ nhánh chắc chắn không thể tốt hơn nghiệm hiện tại.
- Giải các ràng buộc thời lượng nhiều slot, giới hạn công suất nhiều người, thời gian di chuyển hoặc nhiệm vụ có thể chia nhỏ.

Với ứng dụng thật, có thể chuyển sang mô hình **constraint programming** với ràng buộc interval/no-overlap, hoặc bài toán lập lịch bằng integer programming. Điều quan trọng vẫn là **giữ nguyên định nghĩa tính hợp lệ** khi thay bộ giải.

## 6. Phân tích tình huống thay đổi: lập lịch lại (*rescheduling*)

Giả sử ngay trước ngày triển khai, **Minh không thể làm việc ở slot 1**. Khi đó hoạt động B không còn được đặt ở slot 1, vì B chỉ có thể do Minh thực hiện. Dữ kiện này không xóa hoạt động B hay thay đổi quan hệ phụ thuộc; nó chỉ **thu hẹp miền khả dụng** của nhân sự.

Bộ giải ở mục 5 gọi:

```python
changed = solve(blocked_people={("Minh", 1)})
```

Một lịch hợp lệ mới là:

| Hoạt động | Slot | Nhân sự | Phòng |
| --- | ---: | --- | --- |
| A | 1 | Lan | R1 |
| B | 2 | Minh | R2 |
| C | 3 | Lan | R2 |
| D | 4 | Minh | R1 |

Lịch này có makespan `M=4`, điểm phạt mềm `P=0`.

### 6.1. Vì sao không còn lịch ba slot?

Để hoàn thành trong ba slot, chuỗi A→C→D buộc:

\[
s_A=1,\quad s_C=2,\quad s_D=3.
\]

B cần diễn ra **trước D**, nghĩa là B ở slot 1 hoặc 2. Nhưng:

- Slot 1 **không có Minh** nên B không thể ở đó.
- Slot 2 **đã dành R2 cho C**, trong khi B bắt buộc dùng R2; không thể cùng phòng.

Vì vậy B không thể được xếp trong một lịch ba slot. Cận dưới mới là **ít nhất 4 slot**, và lịch ở bảng đã đạt 4, nên makespan 4 là tối ưu trong dữ kiện mới.

Đây là một ví dụ về **tái lập kế hoạch**: khi dữ liệu đầu vào thay đổi, mô hình và bộ giải phải tạo lại phương án phù hợp. Nếu một hoạt động **đã bắt đầu hoặc hoàn thành**, cần thêm điều kiện giữ nguyên các quyết định đã thực hiện; không được tự động đổi lịch trong quá khứ.

### 6.2. Khi nào báo vô nghiệm thay vì tự sửa?

Nếu chỉ có ba slot và Minh lại không sẵn sàng slot 1, mô hình này **vô nghiệm**. Người lập lịch có thể thảo luận lựa chọn tăng thêm slot, bổ sung phòng R2 khác, thay đổi nhân sự đủ kỹ năng cho B hoặc điều chỉnh điều kiện trước–sau **nếu nghiệp vụ cho phép**. Bộ giải không được tự ý “bỏ B” hay “cho C làm trước A” để tạo một lịch trông có vẻ hoàn chỉnh.

Khi có nhiều yêu cầu khó thỏa đồng thời, nên phân biệt:

- **Thất bại kỹ thuật:** lỗi dữ liệu đầu vào, thiếu miền, lập trình sai bộ giải.
- **Vô nghiệm đúng theo mô hình:** tất cả phép gán bị loại bởi các điều kiện cứng.
- **Mô hình không phản ánh thực tế:** thiếu nguồn lực, điều kiện chưa xác nhận hoặc ràng buộc bị ghi sai.

Có thể tìm **tập ràng buộc gây mâu thuẫn** (*unsatisfiable core*) hoặc đưa ra giải thích có thể kiểm tra để người sở hữu quy trình quyết định điều chỉnh.

## 7. Chuyển lịch thành mô hình lập chuỗi hành động

Bây giờ đổi câu hỏi: thay vì hỏi “A, B, C, D ở slot nào và ai làm?”, hãy hỏi **“cần hoàn thành những bước nào trước khi được đánh giá và trình bày kết quả?”**. Đó là bài toán lập kế hoạch hành động (*classical planning*) ở mức trạng thái logic.

Một mô hình lập kế hoạch xác định:

- **Trạng thái:** tập sự kiện (*facts*) hiện đúng, ví dụ `done_A`, `done_B`.
- **Trạng thái ban đầu:** những điều đã hoàn thành trước khi lập kế hoạch.
- **Hành động:** một bước có thể thực hiện, ví dụ `do_C`.
- **Tiền điều kiện (preconditions):** những fact phải đúng trước khi hành động chạy.
- **Hiệu ứng (effects):** những fact trở thành đúng/sai sau hành động.
- **Điều kiện đích:** tình trạng mà kế hoạch cần đạt.

Trong ví dụ giản lược, ban đầu chưa hoàn thành hoạt động nào:

\[
S_0=\varnothing,\qquad
G=\{done_A,done_B,done_C,done_D\}.
\]

Mỗi hành động thực hiện xong một hoạt động, với các tiền điều kiện:

| Hành động | Tiền điều kiện | Hiệu ứng thêm | Hiệu ứng xóa |
| --- | --- | --- | --- |
| `do_A` | Không có | `done_A` | Không có |
| `do_B` | Không có | `done_B` | Không có |
| `do_C` | `done_A` | `done_C` | Không có |
| `do_D` | `done_B` và `done_C` | `done_D` | Không có |

Đây là mô hình **monotonic**: fact “đã hoàn thành” được thêm và không bị xóa. Trong hệ thống thật, có thể cần hiệu ứng làm mất tài nguyên, phát sinh lỗi hoặc phải làm lại bước trước; khi đó mô hình hành động phức tạp hơn.

### 7.1. Chuỗi hành động hợp lệ

Một kế hoạch tuần tự hợp lệ là:

\[
\pi=(do_A,\ do_B,\ do_C,\ do_D).
\]

Diễn biến trạng thái:

| Bước | Hành động | Vì sao được phép? | Trạng thái sau bước |
| --- | --- | --- | --- |
| 0 | Chưa làm | Bắt đầu | `\varnothing` |
| 1 | `do_A` | Không có tiền điều kiện | `\{done_A\}` |
| 2 | `do_B` | Không có tiền điều kiện | `\{done_A,done_B\}` |
| 3 | `do_C` | Đã có `done_A` | `\{done_A,done_B,done_C\}` |
| 4 | `do_D` | Đã có `done_B,done_C` | `G` |

`(do_B,do_A,do_C,do_D)` hoặc `(do_A,do_C,do_B,do_D)` cũng là thứ tự tuần tự hợp lệ. **Không phải tất cả thứ tự** đều hợp lệ: làm `do_D` trước `do_C` sẽ vi phạm tiền điều kiện.

### 7.2. Thứ tự từng phần khác với thứ tự tuyến tính

Đồ thị phụ thuộc chỉ bắt buộc:

\[
A\prec C,\qquad B\prec D,\qquad C\prec D.
\]

Nó **không buộc** A trước B hay B trước A. Vì thế **kế hoạch thứ tự từng phần (partial-order plan)** để ngỏ quyền thực hiện A và B đồng thời khi đủ tài nguyên.

Một chuỗi hành động dài **4 bước** là *một cách tuyến tính hóa* các quan hệ đó. Trong lịch có tài nguyên ở mục 3, A và B chạy **cùng slot 1**, nên tổng thời gian là **3 slot**. Không được nhầm:

- **Số hành động trong chuỗi tuần tự:** 4, vì cả bốn hoạt động đều cần thực hiện.
- **Độ dài lịch (makespan) có song song:** 3 slot, vì A và B độc lập và đủ nguồn lực để làm đồng thời.

Một bộ giải lập kế hoạch **chỉ theo phụ thuộc logic** chưa biết đến phòng, người hoặc thời lượng. Muốn kế hoạch **thực thi** được, phải bổ sung các ràng buộc tài nguyên/thời gian hoặc ghép planner với bộ lập lịch.

## 8. Cài đặt planner tìm chuỗi hành động bằng BFS

Trong bài toán đơn giản này, mỗi trạng thái là `frozenset` chứa các hoạt động đã hoàn thành; hành động `task` được phép nếu **mọi hoạt động tiền nhiệm** của nó nằm trong trạng thái và task chưa thực hiện. Sau hành động, thêm task vào tập trạng thái.

Mã dưới đây **độc lập** với đoạn lập lịch ở mục 5:

```python
from collections import deque

DEPENDENCIES = {
    "A": set(),
    "B": set(),
    "C": {"A"},
    "D": {"B", "C"},
}
ACTIONS = tuple(DEPENDENCIES)


def find_action_sequence():
    start = frozenset()
    queue = deque([(start, ())])  # (trạng thái, chuỗi hành động)
    seen = {start}

    while queue:
        completed, plan = queue.popleft()

        if len(completed) == len(ACTIONS):
            return plan

        for action in ACTIONS:
            if action in completed:
                continue
            if not DEPENDENCIES[action].issubset(completed):
                continue

            next_state = completed | {action}
            if next_state not in seen:
                seen.add(next_state)
                queue.append((next_state, plan + (action,)))

    return None


plan = find_action_sequence()
print("Chuỗi hành động:", plan)

assert plan is not None and len(plan) == 4
assert set(plan) == set(ACTIONS)

completed = set()
for action in plan:
    assert DEPENDENCIES[action].issubset(completed)
    completed.add(action)
```

**Ý nghĩa:**

- `queue` là frontier kiểu **FIFO**: BFS xét các trạng thái theo số hành động đã thực hiện.
- `seen` chặn xét trùng những tập công việc đã hoàn thành giống nhau.
- `completed` là trạng thái logic; `plan` là đường đi đưa tới trạng thái đó.
- `DEPENDENCIES[action].issubset(completed)` chính là phép kiểm tra **precondition**.
- `next_state = completed | {action}` mô hình hóa hiệu ứng “thêm fact đã hoàn thành”.
- Thuật toán trả một chuỗi hợp lệ có **số hành động ít nhất** trong mô hình mỗi hành động được tính một bước. Vì tất cả A, B, C, D đều bắt buộc, số bước tối thiểu là 4.

**Giới hạn:** BFS ở đây chưa xét năng lực nhân sự, phòng, lịch bận và khả năng thực hiện song song. Để đưa vào vận hành, phải dùng kết quả của mô hình CSP/COP hoặc thêm ràng buộc thời gian/tài nguyên vào trạng thái và hành động.

## 9. Phân biệt scheduling, assignment và planning

Các khái niệm liên quan nhưng trả lời các câu hỏi khác nhau:

| Khía cạnh | Xếp lịch (scheduling) | Phân công (assignment) | Lập kế hoạch (planning) |
| --- | --- | --- | --- |
| Câu hỏi chính | **Khi nào** thực hiện? | **Ai/cái gì** đảm nhiệm? | **Làm gì tiếp theo và với điều kiện nào?** |
| Biến/đầu ra | Slot, ngày, thời lượng, thời điểm kết thúc | Nhân sự, phòng, thiết bị | Trạng thái, hành động, precondition/effect |
| Ràng buộc thường gặp | Deadline, trước–sau, không chồng khoảng | Kỹ năng, công suất, độc quyền tài nguyên | Tiền điều kiện, điều kiện đích, chuyển trạng thái |
| Ví dụ | C phải sau A | C do Lan thực hiện ở R2 | Chỉ được huấn luyện sau khi đã thu thập dữ liệu |
| Tiêu chí thành công | Lịch hợp lệ, makespan tốt | Gán hợp lệ, tải phù hợp | Chuỗi hành động đưa từ trạng thái đầu tới đích |

Trong thực tế, một ứng dụng có thể cần **cả ba** cùng lúc. Ví dụ:

1. Bộ lập kế hoạch xác định thứ tự phụ thuộc của công việc.
2. Bộ phân công xác định người và tài nguyên có khả năng thực hiện.
3. Bộ lập lịch chọn thời điểm để các hoạt động có thể song song nhưng không xung đột.

Cũng có thể kết hợp tất cả thành một **mô hình constraint optimization duy nhất** như bộ ba `(s_i,p_i,r_i)` của bài này, không nhất thiết xây ba chương trình rời.

### Một góc nhìn nhân quả về trình tự

Ở đây “A phải trước C” là **quy định quy trình**: nếu chưa có dữ liệu thì không được bắt đầu huấn luyện. Nó khác với một **mối tương quan thống kê** giữa hai sự kiện. Bộ giải không học ra phụ thuộc này từ dữ liệu; chúng ta phải phát biểu nó từ kiến thức nghiệp vụ.

Nếu cần học thời lượng công việc từ dữ liệu quá khứ, có thể dùng học máy dự báo `d_i`, rồi dùng kết quả làm đầu vào lập lịch. Nhưng dự báo có sai số: người thiết kế cần cân nhắc khoảng đệm, giới hạn rủi ro và cập nhật khi thời lượng thực tế thay đổi.

## 10. Mở rộng tình huống tới yêu cầu thực tế hơn

### 10.1. Công việc kéo dài nhiều slot

Nếu hoạt động `i` dài `d_i` slot, bắt đầu ở `s_i`, có thể biểu diễn khoảng chiếm tài nguyên:

\[
I_i=[s_i,\ s_i+d_i).
\]

Với hai hoạt động dùng chung người hoặc phòng, hai khoảng `I_i,I_j` phải **không giao nhau**. Điều kiện tương đương:

\[
s_i+d_i\le s_j\quad\text{hoặc}\quad
s_j+d_j\le s_i.
\]

Nếu Y phải sau X, dùng:

\[
s_X+d_X\le s_Y.
\]

Chỉ so sánh `s_i\ne s_j` là không đủ khi thời lượng lớn hơn một slot.

### 10.2. Nhiều người hoặc nhiều phòng mỗi hoạt động

Một hoạt động cần hai người không thể biểu diễn hoàn chỉnh chỉ bằng biến `p_i` nhận **một người**. Có thể chuyển sang tập nhân sự được phân công `P_i` hoặc nhiều biến vai trò, rồi kiểm tra kỹ năng, số người và xung đột. Với phòng có nhiều chỗ và hoạt động dùng một lượng công suất, cần ràng buộc **cumulative capacity**, không chỉ kiểm tra “cùng phòng thì cấm”.

### 10.3. Các điều kiện có thời điểm và thời hạn

Ví dụ “B phải bắt đầu trước cuối ngày” là **deadline**; “C chỉ được bắt đầu sau khi B hoàn thành hai slot” là phụ thuộc cộng thời lượng; “D phải trong slot 3 hoặc 4” là điều kiện miền. Thông tin giờ và múi giờ phải thống nhất, đặc biệt nếu xếp lịch giữa các địa điểm khác nhau.

### 10.4. Quy trình hành động có hiệu ứng xóa hoặc tiêu thụ tài nguyên

Trong classical planning, một hành động có thể **tiêu thụ** vật tư, chiếm khóa thiết bị hoặc làm mất hiệu lực một giấy phép. Mô hình trạng thái lúc đó cần cả **hiệu ứng thêm và hiệu ứng xóa** (add/delete effects); chỉ lưu tập “việc đã xong” không đủ.

Ví dụ: sau khi `do_C` bắt đầu huấn luyện, GPU có thể chuyển từ `gpu_free` sang `gpu_busy`; khi hoàn thành mới trả về `gpu_free`. Nếu cho nhiều hoạt động cùng đòi `gpu_free` nhưng không cập nhật trạng thái, planner có thể tạo chuỗi hoặc lịch bất khả thi.

### 10.5. Tối ưu nhiều tiêu chí

Trong vận hành, ngoài makespan có thể còn:

- Chi phí làm thêm giờ.
- Số lần chuyển phòng.
- Tỷ lệ tải của mỗi người.
- Mức độ ưu tiên công việc.
- Rủi ro trễ deadline hoặc thời lượng bất định.

Cần xác nhận **ưu tiên giữa các tiêu chí**. Tối ưu theo thứ tự từ điển, dùng trọng số có kiểm soát hoặc mô hình đa mục tiêu đều có thể phù hợp, nhưng **không tự biến hard constraint thành điểm phạt có thể bị đánh đổi** khi chưa được phép.

## 11. Kiểm thử, đánh giá và phân tích lỗi

Không nên đánh giá bộ lập lịch chỉ qua việc nó “trả ra một lịch”. Cần kiểm tra **đúng tính khả thi**, **đúng mục tiêu** và **khả năng hoạt động khi dữ liệu thay đổi**.

| Kiểm tra | Dữ liệu/tình huống | Kết quả đúng |
| --- | --- | --- |
| Phụ thuộc | C ở slot trước A | Phát hiện lịch không hợp lệ |
| Nhân sự | Hai việc cùng slot đều giao Lan | Phát hiện xung đột người |
| Phòng | A và B cùng slot đều dùng R2 | Phát hiện xung đột phòng |
| Miền kỹ năng | Giao C cho Minh | Từ chối vì ngoài miền |
| Song song hợp lệ | A/R1/Lan và B/R2/Minh cùng slot | Cho phép |
| Tối ưu | Lịch 3 slot so với lịch 4 slot | Chọn 3 slot khi các hard constraint thỏa |
| Sở thích mềm | Hai lịch cùng 3 slot, D do Minh hoặc Lan | Ưu tiên Minh nếu không có ràng buộc khác |
| Nhân sự vắng | Minh không có ở slot 1 | Lịch tối ưu mới 4 slot |
| Không còn đủ slot | Chỉ 3 slot và Minh vắng slot 1 | Báo không có lịch hợp lệ |
| Chuỗi hành động | Thử D trước B hoặc C | Planner từ chối hành động vì chưa đủ tiền điều kiện |
| Tái lập lịch | A đã làm xong, thông tin B thay đổi | Giữ trạng thái A đã hoàn thành và giải phần còn lại |

### 11.1. Đối chứng với nghiệm đơn giản

Ở bộ dữ liệu nhỏ, ta có thể kiểm chứng tối ưu bằng cận dưới và duyệt hết các tổ hợp. Khi bài toán lớn hơn, so sánh với lịch thủ công hoặc một heuristic tham lam nhưng phải đảm bảo **cùng tập yêu cầu và ràng buộc**.

Nếu một phương pháp nhanh trả lịch 4 slot, còn bộ giải tìm lịch 3 slot, có thể nói phương pháp sau tốt hơn về makespan **cho dữ kiện này**. Không được suy rộng rằng một bộ giải luôn nhanh hơn hoặc tốt hơn trên mọi bộ dữ liệu.

### 11.2. Các nguyên nhân thường gây sai

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| “Lịch hợp lệ” nhưng hai việc trùng phòng | Thiếu điều kiện tài nguyên | Duyệt từng slot, từng phòng |
| Lịch không có hoạt động quan trọng | Mô hình thiếu biến hoặc điều kiện phải hoàn thành | Đối chiếu danh mục công việc |
| Kết luận vô nghiệm quá sớm | Miền bị thu hẹp sai, hard/soft lẫn nhau | In miền và từng ràng buộc gây loại |
| Có nghiệm nhưng quá lâu | Không gian tổ hợp lớn, ít cắt tỉa | Đếm nút mở rộng, thêm MRV/propagation |
| Planner trả chuỗi đúng nhưng lịch không thực thi | Không mô hình hóa thời gian/tài nguyên | Kết hợp scheduler và assignment |
| Lịch phải đổi nhưng solver giữ nguyên | Dữ liệu sẵn sàng thay đổi không được cập nhật | Tải lại tình trạng người/phòng |
| Lịch thay đổi cả việc đã hoàn thành | Không khóa quyết định quá khứ | Cố định các biến đã thực hiện khi replan |
| Lịch đẹp theo điểm phạt nhưng vi phạm hard constraint | Cho phép đánh đổi sai thứ tự ưu tiên | Tách tập khả thi khỏi hàm mục tiêu |

### 11.3. Khi nào cần hệ thống chuyên dụng?

Mã Python thực hành hữu ích để kiểm chứng ngữ nghĩa và học kỹ thuật quay lui. Với hàng nghìn công việc, nhiều loại kỹ năng, tài nguyên dùng chung, ca làm, thời lượng và deadline, cách duyệt thủ công không còn phù hợp. Có thể cân nhắc:

- Bộ giải **constraint programming (CP)** có biến interval, no-overlap, cumulative.
- Mô hình **integer linear programming (ILP/MILP)** nếu các quan hệ có thể tuyến tính hóa hiệu quả.
- Bộ giải **SAT/SMT** cho các ràng buộc logic và số học phù hợp.
- Planner có **temporal/resource planning** cho chuỗi hành động với thời gian và tài nguyên.

Chọn công cụ sau khi xác định **đúng bộ biến, miền, ràng buộc và tiêu chí tối ưu**; chuyển công cụ không tự sửa một mô hình sai.

## 12. Bài tập tự thực hành

### Bài 1 — Kiểm tra một phương án phân công

Xét dữ liệu A–D ở mục 1 và lịch:

| Hoạt động | Slot | Nhân sự | Phòng |
| --- | ---: | --- | --- |
| A | 1 | Lan | R2 |
| B | 1 | Minh | R2 |
| C | 2 | Lan | R2 |
| D | 3 | Minh | R1 |

**Yêu cầu:** Lịch sai ở đâu? Hãy sửa **duy nhất một giá trị** để tạo lịch hợp lệ có makespan 3 và điểm phạt mềm 0.

### Bài 2 — Cận dưới và tối ưu

Không sử dụng mã, hãy giải thích vì sao lịch dự án không thể ngắn hơn ba slot. Tìm một lịch đạt cận dưới.

### Bài 3 — Tái lập lịch

Giả sử Minh vắng ở slot 1. Hãy chỉ ra tại sao không còn lịch ba slot và tìm một lịch hợp lệ có makespan 4. Nếu chỉ cho phép dùng ba slot, hệ thống nên báo gì?

### Bài 4 — Chuỗi hành động

Với tiền điều kiện:

- A và B không có điều kiện trước.
- C chỉ được làm khi A hoàn thành.
- D chỉ được làm khi B và C hoàn thành.

Hãy cho hai chuỗi hành động hợp lệ khác nhau và một chuỗi **không hợp lệ**, giải thích tại bước vi phạm. Vì sao chuỗi tuần tự có bốn hành động nhưng lịch có thể chỉ cần ba slot?

### Bài 5 — Mở rộng ràng buộc

Giả sử C cần **hai slot liên tiếp** thay vì một. Hãy viết lại điều kiện trước–sau cho A→C và C→D bằng thời điểm bắt đầu `s_i` và thời lượng `d_i`. Giải thích vì sao chỉ kiểm tra `s_i\ne s_j` khi hai hoạt động dùng chung phòng là thiếu.

<details>
<summary>Gợi ý và đáp án tự đối chiếu</summary>

**Bài 1:** A và B cùng ở slot 1, cùng phòng R2, vi phạm ràng buộc độc quyền phòng. Đổi **phòng A từ R2 sang R1**. Lịch mới: A(1,Lan,R1), B(1,Minh,R2), C(2,Lan,R2), D(3,Minh,R1), có `(M,P)=(3,0)`.

**Bài 2:** A→C→D có ba hoạt động phụ thuộc tuần tự, mỗi hoạt động một slot; cần ít nhất 3 slot. Lịch ở mục 3 đạt 3, nên tối ưu.

**Bài 3:** Với lịch 3 slot bắt buộc A1,C2,D3. B phải ở slot 1 hoặc 2, nhưng Minh vắng slot 1 và R2 bị C sử dụng slot 2, nên bất khả thi. Một lịch hợp lệ: A1/Lan/R1, B2/Minh/R2, C3/Lan/R2, D4/Minh/R1. Chỉ có ba slot thì phải báo **vô nghiệm theo dữ kiện hiện tại** và đưa ra lựa chọn điều chỉnh được nghiệp vụ chấp thuận.

**Bài 4:** Hai chuỗi hợp lệ: `A,B,C,D` và `B,A,C,D`. Chuỗi `A,D,B,C` **sai** ở bước D vì B và C chưa hoàn thành. Chuỗi tuần tự đếm bốn hành động; lịch cho phép A và B **song song** trên hai người/hai phòng nên makespan chỉ 3 slot.

**Bài 5:** Với A một slot, C hai slot và D một slot, điều kiện A trước C là `s_A+d_A\le s_C`; C trước D là `s_C+d_C\le s_D`. Hai hoạt động có slot bắt đầu khác nhau vẫn có thể chồng lấp trong khoảng dài; cần kiểm tra **không giao các khoảng thời gian**, thay vì chỉ so sánh thời điểm bắt đầu khác nhau.

</details>

## 13. Bảng kiểm trước khi triển khai bài toán lịch/kế hoạch thật

- [ ] Đã liệt kê đầy đủ công việc, thời lượng, thời điểm và điều kiện bắt đầu/kết thúc.
- [ ] Mỗi quyết định cần đưa ra đều có biến và miền giá trị tương ứng.
- [ ] Đã xác nhận kỹ năng người, phòng/thiết bị được phép và tình trạng sẵn sàng.
- [ ] Đã phân biệt điều kiện phụ thuộc với xung đột tài nguyên.
- [ ] Cho phép các hoạt động độc lập **song song** khi người/phòng đủ.
- [ ] Tất cả ràng buộc cứng đã được kiểm tra, không bị đánh đổi bằng điểm mềm.
- [ ] Đã xác định tiêu chí tối ưu (makespan, chi phí, sở thích) và thứ tự ưu tiên.
- [ ] Có thể kiểm tra lịch bằng tay trên ví dụ nhỏ, có chứng minh/cận dưới nếu cần.
- [ ] Có cơ chế báo vô nghiệm và giải thích các điều kiện gây xung đột.
- [ ] Khi dữ kiện thay đổi, có cách lập lịch lại và khóa những quyết định đã thực hiện.
- [ ] Planner hành động có preconditions/effects đúng; scheduler xử lý cả thời gian và tài nguyên.
- [ ] Đã so sánh với baseline, kiểm tra trường hợp biên và đo chi phí tìm kiếm trước khi mở rộng quy mô.

**Ghi nhớ:** Xếp lịch trả lời **khi nào**, phân công trả lời **ai và tài nguyên nào**, còn lập chuỗi hành động trả lời **điều kiện nào cho phép bước kế tiếp**. Một phương án thực sự hữu ích phải đồng thời thỏa các ràng buộc về thời gian, người, phòng và phụ thuộc; sau đó mới tối ưu theo mục tiêu đã được người phụ trách xác nhận.

