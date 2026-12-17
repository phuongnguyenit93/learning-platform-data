# Đánh giá chất lượng nghiệm, tính khả thi và giới hạn thời gian giải

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **nghiệm hợp lệ (feasible)**, **nghiệm tối ưu (optimal)**, **nghiệm chưa được chứng minh tối ưu** và tình huống **chưa tìm được nghiệm** trong bài toán ràng buộc và lập kế hoạch.
2. Thiết kế bộ **kiểm tra tính khả thi độc lập** dựa trên ràng buộc cứng, kiểm tra cả dữ liệu thiếu, trường hợp biên và mâu thuẫn.
3. Xây dựng thước đo chất lượng nghiệm theo **hàm mục tiêu**, sử dụng **cận dưới**, **cận trên** và **optimality gap** đúng với bài toán tối thiểu hóa hoặc tối đa hóa.
4. Đặt **giới hạn thời gian giải**, số nút duyệt và ngân sách tài nguyên; hiểu cách thuật toán **anytime** cải thiện nghiệm trong khi vẫn có thể dừng sớm.
5. Đọc và báo cáo đúng các trạng thái **OPTIMAL**, **FEASIBLE**, **INFEASIBLE**, **UNKNOWN** hoặc **TIME_LIMIT** tùy bằng chứng thực tế.
6. So sánh phương án bằng thí nghiệm có thể tái lập, phân tích tình huống bất khả thi, độ ổn định và tác động của việc thay đổi dữ liệu.

Đây là nội dung của chương **Ràng buộc và kế hoạch** trong module **AI_MACHINE_LEARNING**. Module hướng tới việc chuyển vấn đề thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**, sau đó đánh giá phương pháp dựa trên dữ liệu và sai số. Khi làm việc với bài toán ràng buộc, ta cũng cần tư duy thực nghiệm đó: phát biểu mục tiêu chính xác, kiểm tra nghiệm và so sánh với baseline. Tuy nhiên, **bộ giải tối ưu hóa** tìm cấu hình thỏa ràng buộc và có chi phí tốt; nó không nhất thiết học tham số từ dữ liệu như một mô hình ML.

## 1. Ba câu hỏi phải trả lời cho mỗi nghiệm

Một hệ thống lập kế hoạch có thể xuất ra lịch công việc, lộ trình học, phân công tài nguyên hoặc thứ tự thực hiện các hành động. Kết quả chỉ hữu ích khi trả lời riêng ba câu hỏi:

**(1) Có thực hiện được không?** Nghiệm phải thỏa **tất cả ràng buộc cứng**: điều kiện tiên quyết, tài nguyên không bị đặt trùng, không vượt ngân sách bắt buộc, đúng quyền hạn, đúng hạn chót không thể vi phạm.

**(2) Có tốt không?** Trong số các nghiệm hợp lệ, so sánh theo mục tiêu đã chọn: thời gian hoàn thành ngắn nhất, chi phí thấp nhất, số học viên phục vụ nhiều nhất, rủi ro thấp nhất hoặc một tập mục tiêu có thứ tự ưu tiên.

**(3) Bộ giải có chứng minh được điều gì?** Nghiệm đang có thể là tối ưu đã được chứng minh, hoặc chỉ là một nghiệm hợp lệ tốt nhất tìm thấy trước khi hết thời gian. **Không chứng minh được tối ưu** khác với **chứng minh bài toán không có nghiệm**.

Hãy ký hiệu một bài toán tối thiểu hóa:

\[
\min_{x\in\mathcal F} f(x),
\]

trong đó \(x\) là một cấu hình, \(\mathcal F\) là tập nghiệm thỏa **mọi ràng buộc cứng**, còn \(f(x)\) là hàm mục tiêu cần giảm. Nếu \(\mathcal F=\varnothing\), bài toán **bất khả thi (infeasible)**; nếu có ít nhất một nghiệm hợp lệ thì bài toán **khả thi**, nhưng chưa chắc đã tìm được nghiệm tối ưu.

### 1.1. Ràng buộc cứng và ưu tiên mềm

| Loại | Vai trò | Ví dụ trong nền tảng học tập |
|---|---|---|
| **Ràng buộc cứng (hard constraint)** | Không được vi phạm trong nghiệm trả về | Một lớp học cần giảng viên có chứng chỉ phù hợp |
| **Ưu tiên mềm (soft constraint)** | Có thể đánh đổi, thường được đưa vào mục tiêu hoặc điểm phạt | Muốn hạn chế số buổi học buổi tối |
| **Mục tiêu (objective)** | Chọn nghiệm tốt hơn trong tập nghiệm hợp lệ | Giảm tổng thời gian chờ hoặc chi phí phân công |
| **Giới hạn thời gian giải** | Ràng buộc lên **quá trình tính toán** | Bộ giải chỉ được chạy tối đa 2 giây |

**Hai loại thời gian khác nhau:** “Lịch công việc phải kết thúc trước giờ thứ 8” là ràng buộc trên **nghiệm**. “Bộ giải được tính trong 2 giây” là giới hạn lên **thuật toán**. Một bộ giải tìm ra lịch dài 6 giờ sau 0,3 giây không có nghĩa 6 giờ và 0,3 giây có thể hoán đổi cho nhau.

### 1.2. Sơ đồ quyết định khi nhận kết quả

~~~mermaid
flowchart TD
    A["Bộ giải trả kết quả hoặc dừng"] --> B{"Có ứng viên?"}
    B -- "Có" --> C["Kiểm tra độc lập mọi ràng buộc cứng"]
    C --> D{"Ứng viên hợp lệ?"}
    D -- "Có" --> E["Tính lại mục tiêu và ghi nghiệm tốt nhất"]
    D -- "Không" --> F["Không dùng nghiệm; báo lỗi vi phạm"]
    E --> G{"Có bằng chứng đạt tối ưu?"}
    G -- "Có" --> H["OPTIMAL"]
    G -- "Chưa" --> I["FEASIBLE; ghi cận và lý do dừng"]
    B -- "Không" --> J{"Có chứng minh vô nghiệm?"}
    J -- "Có" --> K["INFEASIBLE"]
    J -- "Không" --> L["UNKNOWN / TIME_LIMIT: chưa kết luận"]
~~~

Một bộ giải có thể dùng mã trạng thái khác nhau cho từng thư viện. Khi xuất báo cáo nên **giữ lại mã trạng thái gốc** cùng cách diễn giải chuẩn hóa ở trên, tránh coi tất cả trường hợp hết thời gian là “không có nghiệm”.

## 2. Tình huống xuyên suốt: lập lịch dự án AI/ML

Một nhóm triển khai dự án học máy cổ điển cần thực hiện 6 công việc bằng **hai nhân sự W1 và W2**, mỗi người chỉ làm **một việc tại một thời điểm**. Mọi công việc có thể do bất kỳ người nào đảm nhiệm, không bị ngắt giữa chừng, đều sẵn sàng từ giờ 0 trừ những quan hệ phụ thuộc.

| Mã | Công việc | Thời lượng \(p_i\) (giờ) | Phụ thuộc bắt buộc |
|---|---|---:|---|
| A | Thu thập dữ liệu | 2 | Không |
| B | Khảo sát và xác nhận yêu cầu | 3 | Không |
| C | Làm sạch dữ liệu | 2 | A |
| D | Chốt tiêu chí đánh giá | 2 | B |
| E | Đánh giá và bàn giao mô hình | 1 | C, D |
| F | Chuẩn bị tài liệu hướng dẫn | 2 | Không |

**Yêu cầu nghiệp vụ:** tất cả công việc phải hoàn thành không muộn hơn **giờ thứ 8**. Trong các lịch hợp lệ, mục tiêu là **giảm thời điểm kết thúc công việc cuối cùng (makespan)**. Thời lượng, nhân sự và mốc 8 giờ trong ví dụ là **dữ kiện minh họa**, không lấy từ dự án thật.

### 2.1. Mô hình toán học

Với mỗi công việc \(i\):

