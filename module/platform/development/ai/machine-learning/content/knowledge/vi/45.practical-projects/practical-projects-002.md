# Giải bài toán xếp lịch bằng ràng buộc và phân tích giới hạn tính toán

## Mục tiêu dự án

Xếp lịch xuất hiện trong phân công nhân sự, phòng học, thiết bị, dây chuyền và ca trực. Một lịch có thể trông hợp lý nhưng vẫn không sử dụng được nếu vi phạm điều kiện bắt buộc: một người bị xếp hai nơi cùng lúc, ca thiếu người có chuyên môn hoặc nhân viên được phân vào thời điểm họ không thể làm việc.

Trong dự án này, ta chuyển yêu cầu xếp ca thành bài toán thỏa mãn ràng buộc (Constraint Satisfaction Problem — CSP) và tối ưu tổ hợp. Ta xây dựng biến quyết định, miền giá trị, ràng buộc cứng, ràng buộc mềm và hàm mục tiêu; giải một tình huống nhỏ bằng CP-SAT; sau đó phân tích vì sao bài toán lớn có thể vượt giới hạn thời gian hoặc bộ nhớ.

Sau dự án, bạn có thể:

1. Chuyển mô tả nghiệp vụ thành biến, miền giá trị và ràng buộc có thể kiểm tra.
2. Phân biệt ràng buộc cứng với sở thích hoặc mục tiêu mềm.
3. Biểu diễn bài toán phân công bằng biến nhị phân.
4. Tạo một lịch khả thi và xác minh độc lập lịch đó.
5. Hiểu backtracking, constraint propagation, MRV, forward checking và branch-and-bound.
6. Biết khi nào dùng CP-SAT, MILP hoặc heuristic.
7. Đọc trạng thái solver và hiểu giới hạn của kết quả khi hết thời gian.
8. Chẩn đoán lịch không khả thi và xác định ràng buộc gây xung đột.
9. Ước lượng cách số biến và không gian tìm kiếm tăng theo quy mô.
10. Thiết kế quy trình xếp lịch có thể kiểm toán, cập nhật và vận hành an toàn.

Dự án nằm trong chương **Dự án thực hành** của module **AI_MACHINE_LEARNING**. Xếp lịch là ví dụ về tìm kiếm và tối ưu hóa có ràng buộc. Nếu cần dự báo nhu cầu nhân sự, mô hình học máy có thể dự báo số lượng cần thiết; bộ giải tối ưu sau đó dùng dự báo cùng các quy định và điều kiện thực tế để tạo lịch. Dự báo và phân công là hai nhiệm vụ khác nhau.

## 1. Phát biểu bài toán thực tế

Một đơn vị cần lập lịch nhân sự cho ba ngày, mỗi ngày có hai ca:

- Ca sáng (M).
- Ca chiều (E).

Có bốn nhân viên A, B, C và D. Mỗi ca cần đúng một nhân viên. A và B là nhân viên cấp cao; mọi ca chiều phải có một nhân viên cấp cao. Nhân viên chỉ được làm tối đa một ca mỗi ngày và mỗi người phải được phân ít nhất một ca trong cả giai đoạn.

Ngoài điều kiện bắt buộc, đơn vị có lịch mong muốn để giảm thay đổi so với sở thích đã đăng ký.

### 1.1. Dữ liệu nhân viên và khả năng làm việc

| Nhân viên | Cấp cao? | Ca có thể làm |
| --- | --- | --- |
| A | Có | Mon-M, Mon-E, Tue-M, Wed-M, Wed-E |
| B | Có | Mon-M, Mon-E, Tue-M, Tue-E, Wed-M, Wed-E |
| C | Không | Mon-M, Tue-M, Tue-E, Wed-M, Wed-E |
| D | Không | Mon-M, Mon-E, Tue-M, Tue-E, Wed-M |

Các ca không xuất hiện trong cột “Ca có thể làm” là thời điểm nhân viên không sẵn sàng. Ví dụ A không thể làm Tue-E; D không thể làm Wed-E.

### 1.2. Lịch mong muốn

| Ngày | Ca | Nhân viên ưu tiên |
| --- | --- | --- |
| Mon | M | C |
| Mon | E | A |
| Tue | M | D |
| Tue | E | B |
| Wed | M | C |
| Wed | E | A |

Đây là sở thích, không phải điều kiện bắt buộc. Nếu một lịch tốt hơn phải thay đổi một vài lựa chọn, solver vẫn được phép làm vậy và chịu một mức phạt trong hàm mục tiêu.

### 1.3. Yêu cầu đầu ra

Hệ thống cần trả về:

- Một nhân viên cho mỗi ca.
- Không vi phạm tính sẵn sàng.
- Không xếp một nhân viên vào hai ca cùng ngày.
- Có nhân viên cấp cao ở mọi ca chiều.
- Số ca của mỗi người nằm trong giới hạn.
- Ưu tiên lịch mong muốn và cân bằng số ca nếu có thể.

Một lịch chỉ được coi là khả thi khi thỏa tất cả ràng buộc cứng. Điểm mục tiêu thấp không thể bù cho một vi phạm bắt buộc.

## 2. Mô hình hóa thành Constraint Satisfaction Problem

Một CSP thường gồm ba thành phần:

1. Variables: những quyết định cần chọn.
2. Domains: các giá trị hợp lệ mà mỗi biến có thể nhận.
3. Constraints: điều kiện mà các lựa chọn phải thỏa mãn.

Với bài toán xếp lịch, biến biểu diễn “ai làm ca nào”.

### 2.1. Biến quyết định

Đặt:

\[
x_{e,d,s}\in\{0,1\},
\]

trong đó:

- e là nhân viên.
- d là ngày.
- s là ca.
- \(x_{e,d,s}=1\) nếu nhân viên e được phân vào ca s ngày d.
- \(x_{e,d,s}=0\) nếu không được phân.