- \(s_i\ge0\): thời điểm bắt đầu.
- \(p_i>0\): thời lượng cố định trong bảng.
- \(c_i=s_i+p_i\): thời điểm hoàn thành.
- \(m_i\in\{\mathrm{W1},\mathrm{W2}\}\): người thực hiện.

Các ràng buộc **cứng**:

1. **Hoàn thành đầy đủ:** mỗi việc có đúng một người thực hiện và một khoảng \([s_i,c_i)\).
2. **Quan hệ phụ thuộc:** nếu \(j\) yêu cầu \(i\), thì \(s_j\ge c_i\). Chẳng hạn:

   \[
   s_C\ge c_A,\qquad s_D\ge c_B,\qquad
   s_E\ge c_C,\qquad s_E\ge c_D.
   \]

3. **Không trùng tài nguyên:** nếu \(m_i=m_j\), hai khoảng làm việc phải không giao nhau:

   \[
   c_i\le s_j\quad\text{hoặc}\quad c_j\le s_i.
   \]

4. **Hạn chót cứng:** mọi công việc hoàn thành trước hoặc đúng giờ thứ 8:

   \[
   C_{\max}=\max_i c_i\le8.
   \]

Mục tiêu là:

\[
\min C_{\max}.
\]

Dùng khoảng **nửa mở** \([s_i,c_i)\) giúp công việc sau có thể bắt đầu **đúng lúc** công việc trước kết thúc. Ví dụ một người làm A từ giờ 0 đến giờ 2, rồi làm C từ giờ 2 đến giờ 4 là hợp lệ.

Nếu thời lượng được lưu theo số giờ nguyên, có thể chọn \(s_i,c_i\) nguyên để giảm không gian tìm kiếm. Với bài toán thực có thời lượng phút hoặc giây, phải quy định độ phân giải và chính sách làm tròn để không vô tình tạo lịch vi phạm hạn chót.

### 2.2. Nghiệm hợp lệ nhưng chưa tối ưu

Lịch **P7**:

| Công việc | Người | Bắt đầu | Kết thúc |
|---|---|---:|---:|
| A | W1 | 0 | 2 |
| B | W2 | 0 | 3 |
| C | W1 | 2 | 4 |
| D | W2 | 3 | 5 |
| E | W1 | 5 | 6 |
| F | W2 | 5 | 7 |

Lịch này **hợp lệ**: C đợi A; D đợi B; E đợi cả C và D; W1, W2 không làm trùng hai việc; tất cả kết thúc trước giờ 8.

Tuy nhiên, makespan bằng **7 giờ** vì F kết thúc ở giờ 7. Có thể còn một lịch tốt hơn.

### 2.3. Nghiệm tốt hơn

Lịch **P6**:

| Công việc | Người | Bắt đầu | Kết thúc |
|---|---|---:|---:|
| A | W1 | 0 | 2 |
| B | W2 | 0 | 3 |
| C | W1 | 2 | 4 |
| D | W2 | 3 | 5 |
| E | W2 | 5 | 6 |
| F | W1 | 4 | 6 |

Lịch P6 cũng thỏa tất cả ràng buộc, có makespan **6 giờ**, thấp hơn P7 **1 giờ**.

~~~text
Thời gian: 0   1   2   3   4   5   6
W1:        [ A A ][ C C ][ F F ]
W2:        [ B B B ][ D D ][ E ]
~~~

P6 tốt hơn P7 theo **makespan**, nhưng để tuyên bố P6 là **tối ưu toàn cục**, cần chứng minh không thể có lịch dưới 6 giờ. Chứng minh này xuất phát từ **cận dưới**.

## 3. Kiểm tra khả thi trước khi đánh giá chất lượng

Tính khả thi là thuộc tính **đúng/sai theo toàn bộ ràng buộc cứng**, không phải một cảm nhận “lịch trông có vẻ ổn”. Một lịch có makespan 5 giờ nhưng xếp E trước khi D hoàn thành là **không hợp lệ** và không được đem ra so điểm với P6.

### 3.1. Bộ kiểm tra độc lập

Trong hệ thống thực, nên có một **validator** không dựa vào giả định nội bộ của bộ giải. Validator nhận lịch đề xuất và dữ liệu bài toán rồi xác minh tất cả ràng buộc.

~~~python
TASKS = {
    "A": {"hours": 2, "deps": ()},
    "B": {"hours": 3, "deps": ()},
    "C": {"hours": 2, "deps": ("A",)},
    "D": {"hours": 2, "deps": ("B",)},
    "E": {"hours": 1, "deps": ("C", "D")},
    "F": {"hours": 2, "deps": ()},
}
WORKERS = ("W1", "W2")
HORIZON = 8

# Mỗi công việc -> (người thực hiện, giờ bắt đầu, giờ kết thúc).
P7 = {
    "A": ("W1", 0, 2),
    "B": ("W2", 0, 3),
    "C": ("W1", 2, 4),
    "D": ("W2", 3, 5),
    "E": ("W1", 5, 6),
    "F": ("W2", 5, 7),
}
P6 = {
    "A": ("W1", 0, 2),
    "B": ("W2", 0, 3),
    "C": ("W1", 2, 4),
    "D": ("W2", 3, 5),
    "E": ("W2", 5, 6),
    "F": ("W1", 4, 6),
}


def validate_schedule(schedule, horizon=HORIZON):
    """Trả (feasible, makespan_or_none, danh_sach_loi).

    Định dạng đầu vào: đủ mỗi mã công việc đúng một lần,
    mỗi giá trị là tuple (worker, start, end) với giờ nguyên.
    """
    errors = []
    if set(schedule) != set(TASKS):
        return False, None, ["Thiếu hoặc thừa mã công việc"]

    for task, record in schedule.items():
        if not isinstance(record, tuple) or len(record) != 3:
            errors.append(f"{task}: bản ghi phải là tuple 3 phần tử")
            continue
        worker, start, end = record
        if worker not in WORKERS:
            errors.append(f"{task}: người thực hiện không hợp lệ")
        if not isinstance(start, int) or not isinstance(end, int):
            errors.append(f"{task}: giờ phải là số nguyên")
        elif start < 0 or end - start != TASKS[task]["hours"]:
            errors.append(f"{task}: giờ bắt đầu hoặc thời lượng sai")

    if errors:
        return False, None, errors

    for task, data in TASKS.items():
        start = schedule[task][1]
        for predecessor in data["deps"]:
            if start < schedule[predecessor][2]:
                errors.append(
                    f"{task}: bắt đầu trước khi {predecessor} hoàn thành"
                )

    for worker in WORKERS:
        intervals = sorted(
            (start, end, task)
            for task, (assigned, start, end) in schedule.items()
            if assigned == worker
        )
        for previous, following in zip(intervals, intervals[1:]):
            if following[0] < previous[1]:
                errors.append(
                    f"{worker}: {previous[2]} trùng với {following[2]}"
                )

    makespan = max(record[2] for record in schedule.values())
    if makespan > horizon:
        errors.append(f"Makespan {makespan} vượt hạn {horizon}")
    return not errors, makespan if not errors else None, errors


assert validate_schedule(P7) == (True, 7, [])
assert validate_schedule(P6) == (True, 6, [])

BAD = {**P7, "E": ("W1", 4, 5)}
ok, value, errors = validate_schedule(BAD)
assert not ok and value is None
print(errors)  # Có lỗi E bắt đầu trước khi D hoàn thành.
~~~

Bộ kiểm tra này đủ cho **dữ kiện ví dụ**. Nếu đưa vào vận hành, cần bổ sung kiểm tra giao diện dữ liệu đầu vào, trạng thái nghỉ phép, kỹ năng từng người, lịch làm ngoài giờ, thời điểm được phép bắt đầu công việc và đơn vị thời gian. Cũng cần phân biệt lỗi **đầu vào không hợp lệ** với **bài toán có dữ liệu hợp lệ nhưng không tồn tại nghiệm**.

### 3.2. Vì sao phải kiểm tra độc lập?

- **Thuật toán heuristic:** có thể tạo nghiệm vi phạm ràng buộc khi chỉnh sửa thứ tự công việc.
- **Bộ giải chính xác:** trạng thái trả về có thể là “chưa có nghiệm”; đọc nhầm mảng biến mặc định thành lịch sẽ gây sai sót.
- **Lỗi tích hợp:** quy tắc cũ trong bộ giải có thể khác quy tắc hiện hành trong ứng dụng.
- **Ràng buộc phi tuyến hoặc hậu xử lý:** làm tròn thời gian, chuyển múi giờ, ghép lịch hay thay tài nguyên có thể phá hỏng nghiệm ban đầu.

Validator nên ghi **vi phạm cụ thể** theo mã công việc, thời gian và quy tắc, giúp sửa mô hình và xác định có nên chạy lại bộ giải hay không.

## 4. Đánh giá chất lượng và chứng minh tối ưu bằng cận

Đối với bài toán **tối thiểu hóa**, hai khái niệm quan trọng:

- **Cận trên \(UB\) (upper bound):** giá trị mục tiêu của một **nghiệm hợp lệ đã kiểm tra**. Nếu có nghiệm P7, biết chi phí tối ưu \(f^*\le7\).
- **Cận dưới \(LB\) (lower bound):** một giá trị được chứng minh rằng **không nghiệm hợp lệ nào có thể tốt hơn**. Nghĩa là \(LB\le f^*\).

Do đó:

\[
LB\le f^*\le UB.
\]

Không được xem giá trị mục tiêu của một **nghiệm vi phạm ràng buộc** là \(UB\). Ngược lại, một con số “đoán rằng tối ưu ít nhất là 6” không phải \(LB\) có chứng minh nếu không có lập luận hoặc chứng chỉ phù hợp.

### 4.1. Cận dưới theo tổng khối lượng công việc

Tổng thời lượng của sáu công việc là:

\[
\sum_i p_i=2+3+2+2+1+2=12\ \text{giờ}.
\]

Có hai nhân sự, mỗi người làm tối đa một công việc cùng lúc, nên với mọi lịch:

\[
C_{\max}\ge\left\lceil\frac{12}{2}\right\rceil=6.
\]

Cận này giả định có hai người và không thể chạy nhiều hơn hai công việc đồng thời. Đây là **cận dưới hợp lệ**, không phải lời hứa luôn có lịch hoàn thành trong 6 giờ: điều kiện tiên quyết có thể buộc nhân sự chờ.

### 4.2. Cận dưới theo chuỗi phụ thuộc dài nhất

Chuỗi B → D → E buộc thực hiện tuần tự:

\[
3+2+1=6\ \text{giờ}.
\]

Chuỗi A → C → E dài:

\[
2+2+1=5\ \text{giờ}.
\]

Vì không thể chạy song song những công việc cùng một chuỗi trước–sau, mọi lịch có:

\[
C_{\max}\ge\max(6,5)=6.
\]

Kết hợp hai cách:

\[
LB=\max\left(
\left\lceil\frac{\sum_i p_i}{2}\right\rceil,\
\text{độ dài chuỗi phụ thuộc lớn nhất}
\right)=6.
\]

**P6 là nghiệm hợp lệ có \(UB=6\)**. Vì \(LB=UB=6\), suy ra:

\[
f^*=6.
\]

Đó là **chứng minh tối ưu** cho bài toán và giả định đã nêu, dù ta không duyệt hết mọi lịch.

### 4.3. Đo optimality gap

Khi mới có P7 (\(UB=7\)) và đã chứng minh \(LB=6\):

\[
UB-LB=1\ \text{giờ}.
\]

Một cách báo cáo **gap tương đối** cho mục tiêu tối thiểu hóa dương:

\[
\text{gap}_{UB}=\frac{UB-LB}{|UB|}\times100\%.
\]

Với P7:

\[
\text{gap}_{UB}=\frac{7-6}{7}\times100\%
\approx14{,}29\%.
\]

Với P6, gap bằng 0, đồng thời có chứng minh tối ưu.

**Quy ước gap khác nhau giữa các bộ giải.** Có bộ giải chia cho \(|UB|\), có bộ giải dùng mẫu số như \(\max(1,|UB|)\), hoặc các quy tắc riêng để xử lý mục tiêu bằng 0/âm. Vì vậy phải ghi **công thức và quy ước cụ thể**, không chỉ báo “gap 14%”. Nếu \(UB=0\), công thức chia cho \(|UB|\) không dùng được; hãy báo **gap tuyệt đối** hoặc quy tắc đã thống nhất.

**Điểm dễ nhầm:** gap trên là khoảng cách giữa **nghiệm hiện có** và **cận đã chứng minh**. Nó **không phải sai số thực tế** \(UB-f^*\), trừ khi \(LB=f^*\). Với P7, vì chúng ta đã biết \(f^*=6\), sai số thực tế đúng bằng 1; trong bài toán lớn, thường chưa biết \(f^*\).

### 4.4. Đối với bài toán tối đa hóa

Nếu mục tiêu là **tối đa** số học viên được phục vụ, một nghiệm hợp lệ cho **cận dưới** lên giá trị tối ưu, còn một giới hạn toán học được chứng minh cho **cận trên**:

\[
\text{giá trị nghiệm hợp lệ}\le f^*\le
\text{cận trên đã chứng minh}.
\]

Không dùng máy móc ký hiệu \(UB\) cho “nghiệm đang giữ” trong cả hai chiều tối ưu. Khi trình bày báo cáo, hãy ghi rõ bài toán **min** hay **max** và đâu là **incumbent** (nghiệm tốt nhất đã xác nhận), đâu là **best bound**.

## 5. Không đánh đồng chất lượng với một con số

Trong lập kế hoạch thực tế, makespan có thể chỉ là một trong nhiều tiêu chí.

### 5.1. Thước đo đúng với mục tiêu

| Bài toán | Thước đo chính | Kiểm tra bổ sung |
|---|---|---|
Lập lịch thực hiện công việc | Makespan, tổng chậm hạn, thời gian chờ | Trùng tài nguyên, quan hệ phụ thuộc, tải nhân sự |
Phân công giảng viên | Số lớp được phân, chi phí, mức cân bằng | Kỹ năng, lịch rảnh, số giờ tối đa |
Tìm đường học | Số bước, tổng giờ học, chi phí | Điều kiện tiên quyết, khả năng tiếp cận |
Tối ưu nguồn lực máy chủ | Chi phí hạ tầng, độ trễ, mức sử dụng | CPU/RAM giới hạn, SLA, thời gian gián đoạn |
Chọn đặc trưng cho mô hình ML | Điểm đánh giá dự đoán, số đặc trưng | Rò rỉ dữ liệu, chi phí thu thập, tính ổn định |

Không nên so hai nghiệm theo các hàm mục tiêu khác nhau. Một lịch có makespan thấp hơn nhưng vi phạm cân bằng khối lượng công việc có thể không còn được phép khi **cân bằng** là ràng buộc cứng.

### 5.2. Ràng buộc cứng thay đổi thì tính khả thi thay đổi

Trong P6, W1 thực hiện 6 giờ (A 2 + C 2 + F 2) và W2 thực hiện 6 giờ (B 3 + D 2 + E 1). Trong P7, W1 thực hiện 5 giờ (A 2 + C 2 + E 1), W2 thực hiện 7 giờ (B 3 + D 2 + F 2).

Nếu thêm **ràng buộc cứng** \(|\text{load}_{W1}-\text{load}_{W2}|\le1\) giờ:

- P6 vẫn hợp lệ vì tải hai người bằng nhau.
- P7 **không còn hợp lệ** vì chênh lệch tải là 2 giờ.

Nếu cân bằng tải chỉ là **ưu tiên mềm**, cả P6 và P7 có thể vẫn hợp lệ, nhưng chất lượng sẽ được tính bằng một mục tiêu như:

\[
f(x)=C_{\max}(x)+\lambda\left|
\text{load}_{W1}(x)-\text{load}_{W2}(x)
\right|.
\]