Ví dụ, \(x_{A,Mon,E}=1\) nghĩa là A làm ca chiều ngày Mon.

Đây là biến nhị phân, phù hợp với bài toán chọn hoặc không chọn một phương án.

### 2.2. Miền giá trị

Về mặt toán học, mỗi biến có miền \(\{0,1\}\). Tuy nhiên, nếu một nhân viên không sẵn sàng ở một ca, ta không cần tạo biến cho lựa chọn đó, hoặc có thể cố định biến bằng 0.

Giảm miền lựa chọn ngay từ đầu giúp solver không phải khám phá những phương án chắc chắn vô hiệu. Với bài toán lớn, tiền xử lý domain có thể quan trọng ngang với việc chọn thuật toán tìm kiếm.

### 2.3. Ràng buộc cứng

Ràng buộc cứng là điều kiện bắt buộc. Lịch vi phạm dù chỉ một điều kiện cứng đều không được chấp nhận.

**Mỗi ca phải có đúng một nhân viên:**

\[
\forall d,s:\quad \sum_e x_{e,d,s}=1.
\]

**Chỉ phân công khi nhân viên sẵn sàng:**

\[
x_{e,d,s}=0
\quad \text{nếu e không sẵn sàng ở (d,s).}
\]

**Mỗi nhân viên tối đa một ca mỗi ngày:**

\[
\forall e,d:\quad \sum_s x_{e,d,s}\leq 1.
\]

**Mỗi nhân viên làm ít nhất một ca trong giai đoạn:**

\[
1\leq \sum_{d,s}x_{e,d,s}\leq 3.
\]

Giới hạn trên là ba vì lịch có ba ngày và mỗi người chỉ được làm tối đa một ca mỗi ngày.

**Mọi ca chiều phải có một nhân viên cấp cao:**

Gọi H là tập nhân viên cấp cao, trong ví dụ \(H=\{A,B\}\):

\[
\forall d:\quad \sum_{e\in H}x_{e,d,E}=1.
\]

Vì mỗi ca đã có đúng một người, ràng buộc cuối đảm bảo người được phân ca chiều là nhân viên cấp cao.

### 2.4. Ràng buộc mềm

Ràng buộc mềm biểu diễn điều mong muốn nhưng có thể đánh đổi:

- Ưu tiên lịch đăng ký.
- Cân bằng số ca giữa nhân viên.
- Hạn chế số ca chiều liên tiếp.
- Giảm số lần đổi lịch đã công bố.
- Ưu tiên nhân viên có kỹ năng phù hợp hơn mức tối thiểu.

Không nên biến mọi mong muốn thành hard constraint. Nếu tất cả sở thích đều bắt buộc, một thay đổi nhỏ có thể khiến toàn bộ bài toán không còn lời giải.

## 3. Hàm mục tiêu và cách đánh đổi

Khi có nhiều lịch cùng thỏa điều kiện cứng, cần chọn lịch tốt hơn theo mục tiêu.

### 3.1. Phạt lựa chọn không nằm trong lịch mong muốn

Gọi P là tập các lựa chọn ưu tiên. Ta có thể tối thiểu hóa:

\[
C_{\text{preference}}
=\sum_{(e,d,s)\notin P}x_{e,d,s}.
\]

Mỗi lần chọn một nhân viên khác với lựa chọn ưu tiên cho một ca sẽ cộng một đơn vị phạt.

### 3.2. Cân bằng số ca

Gọi \(L_e\) là tổng số ca của nhân viên e. Đặt:

\[
L_{\max}=\max_e L_e,\qquad
L_{\min}=\min_e L_e.
\]

Độ chênh tải công việc:

\[
C_{\text{balance}}=L_{\max}-L_{\min}.
\]

Trong ví dụ có sáu ca và bốn nhân viên, mỗi người ít nhất một ca. Không thể chia đều tuyệt đối vì 6 không chia hết cho 4; mức chênh lệch nhỏ nhất có thể là 1.

### 3.3. Kết hợp mục tiêu

Một cách kết hợp đơn giản:

\[
\boxed{
\min\quad
100(L_{\max}-L_{\min})+
C_{\text{preference}}.
}
\]

Hệ số 100 làm cho cân bằng tải được ưu tiên hơn số lựa chọn không đúng sở thích trong ví dụ này. Vì chỉ có sáu ca, tổng phạt sở thích tối đa là sáu; do đó một đơn vị chênh lệch tải luôn có trọng số lớn hơn mọi thay đổi có thể có của phạt sở thích.

Trong bài toán thực tế, cần tính cận trên của từng thành phần trước khi chọn trọng số. Nếu không, một mục tiêu phụ có thể vô tình lấn át mục tiêu chính.

### 3.4. Tối ưu từ điển (lexicographic optimization)

Khi các ưu tiên không nên quy đổi thành một trọng số tùy ý, có thể tối ưu theo thứ tự:

1. Tối thiểu hóa vi phạm mục tiêu quan trọng nhất.
2. Giữ giá trị tối ưu đó cố định.
3. Tối thiểu hóa mục tiêu thứ hai.
4. Tiếp tục với mục tiêu tiếp theo.

Ví dụ: trước hết giảm tổng giờ làm thêm; sau đó cân bằng số ca; cuối cùng tối thiểu hóa số lựa chọn không đúng sở thích.

Phương pháp này làm rõ thứ tự ưu tiên và tránh phải đoán hệ số lớn đến mức nào là đủ.

## 4. Một lịch khả thi cho dữ liệu mẫu

Lịch sau thỏa tất cả điều kiện:

| Ngày | Ca sáng | Ca chiều |
| --- | --- | --- |
| Mon | C | A |
| Tue | D | B |
| Wed | C | A |

Kiểm tra theo nhân viên:

| Nhân viên | Các ca được phân | Tổng ca | Hợp lệ? |
| --- | --- | ---: | --- |
| A | Mon-E, Wed-E | 2 | Có |
| B | Tue-E | 1 | Có |
| C | Mon-M, Wed-M | 2 | Có |
| D | Tue-M | 1 | Có |

Kiểm tra:

- Cả sáu ca đều có đúng một nhân viên.
- Mỗi nhân viên chỉ làm tối đa một ca mỗi ngày.
- Mỗi người làm từ một đến ba ca; trong ví dụ này số ca thực tế là 1 hoặc 2.
- Tất cả ca chiều do A hoặc B đảm nhận.
- Mọi lựa chọn đều nằm trong danh sách sẵn sàng.
- Lịch trùng với sáu lựa chọn ưu tiên.

Vì vậy, đây là một nghiệm khả thi có phạt sở thích bằng 0 và chênh lệch tải bằng 1. Với hàm mục tiêu ở phần trước, giá trị mục tiêu là \(100\times1+0=100\).

Lịch này cũng cho thấy tại sao phải xác minh nghiệm sau khi solver chạy. Một dòng output đẹp mắt không đủ chứng minh mọi ràng buộc đều được đáp ứng.

## 5. Tìm kiếm bằng backtracking

Với bài toán nhỏ, có thể giải bằng backtracking:

1. Chọn một ca chưa được phân.
2. Thử một nhân viên có thể làm ca đó.
3. Kiểm tra các ràng buộc liên quan.
4. Nếu vi phạm, quay lui.
5. Nếu hợp lệ, tiếp tục chọn ca tiếp theo.
6. Khi tất cả ca được phân, kiểm tra và lưu nghiệm.

### 5.1. Cây tìm kiếm

Mỗi nút biểu diễn một phần lịch đã chọn. Mỗi nhánh là một lựa chọn nhân viên cho ca kế tiếp.

```text
                 Lịch rỗng
                /    |    \
             C-M    D-M    A-M
              |
          Phân ca tiếp
           /       \
         A-E       C-E
          |          |
       Kiểm tra    Vi phạm
          |
        ...
```

Nếu một nhánh vi phạm hard constraint, có thể cắt bỏ toàn bộ các lịch con của nhánh đó. Đây là pruning.

### 5.2. Vì sao brute force nhanh chóng quá lớn?

Giả sử có n quyết định nhị phân. Số cấu hình tối đa là:

\[
2^n.
\]

Nếu mỗi ca có thể chọn một trong m nhân viên và có k ca, số tổ hợp thô là:

\[
m^k.
\]

Ví dụ 20 ca, mỗi ca có 10 nhân viên tiềm năng:

\[
10^{20}
\]

phương án trước khi áp dụng ràng buộc. Không thể duyệt hết trong thực tế.

Backtracking tránh được nhiều nhánh vô hiệu, nhưng worst-case vẫn tăng theo hàm mũ.

## 6. Làm tìm kiếm hiệu quả hơn

### 6.1. Constraint propagation

Constraint propagation cập nhật miền của các biến sau mỗi lựa chọn. Nếu một nhân viên được xếp vào ca, hệ thống có thể loại họ khỏi các ca khác cùng ngày do quy tắc một ca/ngày.

Nếu một ca chỉ còn đúng một nhân viên có thể làm, nhân viên đó phải được chọn. Nếu một ca không còn nhân viên nào, nhánh hiện tại thất bại ngay.

Propagation phát hiện mâu thuẫn sớm, trước khi duyệt sâu hơn.

### 6.2. Minimum Remaining Values (MRV)

MRV chọn biến có ít giá trị hợp lệ nhất trước.

Trong xếp lịch, chọn ca khó nhất trước:

- Ca chỉ có một nhân viên đủ điều kiện.
- Ca cần kỹ năng hiếm.
- Ca cuối tuần có ít người sẵn sàng.

Nếu ca khó không thể phân, ta phát hiện sớm thay vì đến cuối mới quay lui.

### 6.3. Least Constraining Value (LCV)

LCV ưu tiên giá trị gây ít hạn chế nhất cho các biến còn lại.

Ví dụ, nếu A và B đều có thể làm ca sáng nhưng A là người duy nhất có thể làm một ca chiều sau đó, nên ưu tiên nhân viên khác cho ca sáng nếu các điều kiện còn lại cho phép.

LCV giữ lại nhiều lựa chọn cho phần lịch chưa giải.

### 6.4. Forward checking

Sau mỗi quyết định, forward checking kiểm tra miền của các biến chưa gán. Nếu một ca khác không còn ứng viên hợp lệ, quay lui ngay.

Forward checking thường rẻ hơn việc chờ đến khi kiểm tra toàn bộ lịch, nhưng có thể chưa phát hiện tất cả các mâu thuẫn nhiều ràng buộc cùng lúc.

### 6.5. Symmetry breaking

Nếu hai nhân viên có cùng kỹ năng, lịch sẵn sàng và chi phí, hoán đổi tên họ có thể tạo ra nhiều nghiệm tương đương. Solver có thể lãng phí thời gian khám phá các hoán vị đó.

Symmetry breaking thêm quy tắc thứ tự hoặc ràng buộc chuẩn hóa để loại nghiệm tương đương. Chỉ được dùng khi các đối tượng thực sự tương đương theo mọi yếu tố liên quan.

## 7. Branch-and-bound cho bài toán tối ưu

Backtracking có thể chỉ cần tìm một lịch khả thi. Nếu muốn lịch tốt nhất, cần tối ưu hàm mục tiêu.

Branch-and-bound duy trì:

- Incumbent: nghiệm tốt nhất đã tìm được.
- Bound: cận tốt nhất có thể đạt được trong một nhánh.

Nếu cận của nhánh không thể tốt hơn incumbent, nhánh đó bị cắt.

Với bài toán tối thiểu hóa:

- Nghiệm khả thi cho biết một upper bound.
- Relaxation hoặc cận dưới cho biết lower bound.
- Khi hai cận bằng nhau, đã chứng minh tối ưu.