Giá trị \(\lambda\) phải phản ánh cách quy đổi ưu tiên cân bằng tải vào thước đo tổng hợp. Khi các tiêu chí có đơn vị khác nhau, cần chuẩn hóa hoặc thỏa thuận đánh đổi với nghiệp vụ; không tự cộng các đại lượng khác đơn vị mà không giải thích.

### 5.3. Tối ưu từ điển và nghiệm Pareto

Nếu có **thứ tự ưu tiên nghiêm ngặt**, ví dụ:

1. Không vi phạm bất kỳ ràng buộc cứng nào.
2. Trong các nghiệm hợp lệ, ưu tiên makespan nhỏ nhất.
3. Nếu makespan bằng nhau, ưu tiên cân bằng tải.

Có thể dùng **tối ưu từ điển (lexicographic optimization)**: tối ưu tiêu chí 1 rồi mới tiêu chí 2, không dùng một trọng số tùy tiện có thể đánh đổi ngược thứ tự ưu tiên.

Nếu hai tiêu chí có thể đánh đổi thật, dùng khái niệm **Pareto**: một nghiệm bị thống trị khi có nghiệm khác **không kém trên mọi tiêu chí** và **tốt hơn ở ít nhất một tiêu chí**. Báo cáo vài phương án Pareto giúp người quyết định chọn theo điều kiện vận hành.

### 5.4. Chất lượng trong tình huống bất định

Các thời lượng \(p_i\) trong ví dụ được giả định **biết chính xác**. Nhưng thực tế có thể dao động. Nếu B từ 3 giờ tăng thành 4 giờ, lịch P6 giữ nguyên thời điểm D bắt đầu ở giờ 3 sẽ **vi phạm phụ thuộc** vì B kết thúc ở giờ 4.

Vì vậy nên đánh giá thêm:

- **Độ nhạy:** chi phí và tính khả thi thay đổi thế nào khi thời lượng ±10%?
- **Độ bền (robustness):** lịch còn hợp lệ trong một tập kịch bản bất định nào?
- **Khả năng lập lại kế hoạch:** nếu có công việc trễ, thuật toán điều chỉnh trong bao lâu?

Đánh giá độ bền phải dựa trên các kịch bản hoặc phân phối được mô tả rõ; không nên gọi một lịch “bền vững” chỉ vì nó tối ưu trong dữ liệu giả định ban đầu.

## 6. Giới hạn thời gian giải: biết lúc nào phải dừng

Trong hệ thống thật, bộ giải thường có một **ngân sách tính toán hữu hạn**. Ví dụ giao diện phân công công việc phải trả kết quả trong 2 giây; một tác vụ lập lịch chạy ban đêm có thể được phép 10 phút.

### 6.1. Các loại ngân sách không giống nhau

| Ngân sách | Cách đo | Lưu ý |
|---|---|---|
| **Wall-clock time** | Thời gian thực trôi qua | Phản ánh độ trễ người dùng; bị ảnh hưởng bởi tải hệ thống và lập lịch CPU |
| **CPU time** | Thời gian CPU mà tiến trình sử dụng | Có thể khác wall time, nhất là khi xử lý song song hoặc chờ I/O |
| **Số nút/tình huống xét** | Số trạng thái hoặc nghiệm ứng viên được mở rộng | Thuận tiện so sánh thuật toán; chi phí mỗi nút có thể khác nhau |
| **Số lần đánh giá hàm mục tiêu** | Đếm lần tính \(f(x)\) | Hữu ích cho heuristic và tối ưu mô phỏng |
| **Bộ nhớ** | Dung lượng hoặc số trạng thái lưu trữ | Bị vượt giới hạn có thể làm bộ giải dừng đột ngột |

Nên ghi rõ ngân sách có bao gồm **đọc dữ liệu, tiền xử lý, xây mô hình, solve, kiểm tra nghiệm và xuất kết quả** hay chỉ tính thời gian bên trong API solver. Với SLA của sản phẩm, cần đo **độ trễ đầu cuối**, không chỉ `solver_time`.

### 6.2. Mô hình anytime

Thuật toán **anytime** có thể trả một nghiệm hợp lệ tương đối nhanh, rồi tiếp tục cải thiện nếu còn thời gian. Trong quá trình chạy, thường theo dõi:

- **Incumbent:** nghiệm tốt nhất **đã được kiểm tra khả thi**, cùng giá trị \(UB\) cho bài toán min.
- **Best bound:** cận đã được chứng minh, ví dụ \(LB\).
- **Gap:** khoảng cách giữa incumbent và best bound.
- **Time-to-first-feasible:** thời điểm tìm được nghiệm hợp lệ đầu tiên.
- **Time-to-best:** thời điểm tìm được nghiệm tốt nhất tại thời điểm dừng.

Trong bài toán P6/P7, có thể hình dung một **nhật ký giả định**:

| Thời điểm solve | Nghiệm tốt nhất | \(UB\) | \(LB\) | Gap tương đối | Ý nghĩa |
|---|---|---:|---:|---:|---|
| 0,01 s | P7 | 7 | 6 | 14,29% | Có nghiệm hợp lệ, chưa chứng minh tối ưu |
| 0,08 s | P6 | 6 | 6 | 0% | Đã chứng minh tối ưu |

**Các mốc giây ở bảng chỉ minh họa, không phải số đo chạy thực tế.** Nếu ứng dụng buộc dừng tại 0,05 giây, nó có thể trả P7 với nhãn **FEASIBLE, NOT PROVEN OPTIMAL**. Nếu được phép chạy đến khi tìm P6 và xác minh cận, có thể trả **OPTIMAL**.

Với bộ giải có tìm kiếm nhánh–cận (branch-and-bound), giá trị **incumbent** cho bài toán min thường giữ nguyên hoặc giảm khi tìm nghiệm tốt hơn; **best bound** toàn cục thường giữ nguyên hoặc tăng khi cải thiện chứng minh. Mức gap do đó thường thu hẹp khi dùng cùng định nghĩa; những cập nhật bất thường có thể do solver thay đổi presolve, cách chuẩn hóa bound hoặc thông tin log chưa đồng bộ.

### 6.3. Đặt giới hạn hợp lý cho ứng dụng

1. **Có nhu cầu phản hồi tức thời?** Đặt ngân sách thấp và chuẩn bị một baseline nhanh, hợp lệ.
2. **Có thể xử lý nền/batch?** Tăng ngân sách để giảm gap, nhưng vẫn cần giới hạn tối đa rõ ràng.
3. **Có nghiệm khởi đầu?** Cung cấp lịch hợp lệ (warm start/incumbent) khi solver hỗ trợ để bảo đảm có phương án dùng được nếu phải dừng sớm.
4. **Bài toán có khả năng bất khả thi?** Quy định ứng xử khi hết thời gian mà vẫn chưa có nghiệm: giữ lịch cũ nếu hợp lệ, báo chưa thể lập lịch, hoặc chuyển nhân viên duyệt.
5. **Có cần chứng minh tối ưu?** Nếu quy định hoặc nghiên cứu cần chứng minh, không đồng nhất “điểm số rất tốt” với trạng thái OPTIMAL.

**Giới hạn thời gian là yêu cầu lên quá trình giải.** Trong một số thư viện, tham số time limit là **mục tiêu dừng gần đúng**: bộ giải có thể cần thêm thời gian để dọn dẹp, đồng bộ tiến trình hoặc trả kết quả. Với deadline nghiêm ngặt của hệ thống, phải tính cả chi phí gọi solver, xác minh đầu ra và dự phòng tài nguyên.

## 7. Đọc trạng thái solver chính xác

Các solver có tên trạng thái khác nhau, nhưng có thể quy về những ý nghĩa sau:

| Tình huống | Kết luận được phép đưa ra | Không được kết luận |
|---|---|---|
| **OPTIMAL** | Có nghiệm hợp lệ và bằng chứng đạt tối ưu theo điều kiện, dung sai và mô hình của solver | Mô hình nghiệp vụ không có lỗi hoặc thời lượng tương lai chắc chắn đúng |
| **FEASIBLE** | Có ít nhất một nghiệm hợp lệ; có thể chưa chứng minh tốt nhất | Đó là nghiệm tối ưu |
| **INFEASIBLE** | Đã chứng minh không có nghiệm thỏa tất cả ràng buộc trong mô hình | “Không tìm được do hết thời gian” cũng là vô nghiệm |
| **UNKNOWN / NOT_SOLVED** | Chưa đủ bằng chứng để xác nhận có nghiệm hoặc vô nghiệm | Bài toán chắc chắn vô nghiệm |
| **TIME_LIMIT với incumbent** | Hết ngân sách nhưng có nghiệm hợp lệ, báo chi phí và gap nếu có | Đã chứng minh tối ưu chỉ vì chạy hết thời gian |
| **TIME_LIMIT không có incumbent** | Hết ngân sách mà chưa có nghiệm hợp lệ được xác minh | Bài toán chắc chắn bất khả thi |
| **MODEL_INVALID / ERROR** | Dữ liệu, mô hình hoặc tiến trình giải có lỗi cần xử lý | Một kết quả số bất kỳ là nghiệm dùng được |

Tên `FEASIBLE` hay `UNKNOWN` trong bảng là **cách mô tả khái niệm**, không phải giá trị trạng thái chung của mọi API. Ví dụ solver có thể trả mã `UNKNOWN` ngay cả khi ứng dụng trước đó đang giữ một lịch hợp lệ từ baseline; trong trường hợp ấy báo rõ **“solver không chứng minh được gì thêm; ứng dụng có incumbent từ baseline”**.

### 7.1. Giải không có nghiệm khác với chưa tìm thấy nghiệm

Giả sử sửa bài toán thành: “Phải hoàn thành toàn bộ 12 giờ công việc bằng 2 người trong **không quá 5 giờ**”. Cận dưới khối lượng công việc đã là 6 giờ, nên:

\[
C_{\max}\ge 6>5.
\]

Điều này **chứng minh vô nghiệm** nếu tất cả giả định giữ nguyên. Một solver chưa chạy cũng có thể kết luận bất khả thi từ lập luận ấy.

Ngược lại, nếu yêu cầu hoàn thành trong 8 giờ nhưng solver bị dừng sau 0,001 giây trước khi tìm nghiệm, việc không có incumbent chỉ có nghĩa **chưa tìm được trong ngân sách**, không thể báo INFEASIBLE. Lịch P6 là bằng chứng độc lập cho thấy bài toán 8 giờ thực ra có nghiệm.

### 7.2. Chứng chỉ, dung sai và số thực

Với bài toán lập lịch theo giờ nguyên như ví dụ, các bất đẳng thức có thể kiểm tra chính xác. Với mô hình tuyến tính hỗn hợp có hệ số số thực, solver dùng các **ngưỡng dung sai số học**, do đó việc báo **OPTIMAL** thường có nghĩa tối ưu trong **dung sai được cấu hình**, không phải chứng minh toán học với số thực vô hạn độ chính xác.

Khi xuất nghiệm sang hệ thống khác, hãy:

- Xác minh lại ràng buộc theo **đơn vị nghiệp vụ**.
- Ghi dung sai nếu có giá trị liên tục.
- Kiểm tra việc làm tròn có tạo vi phạm hay không.
- Lưu phiên bản mô hình, dữ liệu, thông số giải và trạng thái gốc để truy vết.

## 8. Thực hành: bộ tìm kiếm có ngân sách thời gian cho ví dụ nhỏ

Đoạn mã dưới đây minh họa cách dùng **đồng hồ đơn điệu** và **incumbent** trong một bộ tìm kiếm duyệt hữu hạn. Nó **không** nhằm thay thế solver chuyên dụng cho mô hình lớn.

Ý tưởng với dữ kiện đang xét:

1. Liệt kê các **thứ tự công việc hợp lệ theo quan hệ phụ thuộc**.
2. Với mỗi thứ tự, thử gán từng công việc cho W1 hoặc W2.
3. Trong mỗi gán và thứ tự, xếp từng công việc **sớm nhất có thể** khi cả người và các việc phụ thuộc đã sẵn sàng.
4. Chỉ giữ lịch được validator xác nhận hợp lệ.
5. Dừng khi đạt cận dưới hoặc khi hết thời gian.

Với bài toán đơn giản gồm công việc không ngắt, không có thời điểm phát hành riêng và chỉ hai người thay thế được nhau, có thể xem mọi lịch hợp lệ tương ứng với một **thứ tự nhất quán với phụ thuộc và thứ tự sử dụng trên từng người**. Dồn mỗi việc về thời điểm sớm nhất theo các thứ tự đã cố định không làm tăng makespan. Vì vậy liệt kê các thứ tự và gán người như trên có thể tìm được lịch có makespan tối ưu **nếu duyệt hết**. Nhận định này không tự áp dụng cho các biến thể có điều kiện máy móc phức tạp, thời gian khởi động phụ thuộc thứ tự hoặc ràng buộc đặc biệt.

### 8.1. Cận dưới độc lập

~~~python
import math
from functools import lru_cache


def certified_lower_bound():
    load_bound = math.ceil(
        sum(task["hours"] for task in TASKS.values()) / len(WORKERS)
    )

    @lru_cache(None)
    def longest_chain_ending_at(task):
        return TASKS[task]["hours"] + max(
            (longest_chain_ending_at(prerequisite)
             for prerequisite in TASKS[task]["deps"]),
            default=0,
        )

    precedence_bound = max(
        longest_chain_ending_at(task) for task in TASKS
    )
    return max(load_bound, precedence_bound)


assert certified_lower_bound() == 6
~~~

Giả định đồ thị phụ thuộc **không có chu trình**. Nếu đầu vào có chu trình phụ thuộc, phải phát hiện và xử lý riêng; đệ quy ở trên chưa phải thuật toán kiểm tra dữ liệu đồ thị có chu trình.

### 8.2. Tìm kiếm anytime có giới hạn

~~~python
import itertools
import time


def respects_dependencies(order):
    completed = set()
    for task in order:
        if not set(TASKS[task]["deps"]).issubset(completed):
            return False
        completed.add(task)
    return True


def schedule_as_early_as_possible(order, assignments):
    available_at = {worker: 0 for worker in WORKERS}
    finished_at = {}
    schedule = {}

    for task, worker in zip(order, assignments):
        ready_after_deps = max(
            (finished_at[prerequisite]
             for prerequisite in TASKS[task]["deps"]),
            default=0,
        )
        start = max(available_at[worker], ready_after_deps)
        end = start + TASKS[task]["hours"]

        schedule[task] = (worker, start, end)
        available_at[worker] = end
        finished_at[task] = end
    return schedule


def search_with_time_limit(time_limit_s, baseline=P7):
    """Tìm nghiệm tốt nhất trong ngân sách; dùng cận dưới chứng minh.

    Trả trạng thái, lịch tốt nhất, chi phí và số cấu hình đã thử.
    """
    if time_limit_s < 0:
        raise ValueError("Giới hạn thời gian không được âm")
    ok, baseline_cost, errors = validate_schedule(baseline)
    if not ok:
        raise ValueError(f"Baseline không hợp lệ: {errors}")

    deadline = time.monotonic() + time_limit_s
    lower_bound = certified_lower_bound()
    best = dict(baseline)
    best_cost = baseline_cost
    explored = 0
    timed_out = False

    if best_cost == lower_bound:
        return "OPTIMAL", best, best_cost, explored

    for order in itertools.permutations(TASKS):
        if time.monotonic() >= deadline:
            timed_out = True
            break
        if not respects_dependencies(order):
            continue

        for assignments in itertools.product(
            WORKERS, repeat=len(order)
        ):
            if time.monotonic() >= deadline:
                timed_out = True
                break

            candidate = schedule_as_early_as_possible(
                order, assignments
            )
            explored += 1
            valid, candidate_cost, _ = validate_schedule(candidate)

            if valid and candidate_cost < best_cost:
                best, best_cost = candidate, candidate_cost
                if best_cost == lower_bound:
                    return "OPTIMAL", best, best_cost, explored

        if timed_out:
            break

    if timed_out:
        return "FEASIBLE_TIME_LIMIT", best, best_cost, explored

    # Đã duyệt hết không gian cấu hình của bài toán đơn giản;
    # baseline hợp lệ nên chắc chắn có ít nhất một nghiệm.
    return "OPTIMAL", best, best_cost, explored


status, best_plan, best_cost, candidates_tested = (
    search_with_time_limit(0.2)
)
assert validate_schedule(best_plan)[0]
assert best_cost in (6, 7)
print(status, best_cost, candidates_tested)
~~~

Chương trình có thể trả **P7** hoặc tìm được lịch **6 giờ**, tùy máy tính và ngân sách. Không nên gán một số thời gian chạy cố định cho đoạn mã nếu chưa thực nghiệm.

**Các giới hạn quan trọng của mã minh họa:**

- Kiểm tra đồng hồ ở **ranh giới các vòng lặp** là giới hạn thời gian *mềm*. Một bước kiểm tra/lập lịch có thể mất thời gian vượt ngưỡng trước khi điều kiện dừng được đọc lại; không phải cơ chế cắt tiến trình cứng tuyệt đối.
- Bộ giải thật có thể có tham số đặt thời gian, số nút, số nghiệm hoặc cơ chế callback; cần đọc đúng hợp đồng API và cách trả mã trạng thái.
- Đoạn mã lấy **P7 hợp lệ làm incumbent ban đầu**. Nhờ đó dù dừng rất sớm vẫn có nghiệm để trả. Nếu không có baseline hợp lệ, phải có thêm trạng thái **chưa tìm được nghiệm**, không được giả định có incumbent.
- Hàm `certified_lower_bound` dùng dữ kiện và ràng buộc hiện tại. Nếu thêm ràng buộc, cận dưới **cũ có thể vẫn hợp lệ nhưng yếu** nếu tập nghiệm bị thu hẹp; nếu thay đổi ý nghĩa công việc, tài nguyên hoặc mục tiêu, phải **chứng minh lại cận**.
- Chương trình không kiểm tra chu trình trong đồ thị phụ thuộc, không hỗ trợ thời lượng thập phân, kỹ năng khác nhau, ngắt việc hoặc lịch nghỉ. Nó chỉ là ví dụ về nguyên tắc **đánh giá–đo ngân sách–trả incumbent**.

### 8.3. Những điều kiện để tuyên bố OPTIMAL

Với bài toán tối thiểu hóa, một trong các bằng chứng có thể đủ:

1. **Nghiệm khả thi có chi phí đúng bằng cận dưới được chứng minh**: \(UB=LB\).
2. **Một thuật toán vét cạn đầy đủ đã khám phá hết không gian nghiệm hợp lệ** (hoặc một phương pháp chính xác chứng minh không còn ứng viên tốt hơn).
3. **Solver chính xác báo tối ưu** theo mô hình và dung sai được xác nhận, với trạng thái và chứng chỉ/best bound tương ứng.

Trái lại, “đã chạy 100.000 lần”, “không cải thiện 10 giây” hay “giống kết quả của solver khác” **không tự động** là bằng chứng tối ưu.

## 9. Thử nghiệm chất lượng nghiệm dưới các giới hạn thời gian khác nhau

Để đánh giá bộ giải như một thành phần phần mềm, nên xem **chất lượng theo ngân sách** thay vì chỉ một điểm đo.

### 9.1. Kịch bản kiểm thử

Ví dụ, với nhiều bài toán lập lịch độc lập có cấu trúc tương tự, chọn ngân sách **0,1 s**, **1 s** và **10 s** cho mỗi bài toán. Trên mỗi mức ngân sách, ghi:

- Có nghiệm hợp lệ hay chưa, và **tỷ lệ thành công**.
- Thời gian đến nghiệm hợp lệ đầu tiên.
- Chất lượng incumbent tại thời điểm dừng.
- Best bound và gap nếu solver cung cấp.
- Số nút xét/đánh giá mục tiêu, thời gian CPU, wall time và bộ nhớ.
- Số lần dừng do TIME_LIMIT, do OPTIMAL, do INFEASIBLE hoặc do lỗi.

Nếu bộ giải dùng ngẫu nhiên, chạy **nhiều seed** trên cùng instance và báo cáo trung vị, phân vị hoặc độ lệch thay vì chỉ lấy lần tốt nhất. Nếu bộ giải xác định, vẫn nên lặp phép đo thời gian trong điều kiện máy phù hợp vì tải hệ thống có thể thay đổi.

### 9.2. Những so sánh phải công bằng

| Sai lầm | Tác động | Cách xử lý |
|---|---|---|
So chỉ số solver khi một phương án không tính thời gian tiền xử lý | Kết quả độ trễ lệch | Đo cả thời gian đầu cuối và thời gian solver |
Tính điểm cho nghiệm vi phạm ràng buộc | Phương án sai có thể được xếp hạng cao | Loại ứng viên sai, báo tỷ lệ khả thi |
Chỉ báo kết quả tốt nhất giữa nhiều seed | Che độ biến động và khả năng thất bại | Báo phân phối kết quả từng ngân sách |
Không ghi số lần hết thời gian chưa tìm được nghiệm | Che trường hợp không có kết quả dùng được | Báo tỷ lệ time-limit có/không incumbent |
Lấy thời gian chạy trên phần cứng khác nhau để xếp hạng | Khó kết luận do thuật toán | Chuẩn hóa môi trường hoặc báo chi tiết phần cứng |
Chỉ dùng bài toán rất dễ | Không phản ánh trường hợp ràng buộc dày đặc | Tạo bộ instance đa dạng, có cả khả thi/bất khả thi |
Tinh chỉnh tham số trên chính bộ test cuối | Tạo thiên lệch chọn cấu hình | Tách bài toán dùng phát triển và bài toán đánh giá cuối |

Đối với các cấu hình solver cần tinh chỉnh tham số, có thể sử dụng một **tập instance phát triển** để chọn phương pháp và tập **instance kiểm thử mới** để báo cáo. Cách chia theo instance này có vai trò tương tự tách dữ liệu trong ML: tránh chọn cấu hình vì nó vô tình hợp với các bài toán đã thấy. Điều đó không có nghĩa bộ giải đang huấn luyện mô hình dự đoán.

### 9.3. Báo cáo thời gian và gap cùng nhau

Một bảng báo cáo có thể có các cột:

| Instance | Ngân sách (s) | Status | Có nghiệm hợp lệ? | Incumbent | Best bound | Gap | Thời gian đến nghiệm đầu tiên |
|---|---:|---|---|---:|---:|---:|---:|
| Lịch 6 công việc, ví dụ | 0,05 | FEASIBLE_TIME_LIMIT | Có | 7 | 6 | 14,29% | Chưa đo |
| Lịch 6 công việc, ví dụ | 0,20 | OPTIMAL | Có | 6 | 6 | 0% | Chưa đo |

**Hai dòng chỉ là kịch bản minh họa, không phải kết quả chạy thực tế.** Khi có dữ liệu thật, thay bằng log solver được lưu; không được suy đoán thời gian cần để tìm P6 chỉ từ số công việc.

Một lần chạy được phép dừng sớm vẫn có thể rất hữu ích: trả P7 trước giờ thứ 8 đã giải quyết điều kiện nghiệp vụ; việc biết gap 14,29% còn cho người dùng biết vẫn có chỗ cải thiện và có thể đáng để chạy tiếp nếu ngân sách cho phép.

## 10. Xử lý khi bài toán bất khả thi

Khi **không có nghiệm**, bước quan trọng là tìm nguyên nhân trong mô hình và trao đổi đúng với người quyết định, thay vì âm thầm bỏ một ràng buộc.

### 10.1. Phân biệt ba nguồn “không ra lịch”

1. **Dữ liệu không hợp lệ:** thiếu thời lượng, mã công việc không tồn tại, phụ thuộc tạo chu trình, người thực hiện không xác định.
2. **Mô hình hợp lệ nhưng bất khả thi:** ràng buộc xung đột, ví dụ tổng thời lượng 12 giờ trên hai người mà hạn chót chỉ 5 giờ.
3. **Chưa giải được trong ngân sách:** solver chưa tìm ra lịch dù có thể tồn tại; trạng thái phải là UNKNOWN/TIME_LIMIT tương ứng.