Nếu hết thời gian trước khi hai cận gặp nhau, solver có thể trả một nghiệm khả thi cùng một khoảng cách tối ưu chưa được khép lại.

### 7.1. Objective gap

Với bài toán tối thiểu hóa, một cách biểu diễn relative gap:

\[
gap=\frac{incumbent-bestBound}
{\max(1,|incumbent|)}.
\]

Gap nhỏ cho thấy nghiệm hiện tại gần cận tốt nhất đã chứng minh, nhưng không tự nói nghiệm đó đủ tốt về nghiệp vụ. Cần xem cả giá trị mục tiêu và ý nghĩa của từng thành phần.

## 8. Dùng CP-SAT để giải bài toán mẫu

CP-SAT (Constraint Programming with SAT-based search) phù hợp với nhiều bài toán rời rạc có biến nguyên và ràng buộc logic. Nó kết hợp propagation, SAT reasoning, tìm kiếm và tối ưu hóa.

Đoạn code dưới đây dùng thư viện OR-Tools. Cài đặt trong môi trường học tập bằng:

```bash
python -m pip install ortools
```

### 8.1. Khai báo dữ liệu và biến

```python
from ortools.sat.python import cp_model

days = ["Mon", "Tue", "Wed"]
shifts = ["M", "E"]
employees = ["A", "B", "C", "D"]
senior_staff = {"A", "B"}

availability = {
    "A": {
        ("Mon", "M"), ("Mon", "E"),
        ("Tue", "M"),
        ("Wed", "M"), ("Wed", "E"),
    },
    "B": {
        ("Mon", "M"), ("Mon", "E"),
        ("Tue", "M"), ("Tue", "E"),
        ("Wed", "M"), ("Wed", "E"),
    },
    "C": {
        ("Mon", "M"),
        ("Tue", "M"), ("Tue", "E"),
        ("Wed", "M"), ("Wed", "E"),
    },
    "D": {
        ("Mon", "M"), ("Mon", "E"),
        ("Tue", "M"), ("Tue", "E"),
        ("Wed", "M"),
    },
}

preferred_assignments = {
    ("C", "Mon", "M"),
    ("A", "Mon", "E"),
    ("D", "Tue", "M"),
    ("B", "Tue", "E"),
    ("C", "Wed", "M"),
    ("A", "Wed", "E"),
}

# Kiểm tra dữ liệu đầu vào trước khi tạo mô hình.
for day in days:
    for shift in shifts:
        candidates = [
            employee
            for employee in employees
            if (day, shift) in availability[employee]
        ]
        if not candidates:
            raise ValueError(f"No candidate for {day}-{shift}")
        if shift == "E" and not any(
            employee in senior_staff for employee in candidates
        ):
            raise ValueError(f"No senior candidate for {day}-{shift}")

model = cp_model.CpModel()

# Chỉ tạo biến cho lựa chọn mà nhân viên sẵn sàng.
x = {}
for employee in employees:
    for day, shift in availability[employee]:
        x[(employee, day, shift)] = model.NewBoolVar(
            f"x_{employee}_{day}_{shift}"
        )
```

### 8.2. Thêm ràng buộc cứng

```python
# Mỗi ca có đúng một người.
for day in days:
    for shift in shifts:
        model.Add(
            sum(
                x[(employee, day, shift)]
                for employee in employees
                if (employee, day, shift) in x
            ) == 1
        )

# Mỗi nhân viên tối đa một ca trong một ngày.
for employee in employees:
    for day in days:
        model.Add(
            sum(
                x[(employee, day, shift)]
                for shift in shifts
                if (employee, day, shift) in x
            ) <= 1
        )

# Mỗi nhân viên làm ít nhất 1 và nhiều nhất 3 ca.
load_vars = {}
for employee in employees:
    load = model.NewIntVar(1, 3, f"load_{employee}")
    model.Add(
        load == sum(
            x[(employee, day, shift)]
            for day in days
            for shift in shifts
            if (employee, day, shift) in x
        )
    )
    load_vars[employee] = load

# Mọi ca chiều có đúng một nhân viên cấp cao.
for day in days:
    senior_candidates = [
        x[(employee, day, "E")]
        for employee in senior_staff
        if (employee, day, "E") in x
    ]
    model.Add(sum(senior_candidates) == 1)
```

### 8.3. Thêm hàm mục tiêu

```python
max_load = model.NewIntVar(1, 3, "max_load")
min_load = model.NewIntVar(1, 3, "min_load")

model.AddMaxEquality(max_load, list(load_vars.values()))
model.AddMinEquality(min_load, list(load_vars.values()))

preference_penalties = [
    variable
    for assignment, variable in x.items()
    if assignment not in preferred_assignments
]

balance_weight = 100
model.Minimize(
    balance_weight * (max_load - min_load)
    + sum(preference_penalties)
)
```

### 8.4. Chạy solver và xác minh nghiệm

```python
solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = 10.0
solver.parameters.num_search_workers = 8

status = solver.Solve(model)

if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
    assignments = []
    for (employee, day, shift), variable in x.items():
        if solver.Value(variable):
            assignments.append((day, shift, employee))

    assignments.sort(
        key=lambda item: (
            days.index(item[0]),
            shifts.index(item[1]),
        )
    )

    # Kiểm tra nghiệm độc lập với các ràng buộc trong model.
    assert len(assignments) == len(days) * len(shifts)

    for day in days:
        for shift in shifts:
            selected = [
                employee
                for d, s, employee in assignments
                if d == day and s == shift
            ]
            assert len(selected) == 1
            if shift == "E":
                assert selected[0] in senior_staff

    for employee in employees:
        employee_assignments = [
            (day, shift)
            for day, shift, assigned_employee in assignments
            if assigned_employee == employee
        ]
        assert 1 <= len(employee_assignments) <= 3
        for day in days:
            assert sum(
                assigned_day == day
                for assigned_day, _ in employee_assignments
            ) <= 1

    for day, shift, employee in assignments:
        assert (day, shift) in availability[employee]

    print("Assignments:")
    for day, shift, employee in assignments:
        print(day, shift, employee)

    print("Objective:", solver.ObjectiveValue())
    print("Best bound:", solver.BestObjectiveBound())
    print("Wall time:", solver.WallTime())
    print("Status:", "OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE")
else:
    print("No feasible solution was returned. Solver status:", status)
```

Đây là các đoạn code của cùng một notebook, chạy theo thứ tự 8.1 đến 8.4. Bộ giải có thể trả về một nghiệm tương đương khác nếu dữ liệu hoặc thứ tự tìm kiếm thay đổi; cần kiểm tra các ràng buộc thay vì phụ thuộc vào thứ tự in kết quả.

Với dữ liệu mẫu, một nghiệm có thể là:

| Ngày | Ca sáng | Ca chiều |
| --- | --- | --- |
| Mon | C | A |
| Tue | D | B |
| Wed | C | A |

## 9. Hiểu trạng thái của solver

| Trạng thái | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| OPTIMAL | Tìm được nghiệm và chứng minh tối ưu | Có thể công bố nghiệm theo hàm mục tiêu đã mã hóa |
| FEASIBLE | Có nghiệm hợp lệ nhưng chưa chứng minh tối ưu | Có thể dùng nếu nghiệp vụ chấp nhận và hard constraints đã được kiểm tra |
| INFEASIBLE | Chứng minh không tồn tại nghiệm thỏa mô hình | Cần rà dữ liệu và tập ràng buộc |
| UNKNOWN | Chưa tìm được kết luận trong giới hạn chạy | Không được hiểu là infeasible |
| MODEL_INVALID | Mô hình khai báo không hợp lệ | Sửa cách tạo biến, miền hoặc ràng buộc |

### 9.1. Time limit

Đặt time limit giúp giới hạn tài nguyên:

```python
solver.parameters.max_time_in_seconds = 10.0
```

Nếu thời gian hết:

- Có thể đã có nghiệm khả thi (FEASIBLE).
- Có thể chưa tìm được nghiệm (UNKNOWN).
- Có thể chưa chứng minh được tối ưu.

Không nên báo “không có lịch” chỉ vì solver hết thời gian. Cần phân biệt “chưa tìm thấy” với “đã chứng minh không tồn tại”.

### 9.2. Objective value và best bound

Khi có nghiệm, ObjectiveValue() là giá trị mục tiêu của nghiệm hiện tại. BestObjectiveBound() là cận tốt nhất solver đã chứng minh.

Với minimization, nghiệm hiện tại không tốt hơn cận dưới. Khoảng cách giữa hai giá trị phản ánh mức độ chưa chắc chắn về tối ưu.

Nếu nghiệp vụ chỉ cần một lịch khả thi nhanh, có thể chấp nhận FEASIBLE. Nếu chi phí của lịch chưa tối ưu lớn, cần thêm thời gian hoặc cải thiện mô hình.

### 9.3. Anytime behavior

Một solver tối ưu thường có thể tìm được nghiệm khả thi trước khi chứng minh tối ưu. Khi đó, nghiệm tốt nhất có thể được cải thiện dần trong thời gian chạy.

Đây là tính chất hữu ích khi hệ thống có deadline: trả lịch tốt nhất đã xác minh trước thời hạn, kèm trạng thái tối ưu và gap nếu có.

## 10. Phân tích giới hạn tính toán

### 10.1. Số biến tăng theo quy mô

Với E nhân viên, D ngày và S ca mỗi ngày, số biến nhị phân tối đa:

\[
N_{\text{vars}}\leq E\times D\times S.
\]

Nếu mỗi nhân viên chỉ sẵn sàng ở một phần ca, số biến thực tế thấp hơn. Vì vậy, lọc domain theo availability làm giảm kích thước mô hình.

Ví dụ:

| Nhân viên | Ngày | Ca/ngày | Biến tối đa |
| ---: | ---: | ---: | ---: |
| 4 | 3 | 2 | 24 |
| 20 | 14 | 3 | 840 |
| 100 | 30 | 3 | 9.000 |
| 500 | 90 | 3 | 135.000 |

Đây mới là số biến. Số lượng ràng buộc, cấu trúc xung đột, số phương án hợp lệ và độ khó chứng minh tối ưu cũng ảnh hưởng lớn.

### 10.2. Không gian tìm kiếm

Nếu mỗi ca có trung bình k ứng viên và có T ca, số lịch thô có thể lên tới:

\[
k^T.
\]

Với k=8 và T=30:

\[
8^{30}\approx 1,24\times10^{27}.
\]

Đây là cận thô trước khi áp dụng ràng buộc. Nó giải thích vì sao duyệt tất cả tổ hợp không khả thi, nhưng không có nghĩa solver sẽ phải duyệt từng tổ hợp đó.

Constraint propagation, branching heuristic, learning và bound có thể cắt phần lớn cây tìm kiếm.

### 10.3. Bài toán NP-hard

Nhiều biến thể của scheduling, assignment và timetabling là NP-hard. Điều này có nghĩa không kỳ vọng có thuật toán đa thức giải tối ưu mọi trường hợp tổng quát nếu P khác NP.

Một instance nhỏ có thể giải rất nhanh; instance khác cùng số biến nhưng nhiều xung đột và mục tiêu phức tạp có thể khó hơn đáng kể.

Không thể dự đoán thời gian chạy chỉ bằng số biến. Cần benchmark trên dữ liệu đại diện và trường hợp xấu.

### 10.4. Bottleneck thường gặp