Hai trường hợp đầu có thể cần yêu cầu chỉnh dữ liệu hoặc thương lượng điều kiện. Trường hợp thứ ba có thể cần thêm thời gian, baseline hợp lệ, heuristic khởi tạo hoặc solver khác; tuyệt đối không ghi “INFEASIBLE” nếu thiếu chứng minh.

### 10.2. Giải thích xung đột và thương lượng ràng buộc

Trong những bài toán lớn, solver có thể hỗ trợ tìm **tập con ràng buộc gây bất khả thi** (ví dụ IIS, unsatisfiable core), tùy họ solver và mô hình. Những tập này giúp xác định lý do nhưng cần đọc đúng định nghĩa của thư viện; chúng **không mặc nhiên** là tập nhỏ nhất toàn cục theo mọi tiêu chuẩn.

Ví dụ với hạn chót 5 giờ, giải thích đơn giản là:

> Tổng khối lượng 12 giờ và hai nhân sự khiến mọi lịch cần ít nhất 6 giờ. Hạn chót 5 giờ xung đột với giới hạn tài nguyên.

Các lựa chọn nghiệp vụ có thể là **nới hạn chót**, **bổ sung nhân sự**, **giảm phạm vi công việc** hoặc thay đổi điều kiện làm nối tiếp. Chỉ thay đổi khi người có quyền quyết định chấp thuận; nếu tự động bỏ quy tắc cứng để “kiếm được lịch”, kết quả không còn giải bài toán gốc.

### 10.3. Mềm hóa ràng buộc có kiểm soát

Nếu một ràng buộc thực sự có thể thỏa hiệp, có thể chuyển nó thành **vi phạm có phạt**. Chẳng hạn thay hạn chót cứng \(C_{\max}\le8\) bằng mục tiêu tối thiểu:

\[
f(x)=C_{\max}+\lambda\max(0,C_{\max}-8).
\]

Nhưng đây là **bài toán mới**: lịch vượt 8 giờ sẽ không còn bị loại tuyệt đối nếu \(\lambda\) hữu hạn. Phải làm rõ thay đổi với người dùng, hiển thị số giờ trễ và không xem nghiệm của bài toán mới là nghiệm hợp lệ của bài toán cũ.

## 11. Tác động khi kết hợp học máy với lập kế hoạch

Trong nhiều hệ thống, một mô hình ML có thể dự đoán thời lượng công việc, xác suất hoàn thành hoặc chi phí, rồi bộ giải dùng các dự đoán đó để lập lịch.

~~~mermaid
flowchart LR
    A["Dữ liệu lịch sử"] --> B["Mô hình ML ước lượng thời lượng"]
    B --> C["Bài toán lập kế hoạch"]
    D["Ràng buộc nghiệp vụ"] --> C
    C --> E["Bộ giải có ngân sách thời gian"]
    E --> F["Validator độc lập"]
    F --> G["Lịch được đưa vào vận hành"]
    G --> H["Ghi nhận thời lượng thực tế"]
    H --> A
~~~

Khi đó có **hai loại đánh giá cần tách**:

- **Chất lượng dự đoán ML:** MAE/RMSE của thời lượng, độ lệch theo loại công việc, dữ liệu mới và khả năng khái quát hóa.
- **Chất lượng kế hoạch:** tính khả thi với thời lượng thực tế, makespan, số lần phải lập lại, chậm hạn, best bound và thời gian giải.

Một mô hình ML dự đoán thời lượng khá chính xác **không tự động** tạo lịch hợp lệ. Ngược lại, một solver tối ưu chính xác **trên thời lượng dự đoán** vẫn có thể cho lịch trễ hạn nếu dữ liệu thực tế khác dự đoán. Cần lưu phiên bản mô hình, dữ liệu và ràng buộc để biết lỗi phát sinh từ khâu nào.

Đối với các quyết định cần bảo đảm nghiêm ngặt, có thể dùng **buffer**, ràng buộc robust hoặc chance constraints (ràng buộc xác suất) được mô hình hóa và kiểm chứng đúng; các biện pháp này thường đánh đổi chất lượng mục tiêu danh nghĩa để giảm rủi ro.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách phòng tránh |
|---|---|---|
Lấy nghiệm có điểm số rất tốt dù vi phạm một ràng buộc cứng | Nghiệm không thể thực hiện | Chạy validator độc lập trước khi báo mục tiêu |
Xem time limit không có nghiệm là INFEASIBLE | Không có chứng minh vô nghiệm | Báo UNKNOWN/TIME_LIMIT và số liệu tìm kiếm |
Xem time limit có nghiệm là OPTIMAL | Chưa loại trừ nghiệm tốt hơn | Báo FEASIBLE, incumbent, best bound, gap |
Dùng cận dưới không được chứng minh | Gap tạo cảm giác chính xác giả | Ghi nguồn cận, giả định và chứng minh |
Đảo cận trên/cận dưới khi chuyển từ min sang max | Dễ kết luận sai tối ưu | Ghi rõ chiều tối ưu và ý nghĩa incumbent/bound |
Chia gap cho 0 hoặc bỏ qua mục tiêu âm | Độ đo không xác định hoặc không nhất quán | Báo gap tuyệt đối hoặc quy ước solver được nêu rõ |
Chọn tối ưu chỉ theo makespan rồi bỏ qua kỹ năng người thực hiện | Lịch đẹp nhưng không vận hành được | Đưa kỹ năng vào ràng buộc cứng |
Làm tròn thời lượng sau khi giải mà không kiểm tra | Có thể trùng lịch hoặc trễ hạn | Chuẩn hóa đơn vị, kiểm tra lại sau xuất kết quả |
So chất lượng ở ngân sách 1 s với ngân sách 100 s | Không công bằng khi đánh giá thuật toán | Cố định ngân sách và môi trường |
Chỉ giữ nghiệm cuối của thuật toán heuristic | Có thể kém hơn nghiệm từng gặp trước đó | Lưu incumbent tốt nhất trong suốt quá trình |
Thử cấu hình solver trên tập test cuối nhiều lần | Kết quả chọn cấu hình bị thiên lệch | Dùng instance phát triển riêng |
Tự nới ràng buộc cứng khi không tìm được lịch | Thay đổi yêu cầu mà không có phê duyệt | Chỉ đề xuất phương án nới và yêu cầu xác nhận nghiệp vụ |

## 13. Bài tập vận dụng

### Bài 1 — Kiểm tra lịch và tính mục tiêu

Dùng bộ dữ liệu 6 công việc ở mục 2, hạn chót cứng là giờ thứ 8.

1. Xác định P7 và P6 có hợp lệ không. Liệt kê ít nhất ba ràng buộc đã được kiểm tra.
2. Tính makespan của mỗi lịch, chênh lệch tuyệt đối và tỷ lệ cải thiện khi lấy P7 làm mốc.
3. Nếu thay P7 bằng lịch P7' mà E bắt đầu giờ 4, kết thúc giờ 5 (W1), trong khi D vẫn kết thúc giờ 5, lịch có hợp lệ không?
4. Nếu thêm ràng buộc cân bằng tải \(|\text{load}_{W1}-\text{load}_{W2}|\le1\), P7 còn hợp lệ không? P6 còn hợp lệ không?

### Bài 2 — Cận dưới và optimality gap

Trong một bài toán tối thiểu hóa, bộ giải có một nghiệm hợp lệ với chi phí \(UB=150\) và một cận dưới đã chứng minh \(LB=120\).

1. Khoảng cách tuyệt đối là bao nhiêu?
2. Nếu dùng mẫu số \(|UB|\), gap tương đối bằng bao nhiêu?
3. Có được khẳng định nghiệm hiện tại kém nghiệm tối ưu đúng 30 đơn vị hay không?
4. Nếu bộ giải tìm nghiệm mới có chi phí 125 nhưng cận dưới vẫn 120, gap mới bằng bao nhiêu?

### Bài 3 — Diễn giải time limit