- Nhiều lựa chọn tương đương tạo symmetry.
- Ràng buộc chéo giữa nhiều ngày hoặc nhiều nhóm.
- Nhiều mục tiêu mềm với trọng số không hợp lý.
- Miền giá trị quá rộng.
- Dữ liệu availability hoặc kỹ năng chưa được tiền xử lý.
- Nhiều yêu cầu hiếm khiến solver phải thử nhiều nhánh.
- Tìm nghiệm khả thi dễ nhưng chứng minh tối ưu khó.

## 11. Làm gì khi bài toán quá lớn?

### 11.1. Giảm domain trước khi giải

Loại bỏ lựa chọn không thể xảy ra:

- Nhân viên không sẵn sàng.
- Thiếu chứng chỉ hoặc kỹ năng bắt buộc.
- Ca đã bị khóa bởi quy định.
- Thiết bị không tương thích.

Không đưa các lựa chọn chắc chắn vô hiệu vào mô hình rồi chờ solver tự loại bỏ.

### 11.2. Chia bài toán thành vùng nhỏ

Có thể phân rã theo cơ sở, nhóm kỹ năng, tuần hoặc nhóm ca ít tương tác. Nhưng chỉ được phân rã khi các phần gần như độc lập hoặc có cơ chế trao đổi thông tin.

Nếu hai vùng cùng dùng một nhân viên, giải riêng có thể tạo lịch xung đột khi ghép lại.

### 11.3. Rolling horizon

Thay vì tối ưu cả năm, có thể lập lịch 2-4 tuần, khóa lịch đã xác nhận và cập nhật phần tương lai khi có dữ liệu mới.

Rolling horizon giảm kích thước instance và phản ánh thông tin mới. Tuy nhiên, nếu khóa quá nhiều quyết định sớm, hệ thống có thể mất khả năng tìm lịch tốt hơn về sau.

Nên có vùng overlap hoặc buffer để tránh quyết định ở cuối horizon làm khó giai đoạn kế tiếp.

### 11.4. Warm start

Nếu đã có lịch hiện tại, dùng nó làm nghiệm ban đầu hoặc hint cho solver. Điều này có thể giúp tìm nghiệm mới nhanh hơn khi chỉ một phần nhỏ dữ liệu thay đổi.

Lịch cũ phải được kiểm tra lại với ràng buộc mới; không giả định nó vẫn khả thi.

### 11.5. Heuristic và local search

Khi không thể chứng minh tối ưu trong thời gian cho phép:

- Greedy: chọn ca khó nhất trước và người phù hợp nhất.
- Local search: hoán đổi nhân viên hoặc ca để cải thiện điểm.
- Simulated annealing: chấp nhận một số bước xấu tạm thời để thoát cực tiểu cục bộ.
- Large neighborhood search: cố định phần lớn lịch và tối ưu lại một vùng.

Heuristic có thể nhanh nhưng không đảm bảo tìm được nghiệm khả thi hoặc tối ưu. Luôn chạy validator độc lập sau khi tạo lịch.

### 11.6. Giảm mục tiêu phụ trước, không nới hard constraint tùy tiện

Nếu solver chậm, có thể tạm bỏ một số mục tiêu mềm ít quan trọng để tìm nghiệm khả thi. Không tự ý nới quy định an toàn, giờ nghỉ, chứng chỉ hoặc giới hạn pháp lý.

Nếu nghiệp vụ cho phép nới một điều kiện, phải biến nó thành quyết định được phê duyệt, có mức phạt rõ và báo cáo riêng các vi phạm được cho phép.

## 12. Chẩn đoán khi không có nghiệm

Khi solver trả INFEASIBLE, có thể nguyên nhân đến từ:

- Một ca không có nhân viên đủ điều kiện.
- Một nhóm ca cần nhiều người hơn số người khả dụng.
- Nhân viên cấp cao không đủ để phủ các ca yêu cầu.
- Availability mâu thuẫn với giới hạn giờ làm.
- Minimum workload cao hơn khả năng phân công.
- Kỹ năng hoặc chứng chỉ không có người đáp ứng.

### 12.1. Kiểm tra nhanh trước khi chạy solver

1. Mỗi ca có ít nhất một ứng viên không?
2. Mỗi ca cần kỹ năng đặc biệt có đủ ứng viên không?
3. Tổng năng lực tối đa có đủ phủ tổng nhu cầu không?
4. Các ràng buộc min/max workload có tương thích với tổng số ca không?
5. Có nhân viên nào bị bắt buộc vào hai ca cùng thời điểm không?
6. Có nhân viên nào bị yêu cầu số ca tối thiểu nhưng không có đủ availability không?

### 12.2. Relaxation có kiểm soát

Để tìm nguyên nhân, có thể tạo các phiên bản chẩn đoán:

- Tạm bỏ mục tiêu mềm.
- Nới minimum workload trong một bản sao mô hình.
- Bỏ một nhóm ràng buộc không thiết yếu để xác định vùng xung đột.
- Thêm biến slack có phạt rất lớn để đo mức vi phạm tối thiểu.

Đây là công cụ chẩn đoán, không phải lịch được phép triển khai. Không được dùng nghiệm có slack vi phạm hard constraint như nghiệm hợp lệ.

### 12.3. Ghi nhận nguyên nhân

Một báo cáo infeasibility nên nêu:

- Instance ID và thời điểm tạo.
- Tập dữ liệu availability và kỹ năng.
- Phiên bản quy tắc.
- Solver status và time limit.
- Các kiểm tra tiền xử lý.
- Nhóm ràng buộc đã được nới trong chẩn đoán.
- Người phê duyệt mọi thay đổi chính sách.

## 13. Khi nào dùng CP-SAT, MILP hay heuristic?