Một bài toán có giới hạn solve 2 giây. Xét ba lần chạy độc lập:

- Chạy A: hết giờ, có nghiệm đã kiểm tra hợp lệ với chi phí 42, best bound 38.
- Chạy B: hết giờ, chưa tìm được nghiệm và chưa có chứng minh vô nghiệm.
- Chạy C: solver chứng minh tập ràng buộc xung đột sau 0,6 giây, không có nghiệm.

Với mỗi lần chạy, nêu đúng **trạng thái và kết luận có thể đưa ra**, tránh nhầm “không biết” thành “bất khả thi”.

### Bài 4 — Khi mục tiêu bị hiểu sai

Đội vận hành yêu cầu **không quá 8 giờ để hoàn thành dự án** và muốn **giảm thời gian chờ người học**. Một nhóm phát triển chỉ tối thiểu hóa tổng số giờ làm việc \(\sum_i p_i\), trong khi mọi công việc đều bắt buộc và thời lượng cố định.

1. Tại sao mục tiêu \(\sum_i p_i\) không phân biệt các lịch?
2. Đề xuất một mục tiêu phù hợp với yêu cầu thực tế, kèm ít nhất một ràng buộc cứng cần giữ.
3. Nếu thời lượng do mô hình ML dự đoán, cần đánh giá thêm điều gì?

### Bài 5 — Thiết kế báo cáo so sánh

Bạn có hai solver S1 và S2 cho 100 bài toán lập lịch độc lập. S1 có nghiệm đầu tiên nhanh nhưng gap giảm chậm; S2 tìm nghiệm đầu tiên chậm hơn nhưng nhiều lần chứng minh tối ưu.

Hãy đề xuất bộ thí nghiệm và báo cáo đủ để quyết định solver nào phù hợp cho giao diện **phải trả trong 1 giây** và quy trình batch **được chạy 5 phút**. Nêu ít nhất sáu thông tin phải ghi.

## 14. Gợi ý tự đối chiếu

### Đáp án Bài 1

P7 và P6 đều hợp lệ theo dữ liệu gốc: đủ sáu công việc, đúng thời lượng, đúng phụ thuộc, không trùng nhân sự và makespan không vượt 8 giờ. Makespan lần lượt là **7** và **6** giờ, cải thiện **1 giờ**. Tỷ lệ giảm thời gian lấy P7 làm mốc là:

\[
\frac{7-6}{7}\times100\%\approx14{,}29\%.
\]

Lịch P7' không hợp lệ vì E bắt đầu tại giờ 4 trong khi phải đợi D hoàn thành lúc giờ 5. Nếu thêm ràng buộc cân bằng tải chênh lệch tối đa 1 giờ, **P7 không hợp lệ** (tải 5 và 7 giờ); **P6 vẫn hợp lệ** (mỗi người 6 giờ).

### Đáp án Bài 2

- Gap tuyệt đối: \(150-120=30\).
- Gap tương đối dùng \(|UB|\): \(30/150=20\%\).
- **Không** được khẳng định nghiệm hiện tại kém tối ưu đúng 30; vì chỉ biết \(120\le f^*\le150\). Sai số thực tế của nghiệm hiện tại nằm trong khoảng từ 0 đến 30.
- Nếu \(UB=125\), \(LB=120\), gap là \(5/125=4\%\), chưa được coi là OPTIMAL nếu cần chứng minh gap bằng 0 theo tiêu chí chính xác đã đặt.

### Đáp án Bài 3

- **A:** FEASIBLE_TIME_LIMIT, báo nghiệm 42 và bound 38; gap tương đối \(4/42\approx9{,}52\%\) theo công thức dùng incumbent làm mẫu số. Không tuyên bố tối ưu.
- **B:** UNKNOWN/TIME_LIMIT **chưa có nghiệm được xác minh**, không thể kết luận vô nghiệm.
- **C:** INFEASIBLE vì có **chứng minh** các ràng buộc không thể đồng thời thỏa, không phải do thời gian giải hết.

### Đáp án Bài 4

Nếu mọi việc đều bắt buộc và thời lượng cố định, tổng \(\sum_i p_i=12\) giờ không đổi theo lịch, nên tối thiểu hóa tổng này không thể phân biệt P7 và P6. Có thể giữ **hạn chót \(C_{\max}\le8\)** là ràng buộc cứng, rồi tối thiểu hóa **makespan**, hoặc nếu muốn thời gian chờ người học thì xác định rõ đại lượng chờ và tối thiểu hóa **tổng hoặc giá trị lớn nhất của thời gian chờ**. Nếu đầu vào là dự đoán ML, cần đo sai số thời lượng trên dữ liệu chưa thấy, khả năng lệch theo nhóm công việc, độ bền của lịch và số lần phải điều chỉnh khi thời lượng thực tế khác dự báo.

### Đáp án Bài 5

Cần so sánh S1 và S2 trên **cùng 100 instance**, cùng phần cứng hoặc điều kiện đã ghi, cùng dữ liệu và ràng buộc. Chạy từng solver ở ngân sách **1 giây** và **300 giây**; dùng nhiều seed nếu có ngẫu nhiên. Báo cáo tối thiểu: (1) tỷ lệ tìm được nghiệm hợp lệ; (2) thời gian có nghiệm đầu tiên; (3) chất lượng incumbent; (4) best bound và gap; (5) tỷ lệ chứng minh tối ưu; (6) tỷ lệ INFEASIBLE/UNKNOWN/TIME_LIMIT; (7) wall time đầu cuối; (8) bộ nhớ; (9) sự biến động giữa các instance và seed. Giao diện 1 giây thường coi trọng **thời gian có nghiệm khả thi**, còn batch 5 phút có thể ưu tiên chất lượng nghiệm và chứng minh hơn. Quyết định cuối phải dựa trên số liệu, không suy ra từ mô tả S1/S2.

## 15. Checklist trước khi đưa bộ giải vào hệ thống

1. **Đầu vào rõ:** đủ công việc, ràng buộc, đơn vị thời gian, nguồn dữ liệu và phiên bản.
2. **Mục tiêu đúng:** phân biệt ràng buộc cứng, ưu tiên mềm và tiêu chí tối ưu.
3. **Validator độc lập:** mọi nghiệm xuất ra được kiểm tra lại trước khi sử dụng.
4. **Có baseline hợp lệ:** chuẩn bị phương án nhanh khi solver hết ngân sách, nếu nghiệp vụ cho phép.
5. **Báo trạng thái chính xác:** OPTIMAL, FEASIBLE, INFEASIBLE và UNKNOWN/TIME_LIMIT có ý nghĩa khác nhau.
6. **Cận và gap minh bạch:** ghi nguồn cận, chiều tối ưu, công thức và dung sai.
7. **Ngân sách có căn cứ:** đo wall-clock, solve time, thời gian đầu cuối, bộ nhớ và số nút/đánh giá.
8. **Theo dõi anytime:** lưu incumbent, best bound, thời gian có nghiệm đầu tiên và tiến độ chất lượng.
9. **Thử bài toán khó:** gồm nhiều ràng buộc, tình huống bất khả thi, dữ liệu thiếu, thời lượng biến động.
10. **Đối chiếu mục tiêu thực tế:** lịch tốt trên dữ liệu giả định chưa chắc tốt khi vận hành hoặc khi kết hợp dự đoán từ ML.
11. **Truy vết và ứng phó lỗi:** lưu phiên bản ràng buộc, seed nếu có, log solver, cấu hình và lý do dừng.

Một nghiệm chỉ nên được sử dụng sau khi **đã xác minh tính khả thi**. Chất lượng nghiệm cần được đo bằng **mục tiêu đúng và cận có chứng minh**, còn giới hạn thời gian giải quyết định ta có thể đi xa đến đâu trong quá trình chứng minh hoặc cải thiện. Việc tách ba khía cạnh **hợp lệ – tốt – đã được chứng minh** giúp hệ thống lập kế hoạch đưa ra quyết định đáng tin cậy ngay cả khi không có đủ thời gian để giải tối ưu mọi trường hợp.