| Phương pháp | Phù hợp khi | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Backtracking/CSP | Instance nhỏ, logic ràng buộc rõ | Dễ hiểu, kiểm soát search heuristic | Tự triển khai propagation và pruning có thể tốn công |
| CP-SAT | Nhiều biến rời rạc, logic và ràng buộc tổ hợp | Propagation mạnh, xử lý integer/Boolean tốt | Cần mô hình hóa đúng; tối ưu có thể khó |
| MILP | Bài toán có biểu thức tuyến tính và biến nguyên | Có relaxation và bound rõ | Một số logic cần biến phụ và linearization |
| Greedy | Cần lịch ban đầu nhanh | Đơn giản, tốc độ cao | Dễ mắc kẹt hoặc không tìm được nghiệm |
| Local search/LNS | Instance lớn, cần nghiệm tốt trong deadline | Có thể cải thiện nghiệm hiện tại nhanh | Không đảm bảo tối ưu; phụ thuộc neighborhood |

CP-SAT và MILP đều có thể xử lý nhiều bài toán phân công. Chọn theo cấu trúc ràng buộc, khả năng diễn đạt, chất lượng solver, kinh nghiệm nhóm và benchmark thực tế.

## 14. Kết nối dự báo học máy với bộ giải xếp lịch

Trong một dự án AI/ML, không nhất thiết dùng mô hình học máy để tạo toàn bộ lịch.

Có thể tách thành hai tầng:

1. **Forecasting:** dự báo nhu cầu theo ngày, ca, địa điểm hoặc kỹ năng từ dữ liệu lịch sử.
2. **Optimization:** dùng nhu cầu dự báo làm đầu vào, sau đó tìm lịch thỏa ràng buộc và tối ưu mục tiêu.

Ví dụ, mô hình dự báo cần 3 nhân viên hỗ trợ vào ca sáng thứ Hai. Bộ giải nhận nhu cầu đó, availability, kỹ năng, giới hạn giờ làm và sở thích để phân công.

### 14.1. Không biến dự báo thành sự thật tuyệt đối

Dự báo có sai số. Nếu nhu cầu được dự báo là 3 nhưng thực tế có thể là 2-5, hệ thống có thể:

- Dùng safety buffer.
- Tối ưu trên nhiều kịch bản nhu cầu.
- Thêm biến thiếu hụt có phạt rất cao.
- Giữ nhân sự dự phòng.

Không nên âm thầm chuyển nhu cầu dự báo thành hard constraint nếu dự báo không chắc chắn.

### 14.2. Robust và stochastic scheduling

Robust optimization tìm lịch hoạt động tốt trong một tập kịch bản bất lợi. Stochastic optimization tối ưu kỳ vọng hoặc rủi ro trên các kịch bản có xác suất.

Ví dụ, với ba kịch bản nhu cầu thấp, trung bình và cao, có thể tính chi phí thiếu người trong từng kịch bản rồi tối thiểu hóa chi phí kỳ vọng hoặc mức rủi ro cực đại.

Những mô hình này phức tạp hơn deterministic scheduling; chỉ nên thêm khi độ bất định nhu cầu có ảnh hưởng đáng kể.

## 15. Kiểm thử và đánh giá chất lượng lịch

Không chỉ đánh giá một lịch bằng objective value. Cần có validator và metric vận hành.

### 15.1. Hard-constraint validation

- Tất cả ca được phủ đúng số người.
- Không có nhân viên trùng ca.
- Không vi phạm availability.
- Kỹ năng/chứng chỉ đáp ứng.
- Giờ nghỉ và giờ làm nằm trong giới hạn.
- Quy tắc pháp lý và an toàn được thỏa mãn.

### 15.2. Soft-constraint metrics

- Tổng số sở thích bị vi phạm.
- Độ chênh số ca hoặc tổng giờ làm.
- Số ca tối/cuối tuần theo người.
- Số lần đổi lịch so với lịch cũ.
- Tổng giờ làm thêm.
- Chi phí nhân sự.

### 15.3. Robustness

Thử nghiệm các tình huống:

- Một nhân viên đột xuất nghỉ.
- Một ca tăng nhu cầu.
- Một nhân viên mất chứng chỉ.
- Một nguồn availability đến muộn.
- Solver chỉ có 1-5 giây.

Đánh giá thời gian tìm nghiệm, tỷ lệ tìm được nghiệm, objective gap và số lần phải can thiệp thủ công.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không phân biệt hard và soft constraints | Solver có thể đánh đổi điều kiện bắt buộc | Mã hóa hard constraint riêng, soft constraint trong objective |
| Tạo biến cho mọi lựa chọn kể cả không thể | Mô hình lớn và khó tìm kiếm | Lọc domain theo availability/kỹ năng |
| Chỉ tối ưu một metric | Lịch tốt theo điểm nhưng tệ về nghiệp vụ | Báo từng thành phần objective |
| Trọng số mục tiêu tùy ý | Mục tiêu phụ lấn át mục tiêu chính | Tính cận và dùng lexicographic optimization |
| Duyệt brute force | Không gian tìm kiếm bùng nổ | Propagation, MRV, CP-SAT hoặc branch-and-bound |
| Nhầm UNKNOWN với INFEASIBLE | Kết luận sai rằng không tồn tại lịch | Đọc đúng solver status |
| Dùng FEASIBLE như OPTIMAL | Báo cáo quá mức về chất lượng | Nêu objective, best bound và gap |
| Không kiểm tra nghiệm độc lập | Lỗi mô hình có thể lọt vào lịch công bố | Chạy validator ngoài solver |
| Phân rã mà bỏ qua tài nguyên dùng chung | Các lịch con xung đột khi ghép | Xác định coupling constraints |
| Nới hard constraint để solver chạy nhanh | Vi phạm an toàn hoặc quy định | Chỉ thay đổi qua phê duyệt chính thức |
| Dùng dự báo như nhu cầu chắc chắn | Thiếu hoặc thừa nhân sự | Buffer, scenario hoặc robust optimization |
| Không lưu phiên bản dữ liệu và quy tắc | Không tái lập được lịch | Lưu input snapshot, rule version và solver config |

## 17. Bài tập thực hành và tự đối chiếu

### Bài 1 — Xác định biến và miền giá trị

Một trung tâm có 12 nhân viên, 7 ngày và 3 ca/ngày. Mỗi ca cần 2 người.

1. Định nghĩa biến quyết định.
2. Tính số biến tối đa nếu mọi nhân viên đều có thể làm mọi ca.
3. Nêu cách giảm số biến trước khi gọi solver.

### Bài 2 — Viết ràng buộc

Với biến \(x_{e,d,s}\), hãy viết công thức cho:

1. Mỗi ca có đúng hai người.
2. Mỗi nhân viên tối đa một ca/ngày.
3. Nhân viên chỉ làm khi có chứng chỉ phù hợp.
4. Mỗi nhân viên làm tối đa bốn ca/tuần.

### Bài 3 — Phân biệt hard và soft

Phân loại các yêu cầu:

- Nhân viên phải có chứng chỉ an toàn.
- Ưu tiên nhân viên làm ca sáng.
- Không được xếp một người vào hai địa điểm cùng giờ.
- Cố gắng cân bằng ca cuối tuần.
- Hạn chế đổi lịch đã công bố.

Giải thích vì sao.

### Bài 4 — Phân tích giới hạn tìm kiếm

Có 24 ca, mỗi ca trung bình 8 ứng viên.

1. Tính số lịch thô \(8^{24}\).
2. Vì sao không thể duyệt toàn bộ?
3. Nêu ba heuristic hoặc kỹ thuật giảm tìm kiếm.

### Bài 5 — Đọc trạng thái solver

Một solver dừng sau 5 giây:

- Trường hợp A: status FEASIBLE.
- Trường hợp B: status UNKNOWN.
- Trường hợp C: status INFEASIBLE.

Giải thích điều có thể kết luận ở mỗi trường hợp.

### Bài 6 — Thiết kế dự án thực tế

Thiết kế hệ thống xếp lịch cho một trung tâm chăm sóc khách hàng:

1. Xác định dữ liệu nhân viên, ca và nhu cầu.
2. Nêu ít nhất năm hard constraints.
3. Nêu ít nhất ba soft constraints.
4. Chọn CP-SAT, MILP hoặc heuristic và giải thích.
5. Đặt time limit và cách xử lý khi chỉ tìm được nghiệm FEASIBLE.
6. Đề xuất cách cập nhật lịch khi một nhân viên nghỉ đột xuất.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Dùng \(x_{e,d,s}\in\{0,1\}\), bằng 1 nếu nhân viên e làm ca s ngày d. Số biến tối đa là \(12\times7\times3=252\). Loại biến khi nhân viên không sẵn sàng, thiếu kỹ năng hoặc bị giới hạn bởi lịch đã khóa.

**Bài 2.**

1. \(\sum_e x_{e,d,s}=2\).
2. \(\sum_s x_{e,d,s}\leq1\).
3. \(x_{e,d,s}=0\) nếu e không có chứng chỉ cần thiết cho ca đó.
4. \(\sum_{d,s}x_{e,d,s}\leq4\).

**Bài 3.** Chứng chỉ an toàn và không trùng địa điểm cùng giờ là hard constraints. Ca sáng, cân bằng cuối tuần và hạn chế đổi lịch thường là soft constraints, trừ khi hợp đồng hoặc quy định biến chúng thành bắt buộc.

**Bài 4.** \(8^{24}=4.722.366.482.869.645.213.696\), xấp xỉ \(4,72\times10^{21}\). Không thể duyệt hết. Có thể dùng MRV, forward checking, constraint propagation, symmetry breaking, CP-SAT hoặc branch-and-bound.

**Bài 5.** FEASIBLE: đã có lịch hợp lệ nhưng chưa chứng minh tối ưu. UNKNOWN: chưa có kết luận, không đồng nghĩa không có lịch. INFEASIBLE: solver chứng minh không có lịch thỏa mô hình đã mã hóa.

**Bài 6.** Câu trả lời tốt cần mô tả schema dữ liệu, hard/soft constraints, mục tiêu, solver và lý do chọn, validator độc lập, time limit, xử lý FEASIBLE, cùng quy trình sửa lịch có khóa các ca đã xác nhận và tối ưu lại phần còn lại.

</details>

## Tổng kết

- Xếp lịch có thể được mô hình hóa thành CSP hoặc bài toán tối ưu tổ hợp.
- Biến quyết định biểu diễn lựa chọn; miền giá trị loại các phương án không hợp lệ.
- Hard constraints xác định lịch có khả thi hay không; soft constraints xếp hạng các lịch khả thi.
- Backtracking, propagation, MRV, LCV và forward checking giúp giảm không gian tìm kiếm.
- Branch-and-bound hỗ trợ tối ưu và chứng minh nghiệm tốt nhất.
- CP-SAT và MILP phù hợp với nhiều bài toán phân công; heuristic hữu ích khi cần nghiệm nhanh.
- Bài toán scheduling tổng quát có thể NP-hard; thời gian giải phụ thuộc cấu trúc ràng buộc chứ không chỉ số biến.
- Time limit có thể trả FEASIBLE hoặc UNKNOWN; không được nhầm UNKNOWN với INFEASIBLE.
- Khi quy mô lớn, có thể giảm domain, phân rã, dùng rolling horizon, warm start hoặc local search.
- Dự báo học máy có thể cung cấp nhu cầu; bộ giải tối ưu đảm bảo lịch tuân thủ ràng buộc.
- Luôn xác minh nghiệm độc lập và lưu phiên bản dữ liệu, quy tắc cùng cấu hình solver.

Một hệ thống xếp lịch tốt không chỉ tìm được một phương án có điểm số thấp. Nó phải chứng minh lịch thỏa các điều kiện bắt buộc, giải thích những đánh đổi đã thực hiện và cho biết mức độ chắc chắn về tối ưu trong giới hạn tính toán cho phép.
